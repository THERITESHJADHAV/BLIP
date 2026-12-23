"""Module 5: Guidance Generation and Safety Validation Agent.

Consolidates:
- Guidance Generation Agent
- User Feedback Agent
- AI Response Validation Agent
"""

import re
from typing import Any, Dict, Set

from pydantic import ValidationError

from ..models.guidance import (
    ArrowDirection,
    GuidanceResponse,
    MascotState,
    PrivacyStatus,
)
from .screen_understanding import ScreenAnalysis

# Keys that must NEVER appear in AI responses (guidance-only enforcement)
FORBIDDEN_ACTION_KEYS: Set[str] = {
    "action",
    "actions",
    "tap",
    "click",
    "swipe",
    "scroll",
    "drag",
    "type_text",
    "input_text",
    "adb",
    "adb_command",
    "uiautomator",
    "accessibility_action",
    "execute",
    "command",
    "shell",
    "script",
}

# Phrases indicating the model tried to claim it is performing an automated action
FORBIDDEN_AUTOMATION_PHRASES = re.compile(
    r"\b(?:i am tapping|i will tap|clicking for you|executing adb|injecting touch|automatically submitting)\b",
    re.IGNORECASE,
)


class GuidanceValidationError(ValueError):
    """Raised when an AI payload violates schema or guidance-only safety rules."""


class GuidanceGenerationAgent:
    """Validates AI outputs against strict Pydantic and guidance-only safety rules."""

    def validate_and_build(
        self,
        ai_payload: Dict[str, Any],
        screen_analysis: ScreenAnalysis,
        step_index: int,
    ) -> GuidanceResponse:
        if not isinstance(ai_payload, dict):
            raise GuidanceValidationError("AI payload must be a JSON object.")

        # Reject any payload containing forbidden device-control keys
        lowered_keys = {str(k).lower() for k in ai_payload.keys()}
        forbidden_found = lowered_keys.intersection(FORBIDDEN_ACTION_KEYS)
        if forbidden_found:
            raise GuidanceValidationError(
                f"Rejected AI payload containing forbidden control fields: {sorted(forbidden_found)}"
            )

        instruction = str(ai_payload.get("instruction") or "").strip()
        if not instruction:
            raise GuidanceValidationError("AI response missing instruction text.")
        if FORBIDDEN_AUTOMATION_PHRASES.search(instruction):
            raise GuidanceValidationError("Rejected AI instruction attempting automated execution.")

        raw_state = str(ai_payload.get("state") or "GUIDING").upper()
        try:
            state = MascotState(raw_state)
        except ValueError:
            state = MascotState.GUIDING

        # Never allow AI to override privacy status to APPROVED on its own; caller sets APPROVED
        raw_arrow = str(ai_payload.get("arrow_direction") or "NONE").upper()
        try:
            arrow = ArrowDirection(raw_arrow)
        except ValueError:
            arrow = ArrowDirection.NONE

        requires_clarification = bool(ai_payload.get("requires_clarification", False))
        task_completed = bool(ai_payload.get("task_completed", False))

        if task_completed:
            state = MascotState.COMPLETED
        elif requires_clarification:
            state = MascotState.CLARIFYING

        total_steps = ai_payload.get("total_steps_estimate")
        try:
            total_steps_int = int(total_steps) if total_steps is not None else None
            if total_steps_int is not None and total_steps_int < 1:
                total_steps_int = None
        except (TypeError, ValueError):
            total_steps_int = None

        progress_msg = ai_payload.get("progress_message")
        progress_str = str(progress_msg).strip()[:200] if progress_msg else None

        try:
            return GuidanceResponse(
                state=state,
                instruction=instruction[:280],
                target_coordinates=screen_analysis.target_coordinates,
                target_confidence=screen_analysis.target_confidence,
                arrow_direction=arrow if screen_analysis.target_coordinates else ArrowDirection.NONE,
                requires_clarification=requires_clarification,
                task_completed=task_completed,
                privacy_status=PrivacyStatus.APPROVED,
                step_index=step_index,
                total_steps_estimate=total_steps_int,
                target_label=screen_analysis.target_label,
                progress_message=progress_str,
            )
        except ValidationError as exc:
            raise GuidanceValidationError(f"Pydantic validation failed: {exc}") from exc


guidance_generation_agent = GuidanceGenerationAgent()
