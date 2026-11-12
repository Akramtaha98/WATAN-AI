        if _is_pemeri_eval(req.question or ""):
            try:
                _pt0 = time.perf_counter()
                _items = _split_items(req.question)
                async def _one(_n, _t):
                    _a, _u = await asyncio.wait_for(app.state.svc.llm.chat([s.general_model], [{"role": "system", "content": PEMERI_SYSTEM}, {"role": "user", "content": "(%d) %s" % (_n, _t)}], False), 25)
                    return (_a or "").strip()
                if len(_items) >= 2:
                    _outs = await asyncio.gather(*[_one(_n, _t) for _n, _t in _items], return_exceptions=True)
                    _pans = "\n\n".join(_o if isinstance(_o, str) and _o else "(%d) Penilaian tidak dapat disiapkan dalam masa yang ditetapkan." % _items[_i][0] for _i, _o in enumerate(_outs))
                    _pused = s.general_model
                else:
                    _pans, _pused = await asyncio.wait_for(app.state.svc.llm.chat([s.general_model], [{"role": "system", "content": PEMERI_SYSTEM}, {"role": "user", "content": req.question}], False), 25)
                if _pans and _pans.strip():
                    return ChatResponse(answer=_pans.strip(), intent="LANGUAGE_EVALUATION", model_used=_pused, retrieval_source="language_evaluation", response_time_ms=(time.perf_counter() - _pt0) * 1000)
            except Exception:
                pass
