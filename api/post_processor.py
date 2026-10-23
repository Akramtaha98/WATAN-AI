"""Strict extractive faithfulness and task coverage checks.

This deliberately rejects unsupported paraphrases. It proves lexical support for
complete units, not that a source is true, current or applicable to every person.
Do not use token overlap as semantic entailment or delete unsupported sentences
silently: a changed qualification can invert an otherwise grounded answer.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence

from api.response_guards import InvalidResponse, clean_and_validate_response
from api.system_prompts import INFORMATION_NOT_SPECIFIED, task_contract
from api.intent_reranker import task_content


class ResponseValidationError(ValueError):
    """Incomplete or unsupported answer; do not serve or cache the candidate."""


_PRESENTATION_LABELS = frozenset({"petikan jawapan daripada arkib dbp:"})
_PREFIX = re.compile(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+|#{1,6}\s+)?")


def _normalize(text: str) -> str:
    # Paired emphasis and terminal full stops/semicolons are presentation only.
    # Preserve word order, case, numbers, negation and every qualification.
    text = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", text)
    return " ".join(unicodedata.normalize("NFKC", text).split()).rstrip(".;")


def evidence_units(text: str) -> list[str]:
    """Full sentences, semicolon clauses and list items; never arbitrary substrings."""
    units: list[str] = []
    for line in text.splitlines():
        line = _PREFIX.sub("", line).strip()
        for unit in re.split(r"(?<=[.!?؟;؛])\s+", line):
            unit = unit.strip()
            if unit and _normalize(unit).casefold() not in _PRESENTATION_LABELS:
                units.append(unit)
    return units


def authoritative_context(contexts: Sequence[Mapping[str, object]]) -> str:
    """Exclude archive user questions; expose only the recorded official answer."""
    passages: list[str] = []
    for context in contexts:
        text = str(context.get("snippet", context.get("text", "")))
        if context.get("reference_type") in ("archive_lookup", "dbp_archive") or (
                re.search(r"\bSoalan\s*:", text, re.I) and re.search(r"\bJawapan\s*:", text, re.I)):
            answers = re.findall(r"\bJawapan\s*:\s*(?:-\s*)?([\s\S]*?)(?=\bSoalan\s*:|$)", text, re.I)
            if not answers:
                continue
            text = "\n\n".join(answer.strip() for answer in answers)
        if context.get("kind") == "rule" and str(context.get("id", "")).startswith("reviewed-"):
            # Only the server-owned reviewed grammar pack declares these examples.
            # Do not strip "Contoh:" from arbitrary administrative/document evidence.
            text = re.sub(r"(^|(?<=[.!?])\s+)Contoh\s*:\s*", lambda m: m.group(1), text, flags=re.I | re.M)
        if text.strip():
            passages.append(text.strip())
    return "\n\n".join(passages)


def validate_and_clean_response(response_text: str, retrieved_context: str) -> str:
    """Remove empty formatting artifacts; reject unsupported complete answer units.

    Call on the answer BODY, before server-added citations and AFTER polishing.
    Exact refusal text is accepted. Errors must become an abstention/clarification
    in the handler, never a partially stripped answer. No model calls occur here.
    """
    if not isinstance(retrieved_context, str):
        raise TypeError("retrieved_context must be text")
    try:
        cleaned = clean_and_validate_response(response_text)
    except (InvalidResponse, TypeError) as exc:
        raise ResponseValidationError("Incomplete response structure") from exc
    if cleaned == INFORMATION_NOT_SPECIFIED:
        return cleaned
    if not retrieved_context.strip():
        raise ResponseValidationError("Missing evidence")
    evidence = {_normalize(unit) for unit in evidence_units(retrieved_context)}
    claims = evidence_units(cleaned)
    if not claims or any(_normalize(claim) not in evidence for claim in claims):
        raise ResponseValidationError("Answer contains a non-extractive or unsupported claim")
    return cleaned


def _example_count(question: str) -> int:
    if re.search(r"مثالين|مثالان", question):
        return 2
    match = re.search(r"\b(\d+|dua|two|tiga|three|satu|one)\s+(?:contoh|examples?)", question, re.I)
    if not match:
        return 1
    raw = match.group(1).casefold()
    return int(raw) if raw.isdigit() else {"dua":2,"two":2,"tiga":3,"three":3,"satu":1,"one":1}[raw]


def validate_task_alignment(question: str, answer: str) -> None:
    """Reject obvious task mismatch and enforce the reviewed comparison example quota."""
    contract = task_contract(question)
    if contract.administrative and not task_content(answer, contract):
        raise ResponseValidationError("Requested administrative task is not answered")
    if contract.examples and re.search(r"\bialah\b", question, re.I) and re.search(r"\badalah\b", question, re.I):
        if contract.explanation and not any(re.search(r"\b(?:hadir|digunakan|berfungsi)\b", unit,re.I)
                for unit in evidence_units(answer)):
            raise ResponseValidationError("Explanation requested but only examples supplied")
        count = _example_count(question)
        for term in ("ialah", "adalah"):
            examples = [unit for unit in evidence_units(answer) if re.search(r"\S+\s+" + term + r"\s+\S+", unit, re.I)
                        and not re.search(r"\b(?:hadir|digunakan|tidak mengikuti|salah)\b", unit, re.I)]
            if len({_normalize(example).casefold() for example in examples}) != count:
                raise ResponseValidationError("Requested example count is not satisfied")


def reviewed_comparison_examples(question: str, contexts: Sequence[Mapping[str, object]]) -> str | None:
    """Select already-reviewed examples verbatim; never synthesize new grammar claims."""
    if not task_contract(question).examples or not all(re.search(r"\b" + term + r"\b", question, re.I) for term in ("ialah", "adalah")):
        return None
    examples: list[str] = []
    explanations: list[str] = []
    for context in contexts:
        if context.get("kind") != "rule" or not str(context.get("id", "")).startswith("reviewed-"):
            continue
        text = str(context.get("snippet", context.get("text", "")))
        parts = re.split(r"\bContoh\s*:\s*", text, maxsplit=1, flags=re.I)
        if len(parts) != 2:
            continue
        for unit in evidence_units(parts[0]):
            if unit not in explanations:
                explanations.append(unit)
        for unit in evidence_units(parts[1]):
            if re.search(r"\b(?:salah|tidak mengikuti|bukan)\b", unit, re.I) or unit.startswith(("'", '"', "‘", "“")):
                continue
            if any(re.search(r"\S+\s+" + term + r"\s+\S+", unit, re.I) for term in ("ialah", "adalah")) and unit not in examples:
                examples.append(unit)
    count = _example_count(question)
    chosen = [unit for term in ("ialah", "adalah")
              for unit in [e for e in examples if re.search(r"\S+\s+" + term + r"\s+\S+", e, re.I)][:count]]
    answer = "\n".join(f"{index}. {unit}" for index, unit in enumerate(chosen, 1))
    if task_contract(question).explanation:
        answer = "\n\n".join([" ".join(explanations), answer])
    try:
        validate_task_alignment(question, answer)
        return validate_and_clean_response(answer, authoritative_context(contexts))
    except ResponseValidationError:
        return None


_ATTRIBUTE_REQUEST = re.compile(
    r'\b(?:edisi|edition|halaman|page|isbn|bayaran|fees?|caj|tarikh|date|tahun terbit)\b'
    r'|(?:طبعة|رسوم|تاريخ)', re.I)


def requests_specific_attribute(question: str) -> bool:
    return bool(_ATTRIBUTE_REQUEST.search(question))


def reviewed_rule_answer(question: str, contexts: Sequence[Mapping[str, object]]) -> str | None:
    """Quote complete server-reviewed rules; never answer an extra attribute task.

    This restores useful rules when a model adds an unsupported book edition or
    paraphrases too freely. It does not loosen the evidence acceptance threshold.
    """
    if requests_specific_attribute(question) or task_contract(question).administrative:
        return None
    if task_contract(question).examples and all(re.search(r'\b'+term+r'\b',question,re.I) for term in ('ialah','adalah')):
        return reviewed_comparison_examples(question, contexts)
    if re.search(r'\bcontoh',question,re.I):
        return None  # Explicit open-ended quotas need semantic/model task review.
    rows = [c for c in contexts if c.get('kind') == 'rule'
            and str(c.get('id', '')).startswith('reviewed-')]
    if not rows:
        return None
    from api.source_policy import source_matches_query
    rows = [c for c in rows if source_matches_query(question, c)]
    if not rows:
        return None
    text = authoritative_context(rows)
    # A closed rule can answer spelling/preposition tasks as well as copulas.
    # Do not reuse a generic rule for a new quoted entity or named article that
    # the reviewed evidence does not cover. Space-only spelling differences are
    # the task itself, so compare normalized forms for this coverage screen.
    quoted = re.findall(r"['\"‘]([^'\"’\n]{1,160})['\"’]", question)
    compact = lambda value: re.sub(r"[^\w]", "", value.casefold())
    if any(compact(term) not in compact(text + " " + " ".join(str(c.get("title", "")) for c in rows)) for term in quoted):
        return None
    # Preserve every exception/wrong-example warning; do not cherry-pick clauses.
    try:
        return validate_and_clean_response(text, text)
    except ResponseValidationError:
        return None


def complete_official_answer(contexts: Sequence[Mapping[str, object]]) -> str | None:
    """Render whole registered sections, including source category/qualifiers."""
    from api.intent_reranker import PASSPORT_SOURCE
    if not contexts or any(c.get('reference_type') != 'official_complete_section'
            or c.get('url') != PASSPORT_SOURCE
            or not str(c.get('id', '')).startswith('official-passport-') for c in contexts):
        return None
    blocks = []
    grouped: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for context in contexts:
        lines = str(context.get('snippet', '')).splitlines()
        original = str(context.get('source_snippet', context.get('snippet',''))).splitlines()
        if len(lines) < 3 or any(line not in original for line in lines):
            return None
        key = (lines[0], tuple(lines[2:]))
        if lines[1] not in grouped.setdefault(key, []):
            grouped[key].append(lines[1])
    for (category, body), headings in grouped.items():
        rendered = ['### '+category] + ['### '+heading for heading in headings]
        rendered += ['- '+line if re.match(r'^[a-z][)]\s',line) else line for line in body]
        blocks.append('\n'.join(rendered))
    text = '\n\n'.join(blocks)
    # Some complete official list items end in a semicolon. Keep all words and
    # qualifications, replacing only that terminal separator with a full stop.
    if text.endswith(';'):
        text = text[:-1] + '.'
    try:
        return validate_and_clean_response(text, authoritative_context(contexts))
    except ResponseValidationError:
        return None


_REFERENCE_SECTION = re.compile(r'(?ims)^\s*(?:#{1,6}\s*)?(?:rujukan|bibliografi|references|senarai sumber)\s*:?[ \t]*\n.*$')
_BIBLIOGRAPHY = re.compile(r"(?im)(?:\b(?:menurut|rujuk|lihat)\s+[^.!?\n]{1,100}\(\s*(?:19|20)\d{2}\s*\)[^.!?\n]*(?:[.!?]|$)|\b(?:buku|karya)\s+['\"“][^'\"”\n]+['\"”][^.!?\n]*(?:[.!?]|$)|^[^\n]{1,100}\(\s*(?:19|20)\d{2}\s*\)\.[^\n]*)")


def strip_unverified_references(text: str, metadata=()) -> str:
    """Drop synthetic bibliography spans, retaining only metadata-attested spans.

    This is a presentation backstop, not proof of factual support. Candidate
    generation paths separately reject unverified bibliography before review.
    """
    text = _REFERENCE_SECTION.sub('', str(text))
    verified = ' '.join(str(c.get(k, '')) for c in metadata for k in ('title','author','published_at','date','year'))
    def keep(match):
        words = re.findall(r'[^\W_]+', match.group().casefold())
        return match.group() if verified and all(w in verified.casefold() for w in words if w not in {'menurut','rujuk','lihat','buku','karya'}) else ''
    return _BIBLIOGRAPHY.sub(keep, text).strip()


def has_unverified_references(text: str, metadata=()) -> bool:
    return strip_unverified_references(text, metadata) != text.strip()
