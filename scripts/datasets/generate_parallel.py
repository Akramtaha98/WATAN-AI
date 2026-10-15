"""
Generate a new DBP reasoning dataset from your existing DBP ITBM export
(CSV) using a teacher model served on the RTX 5090, and automatically
quality-filter every generated example before writing it to disk.

One command. No separate filter step. Two output files only:
    <out>            -- accepted examples, ready to push to H200
    <out>.rejected    -- rejected examples with reasons, for your own review

Usage:
    python scripts/datasets/generate_parallel.py \
        --export ../export/dbp_khidmatnasihat_clean_atomic.csv \
        --base_url http://127.0.0.1:8091/v1 \
        --model qwen2.5-32b-instruct \
        --out data/dbp_synthetic_reasoning_5k.jsonl \
        --n 500
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import re
import csv
from collections import Counter

from openai import OpenAI


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--export", required=True,
                    help="Path to the DBP clean_atomic CSV export (Kategori/Soalan/Jawapan rows)")
    p.add_argument("--base_url", required=True,
                    help="OpenAI-compatible endpoint of the teacher model, e.g. http://127.0.0.1:8091/v1")
    p.add_argument("--model", required=True,
                    help="Teacher model name as the server expects it")
    p.add_argument("--api_key", default="not-needed",
                    help="API key (local servers usually ignore this)")
    p.add_argument("--out", required=True, help="Output JSONL path (accepted examples only)")
    p.add_argument("--n", type=int, default=500, help="Number of source records to process")
    p.add_argument("--seed", type=int, default=3407)
    p.add_argument("--workers", type=int, default=64, help="Parallel requests to the server")

    p.add_argument("--min_think_chars", type=int, default=40)
    # Raised from 20 -> 120: the real DBP dataset averages 216 chars / answer
    # (median 156). Anything much shorter than that is drifting from the
    # real advisory style (direct ruling + short rule citation), so we now
    # reject it instead of letting it through.
    p.add_argument("--min_answer_chars", type=int, default=120)
    p.add_argument("--max_answer_chars", type=int, default=4000)
    p.add_argument("--min_malay_ratio", type=float, default=0.2)
    p.add_argument("--max_repeat_ratio", type=float, default=0.35)
    return p.parse_args()


# Updated to explicitly require the same length/structure as real DBP
# Khidmat Nasihat Bahasa answers: a direct ruling followed by a short
# citation of the relevant grammar/spelling/terminology rule, 2-3
# sentences, ~180-220 characters. This is the fix for the "answers too
# short" problem found in the fidelity check (generated mean was 91 chars
# vs. the real dataset's 216 chars).
TEACHER_SYSTEM = """Anda ialah pakar tatabahasa dan penasihat bahasa Melayu mengikut piawaian
Dewan Bahasa dan Pustaka (DBP). Untuk setiap rekod soalan-jawapan DBP yang diberikan, hasilkan SATU
contoh baharu dalam format JSON dengan tiga medan:
  "instruction": soalan yang serupa tetapi ditulis semula (parafrasa) berdasarkan rekod asal
  "thinking": penaakulan langkah demi langkah (dalam Bahasa Melayu) merujuk kepada rekod rujukan
  "response": jawapan akhir mengikut gaya sebenar khidmat nasihat bahasa DBP

Keperluan KETAT untuk medan "response":
  - Nyatakan hukum atau jawapan yang betul dengan jelas pada ayat pertama.
  - Ikuti dengan 1 hingga 2 ayat justifikasi ringkas yang merujuk prinsip tatabahasa, ejaan,
    atau istilah berkaitan (contohnya rujukan kepada Tatabahasa Dewan, Kamus Dewan, atau
    peraturan DBP yang berkenaan).
  - Panjang keseluruhan mestilah antara 180 hingga 220 aksara (2-3 ayat). JANGAN berikan
    jawapan ringkas sebaris sahaja tanpa penjelasan, dan JANGAN tulis esei panjang.

