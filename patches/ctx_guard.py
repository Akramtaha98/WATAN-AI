        _hist = [h for h in (req.history or []) if isinstance(h, dict) and h.get("content")]
        _cq = req.question or ""
        _clar = ChatResponse(answer="Sila nyatakan perkataan, ayat atau topik yang anda maksudkan supaya saya dapat menjawab dengan tepat.", intent="clarify", model_used="none", retrieval_source="none", response_time_ms=0)
        if not _hist:
            if _FU_SHORT.search(_cq.strip()):
                return _clar
        elif _needs_ctx(_cq):
            try:
                _rw = await _ctx_rewrite(app.state.svc.llm, s.general_model, sanitize_history(_hist), _cq)
            except Exception:
                _rw = ""
            if "TIDAK_JELAS" in (_rw or ""):
                return _clar
            if _rw and 3 <= len(_rw) <= 500:
                req = req.model_copy(update={"question": _rw})
