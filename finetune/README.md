# Fine-tuning and model comparison

Scripts to (1) build a RAG-grounded `<think>` training set from the ChromaDB export, (2) fine-tune Qwen3-8B with
Unsloth LoRA, and (3) compare candidate models on held-out DBP questions.
Data files (`*.jsonl`, `*.npy`, exports) are NOT committed - regenerate them with `build_train_data.py`.

1. `python build_train_data.py --export ../export --out . --max-train 6000`   -> train_data.jsonl, val_data.jsonl, test_eval.jsonl
2. `LOAD_4BIT=0 python train_qwen3_unsloth.py`                                 -> lora_dbp_qwen3/, qwen_dbp_gguf_export/
3. `python compare_models.py --models models.json --n 150`                     -> comparison.md / .csv / _answers.csv
