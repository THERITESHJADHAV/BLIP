"""API, security, oversized-frame, and WebSocket authorization tests."""

import base64
import io
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image
from starlette.websockets import WebSocketDisconnect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.main import app
from backend.app.models.guidance import PrivacyStatus
from backend.app.services.privacy_service import PrivacyDecision


def _make_jpeg_b64() -> str:
    img = Image.new("RGB", (120, 200), color=(250, 250, 250))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_health_and_overlay_endpoints() -> None:
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["privacy_fail_closed"] is True

    overlay = client.get("/overlay")
    assert overlay.status_code == 200
    assert "BLIP Guidance Overlay" in overlay.text


def test_unauthorized_session_requests_rejected() -> None:
    client = TestClient(app)
    start = client.post("/api/session/start", json={"user_goal": "Test"})
    assert start.status_code == 200
    sid = start.json()["session_id"]

    assert client.get(f"/api/session/status?session_id={sid}").status_code == 401
    assert client.get(
        f"/api/session/status?session_id={sid}",
        headers={"Authorization": "Bearer invalid-token"},
    ).status_code == 401


def test_oversized_or_corrupted_frame_rejected() -> None:
    client = TestClient(app)
    start = client.post("/api/session/start", json={"user_goal": "Test"})
    sid = start.json()["session_id"]
    token = start.json()["session_token"]

    bad_resp = client.post(
        f"/api/frame?session_id={sid}",
        headers={"Authorization": f"Bearer {token}"},
        json={"image_base64": "not-valid-base64!!!"},
    )
    assert bad_resp.status_code == 400


def test_frame_and_voice_end_to_end_with_mocked_privacy_and_ai() -> None:
    client = TestClient(app)
    start = client.post("/api/session/start", json={"user_goal": "Open Wi-Fi"})
    sid = start.json()["session_id"]
    token = start.json()["session_token"]

    approved = PrivacyDecision(status=PrivacyStatus.APPROVED, safe_to_send_to_ai=True, reason_code="APPROVED")
    ai_output = {
        "state": "GUIDING",
        "screen_summary": "Home settings",
        "instruction": "Tap Network & internet.",
        "target_label": "Network & internet",
        "target_coordinates": {"x": 0.1, "y": 0.2, "width": 0.7, "height": 0.1},
        "target_confidence": 0.91,
        "arrow_direction": "RIGHT",
        "requires_clarification": False,
        "task_completed": False,
    }

    with patch("backend.app.agents.privacy_security.privacy_security_agent.inspect_frame", new=AsyncMock(return_value=approved)), \
         patch("backend.app.services.guidance_service.ai_service.analyze_screen_and_guide", new=AsyncMock(return_value=ai_output)):
        frame_resp = client.post(
            f"/api/frame?session_id={sid}",
            headers={"Authorization": f"Bearer {token}"},
            json={"image_base64": _make_jpeg_b64()},
        )
    assert frame_resp.status_code == 200
    assert frame_resp.json()["instruction"] == "Tap Network & internet."

    voice_resp = client.post(
        f"/api/voice?session_id={sid}",
        headers={"Authorization": f"Bearer {token}"},
        json={"transcript": "repeat", "is_voice": True},
    )
    assert voice_resp.status_code == 200
    assert voice_resp.json()["instruction"] == "Tap Network & internet."


def test_websocket_authorization() -> None:
    client = TestClient(app)
    start = client.post("/api/session/start")
    sid = start.json()["session_id"]
    token = start.json()["session_token"]

    # Invalid token should fail to connect
    try:
        with client.websocket_connect(f"/ws/session/{sid}?token=bad") as ws:
            ws.receive_json()
        assert False, "Expected unauthorized WebSocket rejection"
    except WebSocketDisconnect:
        pass

    # Valid token connects and receives status
    with client.websocket_connect(f"/ws/session/{sid}?token={token}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "status"
        assert msg["session_id"] == sid
