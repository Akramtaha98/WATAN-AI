"""Safe handling for Qwen reasoning-tag output.

Raw chain-of-thought is consumed only to locate the final answer. Public API
responses expose bounded process metadata and high-level stage labels instead.
"""

from __future__ import annotations

from dataclasses import dataclass
import re


_THINK_BLOCK = re.compile(r"<think>(.*?)</think>", flags=re.DOTALL | re.IGNORECASE)
_OPEN_THINK = re.compile(r"<think>", flags=re.IGNORECASE)
_CLOSE_THINK = re.compile(r"</think>", flags=re.IGNORECASE)


@dataclass(frozen=True)
class ParsedModelResponse:
    final_answer: str
    private_reasoning: str
    reasoning_present: bool
    reasoning_complete: bool


def parse_model_response(value: str) -> ParsedModelResponse:
    """Separate tagged private reasoning from the final answer without leaking it."""
    text = str(value or "")
    blocks = _THINK_BLOCK.findall(text)
    has_open = bool(_OPEN_THINK.search(text))
    has_close = bool(_CLOSE_THINK.search(text))
    complete = not has_open or (has_close and len(blocks) > 0)
    if has_open and not complete:
        return ParsedModelResponse("", "\n".join(blocks).strip(), True, False)
    final_answer = _THINK_BLOCK.sub("", text)
    final_answer = re.sub(r"^\s*</think>\s*", "", final_answer, flags=re.IGNORECASE).strip()
    return ParsedModelResponse(
        final_answer=final_answer,
        private_reasoning="\n".join(part.strip() for part in blocks if part.strip()),
        reasoning_present=bool(blocks),
        reasoning_complete=complete,
    )


def safe_reasoning_summary(question_type: str, reasoning_present: bool) -> list[str]:
    """Return user-safe process stages, never a transcription of private reasoning."""
    if not reasoning_present:
        return []
    middle = {
        "comparison": "Membandingkan fungsi setiap bentuk bahasa dengan rujukan",
        "choice": "Menentukan bentuk yang sesuai berdasarkan fungsi tatabahasa",
        "correction": "Menyemak pembetulan dan sebabnya terhadap rujukan",
        "grammar": "Mengenal pasti kaedah tatabahasa yang berkaitan",
        "multi_part": "Menyemak setiap bahagian soalan secara berasingan",
    }.get(question_type, "Memadankan soalan dengan bukti bahasa yang berkaitan")
    return [
        "Memahami kehendak soalan",
        middle,
        "Menyemak bahawa jawapan akhir disokong oleh konteks",
    ]

