import json, urllib.request, random
one = lambda t: " ".join(t.split())
rows = [json.loads(l) for l in open("datasets/training/dbp5k_test.jsonl")]
random.Random(1).shuffle(rows)
for r in rows[:6]:
    m = r["messages"]
    body = {"model": "warisan", "max_tokens": 700, "temperature": 0.2, "messages": m[:2]}
    req = urllib.request.Request("http://localhost:8091/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=180))["choices"][0]["message"]["content"]
    ans = lambda t: one(t.split("</think>")[-1])
    print("Q    :", one(m[1]["content"])[:250])
    print("REF  :", ans(m[2]["content"])[:300])
    print("MODEL:", ans(out)[:300])
    print("-" * 60)