Balas HANYA dengan satu objek JSON sah, tiada teks lain, tiada blok markdown."""

THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
ARABIC_RE = re.compile(r"[؀-ۿ]")
MALAY_MARKERS = {
    "yang", "dan", "atau", "dalam", "ini", "itu", "ialah", "adalah", "untuk",
    "dengan", "kepada", "daripada", "oleh", "pada", "tidak", "bukan", "boleh",
    "mesti", "perlu", "kerana", "supaya", "sebagai", "seperti", "juga",
    "telah", "akan", "sudah", "belum", "kata", "ayat", "betul", "salah",
    "imbuhan", "tatabahasa", "bahasa", "melayu", "contoh", "iaitu",
}


def load_records(path, n):
    records = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            doc = row.get("document", "")
            m = re.search(
                r"Kategori\s*:\s*(.*?)\s*Soalan\s*:\s*(.*?)\s*Jawapan\s*:\s*(.*)",
                doc, re.DOTALL)
            if not m:
                continue
            kategori, soalan, jawapan = (s.strip() for s in m.groups())
            if not soalan or not jawapan:
                continue
            records.append({"kategori": kategori, "soalan": soalan, "jawapan": jawapan})
            if len(records) >= n:
                break
    return records


def to_chatml(record, generated):
    reference_block = f"[Rujukan 1] Kategori: {record['kategori']}\nSoalan: {record['soalan']}\nJawapan: {record['jawapan']}"
    user_content = f"Konteks Rujukan DBP:\n{reference_block}\n\nSoalan:\n{generated['instruction']}"
    assistant_content = f"<think>\n{generated['thinking']}\n</think>\n{generated['response']}"
    return {
        "messages": [
            {"role": "system", "content": "Anda ialah pembantu bahasa Melayu Khidmat Nasihat DBP. "
                                            "Jawab dalam Bahasa Melayu. Fikirkan dahulu di dalam "
                                            "<think>...</think>, kemudian berikan jawapan akhir yang "
                                            "jelas dan tepat."},
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": assistant_content},
        ]
    }


from langdetect import detect, LangDetectException
SEEN_QUESTIONS = set()


def check_example(ex, a):
    reasons = []

    msgs = ex["messages"]
    user_msg = next(m["content"] for m in msgs if m["role"] == "user")
    ai_msg = next(m["content"] for m in msgs if m["role"] == "assistant")

    # --- <think> block check ---
    if "<think>" not in ai_msg or "</think>" not in ai_msg:
        reasons.append("missing_think_block")
    else:
        think = ai_msg.split("<think>", 1)[1].split("</think>", 1)[0].strip()
        if len(think) < a.min_think_chars:
            reasons.append("think_too_short")

    # --- answer extraction ---
    answer = ai_msg.split("</think>", 1)[-1].strip()
    if answer.startswith("<answer>"):
        answer = answer[len("<answer>"):].strip()

    if len(answer) < a.min_answer_chars:
        reasons.append("answer_too_short")
    elif len(answer) > a.max_answer_chars:
        reasons.append("answer_too_long")

    # --- Arabic script check (still relevant for non-Jawi entries) ---
    if ARABIC_RE.search(answer):
        reasons.append("contains_arabic_script")

    # --- language check (replaces old word-ratio heuristic) ---
    try:
        lang = detect(answer)
        if lang not in ("ms", "id"):
            reasons.append(f"low_malay_content(detected={lang})")
    except LangDetectException:
        reasons.append("low_malay_content(detect_failed)")

    # --- repetition-loop check ---
    words = answer.split()
    if words:
        counts = Counter(words)
        most_common_count = counts.most_common(1)[0][1]
        if most_common_count / len(words) > a.max_repeat_ratio:
            reasons.append("repetition_loop")

    # --- duplicate question check ---
    norm_q = re.sub(r"\s+", " ", user_msg.strip().lower())
    if norm_q in SEEN_QUESTIONS:
        reasons.append("duplicate_question")
    else:
        SEEN_QUESTIONS.add(norm_q)

    return reasons


def main():
    a = parse_args()
    client = OpenAI(base_url=a.base_url, api_key=a.api_key)

    print(f">>> Loading up to {a.n} source records from {a.export}")
    records = load_records(a.export, a.n)
    print(f">>> Loaded {len(records)} records. Generating + filtering...")

    seen_questions = set()
    accepted, rejected = 0, 0
    reason_counts = Counter()

    with open(a.out, "w", encoding="utf-8") as fout, \
         open(a.out + ".rejected", "w", encoding="utf-8") as frej:

        def gen(record):
            user_prompt = (
                f"Rekod DBP:\nKategori: {record['kategori']}\n"
                f"Soalan: {record['soalan']}\nJawapan: {record['jawapan']}"
            )
            try:
                resp = client.chat.completions.create(
                    model=a.model,
                    messages=[
                        {"role": "system", "content": TEACHER_SYSTEM},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.7,
                )
                raw = resp.choices[0].message.content.strip()
                raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
                return json.loads(raw), None
            except Exception as e:
                return None, str(e)

        pool = ThreadPoolExecutor(max_workers=a.workers)
        for i, (record, (generated, err)) in enumerate(zip(records, pool.map(gen, records))):
            if err is not None:
                rejected += 1
                reason_counts["generation_or_parse_error"] += 1
                frej.write(json.dumps({"reasons": ["generation_or_parse_error"],
                                        "error": err, "record": record}, ensure_ascii=False) + "\n")
                continue

            if not all(k in generated for k in ("instruction", "thinking", "response")):
                rejected += 1
                reason_counts["missing_fields"] += 1
                frej.write(json.dumps({"reasons": ["missing_fields"], "record": record,
                                        "generated": generated}, ensure_ascii=False) + "\n")
                continue

            ex = to_chatml(record, generated)

            norm_q = re.sub(r"\s+", " ", generated["instruction"].strip().lower())
            reasons = check_example(ex, a)
            if norm_q in seen_questions:
                reasons.append("duplicate_question")
            else:
                seen_questions.add(norm_q)

            if reasons:
                rejected += 1
                for r in reasons:
                    reason_counts[r.split("(")[0]] += 1
                frej.write(json.dumps({"reasons": reasons, "example": ex}, ensure_ascii=False) + "\n")
            else:
                accepted += 1
                fout.write(json.dumps(ex, ensure_ascii=False) + "\n")

            if (i + 1) % 50 == 0:
                print(f"  ...{i+1}/{len(records)} processed | accepted={accepted} rejected={rejected}", flush=True)
                fout.flush(); frej.flush()

    total = accepted + rejected
    print("\n" + "=" * 50)
    print(f"Total processed:   {total}")
    print(f"Accepted:          {accepted} ({100*accepted/max(1,total):.1f}%) -> {a.out}")
    print(f"Rejected:          {rejected} ({100*rejected/max(1,total):.1f}%) -> {a.out}.rejected")
    print("\nRejection reason breakdown:")
    for reason, count in reason_counts.most_common():
        print(f"  {reason:30s} {count}")
    print("=" * 50)
    print(f"\nPush this file to H200: {a.out}")


if __name__ == "__main__":
    main()
