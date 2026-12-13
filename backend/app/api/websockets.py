"""
WebSocket endpoints.

WS /ws/presence?token=<child_jwt>
    Persistent connection for live friend presence and social notifications.

WS /ws/sessions/{id}?token=<child_jwt>
    Live session room for English practice (AI Tutor powered by AI Core).
"""
from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from backend.app.core.dependencies import decode_ws_token
from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession
from backend.app.db.session import get_session
from backend.app.services import rtc_service, session_room_service as rooms, session_turn_service as turns
from backend.app.services.ai_runtime import get_ai_runtime
from backend.app.services.curriculum_catalog import get_curriculum_catalog
from backend.app.services.friendship_service import friend_ids

router = APIRouter()


# ---------------------------------------------------------------------------
# WS /ws/presence
# ---------------------------------------------------------------------------

@router.websocket("/presence")
async def ws_presence(ws: WebSocket, token: str = Query(...)):
    db = get_session()
    try:
        child = decode_ws_token(token, db)
    except Exception:
        await ws.close(code=4001)
        db.close()
        return

    child_id = child.id
    friends = friend_ids(db, child_id)
    db.close()

    await manager.connect_presence(child_id, ws)
    await manager.notify_presence_change(child_id, online=True, friend_ids=friends)

    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect_presence(child_id, ws)
        if not manager.is_online(child_id):
            with get_session() as db2:
                offline_friend_ids = friend_ids(db2, child_id)
            await manager.notify_presence_change(child_id, online=False, friend_ids=offline_friend_ids)
            for sockets in list(manager.sessions.values()):
                room_socket = sockets.get(child_id)
                if room_socket:
                    await manager.close_socket(room_socket, code=4008)


# ---------------------------------------------------------------------------
# WS /ws/sessions/{session_id}
# ---------------------------------------------------------------------------

@router.websocket("/sessions/{session_id}")
async def ws_session(session_id: str, ws: WebSocket, token: str = Query(...)):
    with get_session() as db:
        try:
            child = decode_ws_token(token, db)
        except (HTTPException, KeyError, ValueError):
            await ws.close(code=4001)
            return
        try:
            rooms.require_online_pair(rooms.require_room_member(db, session_id, child.id))
        except (HTTPException, ApiError):
            await ws.close(code=4003)
            return
        db.expunge(child)

    try:
        await manager.connect_session(session_id, child.id, ws, {
            "type": "rtc_config", "iceServers": rtc_service.ice_servers(child.id),
        })
        await rooms.publish_participants(session_id)
        await manager.broadcast_to_session(
            session_id, {"type": "joined", "user": {"id": child.id, "name": child.name}},
            exclude_child_id=child.id,
        )
        while manager.is_session_socket(session_id, child.id, ws):
            frame = await ws.receive()
            if frame["type"] == "websocket.disconnect":
                break
            raw = frame.get("text")
            if not raw or len(raw) > 24_000:
                continue
            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, RecursionError):
                continue
            if not isinstance(data, dict):
                continue
            if data.get("type") == "rtc_signal":
                await rtc_service.relay_signal(session_id, child.id, ws, data)
            elif data.get("type") == "message" and manager.is_session_socket(session_id, child.id, ws):
                await _queue_text_turn(ws, session_id, child, data.get("text"))

    except WebSocketDisconnect:
        pass
    finally:
        if manager.disconnect_session(session_id, child.id, ws):
            if manager.session_participant_count(session_id) == 0:
                turns.clear_turns(session_id)
            else:
                await rooms.publish_participants(session_id)


async def _queue_text_turn(ws: WebSocket, session_id: str, child: Child, text: object) -> None:
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        return
    try:
        with get_session() as db:
            generation, participants = rooms.require_active_room(db, session_id, child.id)
            session_title = db.get(EnglishSession, session_id).title
        overrides = ws.app.dependency_overrides
        runtime = overrides.get(get_ai_runtime, get_ai_runtime)()
        catalog = overrides.get(get_curriculum_catalog, get_curriculum_catalog)()
        turns.queue_turn(session_id, turns.RoomTurn(
            generation, session_title, child, participants, text.strip(), runtime, catalog,
        ))
    except (HTTPException, ApiError) as exc:
        code = exc.code if isinstance(exc, ApiError) else "friend_unavailable"
        await ws.send_json({"type": "error", "code": code})
