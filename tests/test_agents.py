"""Tests for the 8 logical agent modules and privacy-to-AI pipeline ordering."""

import io
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.agents.intent_understanding import VoiceCommand, intent_understanding_agent
from backend.app.models.guidance import MascotState, PrivacyStatus
from backend.app.services.guidance_service import guidance_service
from backend.app.services.privacy_service import PrivacyDecision
from backend.app.services.session_service import session_service


def _make_dummy_pil() -> tuple[Image.Image, np.ndarray]:
    img = Image.new("RGB", (200, 400), color=(240, 240, 240))
    arr = np.zeros((400, 200, 3), dtype=np.uint8)
    return img, arr


def test_intent_understanding_commands() -> None:
    assert intent_understanding_agent.parse_input("pause").command == VoiceCommand.PAUSE
    assert intent_understanding_agent.parse_input("BLIP resume").command == VoiceCommand.RESUME
    assert intent_understanding_agent.parse_input("repeat").command == VoiceCommand.REPEAT
    assert intent_understanding_agent.parse_input("stop").command == VoiceCommand.STOP
    goal = intent_understanding_agent.parse_input("Help me find notification settings")
    assert goal.is_task_goal is True


@pytest.mark.asyncio
async def test_blocked_privacy_never_calls_external_ai() -> None:
    record, _ = session_service.create_session(user_goal="Open settings")
    pil_img, bgr_img = _make_dummy_pil()

    blocked = PrivacyDecision(
        status=PrivacyStatus.BLOCKED,
        safe_to_send_to_ai=False,
        reason_code="SENSITIVE_CONTENT_DETECTED",
        matched_categories=["PASSWORD"],
        user_message="Password screen blocked.",
    )

    ai_mock = AsyncMock()
    with patch("backend.app.agents.privacy_security.privacy_security_agent.inspect_frame", new=AsyncMock(return_value=blocked)), \
         patch("backend.app.services.guidance_service.ai_service.analyze_screen_and_guide", new=ai_mock):
        resp = await guidance_service.process_screen_frame(record, pil_img, bgr_img)

    assert resp.state == MascotState.PRIVACY_PROTECTED
    assert resp.privacy_status == PrivacyStatus.BLOCKED
    ai_mock.assert_not_called()


@pytest.mark.asyncio
async def test_approved_privacy_calls_ai_and_returns_valid_guidance() -> None:
    record, _ = session_service.create_session(user_goal="Find notification settings")
    pil_img, bgr_img = _make_dummy_pil()

    approved = PrivacyDecision(
        status=PrivacyStatus.APPROVED,
        safe_to_send_to_ai=True,
        reason_code="APPROVED",
    )
    ai_output = {
        "state": "GUIDING",
        "screen_summary": "Android Settings main menu",
        "instruction": "Tap Apps & notifications.",
        "target_label": "Apps & notifications",
        "target_coordinates": {"x": 0.1, "y": 0.3, "width": 0.8, "height": 0.1},
        "target_confidence": 0.93,
        "arrow_direction": "LEFT",
        "requires_clarification": False,
        "task_completed": False,
        "progress_message": "Step 1 of 2",
        "total_steps_estimate": 2,
    }

    with patch("backend.app.agents.privacy_security.privacy_security_agent.inspect_frame", new=AsyncMock(return_value=approved)), \
         patch("backend.app.services.guidance_service.ai_service.analyze_screen_and_guide", new=AsyncMock(return_value=ai_output)):
        resp = await guidance_service.process_screen_frame(record, pil_img, bgr_img)

    assert resp.state == MascotState.GUIDING
    assert resp.privacy_status == PrivacyStatus.APPROVED
    assert resp.target_coordinates is not None
    assert resp.instruction == "Tap Apps & notifications."
