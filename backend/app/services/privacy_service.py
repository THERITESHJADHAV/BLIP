"""Local fail-closed privacy screening service."""

import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Pattern, Tuple

import numpy as np

from ..config import get_settings
from ..models.guidance import PrivacyStatus
from .ocr_service import OCRResult, extract_text_for_privacy

logger = logging.getLogger("blip.privacy")


@dataclass(frozen=True)
class PrivacyDecision:
    status: PrivacyStatus
    safe_to_send_to_ai: bool
    reason_code: str
    matched_categories: List[str] = field(default_factory=list)
    user_message: str = ""


# Conservative keyword categories for local privacy screening
SENSITIVE_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "PASSWORD": (
        "password",
        "passcode",
        "enter pin",
        "current pin",
        "new pin",
        "confirm pin",
        "secret key",
        "recovery phrase",
        "seed phrase",
        "private key",
        "master key",
    ),
    "OTP_AUTH": (
        "one-time password",
        "otp",
        "verification code",
        "security code",
        "2fa",
        "two-factor",
        "authenticator",
        "sms code",
        "enter code",
    ),
    "BANKING_PAYMENT": (
        "credit card",
        "debit card",
        "card number",
        "cvv",
        "cvc",
        "expiration date",
        "expiry date",
        "routing number",
        "account number",
        "account balance",
        "iban",
        "swift",
        "ifsc",
        "upi pin",
        "netbanking",
        "wire transfer",
        "bank transfer",
        "billing address",
    ),
    "ACCOUNT_RECOVERY": (
        "forgot password",
        "reset password",
        "account recovery",
        "security question",
        "backup codes",
    ),
    "GOVERNMENT_ID": (
        "social security",
        "ssn",
        "passport",
        "driver's license",
        "driving licence",
        "national id",
        "aadhaar",
        "pan card",
        "tax id",
    ),
    "MEDICAL": (
        "medical record",
        "patient id",
        "prescription",
        "diagnosis",
        "lab result",
        "blood test",
        "health insurance",
    ),
}

# Pattern checks (run in-memory only; never logged)
SENSITIVE_PATTERNS: List[Tuple[str, Pattern[str]]] = [
    ("CARD_NUMBER_PATTERN", re.compile(r"\b(?:\d{4}[ -]?){3}\d{1,7}\b")),
    ("SSN_PATTERN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("MASKED_INPUT_PATTERN", re.compile(r"[•●\*]{6,}")),
    ("OTP_CODE_NEAR_LABEL", re.compile(r"\b(?:otp|code|pin)\s*[:#-]?\s*\d{4,8}\b", re.IGNORECASE)),
]


def _keyword_matches(lowered_text: str, keyword: str) -> bool:
    if len(keyword) <= 5 and " " not in keyword:
        return re.search(rf"\b{re.escape(keyword)}\b", lowered_text) is not None
    return keyword in lowered_text


def _luhn_valid(digits: str) -> bool:
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def evaluate_text_privacy(ocr_result: OCRResult) -> PrivacyDecision:
    """Evaluate OCR output locally using fail-closed rules."""
    settings = get_settings()

    if not ocr_result.succeeded:
        if settings.privacy_fail_closed:
            return PrivacyDecision(
                status=PrivacyStatus.UNCERTAIN,
                safe_to_send_to_ai=False,
                reason_code=ocr_result.error or "OCR_FAILED",
                user_message="Screen privacy could not be verified locally. External AI processing paused.",
            )

    text = ocr_result.text or ""
    lowered = text.lower()
    matched_categories: List[str] = []

    for category, keywords in SENSITIVE_KEYWORDS.items():
        if any(_keyword_matches(lowered, kw) for kw in keywords):
            matched_categories.append(category)

    for pattern_name, regex in SENSITIVE_PATTERNS:
        for match in regex.finditer(text):
            if pattern_name == "CARD_NUMBER_PATTERN":
                digits_only = re.sub(r"\D", "", match.group(0))
                if _luhn_valid(digits_only):
                    matched_categories.append("CARD_NUMBER_PATTERN")
                    break
            else:
                matched_categories.append(pattern_name)
                break

    if matched_categories:
        unique_cats = sorted(set(matched_categories))
        logger.info("Privacy gate blocked frame. Categories=%s", ",".join(unique_cats))
        return PrivacyDecision(
            status=PrivacyStatus.BLOCKED,
            safe_to_send_to_ai=False,
            reason_code="SENSITIVE_CONTENT_DETECTED",
            matched_categories=unique_cats,
            user_message=(
                f"Sensitive content detected ({', '.join(unique_cats)}). "
                "BLIP paused AI analysis to protect your privacy."
            ),
        )

    # Uncertainty check: only apply when OCR actually found >= 3 readable words
    readable_words = [w for w in text.split() if len(w) >= 3 and any(c.isalnum() for c in w)]
    if (
        len(readable_words) >= 3
        and ocr_result.confidence < settings.privacy_min_confidence
        and settings.privacy_fail_closed
    ):
        logger.info("Privacy gate blocked uncertain OCR confidence (%.2f).", ocr_result.confidence)
        return PrivacyDecision(
            status=PrivacyStatus.UNCERTAIN,
            safe_to_send_to_ai=False,
            reason_code="LOW_OCR_CONFIDENCE",
            user_message="Screen text was unclear during privacy check (LOW_OCR_CONFIDENCE). External AI analysis skipped.",
        )

    return PrivacyDecision(
        status=PrivacyStatus.APPROVED,
        safe_to_send_to_ai=True,
        reason_code="APPROVED",
        user_message="",
    )


async def screen_frame_privacy(bgr_image: np.ndarray) -> PrivacyDecision:
    """Run full local privacy pipeline on an in-memory BGR frame."""
    if bgr_image is None or bgr_image.size == 0:
        return PrivacyDecision(
            status=PrivacyStatus.UNCERTAIN,
            safe_to_send_to_ai=False,
            reason_code="EMPTY_FRAME",
            user_message="Invalid screen frame. Privacy check failed closed.",
        )

    ocr_result = await extract_text_for_privacy(bgr_image)
    return evaluate_text_privacy(ocr_result)
