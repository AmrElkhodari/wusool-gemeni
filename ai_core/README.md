# Wusool AI Core

A modular, bilingual (Arabic/English) AI tutoring package for Grades 4 and 5.
It is designed for custom textbook content, Ollama/local models, and integration
with a FastAPI backend.

## Included

- Tutor and lesson explanation engine
- Quiz generation and answer evaluation
- Student-friendly feedback
- Group-session moderation and peer-explanation suggestions
- Accessibility adaptation for visual impairment and dyslexia
- Progress summary/recommendation helper
- Pydantic request/response contracts
- FastAPI router
- Ollama HTTP client
- Unit tests using a fake LLM (no running Ollama required)

## Important integration principle

The AI Core does **not** own student accounts, groups, textbook storage, audio,
speech recognition, or persistence. Your backend/data pipeline should provide
the student profile, textbook excerpts, and session history. Store scores and
progress in your backend database.

The model must not be treated as the authority for objective arithmetic.
`answer_evaluator.py` uses deterministic checks for simple numeric answers,
then uses the LLM for explanations and open-ended answers.

## Setup

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -e ".[dev]"
```

Copy `.env.example` to `ai_core/.env` and set `GEMINI_API_KEY` to use the default `gemini-3.5-flash-lite` model.

For local inference, set `WUSOOL_LLM_PROVIDER=ollama`, start Ollama in a separate terminal, and pull the model:

```bash
ollama pull qwen3:1.7b
```

AI Core reads `ai_core/.env` as a fallback to existing environment variables. The web backend loads `backend/.env` before importing AI Core, so provider settings and keys can also be configured there.

## Run the API

From the project root:

```bash
uvicorn ai_core.api:app --reload
```

Useful endpoints:

- `GET /health`
- `POST /ai/tutor/respond`
- `POST /ai/lessons/teach`
- `POST /ai/quizzes/generate`
- `POST /ai/assess/evaluate`
- `POST /ai/groups/moderate`
- `POST /ai/accessibility/adapt`

Interactive API docs: `http://127.0.0.1:8000/docs`

## Example request

```json
{
  "grade": 4,
  "language": "ar",
  "subject": "mathematics",
  "lesson_title": "الجمع",
  "textbook_context": "الجمع هو ضم مجموعتين أو أكثر...",
  "student_message": "ممكن تشرحها بمثال؟"
}
```

## Curriculum data contract

Pass only relevant excerpts retrieved from your own textbook dataset. A useful
retrieval record contains:

- `curriculum_id`
- `grade`
- `subject`
- `unit_title`
- `lesson_title`
- `content`
- optional `source_page` and `learning_objectives`

Do not ask the LLM to invent missing curriculum details. If no context is
available, the engine should ask for the textbook material.

## Languages

- `ar`: clear Modern Standard Arabic, with age-appropriate vocabulary.
- `en`: simple, age-appropriate English.

The language field is explicit in each request. Do not rely on the model to
guess the student's preferred language.

## Production hardening checklist

Before real students use the system:

1. Add authentication and authorization in your main backend.
2. Keep student identifiers and personal data out of prompts where possible.
3. Add parental/school consent and a human escalation path.
4. Apply rate limits and request-size limits.
5. Log model/version, prompt version, retrieved source IDs, and validation outcomes.
6. Validate all LLM JSON against Pydantic schemas and retry safely on malformed output.
7. Use a speech-confidence threshold in your Voice AI pipeline; ask students to repeat
   unclear transcriptions instead of marking them incorrect.
8. Review group moderation with educators and safeguarding specialists.
9. Do not reveal a student's disability or learning profile to peers.
10. Treat group peer selection as opt-in and based on demonstrated topic knowledge,
    never on disability stereotypes.

## Notes on Ollama output

The client uses Ollama's `/api/chat` endpoint with JSON format mode. Some models may
still return malformed JSON; the service validates and raises a controlled error.
Use a model that follows structured output reliably and tune prompts/model choice
with the included tests and your own curriculum evaluation set.
