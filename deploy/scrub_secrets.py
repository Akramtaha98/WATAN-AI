#!/usr/bin/env python3
"""Find (and optionally redact) credentials in project files. NEVER prints a secret value: only file:line, kind, length.

  python3 scrub_secrets.py [ROOT]            # dry run (default)
  python3 scrub_secrets.py [ROOT] --apply    # redact in place; originals go to ~/.warisan_scrub_backup/<time>/ (mode 700)

After --apply: ROTATE every credential reported (redacting a file does not un-leak it, and git history keeps old copies),
then delete the backup folder.
"""
import json, os, re, sys, time, shutil
from pathlib import Path

PATTERNS = [
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("git-url-credential", re.compile(r"(?<=://)[^/\s:@\"']+:[^/\s@\"']{6,}(?=@(?:github|gitlab|bitbucket)\.)")),
    ("tavily-key", re.compile(r"\btvly-[A-Za-z0-9\-_]{16,}")),
    ("openai-style-key", re.compile(r"\bsk-(?:or-|proj-|ant-)?[A-Za-z0-9\-_]{24,}")),
    ("huggingface-token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("cloudflare-tunnel-token", re.compile(r"\beyJ[A-Za-z0-9+/=_\-]{60,}")),
    ("assigned-secret", re.compile(r"(?i)((?:api[_-]?key|secret|token|passwd|password)[\"']?\s*[:=]\s*[\"'])([A-Za-z0-9_\-/+=.]{16,})(?=[\"'])")),
]
SKIP_DIRS = {".git", "node_modules", "llama.cpp", "chroma_db", "__pycache__", ".venv", "venv", "dist", "build"}
TEXT_EXT = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".json", ".ipynb", ".md", ".txt", ".sh", ".yml", ".yaml", ".toml",
            ".env", ".cfg", ".ini", ".out", ".log", ".bak", ".example", ""}
PLACEHOLDER_HINT = re.compile(r"(?i)(your[_-]|example|placeholder|changeme|xxxx|<.*>|\$\{|process\.env|os\.environ|test|dummy|fake)")


def iter_files(root: Path):
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            p = Path(dp) / f
            if (p.suffix.lower() in TEXT_EXT or p.name.startswith(".env")) and p.is_file() and p.stat().st_size < 8_000_000:
                yield p


def scan_text(text: str):
    hits = []
    for kind, rx in PATTERNS:
        for m in rx.finditer(text):
            val = m.group(2) if kind == "assigned-secret" else m.group(0)
            if PLACEHOLDER_HINT.search(val) or PLACEHOLDER_HINT.search(m.group(0)[:40]):
                continue
            hits.append((kind, m.start(2) if kind == "assigned-secret" else m.start(), m.end(2) if kind == "assigned-secret" else m.end()))
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    apply = "--apply" in sys.argv
    root = Path(args[0] if args else "~/warisan_project").expanduser()
    # also scan the home-level notebooks mentioned in the inspection report
    extra = [Path("~/Testing.ipynb").expanduser(), Path("~/Training.ipynb").expanduser()] if not args else []
    files = list(iter_files(root)) + [p for p in extra if p.exists()]
    backup = Path.home() / ".warisan_scrub_backup" / time.strftime("%Y%m%d-%H%M%S")
    total = 0
    kinds = {}
    for p in files:
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        hits = scan_text(text)
        if not hits:
            continue
        for kind, a, b in hits:
            line = text.count("\n", 0, a) + 1
            print(f"{p}:{line}  {kind}  (length {b - a})")
            kinds[kind] = kinds.get(kind, 0) + 1
            total += 1
        if apply:
            backup.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(backup, 0o700)
            dest = backup / str(p).lstrip("/").replace("/", "__")
            shutil.copy2(p, dest); os.chmod(dest, 0o600)
            out = text
            last = len(out) + 1
            for kind, a, b in sorted(hits, key=lambda h: -h[1]):
                if b > last:                          # overlaps a span already redacted
                    continue
                last = a
                out = out[:a] + f"REDACTED_{kind.upper().replace('-', '_')}" + out[b:]
            if p.suffix == ".ipynb":
                json.loads(out)                       # must stay valid JSON
            p.write_text(out, encoding="utf-8")
    print(f"\n{total} possible credential(s) found; by kind: {kinds}")
    if apply and total:
        print(f"Originals saved in {backup} (mode 700). Rotate the credentials, then delete that folder.")
    elif total:
        print("Dry run only - nothing changed. Re-run with --apply to redact (originals are backed up).")


if __name__ == "__main__":
    main()
