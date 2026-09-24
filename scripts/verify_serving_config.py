#!/usr/bin/env python3
"""Static contract check for the NVIDIA/vLLM fine-tuned serving configuration."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
compose = (ROOT / "docker-compose.finetuned.yml").read_text(encoding="utf-8")
runner = (ROOT / "scripts" / "run_finetuned.sh").read_text(encoding="utf-8")
env_example = (ROOT / ".env.finetuned.example").read_text(encoding="utf-8")

required_compose = (
    "vllm/vllm-openai",
    "unsloth/Qwen3-14B",
    "--enable-lora",
    "FINETUNED_MODEL_ALIAS",
    "/models/warisan-adapter",
    "FINETUNED_ADAPTER_PATH",
    "FINETUNED_API_KEY",
    "LMSTUDIO_MODEL:",
    "LMSTUDIO_API_KEY:",
)
missing = [token for token in required_compose if token not in compose]
if "verify_checkpoint_artifact.py" not in runner:
    missing.append("runner checkpoint verification")
if "FINETUNED_ADAPTER_PATH=" not in env_example:
    missing.append("adapter environment documentation")
if "FINETUNED_API_KEY=" not in env_example:
    missing.append("adapter API authentication documentation")
if missing:
    print("SERVING CONFIG INVALID: " + ", ".join(missing), file=sys.stderr)
    raise SystemExit(1)
print("SERVING CONFIG VERIFIED")
