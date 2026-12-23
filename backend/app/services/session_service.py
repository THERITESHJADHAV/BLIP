"""In-memory session management with short-lived tokens and safe redaction."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

from ..config import get_settings
from ..models.guidance import GuidanceResponse, MascotState, PrivacyStatus
from ..models.session import SessionRecord, SessionState


class SessionAuthError(PermissionError):
    """Raised when session token is missing, invalid, or expired."""


class SessionNotFoundError(KeyError):
    """Raised when session_id does not exist."""


class SessionService:
    """Manages temporary in-memory BLIP guidance sessions."""

    def __init__(self) -> None:
        self._sessions: Dict[str, SessionRecord] = {}
        self._rate_buckets: Dict[str, list[float]] = {}

    @staticmethod
    def _hash_token(token: str, secret: str) -> str:
        return hmac.new(secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()

    def create_session(
        self,
        user_goal: Optional[str] = None,
        voice_enabled: bool = True,
    ) -> Tuple[SessionRecord, str]:
        settings = get_settings()
        session_id = f"blip_{secrets.token_urlsafe(12)}"
        raw_token = secrets.token_urlsafe(24)
        token_hash = self._hash_token(raw_token, settings.session_secret_key)
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=settings.session_ttl_seconds)

        record = SessionRecord(
            session_id=session_id,
            token_hash=token_hash,
            state=SessionState.ACTIVE,
            mascot_state=MascotState.LISTENING if not user_goal else MascotState.OBSERVING,
            user_goal=user_goal.strip() if user_goal else None,
            voice_enabled=voice_enabled,
            created_at=now,
            updated_at=now,
            expires_at=expires_at,
        )
        self._sessions[session_id] = record
        return record, raw_token

    def verify_session(self, session_id: str, token: str) -> SessionRecord:
        record = self._sessions.get(session_id)
        if record is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")

        now = datetime.now(timezone.utc)
        if now >= record.expires_at or record.state == SessionState.EXPIRED:
            record.state = SessionState.EXPIRED
            raise SessionAuthError("Session has expired.")

        settings = get_settings()
        expected_hash = self._hash_token(token, settings.session_secret_key)
        if not hmac.compare_digest(expected_hash, record.token_hash):
            raise SessionAuthError("Invalid session token.")

        return record

    def get_session(self, session_id: str) -> SessionRecord:
        record = self._sessions.get(session_id)
        if record is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")
        return record

    def check_rate_limit(self, session_id: str) -> bool:
        """Simple sliding-window per-minute rate limiter."""
        settings = get_settings()
        now_ts = datetime.now(timezone.utc).timestamp()
        cutoff = now_ts - 60.0
        bucket = [ts for ts in self._rate_buckets.get(session_id, []) if ts >= cutoff]
        if len(bucket) >= settings.rate_limit_requests_per_minute:
            self._rate_buckets[session_id] = bucket
            return False
        bucket.append(now_ts)
        self._rate_buckets[session_id] = bucket
        return True

    def pause_session(self, session_id: str, token: str) -> SessionRecord:
        record = self.verify_session(session_id, token)
        if record.state == SessionState.STOPPED:
            raise ValueError("Cannot pause a stopped session.")
        record.state = SessionState.PAUSED
        record.mascot_state = MascotState.PAUSED
        record.updated_at = datetime.now(timezone.utc)
        return record

    def resume_session(self, session_id: str, token: str) -> SessionRecord:
        record = self.verify_session(session_id, token)
        if record.state == SessionState.STOPPED:
            raise ValueError("Cannot resume a stopped session.")
        record.state = SessionState.ACTIVE
        record.mascot_state = MascotState.OBSERVING if record.user_goal else MascotState.LISTENING
        record.updated_at = datetime.now(timezone.utc)
        return record

    def stop_session(self, session_id: str, token: str) -> SessionRecord:
        record = self.verify_session(session_id, token)
        record.state = SessionState.STOPPED
        record.mascot_state = MascotState.IDLE
        record.last_screen_summary = None
        record.planned_steps.clear()
        record.updated_at = datetime.now(timezone.utc)
        return record

    def record_frame_result(
        self,
        record: SessionRecord,
        guidance: GuidanceResponse,
        latency_ms: float,
        screen_summary: Optional[str] = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        record.frame_count += 1
        if guidance.privacy_status != PrivacyStatus.APPROVED:
            record.blocked_frame_count += 1
        record.last_privacy_status = guidance.privacy_status
        record.mascot_state = guidance.state
        record.last_instruction = guidance.instruction
        record.last_guidance = guidance
        record.last_latency_ms = round(latency_ms, 2)
        record.last_frame_at = now
        record.updated_at = now
        if screen_summary:
            record.last_screen_summary = screen_summary[:400]

    def cleanup_expired_and_stopped(self, stopped_grace_seconds: int = 300) -> int:
        """Remove expired or long-stopped sessions from memory."""
        now = datetime.now(timezone.utc)
        to_remove = []
        for sid, rec in self._sessions.items():
            if now >= rec.expires_at:
                to_remove.append(sid)
            elif rec.state == SessionState.STOPPED and (now - rec.updated_at).total_seconds() > stopped_grace_seconds:
                to_remove.append(sid)
        for sid in to_remove:
            self._sessions.pop(sid, None)
            self._rate_buckets.pop(sid, None)
        return len(to_remove)

    def active_count(self) -> int:
        return sum(1 for r in self._sessions.values() if r.state in (SessionState.ACTIVE, SessionState.PAUSED))


session_service = SessionService()
