"""
In-memory WebSocket connection manager.

Tracks:
  - Presence connections: child_id -> WebSocket
  - Session room connections: session_id -> {child_id -> WebSocket}

This is a single-process in-memory implementation.
For multi-instance deployments, replace with a Redis-backed pub/sub broker.
"""
from __future__ import annotations

from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    def __init__(self) -> None:
        # child_id -> WebSocket
        self.presence: dict[int, set[WebSocket]] = {}
        # session_id -> {child_id -> WebSocket}
        self.sessions: dict[str, dict[int, WebSocket]] = {}
        self._session_generations: dict[str, str] = {}

    # ------------------------------------------------------------------
    # Presence
    # ------------------------------------------------------------------

    async def connect_presence(self, child_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self.presence.setdefault(child_id, set()).add(ws)

    def disconnect_presence(self, child_id: int, ws: WebSocket) -> None:
        sockets = self.presence.get(child_id)
        if sockets is not None:
            sockets.discard(ws)
            if not sockets:
                del self.presence[child_id]

    def is_online(self, child_id: int) -> bool:
        return child_id in self.presence

    async def notify_presence_change(
        self, child_id: int, online: bool, friend_ids: list[int]
    ) -> None:
        """Push an online-status change to all connected friends."""
        message = {"type": "presence", "userId": child_id, "online": online}
        for fid in friend_ids:
            await self.send_to_child(fid, message)

    async def send_to_child(self, child_id: int, message: dict) -> None:
        """Send a message to a specific child's presence socket."""
        for ws in list(self.presence.get(child_id, ())):
            try:
                await ws.send_json(message)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Session rooms
    # ------------------------------------------------------------------

    async def connect_session(
        self, session_id: str, child_id: int, ws: WebSocket, initial_message: dict | None = None
    ) -> None:
        await ws.accept()
        if initial_message is not None:
            await ws.send_json(initial_message)
        if session_id not in self.sessions:
            self.sessions[session_id] = {}
        previous = self.sessions[session_id].get(child_id)
        self.sessions[session_id][child_id] = ws
        self._session_generations[session_id] = uuid4().hex
        if previous:
            await self.close_socket(previous, code=4000)

    def disconnect_session(self, session_id: str, child_id: int, ws: WebSocket) -> bool:
        if self.sessions.get(session_id, {}).get(child_id) is ws:
            self.sessions[session_id].pop(child_id, None)
            self._session_generations.pop(session_id, None)
            if not self.sessions[session_id]:
                del self.sessions[session_id]
            return True
        return False

    @staticmethod
    async def close_socket(ws: WebSocket, code: int) -> None:
        try:
            await ws.close(code=code)
        except (RuntimeError, OSError, WebSocketDisconnect):
            pass

    def session_participant_count(self, session_id: str) -> int:
        return len(self.sessions.get(session_id, {}))

    def session_generation(self, session_id: str) -> str | None:
        if self.session_participant_count(session_id) == 2:
            return self._session_generations.get(session_id)
        return None

    def is_session_socket(self, session_id: str, child_id: int, ws: WebSocket) -> bool:
        return self.sessions.get(session_id, {}).get(child_id) is ws

    async def broadcast_to_session(
        self,
        session_id: str,
        message: dict,
        exclude_child_id: int | None = None,
        *,
        generation: str | None = None,
    ) -> None:
        """Send a message to all participants in a session, optionally excluding one."""
        for child_id, ws in list(self.sessions.get(session_id, {}).items()):
            if generation is not None and generation != self.session_generation(session_id):
                return
            if child_id == exclude_child_id:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                pass


# Global singleton shared across the entire application process
manager = ConnectionManager()
