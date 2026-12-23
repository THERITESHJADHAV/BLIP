"""Tests for session lifecycle, token verification, expiration, and cleanup."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.models.guidance import MascotState
from backend.app.models.session import SessionState
from backend.app.services.session_service import SessionAuthError, SessionNotFoundError, SessionService


def test_session_create_verify_pause_resume_stop() -> None:
    svc = SessionService()
    record, token = svc.create_session(user_goal="Find notification settings")
    assert record.state == SessionState.ACTIVE
    assert svc.verify_session(record.session_id, token).session_id == record.session_id

    paused = svc.pause_session(record.session_id, token)
    assert paused.state == SessionState.PAUSED
    assert paused.mascot_state == MascotState.PAUSED

    resumed = svc.resume_session(record.session_id, token)
    assert resumed.state == SessionState.ACTIVE

    stopped = svc.stop_session(record.session_id, token)
    assert stopped.state == SessionState.STOPPED
    assert stopped.mascot_state == MascotState.IDLE


def test_session_rejects_invalid_token_and_unknown_id() -> None:
    svc = SessionService()
    record, _ = svc.create_session()
    with pytest.raises(SessionAuthError):
        svc.verify_session(record.session_id, "wrong-token")
    with pytest.raises(SessionNotFoundError):
        svc.verify_session("nonexistent", "any")


def test_session_expiration_and_cleanup() -> None:
    svc = SessionService()
    record, token = svc.create_session()
    record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)

    with pytest.raises(SessionAuthError):
        svc.verify_session(record.session_id, token)

    removed = svc.cleanup_expired_and_stopped()
    assert removed == 1
    assert svc.active_count() == 0
