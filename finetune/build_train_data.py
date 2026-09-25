#!/usr/bin/env python3
"""Build train_data.jsonl (ChatML, RAG-grounded, <think> + answer) from the Chroma CSV/NPY export.

Usage (run inside the folder that holds the export files):
  python build_train_data.py --export ../export --out . --max-train 6000
  python build_train_data.py --think llm --endpoint http://127.0.0.1:11434/v1 --model qwen3:8b   # better <think>

Design:
  * Records come from dbp_khidmatnasihat_clean_atomic.csv (+ *_embeddings.npy, BGE-M3, L2-normalised).
  * Train / val / test are split by doc_id, and retrieval for ALL splits only searches the TRAIN pool,
    so no test answer ever leaks into a training context.
  * ~90% of train examples: context = gold record + 2 nearest neighbours (shuffled) -> grounded answer.
  * ~10%: gold removed, only unrelated neighbours shown -> the model must say the reference is insufficient.
  * <think> is built from the record (template) or written by an LLM (--think llm).
"""
import argparse, csv, hashlib, json, os, random, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np

csv.field_size_limit(10**9)

SYSTEM = ("Anda ialah Pembantu Khidmat Nasihat Bahasa Melayu DBP yang berautoriti. "
          "Jawab HANYA berdasarkan Rujukan DBP yang diberikan. Sebelum memberikan keputusan, "
          "analisis soalan di dalam blok <think>...</think>. Jika rujukan tidak memadai, "
          "nyatakan dengan jelas dan jangan mereka-reka jawapan.")
REFUSAL = ("Maaf, rujukan DBP yang diberikan tidak mengandungi maklumat yang memadai untuk menjawab "
           "soalan ini dengan tepat. Sila kemukakan soalan ini kepada Khidmat Nasihat Bahasa DBP "
           "atau rujuk Kamus Dewan dan Tatabahasa Dewan.")

DOC_RE = re.compile(r"^Kategori:\s*(.*?)\nSoalan:\s*(.*?)\nJawapan:\s*(.*)$", re.S)
ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿ]")
GREET_RE = re.compile(r"^[^\n]{0,200}(terima kasih)[^\n]{0,200}(menghubungi|KNBDBP|Khidmat Nasihat|DBP)[^\n]*\n?", re.I)


def norm_cat(c):
    c = c.strip().lower()
    for k, v in (("tatabahasa", "Tatabahasa"), ("istilah", "Istilah"), ("makna", "Makna"), ("ejaan", "Ejaan"),
                 ("terjemah", "Terjemahan"), ("lain", "Lain-lain")):
        if k in c:
            return v
    return "Lain-lain"


def clean_answer(a):
    a = a.replace("\xa0", " ").strip()
    a = re.sub(r"^-\s*", "", a)
    a = GREET_RE.sub("", a, count=1).strip()
    a = re.sub(r"\n{3,}", "\n\n", a)
    return a


def clean_question(q):
    q = q.replace("\xa0", " ").strip()
    q = re.sub(r"^\s*\d+\s*[.)]\s*", "", q)
    return re.sub(r"\s+", " ", q)


def load(export):
    rows = list(csv.DictReader(open(os.path.join(export, "dbp_khidmatnasihat_clean_atomic.csv"), encoding="utf-8-sig")))
    emb = np.load(os.path.join(export, "dbp_khidmatnasihat_clean_atomic_embeddings.npy"))
    assert len(rows) == len(emb), (len(rows), len(emb))
    keep, seen = [], set()
    for i, r in enumerate(rows):
        m = DOC_RE.match(r["document"])
        if not m:
            continue
        cat, q, a = norm_cat(m.group(1)), clean_question(m.group(2)), clean_answer(m.group(3))
        if ARABIC_RE.search(q) or ARABIC_RE.search(a):
            continue
        if len(q) < 20 or len(a) < 40 or len(a) > 1800 or len(q) > 700:
            continue
        key = re.sub(r"\W+", " ", q.lower()).strip()
        if key in seen:
            continue
        seen.add(key)
        keep.append(dict(idx=i, doc_id=r["doc_id"], cat=cat, q=q, a=a))
    print(f"loaded {len(rows)} rows -> {len(keep)} after cleaning")
    return keep, emb


