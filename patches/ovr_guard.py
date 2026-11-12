        for _rx, _ans in _OVR:
            if _rx.search(req.question or ""):
                return ChatResponse(answer=_ans, intent="CURATED_RULE", model_used="curated-rules", retrieval_source="reviewed_dbp_rules", response_time_ms=0)
