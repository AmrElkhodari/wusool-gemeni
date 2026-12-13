# Wusool AI Tutor

**Wusool** (وصول) is a voice-first educational web app for students in **Grades 4 and 5**, designed with accessibility in mind for learners with visual impairments and dyslexia. It uses textbook material for **English, Science, and Information and Communication Technology (ICT)** and supports Arabic and English.

## Features

- **Curriculum-based learning:** Browse textbook lessons, get explanations, practice with exercises, and review progress.
- **Voice and text tutoring:** Ask a question by typing or recording. The tutor keeps recent conversation context, shows the transcript and reply, and reads each new chat reply aloud.
- **Private English practice rooms:** Two approved friends can talk and hear each other live. Each child can opt into hands-free voice practice to send spoken turns to the tutor after a pause. Both participants receive the tutor’s reply as text and audio.
- **Accessible child profiles:** Parent-managed profiles support language preferences, high contrast, dyslexia-friendly typography, and audio-friendly explanations.

## How it works

The React frontend uses FastAPI for accounts, learning, voice, and room coordination. AI Core uses **Gemini** (`gemini-3.5-flash-lite` by default) with curriculum context from the bundled textbooks. Ollama is an optional local provider. **Groq Whisper** transcribes submitted recordings; **Edge TTS** generates spoken replies, with browser speech synthesis as a fallback. **WebRTC** carries live audio between participants.

| Directory | Purpose |
| --- | --- |
| [`frontend/`](frontend/) | React and Vite web app |
| [`backend/`](backend/) | FastAPI routes, authentication, persistence, WebSocket signaling, and voice integration |
| [`ai_core/`](ai_core/) | Tutor prompts, exercises, group moderation, and Gemini/Ollama integration |
| [`ai_voice/`](ai_voice/) | Speech-to-text and text-to-speech engines, plus a standalone desktop voice pipeline |
| [`rag_engine/`](rag_engine/) | Standalone ChromaDB retrieval and indexing |
| [`data_pipeline/`](data_pipeline/) | Textbook processing, validated curriculum data, and optional PostgreSQL/pgvector tooling |

## Run locally

**Prerequisites:** Python 3.12+ (tested with 3.14), Node.js 22.12+ and npm, and a Gemini API key or a local [Ollama](https://ollama.com/) installation. SQLite is sufficient for local development. A Groq API key is needed for speech input.

### 1. Set up the backend

Run from the repository root:

```bash
python -m venv .venv
./.venv/bin/python -m pip install -r backend/requirements.txt
test -f backend/.env || cp backend/.env.example backend/.env
```

In `backend/.env`, set `DATABASE_URL=sqlite:///./wusool.db` for local SQLite, or provide your PostgreSQL connection URL. Replace the JWT and admin secret placeholders. Set `GEMINI_API_KEY` here or in `ai_core/.env`; add `GROQ_API_KEY` to `backend/.env` to enable voice messages. Keep both files out of version control.

To use Ollama instead, set `WUSOOL_LLM_PROVIDER=ollama`, start `ollama serve`, and pull the default model with `ollama pull qwen3:1.7b`. Start FastAPI:

```bash
./.venv/bin/python -m uvicorn backend.main:app --reload
```

### 2. Start the frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` and `/ws` to FastAPI on port `8000`; no frontend environment overrides are needed for local development. The API serves [interactive docs](http://127.0.0.1:8000/docs) and a [health endpoint](http://127.0.0.1:8000/health).

## Deploy

1. **Backend:** Install [`backend/requirements.txt`](backend/requirements.txt) in the Python environment that runs FastAPI. Set `ENVIRONMENT=production`, a PostgreSQL `DATABASE_URL`, `JWT_SECRET_KEY`, and `ADMIN_TOKEN`. Set `GEMINI_API_KEY`, or select Ollama and set `WUSOOL_OLLAMA_BASE_URL`. Set `GROQ_API_KEY` for speech recognition and allow outbound access to your configured AI and voice providers.
2. **Frontend:** Run `npm ci` and `npm run build` in `frontend/`, then serve `frontend/dist` over HTTPS. For a same-origin deployment, route `/api` and `/ws` to FastAPI and forward WebSocket upgrades. For separate origins, set `VITE_API_URL` and `VITE_WS_URL` to the public HTTPS and WSS endpoints before building, and allow the frontend origin in the backend’s `CORS_ORIGINS`.
3. **Live rooms:** Run a single backend worker because room membership, recent room conversation, and recent audio clips are held in memory. Microphone access requires HTTPS or localhost. Configure `RTC_TURN_URLS` and `RTC_TURN_SECRET` if calls need a TURN relay across restrictive networks.

When the reverse proxy runs on the same host, start FastAPI from the repository root:

```bash
./.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

To check voice after deployment, sign in as a child, record a question in Learning, and confirm the transcript and spoken reply. Then join a private English room with two approved child profiles and verify live audio and a spoken tutor response. The authenticated `GET /api/voice/capabilities` endpoint reports which voice providers are configured.

## Tests and further documentation

From the repository root, in the backend environment:

```bash
./.venv/bin/python -m pip install pytest pytest-asyncio
PYTHONPATH=ai_core:. DATABASE_URL=sqlite:// ./.venv/bin/python -m pytest -q
```

The root [`requirements.txt`](requirements.txt) installs the full Python workspace, including tests, the standalone desktop voice pipeline, and optional retrieval tooling.

- [Frontend API and voice integration](frontend/BACKEND_INTEGRATION.md)
- [AI Core setup and API](ai_core/README.md)
- [Textbook corpus and pgvector setup](data_pipeline/database/README.md)
