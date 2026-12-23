"""Normalized coordinate validation and arrow direction helpers."""

from typing import Optional

from ..models.guidance import ArrowDirection, TargetCoordinates


def normalize_coordinates(
    x: float,
    y: float,
    width: float,
    height: float,
    confidence: float,
    min_confidence: float = 0.25,
) -> Optional[TargetCoordinates]:
    """Validate and clamp normalized [0, 1] coordinates; return None if uncertain."""
    if confidence < min_confidence:
        return None
    if width <= 0.0 or height <= 0.0:
        return None

    cx = max(0.0, min(1.0, float(x)))
    cy = max(0.0, min(1.0, float(y)))
    cw = max(0.005, min(1.0 - cx, float(width)))
    ch = max(0.005, min(1.0 - cy, float(height)))
    return TargetCoordinates(x=round(cx, 4), y=round(cy, 4), width=round(cw, 4), height=round(ch, 4))


def infer_arrow_direction(coords: Optional[TargetCoordinates]) -> ArrowDirection:
    """Choose a sensible arrow direction pointing toward the highlighted region."""
    if coords is None:
        return ArrowDirection.NONE
    center_x = coords.x + coords.width / 2.0
    center_y = coords.y + coords.height / 2.0

    dx = center_x - 0.5
    dy = center_y - 0.5
    if abs(dx) > abs(dy):
        return ArrowDirection.RIGHT if dx >= 0 else ArrowDirection.LEFT
    return ArrowDirection.DOWN if dy >= 0 else ArrowDirection.UP
