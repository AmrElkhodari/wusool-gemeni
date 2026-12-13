"""Queue room turns independently of signaling and share each synthesized reply."""
import asyncio
from collections import deque
from dataclasses import dataclass, field
import logging
from time import monotonic
from uuid import uuid4

from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.services import voice_service
from backend.app.services.ai_runtime import AIRuntime
from backend.app.services.curriculum_catalog import CurriculumCatalog
from backend.app.services.session_ai_service import clear_room_history, generate_session_ai_reply

logger = logging.getLogger(__name__)
MAX_QUEUED_TURNS = 4
SYNTHESIS_TIMEOUT = 15
AUDIO_TTL = 300
MAX_ROOM_CLIPS = 6


@dataclass
class RoomTurn:
    generation: str
    title: str
    speaker: Child
    participants: list[tuple[int, str]]
    text: str
    runtime: AIRuntime
    catalog: CurriculumCatalog
    spoken: bool = False


@dataclass
class RoomReply:
    generation: str
    id: str
    text: str


@dataclass
class RoomTurns:
    pending: deque[RoomTurn] = field(default_factory=deque)
    pending_audio: deque[RoomReply] = field(default_factory=deque)
    clips: dict[str, tuple[float, bytes]] = field(default_factory=dict)
    worker: asyncio.Task | None = None
    audio_worker: asyncio.Task | None = None

    def prune_clips(self) -> None:
        now = monotonic()
        for clip_id, (expires, _) in list(self.clips.items()):
            if expires <= now:
                del self.clips[clip_id]

    def save_clip(self, clip_id: str, audio: bytes) -> None:
        self.prune_clips()
        if len(self.clips) >= MAX_ROOM_CLIPS:
            del self.clips[next(iter(self.clips))]
        self.clips[clip_id] = (monotonic() + AUDIO_TTL, audio)


_rooms: dict[str, RoomTurns] = {}


def queue_turn(session_id: str, turn: RoomTurn) -> None:
    if manager.session_generation(session_id) != turn.generation:
        raise ApiError(409, "friend_unavailable", "Both children must join the room.")
    room = _rooms.setdefault(session_id, RoomTurns())
    if len(room.pending) + len(room.pending_audio) >= MAX_QUEUED_TURNS:
        raise ApiError(429, "session_busy", "Wait for the tutor before sending another message.")
    room.pending.append(turn)
    if room.worker is None or room.worker.done():
        room.worker = asyncio.create_task(_deliver_turns(session_id, room))


def get_clip(session_id: str, clip_id: str) -> bytes | None:
    room = _rooms.get(session_id)
    if room:
        room.prune_clips()
        clip = room.clips.get(clip_id)
        if clip:
            return clip[1]
    return None


def clear_turns(session_id: str) -> None:
    room = _rooms.pop(session_id, None)
    if room:
        for worker in (room.worker, room.audio_worker):
            if worker:
                worker.cancel()
    clear_room_history(session_id)


async def _deliver_turns(session_id: str, room: RoomTurns) -> None:
    while room.pending:
        turn = room.pending.popleft()
        if manager.session_generation(session_id) == turn.generation:
            await _deliver_turn(session_id, room, turn)


async def _deliver_turn(session_id: str, room: RoomTurns, turn: RoomTurn) -> None:
    async def broadcast(event: dict, exclude: int | None = None) -> None:
        await manager.broadcast_to_session(session_id, event, exclude, generation=turn.generation)

    speaker = turn.speaker
    await broadcast({
        "type": "message", "from": {"id": speaker.id, "name": speaker.name, "isAI": False},
        "text": turn.text, "audioUrl": None,
    }, exclude=None if turn.spoken else speaker.id)
    await broadcast({"type": "ai_typing", "value": True})
    try:
        reply = await generate_session_ai_reply(
            turn.runtime, turn.catalog, session_id=session_id, session_title=turn.title,
            speaker_child=speaker, participants=turn.participants, message_text=turn.text,
        )
        if manager.session_generation(session_id) != turn.generation:
            return
        clip = RoomReply(turn.generation, uuid4().hex, reply)
        await broadcast({
            "type": "message", "from": {"id": 0, "name": "Wusool AI", "isAI": True},
            "id": clip.id, "text": reply, "audioUrl": None,
        })
        room.pending_audio.append(clip)
        if room.audio_worker is None or room.audio_worker.done():
            room.audio_worker = asyncio.create_task(_deliver_audio(session_id, room))
    except Exception as exc:
        logger.warning("Tutor turn failed in room %s (%s)", session_id, type(exc).__name__)
        await broadcast({"type": "error", "code": "ai_unavailable"})
    finally:
        await broadcast({"type": "ai_typing", "value": False})


async def _deliver_audio(session_id: str, room: RoomTurns) -> None:
    while room.pending_audio:
        clip = room.pending_audio.popleft()
        if manager.session_generation(session_id) != clip.generation:
            continue
        url = None
        try:
            audio = await asyncio.wait_for(
                voice_service.synthesize(clip.text, "en"), timeout=SYNTHESIS_TIMEOUT,
            )
        except (ApiError, TimeoutError):
            pass  # The caption is already visible; clients can use local speech.
        else:
            if manager.session_generation(session_id) == clip.generation:
                room.save_clip(clip.id, audio)
                url = f"/sessions/{session_id}/audio/{clip.id}"
        await manager.broadcast_to_session(
            session_id, {"type": "ai_audio", "id": clip.id, "text": clip.text, "audioUrl": url},
            generation=clip.generation,
        )
