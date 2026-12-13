from __future__ import annotations

from typing import Annotated, Literal, Optional, Union
from pydantic import BaseModel, Field, model_validator


class ParticipantOut(BaseModel):
    name: str


class SessionOut(BaseModel):
    id: str
    title: str
    titleAr: str
    level: str
    people: int
    max: int = 2
    time: str
    participants: list[ParticipantOut]


class JoinSessionResponse(BaseModel):
    roomId: str
    wsToken: Optional[str] = None


class CreatePrivateSessionRequest(BaseModel):
    """
    Accepts `{ title?, usernames: ["sara_speaks", ...] }` as well as legacy `{ title, username }`.
    """
    title: Optional[str] = Field(default=None, max_length=120)
    usernames: list[str] = Field(default_factory=list)
    username: Optional[str] = None

    @model_validator(mode="after")
    def _normalise(self):
        names = list(self.usernames)
        if self.username:
            names.append(self.username)
        cleaned: list[str] = []
        for n in names:
            n = n.replace("@", "").strip().lower()
            if n and n not in cleaned:
                cleaned.append(n)
        if not cleaned:
            raise ValueError("at least one username is required")
        self.usernames = cleaned
        self.username = None
        return self


class CreatePrivateSessionResponse(BaseModel):
    id: str
    title: str


class InviteFriendRequest(BaseModel):
    friendId: int


class InviteFriendResponse(BaseModel):
    ok: bool


class RTCDescription(BaseModel):
    type: Literal["offer", "answer"]
    sdp: str = Field(min_length=1, max_length=16_384)


class RTCIceCandidate(BaseModel):
    type: Literal["candidate"]
    candidate: str = Field(min_length=1, max_length=2048)
    sdpMid: str | None = Field(default=None, max_length=64)
    sdpMLineIndex: int | None = Field(default=None, ge=0, le=16)
    usernameFragment: str | None = Field(default=None, max_length=256)


class RTCStart(BaseModel):
    type: Literal["start"]
    restart: bool = False


class RTCSignal(BaseModel):
    generation: str = Field(min_length=32, max_length=32)
    signal: Annotated[Union[RTCDescription, RTCIceCandidate, RTCStart], Field(discriminator="type")]
