# Gates: Malay-only output and complete corrections
OWNS: api/**, frontend/**, tests/**, docs/**, deploy/**
Scope: Malay-only request/output policy, disabled translation, no inline URLs, exhaustive correction checks and Malay supplied-text support, while preserving CPU retrieval.
- [x] G1: Arabic and other foreign requests are rejected in Malay before generation; translation endpoints/UI are disabled.
  EVIDENCE: Final malay-policy-5: live Arabic, English and foreign-passage rejection in Malay; translate endpoint 403 and no translation UI. Native tests verify no model calls on blocked foreign requests. Short/proper-name/related-language identification limits are documented.
- [x] G2: Response bodies contain no inline URLs; source metadata remains separate and supplied Malay passages still work.
  EVIDENCE: Final 13 live checks enforce no inline URL/Arabic/thinking output; DBP provenance remains separate metadata. Malay supplied passage and absent-fee controls passed. Frontend rendering and response policy suppress links safely.
- [x] G3: Multi-error correction accounts for every identified issue and does not leave known erroneous forms in the corrected sentence.
  EVIDENCE: Final multi-error and diambil/kepada cases passed, with positive no-error di rumah/di sekolah control and repeated multi-error/no-error cases. Review targets the final sentence, carries specific retry feedback, permits valid conjunction alternatives and bypasses stale caches. Earlier failures retained as evidence.
- [x] G4: Regressions and live policy tests pass with CPU retrieval and unchanged text-model process; unresolved quality limits are recorded.
  EVIDENCE: H200 287 passed plus 3 subtests and one warning; local 286 passed/1 DOCX dependency skip. Web 61 passed and built. Final live policy checks 13/13 passed. Earlier 43-case suite: 11 pass/22 review/10 fail/0 operational errors; remaining answer-quality blockers documented. CPU and model PID preserved.
