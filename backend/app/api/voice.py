"""Authenticated speech recognition, synthesis, and tutor chat."""
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.db.models.child import Child
from backend.app.schemas.voice import STTResponse, TTSRequest, VoiceChatResponse
from backend.app.services import chat_service, voice_service
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog

router = APIRouter()


@router.get("/voice/capabilities")
def voice_capabilities(_: Child = Depends(get_current_child)):
    return voice_service.capabilities()


@router.post("/voice/stt", response_model=STTResponse)
async def speech_to_text(
    audio: UploadFile = File(...),
    lang: Literal["ar", "en"] = Form("ar"),
    _: Child = Depends(get_current_child),
):
    return STTResponse(text=await voice_service.transcribe(audio, lang))


@router.post("/voice/chat", response_model=VoiceChatResponse)
async def voice_chat(
    audio: UploadFile = File(...),
    lang: Literal["ar", "en"] = Form("ar"),
    lessonId: str = Form("", max_length=100),
    conversationId: str | None = Form(None),
    subject: str = Form("english"),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    # Release the database connection while waiting for the speech provider.
    db.expunge(child)
    db.rollback()
    # The interface language controls the reply, not what the child can speak.
    transcript = await voice_service.transcribe_message(audio)
    try:
        turn = await chat_service.send_chat_message(
            runtime, catalog, db, child, message=transcript, lesson_id=lessonId,
            lang=lang, conversation_id=conversationId, subject=subject,
        )
    except chat_service.ConversationNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return VoiceChatResponse(transcript=transcript, reply=turn.reply, conversationId=turn.conversationId)


@router.post("/voice/tts", response_class=Response, responses={200: {"content": {"audio/mpeg": {}}}})
async def text_to_speech(body: TTSRequest, _: Child = Depends(get_current_child)):
    audio = await voice_service.synthesize(body.text, body.lang)
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
