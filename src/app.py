import time

from src.db import init_db, seed_questions
from src.engine import finish_quiz_run, record_answer_event, start_quiz_run

SUBJECTS = {
    "1": ("math", "Mathematik"),
    "2": ("geography", "Erdkunde"),
    "3": ("biology", "Biologie"),
    "4": ("physics", "Physik"),
    "5": ("film", "Film"),
    "6": ("sport", "Sport"),
}

_LETTERS = "ABCD"


def _prompt_choice(title: str, options: dict[str, tuple[str, str]]) -> tuple[str, str]:
    print(f"\n{title}")
    for key, (_, label) in options.items():
        print(f"  [{key}] {label}")

    while True:
        choice = input("Auswahl: ").strip()
        if choice in options:
            return options[choice]
        print("Ungültige Auswahl, bitte erneut versuchen.")


def _resolve_choice(raw: str, options: list[str]) -> str:
    """Nimmt den Antworttext, einen Buchstaben A–D oder eine Zahl 1–4."""
    text = raw.strip()
    if not text:
        return ""

    normalized = " ".join(text.lower().split())
    for option in options:
        if " ".join(option.lower().split()) == normalized:
            return option

    if len(text) == 1 and options:
        letter = text.upper()
        if letter in _LETTERS[: len(options)]:
            return options[_LETTERS.index(letter)]
        if text.isdigit():
            number = int(text)
            if 1 <= number <= len(options):
                return options[number - 1]
    return text


def play_single_level(
    player_id: str,
    subject: str,
    subject_label: str,
    level_number: int,
    target_difficulty: int,
    question_count: int = 10,
) -> dict:
    run = start_quiz_run(
        player_id=player_id,
        subject=subject,
        level_number=level_number,
        target_difficulty=target_difficulty,
        question_count=question_count,
    )

    questions = run["questions"]
    if not questions:
        print(f"\nKeine Fragen für '{subject_label}' gefunden.")
        return finish_quiz_run(run["run_id"])

    print("\n" + "=" * 54)
    print(
        f"Level {level_number} | {subject_label} | "
        f"Schwierigkeit {target_difficulty} | {len(questions)} Fragen"
    )
    print("=" * 54)

    for idx, question in enumerate(questions, start=1):
        print(f"\nFrage {idx}/{len(questions)} [{question['subtopic']}]:")
        print(f"  {question['prompt']}")

        options = question.get("options") or []
        for opt_i, option in enumerate(options):
            label = _LETTERS[opt_i] if opt_i < len(_LETTERS) else str(opt_i + 1)
            print(f"  [{label}] {option}")

        start_perf = time.perf_counter()
        raw_answer = input("  Deine Antwort: ")
        user_answer = _resolve_choice(raw_answer, options)
        elapsed_ms = int((time.perf_counter() - start_perf) * 1000)

        result = record_answer_event(
            run_id=run["run_id"],
            question=question,
            question_index=idx,
            user_answer=user_answer,
            response_time_ms=elapsed_ms,
        )

        seconds = elapsed_ms / 1000.0
        if result["is_correct"]:
            print(
                f"  -> Richtig! (+{result['points_earned']} Punkte | {seconds:.2f} s)"
            )
        else:
            print(
                f"  -> Leider falsch. Richtige Antwort: '{result['correct_answer']}' ({seconds:.2f} s)"
            )

    summary = finish_quiz_run(run["run_id"])

    print("\n" + "-" * 54)
    print(f"Auswertung Level {summary['level_number']} ({subject_label}):")
    print(
        f"  Richtig beantwortet: {summary['correct_count']} / {summary['answered_count']} "
        f"(benötigt: {summary['needed_correct']})"
    )
    print(f"  Punkte in diesem Level: {summary['score']}")
    print(f"  Ø Antwortzeit: {summary['avg_response_time_sec']:.2f} s")

    if summary["passed"]:
        print(
            f"  Status: BESTANDEN! Nächstes Level: {summary['next_level_number']} "
            f"(Schwierigkeit {summary['next_difficulty']})"
        )
    else:
        print(
            f"  Status: Noch nicht bestanden. Wiederhole Level {summary['next_level_number']} "
            f"(Schwierigkeit {summary['next_difficulty']})."
        )
    print("-" * 54)

    return summary


def main() -> None:
    init_db()
    seed_questions()

    player_id = "daniel_main"
    print("Willkommen zum Lern- & Quiz-Trainer!")

    while True:
        subject_code, subject_label = _prompt_choice("Wähle ein Fach:", SUBJECTS)
        current_level = 1
        current_difficulty = 1

        while True:
            summary = play_single_level(
                player_id=player_id,
                subject=subject_code,
                subject_label=subject_label,
                level_number=current_level,
                target_difficulty=current_difficulty,
                question_count=10,
            )

            current_level = summary["next_level_number"]
            current_difficulty = summary["next_difficulty"]

            print("\nWie möchtest du weitermachen?")
            print("  [1] Nächstes / aktuelles Level starten")
            print("  [2] Anderes Fach wählen")
            print("  [3] Beenden")

            next_action = input("Auswahl: ").strip()
            if next_action == "1":
                continue
            if next_action == "2":
                break
            if next_action == "3":
                print("\nBis zum nächsten Mal – deine Daten sind gespeichert.")
                return
            print("Ungültige Eingabe, kehre zum Fachmenü zurück.")
            break


if __name__ == "__main__":
    main()
