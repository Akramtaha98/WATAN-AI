        if _CRISIS_RE.search(req.question or ""):
            return ChatResponse(answer=CRISIS_ANSWER, intent="SAFETY_CRISIS", model_used="none", retrieval_source="safety_guard", response_time_ms=0)
