"""Independent PaddleOCR service. Does not modify the chatbot/model environment."""
import base64
import io
import os
import secrets
import threading

import numpy as np
from fastapi import FastAPI, Header, HTTPException
from fastapi.concurrency import run_in_threadpool
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

app = FastAPI(title="Warisan Photo OCR")
engines = {}
lock = threading.Lock()
Image.MAX_IMAGE_PIXELS = 16_000_000


class PhotoRequest(BaseModel):
    image: str = Field(max_length=4_000_000)
    language: str = "ms"


def extract(request):
    from paddleocr import PaddleOCR

    try:
        raw = base64.b64decode(request.image.split(",", 1)[-1], validate=True)
        with Image.open(io.BytesIO(raw)) as source:
            source.load()
            image = np.array(ImageOps.exif_transpose(source).convert("RGB"))[:, :, ::-1].copy()
    except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Invalid image") from exc
    with lock:
        if request.language not in engines:
            engines[request.language] = PaddleOCR(
                lang=request.language,
                device=os.getenv("OCR_DEVICE", "cpu"),
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        results = list(engines[request.language].predict(image))
    lines = []
    for result in results:
        lines.extend(result.get("rec_texts", []))
    return {"text": "\n".join(lines), "engine": "PaddleOCR", "language": request.language}


@app.get("/api/health")
def health():
    return {"status": "ready", "engine": "PaddleOCR", "device": os.getenv("OCR_DEVICE", "cpu"), "loaded_languages": list(engines)}


@app.post("/api/ocr")
async def ocr(request: PhotoRequest, authorization: str = Header(default="")):
    key = os.getenv("OCR_API_KEY", "")
    if not key:
        raise HTTPException(503, "Set OCR_API_KEY before starting this service")
    if not secrets.compare_digest(authorization, f"Bearer {key}"):
        raise HTTPException(401, "Unauthorized")
    if request.language not in ("ms", "ch"):
        raise HTTPException(422, "Choose ms or ch")
    return await run_in_threadpool(extract, request)
