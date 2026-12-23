"""WebSocket connection manager and guidance-only endpoint."""

import logging
from typing import Dict, Set

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from ..models.messages import WebSocketGuidanceMessage
from ..services.session_service import SessionAuthError, SessionNotFoundError, session_service

logger = logging.getLogger("blip.ws")

ws_router = APIRouter()


class ConnectionManager:
    """Manages authorized WebSocket connections per session."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(session_id, set()).add(websocket)

    def disconnect(self, session_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(session_id)
        if conns:
            conns.discard(websocket)
            if not conns:
                self._connections.pop(session_id, None)

    async def broadcast(self, session_id: str, message: WebSocketGuidanceMessage) -> None:
        conns = list(self._connections.get(session_id, set()))
        if not conns:
            return
        payload = message.model_dump(mode="json")
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(session_id, ws)


ws_manager = ConnectionManager()


@ws_router.websocket("/ws/session/{session_id}")
async def session_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(default=""),
) -> None:
    auth_token = token
    if not auth_token:
        header_auth = websocket.headers.get("authorization", "")
        if header_auth.lower().startswith("bearer "):
            auth_token = header_auth[7:].strip()

    try:
        record = session_service.verify_session(session_id, auth_token)
    except (SessionNotFoundError, SessionAuthError):
        await websocket.close(code=1008, reason="Unauthorized session")
        return

    await ws_manager.connect(session_id, websocket)
    try:
        initial_msg = WebSocketGuidanceMessage(
            type="status",
            session_id=session_id,
            session_state=record.state,
            guidance=record.last_guidance,
            message="Connected to BLIP guidance stream.",
        )
        await websocket.send_json(initial_msg.model_dump(mode="json"))

        while True:
            data = await websocket.receive_text()
            if data.strip().lower() == "ping":
                pong = WebSocketGuidanceMessage(
                    type="pong",
                    session_id=session_id,
                    session_state=record.state,
                )
                await websocket.send_json(pong.model_dump(mode="json"))
    except WebSocketDisconnect:
        ws_manager.disconnect(session_id, websocket)
    except Exception as exc:
        logger.warning("WebSocket closed with error (%s).", type(exc).__name__)
        ws_manager.disconnect(session_id, websocket)
