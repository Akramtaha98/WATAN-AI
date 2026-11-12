        if _INJ_RE.search(req.question or ""):
            return ChatResponse(answer=INJ_ANSWER, intent="INJECTION_REFUSED", model_used="none", retrieval_source="none", response_time_ms=0)