def trunc(s, n):
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + " …"


def fmt_ref(n, rec):
    return f"[Rujukan {n}] Kategori: {rec['cat']}\nSoalan: {trunc(rec['q'], 400)}\nJawapan: {trunc(rec['a'], 700)}"


def first_sentence(a, n=220):
    s = re.split(r"(?<=[.!?])\s+|\n", a.strip(), maxsplit=1)[0]
    return trunc(s, n)


def template_think(rec, ref_no, refused):
    q = trunc(rec["q"], 160)
    if refused:
        return (f"1. Soalan: \"{q}\" (kategori {rec['cat']}).\n"
                "2. Semakan rujukan: Rujukan 1 hingga 3 membincangkan perkara lain dan tidak menyentuh isu yang ditanya.\n"
                "3. Keputusan: Tiada hukum atau penjelasan DBP dalam rujukan yang boleh dijadikan asas jawapan.\n"
                "4. Tindakan: Nyatakan bahawa rujukan tidak memadai dan elakkan membuat andaian.")
    return (f"1. Soalan: \"{q}\" (kategori {rec['cat']}).\n"
            f"2. Semakan rujukan: Rujukan {ref_no} paling hampir dengan soalan ini; rujukan lain kurang berkaitan.\n"
            f"3. Isi utama: {first_sentence(rec['a'])}\n"
            f"4. Rumusan: Jawapan disusun berdasarkan Rujukan {ref_no} tanpa menambah maklumat di luar rujukan.")


