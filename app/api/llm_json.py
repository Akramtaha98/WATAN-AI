"""Prefer server-constrained JSON; retain the injectable test-client interface."""
from __future__ import annotations

async def json_chat(llm,models: list[str],messages: list[dict],schema: dict | None = None) -> tuple[str,str]:
    structured=getattr(llm,'chat_json',None)
    if callable(structured):
        return await structured(models,messages,schema=schema) if schema is not None else await structured(models,messages)
    return await llm.chat(models,messages,False)
