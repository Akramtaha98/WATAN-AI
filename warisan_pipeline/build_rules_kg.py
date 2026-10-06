#!/usr/bin/env python3
"""
build_rules_kg.py -- turn the Rumus Sintaksis docx into the two retrieval files used by api/main.py

    data/dbp_rules.jsonl   {"id","title","text"}          one record per rule (ALL rules, nothing held out)
    data/kg_triples.jsonl  {"s","p","o","source"}         knowledge-graph triples

Usage (same folder as docx_rules_to_sft.py):
    ~/rag_env/bin/python build_rules_kg.py --docx "Rumus Sintaksis dan Contoh.docx" \
        --out_rules ~/warisan_project/data/dbp_rules.jsonl --out_kg ~/warisan_project/data/kg_triples.jsonl
"""
from __future__ import annotations
import argparse, json, logging
from pathlib import Path

from docx_rules_to_sft import Rule, check_example, parse_docx

log = logging.getLogger("build_rules_kg")


def rule_record(r: Rule, max_examples: int = 3) -> dict:
    lines = [f"Rumus {r.rule_id} ialah pola {r.pola}: {r.formula}".strip()]
    if r.formula:
        lines.append("Tanda ? bermaksud sifar atau satu kali, * bermaksud sifar atau lebih kali, "
                     "dan { } menandakan binaan frasa.")
    for ex in r.examples[:max_examples]:
        s = f"Contoh ayat: {ex.sentence}"
        if ex.breakdown and not check_example(ex):          # only trustworthy breakdown tables
            s += " | Pecahan: " + "; ".join(f"{u} = {c}" for u, c in ex.breakdown)
        lines.append(s)
    return {"id": r.rule_id, "title": f"{r.rule_id} ({r.pola})", "text": " ".join(lines)}


def rule_triples(r: Rule) -> list[dict]:
    t = []
    add = lambda s, p, o, src=r.rule_id: t.append({"s": s, "p": p, "o": o, "source": src}) if s and o else None
    add(r.rule_id, "mempunyai pola", r.pola)
    add(r.rule_id, "mempunyai rumus", r.formula)
    add(r.pola, "mengandungi rumus", r.rule_id)
    for ex in r.examples:
        add(ex.sentence, "mengikut rumus", r.rule_id)
        add(r.rule_id, "mempunyai contoh ayat", ex.sentence)
        if ex.breakdown and not check_example(ex):
            for unsur, kelas in ex.breakdown:
                add(unsur, f"ialah (dalam contoh bagi {r.rule_id})", kelas)
    return t


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", required=True)
    ap.add_argument("--out_rules", default="dbp_rules.jsonl")
    ap.add_argument("--out_kg", default="kg_triples.jsonl")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    rules = parse_docx(Path(a.docx))
    recs = [rule_record(r) for r in rules]
    trip = [x for r in rules for x in rule_triples(r)]
    for path, rows in ((a.out_rules, recs), (a.out_kg, trip)):
        p = Path(path).expanduser(); p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        log.info("wrote %d rows -> %s", len(rows), p)
    log.info("rule ids: %s", ", ".join(r.rule_id for r in rules))


if __name__ == "__main__":
    main()
