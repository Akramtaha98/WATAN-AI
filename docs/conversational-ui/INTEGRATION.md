# WATAN AI conversational UI and optional vision

The repository uses React/Vite, plain CSS and a Vercel Node gateway; no Next.js or Tailwind migration is required. This feature branch is based on the production-hardening PR and preserves its RAG guards.

## Files and request flow

- `frontend/src/App.jsx`: responsive sidebar, Malaysian welcome, attachment preview/drop zone, compact research control, measured processing timer, transient streamed answer. The send button can summarize an attached image with an empty prompt. Image bytes remain in memory; history stores a filename only. Reattach the image for a follow-up that requires seeing it again.
- `frontend/src/conversational.css`: hibiscus accents, subtle geometric songket texture, warm light/deep charcoal themes, fixed composer, mobile and reduced-motion styles. Imported after the legacy stylesheet.
- `frontend/src/lib/api.js` and `stream.js`: optional SSE client with split UTF-8/frame handling, final-result consistency checking, JSON fallback and hidden reasoning blocks. An incomplete stream is never saved as a completed assistant message.
- `api/chat.js`, `_lib/stream-response.js`: existing same-origin gateway, authentication and rate limits; `stream:true` produces SSE status, delta, result or error events. Text is emitted ONLY after backend validation. No artificial token delays and no unverified token streaming. This improves responsiveness/feedback, but does not reduce model computation time or deliver first answer tokens before evidence verification.
- `api/vision.py`: one image (JPEG/PNG/WebP), decoded limit 2 MB, max side 4096 pixels and 12 MP total; rejects URLs/SVG/animated files; strips EXIF and normalizes to JPEG at max side 2048 and at most one megapixel (to bound vision-token cost). Two bounded private vision calls: answer the actual question/summary using the image, then check that candidate against the same original image. Only the user-facing answer is returned; no OCR or reasoning fields are exposed. The prompt requires comprehension instead of transcription unless explicitly requested. The image path does not automatically search the web, auto-index, write feedback or use semantic cache.
- `api/main.py`: optional `image` field, authenticated image route and measured vision capability. `X-Image-Upload: 1` is added only by the server gateway; authenticated image bodies have a bounded 2.9 MB allowance, ordinary requests retain 32 KB. Actual streamed bytes are counted, not just Content-Length. Image responses have `retrieval_source=user_image`, no invented external citations.

A model judging its own answer is NOT independent proof of correct visual interpretation. Blurry text, wrong model configuration, prompt injection and subtle visual errors still need a human-reviewed image benchmark.

## 1. Install and verify locally

```bash
npm --prefix frontend ci
npm run test:api
npm --prefix frontend run verify
/home/akramtaha/rag_env/bin/python -m pip install 'Pillow>=10.4,<13' 'beautifulsoup4>=4.12,<5'
```

Use your local Python environment instead of the H200 path when running locally. On H200, reuse the existing isolated pytest environment with serving packages on PYTHONPATH as documented in `deploy/apply_accuracy_patch.sh`. Run `tests/test_multimodal.py` in addition to existing quality, response-guard and backend tests. Do not upgrade CUDA/PyTorch/vLLM merely to install these two application dependencies.

## 2. Provision a separate vision model on H200

The current Qwen3-14B text model cannot interpret images. Keep its port 8091 and model process running. Audit `nvidia-smi` and existing allocations first. Provision a supported vision model in a separate process/service; this feature does not download weights or reserve GPU resources automatically.

Example using a supported Qwen2.5-VL model (confirm support/options with the installed vLLM version):

```bash
# Supply these privately after measuring available GPU capacity.
: "${VISION_API_KEY:?Set the private vision service key}"
: "${VISION_GPU_MEMORY_FRACTION:?Set a measured GPU fraction without overcommitting the running model}"
vllm serve Qwen/Qwen2.5-VL-3B-Instruct \
  --host 127.0.0.1 --port 8092 --served-model-name watan-vision \
  --max-model-len 8192 --limit-mm-per-prompt '{"image":1,"video":0}' \
  --gpu-memory-utilization "$VISION_GPU_MEMORY_FRACTION" \
  --api-key "$VISION_API_KEY"
```

Run this under your persistent supervisor/service manager after a model smoke test. Configure provider request logging to avoid storing private image prompts. Do not enable local-file media paths or publish port 8092. See [official vLLM image payload documentation](https://docs.vllm.ai/en/stable/features/multimodal_inputs/) and [Qwen2.5-VL recipe](https://recipes.vllm.ai/Qwen/Qwen2.5-VL-7B-Instruct).

## 3. Configure the API privately

Add to `/home/akramtaha/.warisan/candidate.env` (keep mode 600 and out of Git):

```dotenv
VISION_BASE_URL=http://127.0.0.1:8092/v1
VISION_MODEL=watan-vision
VISION_API_KEY=your-private-service-key
```

The shared gateway secret stays server-side. Empty `VISION_MODEL` keeps image uploads disabled. Health advertises vision only when the configured model is listed by its service; this is availability, not a visual-accuracy certification.

## 4. Activate the feature candidate

Fetch/check out the tested feature revision in the clean isolated H200 candidate, preserving the private overlay, database and original deployment. Install the two application dependencies above. Use the repository's `deploy/apply_accuracy_patch.sh REVISION` controlled API-only updater: it runs the tests, checks the module imports, gracefully stops/starts the API and asserts the new PID, actual runtime build and matching startup log, rolling back on failure. It does not provision or restart the model/tunnel.

Expected prompt version: `2026-10-16.grounded-v7`; feature build: `2026-10-17.multimodal-ui-1`. Do not run the earlier calibration-only bundle to install these features. A safe rolling second API instance is unavailable while both would write the same Chroma directory.

## 5. Deploy frontend and test the real chain

Deploy this branch as a Vercel preview with the existing `RAG_BACKEND_URL` and `GATEWAY_TOKEN`. No browser API keys, vision keys or new public tunnel are required. The frontend uses the existing `/api/chat` route with:

```json
{"question":"Apakah maksud papan tanda ini?","image":"data:image/png;base64,...","stream":true}
```

The gateway forwards the bounded image to the private FastAPI handler; that handler sends OpenAI-compatible `text` + `image_url` content parts to the private vision model. Verify text-only chat, source links, image task summary, Arabic text, blurry/unsupported images, instructions embedded in an image, timeout/error, refresh/history privacy, mobile keyboard and both themes. Disable the vision model setting if smoke tests fail; text chat remains available.

Local screenshot QA uses a clearly labelled deterministic UI fixture to exercise upload/streaming/timer without claiming live image inference. Do not treat those screenshots or mocked provider tests as an H200 vision-accuracy result. Live model setup and image benchmark remain required before enabling the feature publicly.
