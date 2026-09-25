#!/usr/bin/env python3
"""Generate rich Malay <think> reasoning for DBP Q&A pairs with a strong teacher LLM
(DeepSeek-R1, Qwen2.5-72B-Instruct, Qwen3-235B, Claude, ...) served on an OpenAI-compatible
endpoint - e.g. vLLM on the RTX 5090 sandbox, or a hosted API.

Input: the SAME cleaned DBP records build_train_data.py already extracts from the Chroma export
(dbp_khidmatnasihat_clean_atomic.csv). This script does NOT quote the official answer back
verbatim in the reasoning - the teacher is instructed to abstract the grammatical principle into
new reasoning steps, then the official answer is still used as the final response (grounding).

Output: ChatML jsonl compatible with finetune/train_qwen3_unsloth.py --data_path
(same {"messages": [system, user, assistant]} shape as build_train_data.py's train_data.jsonl),
so you can mix or replace the template-based dataset with this richer one.

Usage (point --base_url at your local vLLM/Ollama/DeepSeek server):
  python3 augment_dbp_reasoning.py \\
      --export ../export --base_url http://localhost:8000/v1 --model Qwen/Qwen2.5-72B-Instruct \\
      --target_samples 5000 --out data/dbp_synthetic_reasoning_5k.jsonl
"""
import argparse, csv, json, os, random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI

csv.field_size_limit(10**9)
DOC_RE = re.compile(r"^Kategori:\s*(.*?)\nSoalan:\s*(.*?)\nJawapan:\s*(.*)$", re.S)
ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿ]")

RAG_SYSTEM = ("Anda ialah Pembantu Khidmat Nasihat Bahasa Melayu DBP yang berautoriti. "
              "Jawab HANYA berdasarkan Rujukan DBP yang diberikan. Sebelum memberikan keputusan, "
              "analisis soalan di dalam blok <think>...</think>. Jika rujukan tidak memadai, "
              "nyatakan dengan jelas dan jangan mereka-reka jawapan.")

TEACHER_SYSTEM = """You are an authoritative Senior Malay Linguist and Chief Editor at Dewan Bahasa dan Pustaka (DBP), specializing in "Tatabahasa Dewan", official orthography (Sistem Ejaan Rumi), morphological derivation (imbuhan), syntax, and formal usage.

### TASK
You are given one official DBP advisory record (a real question and its official answer). Generate {n_variants} training sample(s) built AROUND this record.

For EACH sample, produce:
1. "instruction": A natural user question in Malay that could plausibly be answered by this record. Usually rephrase/paraphrase the original question naturally; occasionally pose a related follow-up or a common real-world mistake that the same rule resolves.
2. "thinking": A step-by-step analytical reasoning chain in formal Malay wrapped in <think>...</think>, deriving the answer from first principles (identify the word/root/affix or syntactic function, cross-reference the relevant Tatabahasa Dewan / ejaan / istilah rule, contrast with the common misconception, then resolve).
3. "response": The final answer. It MUST be consistent with, and in substance equivalent to, the official answer below - do not contradict or invent facts beyond it.

### COPYRIGHT & GROUNDING RULES
- Do NOT copy long verbatim passages from the official answer into "thinking"; paraphrase the grammatical principle in your own words.
- "response" may reuse the official answer's wording where precision matters (e.g. the exact corrected spelling), but keep it concise.
- Reasoning and response must be in formally correct Bahasa Melayu.
- Do not invent a rule that is not implied by the official record.

### OFFICIAL DBP RECORD
Kategori: {kategori}
Soalan asal: {soalan}
Jawapan rasmi: {jawapan}

### OUTPUT
Return ONLY a JSON array (no markdown fences) of {n_variants} object(s), each with keys "instruction", "thinking", "response"."""


def load_records(export):
    rows = list(csv.DictReader(open(os.path.join(export, "dbp_khidmatnasihat_clean_atomic.csv"), encoding="utf-8-sig")))
    out = []
    for r in rows:
        m = DOC_RE.match(r["document"])
        if not m:
            continue
        kategori, q, a = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
        if ARABIC_RE.search(q) or ARABIC_RE.search(a) or len(q) < 20 or len(a) < 40 or len(a) > 1800:
            continue
        out.append({"kategori": kategori, "q": q, "a": a})
    return out


