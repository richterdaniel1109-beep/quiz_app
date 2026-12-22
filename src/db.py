import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "quiz_analytics.db"
QUESTIONS_PATH = BASE_DIR / "data" / "questions.json"


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS questions (
                question_id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                language_code TEXT,
                subtopic TEXT NOT NULL,
                grade_level INTEGER,
                difficulty_tier INTEGER NOT NULL,
                question_type TEXT NOT NULL,
                prompt TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            );
            """
        )

        cols = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(questions)").fetchall()
        ]
        if "options_json" not in cols:
            conn.execute("ALTER TABLE questions ADD COLUMN options_json TEXT;")

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS quiz_runs (
                run_id TEXT PRIMARY KEY,
                player_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                language_code TEXT,
                level_number INTEGER NOT NULL,
                target_difficulty INTEGER NOT NULL,
                question_count INTEGER NOT NULL DEFAULT 10,
                correct_count INTEGER NOT NULL DEFAULT 0,
                answered_count INTEGER NOT NULL DEFAULT 0,
                score INTEGER NOT NULL DEFAULT 0,
                passed INTEGER NOT NULL DEFAULT 0,
                started_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS answer_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                question_id TEXT NOT NULL,
                question_index INTEGER NOT NULL,
                subject TEXT NOT NULL,
                language_code TEXT,
                subtopic TEXT NOT NULL,
                difficulty_tier INTEGER NOT NULL,
                user_answer TEXT NOT NULL,
                correct_answer TEXT NOT NULL,
                is_correct INTEGER NOT NULL,
                response_time_ms INTEGER NOT NULL,
                points_earned INTEGER NOT NULL,
                answered_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES quiz_runs(run_id),
                FOREIGN KEY (question_id) REFERENCES questions(question_id)
            );
            """
        )


def seed_questions(
    json_path: Path = QUESTIONS_PATH,
    db_path: Path | None = None,
) -> int:
    with json_path.open("r", encoding="utf-8") as f:
        questions = json.load(f)

    sql = """
        INSERT OR REPLACE INTO questions (
            question_id, subject, language_code, subtopic, grade_level,
            difficulty_tier, question_type, prompt, options_json,
            correct_answer, is_active
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    rows = [
        (
            q["question_id"],
            q["subject"],
            q.get("language_code"),
            q["subtopic"],
            q.get("grade_level"),
            q["difficulty_tier"],
            q.get("question_type", "multiple_choice"),
            q["prompt"],
            json.dumps(q["options"], ensure_ascii=False) if q.get("options") else None,
            q["correct_answer"],
            1 if q.get("is_active", True) else 0,
        )
        for q in questions
    ]

    with get_connection(db_path) as conn:
        conn.executemany(sql, rows)
        # Ältere Kataloge bleiben sonst aktiv, auch wenn ihre ID nicht mehr in der Datei steht.
        ids = [q["question_id"] for q in questions]
        if ids:
            placeholders = ",".join("?" * len(ids))
            conn.execute(
                f"UPDATE questions SET is_active = 0 WHERE question_id NOT IN ({placeholders})",
                ids,
            )

    return len(rows)


if __name__ == "__main__":
    init_db()
    count = seed_questions()
    print(f"Datenbank initialisiert und {count} Fragen geladen.")