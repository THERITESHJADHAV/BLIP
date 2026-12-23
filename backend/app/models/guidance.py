"""Strict guidance response models and safety enums."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MascotState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    OBSERVING = "OBSERVING"
    THINKING = "THINKING"
    GUIDING = "GUIDING"
    WAITING = "WAITING"
    CLARIFYING = "CLARIFYING"
    PAUSED = "PAUSED"
    PRIVACY_PROTECTED = "PRIVACY_PROTECTED"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


class ArrowDirection(str, Enum):
    UP = "UP"
    DOWN = "DOWN"
    LEFT = "LEFT"
    RIGHT = "RIGHT"
    NONE = "NONE"


class PrivacyStatus(str, Enum):
    APPROVED = "APPROVED"
    BLOCKED = "BLOCKED"
    UNCERTAIN = "UNCERTAIN"


class TargetCoordinates(BaseModel):
    """Normalized [0, 1] bounding box for visual guidance highlights only."""

    model_config = ConfigDict(extra="forbid")

    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    width: float = Field(..., gt=0.0, le=1.0)
    height: float = Field(..., gt=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "TargetCoordinates":
        if self.x + self.width > 1.001:
            raise ValueError("x + width must not exceed 1.0")
        if self.y + self.height > 1.001:
            raise ValueError("y + height must not exceed 1.0")
        # Clamp tiny float rounding overflow to 1.0
        self.width = min(self.width, 1.0 - self.x)
        self.height = min(self.height, 1.0 - self.y)
        return self


class GuidanceResponse(BaseModel):
    """Strict guidance-only output contract. Never contains executable actions."""

    model_config = ConfigDict(extra="forbid")

    state: MascotState
    instruction: str = Field(..., min_length=1, max_length=280)
    target_coordinates: Optional[TargetCoordinates] = None
    target_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    arrow_direction: ArrowDirection = ArrowDirection.NONE
    requires_clarification: bool = False
    task_completed: bool = False
    privacy_status: PrivacyStatus = PrivacyStatus.BLOCKED
    step_index: int = Field(default=0, ge=0)
    total_steps_estimate: Optional[int] = Field(default=None, ge=1, le=50)
    target_label: Optional[str] = Field(default=None, max_length=80)
    progress_message: Optional[str] = Field(default=None, max_length=200)
    error_message: Optional[str] = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def enforce_uncertainty_and_privacy(self) -> "GuidanceResponse":
        # If target is uncertain, coordinates must be null rather than invented.
        if self.target_coordinates is not None and self.target_confidence < 0.45:
            self.target_coordinates = None
            self.arrow_direction = ArrowDirection.NONE
        if self.privacy_status != PrivacyStatus.APPROVED:
            # Never emit target coordinates if privacy is not approved
            self.target_coordinates = None
            self.arrow_direction = ArrowDirection.NONE
        return self
