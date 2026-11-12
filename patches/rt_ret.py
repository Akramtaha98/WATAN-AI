_out = result.model_copy(update={"answer":present_answer(result.answer, supplied_text=result.retrieval_source == "user_passage")})
            if _PET_RE.search(_out.answer or "") and _out.retrieval_source not in ("user_passage", "user_text") and not _has_supplied_text(req):
                try:
                    _na = await _deleak(app.state.svc.llm, s.general_model, req.question, _out.answer)
                    if _na:
                        _out = _out.model_copy(update={"answer": _na})
                except Exception:
                    pass
            return _out