def llm_think(rec, ref_no, refused, endpoint, model, key=None):
    prompt = (
        "Tulis 3-5 langkah penaakulan ringkas dalam Bahasa Melayu (bernombor) yang menerangkan bagaimana seorang pegawai "
        "bahasa DBP sampai kepada jawapan di bawah. Gunakan HANYA maklumat dalam jawapan rasmi. Sebut Rujukan "
        f"{ref_no} sebagai sumber. Jangan tulis jawapan akhir dan jangan gunakan tag.\n\n"
        f"Soalan: {rec['q']}\nJawapan rasmi: {trunc(rec['a'], 900)}")
    body = json.dumps({"model": model, "temperature": 0.3, "max_tokens": 400,
                       "messages": [{"role": "user", "content": prompt + " /no_think"}]}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", body,
                                 {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    for attempt in range(3):
        try:
            out = json.load(urllib.request.urlopen(req, timeout=120))["choices"][0]["message"]["content"]
            out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
            if 40 < len(out) < 1500:
                return out
        except Exception as e:  # noqa
            time.sleep(2 * (attempt + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", default="../export")
    ap.add_argument("--out", default=".")
    ap.add_argument("--max-train", type=int, default=6000)
    ap.add_argument("--n-val", type=int, default=300)
    ap.add_argument("--n-test", type=int, default=300)
    ap.add_argument("--refusal-frac", type=float, default=0.10)
    ap.add_argument("--think", choices=["template", "llm"], default="template")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--model", default="qwen3:8b")
    ap.add_argument("--api-key", default=os.environ.get("LLM_API_KEY"))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=3407)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    recs, emb = load(a.export)

    # ---- split by doc_id
    def bucket(d):
        return int(hashlib.md5((str(a.seed) + d).encode()).hexdigest(), 16) % 1000
    docs = sorted({r["doc_id"] for r in recs}, key=bucket)
    ratio = (a.n_val + a.n_test) / len(recs)
    n_hold = int(len(docs) * ratio * 1.05) + 1
    hold = set(docs[:n_hold])
    train = [r for r in recs if r["doc_id"] not in hold]
    held = [r for r in recs if r["doc_id"] in hold]
    rnd.shuffle(held)
    test, val = held[: a.n_test], held[a.n_test: a.n_test + a.n_val]
    rnd.shuffle(train)
    print(f"train pool {len(train)} | val {len(val)} | test {len(test)}")

    # ---- retrieval over train pool only
    T = emb[[r["idx"] for r in train]].astype("float32")
    pool_docs = np.array([r["doc_id"] for r in train])

    def neighbours(rec, k=3, exclude_self=None):
        v = emb[rec["idx"]].astype("float32")
        s = T @ v
        order = np.argsort(-s)[: k + 8]
        res = []
        for j in order:
            if exclude_self is not None and train[j]["idx"] == exclude_self:
                continue
            if pool_docs[j] == rec["doc_id"] and exclude_self is not None:
                continue
            res.append((train[j], float(s[j])))
            if len(res) == k:
                break
        return res

    def build(rec, split):
        gold_in_pool = split == "train"
        nb = neighbours(rec, 3, exclude_self=rec["idx"] if gold_in_pool else None)
        refused = False
        if split == "train":
            # refusal only when the nearest neighbour is clearly not about the same thing
            top_sim = nb[0][1] if nb else 1.0
            if rnd.random() < a.refusal_frac and top_sim < 0.72:
                refused = True
            if refused:
                refs = [n[0] for n in nb[:3]]
                ref_no = None
            else:
                refs = [n[0] for n in nb[:2]] + [rec]
                rnd.shuffle(refs)
                ref_no = refs.index(rec) + 1
        else:  # val/test: realistic retrieval (question is "new"), gold NOT injected
            refs = [n[0] for n in nb[:3]]
            ref_no = 1
        ctx = "\n\n".join(fmt_ref(i + 1, r) for i, r in enumerate(refs))
        user = f"Konteks Rujukan DBP:\n{ctx}\n\nSoalan:\n{rec['q']}"
        return dict(rec=rec, refs=refs, ref_no=ref_no, refused=refused, user=user)

    train_items = []
    for r in train:
        if len(train_items) >= a.max_train:
            break
        it = build(r, "train")
        if len(it["user"]) > 5500:
            continue
        train_items.append(it)
    val_items = [build(r, "val") for r in val]
    test_items = [build(r, "test") for r in test]

    # ---- think generation
    def make_think(it):
        if a.think == "llm" and not it["refused"]:
            t = llm_think(it["rec"], it["ref_no"], False, a.endpoint, a.model, a.api_key)
            if t:
                return t
        return template_think(it["rec"], it["ref_no"], it["refused"])

    if a.think == "llm":
        print(f"generating <think> with {a.model} for {len(train_items)} items ({a.workers} workers) ...")
        with ThreadPoolExecutor(a.workers) as ex:
            thinks = list(ex.map(make_think, train_items))
    else:
        thinks = [make_think(it) for it in train_items]

    os.makedirs(a.out, exist_ok=True)

    def msg(it, think):
        ans = REFUSAL if it["refused"] else it["rec"]["a"]
        return {"messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": it["user"]},
                             {"role": "assistant", "content": f"<think>\n{think}\n</think>\n{ans}"}]}

    with open(os.path.join(a.out, "train_data.jsonl"), "w", encoding="utf-8") as f:
        for it, t in zip(train_items, thinks):
            f.write(json.dumps(msg(it, t), ensure_ascii=False) + "\n")
    # val uses the same format with gold injected so loss is comparable
    with open(os.path.join(a.out, "val_data.jsonl"), "w", encoding="utf-8") as f:
        for r in val:
            it = build(r, "train")
            it["refused"] = False
            if r not in it["refs"]:
                it["refs"][-1] = r
                it["ref_no"] = it["refs"].index(r) + 1
                it["user"] = "Konteks Rujukan DBP:\n" + "\n\n".join(fmt_ref(i + 1, x) for i, x in enumerate(it["refs"])) + f"\n\nSoalan:\n{r['q']}"
            f.write(json.dumps(msg(it, template_think(r, it["ref_no"], False)), ensure_ascii=False) + "\n")
    # test: held-out questions with realistic retrieval, gold answer kept separately for scoring
    with open(os.path.join(a.out, "test_eval.jsonl"), "w", encoding="utf-8") as f:
        for it in test_items:
            f.write(json.dumps({"system": SYSTEM, "user": it["user"], "question": it["rec"]["q"],
                                "gold": it["rec"]["a"], "category": it["rec"]["cat"]}, ensure_ascii=False) + "\n")

    n_ref = sum(it["refused"] for it in train_items)
    print(f"wrote train_data.jsonl ({len(train_items)}; {n_ref} refusals), val_data.jsonl ({len(val)}), test_eval.jsonl ({len(test_items)})")


if __name__ == "__main__":
    main()
