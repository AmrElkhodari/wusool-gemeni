"""Upgrade the legacy PostgreSQL study tables in place.

Run from the repository root: python -m backend.app.db.upgrade_study_schema
"""
from sqlalchemy import inspect
from sqlalchemy.engine import Engine


_QUESTION_COLUMNS = {
    "subject": "VARCHAR(50)",
    "grade": "INTEGER",
    "language": "VARCHAR(10)",
    "lesson_title": "VARCHAR(255)",
    "question_type": "VARCHAR(50)",
    "expected_answer": "TEXT",
    "explanation": "TEXT",
    "points": "INTEGER",
}
_REQUIRED_QUESTION_COLUMNS = tuple(name for name in _QUESTION_COLUMNS if name != "explanation")


def upgrade_study_schema(engine: Engine) -> bool:
    """Return whether any changes were needed. PostgreSQL rolls back on failure."""
    if engine.dialect.name != "postgresql":
        return False

    with engine.begin() as conn:
        schema = inspect(conn)
        if not schema.has_table("lessons") or not schema.has_table("questions"):
            return False  # Application startup creates the tables for a new database.

        conn.exec_driver_sql("LOCK TABLE lessons, questions IN ACCESS EXCLUSIVE MODE")
        lessons = {col["name"]: col for col in schema.get_columns("lessons")}
        questions = {col["name"]: col for col in schema.get_columns("questions")}
        changed = False

        if "unit_title" not in lessons:
            conn.exec_driver_sql("ALTER TABLE lessons ADD COLUMN unit_title VARCHAR(255)")
            changed = True
        if "language" not in lessons or lessons["language"]["nullable"]:
            if "language" not in lessons:
                conn.exec_driver_sql("ALTER TABLE lessons ADD COLUMN language VARCHAR(10)")
            conn.exec_driver_sql("UPDATE lessons SET language = 'ar' WHERE language IS NULL")
            conn.exec_driver_sql("ALTER TABLE lessons ALTER COLUMN language SET NOT NULL")
            changed = True

        for table, column, definition in (
            ("lessons", "id", lessons["id"]),
            ("questions", "lesson_id", questions["lesson_id"]),
        ):
            length = getattr(definition["type"], "length", None)
            if length is not None and length < 150:
                conn.exec_driver_sql(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE VARCHAR(150)")
                changed = True

        for name, sql_type in _QUESTION_COLUMNS.items():
            if name not in questions:
                conn.exec_driver_sql(f"ALTER TABLE questions ADD COLUMN {name} {sql_type}")
                changed = True

        needs_backfill = [name for name in _REQUIRED_QUESTION_COLUMNS
                          if name not in questions or questions[name]["nullable"]]
        if needs_backfill:
            conn.exec_driver_sql("""
                UPDATE questions AS q
                SET subject = COALESCE(q.subject, l.subject),
                    grade = COALESCE(q.grade, l.grade),
                    language = COALESCE(q.language, l.language),
                    lesson_title = COALESCE(q.lesson_title, l.title),
                    question_type = COALESCE(q.question_type, 'multiple_choice'),
                    points = COALESCE(q.points, 1)
                FROM lessons AS l
                WHERE q.lesson_id = l.id
                  AND (q.subject IS NULL OR q.grade IS NULL OR q.language IS NULL
                       OR q.lesson_title IS NULL OR q.question_type IS NULL OR q.points IS NULL)
            """)
            conn.exec_driver_sql("""
                UPDATE questions AS q SET expected_answer = o.label
                FROM question_options AS o
                WHERE q.expected_answer IS NULL AND q.id = o.question_id AND q.correct_option_id = o.id
            """)
            if conn.exec_driver_sql("SELECT EXISTS (SELECT 1 FROM questions WHERE expected_answer IS NULL)").scalar_one():
                raise RuntimeError("A legacy question has no matching correct option. Repair its answer before rerunning the upgrade.")
            for name in needs_backfill:
                conn.exec_driver_sql(f"ALTER TABLE questions ALTER COLUMN {name} SET NOT NULL")
            changed = True

        if not questions["correct_option_id"]["nullable"]:
            conn.exec_driver_sql("ALTER TABLE questions ALTER COLUMN correct_option_id DROP NOT NULL")
            changed = True

        indexes = {index["name"] for index in schema.get_indexes("questions")}
        for column in ("lesson_id", "language"):
            if f"ix_questions_{column}" not in indexes:
                conn.exec_driver_sql(f"CREATE INDEX ix_questions_{column} ON questions ({column})")
                changed = True

        return changed


if __name__ == "__main__":
    from backend.app.db.session import engine

    if engine is None:
        raise SystemExit("Set DATABASE_URL to the application's database before running this upgrade.")
    try:
        changed = upgrade_study_schema(engine)
    finally:
        engine.dispose()
    print("PostgreSQL study schema upgraded." if changed else "No PostgreSQL study schema upgrade needed.")
