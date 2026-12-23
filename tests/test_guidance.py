"""Tests for GuidanceResponse validation, coordinate normalization, and safety rules."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.agents.guidance_generation import GuidanceValidationError, guidance_generation_agent
from backend.app.agents.screen_understanding import ScreenAnalysis
from backend.app.models.guidance import GuidanceResponse, MascotState, PrivacyStatus, TargetCoordinates
from backend.app.utils.coordinate_utils import infer_arrow_direction, normalize_coordinates


def test_coordinate_normalization_bounds_and_uncertainty() -> None:
    assert normalize_coordinates(0.1, 0.2, 0.3, 0.2, confidence=0.30) is None
    coords = normalize_coordinates(0.8, 0.8, 0.5, 0.5, confidence=0.90)
    assert coords is not None
    assert coords.x == 0.8
    assert coords.width == pytest.approx(0.2, abs=1e-4)
    assert coords.height == pytest.approx(0.2, abs=1e-4)


def test_arrow_direction_inference() -> None:
    right_box = TargetCoordinates(x=0.75, y=0.45, width=0.2, height=0.1)
    assert infer_arrow_direction(right_box).value == "RIGHT"


def test_guidance_response_rejects_extra_executable_fields() -> None:
    with pytest.raises(ValidationError):
        GuidanceResponse(
            state=MascotState.GUIDING,
            instruction="Tap Settings.",
            privacy_status=PrivacyStatus.APPROVED,
            tap={"x": 100, "y": 200},  # type: ignore[call-arg]
        )


def test_guidance_agent_rejects_malicious_action_payloads() -> None:
    analysis = ScreenAnalysis("Settings", "Notifications", None, 0.9)
    malicious_payload = {
        "state": "GUIDING",
        "instruction": "Tap Notifications",
        "adb_command": "input tap 200 400",
    }
    with pytest.raises(GuidanceValidationError):
        guidance_generation_agent.validate_and_build(malicious_payload, analysis, step_index=1)


def test_guidance_agent_rejects_automation_phrase() -> None:
    analysis = ScreenAnalysis("Settings", "Notifications", None, 0.9)
    payload = {
        "state": "GUIDING",
        "instruction": "I am tapping the Notifications button for you now.",
    }
    with pytest.raises(GuidanceValidationError):
        guidance_generation_agent.validate_and_build(payload, analysis, step_index=1)


def test_privacy_not_approved_clears_coordinates() -> None:
    resp = GuidanceResponse(
        state=MascotState.PRIVACY_PROTECTED,
        instruction="Sensitive content detected.",
        target_coordinates=TargetCoordinates(x=0.1, y=0.1, width=0.2, height=0.1),
        target_confidence=0.95,
        privacy_status=PrivacyStatus.BLOCKED,
    )
    assert resp.target_coordinates is None
