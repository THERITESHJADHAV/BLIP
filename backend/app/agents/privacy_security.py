"""Module 4: Privacy and Security Agent.

Consolidates:
- Privacy Detection Agent
- Sensitive Information Detection Agent
- Privacy Decision Agent
- Session Security Agent
"""

import numpy as np

from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.session import SessionRecord
from ..services.privacy_service import PrivacyDecision, screen_frame_privacy
from ..services.session_service import session_service


class PrivacySecurityAgent:
    """Enforces session authorization and fail-closed local privacy screening."""

    def authorize_session(self, session_id: str, token: str) -> SessionRecord:
        return session_service.verify_session(session_id, token)

    async def inspect_frame(self, bgr_image: np.ndarray) -> PrivacyDecision:
        return await screen_frame_privacy(bgr_image)

    @staticmethod
    def build_privacy_blocked_response(decision: PrivacyDecision, step_index: int = 0) -> GuidanceResponse:
        return GuidanceResponse(
            state=MascotState.PRIVACY_PROTECTED,
            instruction=decision.user_message
            or "Sensitive or uncertain screen content detected. Please navigate away or pause BLIP.",
            target_coordinates=None,
            target_confidence=0.0,
            requires_clarification=False,
            task_completed=False,
            privacy_status=decision.status if decision.status != PrivacyStatus.APPROVED else PrivacyStatus.BLOCKED,
            step_index=step_index,
            progress_message="Privacy protection active",
        )


privacy_security_agent = PrivacySecurityAgent()
