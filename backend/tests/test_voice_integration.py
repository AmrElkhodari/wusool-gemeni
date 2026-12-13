from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import create_child_token
from backend.app.db import session as db_session
from backend.app.db.base import Base
from backend.app.db.models.child import Child
from backend.app.db.models.english_session import EnglishSession, SessionInvitation, SessionParticipant
from backend.app.db.models.friend import Friendship
from backend.app.db.models.parent import Parent
from backend.app.services import voice_service
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime
from ai_core.services import llm_service


@pytest.mark.parametrize("provider,client_type", [
    ("gemini", llm_service.GeminiService),
    ("ollama", llm_service.OllamaService),
])
def test_backend_uses_ai_cores_configured_provider(monkeypatch, provider, client_type):
    monkeypatch.setattr(llm_service, "settings", replace(llm_service.settings, llm_provider=provider))
    assert isinstance(AIRuntime.from_settings().llm, client_type)


class FakeSpeechProviders:
    def __init__(self):
        self.recognized = []
        self.synthesized = []
        self.tutor_requests = []
        self.room_requests = []
        self.synthesis_gate = None
        self.synthesis_finished = Event()

    def transcribe(self, path, hint_lang):
        self.recognized.append((Path(path).suffix, hint_lang))
        text = {b"recording": "My spoken question", b"followup": "What did my friend ask?"}
        return {"text": text.get(Path(path).read_bytes(), "")}

    def synthesize(self, text, lang, output_path):
        if self.synthesis_gate:
            self.synthesis_gate.wait(timeout=5)
        self.synthesized.append((text, lang))
        Path(output_path).write_bytes(b"mock MP3")
        self.synthesis_finished.set()


@pytest.fixture
def voice_app(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'app.db'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_session, "SessionLocal", sessionmaker(bind=engine))
    from backend.main import app

    Base.metadata.create_all(engine)
    with db_session.get_session() as db:
        db.add(Parent(id=1, name="Parent", email="parent@example.test", hashed_password="unused"))
        db.add_all([
            Child(id=child_id, name=f"Child {child_id}", username=f"child{child_id}", parent_id=1, grade=4)
            for child_id in (1, 2, 3)
        ])
        db.add(EnglishSession(id="private-test", title="English practice", is_private=True))
        db.flush()
        db.add(Friendship(child_a_id=1, child_b_id=2))
        db.add(SessionInvitation(session_id="private-test", host_id=1, friend_id=2))
        db.add_all(SessionParticipant(session_id="private-test", child_id=i) for i in (1, 2))
        db.commit()

    speech = FakeSpeechProviders()
    monkeypatch.setattr(voice_service, "capabilities", lambda: dict(stt=True, tts=True, chat=True, sessionVoice=True))
    monkeypatch.setattr(voice_service, "_stt_engine", lambda: speech)
    monkeypatch.setattr(voice_service, "_tts_engine", lambda: speech)

    async def retrieve(_):
        return SimpleNamespace(context_text="", chunks=[])

    async def respond(request):
        speech.tutor_requests.append(request)
        return SimpleNamespace(message=f"Tutor heard {request.student_message}", retrieved_sources=[])

    async def moderate(request):
        assert request.language == "en"
        speech.room_requests.append(request)
        return SimpleNamespace(moderator_message=f"Tutor heard {request.latest_student_answer}")

    runtime = SimpleNamespace(
        rag=SimpleNamespace(retrieve=retrieve),
        tutor_engine=SimpleNamespace(respond=respond),
        group_engine=SimpleNamespace(moderate=moderate),
    )
    monkeypatch.setitem(app.dependency_overrides, get_ai_runtime, lambda: runtime)
    with TestClient(app) as client:
        yield client, speech
    engine.dispose()


def headers(child_id):
    return {"Authorization": f"Bearer {create_child_token(child_id, 1)}"}


def room_event(socket, event_type):
    for _ in range(10):
        event = socket.receive_json()
        if event["type"] == event_type:
            return event
    pytest.fail(f"Room did not send {event_type}")


