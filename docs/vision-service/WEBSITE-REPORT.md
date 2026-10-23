# Website image integration verified

Preview: https://warisanproject-gwgjxeo94-akramtaha98s-projects.vercel.app/

H200 build `2026-10-17.multimodal-ui-3`, revision `3025134`, API PID 1504481. User-provided output confirms 152 native tests passed with one test-library deprecation warning, followed by six passing backend integration checks. Local checks include the additional standalone supervisor tests: 167 Python, 29 gateway and 29 frontend tests passed (225 total). Website build and repository checks also passed.

Independent public evaluation passed all six scoped cases: measured vision health, Malay document understanding, Arabic document understanding, missing-fee abstention metadata, HTTP 422 for a tiny image and text-chat availability. The browser upload flow additionally returned the correct Arabic answer with the “Analisis imej” label. See the saved JSON and screenshot evidence.

The changes reject images below 224 pixels on either side before and after normalization, keep private credentials server-side, align verified absence statements with insufficient-context metadata, and avoid labelling image analysis as web search. Activation preserves model/tunnel services and restores private configuration if its checks fail.

Three of three website integration gates are met; none abandoned. This is ready for user acceptance testing. The fixtures are synthetic, and the observed 64-pixel vision error remains a known model limitation handled by rejecting such inputs. These checks do not certify arbitrary scanned documents, handwriting, visual prompt injection, concurrent load, recovery after a node reboot or universal production accuracy. No production-domain promotion was performed.
