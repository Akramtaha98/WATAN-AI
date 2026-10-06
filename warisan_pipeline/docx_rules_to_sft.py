#!/usr/bin/env python3
"""
docx_rules_to_sft.py  -  Turn "Rumus Sintaksis dan Contoh" (WaRiSAN Melayu) into SFT data.

Reads the Word file (24 syntax formulas RSAFN1 ... RSAFSN4, each with ~3 example
sentences, their grammatical breakdown tables and the source of each sentence)
and writes training pairs in the SAME schema as dbp5k_train.jsonl:

    {"messages": [system, user, assistant]}
    assistant = "<think>\\n...\\n</think>\\n{answer}"

Everything in the <think> block and the answer is built deterministically from the
document (no LLM generation, so no invented grammar).

Usage:
    python docx_rules_to_sft.py --docx Rumus_Sintaksis_dan_Contoh.docx \
        --out_train rumus_sft_train.jsonl --out_val rumus_sft_val.jsonl --val_frac 0.1
    # parse check only (no output files):
    python docx_rules_to_sft.py --docx ... --dry_run

Requires: python-docx  (pip install python-docx)
"""
from __future__ import annotations

import argparse
import json
import logging
import random
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

log = logging.getLogger("rumus")

SYSTEM_PROMPT = ("Anda ialah WARISAN, pembantu bahasa Melayu berautoriti yang mematuhi sepenuhnya "
                 "piawaian Tatabahasa Dewan dan Kamus Dewan (DBP).")

# ----------------------------------------------------------------------------- parsing
HEADING_RE = re.compile(r"^(RSAF[A-Z]+)\s*(\d*)\s*$")
HEADING_WITH_FORMULA_RE = re.compile(r"^(RSAF[A-Z]+)\s*(\d+)\s*(\{.*)$")
POLA_RE = re.compile(r"^FN\s*\+\s*F[A-Za-z]+\s*$")
CONTOH_RE = re.compile(r"^Contoh\s*\d+\s*(.*)$", re.I)
LABEL_RE = re.compile(r"^(Item rumus telibat|Rumus yang digunakan dalam ayat)\s*:?\s*$", re.I)
PECAHAN_RE = re.compile(r"^Pecahan Rumus\s*:?\s*$", re.I)
SECTION_START = "Regular Expressions"

POLA_NAMES = {
    "RSAFN": "FN + FN (Frasa Nama + Frasa Nama)",
    "RSAFK": "FN + FK (Frasa Nama + Frasa Kerja)",
    "RSAFA": "FN + FA (Frasa Nama + Frasa Adjektif)",
    "RSAFSN": "FN + FSN (Frasa Nama + Frasa Sendi Nama)",
}

ITEM_GLOSSARY = {
    "K.Bil": "Kata Bilangan", "P.Bil": "Penjodoh Bilangan", "K.Gel": "Kata Gelaran", "KN": "Kata Nama",
    "K.Penerang": "Kata Penerang", "K.Penentu": "Kata Penentu", "KKT": "Kata Kerja Transitif",
    "Obj": "Objek", "F.Komp": "Frasa Komplemen", "K.Bantu": "Kata Bantu", "F.Ket": "Frasa Keterangan",
    "KKTT": "Kata Kerja Tak Transitif", "F.Pel": "Frasa Pelengkap", "KA": "Kata Adjektif",
    "K.Penguat": "Kata Penguat", "KSN": "Kata Sendi Nama", "FN": "Frasa Nama", "K.Arh": "Kata Arah",
    "K.Pemeri": "Kata Pemeri", "KKDT": "Kata Kerja Dwitransitif", "K.P": "Kata Penguat",
}


@dataclass
class Example:
    sentence: str = ""
    source: str = ""
    sequence: str = ""
    breakdown: list[tuple[str, str]] = field(default_factory=list)  # (unsur, pengelasan)

    def usable(self) -> bool:
        return bool(self.sentence) and len(self.sentence.split()) >= 3


