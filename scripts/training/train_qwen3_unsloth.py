# Fine-tune Qwen3-8B (or another chat model) on a ChatML train_data.jsonl with Unsloth (LoRA/QLoRA),
# then export GGUF. Same script for the RTX 5090 smoke test and the H200 full run - only the CLI
# flags differ (see finetune/submit_h200.sh).
#
#   Default model: Qwen3-14B (bigger reasoning capacity than 8B; still fits the RTX 5090 32GB in
#   4-bit and the H200 141GB in 16-bit). Pass --model_name unsloth/Qwen3-8B to go back to 8B.
#
#   Smoke test (RTX 5090, 4-bit QLoRA - default, ~10-12GB VRAM):
#     python3 scripts/training/train_qwen3_unsloth.py --data_path train_data.jsonl --val_path val_data.jsonl \
#         --output_dir checkpoints/smoke_test --max_steps 50 --max_seq_length 4096 --no_gguf
#
#   Full run (H200, via submit_h200.sh - 16-bit LoRA, no bitsandbytes):
#     python3 scripts/training/train_qwen3_unsloth.py --data_path data/dbp_synthetic_reasoning_5k.jsonl \
#         --output_dir /shared/warisan_project/models/qwen_dbp_reasoning_final \
#         --num_train_epochs 3 --per_device_train_batch_size 8 --max_seq_length 8192 --load_in_4bit 0
import argparse, os
import torch
from unsloth import FastLanguageModel
from unsloth.chat_templates import train_on_responses_only
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--model_name", default="unsloth/Qwen3-14B")
    p.add_argument("--data_path", default="train_data.jsonl", help="ChatML {'messages':[...]} jsonl - see finetune/build_train_data.py or augment_dbp_reasoning.py")
    p.add_argument("--val_path", default="val_data.jsonl", help="same format; pass 'none' to skip eval")
    p.add_argument("--output_dir", default="outputs_dbp_qwen")
    p.add_argument("--adapter_dir", default=None, help="where to save the LoRA adapter (default: <output_dir>/adapter)")
    p.add_argument("--gguf_dir", default=None, help="default: <output_dir>/gguf")
    p.add_argument("--max_seq_length", type=int, default=2048)
    p.add_argument("--load_in_4bit", type=int, default=1, help="1=QLoRA (small VRAM), 0=16-bit LoRA (needs more VRAM, no bitsandbytes)")
    p.add_argument("--lora_r", type=int, default=32)
    p.add_argument("--lora_alpha", type=int, default=32)
    p.add_argument("--per_device_train_batch_size", type=int, default=2)
    p.add_argument("--per_device_eval_batch_size", type=int, default=2)
    p.add_argument("--gradient_accumulation_steps", type=int, default=4)
    p.add_argument("--learning_rate", type=float, default=2e-4)
    p.add_argument("--num_train_epochs", type=float, default=2)
    p.add_argument("--max_steps", type=int, default=-1, help="overrides num_train_epochs when > 0 (use for smoke tests)")
    p.add_argument("--warmup_steps", type=int, default=20)
    p.add_argument("--logging_steps", type=int, default=10)
    p.add_argument("--eval_steps", type=int, default=200)
    p.add_argument("--save_steps", type=int, default=200)
    p.add_argument("--save_strategy", default="no", choices=["no", "steps", "epoch"])
    p.add_argument("--seed", type=int, default=3407)
    p.add_argument("--quant_method", default="q4_k_m")
    p.add_argument("--no_gguf", action="store_true", help="skip GGUF export (adapter is always saved)")
    p.add_argument("--clearml_project", default=None, help="e.g. Warisan - if set, calls Task.init(project_name=..., task_name=--clearml_task)")
    p.add_argument("--clearml_task", default="train")
    return p.parse_args()


def main():
    a = parse_args()
    if a.clearml_project:
        from clearml import Task
        Task.init(project_name=a.clearml_project, task_name=a.clearml_task)

    adapter_dir = a.adapter_dir or os.path.join(a.output_dir, "adapter")
    gguf_dir = a.gguf_dir or os.path.join(a.output_dir, "gguf")
    os.makedirs(a.output_dir, exist_ok=True)

    model, tok = FastLanguageModel.from_pretrained(
        a.model_name, max_seq_length=a.max_seq_length, load_in_4bit=bool(a.load_in_4bit), dtype=None,
        device_map={"": 0})
    model = FastLanguageModel.get_peft_model(
        model, r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        use_gradient_checkpointing="unsloth", random_state=a.seed)

    def to_text(b):
        return {"text": [tok.apply_chat_template(m, tokenize=False, add_generation_prompt=False) for m in b["messages"]]}

    data_files = {"train": a.data_path}
    has_val = a.val_path and a.val_path.lower() != "none" and os.path.exists(a.val_path)
    if has_val:
        data_files["val"] = a.val_path
    ds = load_dataset("json", data_files=data_files)
    ds = ds.map(to_text, batched=True)
    print(">>> sample training text (must contain <think> ... </think>):")
    print(ds["train"][0]["text"][-900:])

    args = SFTConfig(
        dataset_text_field="text", max_seq_length=a.max_seq_length, packing=False,
        per_device_train_batch_size=a.per_device_train_batch_size,
        gradient_accumulation_steps=a.gradient_accumulation_steps,
        num_train_epochs=a.num_train_epochs, max_steps=a.max_steps,
        learning_rate=a.learning_rate, warmup_steps=a.warmup_steps, lr_scheduler_type="linear",
        optim="adamw_8bit", weight_decay=0.01, logging_steps=a.logging_steps,
        eval_strategy="steps" if has_val else "no", eval_steps=a.eval_steps,
        per_device_eval_batch_size=a.per_device_eval_batch_size,
        bf16=torch.cuda.is_bf16_supported(), fp16=not torch.cuda.is_bf16_supported(),
        seed=a.seed, output_dir=a.output_dir, save_strategy=a.save_strategy, save_steps=a.save_steps,
        report_to="none")
    trainer = SFTTrainer(model=model, tokenizer=tok, train_dataset=ds["train"],
                         eval_dataset=ds["val"] if has_val else None, args=args)
    # compute loss only on the assistant turn (<think> + answer), not on the retrieved context
    trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")

    print(">>> Starting SFT training...")
    trainer.train()
    print(">>> Training complete.")

    model.save_pretrained(adapter_dir)
    tok.save_pretrained(adapter_dir)
    print(f">>> LoRA adapter saved to {adapter_dir}")

    if not a.no_gguf:
        print(f">>> Exporting merged model to GGUF ({a.quant_method}) ...")
        model.save_pretrained_gguf(gguf_dir, tok, quantization_method=a.quant_method)
        print(f">>> GGUF export saved to {gguf_dir}")


if __name__ == "__main__":
    main()
