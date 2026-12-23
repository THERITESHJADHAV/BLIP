"""API request, response, and WebSocket message contracts."""

from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from .guidance import GuidanceResponse, MascotState, PrivacyStatus
from .session import SessionState


class SessionStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_goal: Optional[str] = Field(default=None, max_length=500)
    voice_enabled: bool = True
    screen_width: Optional[int] = Field(default=None, ge=100, le=10000)
    screen_height: Optional[int] = Field(default=None, ge=100, le=10000)


class SessionStartResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    session_token: str
    expires_at: datetime
    websocket_path: str
    mascot_state: MascotState = MascotState.IDLE


class SessionActionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    state: SessionState
    mascot_state: MascotState
    message: str


class SessionStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    state: SessionState
    mascot_state: MascotState
    user_goal: Optional[str] = None
    current_step_index: int = 0
    total_steps_estimate: int = 0
    frame_count: int = 0
    blocked_frame_count: int = 0
    last_privacy_status: PrivacyStatus = PrivacyStatus.APPROVED
    voice_enabled: bool = True
    expires_at: datetime
    last_latency_ms: Optional[float] = None


class FrameUploadRequest(BaseModel):
    """JSON alternative for frame upload (base64 JPEG/PNG); multipart is also supported."""

    model_config = ConfigDict(extra="forbid")

    image_base64: str = Field(..., min_length=16, max_length=3_000_000)
    screen_width: Optional[int] = Field(default=None, ge=100, le=10000)
    screen_height: Optional[int] = Field(default=None, ge=100, le=10000)
    orientation: Optional[str] = Field(default="portrait", max_length=20)


class VoiceInputRequest(BaseModel):
    """User-initiated voice transcript or text command."""

    model_config = ConfigDict(extra="forbid")

    transcript: str = Field(..., min_length=1, max_length=600)
    is_voice: bool = True


class WebSocketGuidanceMessage(BaseModel):
    """Guidance-only WebSocket payload. Never contains device-control commands."""

    model_config = ConfigDict(extra="forbid")

    type: str = Field(default="guidance", pattern="^(guidance|status|privacy|error|completed|pong)$")
    session_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    guidance: Optional[GuidanceResponse] = None
    session_state: Optional[SessionState] = None
    message: Optional[str] = Field(default=None, max_length=280)


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = "ok"
    app: str
    ai_provider: str
    ai_configured: bool
    privacy_fail_closed: bool
    active_sessions: int


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    detail: str
    code: str = "BLIP_ERROR"