_CANON = {
    "kata nama": "kn", "kn": "kn", "k.bilangan": "kbil", "k.bil": "kbil", "kata bilangan": "kbil",
    "p.bilangan": "pbil", "p.bil": "pbil", "penjodoh bilangan": "pbil", "k.gelaran": "kgel", "k.gel": "kgel",
    "k.penerang": "kpen", "penerang": "kpen", "k.penentu": "kpent", "penentu": "kpent",
    "kata kerja transitif": "kkt", "kkt": "kkt", "kata kerja tak transitif": "kktt", "kktt": "kktt",
    "objek": "obj", "obj": "obj", "f.komplemen": "fkomp", "f.komp": "fkomp", "frasa komplemen": "fkomp",
    "kata bantu": "kbantu", "k.bantu": "kbantu", "f.keterangan": "fket", "f.ket": "fket", "frasa keterangan": "fket",
    "f.pelengkap": "fpel", "f.pel": "fpel", "frasa pelengkap": "fpel", "kata adjektif": "ka", "ka": "ka",
    "k.penguat": "kpenguat", "kata penguat": "kpenguat", "k.p": "kpenguat", "kata pemeri": "kpemeri",
    "k.pemeri": "kpemeri", "kata sendi nama": "ksn", "ksn": "ksn", "frasa nama": "fn", "fn": "fn",
    "k.arah": "karh", "k.arh": "karh", "kata arah": "karh", "kata kerja dwitransitif": "kkdt", "kkdt": "kkdt",
}


def _canon(label: str) -> str:
    """Normalise a grammatical label; tolerate spacing/typos such as 'K. Bilangan', 'KTT', 'F.Komplimen'."""
    import difflib
    k = label.strip().lower()
    k = re.sub(r"\(.*?\)|_[a-z]\b", "", k)            # drop '(a)' / '_a' suffixes
    k = re.sub(r"\s*\.\s*", ".", k).strip(".")        # 'k. bilangan' -> 'k.bilangan', 'k..penentu' -> 'k.penentu'
    k = re.sub(r"\s+", " ", k)
    if k in _CANON:
        return _CANON[k]
    close = difflib.get_close_matches(k, list(_CANON), n=1, cutoff=0.8)
    return _CANON[close[0]] if close else k


def check_example(ex: "Example") -> str:
    """Return '' if the breakdown table agrees with the item sequence, else a reason."""
    if not ex.breakdown or not ex.sequence:
        return ""
    seq = [_canon(x) for x in ex.sequence.split("+") if x.strip()]
    tab = [_canon(c) for _, c in ex.breakdown]
    if len(seq) != len(tab):
        return f"jadual ada {len(tab)} baris tetapi urutan rumus ada {len(seq)} item"
    bad = [f"{u!r}: jadual={c!r} vs rumus={s_}" for (u, c), t, s_ in zip(ex.breakdown, tab, seq) if t != s_]
    return "; ".join(bad[:3]) if bad else ""


@dataclass
class Rule:
    rule_id: str
    pola: str = ""
    formula: str = ""
    examples: list[Example] = field(default_factory=list)

    @property
    def family(self) -> str:
        m = re.match(r"(RSAF[A-Z]+)", self.rule_id)
        return m.group(1) if m else ""


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace(" ", " ")).strip()


