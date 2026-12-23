"""Module 8: Voice and Conversation Agent.

Consolidates:
- Text-to-Speech formatting
- Conversation Management Agent
"""

from ..models.guidance import GuidanceResponse
from ..models.session import SessionRecord


class VoiceConversationAgent:
    """Coordinates spoken instruction formatting and conversation state."""

    def format_for_speech(self, guidance: GuidanceResponse, session: SessionRecord) -> str:
        if not session.voice_enabled:
            return ""
        return guidance.instruction

    def build_repeat_response(self, session: SessionRecord) -> GuidanceResponse:
        if session.last_guidance is not None:
            return session.last_guidance
        from ..models.guidance import MascotState, PrivacyStatus

        return GuidanceResponse(
            state=session.mascot_state or MascotState.LISTENING,
            instruction=session.last_instruction or "I haven't given an instruction yet. Tell me what you'd like to do.",
            privacy_status=PrivacyStatus.APPROVED,
            step_index=session.current_step_index,
        )


voice_conversation_agent = VoiceConversationAgent()
