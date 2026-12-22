from __future__ import annotations

import json
import math
import random
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from src.db import get_connection


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _shuffle_options(options: list[Any]) -> list[Any]:
    """Mischt die Antworten einmal. Die gespeicherte Reihenfolge bleibt unverändert, solange sie mehr als ein Element hat."""
    shuffled = list(options)
    if len(shuffled) < 2:
        return shuffled
    for _ in range(8):
        random.shuffle(shuffled)
        if shuffled != options:
            return shuffled
    return shuffled


def _normalize_answer(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(value.strip().lower().split())


def select_questions_for_run(
    conn: sqlite3.Connection,
    subject: str,
    question_count: int = 10,
    language_code: str | None = None,
    grade_level: int | None = None,
    difficulty_tier: int = 1,
) -> list[dict[str, Any]]:
    """Wählt bis zu `question_count` Fragen passend zu Fach, optionaler Sprache/Stufe und Schwierigkeit."""
    base_sql = """
        SELECT *
        FROM questions
        WHERE is_active = 1
          AND subject = ?
    """
    params: list[Any] = [subject]

    if language_code:
        base_sql += " AND language_code = ?"
        params.append(language_code)

    if grade_level is not None:
        base_sql += " AND grade_level = ?"
        params.append(grade_level)

    # 1. Bevorzugt Fragen mit passender Start-Schwierigkeit laden
    exact_rows = conn.execute(
        base_sql + " AND difficulty_tier = ?",
        params + [difficulty_tier],
    ).fetchall()

    selected: list[sqlite3.Row] = list(exact_rows)
    seen_ids = {row["question_id"] for row in selected}

    # 2. Mit anderen Schwierigkeiten desselben Fachs auffüllen (gut für steigende Schwierigkeit im Run)
    if len(selected) < question_count:
        fallback_rows = conn.execute(
            base_sql + " AND difficulty_tier != ?",
            params + [difficulty_tier],
        ).fetchall()
        for row in fallback_rows:
            if row["question_id"] not in seen_ids:
                selected.append(row)
                seen_ids.add(row["question_id"])
            if len(selected) >= question_count:
                break

    # 3. Falls immer noch zu wenige vorhanden sind, im Fach allgemein auffüllen
    if len(selected) < question_count:
        any_subj_rows = conn.execute(
            "SELECT * FROM questions WHERE is_active = 1 AND subject = ?",
            [subject],
        ).fetchall()
        for row in any_subj_rows:
            if row["question_id"] not in seen_ids:
                selected.append(row)
                seen_ids.add(row["question_id"])
            if len(selected) >= question_count:
                break

    random.shuffle(selected)
    chosen_rows = selected[:question_count]

    questions_out: list[dict[str, Any]] = []
    for row in chosen_rows:
        q_dict = dict(row)
        raw_opts = q_dict.get("options_json")
        if isinstance(raw_opts, str) and raw_opts.strip():
            try:
                parsed = json.loads(raw_opts)
                q_dict["options"] = parsed if isinstance(parsed, list) else []
            except json.JSONDecodeError:
                q_dict["options"] = []
        elif isinstance(raw_opts, list):
            q_dict["options"] = list(raw_opts)
        else:
            q_dict["options"] = []
        q_dict["options"] = _shuffle_options(q_dict["options"])
        questions_out.append(q_dict)

    return questions_out


def start_quiz_run(
    player_id: str,
    subject: str,
    level_number: int = 1,
    target_difficulty: int = 1,
    question_count: int = 10,
    language_code: str | None = None,
    grade_level: int | None = None,
) -> dict[str, Any]:
    """Legt einen neuen Quiz-Durchlauf an und liefert run_id sowie die ausgewählten Fragen."""
    run_id = str(uuid.uuid4())
    started_at = _utc_now_iso()
    clamped_diff = max(1, min(3, int(target_difficulty)))

    with get_connection() as conn:
        questions = select_questions_for_run(
            conn=conn,
            subject=subject,
            question_count=question_count,
            language_code=language_code,
            grade_level=grade_level,
            difficulty_tier=clamped_diff,
        )

        conn.execute(
            """
            INSERT INTO quiz_runs (
                run_id, player_id, subject, language_code, level_number,
                target_difficulty, question_count, correct_count,
                answered_count, score, passed, started_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, ?, NULL)
            """,
            (
                run_id,
                player_id,
                subject,
                language_code,
                int(level_number),
                clamped_diff,
                len(questions),
                started_at,
            ),
        )

    return {
        "run_id": run_id,
        "player_id": player_id,
        "subject": subject,
        "language_code": language_code,
        "level_number": int(level_number),
        "target_difficulty": clamped_diff,
        "question_count": len(questions),
        "started_at": started_at,
        "questions": questions,
    }


def fresh_questions(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kopiert die Fragen und mischt die Antworten für einen weiteren Spieler neu."""
    fresh: list[dict[str, Any]] = []
    for question in questions:
        cloned = dict(question)
        cloned["options"] = _shuffle_options(list(question.get("options") or []))
        fresh.append(cloned)
    return fresh


def open_quiz_run(
    player_id: str,
    subject: str,
    questions: list[dict[str, Any]],
    target_difficulty: int = 1,
    level_number: int = 1,
    language_code: str | None = None,
) -> dict[str, Any]:
    """Legt einen Durchlauf mit einer bereits gewählten Fragenliste an."""
    run_id = str(uuid.uuid4())
    started_at = _utc_now_iso()
    clamped_diff = max(1, min(3, int(target_difficulty)))

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO quiz_runs (
                run_id, player_id, subject, language_code, level_number,
                target_difficulty, question_count, correct_count,
                answered_count, score, passed, started_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, ?, NULL)
            """,
            (
                run_id,
                player_id,
                subject,
                language_code,
                int(level_number),
                clamped_diff,
                len(questions),
                started_at,
            ),
        )

    return {
        "run_id": run_id,
        "player_id": player_id,
        "subject": subject,
        "language_code": language_code,
        "level_number": int(level_number),
        "target_difficulty": clamped_diff,
        "question_count": len(questions),
        "started_at": started_at,
        "questions": questions,
    }


def record_answer_event(
    run_id: str,
    question: dict[str, Any],
    question_index: int,
    user_answer: str,
    response_time_ms: int,
) -> dict[str, Any]:
    """Bewertet eine Antwort, speichert das Event und aktualisiert den Quiz-Run."""
    norm_user = _normalize_answer(user_answer)
    norm_correct = _normalize_answer(str(question.get("correct_answer", "")))
    is_correct = bool(norm_user) and (norm_user == norm_correct)

    diff_tier = max(1, min(3, int(question.get("difficulty_tier", 1))))
    safe_time_ms = max(1, int(response_time_ms))

    # Punkte: Basis je Schwierigkeit + kleiner Tempo-Bonus bei richtiger Antwort
    points_earned = 0
    if is_correct:
        base_points = {1: 100, 2: 150, 3: 200}.get(diff_tier, 100)
        speed_bonus = max(0, int(50 - (safe_time_ms / 1000.0) * 2))
        points_earned = base_points + speed_bonus

    answered_at = _utc_now_iso()

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO answer_events (
                run_id, question_id, question_index, subject, language_code,
                subtopic, difficulty_tier, user_answer, correct_answer,
                is_correct, response_time_ms, points_earned, answered_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                question["question_id"],
                int(question_index),
                question["subject"],
                question.get("language_code"),
                question.get("subtopic", "general"),
                diff_tier,
                str(user_answer or ""),
                str(question.get("correct_answer", "")),
                1 if is_correct else 0,
                safe_time_ms,
                points_earned,
                answered_at,
            ),
        )

        conn.execute(
            """
            UPDATE quiz_runs
            SET answered_count = answered_count + 1,
                correct_count = correct_count + ?,
                score = score + ?
            WHERE run_id = ?
            """,
            (1 if is_correct else 0, points_earned, run_id),
        )

    return {
        "is_correct": is_correct,
        "points_earned": points_earned,
        "response_time_ms": safe_time_ms,
        "correct_answer": str(question.get("correct_answer", "")),
    }