def iter_blocks(path: Path) -> Iterator[tuple[str, object]]:
    """Yield ('p', text) / ('t', rows) in document order."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(path))
    for child in d.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            txt = _clean(Paragraph(child, d).text)
            if txt:
                yield "p", txt
        elif tag == "tbl":
            tbl = Table(child, d)
            rows = [[_clean(c.text) for c in r.cells] for r in tbl.rows]
            yield "t", rows


def _is_sequence(txt: str) -> bool:
    """'Kata Nama + K.Penerang + K.Penentu + ...' style line (a rule-item sequence)."""
    parts = [p.strip() for p in txt.split("+")]
    if len(parts) < 3:
        return False
    return all(0 < len(p) <= 32 for p in parts) and not txt.rstrip().endswith(".")


def parse_docx(path: Path) -> list[Rule]:
    blocks = list(iter_blocks(path))
    start = next((i for i, (k, v) in enumerate(blocks) if k == "p" and str(v).startswith(SECTION_START)), -1)
    if start < 0:
        raise SystemExit("Could not find the 'Regular Expressions (Regex)' section - is this the right file?")
    rules: list[Rule] = []
    rule: Rule | None = None
    ex: Example | None = None
    pola = ""
    expect = None  # None | 'sequence' | 'table'
    pending_sentence_ok = False

    def flush():
        nonlocal ex
        if rule is not None and ex is not None and ex.usable():
            rule.examples.append(ex)
        ex = None

    for kind, val in blocks[start + 1:]:
        if kind == "t":
            if ex is not None and not ex.breakdown:
                rows = [r for r in val if len(r) >= 2 and r[0] and r[1]]
                if rows and rows[0][0].lower().startswith("unsur"):
                    rows = rows[1:]
                ex.breakdown = [(r[0], r[1]) for r in rows]
            expect = None
            continue

        txt = str(val)
        if POLA_RE.match(txt):
            pola = txt
            continue
        m = HEADING_WITH_FORMULA_RE.match(txt)
        m2 = HEADING_RE.match(txt)
        if m or m2:
            flush()
            mm = m or m2
            rule = Rule(rule_id=f"{mm.group(1)}{mm.group(2)}", pola=pola)
            rules.append(rule)
            if m:
                rule.formula = _clean(m.group(3))
            expect, pending_sentence_ok = None, False
            continue
        if rule is None:
            continue
        if not rule.formula and txt.startswith("{"):
            rule.formula = txt
            pending_sentence_ok = True      # example 1 may follow without a "Contoh 1" marker
            continue
        mc = CONTOH_RE.match(txt)
        if mc:
            flush()
            ex = Example()
            expect, pending_sentence_ok = None, False
            if mc.group(1).strip():
                ex.sentence = mc.group(1).strip()
            continue
        if LABEL_RE.match(txt):
            expect = "sequence"
            continue
        if PECAHAN_RE.match(txt):
            expect = "table"
            continue
        if expect == "sequence" and ex is not None:
            ex.sequence = txt
            expect = None
            continue
        if _is_sequence(txt):
            if ex is None:
                ex = Example()
            if not ex.sequence:
                ex.sequence = txt
            continue
        # plain text: sentence first, then its source
        if ex is None and pending_sentence_ok:
            ex = Example()
        if ex is not None:
            if not ex.sentence:
                ex.sentence = txt
            elif not ex.source and len(txt) < 200:
                ex.source = txt
    flush()
    return rules


# ----------------------------------------------------------------------------- SFT builders
def _gloss(seq: str) -> str:
    return seq


def _answer_breakdown(rule: Rule, ex: Example) -> str:
    lines = [f"Ayat \"{ex.sentence}\" mengikut rumus {rule.rule_id}."]
    if rule.formula:
        lines.append(f"Rumus: {rule.formula}")
    if ex.sequence:
        lines.append(f"Item rumus yang terlibat: {ex.sequence}")
    if ex.breakdown:
        lines.append("Pecahan unsur:")
        lines += [f"- {u} = {c}" for u, c in ex.breakdown]
    return "\n".join(lines)


def _think_for(rule: Rule, ex: Example | None = None) -> str:
    fam = POLA_NAMES.get(rule.family, rule.pola or "binaan asas ayat")
    t = [f"Soalan ini berkaitan binaan sintaksis Bahasa Melayu. Rumus {rule.rule_id} tergolong dalam pola {fam}."]
    if rule.formula:
        t.append(f"Struktur rumus: {rule.formula}")
    t.append("Tanda ? bermaksud sifar atau satu kali, * bermaksud sifar atau lebih kali, dan { } menandakan binaan frasa.")
    if ex is not None and ex.sequence:
        t.append(f"Padankan setiap unsur ayat dengan item rumus: {ex.sequence}.")
    return " ".join(t)


def _msg(user: str, think: str, answer: str) -> dict:
    return {"messages": [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
        {"role": "assistant", "content": f"<think>\n{think}\n</think>\n{answer}"},
    ]}


def build_pairs(rules: list[Rule], rng: random.Random) -> list[tuple[str, dict]]:
    """Return (rule_id, record) pairs; rule_id lets the caller split by rule (no leakage)."""
    out: list[tuple[str, dict]] = []
    for r in rules:
        if not r.formula:
            continue
        pola = POLA_NAMES.get(r.family, r.pola)

        # 1. formula question
        ans = (f"Rumus {r.rule_id} ialah pola {pola}: {r.formula}\n"
               "Tanda ? bermaksud sifar atau satu kali, * bermaksud sifar atau lebih kali, "
               "dan { } menandakan binaan frasa.")
        if r.examples:
            ans += f"\nContoh ayat: {r.examples[0].sentence}"
        out.append((r.rule_id, _msg(f"Apakah rumus binaan sintaksis {r.rule_id} dalam Bahasa Melayu?",
                                    _think_for(r), ans)))

        # 2. example-request question
        if r.examples:
            exs = r.examples[:3]
            ans = f"Contoh ayat yang mengikut rumus {r.rule_id}:\n" + "\n".join(f"{i}. {e.sentence}" for i, e in enumerate(exs, 1))
            out.append((r.rule_id, _msg(f"Berikan contoh ayat Bahasa Melayu yang mengikut rumus {r.rule_id}.",
                                        _think_for(r), ans)))

        # 3. per-example analysis questions
        for e in r.examples:
            if check_example(e):
                continue            # table disagrees with its own formula: do NOT train on it
            if not (e.sequence or e.breakdown):
                continue
            q = rng.choice([
                f"Analisis binaan sintaksis ayat ini: {e.sentence}",
                f"Rumus sintaksis manakah yang digunakan dalam ayat berikut? \"{e.sentence}\"",
                f"Huraikan unsur-unsur ayat ini mengikut rumus sintaksis Bahasa Melayu: {e.sentence}",
            ])
            out.append((r.rule_id, _msg(q, _think_for(r, e), _answer_breakdown(r, e))))
    return out


# ----------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--docx", required=True)
    ap.add_argument("--out_train", default="rumus_sft_train.jsonl")
    ap.add_argument("--out_val", default="rumus_sft_val.jsonl")
    ap.add_argument("--val_frac", type=float, default=0.1, help="fraction of RULES held out for validation")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--dry_run", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    rules = parse_docx(Path(a.docx))
    n_ex = sum(len(r.examples) for r in rules)
    log.info("parsed %d rules, %d example sentences", len(rules), n_ex)
    for r in rules:
        flags = sum(1 for e in r.examples if e.breakdown), sum(1 for e in r.examples if e.sequence)
        log.info("  %-9s examples=%d  with_table=%d  with_sequence=%d  formula=%s",
                 r.rule_id, len(r.examples), flags[0], flags[1], "yes" if r.formula else "NO")
    flagged = [(r.rule_id, e.sentence, check_example(e)) for r in rules for e in r.examples if check_example(e)]
    log.info("flagged %d example(s) whose breakdown table disagrees with its formula sequence", len(flagged))
    with open("rumus_flagged.txt", "w", encoding="utf-8") as f:
        f.write("Contoh yang jadual pecahannya tidak selari dengan urutan rumus (semak dengan penyedia dokumen):\n\n")
        for rid, sent, why in flagged:
            f.write(f"[{rid}] {sent}\n    -> {why}\n")
    if a.dry_run:
        return

    rng = random.Random(a.seed)
    pairs = build_pairs(rules, rng)
    ids = sorted({rid for rid, _ in pairs})
    rng.shuffle(ids)
    n_val = max(1, round(len(ids) * a.val_frac))
    val_ids = set(ids[:n_val])
    train = [rec for rid, rec in pairs if rid not in val_ids]
    val = [rec for rid, rec in pairs if rid in val_ids]
    for path, recs in ((a.out_train, train), (a.out_val, val)):
        with open(path, "w", encoding="utf-8") as f:
            for rec in recs:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    log.info("wrote %d train (%s) and %d val (%s); val rules held out: %s",
             len(train), a.out_train, len(val), a.out_val, sorted(val_ids))


if __name__ == "__main__":
    main()
