from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class FriendOut(BaseModel):
    id: int
    name: str
    username: str
    online: bool


class FriendRef(BaseModel):
    name: str
    username: str


class FriendRequestOut(BaseModel):
    id: int
    to: Optional[FriendRef] = None
    from_field: Optional[FriendRef] = Field(default=None, alias="from")
    status: str

    model_config = {"populate_by_name": True}


class IncomingRequestOut(BaseModel):
    """Pending incoming friend request awaiting recipient parent approval."""
    id: int
    userId: int
    name: str
    username: str


class FriendRequestsResponse(BaseModel):
    sent: list[FriendRequestOut]
    received: list[FriendRequestOut]


class ParentApprovalItem(BaseModel):
    id: int
    stage: str
    child: dict
    otherChild: dict


class SendFriendRequestBody(BaseModel):
    username: str = Field(min_length=3, max_length=21)
    parentPassword: str = Field(min_length=1)


class SendFriendRequestResponse(BaseModel):
    id: int
    status: str


class ParentPasswordBody(BaseModel):
    parentPassword: str = Field(min_length=1)


class ApproveRejectResponse(BaseModel):
    ok: bool
    status: str
