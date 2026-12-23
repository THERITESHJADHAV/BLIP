"""Image decoding, validation, and safe preprocessing utilities (in-memory only)."""

import base64
import io
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


class ImageValidationError(ValueError):
    """Raised when an uploaded frame is corrupted, oversized, or invalid."""


def decode_base64_image(image_base64: str, max_bytes: int) -> bytes:
    """Decode a base64 image string (with or without data URI prefix) and enforce size limit."""
    raw_b64 = image_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ImageValidationError("Invalid base64 image payload.") from exc

    if not raw_bytes:
        raise ImageValidationError("Empty image payload.")
    if len(raw_bytes) > max_bytes:
        raise ImageValidationError(f"Frame exceeds maximum allowed size ({max_bytes} bytes).")
    return raw_bytes


def validate_and_load_image(raw_bytes: bytes, max_bytes: int) -> Tuple[Image.Image, np.ndarray]:
    """Validate image bytes and return (PIL RGB Image, OpenCV BGR ndarray) in memory."""
    if not raw_bytes:
        raise ImageValidationError("Empty frame bytes.")
    if len(raw_bytes) > max_bytes:
        raise ImageValidationError(f"Frame exceeds maximum allowed size ({max_bytes} bytes).")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            pil_rgb = img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError("Corrupted or unsupported image format.") from exc

    if pil_rgb.width < 32 or pil_rgb.height < 32:
        raise ImageValidationError("Image dimensions are too small for UI analysis.")

    rgb_np = np.array(pil_rgb)
    bgr_np = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2BGR)
    return pil_rgb, bgr_np


def preprocess_for_ocr(bgr_image: np.ndarray) -> np.ndarray:
    """Preprocess BGR frame into high-contrast grayscale for local OCR."""
    gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    # Upscale small captures slightly to improve OCR accuracy on small UI text
    if max(h, w) < 1200:
        scale = 1.5
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    denoised = cv2.bilateralFilter(gray, 5, 50, 50)
    return denoised


def encode_jpeg_for_ai(pil_image: Image.Image, max_dim: int = 1280, quality: int = 70) -> bytes:
    """Downscale and compress approved image in memory before sending to external AI."""
    img = pil_image.copy()
    if max(img.width, img.height) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()
