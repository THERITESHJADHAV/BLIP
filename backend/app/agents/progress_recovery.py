"""Module 7: Progress and Recovery Agent.

Consolidates:
- Task Progress Tracking Agent
- Error Recovery Agent
- Task Completion Agent
"""

from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.session import SessionRecord


class ProgressRecoveryAgent:
    """Evaluates screen transitions, unexpected screens, and completion confidence."""

    def evaluate_transition(
        self,
        session: SessionRecord,
        guidance: GuidanceResponse,
        new_screen_summary: str,
    ) -> GuidanceResponse:
        # Never assume task completion without a goal and at least one observed screen
        if guidance.task_completed and (not session.user_goal or session.frame_count == 0):
            guidance.task_completed = False
            guidance.requires_clarification = True
            guidance.state = MascotState.CLARIFYING
            guidance.instruction = "Could you confirm if you've reached the screen you wanted?"
            return guidance

        # Detect stalled state (identical summary across consecutive frames with no completion)
        if (
            session.last_screen_summary
            and new_screen_summary
            and session.last_screen_summary.lower() == new_screen_summary.lower()
            and not guidance.task_completed
            and not guidance.requires_clarification
        ):
            guidance.progress_message = guidance.progress_message or "Waiting for your action on this screen."

        return guidance

    @staticmethod
    def build_error_recovery_response(
        message: str,
        step_index: int = 0,
    ) -> GuidanceResponse:
        return GuidanceResponse(
            state=MascotState.ERROR,
            instruction=message[:280],
            target_coordinates=None,
            target_confidence=0.0,
            requires_clarification=False,
            task_completed=False,
            privacy_status=PrivacyStatus.APPROVED,
            step_index=step_index,
            error_message=message[:240],
        )


progress_recovery_agent = ProgressRecoveryAgent()
