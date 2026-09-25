"""
Generate a new DBP reasoning dataset from your existing DBP ITBM export
(CSV) using a teacher model served on the RTX 5090, and automatically
quality-filter every generated example before writing it to disk.

One command. No separate filter step. Two output files only:
    <out>            -- accepted examples, ready to push to H200
    <out>.rejected    -- rejected examples with reasons, for your own review

Usage:
    python generate_filtered_dataset.py \
        --export ../export/dbp_khidmatnasihat_clean_atomic.csv \
        --base_url http://127.0.0.1:8091/v1 \
        --model qwen2.5-32b-instruct \
        --out data/dbp_synthetic_reasoning_5k.jsonl \
        --n 500
"""
import argparse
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

    p.add_argument("--min_think_chars", type=int, default=40)
    p.add_argument("--min_answer_chars", type=int, default=20)
    p.add_argument("--max_answer_chars", type=int, default=4000)
    p.add_argument("--min_malay_ratio", type=float, default=0.5)
    p.add_argument("--max_repeat_ratio", type=float, default=0.35)
    return p.parse_args()


TEACHER_SYSTEM = """Anda ialah pakar tatabahasa dan penasihat bahasa Melayu mengikut piawaian
Dewan Bahasa dan Pustaka (DBP). Untuk setiap rekod soalan-jawapan DBP yang diberikan, hasilkan SATU
contoh baharu dalam format JSON dengan tiga medan:
  "instruction": soalan yang serupa tetapi ditulis semula (parafrasa) berdasarkan rekod asal
  "thinking": penaakulan langkah demi langkah (dalam Bahasa Melayu) merujuk kepada rekod rujukan
  "response": jawapan akhir yang jelas dan tepat, konsisten dengan piawaian DBP

Balas HANYA dengan satu objek JSON sah, tiada teks lain, tiada blok markdown."""

THINK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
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


def check_example(ex, a):
    reasons = []
    messages = ex["messages"]
    assistant_msg = next(m["content"] for m in messages if m["role"] == "assistant")

    think_match = THINK_RE.search(assistant_msg)
    if not think_match:
        return ["missing_think_block"]
    think_text = think_match.group(1).strip()
    answer_text = assistant_msg[think_match.end():].strip()

    if len(think_text) < a.min_think_chars:
        reasons.append("think_too_short")
    if len(answer_text) < a.min_answer_chars:
        reasons.append("answer_too_short")
    if len(answer_text) > a.max_answer_chars:
        reasons.append("answer_too_long")
    if not answer_text:
        reasons.append("empty_answer")
        return reasons

    if ARABIC_RE.search(answer_text):
        reasons.append("contains_arabic_script")

    words = re.findall(r"[a-zA-Z]+", answer_text.lower())
    if words:
        malay_hits = sum(1 for w in words if w in MALAY_MARKERS)
        malay_ratio = malay_hits / max(1, min(len(words), 40))
        if malay_ratio < a.min_malay_ratio and len(words) > 15:
            reasons.append("low_malay_content")

        counts = Counter(words)
        most_common_word, most_common_count = counts.most_common(1)[0]
        if most_common_count / len(words) > a.max_repeat_ratio and len(words) > 20:
            reasons.append(f"repetition_loop({most_common_word})")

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

        for i, record in enumerate(records):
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
                generated = json.loads(raw)
            except Exception as e:
                rejected += 1
                reason_counts["generation_or_parse_error"] += 1
                frej.write(json.dumps({"reasons": ["generation_or_parse_error"],
                                        "error": str(e), "record": record}, ensure_ascii=False) + "\n")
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
                print(f"  ...{i+1}/{len(records)} processed | accepted={accepted} rejected={rejected}")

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