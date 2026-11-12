        if _is_pemeri_eval(req.question or ""):
            try:
                _pt0 = time.perf_counter()
                _pans, _pused = await asyncio.wait_for(app.state.svc.llm.chat([s.general_model], [{"role": "system", "content": PEMERI_SYSTEM}, {"role": "user", "content": req.question}], False), 25)
                if _pans and _pans.strip():
                    return ChatResponse(answer=_pans.strip(), intent="LANGUAGE_EVALUATION", model_used=_pused, retrieval_source="language_evaluation", response_time_ms=(time.perf_counter() - _pt0) * 1000)
            except Exception:
                pass
