from __future__ import annotations
from sqlalchemy import Column, ForeignKey, Integer, JSON, String, Text
from backend.app.db.base import Base


class LessonExplanation(Base):
    __tablename__ = "lesson_explanations"

    child_id = Column(Integer, ForeignKey("children.id", ondelete="CASCADE"), primary_key=True)
    lesson_id = Column(String(150), primary_key=True)
    language = Column(String(10), primary_key=True)
    title = Column(Text, nullable=False)
    sections = Column(JSON, nullable=False)


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(String(150), primary_key=True)       # e.g. "English_Prim4_TR1:U1:L2"
    title = Column(String(255), nullable=False)
    subject = Column(String(50), nullable=False)      # "english" | "ict" | "science"
    grade = Column(Integer, nullable=False)           # 4 | 5
    unit_title = Column(String(255), nullable=True)
    language = Column(String(10), nullable=False, default="ar")


class Question(Base):
    """Globally unique question stored server-side for grading."""
    __tablename__ = "questions"

    id = Column(String(50), primary_key=True)        # e.g. "q_a1b2c3d4e5f6"
    lesson_id = Column(
        String(150),
        ForeignKey("lessons.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject = Column(String(50), nullable=False)
    grade = Column(Integer, nullable=False)
    language = Column(String(10), nullable=False, default="ar", index=True)
    lesson_title = Column(String(255), nullable=False)
    text = Column(Text, nullable=False)
    question_type = Column(String(50), nullable=False, default="multiple_choice")
    # Never exposed in API responses:
    expected_answer = Column(Text, nullable=False)
    correct_option_id = Column(String(10), nullable=True)
    explanation = Column(Text, nullable=True)
    points = Column(Integer, nullable=False, default=1)


class QuestionOption(Base):
    __tablename__ = "question_options"

    id = Column(String(10), primary_key=True)
    question_id = Column(
        String(50),
        ForeignKey("questions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    label = Column(Text, nullable=False)
