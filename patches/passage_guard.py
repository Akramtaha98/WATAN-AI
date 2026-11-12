        if _PASSAGE_RE.search(req.question or "") and len(req.question or "") >= 40:
            try:
                _qt0 = time.perf_counter()
                _qans, _qused = await asyncio.wait_for(app.state.svc.llm.chat([s.general_model], [{"role": "system", "content": PASSAGE_SYSTEM}, {"role": "user", "content": req.question}], False), 25)
                if _qans and _qans.strip():
                    return ChatResponse(answer=_qans.strip(), intent="LANGUAGE_ERROR_CHECK", model_used=_qused, retrieval_source="user_text", response_time_ms=(time.perf_counter() - _qt0) * 1000)
            except Exception:
                pass
