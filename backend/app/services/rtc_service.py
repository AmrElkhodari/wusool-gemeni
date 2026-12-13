"""Provide private WebRTC signaling and short-lived TURN credentials."""
from base64 import b64encode
import hmac
from time import time

from fastapi import WebSocket
from pydantic import ValidationError

from backend.app.core.config import settings
from backend.app.core.websocket_manager import manager
from backend.app.schemas.session import RTCSignal


def ice_servers(child_id: int) -> list[dict]:
    servers = []
    if settings.rtc_stun_urls:
        servers.append({"urls": settings.rtc_stun_urls})
    if settings.rtc_turn_urls and settings.rtc_turn_secret:
        # coturn REST API: expiry and username signed with the shared secret.
        username = f"{int(time()) + 3600}:{child_id}"
        token = hmac.digest(settings.rtc_turn_secret.encode(), username.encode(), "sha1")
        servers.append({
            "urls": settings.rtc_turn_urls, "username": username,
            "credential": b64encode(token).decode(),
        })
    return servers


async def relay_signal(session_id: str, child_id: int, ws: WebSocket, data: dict) -> None:
    if not manager.is_session_socket(session_id, child_id, ws):
        return
    try:
        event = RTCSignal.model_validate(data)
    except ValidationError:
        return
    if manager.session_generation(session_id) != event.generation:
        return
    sockets = manager.sessions[session_id]
    if any(not manager.is_online(member_id) for member_id in sockets):
        return
    initiator = min(sockets)
    signal_type = event.signal.type
    if (signal_type == "offer" and child_id != initiator) or (signal_type in ("answer", "start") and child_id == initiator):
        return
    await manager.broadcast_to_session(
        session_id, {"type": "rtc_signal", **event.model_dump(exclude_none=True)},
        exclude_child_id=child_id, generation=event.generation,
    )
