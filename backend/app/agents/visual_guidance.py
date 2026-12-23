"""Module 6: Visual Guidance Agent.

Consolidates:
- Visual Highlight Agent
- Mascot Behaviour Agent
- Overlay Management Agent
- Accessibility Guidance Agent
"""

from ..models.guidance import ArrowDirection, GuidanceResponse, MascotState
from ..utils.coordinate_utils import infer_arrow_direction


class VisualGuidanceAgent:
    """Refines arrow directions, mascot state consistency, and readability."""

    def refine_visuals(self, guidance: GuidanceResponse) -> GuidanceResponse:
        # Ensure arrow direction is populated when coordinates are confident
        if guidance.target_coordinates is not None and guidance.arrow_direction == ArrowDirection.NONE:
            guidance.arrow_direction = infer_arrow_direction(guidance.target_coordinates)

        if guidance.task_completed:
            guidance.state = MascotState.COMPLETED
        elif guidance.requires_clarification:
            guidance.state = MascotState.CLARIFYING

        return guidance


visual_guidance_agent = VisualGuidanceAgent()
