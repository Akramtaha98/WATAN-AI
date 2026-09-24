#!/usr/bin/env python3
"""Integration smoke test for the served Warisan Qwen3-14B adapter."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "api"))
from reasoning import parse_model_response, safe_reasoning_summary  # noqa: E402


QUESTION = "Saya adalah Hakim atau Saya ialah Hakim? Jelaskan mengikut tatabahasa DBP."
DEFAULT_ENDPOINT = "http://127.0.0.1:8080/v1"
DEFAULT_MODEL = "warisan-qwen3-14b-ft"


def self_test() -> None:
    sample = (
        "<think>Analisis dalaman yang tidak boleh dipaparkan kepada pengguna.</think>"
        "Bentuk yang tepat ialah ‘Saya ialah Hakim’ kerana ‘ialah’ hadir sebelum frasa nama."
    )
    parsed = parse_model_response(sample)
    assert parsed.reasoning_present and parsed.reasoning_complete
    assert "Analisis dalaman" not in parsed.final_answer
    assert parsed.final_answer.startswith("Bentuk yang tepat")
    assert len(safe_reasoning_summary("comparison", True)) == 3
    incomplete = parse_model_response("<think>belum selesai")
    assert incomplete.final_answer == "" and not incomplete.reasoning_complete
    print("REASONING PARSER VERIFIED")


def request_inference(endpoint: str, model: str, timeout: int, api_key: str = "") -> dict:
    body = json.dumps({
        "model": model,
        "temperature": 0.2,
        "max_tokens": 900,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Anda ialah pembantu tatabahasa Bahasa Melayu berasaskan DBP. /think "
                    "Semak perbezaan fungsi 'ialah' dan 'adalah', kemudian berikan jawapan akhir yang ringkas."
                ),
            },
            {"role": "user", "content": QUESTION},
        ],
    }).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = Request(
        endpoint.rstrip("/") + "/chat/completions",
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:  # nosec B310 - operator-configured local endpoint
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1200]
        raise RuntimeError(f"model endpoint returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"cannot reach model endpoint {endpoint}: {exc.reason}") from exc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--endpoint", default=os.getenv("CHECKPOINT_API_BASE", DEFAULT_ENDPOINT))
    parser.add_argument("--model", default=os.getenv("FINETUNED_MODEL_ALIAS", DEFAULT_MODEL))
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--api-key", default=os.getenv("CHECKPOINT_API_KEY", ""))
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return

    print(f"Question: {QUESTION}")
    try:
        payload = request_inference(args.endpoint, args.model, args.timeout, args.api_key)
        raw = str(payload["choices"][0]["message"].get("content") or "")
        parsed = parse_model_response(raw)
        if not parsed.final_answer:
            raise RuntimeError("model returned no final answer after the reasoning block")
        serialized = json.dumps(payload, ensure_ascii=False).lower()
        forbidden = ("cuda out of memory", "outofmemoryerror", "missing token", "tokenizer error")
        if any(marker in serialized for marker in forbidden):
            raise RuntimeError("response reported a CUDA-memory or tokenizer failure")
    except (KeyError, IndexError, TypeError, RuntimeError) as exc:
        print(f"CHECKPOINT INFERENCE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print("Reasoning trace: captured and kept private" if parsed.reasoning_present else "Reasoning trace: not emitted")
    for index, step in enumerate(safe_reasoning_summary("comparison", parsed.reasoning_present), start=1):
        print(f"  {index}. {step}")
    print(f"Final answer: {parsed.final_answer}")
    print("CUDA/tokenizer check: no reported memory or missing-token errors")
    print("CHECKPOINT INFERENCE VERIFIED")


if __name__ == "__main__":
    main()
