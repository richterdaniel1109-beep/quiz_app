"""Prüft den Fragenkatalog und lädt ihn probeweise in eine eigene Datenbank."""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from src.db import QUESTIONS_PATH, get_connection, init_db, seed_questions

SUBJECTS = ("math", "geography", "biology", "physics", "film", "sport")
TIERS = (1, 2, 3)
EXPECTED_PER_CELL = 10


def _norm(value: Any) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _finding(question_id: str, message: str) -> dict[str, str]:
    return {"question_id": question_id or "–", "message": message}


def check_questions(questions: list[dict[str, Any]]) -> dict[str, Any]:
    """Prüft Struktur, Eindeutigkeit und die Verteilung über Fach und Stufe."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    seen_ids: dict[str, int] = {}
    seen_prompts: dict[str, str] = {}

    for index, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            errors.append(_finding(str(index), "Eintrag ist kein Objekt."))
            continue

        question_id = str(question.get("question_id") or "")
        label = question_id or f"Zeile {index}"

        if not question_id:
            errors.append(_finding(label, "question_id fehlt."))
        elif question_id in seen_ids:
            errors.append(_finding(label, "question_id kommt mehrfach vor."))
        else:
            seen_ids[question_id] = index

        subject = question.get("subject")
        if subject not in SUBJECTS:
            errors.append(_finding(label, f"Unbekanntes Fach: {subject!r}."))

        tier = question.get("difficulty_tier")
        if tier not in TIERS:
            errors.append(_finding(label, f"difficulty_tier muss 1, 2 oder 3 sein, ist {tier!r}."))

        prompt = str(question.get("prompt") or "").strip()
        if not prompt:
            errors.append(_finding(label, "Fragetext fehlt."))
        else:
            key = _norm(prompt)
            previous = seen_prompts.get(key)
            if previous:
                errors.append(_finding(label, f"Gleicher Fragetext wie {previous}."))
            else:
                seen_prompts[key] = question_id or label

        options = question.get("options")
        if not isinstance(options, list) or len(options) != 4:
            errors.append(_finding(label, "Es braucht genau vier Antwortmöglichkeiten."))
            option_norms: list[str] = []
        else:
            option_norms = [_norm(option) for option in options]
            if any(not item for item in option_norms):
                errors.append(_finding(label, "Eine Antwort ist leer."))
            if len(set(option_norms)) != 4:
                errors.append(_finding(label, "Zwei Antworten sind gleich."))

        correct = question.get("correct_answer")
        correct_norm = _norm(correct)
        if not correct_norm:
            errors.append(_finding(label, "Die richtige Antwort fehlt."))
        elif option_norms and correct_norm not in option_norms:
            errors.append(_finding(label, "Die richtige Antwort steht nicht unter den vier Möglichkeiten."))
        elif isinstance(options, list) and correct not in options and correct_norm in option_norms:
            warnings.append(
                _finding(label, "Die richtige Antwort weicht in der Schreibweise von der angezeigten Antwort ab.")
            )

        if not str(question.get("subtopic") or "").strip():
            warnings.append(_finding(label, "Unterthema fehlt."))

    counts = Counter((q.get("subject"), q.get("difficulty_tier")) for q in questions if isinstance(q, dict))
    subject_rows = []
    for subject in SUBJECTS:
        row = {"Fach": subject}
        for tier, name in ((1, "Leicht"), (2, "Mittel"), (3, "Schwer")):
            count = counts.get((subject, tier), 0)
            row[name] = count
            if count != EXPECTED_PER_CELL:
                warnings.append(
                    _finding(
                        subject,
                        f"Stufe {name} hat {count} Fragen, erwartet sind {EXPECTED_PER_CELL}.",
                    )
                )
        row["Summe"] = sum(counts.get((subject, tier), 0) for tier in TIERS)
        subject_rows.append(row)

    if len(questions) != len(SUBJECTS) * len(TIERS) * EXPECTED_PER_CELL:
        warnings.append(
            _finding(
                "Katalog",
                f"{len(questions)} Fragen geladen, erwartet sind {len(SUBJECTS) * len(TIERS) * EXPECTED_PER_CELL}.",
            )
        )

    return {
        "question_count": len(questions),
        "errors": errors,
        "warnings": warnings,
        "subjects": subject_rows,
        "ok": not errors,
    }


def load_questions(json_path: Path = QUESTIONS_PATH) -> list[dict[str, Any]]:
    with json_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, list):
        raise ValueError("questions.json muss eine Liste von Fragen sein.")
    return payload


def run_check(json_path: Path = QUESTIONS_PATH) -> dict[str, Any]:
    """Prüft die Datei und schreibt sie in eine temporäre Datenbank."""
    questions = load_questions(json_path)
    report = check_questions(questions)

    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "check.db"
        init_db(db_path)
        loaded = seed_questions(json_path, db_path=db_path)
        with get_connection(db_path) as conn:
            active = conn.execute(
                "SELECT COUNT(*) AS n FROM questions WHERE is_active = 1"
            ).fetchone()["n"]
            stored = conn.execute("SELECT COUNT(*) AS n FROM questions").fetchone()["n"]

    report["loaded"] = loaded
    report["stored"] = stored
    report["active"] = active
    if active != len(questions):
        report["errors"].append(
            _finding(
                "Datenbank",
                f"Aktiv geladen: {active}. In der Datei stehen {len(questions)} Fragen.",
            )
        )
        report["ok"] = False
    if stored != loaded:
        report["errors"].append(
            _finding("Datenbank", f"Gespeichert: {stored}. Geschrieben werden sollten {loaded}.")
        )
        report["ok"] = False
    return report


def format_report(report: dict[str, Any]) -> str:
    lines = [
        f"Fragen: {report['question_count']}",
        f"Aktiv in der Prüfdatenbank: {report.get('active', '–')}",
        f"Ergebnis: {'in Ordnung' if report['ok'] else 'Fehler'}",
        "",
        "Fach        Leicht  Mittel  Schwer",
    ]
    for row in report["subjects"]:
        lines.append(
            f"{row['Fach']:<12}{row['Leicht']:>6}{row['Mittel']:>8}{row['Schwer']:>8}"
        )
    if report["errors"]:
        lines.extend(["", "Fehler:"])
        lines.extend(f"- {item['question_id']}: {item['message']}" for item in report["errors"])
    if report["warnings"]:
        lines.extend(["", "Hinweise:"])
        lines.extend(f"- {item['question_id']}: {item['message']}" for item in report["warnings"])
    return "\n".join(lines)


def main() -> int:
    report = run_check()
    print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
