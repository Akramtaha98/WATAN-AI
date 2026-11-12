        if _WX1.search(req.question or "") and _WX2.search(req.question or ""):
            return ChatResponse(answer=WX_ANSWER, intent="REALTIME_UNAVAILABLE", model_used="none", retrieval_source="none", response_time_ms=0)
        if _PQA_CUE.search(req.question or "") and _PQA_QUOTE.search(req.question or ""):
            try:
                _qt1 = time.perf_counter()
                _qa, _qu = await asyncio.wait_for(app.state.svc.llm.chat([s.general_model], [{"role": "system", "content": PQA_SYSTEM}, {"role": "user", "content": req.question}], False), 25)
                if _qa and _qa.strip():
                    return ChatResponse(answer=_qa.strip(), intent="READING_COMPREHENSION", model_used=_qu, retrieval_source="user_passage", response_time_ms=(time.perf_counter() - _qt1) * 1000)
            except Exception:
                pass
