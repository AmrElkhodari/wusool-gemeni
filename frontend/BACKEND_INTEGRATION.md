# Frontend API integration

The frontend uses the live backend for all account, curriculum, chat, progress, and social data. In development, Vite proxies `/api` and `/ws` to the backend at `127.0.0.1:8000`. When deploying separately, set `VITE_API_URL` and `VITE_WS_URL` before building and configure the backend's CORS origins.

| Area | Endpoints and behavior |
|---|---|
| Profiles | `POST /api/auth/login` accepts a parent email or child username with the parent password. An email selects the oldest child profile. `GET /api/children` lists sibling profiles; `POST /api/children` and `POST /api/auth/children/{id}/select` require `parentPassword`. |
| Settings | `PATCH /api/me/settings` saves language and accessibility for the active child. `PATCH /api/parent/settings` updates the parent name with password confirmation. |
| Friends | `GET /api/friends/requests/all` lists sent and received requests. `POST /api/friends/requests` takes `username` and `parentPassword`, and `POST /api/friends/requests/{id}/accept` also requires `parentPassword`. Use `DELETE /api/friends/requests/{id}` to cancel and `DELETE /api/friends/{id}` to remove. |
| Learning | `GET /api/study/catalog` lists textbook lessons for the child's grade. `/api/study/explain` saves a lesson explanation, which provides context to `/api/chat/messages` and `/api/study/exercises`. `GET /api/chat/history?lessonId=…&includeThread=true` restores the reply history and conversation ID. |
| Progress | `POST /api/progress/activities` takes `activityId: "lesson:<catalog-id>"` and `activeSeconds` when a child marks an explained lesson complete. `POST /api/exercises/{id}/check` records each answered question once. `GET /api/progress` reports completion totals and elapsed learning time (estimated from the visible lesson/question). |
| English sessions | `POST /api/sessions/private` takes exactly one approved, online friend's username. Only the two invited children can join. `/ws/presence` delivers online status and invitations; `/ws/sessions/{id}` carries room state, messages, AI replies, and WebRTC signaling. |

## Voice integration

Install `backend/requirements.txt` and set `GROQ_API_KEY` in `backend/.env` (or the repo root `.env`) to enable speech recognition. Speech-to-text uses Groq Whisper, and read-aloud uses Edge TTS with browser speech synthesis as a fallback. `GET /api/voice/capabilities` reports which provider-backed features are configured independently.

- `POST /api/voice/stt`: multipart `audio` and `lang`; returns `{ text }` when enabled.
- `POST /api/voice/tts`: JSON `{ text, lang }`; returns `audio/mpeg` when enabled.
- `POST /api/voice/chat`: multipart `audio`, `lang` (reply language), optional `lessonId`, `conversationId`, and `subject`; detects the spoken language and returns `{ transcript, reply, conversationId, audioUrl? }`.
- `POST /api/sessions/{id}/voice`: multipart `audio` from a manual **Ask the tutor** recording or a hands-free voice-practice turn. Both children must be connected to the room. The English transcript enters the same turn queue as typed messages.
- `GET /api/sessions/{id}/audio/{clipId}`: authenticated playback of a recent tutor reply. The backend synthesizes the reply once for both children. Captions appear before audio is ready.

Learning plays each new tutor chat reply aloud, for both typed questions and recordings. In English rooms, each child turns on their own microphone for simultaneous live audio. WebRTC carries that conversation directly between browsers (or through TURN). **Start voice practice** opts that child into sending their own utterances to the tutor when they pause. Both children hear each reply. Without voice practice enabled, only a manual **Ask the tutor** recording is uploaded.

Microphone access requires HTTPS or localhost. For restricted networks, configure `RTC_TURN_URLS` and `RTC_TURN_SECRET` with a TURN server that supports time-limited shared-secret credentials, such as coturn. Run one backend worker for the in-memory room state. AI Core sends recent chat turns as separate messages to the configured LLM provider: Gemini by default, or Ollama if selected.
