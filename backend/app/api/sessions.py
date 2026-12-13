"""Private, two-child English practice sessions."""
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.core.errors import ApiError
from backend.app.core.websocket_manager import manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionInvitation, SessionParticipant
from backend.app.schemas.session import (
    CreatePrivateSessionRequest,
    CreatePrivateSessionResponse,
    InviteFriendRequest,
    JoinSessionResponse,
)
from backend.app.services import session_room_service as rooms, session_turn_service as turns, voice_service
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog
from backend.app.services.friendship_service import are_friends

router = APIRouter()


async def notify_invitation(session_id: str, title: str, host: Child, friend_id: int) -> None:
    await manager.send_to_child(friend_id, {
        "type": "invitation", "sessionId": session_id, "sessionTitle": title,
        "from": {"name": host.name, "username": host.username},
    })


@router.get("/sessions")
def list_sessions(child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    return rooms.list_open_rooms(db, child.id)


@router.post("/sessions/private", response_model=CreatePrivateSessionResponse, status_code=201)
async def create_private_session(body: CreatePrivateSessionRequest, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    if len(body.usernames) != 1:
        raise ApiError(400, "too_many_invitees", "Invite exactly one friend")
    friend = db.query(Child).filter(func.lower(Child.username) == body.usernames[0]).first()
    if not friend:
        raise HTTPException(404, "Friend not found")
    if friend.id == child.id or not are_friends(db, child.id, friend.id):
        raise HTTPException(403, "You can only invite approved friends")
    session_id = f"private-{uuid4().hex}"
    pair = SessionInvitation(session_id=session_id, host_id=child.id, friend_id=friend.id)
    rooms.require_online_pair(pair)
    title = (body.title or "").strip() or "English practice"
    db.add(EnglishSession(id=session_id, title=title, title_ar=title, is_private=True))
    db.flush()
    db.add_all([pair, SessionParticipant(session_id=session_id, child_id=child.id)])
    db.commit()
    await notify_invitation(session_id, title, child, friend.id)
    return CreatePrivateSessionResponse(id=session_id, title=title)


@router.post("/sessions/{session_id}/join", response_model=JoinSessionResponse)
async def join_session(session_id: str, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = rooms.get_room_pair(db, session_id, child.id)
    rooms.require_online_pair(pair)
    if not rooms.is_member(db, session_id, child.id):
        db.add(SessionParticipant(session_id=session_id, child_id=child.id))
        db.commit()
    return JoinSessionResponse(roomId=session_id)


@router.post("/sessions/{session_id}/invitations")
async def invite_to_session(session_id: str, body: InviteFriendRequest, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = rooms.get_room_pair(db, session_id, child.id)
    if child.id != pair.host_id or body.friendId != pair.friend_id:
        raise HTTPException(403, "Only the host can resend the existing invitation")
    rooms.require_online_pair(pair)
    await notify_invitation(session_id, db.get(EnglishSession, session_id).title, child, pair.friend_id)
    return {"ok": True}


@router.post("/sessions/{session_id}/leave", status_code=204)
async def leave_session(session_id: str, child: Child = Depends(get_current_child), db: Session = Depends(get_db)):
    pair = db.get(SessionInvitation, session_id)
    if pair and child.id in (pair.host_id, pair.friend_id):
        db.query(SessionParticipant).filter_by(session_id=session_id, child_id=child.id).delete()
        db.commit()
        socket = manager.sessions.get(session_id, {}).get(child.id)
        if socket:
            await manager.close_socket(socket, code=1000)
    return Response(status_code=204)


@router.post("/sessions/{session_id}/voice", status_code=204)
async def session_voice(
    session_id: str,
    audio: UploadFile = File(...),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    generation, _ = rooms.require_active_room(db, session_id, child.id)
    db.expunge(child)
    db.rollback()
    text = await voice_service.transcribe_message(audio, "en")

    current_generation, participants = rooms.require_active_room(db, session_id, child.id)
    if generation != current_generation:
        raise ApiError(409, "friend_unavailable", "The room changed while you were recording.")
    title = db.get(EnglishSession, session_id).title
    turns.queue_turn(session_id, turns.RoomTurn(
        generation, title, child, participants, text, runtime, catalog, spoken=True,
    ))
    return Response(status_code=204)


@router.get("/sessions/{session_id}/audio/{clip_id}", response_class=Response)
async def session_audio(
    session_id: str, clip_id: str,
    child: Child = Depends(get_current_child), db: Session = Depends(get_db),
):
    rooms.require_room_member(db, session_id, child.id)
    audio = turns.get_clip(session_id, clip_id)
    if audio is None:
        raise HTTPException(404, "Session audio has expired")
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
