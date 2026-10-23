# Gates: independent knowledge growth and preference feedback
OWNS: api/**, deploy/**, frontend/**, tests/**, scripts/**
Scope: Crawling and CPU indexing continue with chat stopped; new knowledge expires after 90 days; persistent binary and pairwise human feedback is available without automatic training.
- [x] G1: Shared ownership prevents simultaneous API and offline Chroma writes; offline worker ingests and prunes without vLLM.
  EVIDENCE: H200 API was stopped; CPU-only production cycle completed with 1429 records retained and no GPU. Isolated native cycle embedded 2 records, retained 1 and expired/archived 1. Concurrent worker emitted KNOWLEDGE_API_OWNS_STORE while API owned the lease. Lease contention regression passed.
- [x] G2: Ninety-day expiry applies to new knowledge while original DBP archive remains intact.
  EVIDENCE: Read-only production audit: 0 records older than 90 days before activation. Enabled RETENTION_DAYS=90, archive-before-delete and dbp_rules-only automatic permanence. Removed 913 previous automatic pins from general collection; original DBP collection remains 24480. Native 91-day fixture was archived and deleted, current fixture persisted.
- [x] G3: Correct/incorrect ratings and server-owned A/B/neither preferences persist; malformed and forged votes are rejected.
  EVIDENCE: Persistent server-owned randomized pairs accept A/B/neither, reject forged/expired/duplicate choices; review-required export excludes neither and unapproved rows. Public helpful/unhelpful requests returned 201, comparison returned 200 available=true, neither vote returned 201; missing-entity case returned available=false. Style-only alternatives are explicitly labelled.
- [x] G4: Regression suite, frontend build, H200 activation and public workflow verification succeed.
  EVIDENCE: H200 regression suite: 167 passed, 3 subtests passed, 1 dependency deprecation warning. Gateway 29/29 and frontend 29/29 tests passed; Vite build succeeded. Final anonymous preview q08o0ordj passed seven public-flow checks and mobile visual check; service health ready with retention=90. Actual training and boot activation are not implemented or claimed.