def test_voice_chat_uses_existing_thread_and_supports_browser_audio(voice_app):
    client, speech = voice_app
    auth = headers(1)
    thread = client.post("/api/chat/messages", headers=auth, json={"message": "Hello"}).json()["conversationId"]
    response = client.post(
        "/api/voice/chat",
        headers=auth,
        data={"conversationId": thread, "lang": "ar"},
        files={"audio": ("speech.webm", b"recording", "audio/mp4")},
    )
    assert response.status_code == 200
    assert response.json()["conversationId"] == thread
    assert response.json()["transcript"] == "My spoken question"
    assert speech.recognized == [(".m4a", None)]
    assert speech.tutor_requests[-1].student.language == "ar"
    assert speech.tutor_requests[-1].conversation_history == [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Tutor heard Hello"},
    ]
    assert client.get("/api/chat/history", headers=auth, params={"conversationId": thread}).json()[-2:] == [
        {"from": "user", "text": "My spoken question"},
        {"from": "ai", "text": "Tutor heard My spoken question"},
    ]
    silent = client.post("/api/voice/chat", headers=auth, files={"audio": ("speech.webm", b"", "audio/webm")})
    assert silent.status_code == 422
    assert silent.json()["code"] == "voice_no_transcript"
    audio = client.post("/api/voice/tts", headers=auth, json={"text": response.json()["reply"], "lang": "ar"})
    assert audio.headers["content-type"] == "audio/mpeg" and audio.content == b"mock MP3"


def test_room_signals_between_friends_and_synthesizes_one_reply(voice_app):
    client, speech = voice_app
    speech.synthesis_gate = Event()
    a, b = (create_child_token(i, 1) for i in (1, 2))
    room = "/ws/sessions/private-test"
    with (
        client.websocket_connect(f"/ws/presence?token={a}"),
        client.websocket_connect(f"/ws/presence?token={b}"),
        client.websocket_connect(f"{room}?token={a}") as first,
    ):
        room_event(first, "rtc_config")
        assert room_event(first, "participants")["generation"] is None
        with client.websocket_connect(f"{room}?token={b}") as second:
            generation = room_event(first, "participants")["generation"]
            assert generation == room_event(second, "participants")["generation"]
            signal = {"type": "offer", "sdp": "audio offer"}
            first.send_json({"type": "rtc_signal", "generation": "0" * 32, "signal": signal})
            first.send_json({"type": "rtc_signal", "generation": generation, "signal": signal})
            assert room_event(second, "rtc_signal") == {
                "type": "rtc_signal", "generation": generation, "signal": signal,
            }
            response = client.post(
                "/api/sessions/private-test/voice", headers=headers(1),
                files={"audio": ("speech.webm", b"recording", "audio/webm")},
            )
            assert response.status_code == 204
            for listener in (first, second):
                assert room_event(listener, "message")["text"] == "My spoken question"
                assert room_event(listener, "message")["from"]["isAI"]
            response = client.post(
                "/api/sessions/private-test/voice", headers=headers(2),
                files={"audio": ("speech.webm", b"followup", "audio/webm")},
            )
            assert response.status_code == 204
            for listener in (first, second):
                assert room_event(listener, "message")["text"] == "What did my friend ask?"
                assert room_event(listener, "message")["text"] == "Tutor heard What did my friend ask?"
            assert not speech.synthesis_finished.is_set()
            speech.synthesis_gate.set()
            clip = room_event(first, "ai_audio")
            assert clip == room_event(second, "ai_audio")
            for child_id in (1, 2):
                assert client.get("/api" + clip["audioUrl"], headers=headers(child_id)).content == b"mock MP3"
            assert client.get("/api" + clip["audioUrl"], headers=headers(3)).status_code == 404
            second_clip = room_event(first, "ai_audio")
            assert second_clip == room_event(second, "ai_audio")
            assert second_clip["audioUrl"] != clip["audioUrl"]
            assert speech.room_requests[0].conversation_history == []
            latest = speech.room_requests[-1]
            assert latest.latest_speaker_id == "2"
            assert latest.latest_student_answer == "What did my friend ask?"
            assert latest.conversation_history == [
                {"role": "user", "content": "Child 1 (1): My spoken question"},
                {"role": "assistant", "content": "Tutor heard My spoken question"},
            ]
            assert speech.synthesized == [
                ("Tutor heard My spoken question", "en"),
                ("Tutor heard What did my friend ask?", "en"),
            ]
