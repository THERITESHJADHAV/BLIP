"""Session state and temporary in-memory context models."""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .guidance import GuidanceResponse, MascotState, PrivacyStatus


class SessionState(str, Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    EXPIRED = "EXPIRED"


class TaskStep(BaseModel):
    """A single planned manual step for the user."""

    model_config = ConfigDict(extra="forbid")

    step_number: int = Field(..., ge=1)
    description: str = Field(..., min_length=1, max_length=240)
    expected_outcome: str = Field(default="", max_length=240)
    completed: bool = False


class SessionRecord(BaseModel):
    """In-memory session record. Never stores raw screenshots or raw sensitive OCR text."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    token_hash: str
    state: SessionState = SessionState.ACTIVE
    mascot_state: MascotState = MascotState.IDLE
    user_goal: Optional[str] = Field(default=None, max_length=500)
    current_app_context: Optional[str] = Field(default=None, max_length=120)
    last_screen_summary: Optional[str] = Field(default=None, max_length=400)
    last_instruction: Optional[str] = Field(default=None, max_length=280)
    last_privacy_status: PrivacyStatus = PrivacyStatus.APPROVED
    last_guidance: Optional[GuidanceResponse] = None
    planned_steps: List[TaskStep] = Field(default_factory=list)
    current_step_index: int = Field(default=0, ge=0)
    frame_count: int = Field(default=0, ge=0)
    blocked_frame_count: int = Field(default=0, ge=0)
    voice_enabled: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime
    last_frame_at: Optional[datetime] = None
    last_latency_ms: Optional[float] = None
