# Chatbot link repair — 16 October 2026

The deployed answer renderer previously used CommonMark without autolinking. Source cards were clickable, but plain URLs in generated answers were not. Answers now use GFM autolinks and a shared answer renderer. HTTP/HTTPS links open in a separate tab with noopener/noreferrer; unsafe or relative links remain text. Raw HTML is escaped, and model-supplied images render as captions instead of loading remote tracking images. Long links wrap, keyboard focus remains visible, and GFM tables scroll within the answer.

Preview: https://warisanproject-jo29p5u2z-akramtaha98s-projects.vercel.app
Deployment: dpl_5JV51SaQNRZHYumyRFRJ4ViRrRCD

Validation:
- Gateway: 20 tests passed. Frontend: 22 tests passed, including three actual server-rendered Markdown cases covering URL punctuation, balanced parentheses, explicit links, executable schemes and tracking images. Vite build passed. Dependency install audit: 0 vulnerabilities.
- Backend/deployment/monitor: 31 tests passed. Repository verification passed.
- Actual preview browser: H200 warisan3 ready, 24,480 DBP excerpts; urusetia corrected to Urus Setia with archive excerpt. Both the answer URL and expanded source URL are real clickable links. Answer anchor target and rel inspected. Screenshot saved in evidence/clickable-answer.png.
- Five additional cache-free preview requests all returned HTTP 200: prefix spelling, mengulang kaji, contextual follow-up, Jawi limitation, and unpublished-information abstention. Responses in evidence/live-results.json. These are targeted regressions, not an independent accuracy benchmark or load test.

The source links for legacy records remain PRPM search links, explicitly labelled as archive lookup rather than original article URLs. This renderer repair cannot reconstruct missing original URLs.

This is a protected staging preview. Old immutable Vercel URLs do not acquire this frontend change. Production alias was not changed. H200 remains connected through the existing temporary bot tunnel; persistent hosting/routing, credential rotation, independent language review, capacity/outage acceptance and off-host restore remain unverified release gates. See ../production-repair/OPERATIONS.md. No guarantee of all-answer correctness or complete production readiness is made.

Final CSS-only preview was separately checked in the browser: healthy H200 response, clickable answer link, brighter dark-mode source title and separated archive notice; evidence/final-clickable-answer.png. The five recorded cache-free cases ran on the immediately preceding preview with identical gateway/backend and renderer code.
