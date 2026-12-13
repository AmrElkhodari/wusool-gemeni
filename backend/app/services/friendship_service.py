"""Friendship queries shared by presence, social routes, and room access."""
from sqlalchemy.orm import Session

from backend.app.db.models.friend import Friendship


def friend_ids(db: Session, child_id: int) -> list[int]:
    rows = db.query(Friendship.child_a_id, Friendship.child_b_id).filter(
        (Friendship.child_a_id == child_id) | (Friendship.child_b_id == child_id)
    )
    return [b if a == child_id else a for a, b in rows]


def are_friends(db: Session, a: int, b: int) -> bool:
    return db.query(Friendship).filter(
        ((Friendship.child_a_id == a) & (Friendship.child_b_id == b))
        | ((Friendship.child_a_id == b) & (Friendship.child_b_id == a))
    ).first() is not None
