# WATAN AI continuous examination

This is a development regression exam, not a held-out scientific accuracy
benchmark. The 43 fixed questions cover DBP/PRPM, difficult spelling and grammar,
conversation, Wikipedia, news, articles, administrative completeness, Arabic,
unsupported attributes, prompt injection and input validation. References and
review rubrics are versioned in `evaluation/hard_exam.json`.

The four outcomes are deliberately different:
- `pass`: closed automatic checks passed; no claim of universal correctness.
- `review`: partial checks passed; an independent expert must assess meaning,
  completeness, source applicability, example counts and factual support.
- `fail`: at least one declared check failed; inspect for answer OR evaluator error.
- `error`: transport/server/rate-limit failure, not a factual accuracy verdict.
Expired reference cases are `stale` and require refreshing the benchmark.

## Run from any computer

Python 3.10+ and internet access are sufficient; no GPU or ML packages needed.
From the repository, run:

```bash
python -m scripts.continuous_exam --url https://YOUR-PUBLIC-WATAN-PREVIEW --output Output/Exam
python -m scripts.continuous_exam --url https://YOUR-PUBLIC-WATAN-PREVIEW --output Output/Exam --continuous --interval 300
```

Replace the URL with the active public preview. The one-off exam pauses six
seconds between questions. Continuous mode asks one question every five minutes,
resumes the saved cursor and backs off during outages. Rate limits are respected;
we do not rotate identities or bypass protection. A nonzero one-off exit indicates
failed checks/errors, not a broken report. Open `Output/Exam/report.html` and
`latest.json`; SQLite contains the durable history. Do not publicly serve reports
containing user-provided/private questions.

Each result records the actual answer, sources, response time, HTTP status,
benchmark hash, run ID and reported build. An expired or missing build tag is not
invented. Records expire after 90 days or when the 10,000-row cap is exceeded;
HTML/JSON reports show the latest 1,000. One writer lease prevents duplicate runs
sharing an output directory. Human review can be recorded explicitly:

```bash
python -m scripts.continuous_exam --output Output/Exam --review-id 12 --verdict incorrect --note "Explain the error and cite the checked source"
```

## H200 operation

The `exam` supervisor service runs independently of API/vLLM/crawler, with
`EXAM_ENABLED=1`, `EXAM_URL`, `EXAM_OUTPUT` and `EXAM_INTERVAL=300` in the private
environment. Stop just `exam` to pause testing. `stop all` deliberately stops it.
The machine and network must stay on. User-level supervision survives terminal
logout but is not a boot service; UKM must approve boot-time activation if needed.

With `EXAM_DISCOVERY_JSONL` pointing to the crawler output, each full rotation
also asks about a real, recently collected public source. Metadata only generates
the question; private `provided://` files are excluded, and the answer still
requires human review. This does not provide an automatic gold answer.
The public health endpoint exposes only build-scoped aggregate counts, never
exam questions/answers or secret paths.

## Continuous improvement boundaries

The tester NEVER writes to ChromaDB, feedback preferences or model weights.
The independent crawler validates sources, deduplicates/chunks documents and
queues real text for the API/CPU indexer. Its 90-day active-index retention remains
in effect. Quiz answers, expected patterns and self-judgements are not knowledge.
Publisher restrictions and unavailable/blocked sources are not bypassed.

Review failures by category; repair general routing/retrieval/prompt defects,
add a regression, rerun the frozen exam, and compare the same build/question set.
Do not insert a hardcoded answer for each test or train on this exam. Unsupported
facts should remain refusals rather than becoming falsely confident answers.
Human-reviewed preference data can later support a separate LoRA/DPO/RLHF
training candidate, evaluated on a distinct held-out test set before promotion.
No online self-training or automatic deployment from a model's self-score occurs.

## Source selection repairs

Source retrieval now respects explicitly named publishers such as Bernama,
prefers government/Wikipedia sources for general factual searches, and avoids
classifying ordinary prepositions as a grammar comparison. A document-summary
request is distinct from an application-document list, including when the user
explicitly rejects a generic definition. Jendela DBP is recognized as an official
DBP publisher because it is linked under Applications on https://dbp.gov.my/
(checked 2026-10-20); it is included in bounded, robots-aware discovery.
Source-attributed questions must not be answered solely from model memory.
These measures improve retrieval and provenance; they do not certify factual
correctness or guarantee that every source can be fetched.
