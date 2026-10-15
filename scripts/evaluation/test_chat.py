"""Quick chatbot test: base model + trained LoRA adapter.
Runs held-out examples (RAG style: reference context + question) and prints
model answer next to the reference answer. Optionally ask your own question.

  python scripts/evaluation/test_chat.py --adapter_dir qwen_dbp/adapter --test_file test_data.jsonl --n 5
  python scripts/evaluation/test_chat.py --adapter_dir qwen_dbp/adapter --question "Betulkan ayat: ..." --context "[Rujukan 1] ..."
"""
import argparse, json
from unsloth import FastLanguageModel

SYSTEM = ("Anda ialah pembantu bahasa Melayu Khidmat Nasihat DBP. Jawab dalam Bahasa Melayu. "
          "Fikirkan dahulu di dalam <think>...</think>, kemudian berikan jawapan akhir yang jelas dan tepat.")

p = argparse.ArgumentParser()
p.add_argument("--model_name", default="unsloth/Qwen3-8B")
p.add_argument("--adapter_dir", default="qwen_dbp/adapter")
p.add_argument("--test_file", default="test_data.jsonl")
p.add_argument("--n", type=int, default=5)
p.add_argument("--question", default=None)
p.add_argument("--context", default="(tiada rujukan disertakan)")
p.add_argument("--max_new_tokens", type=int, default=600)
a = p.parse_args()

model, tok = FastLanguageModel.from_pretrained(a.model_name, max_seq_length=4096,
                                               load_in_4bit=False, dtype=None, device_map={"": 0})
model.load_adapter(a.adapter_dir)
FastLanguageModel.for_inference(model)

def ask(messages):
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(prompt, return_tensors="pt").to("cuda")
    out = model.generate(**inputs, max_new_tokens=a.max_new_tokens, temperature=0.3, top_p=0.9, do_sample=True)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)

if a.question:
    user = f"Konteks Rujukan DBP:\n{a.context}\n\nSoalan:\n{a.question}"
    print("=" * 70, "\nQUESTION:", a.question, "\n" + "-" * 70)
    print(ask([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]))
else:
    rows = [json.loads(l) for l in open(a.test_file, encoding="utf-8") if l.strip()][:a.n]
    for i, r in enumerate(rows, 1):
        m = r["messages"]
        sys_m, user_m, ref = m[0], m[1], m[2]["content"]
        q = user_m["content"].split("Soalan:\n")[-1]
        print("=" * 70, f"\n[{i}] QUESTION:", q)
        print("-" * 70, "\nMODEL ANSWER:\n" + ask([sys_m, user_m]))
        print("-" * 70, "\nREFERENCE (teacher) ANSWER:\n" + ref)
