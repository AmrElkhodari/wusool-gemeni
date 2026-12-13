"""
GET    /api/friends
GET    /api/friends/requests              (flat list of incoming pending requests)
GET    /api/friends/requests/all          ({sent, received})
POST   /api/friends/requests
POST   /api/friends/requests/{requestId}/accept
POST   /api/friends/requests/{requestId}/decline
GET    /api/friends/requests/parent-approval
POST   /api/friends/requests/{requestId}/parent-approve
POST   /api/friends/requests/{requestId}/parent-reject
DELETE /api/friends/requests/{requestId}
DELETE /api/friends/{friendId}
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_current_child_with_parent, get_db
from backend.app.core.errors import ApiError
from backend.app.core.security import verify_password
from backend.app.core.websocket_manager import manager as ws_manager
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import SessionInvitation, SessionParticipant
from backend.app.db.models.friend import FriendRequest, Friendship
from backend.app.schemas.friend import (
    ApproveRejectResponse,
    FriendOut,
    FriendRef,
    FriendRequestOut,
    FriendRequestsResponse,
    IncomingRequestOut,
    ParentApprovalItem,
    ParentPasswordBody,
    SendFriendRequestBody,
    SendFriendRequestResponse,
)
from backend.app.services.friendship_service import are_friends, friend_ids

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_pending_for_recipient(db: Session, request_id: int, child_id: int) -> FriendRequest:
    req = db.query(FriendRequest).filter(
        FriendRequest.id == request_id,
        FriendRequest.recipient_id == child_id,
        FriendRequest.status == "pending_recipient_parent",
    ).with_for_update().first()
    if not req:
        raise HTTPException(404, "Request not found or not awaiting your approval")
    return req


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/friends", response_model=list[FriendOut])
def get_friends(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    ids = friend_ids(db, child.id)
    friends = db.query(Child).filter(Child.id.in_(ids)).all()
    return [
        FriendOut(
            id=f.id,
            name=f.name,
            username=f.username,
            online=ws_manager.is_online(f.id),
        )
        for f in friends
    ]


@router.get("/friends/requests", response_model=list[IncomingRequestOut])
def get_incoming_requests(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    """Requests waiting for recipient parent approval — flat list consumed by Friends UI."""
    rows = db.query(FriendRequest).filter(
        FriendRequest.recipient_id == child.id,
        FriendRequest.status == "pending_recipient_parent",
    ).order_by(FriendRequest.id).all()

    out: list[IncomingRequestOut] = []
    for r in rows:
        sender = db.query(Child).filter(Child.id == r.sender_id).first()
        if sender:
            out.append(
                IncomingRequestOut(
                    id=r.id, userId=sender.id, name=sender.name, username=sender.username
                )
            )
    return out


@router.post("/friends/requests/{request_id}/accept", response_model=ApproveRejectResponse)
def accept_request(
    request_id: int,
    body: ParentPasswordBody,
    child_and_parent: tuple = Depends(get_current_child_with_parent),
    db: Session = Depends(get_db),
):
    child, parent = child_and_parent
    if not verify_password(body.parentPassword, parent.hashed_password):
        raise ApiError(401, "wrong_parent_password", "Incorrect parent password")

    req = _get_pending_for_recipient(db, request_id, child.id)
    req.status = "accepted"
    if not are_friends(db, req.sender_id, req.recipient_id):
        db.add(Friendship(child_a_id=req.sender_id, child_b_id=req.recipient_id))
    db.commit()
    return ApproveRejectResponse(ok=True, status="accepted")


@router.post("/friends/requests/{request_id}/decline", response_model=ApproveRejectResponse)
def decline_request(
    request_id: int,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    req = _get_pending_for_recipient(db, request_id, child.id)
    req.status = "rejected"
    db.commit()
    return ApproveRejectResponse(ok=True, status="rejected")


@router.get("/friends/requests/all", response_model=FriendRequestsResponse)
def get_friend_requests(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    sent_rows = db.query(FriendRequest).filter(
        FriendRequest.sender_id == child.id,
        FriendRequest.status.in_(["pending_sender_parent", "pending_recipient_parent"]),
    ).order_by(FriendRequest.id).all()
    received_rows = db.query(FriendRequest).filter(
        FriendRequest.recipient_id == child.id,
        FriendRequest.status == "pending_recipient_parent",
    ).all()

    sent = []
    for r in sent_rows:
        recip = db.query(Child).filter(Child.id == r.recipient_id).first()
        sent.append(FriendRequestOut(
            id=r.id,
            to=FriendRef(name=recip.name, username=recip.username) if recip else None,
            status=r.status,
        ))

    received = []
    for r in received_rows:
        sender = db.query(Child).filter(Child.id == r.sender_id).first()
        received.append(FriendRequestOut(
            id=r.id,
            from_field=FriendRef(name=sender.name, username=sender.username) if sender else None,
            status=r.status,
        ))

    return FriendRequestsResponse(sent=sent, received=received)


@router.post("/friends/requests", response_model=SendFriendRequestResponse, status_code=201)
def send_friend_request(
    body: SendFriendRequestBody,
    current: tuple = Depends(get_current_child_with_parent),
    db: Session = Depends(get_db),
):
    child, parent = current
    if not verify_password(body.parentPassword, parent.hashed_password):
        raise ApiError(401, "wrong_parent_password", "Incorrect parent password")
    uname = body.username.replace("@", "").strip().lower()
    target = db.query(Child).filter(func.lower(Child.username) == uname).first()
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == child.id:
        raise HTTPException(400, "Cannot send a friend request to yourself")
    db.query(Child).filter(Child.id.in_([child.id, target.id])).order_by(Child.id).with_for_update().all()
    if are_friends(db, child.id, target.id):
        raise HTTPException(409, "Already friends")

    existing = db.query(FriendRequest).filter(
        FriendRequest.sender_id.in_([child.id, target.id]),
        FriendRequest.recipient_id.in_([child.id, target.id]),
        FriendRequest.status.in_(["pending_sender_parent", "pending_recipient_parent"]),
    ).first()
    if existing:
        raise HTTPException(409, "Friend request already pending")

    req = FriendRequest(sender_id=child.id, recipient_id=target.id, status="pending_recipient_parent")
    db.add(req)
    db.commit()
    db.refresh(req)
    return SendFriendRequestResponse(id=req.id, status=req.status)


@router.get("/friends/requests/parent-approval", response_model=list[ParentApprovalItem])
def parent_approval_list(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    rows = db.query(FriendRequest).filter(
        ((FriendRequest.sender_id == child.id) & (FriendRequest.status == "pending_sender_parent")) |
        ((FriendRequest.recipient_id == child.id) & (FriendRequest.status == "pending_recipient_parent"))
    ).all()

    result = []
    for r in rows:
        if r.sender_id == child.id:
            other = db.query(Child).filter(Child.id == r.recipient_id).first()
            stage = "sender_parent_approval"
        else:
            other = db.query(Child).filter(Child.id == r.sender_id).first()
            stage = "recipient_parent_approval"

        result.append(ParentApprovalItem(
            id=r.id,
            stage=stage,
            child={"id": child.id, "name": child.name, "username": child.username},
            otherChild=(
                {"id": other.id, "name": other.name, "username": other.username}
                if other else {}
            ),
        ))
    return result


@router.post("/friends/requests/{request_id}/parent-approve", response_model=ApproveRejectResponse)
def parent_approve(
    request_id: int,
    body: ParentPasswordBody,
    child_and_parent: tuple = Depends(get_current_child_with_parent),
    db: Session = Depends(get_db),
):
    child, parent = child_and_parent
    if not verify_password(body.parentPassword, parent.hashed_password):
        raise ApiError(401, "wrong_parent_password", "Incorrect parent password")

    req = db.query(FriendRequest).filter(FriendRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(404, "Request not found")

    if req.status == "pending_sender_parent" and req.sender_id == child.id:
        req.status = "pending_recipient_parent"
        db.commit()
        return ApproveRejectResponse(ok=True, status="pending_recipient_parent")
    if req.status == "pending_recipient_parent" and req.recipient_id == child.id:
        req.status = "accepted"
        if not are_friends(db, req.sender_id, req.recipient_id):
            db.add(Friendship(child_a_id=req.sender_id, child_b_id=req.recipient_id))
        db.commit()
        return ApproveRejectResponse(ok=True, status="accepted")
    raise HTTPException(400, "This request is not awaiting your parent's approval")


@router.post("/friends/requests/{request_id}/parent-reject", response_model=ApproveRejectResponse)
def parent_reject(
    request_id: int,
    body: ParentPasswordBody,
    child_and_parent: tuple = Depends(get_current_child_with_parent),
    db: Session = Depends(get_db),
):
    child, parent = child_and_parent
    if not verify_password(body.parentPassword, parent.hashed_password):
        raise ApiError(401, "wrong_parent_password", "Incorrect parent password")

    req = db.query(FriendRequest).filter(FriendRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(404, "Request not found")

    if (req.status == "pending_sender_parent" and req.sender_id == child.id) or (
        req.status == "pending_recipient_parent" and req.recipient_id == child.id
    ):
        req.status = "rejected"
        db.commit()
        return ApproveRejectResponse(ok=True, status="rejected")
    raise HTTPException(400, "Cannot reject this request at this stage")


@router.delete("/friends/requests/{request_id}", status_code=204)
def cancel_friend_request(
    request_id: int,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    req = db.query(FriendRequest).filter(
        FriendRequest.id == request_id,
        FriendRequest.sender_id == child.id,
    ).with_for_update().first()
    if not req:
        raise HTTPException(404, "Request not found")
    if req.status not in ("pending_sender_parent", "pending_recipient_parent", "cancelled"):
        raise HTTPException(409, "Only pending requests can be cancelled")
    req.status = "cancelled"
    db.commit()
    return Response(status_code=204)


@router.delete("/friends/{friend_id}", status_code=204)
async def remove_friend(
    friend_id: int,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    friendship = db.query(Friendship).filter(
        ((Friendship.child_a_id == child.id) & (Friendship.child_b_id == friend_id)) |
        ((Friendship.child_a_id == friend_id) & (Friendship.child_b_id == child.id))
    ).first()
    if not friendship:
        raise HTTPException(404, "Friendship not found")
    invitations = db.query(SessionInvitation).filter(
        ((SessionInvitation.host_id == child.id) & (SessionInvitation.friend_id == friend_id)) |
        ((SessionInvitation.host_id == friend_id) & (SessionInvitation.friend_id == child.id))
    ).all()
    room_ids = [invitation.session_id for invitation in invitations]
    if room_ids:
        db.query(SessionParticipant).filter(SessionParticipant.session_id.in_(room_ids)).delete()
        for invitation in invitations:
            db.delete(invitation)
    db.delete(friendship)
    db.commit()
    for room_id in room_ids:
        for socket in list(ws_manager.sessions.get(room_id, {}).values()):
            await ws_manager.close_socket(socket, code=4003)
    return Response(status_code=204)
