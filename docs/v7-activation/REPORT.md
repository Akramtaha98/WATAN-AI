# Live activation check — 16 October 2026

The active H200 health endpoint now reports `2026-10-16.grounded-v7`, `ready`, model `warisan3` and 24,480 DBP records. Project Vercel Authentication was disabled through the authenticated Vercel API. Anonymous preview GET returned HTTP 200 without redirects. Direct backend chat without a gateway token returned HTTP 401.

The locally executed regression suite passed 109 cases; the two GitHub integration checks and repository layout check passed. H200-native pytest output and API PID are still awaiting the operator's activation transcript.

Three anonymous website requests returned HTTP 200. Only one passed the requested answer-quality gate:

- Follow-up examples: PASS. The standalone query retained both terms. Four examples were returned, two per term, all verbatim in the attached reviewed DBP excerpt.
- Passport documents: FAIL. The resolved query named the intended passport service, but the final response abstained and supplied no document list or citations.
- Grammar reference: FAIL for answer completeness. The final response abstained with no citations. No unsupported edition/date was returned, but this does not count as successfully answering the reference question.

**Release blocked.** The strict extractive validator prevents unsafe assertions, but useful supported answers are being rejected. HTTP 200 alone does not establish answer correctness. No universal zero-hallucination claim is supported by these three requests.

Next repair: inspect rejection reasons and actual selected evidence, add a validated extractive fallback for reviewed rules, and ensure administrative evidence includes complete applicable document lists before generation. Re-run these same live cases after a tested repair; do not weaken evidence checks to obtain a passing result.

See `live-results.json` for the measured response snippets. Full request/response evidence is retained at `/Users/akramtaha/Work/Project/Warisan/tmp/watan-v7-live-20261016`.
