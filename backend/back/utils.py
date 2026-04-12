from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:  # pragma: no cover - handled gracefully at runtime
    requests = None

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - handled gracefully at runtime
    BeautifulSoup = None

try:
    import pytesseract
except ImportError:  # pragma: no cover - handled gracefully at runtime
    pytesseract = None


STATUS_VALUES = {"Supported", "Refuted", "Uncertain"}


def normalize_text(text: str) -> str:
    if not text:
        return ""

    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_text(text: str) -> str:
    return normalize_text(text)


def configure_tesseract() -> bool:
    if pytesseract is None:
        return False

    candidates = [
        os.getenv("TESSERACT_CMD"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        r"D:\programs\tesseract\tesseract.exe",
    ]

    for candidate in candidates:
        if candidate and Path(candidate).exists():
            pytesseract.pytesseract.tesseract_cmd = candidate
            return True

    return False


def extract_text_from_image(image: Any) -> str:
    if pytesseract is None:
        raise RuntimeError("pytesseract is not installed.")

    configure_tesseract()
    extracted = pytesseract.image_to_string(image)
    return clean_text(extracted)


def extract_text_from_url(url: str) -> str:
    if requests is None or BeautifulSoup is None:
        return ""

    try:
        response = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0 (compatible; FactCheckBot/1.0)"},
        )
        response.raise_for_status()
    except requests.RequestException:
        return ""

    soup = BeautifulSoup(response.text, "html.parser")
    for element in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        element.extract()

    text = soup.get_text(separator=" ", strip=True)
    return clean_text(text)[:4000]


def _coerce_confidence(value: Any, default: int = 50) -> int:
    try:
        confidence = int(float(value))
    except (TypeError, ValueError):
        confidence = default

    return max(0, min(100, confidence))


def _extract_json_blob(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None

    blob = match.group(0)
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        blob = blob.replace("'", '"')
        try:
            return json.loads(blob)
        except json.JSONDecodeError:
            return None


def parse_response(response: Any) -> dict[str, Any]:
    if isinstance(response, dict):
        if {"status", "confidence", "summary"}.issubset(response.keys()):
            return {
                "status": response.get("status", "Uncertain"),
                "confidence": _coerce_confidence(response.get("confidence"), 50),
                "summary": str(response.get("summary", "Not enough evidence.")),
            }

        if "result" in response:
            return parse_response(response["result"])

    text = normalize_text(str(response or ""))
    if not text:
        return {
            "status": "Uncertain",
            "confidence": 20,
            "summary": "No usable model output was returned.",
        }

    parsed = _extract_json_blob(text)
    if isinstance(parsed, dict):
        status = str(parsed.get("status", "Uncertain")).strip().title()
        if status not in STATUS_VALUES:
            status = "Uncertain"

        return {
            "status": status,
            "confidence": _coerce_confidence(parsed.get("confidence"), 50 if status == "Uncertain" else 75),
            "summary": normalize_text(str(parsed.get("summary", "Not enough evidence."))) or "Not enough evidence.",
        }

    lowered = text.lower()
    if any(keyword in lowered for keyword in ("supported", "consistent with", "confirmed", "accurate")):
        status = "Supported"
        confidence = 78
        summary = text
    elif any(keyword in lowered for keyword in ("refuted", "false", "contradict", "incorrect", "unsupported")):
        status = "Refuted"
        confidence = 78
        summary = text
    else:
        status = "Uncertain"
        confidence = 30
        summary = text

    if len(summary) > 220:
        summary = summary[:217].rstrip() + "..."

    return {
        "status": status,
        "confidence": confidence,
        "summary": summary,
    }