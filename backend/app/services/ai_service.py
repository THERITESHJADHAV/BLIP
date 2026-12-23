"""Configurable multimodal AI provider service (Gemini Flash default)."""

import base64
import json
import logging
from typing import Any, Dict, Optional

import httpx

from ..config import get_settings

logger = logging.getLogger("blip.ai")

SYSTEM_PROMPT = """You are BLIP, a privacy-first, guidance-only Android screen assistant.
ABSOLUTE RULES:
1. You ONLY provide manual instructions for the human user to perform themselves.
2. NEVER output tap/click/swipe/type/ADB/automation commands or executable payloads.
3. Provide ONE short, clear instruction at a time based on the currently visible screen.
4. Use normalized coordinates [0.0 to 1.0] for target_coordinates ONLY if you are confident where the UI element is. If uncertain, set target_coordinates to null and target_confidence < 0.45.
5. If the user's goal is ambiguous or the screen is unexpected, set requires_clarification=true and ask a concise question.
6. Set task_completed=true ONLY when there is clear visual evidence on the current screen that the user's goal is complete.

Return STRICT JSON matching this exact structure (no markdown fences, no extra keys):
{
  "state": "GUIDING | CLARIFYING | COMPLETED | WAITING | ERROR",
  "screen_summary": "Brief description of current visible Android screen",
  "instruction": "One short manual instruction for the user",
  "target_label": "Short label of the UI element or null",
  "target_coordinates": {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0} or null,
  "target_confidence": 0.0,
  "arrow_direction": "UP | DOWN | LEFT | RIGHT | NONE",
  "requires_clarification": false,
  "task_completed": false,
  "progress_message": "Brief progress update",
  "total_steps_estimate": 3
}"""


class AIProviderError(RuntimeError):
    """Raised when the external AI provider fails or returns invalid data."""


class AIService:
    """Modular multimodal AI client."""

    async def analyze_screen_and_guide(
        self,
        jpeg_bytes: bytes,
        user_goal: str,
        previous_summary: Optional[str],
        previous_instruction: Optional[str],
        step_index: int,
    ) -> Dict[str, Any]:
        settings = get_settings()
        if settings.ai_provider.lower() != "gemini":
            raise AIProviderError(f"Unsupported AI provider: {settings.ai_provider}")
        if not settings.gemini_api_key:
            raise AIProviderError("GEMINI_API_KEY is not configured on the backend.")

        prompt_context = (
            f"User goal: {user_goal}\n"
            f"Current step index: {step_index}\n"
            f"Previous screen summary: {previous_summary or 'None'}\n"
            f"Previous instruction given: {previous_instruction or 'None'}\n"
            "Analyze the attached Android screen frame and provide the next single manual guidance step."
        )

        b64_image = base64.b64encode(jpeg_bytes).decode("ascii")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt_context},
                        {"inline_data": {"mime_type": "image/jpeg", "data": b64_image}},
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }

        try:
            async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
                resp = await client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.TimeoutException as exc:
            raise AIProviderError("AI provider request timed out.") from exc
        except httpx.HTTPStatusError as exc:
            logger.warning("AI provider HTTP error: %s", exc.response.status_code)
            raise AIProviderError(f"AI provider returned status {exc.response.status_code}.") from exc
        except Exception as exc:
            raise AIProviderError(f"AI provider communication failed: {type(exc).__name__}") from exc

        try:
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_text)
            if not isinstance(parsed, dict):
                raise ValueError("AI output is not a JSON object.")
            return parsed
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AIProviderError("AI provider returned malformed JSON.") from exc


ai_service = AIService()
