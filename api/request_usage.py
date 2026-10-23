"""Request-local vLLM billing counters, including validation and retry calls.

Never estimate token counts from characters or turn missing usage into free usage.
Concurrent requests have separate collectors; inherited async tasks share only their
own request collector. The model's reported usage is authoritative for this meter.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    generations: int = 0
    measured: bool = True

    def public(self):
        return {"prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total_tokens": self.prompt_tokens+self.completion_tokens,
                "generations": self.generations, "measured": self.measured}


_current = ContextVar("watan_request_usage", default=None)


@contextmanager
def capture_usage():
    meter = Usage()
    token = _current.set(meter)
    try:
        yield meter
    finally:
        _current.reset(token)


def record_usage(data):
    meter = _current.get()
    if meter is None:
        return
    keys = ("prompt_tokens", "completion_tokens")
    if not isinstance(data, dict) or any(type(data.get(k)) is not int or data[k] < 0 for k in keys):
        meter.measured = False
        return
    meter.prompt_tokens += data["prompt_tokens"]
    meter.completion_tokens += data["completion_tokens"]
    meter.generations += 1


def mark_unmeasured():
    meter = _current.get()
    if meter is not None:
        meter.measured = False
