"""Export the serving warisan3 base+adapter on CPU, without changing live services.

Run with a Python environment containing torch, transformers, peft and the
installed llama.cpp converter dependencies. No credentials are copied to Output.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request


def run(args: list[str], **kwargs: object) -> None:
    subprocess.run(args, check=True, **kwargs)


def main() -> None:
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["OMP_NUM_THREADS"] = "8"
    root = Path("/home/akramtaha")
    out = root / "Output"
    out.mkdir(mode=0o700, exist_ok=True)
    llama = root / "warisan_project/llama.cpp"
    converter = llama / "convert_hf_to_gguf.py"
    if not converter.is_file():
        raise RuntimeError("Existing llama.cpp converter is missing")
    if shutil.disk_usage(out).free < 100 * 1024**3:
        raise RuntimeError("Export requires at least 100 GiB free disk space")
    request = urllib.request.Request("http://127.0.0.1:8091/v1/models", headers={
        "Authorization": "Bearer " + os.environ.get("VLLM_API_KEY", "")})
    with urllib.request.urlopen(request, timeout=15) as response:
        models = json.load(response)["data"]
    served = next(m for m in models if m["id"] == "warisan3")
    base_id, adapter = served["parent"], Path(served["root"])
    config_path = adapter / "adapter_config.json"
    adapter_config = json.loads(config_path.read_text())
    if adapter_config.get("peft_type") != "LORA":
        raise RuntimeError("Expected the active LoRA adapter")
    import torch
    from huggingface_hub import snapshot_download
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(8)
    # Use the already cached serving weights; never silently export a different
    # model or download a replacement checkpoint on a production machine.
    base = Path(snapshot_download(base_id, local_files_only=True))
    cfg = json.loads((base / "config.json").read_text())
    if cfg.get("quantization_config"):
        raise RuntimeError("Base is prequantized; obtain its full precision source before merging")
    adapter_weights = adapter / "adapter_model.safetensors"
    if not adapter_weights.is_file():
        raise RuntimeError("Active adapter weights are missing")
    with adapter_weights.open("rb") as handle:
        adapter_digest = hashlib.file_digest(handle, "sha256").hexdigest()
    manifest = {"base": base_id, "base_snapshot": str(base), "adapter": str(adapter),
                "adapter_config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
                "adapter_weights_sha256": adapter_digest,
                "quantization": "Q8_0", "started_at": time.time(), "status": "merging"}
    manifest_path = out / "export-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    merged = out / "merged-hf"
    if (merged / "config.json").exists():
        raise RuntimeError("merged-hf already exists; inspect it before rerunning")
    print("MERGING_ACTIVE_ADAPTER_ON_CPU", flush=True)
    model = AutoModelForCausalLM.from_pretrained(str(base), torch_dtype=torch.float16,
        device_map={"": "cpu"}, low_cpu_mem_usage=True, local_files_only=True)
    adapted = PeftModel.from_pretrained(model, str(adapter), local_files_only=True)
    model = adapted.merge_and_unload(safe_merge=True)
    model.save_pretrained(str(merged), safe_serialization=True, max_shard_size="4GB")
    tokenizer_source = adapter if (adapter / "tokenizer_config.json").is_file() else base
    AutoTokenizer.from_pretrained(str(tokenizer_source), local_files_only=True).save_pretrained(str(merged))
    del adapted, model
    import gc
    gc.collect()
    target = out / "WATAN-AI-Q8_0.gguf"
    pending = out / "WATAN-AI-Q8_0.partial.gguf"
    if target.exists() or pending.exists():
        raise RuntimeError("GGUF output already exists; refusing to overwrite")
    print("CONVERTING_GGUF_Q8_0", flush=True)
    run([sys.executable, str(converter), str(merged), "--outfile", str(pending), "--outtype", "q8_0"])
    with pending.open("rb") as handle:
        if handle.read(4) != b"GGUF":
            raise RuntimeError("Converter did not produce a GGUF file")
    if pending.stat().st_size < 1024**3:
        raise RuntimeError("GGUF is unexpectedly small for this model")
    pending.rename(target)
    with target.open("rb") as handle:
        output_digest = hashlib.file_digest(handle, "sha256").hexdigest()
    manifest.update(status="converted_not_yet_inference_verified", file=target.name,
                    bytes=target.stat().st_size, sha256=output_digest)
    manifest_path.write_text(json.dumps(manifest, indent=2))
    (out / "README.md").write_text(
        "# WATAN AI model export\n\n"
        "WATAN-AI-Q8_0.gguf contains the active Qwen3-14B base merged with the warisan3 LoRA adapter.\n"
        "It is a language-model file. The website, Chroma database, retrieval, query contextualizer, "
        "prompts, guardrails, authentication and tunnel are separate and are not embedded in GGUF.\n"
        "The live vLLM deployment was not replaced. See export-manifest.json for provenance and verification status.\n")
    print("GGUF_CONVERTED", json.dumps(manifest), flush=True)


if __name__ == "__main__":
    main()
