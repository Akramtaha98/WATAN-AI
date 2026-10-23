"""Bounded standalone-question resolution before embeddings/cache/retrieval."""
from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Mapping
from typing import Protocol

from api.system_prompts import CONTEXTUALIZER_SYSTEM, task_contract


class ContextualizationError(ValueError):
    """No reliable standalone question; return clarification, never retrieve."""


class ContextualizerClient(Protocol):
    async def complete(self, messages: list[dict[str, str]]) -> str: ...


class ChatClient(Protocol):
    async def chat(self, models: list[str], messages: list[dict[str, str]],
                   thinking: bool) -> tuple[str, str]: ...


class VLLMContextualizer:
    """Adapter for the project's VLLMClient (model selection stays server-side)."""
    def __init__(self, client: ChatClient, model: str) -> None:
        self.client, self.model = client, model

    async def complete(self, messages: list[dict[str, str]]) -> str:
        text, _ = await self.client.chat([self.model], messages, False)
        return text


_QUOTES = re.compile(r'''["“‘'«]([^"”’'»\n]{1,2000})["”’'»]''')
_DEPENDENT = re.compile(
    r"\b(?:untuk setiap satu|bagi setiap satu|yang manakah|yang mana|yang tadi|yang pertama|yang kedua|"
    r"contoh lagi|contoh pula|itu|tersebut|tadi|each one|each of them|that one|those)\b"
    r"|(?:لكل منهما|لكل منها|أمثلة أخرى)", re.I,
)
_BARE_REQUEST = re.compile(
    r"^(?:beri(?:kan|lah)?|bagi(?:kan)?|give|provide)\s+"
    r"(?:(?:satu|dua|tiga|one|two|three|\d+)\s+)?(?:contoh(?:\s+ayat)?|examples?)"
    r"(?:\s+(?:lagi|pula|untuk setiap satu|bagi setiap satu|for each))?[.!?]*$", re.I,
)
_STOP = frozenset('apa apakah bagaimana berikan beri contoh examples give provide untuk bagi setiap satu each them the of and dan dengan antara perbezaan beza maksud ini itu lagi pula tersebut tadi which what explain please sila boleh can you question soalan ayat istilah perkataan bagi pada tentang'.split())
_ALLOWED_REWRITE = _STOP | frozenset('semula lengkap secara kata pemeri bandingkan penggunaan dokumen diperlukan required documents syarat permohonan requirements application service contohkan dua two tiga three one satu per each term sentence sentences bentuk maksudnya'.split())


def requires_context(query: str) -> bool:
    if not isinstance(query, str):
        raise TypeError("current_query must be text")
    # Parse supplied targets before interpreting demonstratives as history references.
    from api.provided_context import passage_task
    if passage_task(query) is not None:
        return False
    correction = re.match(r"^\s*(?:betulkan|semak|sunting|baiki|perbetulkan)\b[^:\n]{0,200}:\s*(.+)$", query, re.I | re.S)
    if correction and len(re.findall(r"[^\W_]+", correction.group(1))) >= 3:
        return False
    change = re.match(r"^(?:sekarang[, ]+)?(?:abaikan|lupakan)\s+topik\s+(?:tadi|sebelum ini)[.!?;]\s*(.+)$", query.strip(), re.I)
    if change and not requires_context(change.group(1)):
        return False
    # Demonstratives inside a complete hypothetical/reporting clause refer to
    # that supplied clause, not necessarily to an earlier conversation turn.
    if re.match(r"^(?:apabila|sekiranya|jika)\b", query.strip(), re.I) and len(query.split()) >= 12:
        return False
    # A full multiple-choice exercise supplies its own context; demonstratives
    # inside the quoted sentence ("peserta itu") do not refer to chat history.
    if re.search(r"\bA\s*[.)].+\bB\s*[.)].+\bC\s*[.)]", query, re.I | re.S):
        return False
    # A supplied sentence can be referenced again within the same question.
    # Keep genuine references to earlier turns dependent, even with a quotation.
    quoted=_QUOTES.findall(query)
    if len(quoted)==1 and len(quoted[0].split())>=3 and re.search(r"\b(?:ayat|petikan|teks)\s+['\"‘“]",query,re.I):
        outside=_QUOTES.sub('',query)
        outside=re.sub(r'\b(?:ayat|petikan|teks)\s+(?:itu|ini|tersebut)\b','',outside,flags=re.I)
        if not _DEPENDENT.search(outside):
            return False
    # Standalone definitions and explicitly named terms must not become false follow-ups.
    if re.search(r"^(?:apa|apakah|siapa|siapakah)\s+(?:itu|ialah|maksud)\s+(?!(?:yang|tadi|itu|tersebut)\b)\S", query, re.I):
        return False
    if re.search(r"(?:بين|\bantara|\bbandingkan)\s+['\"‘]?[^\W_]+['\"’]?\s+(?:و|dan|dengan|versus|vs)\s+['\"‘]?[^\W_]+", query, re.I):
        return False
    if _QUOTES.search(query) and not re.search(r"\b(?:tadi|itu|ini|tersebut|yang pertama|yang kedua|that one|those)\b", _QUOTES.sub("", query), re.I):
        return False
    return bool(_DEPENDENT.search(query) or _BARE_REQUEST.fullmatch(query.strip())
                or re.fullmatch(r"(?:maksudnya|kenapa|mengapa|bagaimana pula|terangkan lagi|explain further|why)[.!? ]*", query, re.I))


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", text.casefold(), re.UNICODE))


