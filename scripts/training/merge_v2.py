import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer
base = AutoModelForCausalLM.from_pretrained("unsloth/Qwen3-14B", torch_dtype=torch.bfloat16, device_map="cpu")
m = PeftModel.from_pretrained(base, "qwen_dbp_v2/adapter").merge_and_unload()
m.save_pretrained("merged_v2", safe_serialization=True)
AutoTokenizer.from_pretrained("qwen_dbp_v2/adapter").save_pretrained("merged_v2")
print("MERGED OK")
