"""English conversation with AI Core for private practice rooms."""
from __future__ import annotations

from collections import deque
from ai_core.schemas.group import GroupModerationRequest, Participant
from backend.app.db.models.child import Child
from backend.app.services.ai_runtime import AIRuntime
from backend.app.services.curriculum_catalog import CurriculumCatalog

_ROOM_HISTORY: dict[str, deque[dict[str, str]]] = {}
_MAX_MESSAGES = 20


def clear_room_history(session_id: str) -> None:
    _ROOM_HISTORY.pop(session_id, None)


async def generate_session_ai_reply(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    *,
    session_id: str,
    session_title: str,
    speaker_child: Child,
    participants: list[tuple[int, str]],
    message_text: str,
) -> str:
    history = _ROOM_HISTORY.setdefault(session_id, deque(maxlen=_MAX_MESSAGES))
    catalog_lesson = catalog.resolve(
        session_title, subject="english", grade=speaker_child.grade
    )
    context = catalog_lesson.build_context() if catalog_lesson else ""
    result = await runtime.group_engine.moderate(
        GroupModerationRequest(
            subject="english",
            grade=speaker_child.grade if speaker_child.grade in (4, 5) else None,
            lesson_title=catalog_lesson.lesson_title if catalog_lesson else session_title,
            textbook_context=context if len(context.strip()) >= 10 else None,
            use_rag=False,
            participants=[Participant(participant_id=str(pid), display_name=name) for pid, name in participants],
            current_question="",
            latest_speaker_id=str(speaker_child.id),
            latest_student_answer=message_text,
            language="en",
            conversation_history=list(history),
            conversation_practice=True,
        )
    )
    history.extend((
        {"role": "user", "content": f"{speaker_child.name} ({speaker_child.id}): {message_text}"},
        {"role": "assistant", "content": result.moderator_message},
    ))
    return result.moderator_message
