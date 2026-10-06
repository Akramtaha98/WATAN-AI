# Photo questions and PaddleOCR on H200

The composer accepts JPG, PNG and WebP (up to 10 MB). Select Malay/English or
Chinese/English, upload a photo, review the editable extracted text, and send
your question. The combined text must fit the current 2,000-character chat limit.
This reads printed text; it does not interpret objects, diagrams or arbitrary scenes.

The browser first tries the optional PaddleOCR service through Vercel `/api/ocr`.
If the service is not configured or unavailable, browser OCR remains available.
Browser language models download on first use. PaddleOCR models also download on
first use, and stay loaded for subsequent images. Do not promise latency until
measured on the actual server.

## University notebook setup

Run this in a notebook on the H200. It creates an isolated environment and copies
only the OCR script from GitHub, preserving existing server code and environments.
The GPU installation below uses CUDA 12.6 wheels; confirm the H200 driver supports
CUDA 12.6 or newer with `nvidia-smi`. For other drivers use the matching wheel from
https://www.paddleocr.ai/v3.3.0/en/version3.x/installation.html .

```bash
%%bash
set -e
cd ~/warisan_project
git fetch origin finetune-pipeline
mkdir -p /home/akramtaha/ocr_service
git show origin/finetune-pipeline:scripts/serve_photo_ocr.py > /home/akramtaha/ocr_service/serve_photo_ocr.py
python3 -m venv /home/akramtaha/ocr_env
/home/akramtaha/ocr_env/bin/python -m pip install --upgrade pip
/home/akramtaha/ocr_env/bin/python -m pip install paddlepaddle-gpu==3.2.0 -i https://www.paddlepaddle.org.cn/packages/stable/cu126/
/home/akramtaha/ocr_env/bin/python -m pip install 'paddleocr>=3.3,<4' fastapi uvicorn pillow numpy
```

Then start the service:

```bash
%%bash
set -e
cd /home/akramtaha/ocr_service
umask 077
if [ ! -f api-key ]; then openssl rand -hex 32 > api-key; fi
export OCR_API_KEY="$(<api-key)"
export OCR_DEVICE=gpu:0
nohup setsid /home/akramtaha/ocr_env/bin/python -m uvicorn serve_photo_ocr:app \
  --host 127.0.0.1 --port 8891 --workers 1 > ocr.log 2>&1 < /dev/null &
sleep 5
curl -fsS http://127.0.0.1:8891/api/health
```

Start an additional tunnel for OCR (leave the RAG and Jupyter tunnels running):

```bash
%%bash
cd ~/warisan_project
nohup setsid ./cloudflared tunnel --protocol http2 --url http://127.0.0.1:8891 \
  > /home/akramtaha/ocr_service/tunnel.log 2>&1 < /dev/null &
sleep 10
grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' /home/akramtaha/ocr_service/tunnel.log | head -n 1
```

In Vercel Production set `OCR_BACKEND_URL` to that tunnel URL (no `/api/ocr` suffix)
and `OCR_API_KEY` to the value in `/home/akramtaha/ocr_service/api-key`, then redeploy.
Keep the key private; put it directly into Vercel's environment settings.
When enabled the photo reader displays “PaddleOCR · H200”. Until then it displays
“OCR pelayar” and uses the browser.

The current university RAG API accepts only text. OCR sends the extracted text
with the question; the RAG backend still controls answer generation and may
decline if its routing or grounding rules reject that context.
