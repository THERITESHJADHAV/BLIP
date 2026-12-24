"""REST API endpoints for BLIP (guidance-only, no device-control endpoints)."""

from typing import Optional

from fastapi import APIRouter, File, Header, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse

from ..config import FRONTEND_DIR, get_settings
from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.messages import (
    FrameUploadRequest,
    HealthResponse,
    SessionActionResponse,
    SessionStartRequest,
    SessionStartResponse,
    SessionStatusResponse,
    VoiceInputRequest,
    WebSocketGuidanceMessage,
)
from ..services.frame_service import frame_service
from ..services.guidance_service import guidance_service
from ..services.session_service import SessionAuthError, SessionNotFoundError, session_service
from ..utils.image_utils import ImageValidationError
from .websocket import ws_manager

router = APIRouter()


def _extract_token(authorization: Optional[str], query_token: Optional[str]) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if query_token:
        return query_token.strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing session authorization token.",
    )


def _authorize(session_id: str, authorization: Optional[str], query_token: Optional[str]):
    token = _extract_token(authorization, query_token)
    try:
        record = session_service.verify_session(session_id, token)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except SessionAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    if not session_service.check_rate_limit(session_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Slow down frame/request frequency.",
        )
    return record, token


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        ai_provider=settings.ai_provider,
        ai_configured=bool(settings.gemini_api_key),
        privacy_fail_closed=settings.privacy_fail_closed,
        active_sessions=session_service.active_count(),
    )


@router.get("/overlay", response_class=HTMLResponse)
async def get_overlay() -> HTMLResponse:
    overlay_file = FRONTEND_DIR / "templates" / "overlay.html"
    if not overlay_file.exists():
        raise HTTPException(status_code=404, detail="Overlay template not found.")
    return HTMLResponse(content=overlay_file.read_text(encoding="utf-8"))


@router.post("/api/session/start", response_model=SessionStartResponse)
async def start_session(payload: Optional[SessionStartRequest] = None) -> SessionStartResponse:
    req = payload or SessionStartRequest()
    record, raw_token = session_service.create_session(
        user_goal=req.user_goal,
        voice_enabled=req.voice_enabled,
    )
    return SessionStartResponse(
        session_id=record.session_id,
        session_token=raw_token,
        expires_at=record.expires_at,
        websocket_path=f"/ws/session/{record.session_id}",
        mascot_state=record.mascot_state,
    )


@router.post("/api/session/pause", response_model=SessionActionResponse)
async def pause_session(
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> SessionActionResponse:
    record, raw_token = _authorize(session_id, authorization, token)
    try:
        updated = session_service.pause_session(record.session_id, raw_token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        session_id,
        WebSocketGuidanceMessage(
            type="status",
            session_id=session_id,
            session_state=updated.state,
            guidance=GuidanceResponse(
                state=MascotState.PAUSED,
                instruction="Session paused.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=updated.current_step_index,
            ),
        ),
    )
    return SessionActionResponse(
        session_id=updated.session_id,
        state=updated.state,
        mascot_state=updated.mascot_state,
        message="Session paused.",
    )


@router.post("/api/session/resume", response_model=SessionActionResponse)
async def resume_session(
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> SessionActionResponse:
    record, raw_token = _authorize(session_id, authorization, token)
    try:
        updated = session_service.resume_session(record.session_id, raw_token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await ws_manager.broadcast(
        session_id,
        WebSocketGuidanceMessage(
            type="status",
            session_id=session_id,
            session_state=updated.state,
            guidance=GuidanceResponse(
                state=updated.mascot_state,
                instruction="Session resumed. Observing your screen.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=updated.current_step_index,
            ),
        ),
    )
    return SessionActionResponse(
        session_id=updated.session_id,
        state=updated.state,
        mascot_state=updated.mascot_state,
        message="Session resumed.",
    )


@router.post("/api/session/stop", response_model=SessionActionResponse)
async def stop_session(
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> SessionActionResponse:
    record, raw_token = _authorize(session_id, authorization, token)
    updated = session_service.stop_session(record.session_id, raw_token)

    await ws_manager.broadcast(
        session_id,
        WebSocketGuidanceMessage(
            type="status",
            session_id=session_id,
            session_state=updated.state,
            guidance=GuidanceResponse(
                state=MascotState.IDLE,
                instruction="Session stopped.",
                privacy_status=PrivacyStatus.APPROVED,
                step_index=updated.current_step_index,
            ),
        ),
    )
    return SessionActionResponse(
        session_id=updated.session_id,
        state=updated.state,
        mascot_state=updated.mascot_state,
        message="Session stopped and temporary context cleared.",
    )


@router.get("/api/session/status", response_model=SessionStatusResponse)
async def session_status(
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> SessionStatusResponse:
    record, _ = _authorize(session_id, authorization, token)
    return SessionStatusResponse(
        session_id=record.session_id,
        state=record.state,
        mascot_state=record.mascot_state,
        user_goal=record.user_goal,
        current_step_index=record.current_step_index,
        total_steps_estimate=len(record.planned_steps),
        frame_count=record.frame_count,
        blocked_frame_count=record.blocked_frame_count,
        last_privacy_status=record.last_privacy_status,
        voice_enabled=record.voice_enabled,
        expires_at=record.expires_at,
        last_latency_ms=record.last_latency_ms,
    )


@router.post("/api/frame", response_model=GuidanceResponse)
async def upload_frame(
    request: Request,
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
    frame: Optional[UploadFile] = File(default=None),
) -> GuidanceResponse:
    record, _ = _authorize(session_id, authorization, token)
    settings = get_settings()

    async def _broadcast_stage(stage_state: MascotState, stage_msg: str) -> None:
        await ws_manager.broadcast(
            session_id,
            WebSocketGuidanceMessage(
                type="status",
                session_id=session_id,
                session_state=record.state,
                guidance=GuidanceResponse(
                    state=stage_state,
                    instruction=stage_msg,
                    privacy_status=PrivacyStatus.APPROVED,
                    step_index=record.current_step_index,
                ),
            ),
        )

    try:
        if frame is not None:
            raw_bytes = await frame.read(settings.max_frame_bytes + 1)
            guidance = await frame_service.handle_frame_bytes(record, raw_bytes, on_stage=_broadcast_stage)
        else:
            body = await request.json()
            req_model = FrameUploadRequest.model_validate(body)
            guidance = await frame_service.handle_frame_base64(
                record, req_model.image_base64, on_stage=_broadcast_stage
            )
    except ImageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid frame request.") from exc

    msg_type = "privacy" if guidance.privacy_status != PrivacyStatus.APPROVED else (
        "completed" if guidance.task_completed else "guidance"
    )
    await ws_manager.broadcast(
        session_id,
        WebSocketGuidanceMessage(
            type=msg_type,
            session_id=session_id,
            session_state=record.state,
            guidance=guidance,
        ),
    )
    return guidance


@router.post("/api/voice", response_model=GuidanceResponse)
async def submit_voice(
    payload: VoiceInputRequest,
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> GuidanceResponse:
    record, raw_token = _authorize(session_id, authorization, token)
    guidance = guidance_service.process_voice_or_text(record, raw_token, payload.transcript)

    await ws_manager.broadcast(
        session_id,
        WebSocketGuidanceMessage(
            type="guidance",
            session_id=session_id,
            session_state=record.state,
            guidance=guidance,
        ),
    )
    return guidance
