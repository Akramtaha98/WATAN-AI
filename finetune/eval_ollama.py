# Score models on test_eval.jsonl (held-out DBP questions, retrieval from train pool only).
# usage: python eval_ollama.py qwen3:8b qwen-dbp        (models must exist in local Ollama)
import json, re, sys, csv, urllib.request
rows = [json.loads(l) for l in open("test_eval.jsonl", encoding="utf-8")]
tok = lambda s: re.findall(r"\w+", s.lower())
def f1(p, g):
    p, g = tok(p), tok(g)
    if not p or not g: return 0.0
    from collections import Counter
    c = sum((Counter(p) & Counter(g)).values())
    return 0 if c == 0 else 2 * c / (len(p) + len(g))
def ask(model, r):
    body = json.dumps({"model": model, "stream": False, "options": {"temperature": 0.2},
                       "messages": [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}]}).encode()
    out = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", body), timeout=300))["message"]["content"]
    think = "<think>" in out and "</think>" in out
    return re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip(), think
for m in sys.argv[1:]:
    res = []
    for r in rows:
        a, t = ask(m, r)
        res.append((f1(a, r["gold"]), t, "tidak mengandungi maklumat" in a, a))
    n = len(res)
    print(f"{m}: token-F1 {sum(x[0] for x in res)/n:.3f} | uses <think> {sum(x[1] for x in res)/n:.0%} | refuses {sum(x[2] for x in res)/n:.0%}")
    with open(f"eval_{m.replace(':','_')}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["question", "gold", "answer", "f1"])
        for r, x in zip(rows, res): w.writerow([r["question"], r["gold"], x[3], round(x[0], 3)])
