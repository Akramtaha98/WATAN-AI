#!/usr/bin/env python3
"""Compare several models on test_eval.jsonl (held-out DBP questions + retrieved context) -> one table.
Stdlib only. For each entry in models.json it starts a llama.cpp Vulkan server in Docker (same image as your
dbp-llm service), runs the questions, stops it, and finally prints/writes comparison.md + comparison.csv.

  python3 compare_models.py --models models.json --test test_eval.jsonl --n 150
  python3 compare_models.py --endpoint http://127.0.0.1:8080/v1 --name current --n 150     # use a server that is already running
"""
import argparse, csv, json, os, re, subprocess, sys, time, urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

IMAGE = "ghcr.io/ggml-org/llama.cpp:server-vulkan"
tok = lambda s: re.findall(r"\w+", s.lower())
STOP = set("yang dan di ke dari untuk dengan itu ini atau pada adalah ialah dalam tidak boleh kepada oleh akan telah juga sebagai kerana bagi saya anda kita mereka a b c".split())

def f1(p, g):
    p, g = tok(p), tok(g)
    if not p or not g: return 0.0
    c = sum((Counter(p) & Counter(g)).values())
    return 0.0 if c == 0 else 2 * c / (len(p) + len(g))

def grounding(ans, ctx):
    """share of the answer's content words that also occur in the retrieved references (hallucination proxy)"""
    a = [t for t in tok(ans) if t not in STOP and len(t) > 2]
    c = set(tok(ctx))
    return sum(t in c for t in a) / len(a) if a else 1.0

def chat(base, model, r, mode, timeout=600):
    user = r["user"] + ("\n/think" if mode == "think" else "\n/no_think" if mode == "no_think" else "")
    body = json.dumps({"model": model, "temperature": 0.2, "max_tokens": 1200, "stream": False,
                       "messages": [{"role": "system", "content": r["system"]}, {"role": "user", "content": user}]}).encode()
    t0 = time.time()
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", body, {"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=timeout))
    out = d["choices"][0]["message"]["content"] or ""
    used_think = "</think>" in out
    ans = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
    return ans, used_think, time.time() - t0, d.get("usage", {}).get("completion_tokens", len(tok(out)))

def run_model(name, base, mode, rows, workers):
    def one(r):
        try:
            ans, th, dt, nt = chat(base, name, r, mode)
        except Exception as e:
            return dict(ans=f"[ERROR {e}]", think=False, sec=0, ntok=0, f1=0, gr=0, refuse=False, err=True)
        ctx = r["user"].split("\n\nSoalan:")[0]
        return dict(ans=ans, think=th, sec=dt, ntok=nt, f1=f1(ans, r["gold"]), gr=grounding(ans, ctx),
                    refuse=bool(re.search(r"tidak (mengandungi|memadai)|maaf", ans[:200].lower())), err=False)
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(one, rows))

def summarize(name, res):
    ok = [x for x in res if not x["err"]] or res
    n = len(ok)
    return {"model": name, "n": len(res), "errors": len(res) - len([x for x in res if not x["err"]]),
            "token_F1": round(sum(x["f1"] for x in ok) / n, 3),
            "grounding": round(sum(x["gr"] for x in ok) / n, 3),
            "refuse_%": round(100 * sum(x["refuse"] for x in ok) / n),
            "uses_think_%": round(100 * sum(x["think"] for x in ok) / n),
            "avg_words": round(sum(len(tok(x["ans"])) for x in ok) / n),
            "sec_per_q": round(sum(x["sec"] for x in ok) / n, 1),
            "tok_per_s": round(sum(x["ntok"] for x in ok) / max(1e-9, sum(x["sec"] for x in ok)), 1)}

def free_port():
    import socket
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0)); return k.getsockname()[1]

def gid(name):
    try: return subprocess.check_output(["getent", "group", name], text=True).split(":")[2]
    except Exception: return None

def start_server(m, port, ctx):
    cmd = ["docker", "run", "-d", "--rm", "--name", "cmp-llm", "-p", f"127.0.0.1:{port}:8080",
           "--device", "/dev/dri", "--device", "/dev/kfd"]
    for g in ("render", "video"):
        if gid(g): cmd += ["--group-add", gid(g)]
    cmd += ["-v", "llama-cache:/root/.cache/llama.cpp"]
    if m.get("gguf"):
        cmd += ["-v", f"{os.path.abspath(os.path.dirname(m['gguf']))}:/models:ro"]
    cmd += [IMAGE]
    cmd += ["-m", "/models/" + os.path.basename(m["gguf"])] if m.get("gguf") else ["-hf", m["hf"]]
    cmd += ["--host", "0.0.0.0", "--port", "8080", "--ctx-size", str(ctx), "-ngl", "99", "--alias", m["name"]]
    subprocess.run(["docker", "rm", "-f", "cmp-llm"], capture_output=True)
    subprocess.run(cmd, check=True)
    base = f"http://127.0.0.1:{port}"
    for i in range(240):                      # first run downloads the model: allow up to 20 min
        try:
            if urllib.request.urlopen(base + "/health", timeout=3).status == 200: return base + "/v1"
        except Exception: pass
        time.sleep(5)
    raise RuntimeError("server did not become ready; see: docker logs cmp-llm")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="models.json"); ap.add_argument("--test", default="test_eval.jsonl")
    ap.add_argument("--n", type=int, default=150); ap.add_argument("--port", type=int, default=0, help="0 = pick a free port automatically")
    ap.add_argument("--ctx", type=int, default=8192); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--endpoint"); ap.add_argument("--name", default="running-model"); ap.add_argument("--mode", default="none")
    ap.add_argument("--out", default="comparison")
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.test, encoding="utf-8")][: a.n]
    jobs = ([{"name": a.name, "mode": a.mode, "endpoint": a.endpoint}] if a.endpoint else
            [m for m in json.load(open(a.models)) if "FILL" not in json.dumps(m)])
    table, detail = [], {}
    for m in jobs:
        print(f"\n=== {m['name']} ({len(rows)} questions)", flush=True)
        started = False
        try:
            base = m.get("endpoint") or start_server(m, a.port or free_port(), a.ctx); started = not m.get("endpoint")
            res = run_model(m["name"], base, m.get("mode", "none"), rows, a.workers)
            table.append(summarize(m["name"], res)); detail[m["name"]] = res
            print(table[-1], flush=True)
        except Exception as e:
            print("FAILED:", e); table.append({"model": m["name"], "n": 0, "errors": "failed"})
        finally:
            if not m.get("endpoint"): subprocess.run(["docker", "rm", "-f", "cmp-llm"], capture_output=True)
    cols = ["model", "n", "errors", "token_F1", "grounding", "refuse_%", "uses_think_%", "avg_words", "sec_per_q", "tok_per_s"]
    md = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n" + "\n".join(
        "| " + " | ".join(str(t.get(c, "")) for c in cols) + " |" for t in table)
    print("\n" + md)
    open(a.out + ".md", "w").write(md + "\n")
    with open(a.out + ".csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(table)
    with open(a.out + "_answers.csv", "w", newline="", encoding="utf-8-sig") as f:   # side-by-side answers to read yourself
        names = list(detail); w = csv.writer(f)
        w.writerow(["question", "gold"] + names)
        for i, r in enumerate(rows):
            w.writerow([r["question"], r["gold"]] + [detail[n][i]["ans"] for n in names])

if __name__ == "__main__":
    main()
