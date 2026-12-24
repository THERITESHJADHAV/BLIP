"""Guidance orchestration service coordinating the 8 logical agent modules."""

import time
from typing import Awaitable, Callable, Optional

from PIL import Image
import numpy as np

from ..agents.guidance_generation import GuidanceValidationError, guidance_generation_agent
from ..agents.intent_understanding import VoiceCommand, intent_understanding_agent
from ..agents.privacy_security import privacy_security_agent
from ..agents.progress_recovery import progress_recovery_agent
from ..agents.screen_understanding import screen_understanding_agent
from ..agents.task_planning import task_planning_agent
from ..agents.visual_guidance import visual_guidance_agent
from ..agents.voice_conversation import voice_conversation_agent
from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.session import SessionRecord, SessionState
from ..utils.image_utils import encode_jpeg_for_ai
from .ai_service import AIProviderError, ai_service
from .session_service import session_service


class GuidanceService:
    """Coordinates privacy screening, AI reasoning, validation, and voice/task state."""

    async def process_screen_frame(
        self,
        session: SessionRecord,
        pil_image: Image.Image,
        bgr_image: np.ndarray,
        on_stage: Optional[Callable[[MascotState, str], Awaitable[None]]] = None,
    ) -> GuidanceResponse:
        started = time.perf_counter()

        if session.state == SessionState.PAUSED:
            return GuidanceResponse(
                state=MascotState.PAUSED,
                instruction="BLIP is paused. Tap Resume when you are ready.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
                progress_message="Session paused",
            )

        if session.state != SessionState.ACTIVE:
            return GuidanceResponse(
                state=MascotState.IDLE,
                instruction="Session is not active.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
            )

        # 1. MANDATORY: Local fail-closed privacy screening before ANY external AI request
        if on_stage is not None:
            await on_stage(MascotState.OBSERVING, "Observing screen...")
        privacy_decision = await privacy_security_agent.inspect_frame(bgr_image)
        if not privacy_decision.safe_to_send_to_ai:
            guidance = privacy_security_agent.build_privacy_blocked_response(
                privacy_decision,
                step_index=session.current_step_index,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            session_service.record_frame_result(session, guidance, latency_ms)
            return guidance

        # 2. Check if user has provided a goal yet
        missing_goal = task_planning_agent.ensure_goal_present(session)
        if missing_goal is not None:
            latency_ms = (time.perf_counter() - started) * 1000.0
            session_service.record_frame_result(session, missing_goal, latency_ms)
            return missing_goal

        # 3. Privacy approved -> compress in-memory JPEG and invoke multimodal AI
        if on_stage is not None:
            await on_stage(MascotState.THINKING, "Thinking...")
        jpeg_bytes = encode_jpeg_for_ai(pil_image)
        try:
            ai_payload = await ai_service.analyze_screen_and_guide(
                jpeg_bytes=jpeg_bytes,
                user_goal=session.user_goal or "",
                previous_summary=session.last_screen_summary,
                previous_instruction=session.last_instruction,
                step_index=session.current_step_index + 1,
            )
            screen_analysis = screen_understanding_agent.extract_screen_analysis(ai_payload)
            next_step = session.current_step_index + 1
            guidance = guidance_generation_agent.validate_and_build(
                ai_payload=ai_payload,
                screen_analysis=screen_analysis,
                step_index=next_step,
            )
            guidance = visual_guidance_agent.refine_visuals(guidance)
            guidance = progress_recovery_agent.evaluate_transition(
                session=session,
                guidance=guidance,
                new_screen_summary=screen_analysis.screen_summary,
            )
            task_planning_agent.record_step(
                session,
                instruction=guidance.instruction,
                completed=guidance.task_completed,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            session_service.record_frame_result(
                session,
                guidance,
                latency_ms,
                screen_summary=screen_analysis.screen_summary,
            )
            return guidance

        except (AIProviderError, GuidanceValidationError) as exc:
            guidance = progress_recovery_agent.build_error_recovery_response(
                message=str(exc),
                step_index=session.current_step_index,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            session_service.record_frame_result(session, guidance, latency_ms)
            return guidance

    def process_voice_or_text(
        self,
        session: SessionRecord,
        token: str,
        transcript: str,
    ) -> GuidanceResponse:
        intent = intent_understanding_agent.parse_input(transcript)

        if intent.needs_clarification:
            return task_planning_agent.build_clarification_response(
                question=intent.clarification_prompt or "Could you clarify what you need help with?",
                step_index=session.current_step_index,
            )

        if intent.command == VoiceCommand.PAUSE:
            session_service.pause_session(session.session_id, token)
            return GuidanceResponse(
                state=MascotState.PAUSED,
                instruction="Paused. Say or tap Resume whenever you're ready.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
                progress_message="Session paused",
            )

        if intent.command == VoiceCommand.RESUME:
            session_service.resume_session(session.session_id, token)
            return GuidanceResponse(
                state=MascotState.OBSERVING,
                instruction="Resumed! Show me your screen and I'll guide you.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
                progress_message="Observing screen",
            )

        if intent.command == VoiceCommand.STOP:
            session_service.stop_session(session.session_id, token)
            return GuidanceResponse(
                state=MascotState.IDLE,
                instruction="Session stopped. Take care!",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=session.current_step_index,
                progress_message="Session stopped",
            )

        if intent.command == VoiceCommand.REPEAT:
            return voice_conversation_agent.build_repeat_response(session)

        if intent.command == VoiceCommand.CLARIFY_FEEDBACK:
            return task_planning_agent.build_clarification_response(
                question="Got it—let's take another look. Please keep the screen visible and tell me what looks different.",
                step_index=session.current_step_index,
            )

        # Otherwise it's a task goal
        task_planning_agent.set_user_goal(session, intent.cleaned_text)
        return GuidanceResponse(
            state=MascotState.OBSERVING,
            instruction=f"Got it! I'll help you: {intent.cleaned_text}. Observing your screen now.",
            privacy_status=PrivacyStatus.APPROVED,
            step_index=0,
            progress_message="Goal set — observing screen",
        )


guidance_service = GuidanceService()
