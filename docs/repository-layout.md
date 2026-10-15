# Repository layout and migration

This reorganization separates research utilities, documentation, notebooks and adapter metadata. Runtime namespaces `api/`, `app/`, `frontend/`, `warisan_pipeline/`, dataset locations and root deployment entry points are retained.

## Updated paths

| Previous path | Current path |
|---|---|
| `ask.py` | [`scripts/inference/ask.py`](../scripts/inference/ask.py) |
| `build_dbp_dataset.py` | [`scripts/datasets/build_dbp_dataset.py`](../scripts/datasets/build_dbp_dataset.py) |
| `scrape_dbp.py` | [`scripts/datasets/scrape_dbp.py`](../scripts/datasets/scrape_dbp.py) |
| `generate_filtered_dataset.py` | [`scripts/datasets/generate_filtered_dataset.py`](../scripts/datasets/generate_filtered_dataset.py) |
| `generate_parallel.py` | [`scripts/datasets/generate_parallel.py`](../scripts/datasets/generate_parallel.py) |
| `train_qwen3_unsloth.py` | [`scripts/training/train_qwen3_unsloth.py`](../scripts/training/train_qwen3_unsloth.py) |
| `merge_v2.py` | [`scripts/training/merge_v2.py`](../scripts/training/merge_v2.py) |
| `eval_test.py` | [`scripts/evaluation/eval_test.py`](../scripts/evaluation/eval_test.py) |
| `test_chat.py` | [`scripts/evaluation/test_chat.py`](../scripts/evaluation/test_chat.py) |
| `patch_phase5.py` | [`scripts/maintenance/patch_phase5.py`](../scripts/maintenance/patch_phase5.py) |
| `test.ipynb` | [`notebooks/test.ipynb`](../notebooks/test.ipynb) |
| `qwen_dbp_v3` | [`models/qwen_dbp_v3`](../models/qwen_dbp_v3) |
| `GATES.md` | [`docs/archive/evaluation-gates.md`](../docs/archive/evaluation-gates.md) |
| `README_DEPLOY.md` | [`docs/deployment/amd-vulkan.md`](../docs/deployment/amd-vulkan.md) |
| `.env.bak-nvidia` | [`docs/legacy/deployment/env.nvidia.snapshot`](../docs/legacy/deployment/env.nvidia.snapshot) |
| `.env.example.bak-nvidia` | [`docs/legacy/deployment/env.nvidia.example`](../docs/legacy/deployment/env.nvidia.example) |
| `README_DEPLOY.md.bak-nvidia` | [`docs/legacy/deployment/nvidia-deployment.md`](../docs/legacy/deployment/nvidia-deployment.md) |
| `docker-compose.yml.bak-nvidia` | [`docs/legacy/deployment/docker-compose.nvidia.yml`](../docs/legacy/deployment/docker-compose.nvidia.yml) |
| `server-check.sh.bak-nvidia` | [`docs/legacy/deployment/server-check.nvidia.sh`](../docs/legacy/deployment/server-check.nvidia.sh) |
| `warisan_pipeline/crawler.out` | [`docs/legacy/artifacts/crawler.out`](../docs/legacy/artifacts/crawler.out) |

## Running moved scripts

Run them from the repository root, for example:

```bash
python3 scripts/datasets/build_dbp_dataset.py --help
python3 scripts/inference/ask.py "Apakah fungsi tanda soal?"
```

The dataset builder and scraper remain siblings to preserve the existing import. Their working-directory-relative dataset/output arguments are unchanged. Update external notebooks, scheduled jobs and personal shell commands that invoked old root filenames.

The v3 metadata directory moved under `models/`; update external paths that refer to that directory. The repository does not contain inference weights and this move does not relocate separately provisioned H200 models.

The root `README_DEPLOY.md` remains a navigation stub for existing links. Earlier AMD instructions now live under `docs/deployment/` with their dependency and backend limitations stated at the top. Historical NVIDIA snapshots are reference-only.

Generated runtime logs should stay outside Git. The previously tracked crawler output is preserved as a historical artifact, while new `*.out`/log files are ignored. Existing research fixtures in `warisan_pipeline/` and `datasets/` remain where their workflows expect them.