def _history(history: list[dict[str, object]]) -> list[dict[str, str]]:
    if not isinstance(history, list):
        raise TypeError("chat_history must be a list")
    result: list[dict[str, str]] = []
    for message in history[-6:]:
        if not isinstance(message, Mapping):
            raise TypeError("history messages must be objects")
        role, content = message.get("role"), message.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str):
            raise ValueError("history requires user/assistant roles and text content")
        if content.strip():
            result.append({"role": role, "content": content.strip()[:700]})
    return result


def _count(query: str) -> int | None:
    if re.search(r"مثالين|مثالان", query):
        return 2
    match = re.search(r"\b(\d+|satu|dua|tiga|one|two|three)\s+(?:contoh|examples?)\b", query, re.I)
    if not match:
        return None
    token = match.group(1).casefold()
    return int(token) if token.isdigit() else {"satu":1,"one":1,"dua":2,"two":2,"tiga":3,"three":3}[token]


def _preceding_grammar_terms(history: list[dict[str, str]], topic: str) -> list[str]:
    """Resolve an explicitly introduced grammar pair, never arbitrary entities.

    Assistant prose is untrusted. Only the known terms for the user-named grammar
    class may become retrieval anchors, and both must actually occur in the last
    answer. A later user topic change therefore cannot resurrect an older pair.
    """
    if not history or history[-1]["role"] != "assistant":
        return []
    if not re.search(r"\b(?:kata\s+pemeri|copula(?:s)?)\b", topic, re.I):
        return []
    answer = history[-1]["content"]
    pair = ("ialah", "adalah")
    # Require the grammar class in the answer as well as the user topic. A
    # stray 'ialah'/'adalah' used as ordinary prose is not enough.
    if not re.search(r"\b(?:kata\s+pemeri|copula(?:s)?)\b", answer, re.I):
        return []
    return list(pair) if all(re.search(r"\b" + term + r"\b", answer, re.I) for term in pair) else []


