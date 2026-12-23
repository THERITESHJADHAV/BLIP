"""Unit and fail-closed tests for BLIP local privacy screening."""

import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.models.guidance import PrivacyStatus
from backend.app.services.ocr_service import OCRResult
from backend.app.services.privacy_service import evaluate_text_privacy, screen_frame_privacy


def test_privacy_blocks_password_screen() -> None:
    ocr = OCRResult(text="Sign in Enter your Password Forgot password?", confidence=0.95, succeeded=True)
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.BLOCKED
    assert decision.safe_to_send_to_ai is False
    assert "PASSWORD" in decision.matched_categories


def test_privacy_blocks_otp_and_card_luhn() -> None:
    ocr = OCRResult(text="Enter OTP: 482910 to confirm card 4111 1111 1111 1111", confidence=0.92, succeeded=True)
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.BLOCKED
    assert decision.safe_to_send_to_ai is False
    assert "OTP_AUTH" in decision.matched_categories
    assert "CARD_NUMBER_PATTERN" in decision.matched_categories


def test_privacy_blocks_masked_input_and_ssn() -> None:
    ocr = OCRResult(text="PIN •••••• SSN 123-45-6789", confidence=0.90, succeeded=True)
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.BLOCKED
    assert decision.safe_to_send_to_ai is False


def test_privacy_fails_closed_on_ocr_failure() -> None:
    ocr = OCRResult(text="", confidence=0.0, succeeded=False, error="TESSERACT_NOT_FOUND")
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.UNCERTAIN
    assert decision.safe_to_send_to_ai is False


def test_privacy_fails_closed_on_low_confidence() -> None:
    ocr = OCRResult(text="Settings Notifications Display Sound", confidence=0.15, succeeded=True)
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.UNCERTAIN
    assert decision.safe_to_send_to_ai is False


def test_privacy_approves_app_notification_badges() -> None:
    ocr = OCRResult(
        text="Messages 3 WhatsApp 12 Gmail 99+ Instagram 5 Settings 1",
        confidence=0.72,
        succeeded=True,
    )
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.APPROVED
    assert decision.safe_to_send_to_ai is True


def test_privacy_approves_safe_settings_screen() -> None:
    ocr = OCRResult(text="Settings Display Notifications Sound Battery", confidence=0.94, succeeded=True)
    decision = evaluate_text_privacy(ocr)
    assert decision.status == PrivacyStatus.APPROVED
    assert decision.safe_to_send_to_ai is True


@pytest.mark.asyncio
async def test_privacy_blocks_empty_frame() -> None:
    decision = await screen_frame_privacy(np.array([]))
    assert decision.status == PrivacyStatus.UNCERTAIN
    assert decision.safe_to_send_to_ai is False


@pytest.mark.asyncio
async def test_privacy_pipeline_runs_ocr_before_decision() -> None:
    dummy_frame = np.zeros((100, 100, 3), dtype=np.uint8)
    with patch(
        "backend.app.services.privacy_service.extract_text_for_privacy",
        new=AsyncMock(return_value=OCRResult(text="Wi-Fi Bluetooth", confidence=0.95, succeeded=True)),
    ):
        decision = await screen_frame_privacy(dummy_frame)
    assert decision.status == PrivacyStatus.APPROVED
    assert decision.safe_to_send_to_ai is True
