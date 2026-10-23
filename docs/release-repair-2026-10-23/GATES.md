# Gates: WATAN evidence, context, latency and approved-feedback repair

OWNS: api/**, deploy/**, frontend/src/**, scripts/continuous_exam.py, tests/**, docs/release-repair-2026-10-23/**

Scope: Repair supplied-text routing, source-specific grammar/news grounding and bibliography filtering, enforce a total response budget no greater than 15 seconds with honest temporary-service responses, activate verified feedback publication/lookup, and verify on H200 without moving or restarting vLLM or the tunnel.

- [x] R1: Complete supplied passages/correction targets bypass history ambiguity while truly dependent prompts still clarify
  CWD: /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair
  CHECK: ssh -S /tmp/watan-h200-quality.sock -o BatchMode=yes ukm-h200 'cd /tmp/watan-repair-20261023 && PYTHONPATH=/home/akramtaha/rag_env/lib/python3.12/site-packages /home/akramtaha/.warisan/accuracy-check-env/bin/python -m pytest tests/test_evidence_repair.py::test_supplied_targets_precede_history_ambiguity tests/test_evidence_repair.py::test_news_reading_never_embeds_or_requests_history tests/test_evidence_repair.py::test_multi_error_target_can_include_explanation_in_the_instruction tests/test_text_processing.py::test_whole_readable_sentence_ambiguity_gets_one_narrow_retry_not_false_refusal -q' && printf 'R1_REPAIR_CHECK_PASS\n'
  EXPECT: R1_REPAIR_CHECK_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=a9b4333411f0/29 entries; EXPECT=matched; output-sha256=9ccc746a21ec74c6e4b3566dc9c3de30f03aaeed2c0ef56706cbb0f4e97d91b2; output-bytes=662

- [x] R2: Unsupported bibliography/URLs and unverified lexical assertions are blocked, and exact source/phrase and news-topic constraints are covered
  CWD: /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair
  CHECK: ssh -S /tmp/watan-h200-quality.sock -o BatchMode=yes ukm-h200 'cd /tmp/watan-repair-20261023 && PYTHONPATH=/home/akramtaha/rag_env/lib/python3.12/site-packages /home/akramtaha/.warisan/accuracy-check-env/bin/python -m pytest tests/test_evidence_repair.py::test_bibliography_backstop_preserves_ordinary_facts_and_supplied_titles tests/test_evidence_repair.py::test_phrase_analysis_uses_actual_article_not_generic_copula_examples tests/test_evidence_repair.py::test_news_topic_publication_date_and_publisher_are_required tests/test_evidence_repair.py::test_unattested_word_is_qualified_not_claimed_absent_or_present tests/test_open_domain.py::test_publication_metadata_is_from_page_not_crawl_time -q' && printf 'R2_REPAIR_CHECK_PASS\n'
  EXPECT: R2_REPAIR_CHECK_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=a9b4333411f0/29 entries; EXPECT=matched; output-sha256=b804ff13385f8003b77f54bb315d6ddb005565b81511a1b2c441e0c1ff7660e2; output-bytes=662

- [x] R3: The request and model budgets cannot exceed 15 seconds; graceful fallbacks remain explicit operational outcomes
  CWD: /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair
  CHECK: ssh -S /tmp/watan-h200-quality.sock -o BatchMode=yes ukm-h200 'cd /tmp/watan-repair-20261023 && PYTHONPATH=/home/akramtaha/rag_env/lib/python3.12/site-packages /home/akramtaha/.warisan/accuracy-check-env/bin/python -m pytest tests/test_evidence_repair.py::test_legacy_or_nonfinite_env_cannot_expand_deadlines tests/test_evidence_repair.py::test_api_timeout_and_model_failure_are_operational_not_missing_evidence -q' && printf 'R3_REPAIR_CHECK_PASS\n'
  EXPECT: R3_REPAIR_CHECK_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=a9b4333411f0/29 entries; EXPECT=matched; output-sha256=a980775902458ee55c9debd160efebc75b7072cbf734f5fddff8ce3beef362f0; output-bytes=662

- [x] R4: Approved-only exact and conservatively scoped semantic corrections work; pending/unverified/changed-entity corrections cannot override answers
  CWD: /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair
  CHECK: ssh -S /tmp/watan-h200-quality.sock -o BatchMode=yes ukm-h200 'cd /tmp/watan-repair-20261023 && PYTHONPATH=/home/akramtaha/rag_env/lib/python3.12/site-packages /home/akramtaha/.warisan/accuracy-check-env/bin/python -m pytest tests/test_verified_feedback.py tests/test_admin_backend_integration.py -q' && printf 'R4_REPAIR_CHECK_PASS\n'
  EXPECT: R4_REPAIR_CHECK_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=a9b4333411f0/29 entries; EXPECT=matched; output-sha256=90cf0e666ea231e57ab2901afaded378f721f5565c90346928cf4aca652d9a2a; output-bytes=120

- [x] R5: Focused backend, worker, API/frontend regressions and builds pass
  CWD: /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair
  CHECK: npm run verify > /tmp/watan-gates-web.log 2>&1 && ssh -S /tmp/watan-h200-quality.sock -o BatchMode=yes ukm-h200 'cd /tmp/watan-repair-20261023 && PYTHONPATH=/home/akramtaha/rag_env/lib/python3.12/site-packages /home/akramtaha/.warisan/accuracy-check-env/bin/python -m pytest tests --ignore=tests/test_sample_chroma.py -q' && printf 'R5_REPAIR_CHECK_PASS\n'
  EXPECT: R5_REPAIR_CHECK_PASS
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair; path=a9b4333411f0/29 entries; EXPECT=matched; output-sha256=46c419a3c623e411ae2271c7f63de94a5b4af50b99f8d7b05e9d0fe2b59fd100; output-bytes=1160

- [x] R6: Rollback-capable H200 API deployment and CPU-only artifact worker activation are verified, preserving model and tunnel processes
  EVIDENCE: H200 final build ready; budgets 15/10s; 19 deployed file hashes match tested source; CPU-only worker PID 1579788 and Supabase claim RPC verified; vLLM PID 3362249 and tunnel PID 2193400 unchanged. Rollback exercised on preflight failure; final snapshot evidence-repair-20261023-113925. See VALIDATION.md and local state.json.

- [x] R7: Live failed-case controls, bounded latency, source guards and isolated verified-overlay publication/lookup are retested with an honest report
  EVIDENCE: All 10 targeted live screens passed with no operational fallback; median 1.064s/max 6.067s. Public repaired correction/article 200, updated UI bundle, admin HTML 200 and anonymous inbox 401. Isolated approved publication-to-service integration and negative controls passed in R4; real reviews remain pending. Current-news evidence limitation and factual-review limits recorded in VALIDATION.md.