def finish_quiz_run(run_id: str) -> dict[str, Any]:
    """Schließt den Quiz-Durchlauf ab, berechnet `passed` und liefert die Zusammenfassung."""
    completed_at = _utc_now_iso()

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM quiz_runs WHERE run_id = ?",
            [run_id],
        ).fetchone()

        if row is None:
            return _run_summary(
                run_id=run_id,
                level_number=1,
                correct_count=0,
                answered_count=0,
                score=0,
                passed=False,
                completed_at=completed_at,
                avg_response_time_sec=0.0,
                target_difficulty=1,
            )

        answered = int(row["answered_count"] or 0)
        correct = int(row["correct_count"] or 0)
        score = int(row["score"] or 0)
        level_num = int(row["level_number"] or 1)
        target_difficulty = int(row["target_difficulty"] or 1)

        # Bestanden ab >= 60 % richtiger Antworten
        ratio = (correct / answered) if answered > 0 else 0.0
        passed = 1 if ratio >= 0.6 else 0

        avg_ms = conn.execute(
            "SELECT AVG(response_time_ms) AS avg_ms FROM answer_events WHERE run_id = ?",
            [run_id],
        ).fetchone()["avg_ms"]
        avg_sec = float(avg_ms) / 1000.0 if avg_ms is not None else 0.0

        conn.execute(
            """
            UPDATE quiz_runs
            SET passed = ?,
                completed_at = COALESCE(completed_at, ?)
            WHERE run_id = ?
            """,
            (passed, completed_at, run_id),
        )

    return _run_summary(
        run_id=run_id,
        level_number=level_num,
        correct_count=correct,
        answered_count=answered,
        score=score,
        passed=bool(passed),
        completed_at=completed_at,
        avg_response_time_sec=avg_sec,
        target_difficulty=target_difficulty,
    )


def _run_summary(
    *,
    run_id: str,
    level_number: int,
    correct_count: int,
    answered_count: int,
    score: int,
    passed: bool,
    completed_at: str,
    avg_response_time_sec: float,
    target_difficulty: int,
) -> dict[str, Any]:
    """Liefert die Felder, die Konsole und Web nach einem Level auslesen."""
    difficulty = max(1, min(3, int(target_difficulty)))
    if passed:
        next_level_number = int(level_number) + 1
        next_difficulty = min(3, difficulty + 1)
    else:
        next_level_number = int(level_number)
        next_difficulty = difficulty

    return {
        "run_id": run_id,
        "level_number": int(level_number),
        "correct_count": int(correct_count),
        "answered_count": int(answered_count),
        "score": int(score),
        "passed": bool(passed),
        "completed_at": completed_at,
        "needed_correct": math.ceil(0.6 * answered_count) if answered_count else 0,
        "avg_response_time_sec": float(avg_response_time_sec),
        "next_level_number": next_level_number,
        "next_difficulty": next_difficulty,
    }