"""Module 1: Screen Understanding Agent.

Consolidates:
- Screen Understanding Agent
- UI Element Detection Agent
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from ..models.guidance import TargetCoordinates
from ..utils.coordinate_utils import normalize_coordinates


@dataclass(frozen=True)
class ScreenAnalysis:
    screen_summary: str
    target_label: Optional[str]
    target_coordinates: Optional[TargetCoordinates]
    target_confidence: float


class ScreenUnderstandingAgent:
    """Extracts structured screen summary and validated UI target coordinates."""

    def extract_screen_analysis(self, ai_payload: Dict[str, Any]) -> ScreenAnalysis:
        summary = str(ai_payload.get("screen_summary") or "Visible Android screen").strip()[:400]
        label_raw = ai_payload.get("target_label")
        target_label = str(label_raw).strip()[:80] if label_raw else None

        try:
            confidence = float(ai_payload.get("target_confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))

        coords_raw = ai_payload.get("target_coordinates")
        coords: Optional[TargetCoordinates] = None
        if isinstance(coords_raw, dict):
            try:
                coords = normalize_coordinates(
                    x=float(coords_raw["x"]),
                    y=float(coords_raw["y"]),
                    width=float(coords_raw["width"]),
                    height=float(coords_raw["height"]),
                    confidence=confidence,
                )
            except (KeyError, TypeError, ValueError):
                coords = None

        return ScreenAnalysis(
            screen_summary=summary,
            target_label=target_label,
            target_coordinates=coords,
            target_confidence=confidence,
        )


screen_understanding_agent = ScreenUnderstandingAgent()