def call_teacher(client, model, rec, n_variants, temperature, max_retries=3):
    prompt = TEACHER_SYSTEM.format(n_variants=n_variants, kategori=rec["kategori"], soalan=rec["q"], jawapan=rec["a"])
    for attempt in range(max_retries):
        try:
            r = client.chat.completions.create(
                model=model, temperature=temperature, max_tokens=1600,
                messages=[{"role": "user", "content": prompt}])
            text = r.choices[0].message.content.strip()
            text = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.M).strip()
            data = json.loads(text)
            if isinstance(data, dict):
                data = next((v for v in data.values() if isinstance(v, list)), [data])
            out = []
            for s in data:
                th = s.get("thinking", "").strip()
                resp = s.get("response", "").strip()
                instr = s.get("instruction", "").strip()
                if not th.startswith("<think>"):
                    th = f"<think>\n{th}\n</think>"
                if instr and th and resp:
                    out.append({"instruction": instr, "thinking": th, "response": resp})
            return out
        except Exception as e:
            if attempt == max_retries - 1:
                print(f"  [error] {e}", file=sys.stderr)
                return []
            time.sleep(2 * (attempt + 1))


def to_chatml(rec, sample):
    """RAG-grounded shape: cite the record itself as the (sole) retrieved reference, matching
    the format the live app and build_train_data.py use, so this file drops straight into
    train_qwen3_unsloth.py --data_path alongside/instead of train_data.jsonl."""
    ctx = f"[Rujukan 1] Kategori: {rec['kategori']}\nSoalan: {rec['q']}\nJawapan: {rec['a']}"
    user = f"Konteks Rujukan DBP:\n{ctx}\n\nSoalan:\n{sample['instruction']}"
    assistant = f"{sample['thinking']}\n{sample['response']}"
    return {"messages": [{"role": "system", "content": RAG_SYSTEM},
                         {"role": "user", "content": user},
                         {"role": "assistant", "content": assistant}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", default="../export")
    ap.add_argument("--out", default="data/dbp_synthetic_reasoning_5k.jsonl")
    ap.add_argument("--target_samples", type=int, default=5000)
    ap.add_argument("--variants_per_record", type=int, default=2)
    ap.add_argument("--base_url", default=os.environ.get("OPENAI_BASE_URL", "http://localhost:8000/v1"))
    ap.add_argument("--api_key", default=os.environ.get("OPENAI_API_KEY", "EMPTY"))
    ap.add_argument("--model", default="Qwen/Qwen2.5-72B-Instruct", help="teacher model - should be BIGGER/stronger than the Qwen3-14B student being trained, e.g. Qwen2.5-72B-Instruct, Qwen3-235B-A22B, or DeepSeek-R1")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seed", type=int, default=3407)
    a = ap.parse_args()

    rnd = random.Random(a.seed)
    records = load_records(a.export)
    rnd.shuffle(records)
    n_records = (a.target_samples + a.variants_per_record - 1) // a.variants_per_record
    records = records[:n_records]
    print(f"loaded {len(records)} source records -> requesting {a.variants_per_record} variant(s) each "
          f"(~{len(records) * a.variants_per_record} samples target)")

    client = OpenAI(api_key=a.api_key, base_url=a.base_url)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)

    written = 0
    lock_file = open(a.out, "w", encoding="utf-8")

    def worker(rec):
        return rec, call_teacher(client, a.model, rec, a.variants_per_record, a.temperature)

    with ThreadPoolExecutor(a.workers) as ex:
        for i, (rec, samples) in enumerate(ex.map(worker, records)):
            for s in samples:
                lock_file.write(json.dumps(to_chatml(rec, s), ensure_ascii=False) + "\n")
            written += len(samples)
            if (i + 1) % 50 == 0:
                lock_file.flush()
                print(f"  {i + 1}/{len(records)} records -> {written} samples so far", flush=True)

    lock_file.close()
    print(f"done: {written} reasoning samples written to {a.out}")


if __name__ == "__main__":
    main()
