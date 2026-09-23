# Fine-tuning and model comparison

Scripts to (1) build a RAG-grounded `<think>` training set from the ChromaDB export, (2) fine-tune Qwen3-8B with
Unsloth LoRA, and (3) compare candidate models on held-out DBP questions.
Data files (`*.jsonl`, `*.npy`, exports) are NOT committed - regenerate them with `build_train_data.py`.

1. `python build_train_data.py --export ../export --out . --max-train 6000`   -> train_data.jsonl, val_data.jsonl, test_eval.jsonl
2. `LOAD_4BIT=0 python train_qwen3_unsloth.py`                                 -> lora_dbp_qwen3/, qwen_dbp_gguf_export/
3. `python compare_models.py --models models.json --n 150`                     -> comparison.md / .csv / _answers.csv

## RTX 5090 sandbox -> H200 cluster workflow

### Model: Qwen3-14B

`train_qwen3_unsloth.py` now defaults to `unsloth/Qwen3-14B` (was 8B) - more reasoning capacity for
the `<think>` grammar-analysis task, while still fitting both machines:
- RTX 5090 (32GB): default `--load_in_4bit 1` (QLoRA), ~10-14GB VRAM - fine for smoke tests.
- H200 (141GB): pass `--load_in_4bit 0` (16-bit LoRA, no bitsandbytes) - `submit_h200.sh` already does this.
Pass `--model_name unsloth/Qwen3-8B` to fall back to 8B if 14B is ever too slow to iterate on.

The **teacher** model in `augment_dbp_reasoning.py --model` (used only to *generate* the dataset,
never trained) should stay bigger/stronger than the 14B student - e.g. `Qwen2.5-72B-Instruct`,
`Qwen3-235B-A22B`, or DeepSeek-R1 - so its reasoning is worth distilling into the smaller model.

1. **Sandbox (RTX 5090):** build the template dataset, then optionally enrich it with a stronger teacher model.
   ```
   python build_train_data.py --export ../export --out . --max-train 6000
   # optional, needs a teacher LLM served OpenAI-compatible (vLLM/Ollama) on this machine:
   python augment_dbp_reasoning.py --export ../export --base_url http://localhost:8000/v1 \
       --model Qwen/Qwen2.5-72B-Instruct --target_samples 5000 \
       --out data/dbp_synthetic_reasoning_5k.jsonl
   ```
2. **Smoke test (RTX 5090):**
   ```
   python train_qwen3_unsloth.py --data_path data/dbp_synthetic_reasoning_5k.jsonl \
       --output_dir checkpoints/smoke_test --max_steps 50 --max_seq_length 4096 --no_gguf
   ```
   Check the printed sample contains `<think>...</think>`, loss goes down, no CUDA OOM.
3. **Push to the cluster:** commit `finetune/` + the dataset, `git push`, then on the cluster
   `git pull` and `sbatch finetune/submit_h200.sh` (edit `--partition`/`--gres` first to match
   `sinfo`). Track with `squeue --me` and `tail -f logs/train_<id>.log`.
4. **Compare before/after:** `compare_models.py` already talks to any OpenAI-compatible endpoint
   (`--endpoint`), so it works against a vLLM server serving the base model and one serving the
   fine-tuned adapter/GGUF - no separate eval script needed.
