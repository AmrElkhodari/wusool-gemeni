"""Private-room membership and presence rules shared by HTTP and WebSockets."""
from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionInvitation, SessionParticipant
from backend.app.db.session import get_session
from backend.app.services.friendship_service import are_friends, friend_ids


def list_open_rooms(db: Session, child_id: int) -> list[dict]:
    if not manager.is_online(child_id):
        return []
    online_friends = [friend_id for friend_id in friend_ids(db, child_id) if manager.is_online(friend_id)]
    if not online_friends:
        return []
    rooms = (
        db.query(EnglishSession)
        .join(SessionInvitation)
        .filter(or_(
            (SessionInvitation.host_id == child_id) & SessionInvitation.friend_id.in_(online_friends),
            (SessionInvitation.friend_id == child_id) & SessionInvitation.host_id.in_(online_friends),
        ))
        .order_by(EnglishSession.created_at.desc())
    )
    return [
        {"id": room.id, "title": room.title, "people": manager.session_participant_count(room.id), "max": 2}
        for room in rooms
    ]


def get_room_pair(db: Session, session_id: str, child_id: int) -> SessionInvitation:
    pair = db.get(SessionInvitation, session_id)
    if pair is None or child_id not in (pair.host_id, pair.friend_id):
        raise HTTPException(404, "Private session not found")
    if not are_friends(db, pair.host_id, pair.friend_id):
        raise HTTPException(403, "Only approved friends can join this session")
    return pair


def require_online_pair(pair: SessionInvitation) -> None:
    if not (manager.is_online(pair.host_id) and manager.is_online(pair.friend_id)):
        raise ApiError(409, "friend_offline", "Both children must be online")


def is_member(db: Session, session_id: str, child_id: int) -> bool:
    return db.query(SessionParticipant.id).filter_by(session_id=session_id, child_id=child_id).first() is not None


def require_room_member(db: Session, session_id: str, child_id: int) -> SessionInvitation:
    pair = get_room_pair(db, session_id, child_id)
    if not is_member(db, session_id, child_id):
        raise HTTPException(403, "Join the session before sending a message")
    return pair


def require_active_room(db: Session, session_id: str, child_id: int) -> tuple[str, list[tuple[int, str]]]:
    pair = require_room_member(db, session_id, child_id)
    require_online_pair(pair)
    generation = manager.session_generation(session_id)
    participants = (
        db.query(Child.id, Child.name).distinct()
        .join(SessionParticipant, SessionParticipant.child_id == Child.id)
        .filter(SessionParticipant.session_id == session_id, Child.id.in_((pair.host_id, pair.friend_id)))
        .all()
    )
    if generation is None or len(participants) != 2:
        raise ApiError(409, "friend_unavailable", "Both children must join the room.")
    return generation, [(child_id, name) for child_id, name in participants]


async def publish_participants(session_id: str) -> None:
    ids = list(manager.sessions.get(session_id, {}))
    with get_session() as db:
        children = db.query(Child).filter(Child.id.in_(ids)).all() if ids else []
        people = [
            {"id": child.id, "name": child.name, "username": child.username, "isAI": False}
            for child in children
        ]
    people.append({"id": 0, "name": "Wusool AI", "username": None, "isAI": True})
    generation = manager.session_generation(session_id)
    await manager.broadcast_to_session(
        session_id, {"type": "participants", "list": people, "generation": generation},
        generation=generation,
    )
