"""Module 3: Task Planning Agent.

Consolidates:
- Task Planning Agent
- Context Memory Agent
- Clarification Agent
"""

from datetime import datetime, timezone
from typing import Optional

from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.session import SessionRecord, TaskStep


class TaskPlanningAgent:
    """Maintains temporary session task context and step progression."""

    def set_user_goal(self, session: SessionRecord, goal: str) -> None:
        session.user_goal = goal.strip()[:500]
        session.current_step_index = 0
        session.planned_steps = []
        session.updated_at = datetime.now(timezone.utc)

    def record_step(self, session: SessionRecord, instruction: str, completed: bool = False) -> int:
        next_num = len(session.planned_steps) + 1
        session.planned_steps.append(
            TaskStep(
                step_number=next_num,
                description=instruction[:240],
                completed=completed,
            )
        )
        session.current_step_index = next_num
        session.updated_at = datetime.now(timezone.utc)
        return next_num

    def build_clarification_response(
        self,
        question: str,
        step_index: int = 0,
        privacy_status: PrivacyStatus = PrivacyStatus.APPROVED,
    ) -> GuidanceResponse:
        return GuidanceResponse(
            state=MascotState.CLARIFYING,
            instruction=question[:280],
            target_coordinates=None,
            target_confidence=0.0,
            requires_clarification=True,
            task_completed=False,
            privacy_status=privacy_status,
            step_index=step_index,
            progress_message="Waiting for your clarification",
        )

    def ensure_goal_present(self, session: SessionRecord) -> Optional[GuidanceResponse]:
        if not session.user_goal:
            return GuidanceResponse(
                state=MascotState.LISTENING,
                instruction="Tell me what you'd like to do on this screen.",
                target_coordinates=None,
                target_confidence=0.0,
                requires_clarification=True,
                task_completed=False,
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
                progress_message="Ready for your task",
            )
        return None


task_planning_agent = TaskPlanningAgent()
