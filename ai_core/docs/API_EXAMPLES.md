# API request examples

## Generate quiz

POST `/ai/quizzes/generate`

```json
{
  "student": {"grade": 4, "language": "ar"},
  "subject": "mathematics",
  "lesson_title": "الجمع",
  "textbook_context": "الجمع هو ضم مجموعتين أو أكثر لإيجاد المجموع.",
  "number_of_questions": 5,
  "difficulty": "mixed"
}
```

## Evaluate a voice answer

POST `/ai/assess/evaluate`

```json
{
  "student": {"grade": 5, "language": "en"},
  "subject": "computer_science",
  "lesson_title": "Computer parts",
  "question": "Which device is used to type letters?",
  "expected_answer": "Keyboard",
  "student_answer": "keyboard",
  "textbook_context": "A keyboard is an input device used to enter text.",
  "question_type": "short_answer",
  "speech_confidence": 0.96
}
```

## Teach a lesson

POST `/ai/lessons/teach`

```json
{
  "student": {
    "grade": 4,
    "language": "ar",
    "learning_preferences": ["short_steps", "repeat_key_points"],
    "accessibility_needs": ["describe_visuals"]
  },
  "subject": "mathematics",
  "unit_title": "الأعداد",
  "lesson_title": "الجمع",
  "textbook_context": "الجمع عملية رياضية نستخدمها لإيجاد مجموع عددين أو أكثر.",
  "learning_objectives": ["أن يجمع الطالب عددين"]
}
```
