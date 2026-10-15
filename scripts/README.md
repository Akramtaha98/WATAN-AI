# Research and development scripts

Run these commands from the **repository root**. Their existing data paths are relative to the working directory. Moving a script does not make its arguments relative to its new folder.

| Folder / file | Purpose |
|---|---|
| `datasets/build_dbp_dataset.py` | Crawl, clean, generate teacher outputs, assemble and audit datasets |
| `datasets/scrape_dbp.py` | DBP scraping and parser probing; kept beside the dataset builder for sibling imports |
| `datasets/generate_filtered_dataset.py` | Filtered synthetic dataset generation |
| `datasets/generate_parallel.py` | Concurrent dataset generation variant |
| `training/train_qwen3_unsloth.py` | Unsloth Qwen3 LoRA/QLoRA training |
| `training/merge_v2.py` | Historical v2 adapter merge utility; inspect model paths before execution |
| `evaluation/test_chat.py` | Direct local adapter evaluation on a GPU environment |
| `evaluation/eval_test.py` | Small sample against a model server on localhost:8091 |
| `inference/ask.py` | Direct model-server question, bypassing the RAG API |
| `maintenance/patch_phase5.py` | Historical source-rewriting tool; inspect its target and diff before running |
| `deployment/` | Older AMD deployment, server inspection and smoke-check entry points; resolve the repository root automatically |
| `evaluate-live.mjs` | Website QA evaluation; may make paid/external provider requests |
| `verify-repository.mjs` | Offline documentation, layout and deployment-reference checks |

Examples:

```bash
python3 scripts/datasets/scrape_dbp.py --help
python3 scripts/datasets/build_dbp_dataset.py --help
python3 scripts/training/train_qwen3_unsloth.py \
  --data_path datasets/training/dbp5k_train.jsonl \
  --val_path datasets/training/dbp5k_val.jsonl \
  --output_dir qwen_dbp_research
```

GPU/model dependencies are not installed by the frontend package. Generation and scraping can issue network requests; training, merging and maintenance tools can write substantial output or modify files. Read arguments and prerequisites first. Historical v2 model locations are intentionally not rewritten to the v3 metadata directory.

See [migration notes](../docs/repository-layout.md) for every moved file.
