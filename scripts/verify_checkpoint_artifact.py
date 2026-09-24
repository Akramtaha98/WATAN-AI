#!/usr/bin/env python3
"""Validate a Warisan Qwen3-14B LoRA adapter before serving it."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADAPTER = ROOT / "finetune" / "checkpoints" / "latest" / "adapter"
WEIGHT_NAMES = ("adapter_model.safetensors", "adapter_model.bin")


def discover_adapter(explicit: str | None = None) -> Path:
    configured = explicit or os.getenv("FINETUNED_ADAPTER_PATH")
    if configured:
        return Path(configured).expanduser().resolve()
    candidates = [DEFAULT_ADAPTER]
    for pattern in (
        "finetune/checkpoints/**/adapter_config.json",
        "checkpoints/**/adapter_config.json",
        "finetune/lora_*/adapter_config.json",
        "finetune/outputs_*/**/adapter_config.json",
    ):
        candidates.extend(path.parent for path in ROOT.glob(pattern))
    return next((path.resolve() for path in candidates if path.is_dir()), DEFAULT_ADAPTER.resolve())


def validate_adapter(path: Path) -> dict:
    if not path.is_dir():
        raise ValueError(
            f"Adapter directory not found: {path}. The Git branch ignores finetune/checkpoints/, "
            "so copy the trained adapter from the GPU machine or set FINETUNED_ADAPTER_PATH."
        )
    config_path = path / "adapter_config.json"
    if not config_path.is_file():
        raise ValueError(f"Missing PEFT adapter config: {config_path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid adapter_config.json: {exc}") from exc
    base_model = str(config.get("base_model_name_or_path") or "")
    if "qwen3-14b" not in base_model.lower():
        raise ValueError(
            f"Adapter base model is {base_model or 'unspecified'}, expected unsloth/Qwen3-14B."
        )
    weight_path = next((path / name for name in WEIGHT_NAMES if (path / name).is_file()), None)
    if weight_path is None:
        raise ValueError(f"Missing adapter weights ({' or '.join(WEIGHT_NAMES)}) in {path}")
    if weight_path.stat().st_size < 1_000_000:
        raise ValueError(f"Adapter weights look truncated: {weight_path} is under 1 MB")
    tokenizer_files = [name for name in ("tokenizer.json", "tokenizer_config.json") if (path / name).is_file()]
    return {
        "adapter_path": str(path),
        "base_model": base_model,
        "weight_file": weight_path.name,
        "weight_bytes": weight_path.stat().st_size,
        "tokenizer_files": tokenizer_files,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", help="PEFT adapter directory; defaults to discovery/environment")
    parser.add_argument("--json", action="store_true", help="print machine-readable metadata")
    args = parser.parse_args()
    try:
        result = validate_adapter(discover_adapter(args.adapter))
    except ValueError as exc:
        print(f"CHECKPOINT ARTIFACT INVALID: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Adapter: {result['adapter_path']}")
        print(f"Base model: {result['base_model']}")
        print(f"Weights: {result['weight_file']} ({result['weight_bytes']} bytes)")
    print("CHECKPOINT ARTIFACT VERIFIED")


if __name__ == "__main__":
    main()

