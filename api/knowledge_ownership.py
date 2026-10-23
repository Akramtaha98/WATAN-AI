"""Cross-process lease for the embedded Chroma store (Linux/macOS)."""
from __future__ import annotations
import contextlib
import fcntl
from pathlib import Path
from typing import Iterator

@contextlib.contextmanager
def knowledge_lease(directory: str, *, blocking: bool = True) -> Iterator[None]:
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.watan-writer.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
