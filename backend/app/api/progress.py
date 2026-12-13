"""
GET  /api/progress
POST /api/progress/activities
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.db.models.child import Child
from backend.app.db.models.progress import Activity, Badge, Progress
from backend.app.db.models.lesson import LessonExplanation
from backend.app.schemas.progress import ProgressResponse, RecordActivityRequest

router = APIRouter()


@router.get("/progress", response_model=ProgressResponse)
def get_progress(
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    prog = db.query(Progress).filter(Progress.child_id == child.id).first()
    activities = list(dict.fromkeys(
        a.activity_id
        for a in db.query(Activity).filter(Activity.child_id == child.id).order_by(Activity.id).all()
    ))
    badges = [
        b.badge_key
        for b in db.query(Badge).filter(Badge.child_id == child.id).all()
    ]

    if not prog:
        return ProgressResponse(
            activities=activities, lessons=0, exercises=0, hours=0.0, streak=0, badges=badges
        )

    return ProgressResponse(
        activities=activities,
        lessons=prog.lessons_count,
        exercises=prog.exercises_count,
        hours=round(prog.hours, 4),
        streak=prog.streak,
        badges=badges,
    )


@router.post("/progress/activities", status_code=204)
def record_activity(
    body: RecordActivityRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
):
    if not body.activityId.startswith("lesson:"):
        raise HTTPException(400, "A lesson completion must identify an explained lesson")
    lesson_id = body.activityId.removeprefix("lesson:")
    if not db.query(LessonExplanation).filter_by(child_id=child.id, lesson_id=lesson_id).first():
        raise HTTPException(404, "Open the lesson explanation before marking it complete")
    record_completion(db, child.id, body.activityId, body.activeSeconds, exercise=False)
    return Response(status_code=204)


def record_completion(db: Session, child_id: int, activity_id: str, seconds: int, *, exercise: bool) -> None:
    # Serialize completions for this child on PostgreSQL. SQLite serializes writes;
    # acquire its write lock with a no-op update before checking for duplicates.
    query = db.query(Progress).filter_by(child_id=child_id)
    if db.get_bind().dialect.name == "sqlite":
        query.update({Progress.hours: Progress.hours}, synchronize_session=False)
    prog = query.with_for_update().first()
    if db.query(Activity).filter_by(child_id=child_id, activity_id=activity_id).first():
        db.rollback()
        return
    if prog is None:
        prog = Progress(child_id=child_id, lessons_count=0, exercises_count=0, hours=0)
        db.add(prog)
    db.add(Activity(child_id=child_id, activity_id=activity_id))
    if exercise:
        prog.exercises_count += 1
    else:
        prog.lessons_count += 1
    prog.hours += seconds / 3600
    db.commit()
