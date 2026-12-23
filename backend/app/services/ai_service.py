"""Configurable multimodal AI provider service (Gemini Flash default)."""

import asyncio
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
4. For EVERY intermediate step (state="GUIDING"), ALWAYS provide tight, accurate normalized [0.0 to 1.0] target_coordinates around the exact clickable button/icon/row:
   - x = left edge (0.0 left, 1.0 right)
   - y = top edge (0.0 top, 1.0 bottom)
   - width = box width (0.0 to 1.0)
   - height = box height (0.0 to 1.0)
   Also ALWAYS set arrow_direction to UP, DOWN, LEFT, or RIGHT (never NONE when target_coordinates is present).
5. If the user's goal is ambiguous or the screen is unexpected, set requires_clarification=true and ask a concise question.
6. Keep state="GUIDING" with target_coordinates and arrow_direction until the final desired outcome is visibly confirmed on screen. Only then set task_completed=true and state="COMPLETED".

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

        models_to_try = [settings.gemini_model]
        if settings.gemini_fallback_model and settings.gemini_fallback_model != settings.gemini_model:
            models_to_try.append(settings.gemini_fallback_model)

        last_error: Optional[Exception] = None
        data: Optional[Dict[str, Any]] = None

        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            for model_name in models_to_try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model_name}:generateContent"
                )
                for attempt in range(2):
                    try:
                        resp = await client.post(
                            url,
                            params={"key": settings.gemini_api_key},
                            json=payload,
                        )
                        if resp.status_code in (429, 500, 502, 503, 504):
                            logger.warning(
                                "AI model %s returned transient %s (attempt %d); retrying/falling back.",
                                model_name,
                                resp.status_code,
                                attempt + 1,
                            )
                            last_error = AIProviderError(f"AI provider returned status {resp.status_code}.")
                            if attempt == 0:
                                await asyncio.sleep(0.75)
                                continue
                            break
                        resp.raise_for_status()
                        data = resp.json()
                        break
                    except httpx.TimeoutException as exc:
                        last_error = AIProviderError("AI provider request timed out.")
                        if attempt == 0:
                            await asyncio.sleep(0.5)
                            continue
                        break
                    except httpx.HTTPStatusError as exc:
                        logger.warning("AI provider HTTP error: %s", exc.response.status_code)
                        raise AIProviderError(f"AI provider returned status {exc.response.status_code}.") from exc
                    except Exception as exc:
                        raise AIProviderError(f"AI provider communication failed: {type(exc).__name__}") from exc
                if data is not None:
                    break

        if data is None:
            raise last_error or AIProviderError("AI provider unavailable.")

        try:
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_text)
            if not isinstance(parsed, dict):
                raise ValueError("AI output is not a JSON object.")
            return parsed
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AIProviderError("AI provider returned malformed JSON.") from exc


ai_service = AIService()