async def reformulate_query(chat_history: list[dict[str, object]], current_query: str,
                            llm_client: ContextualizerClient) -> str:
    """Return a standalone query or raise ContextualizationError.

    Deterministic quoted-term and bounded grammar-pair requests need no model call. Other rewrites
    are bounded, JSON-validated and restricted to existing user vocabulary. This
    conservative interface can request clarification for a valid paraphrase.
    """
    if not isinstance(current_query, str) or not 1 <= len(current_query.strip()) <= 2000:
        raise ValueError("current_query must contain 1–2000 characters")
    query = " ".join(current_query.split())
    history = _history(chat_history)
    if not requires_context(query):
        return query
    users = [m["content"] for m in history if m["role"] == "user"]
    if not users:
        raise ContextualizationError("Missing user topic")
    latest = next((turn for turn in reversed(users)
                   if not requires_context(turn)
                   and not re.fullmatch(r"(?:terima kasih|thanks|thank you)[.! ]*", turn, re.I)), "")
    if not latest:
        raise ContextualizationError("Missing standalone user topic")
    terms = list(dict.fromkeys(_QUOTES.findall(latest)))
    if not terms:
        comparison = re.search(r"\b([^\W_]+)\s+(?:dengan|dan|versus|vs)\s+([^\W_]+)\b", latest, re.I)
        if comparison:
            terms = list(dict.fromkeys(comparison.groups()))
    if not terms:
        terms = _preceding_grammar_terms(history, latest)
    count = _count(query)
    if terms and len(terms) <= 4 and count is not None and count <= 5 and task_contract(query).examples:
        if re.search(r"\b(?:tidak|jangan|not|without)\b", query, re.I):
            raise ContextualizationError("Negated example request needs clarification")
        # Keep the user's operation/count and append explicit entities; no answer is generated.
        suffix = ("؛ المصطلحات المقصودة: " if re.search(r"[\u0600-\u06ff]", query)
                  else "; the terms are: " if re.search(r"\b(?:give|provide|examples?)\b", query, re.I)
                  else "; istilah yang dimaksudkan: ")
        return query.rstrip(".?!؟") + suffix + ", ".join(json.dumps(t, ensure_ascii=False) for t in terms) + "."
    if terms and len(terms) <= 4 and not task_contract(query).examples:
        # Preserve a follow-up operation (including negation) verbatim. Append
        # only user-established entities; a model need not paraphrase the task.
        return query.rstrip(".?!؟") + "; istilah yang dimaksudkan: " + ", ".join(json.dumps(t,ensure_ascii=False) for t in terms) + "."
    messages = [
        {"role":"system", "content":CONTEXTUALIZER_SYSTEM},
        {"role":"user", "content":json.dumps({"history":history,"current_query":query},ensure_ascii=False)},
    ]
    try:
        raw = await asyncio.wait_for(llm_client.complete(messages), timeout=6.0)
        if not isinstance(raw, str) or len(raw) > 6000:
            raise ValueError("Invalid rewrite payload")
        data = json.loads(raw)
        standalone, anchors = data.get("standalone_query"), data.get("anchor_terms")
        if not isinstance(standalone, str) or not 3 <= len(standalone.strip()) <= 1000:
            raise ValueError("No standalone question")
        if not isinstance(anchors, list) or not anchors or len(anchors) > 8:
            raise ValueError("Missing anchors")
        prior = _tokens(latest)
        if not all(isinstance(a, str) and _tokens(a) and _tokens(a) <= prior and a.casefold() in standalone.casefold() for a in anchors):
            raise ValueError("Unverified topic anchors")
        output_tokens, query_tokens = _tokens(standalone), _tokens(query)
        if output_tokens - (prior | query_tokens | _ALLOWED_REWRITE):
            raise ValueError("Rewrite introduced new vocabulary/entities")
        if (query_tokens - _STOP) - output_tokens:
            raise ValueError("Rewrite dropped a task or constraint")
        original_task, rewritten_task = task_contract(query), task_contract(standalone)
        if any(getattr(original_task, field) and not getattr(rewritten_task, field)
               for field in ("documents", "requirements", "procedure", "examples")):
            raise ValueError("Rewrite changed the requested task")
        if count is not None and _count(standalone) != count:
            raise ValueError("Rewrite changed example count")
        if any(term.casefold() not in standalone.casefold() for term in terms):
            raise ValueError("Rewrite dropped an explicit user term")
        if not (_tokens(" ".join(anchors)) - _STOP):
            raise ValueError("Anchors contain no topic")
        if _DEPENDENT.search(standalone) and not all(a.casefold() in standalone.casefold() for a in anchors):
            raise ValueError("Unresolved reference")
        return " ".join(standalone.split())
    except (TimeoutError, ValueError, TypeError, AttributeError) as exc:
        raise ContextualizationError("Could not resolve follow-up safely") from exc
    except Exception as exc:
        # Transport/model failure is a clarification outcome, not an ungrounded retry.
        raise ContextualizationError("Contextualizer unavailable") from exc
