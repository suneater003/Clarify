from __future__ import annotations

import io
import logging

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

from rag import verify_claim
from utils import clean_text, configure_tesseract, extract_text_from_image, extract_text_from_url, parse_response


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Fact-Checking API",
    description="Verify claims from text, image, or URL using retrieval-augmented generation.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TextRequest(BaseModel):
    text: str


class URLRequest(BaseModel):
    url: HttpUrl


def _structured_response(result: dict[str, object]) -> dict[str, object]:
    parsed = parse_response(result)
    return {
        "status": parsed["status"],
        "confidence": parsed["confidence"],
        "summary": parsed["summary"],
    }


@app.on_event("startup")
def startup_event() -> None:
    configure_tesseract()
    logger.info("Fact-checking API started")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Fact-checking API is running"}


@app.post("/verify-text")
def verify_text(req: TextRequest) -> dict[str, object]:
    text = clean_text(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Text input cannot be empty.")

    try:
        result = verify_claim(text)
        return _structured_response(result)
    except Exception:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The claim could not be verified due to an unexpected backend error.",
        }


@app.post("/verify")
def verify_legacy(req: TextRequest) -> dict[str, object]:
    return verify_text(req)


@app.post("/verify-url")
def verify_url(req: URLRequest) -> dict[str, object]:
    text = extract_text_from_url(str(req.url))
    if not text:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The URL could not be scraped or did not contain enough readable text.",
        }

    try:
        result = verify_claim(text)
        return _structured_response(result)
    except Exception:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The URL content could not be verified due to an unexpected backend error.",
        }


@app.post("/verify-image")
async def verify_image(file: UploadFile = File(...)) -> dict[str, object]:
    try:
        contents = await file.read()
        from PIL import Image, UnidentifiedImageError

        image = Image.open(io.BytesIO(contents))
        text = extract_text_from_image(image)
    except (UnidentifiedImageError, OSError, RuntimeError):
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The uploaded file could not be processed as a readable image.",
        }
    except Exception:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The image could not be verified due to an unexpected backend error.",
        }

    if not text:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "No readable text was found in the uploaded image.",
        }

    try:
        result = verify_claim(text)
        return _structured_response(result)
    except Exception:
        return {
            "status": "Uncertain",
            "confidence": 0,
            "summary": "The image text could not be verified due to an unexpected backend error.",
        }