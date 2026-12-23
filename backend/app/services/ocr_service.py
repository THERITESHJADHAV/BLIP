"""Local OCR service for privacy screening (in-memory only, never logs raw text)."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pytesseract

from ..config import get_settings
from ..utils.image_utils import preprocess_for_ocr

logger = logging.getLogger("blip.ocr")


@dataclass(frozen=True)
class OCRResult:
    text: str
    confidence: float
    succeeded: bool
    error: Optional[str] = None


def _run_tesseract_sync(gray_image: np.ndarray, tesseract_cmd: str) -> OCRResult:
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    data = pytesseract.image_to_data(gray_image, output_type=pytesseract.Output.DICT)
    words = []
    confidences = []
    texts = data.get("text", [])
    confs = data.get("conf", [])

    for raw_word, raw_conf in zip(texts, confs):
        word = (raw_word or "").strip()
        try:
            conf_val = float(raw_conf)
        except (TypeError, ValueError):
            conf_val = -1.0
        if word:
            words.append(word)
            # Ignore 1-2 char icon/notification badge artifacts or symbol noise
            if conf_val >= 0 and len(word) >= 3 and any(c.isalnum() for c in word):
                confidences.append(conf_val / 100.0)

    joined = " ".join(words)
    # If screen has no readable text (e.g. pure icon/home screen), confidence defaults to 1.0
    avg_conf = sum(confidences) / len(confidences) if confidences else 1.0
    return OCRResult(text=joined, confidence=round(avg_conf, 3), succeeded=True)


async def extract_text_for_privacy(bgr_image: np.ndarray) -> OCRResult:
    """Run local OCR with strict timeout. Fails closed on any error."""
    settings = get_settings()
    try:
        processed = preprocess_for_ocr(bgr_image)
        result = await asyncio.wait_for(
            asyncio.to_thread(_run_tesseract_sync, processed, settings.tesseract_cmd),
            timeout=settings.ocr_timeout_seconds,
        )
        return result
    except asyncio.TimeoutError:
        logger.warning("Local OCR timed out after %.1fs.", settings.ocr_timeout_seconds)
        return OCRResult(text="", confidence=0.0, succeeded=False, error="OCR_TIMEOUT")
    except pytesseract.TesseractNotFoundError:
        logger.warning("Tesseract binary not found; failing closed.")
        return OCRResult(text="", confidence=0.0, succeeded=False, error="TESSERACT_NOT_FOUND")
    except Exception as exc:
        logger.warning("Local OCR failed (%s); failing closed.", type(exc).__name__)
        return OCRResult(text="", confidence=0.0, succeeded=False, error=f"OCR_ERROR:{type(exc).__name__}")
