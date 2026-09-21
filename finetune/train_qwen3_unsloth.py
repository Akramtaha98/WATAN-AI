# Fine-tune Qwen3-8B on train_data.jsonl with Unsloth (QLoRA), then export GGUF Q4_K_M.
# Run on an NVIDIA GPU (Colab/Kaggle/RunPod) or a Linux ROCm AMD GPU with Unsloth installed.
from unsloth import FastLanguageModel
from unsloth.chat_templates import train_on_responses_only
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig
import torch

MAX_SEQ = 2048
model, tok = FastLanguageModel.from_pretrained("unsloth/Qwen3-8B", max_seq_length=MAX_SEQ, load_in_4bit=True, dtype=None)
model = FastLanguageModel.get_peft_model(
    model, r=32, lora_alpha=32, lora_dropout=0, bias="none",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth", random_state=3407)

def to_text(b):
    return {"text": [tok.apply_chat_template(m, tokenize=False, add_generation_prompt=False) for m in b["messages"]]}

ds = load_dataset("json", data_files={"train": "train_data.jsonl", "val": "val_data.jsonl"})
ds = ds.map(to_text, batched=True)
print(ds["train"][0]["text"][-900:])          # sanity check: must contain <think> ... </think> + answer

trainer = SFTTrainer(
    model=model, tokenizer=tok, train_dataset=ds["train"], eval_dataset=ds["val"],
    args=SFTConfig(
        dataset_text_field="text", max_seq_length=MAX_SEQ, packing=False,
        per_device_train_batch_size=2, gradient_accumulation_steps=4,
        num_train_epochs=2, learning_rate=2e-4, warmup_steps=20, lr_scheduler_type="linear",
        optim="adamw_8bit", weight_decay=0.01, logging_steps=10,
        eval_strategy="steps", eval_steps=200, per_device_eval_batch_size=2,
        bf16=torch.cuda.is_bf16_supported(), fp16=not torch.cuda.is_bf16_supported(),
        seed=3407, output_dir="outputs_dbp_qwen", save_strategy="no", report_to="none"))
# compute loss only on the assistant turn (<think> + answer), not on the retrieved context
trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")
trainer.train()

model.save_pretrained("lora_dbp_qwen3"); tok.save_pretrained("lora_dbp_qwen3")   # small adapter, keep this
model.save_pretrained_gguf("qwen_dbp_gguf_export", tok, quantization_method="q4_k_m")
