#!/bin/bash
#SBATCH --job-name=warisan_qwen_train
#SBATCH --partition=gpu_h200
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=16
#SBATCH --mem=128G
#SBATCH --time=06:00:00
#SBATCH --output=/shared/warisan_project/logs/train_%j.log

# Adjust --partition / --gres above to match `sinfo` on your cluster before submitting.
set -euo pipefail
cd /shared/warisan_project/finetune
source ~/miniconda3/bin/activate warisan_env

DATA=${DATA:-data/dbp_synthetic_reasoning_5k.jsonl}
VAL=${VAL:-val_data.jsonl}
OUT=${OUT:-/shared/warisan_project/models/qwen_dbp_reasoning_final}

python3 train_qwen3_unsloth.py \
  --data_path "$DATA" \
  --val_path "$VAL" \
  --output_dir "$OUT" \
  --num_train_epochs 3 \
  --per_device_train_batch_size 8 \
  --gradient_accumulation_steps 2 \
  --learning_rate 2e-4 \
  --max_seq_length 8192 \
  --logging_steps 10 \
  --save_strategy epoch \
  --load_in_4bit 0
  # --load_in_4bit 0: H200 has 141GB HBM3e, so run 16-bit LoRA and skip bitsandbytes entirely.
