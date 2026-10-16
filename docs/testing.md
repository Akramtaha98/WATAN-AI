# Verification

> October 16 update: see [production repair operations](production-repair/OPERATIONS.md) and [current acceptance gates](production-repair/GATES.md). The root requirements file and H200 deployment path have been added; older limitations below describe the earlier audit.

Run from the repository root. Install frontend dependencies first:

```bash
npm --prefix frontend ci
npm run verify:repository
npm run verify
```

`verify:repository` checks local Markdown/image links, the file-move manifest and deployment references. `verify` runs JavaScript API tests and frontend tests/build. It does not invoke model providers.

## Python

The existing portable contract/retrieval suite can run without importing GPU models:

```bash
python3 -m unittest tests.test_api_contract tests.test_generation_quality tests.test_rag_quality tests.test_sample_chroma
```

For the full existing suite:

```bash
python3 -m unittest discover -s tests
```

The full suite includes a deployment test that reads root `requirements.txt`. That file is absent from the upstream repository at commit `42dfeef`; the corresponding test and legacy Docker build remain blocked. A root README was also missing at baseline and is supplied by this reorganization. Do not fabricate a dependency lock or remove the failing test to disguise this limitation.

The CI workflow runs the portable Python suite, parses tracked Python sources, and runs website/layout checks. Its name and scope are deliberate: green repository checks do not certify the missing container dependency set or a working GPU deployment.

## Live and GPU checks

The scripts in `scripts/evaluation/` require prepared model environments or a model server; they are not ordinary unit tests. `scripts/evaluate-live.mjs` sends live requests and can incur provider charges. Choose an approved staging URL/configuration before running it.

Independently verify grammar, spelling, citations, context isolation, refusals, translation and source freshness. Keep benchmarks separate from training data and compare models with caching disabled. See [production readiness](production-readiness.md) for the operational checks that local tests cannot decide.

Dataset-tool CLI smoke checks require `httpx`, BeautifulSoup and other research dependencies. The local host used for this reorganization lacks these modules, so GPU/research execution was not claimed. All tracked Python sources were parsed without importing them.

The existing frontend lockfile was unchanged. Its install/audit reported a high-severity transitive `source-map-js` advisory; dependency remediation remains separate from this documentation/layout change.

Deployment shell entry points now live in `scripts/deployment/`. Check their syntax with `bash -n scripts/deployment/*.sh`. The Python deployment test reads the updated script path with the same assertions.
