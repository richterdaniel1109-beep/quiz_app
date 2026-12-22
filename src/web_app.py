import time
from urllib.parse import urlencode

import pandas as pd
import streamlit as st

from src.db import init_db, seed_questions
from src.engine import finish_quiz_run, record_answer_event, start_quiz_run
from src.pipeline import run_check

SUBJECTS = (
    ("math", "Mathematik", "Rechnen, Formen und kleine Rätsel", ":material/calculate:"),
    ("geography", "Erdkunde", "Länder, Flüsse und Hauptstädte", ":material/public:"),
    ("biology", "Biologie", "Körper, Tiere und Pflanzen", ":material/eco:"),
    ("physics", "Physik", "Kräfte, Licht und Energie", ":material/bolt:"),
    ("film", "Film", "Regie, Figuren und Filmgeschichte", ":material/movie:"),
    ("sport", "Sport", "Regeln, Rekorde und Turniere", ":material/sports_soccer:"),
)

DIFFICULTY_LABELS = {
    1: "Leicht",
    2: "Mittel",
    3: "Schwer",
}

DIFFICULTY_FROM_LABEL = {label: tier for tier, label in DIFFICULTY_LABELS.items()}

DIFFICULTY_COLOR = {
    1: "green",
    2: "blue",
    3: "orange",
}


def _init_session_state() -> None:
    st.session_state.setdefault("screen", "setup")
    st.session_state.setdefault("player_id", "Gast")
    st.session_state.setdefault("chosen_subject", "math")
    st.session_state.setdefault("run_data", None)
    st.session_state.setdefault("question_index", 0)
    st.session_state.setdefault("question_start_perf", None)
    st.session_state.setdefault("answers_log", [])
    st.session_state.setdefault("summary", None)
    st.session_state.setdefault("total_elapsed_sec", 0.0)
    st.session_state.setdefault("feedback", None)
    st.session_state.setdefault("start_error", None)
    st.session_state.setdefault("db_ready", False)
    st.session_state.setdefault("celebrated", False)


def _subject_meta(code: str) -> tuple[str, str, str]:
    for subject_code, label, blurb, icon in SUBJECTS:
        if subject_code == code:
            return label, blurb, icon
    return code, "", ":material/quiz:"


def _format_duration(seconds: float) -> str:
    mins = int(seconds // 60)
    secs = seconds % 60
    if mins > 0:
        return f"{mins} min {secs:.1f} s"
    return f"{secs:.1f} s"


def _query_value(name: str, default: str = "") -> str:
    value = st.query_params.get(name, default)
    if isinstance(value, list):
        return str(value[0]) if value else default
    return str(value)


def _choose_subject(code: str) -> None:
    st.session_state["chosen_subject"] = code


def _start_quiz() -> None:
    name = (st.session_state.get("player_name") or "").strip() or "Gast"
    subject = st.session_state.get("chosen_subject") or "math"
    label = st.session_state.get("difficulty_choice") or "Leicht"
    difficulty = DIFFICULTY_FROM_LABEL.get(label, 1)
    run_data = start_quiz_run(
        player_id=name,
        subject=subject,
        level_number=1,
        target_difficulty=difficulty,
        question_count=10,
    )
    if not run_data["questions"]:
        st.session_state["start_error"] = (
            "Für dieses Fach sind gerade keine Fragen da. Wähle ein anderes Fach."
        )
        return

    st.session_state["player_id"] = name
    st.session_state["run_data"] = run_data
    st.session_state["question_index"] = 0
    st.session_state["answers_log"] = []
    st.session_state["summary"] = None
    st.session_state["total_elapsed_sec"] = 0.0
    st.session_state["feedback"] = None
    st.session_state["start_error"] = None
    st.session_state["celebrated"] = False
    st.session_state["question_start_perf"] = time.perf_counter()
    st.session_state["screen"] = "quiz"


def _submit_answer(option: str) -> None:
    run_data = st.session_state["run_data"]
    idx = st.session_state["question_index"]
    question = run_data["questions"][idx]
    start_perf = st.session_state.get("question_start_perf") or time.perf_counter()
    elapsed_ms = max(1, int((time.perf_counter() - start_perf) * 1000))
    st.session_state["total_elapsed_sec"] += elapsed_ms / 1000.0

    event = record_answer_event(
        run_id=run_data["run_id"],
        question=question,
        question_index=idx + 1,
        user_answer=option,
        response_time_ms=elapsed_ms,
    )
    tier = max(1, min(3, int(question.get("difficulty_tier", 1))))
    st.session_state["answers_log"].append(
        {
            "nr": idx + 1,
            "prompt": question["prompt"],
            "user_answer": option,
            "correct_answer": event["correct_answer"],
            "is_correct": event["is_correct"],
            "time_sec": round(elapsed_ms / 1000.0, 2),
            "points": event["points_earned"],
            "difficulty_label": DIFFICULTY_LABELS.get(tier, str(tier)),
        }
    )
    st.session_state["feedback"] = st.session_state["answers_log"][-1]
    st.session_state["screen"] = "feedback"


def _advance() -> None:
    run_data = st.session_state["run_data"]
    nxt = st.session_state["question_index"] + 1
    if nxt >= len(run_data["questions"]):
        st.session_state["summary"] = finish_quiz_run(run_data["run_id"])
        st.session_state["screen"] = "summary"
        return
    st.session_state["question_index"] = nxt
    st.session_state["question_start_perf"] = time.perf_counter()
    st.session_state["feedback"] = None
    st.session_state["screen"] = "quiz"


def _back_to_setup() -> None:
    st.session_state["screen"] = "setup"
    st.session_state["run_data"] = None
    st.session_state["question_index"] = 0
    st.session_state["answers_log"] = []
    st.session_state["summary"] = None
    st.session_state["feedback"] = None
    st.session_state["question_start_perf"] = None
    st.session_state["celebrated"] = False


def _ensure_db() -> None:
    if st.session_state["db_ready"]:
        return
    init_db()
    seed_questions()
    st.session_state["db_ready"] = True


def _render_shared_banner() -> None:
    if _query_value("shared") != "1":
        return
    subject = _query_value("subject", "Quiz")
    correct = _query_value("correct", "?")
    total = _query_value("total", "10")
    score = _query_value("score", "0")
    time_sec = _query_value("time_sec", "0")
    st.info(
        f"{subject}: {correct} von {total} richtig, {score} Punkte, {time_sec} s.",
        icon=":material/ios_share:",
        title="Geteiltes Ergebnis",
    )


def _render_setup_screen() -> None:
    st.title("Lern- und Quiz-Arena", icon=":material/school:")
    st.markdown(
        "Schön, dass du da bist. Such dir ein Fach und eine Stufe aus. "
        "Zehn Fragen warten, und die vier Antworten stehen in jeder Runde an einer anderen Stelle."
    )

    _render_shared_banner()

    with st.container(border=True):
        st.text_input(
            "Dein Name",
            key="player_name",
            placeholder="Gast",
            persist_state="session",
        )
        chosen = st.session_state["chosen_subject"]
        chosen_label, _, _ = _subject_meta(chosen)
        st.caption(f"Ausgewählt: {chosen_label}")

        with st.grid(3, min_column_width=210):
            for code, label, blurb, icon in SUBJECTS:
                with st.container(border=True, height="stretch"):
                    st.subheader(label, icon=icon)
                    st.caption(blurb)
                    st.space("stretch")
                    selected = code == chosen
                    st.button(
                        "Ausgewählt" if selected else "Auswählen",
                        key=f"pick_{code}",
                        type="primary" if selected else "secondary",
                        icon=":material/check:" if selected else ":material/arrow_forward:",
                        width="stretch",
                        on_click=_choose_subject,
                        args=(code,),
                    )

        st.segmented_control(
            "Schwierigkeit",
            options=["Leicht", "Mittel", "Schwer"],
            default="Leicht",
            required=True,
            key="difficulty_choice",
            width="stretch",
        )
        st.button(
            "Quiz starten",
            key="start_quiz",
            type="primary",
            icon=":material/play_arrow:",
            width="stretch",
            on_click=_start_quiz,
        )
        if st.session_state.get("start_error"):
            st.error(st.session_state["start_error"], icon=":material/error:")

    _render_catalog_check()


def _render_catalog_check() -> None:
    with st.expander("Fragenbestand prüfen", icon=":material/rule:"):
        st.caption(
            "Liest den Fragenkatalog, sucht fehlende oder doppelte Angaben "
            "und lädt die Fragen probeweise in eine eigene Datenbank."
        )
        if st.button(
            "Prüfung starten",
            key="run_check",
            icon=":material/fact_check:",
        ):
            st.session_state["check_report"] = run_check()

        report = st.session_state.get("check_report")
        if not report:
            return

        if report["ok"]:
            st.success(
                f"{report['question_count']} Fragen geladen, {report['active']} davon aktiv.",
                icon=":material/check_circle:",
                title="Prüfung bestanden",
            )
        else:
            st.error(
                f"{len(report['errors'])} Fehler im Fragenkatalog.",
                icon=":material/error:",
                title="Prüfung nicht bestanden",
            )

        st.dataframe(
            pd.DataFrame(report["subjects"]),
            hide_index=True,
            width="stretch",
            alt="Anzahl der Fragen je Fach und Schwierigkeit",
        )
        for item in report["errors"]:
            st.write(f"**{item['question_id']}:** {item['message']}")
        for item in report["warnings"]:
            st.caption(f"{item['question_id']}: {item['message']}")


def _render_quiz_screen() -> None:
    run_data = st.session_state["run_data"]
    questions = run_data["questions"]
    idx = st.session_state["question_index"]
    if idx >= len(questions):
        st.session_state["summary"] = finish_quiz_run(run_data["run_id"])
        st.session_state["screen"] = "summary"
        st.rerun()
        return

    if st.session_state["question_start_perf"] is None:
        st.session_state["question_start_perf"] = time.perf_counter()

    question = questions[idx]
    tier = max(1, min(3, int(question.get("difficulty_tier", 1))))
    subject_label, _, subject_icon = _subject_meta(run_data["subject"])
    name = st.session_state.get("player_id") or "Gast"

    st.progress(idx / len(questions), text=f"Frage {idx + 1} von {len(questions)}")
    st.caption(f"{name} · {subject_label}")

    with st.container(border=True):
        st.badge(
            DIFFICULTY_LABELS.get(tier, str(tier)),
            icon=":material/signal_cellular_alt:",
            color=DIFFICULTY_COLOR.get(tier, "gray"),
        )
        st.subheader(question["prompt"], icon=subject_icon)
        if question.get("subtopic"):
            st.caption(str(question["subtopic"]).replace("_", " "))

    options = question.get("options") or []
    with st.grid(2, min_column_width=240):
        for opt_i, option in enumerate(options):
            st.button(
                option,
                key=f"ans_{question['question_id']}_{opt_i}",
                width="stretch",
                wrap=True,
                on_click=_submit_answer,
                args=(option,),
            )


def _render_feedback_screen() -> None:
    run_data = st.session_state["run_data"]
    feedback = st.session_state.get("feedback")
    if not feedback:
        st.session_state["screen"] = "quiz"
        st.rerun()
        return

    total = len(run_data["questions"])
    st.progress(
        feedback["nr"] / total,
        text=f"Frage {feedback['nr']} von {total}",
    )
    if feedback["is_correct"]:
        st.success(
            f"+{feedback['points']} Punkte in {feedback['time_sec']} s.",
            icon=":material/check_circle:",
            title="Richtig",
        )
    else:
        st.error(
            f"Die Lösung ist: {feedback['correct_answer']}",
            icon=":material/cancel:",
            title="Knapp daneben",
        )

    with st.container(border=True):
        st.markdown(feedback["prompt"])
        st.caption(f"Deine Antwort: {feedback['user_answer']}")

    last = feedback["nr"] >= total
    st.button(
        "Zum Ergebnis" if last else "Nächste Frage",
        key="advance_quiz",
        type="primary",
        icon=":material/arrow_forward:",
        width="stretch",
        on_click=_advance,
    )


def _outcome_copy(correct: int, answered: int) -> tuple[str, str]:
    ratio = (correct / answered) if answered else 0.0
    if ratio >= 0.8:
        return "Stark gemacht", "Das sitzt. Die meisten Antworten waren richtig."
    if ratio >= 0.6:
        return "Gut gelöst", "Du liegst bei mindestens 60 Prozent. Die offenen Fragen stehen unten."
    return "Weiterüben lohnt sich", "Schau dir die Lösungen unten an und starte noch eine Runde."


def _render_charts(answers_log: list[dict]) -> None:
    frame = pd.DataFrame(
        {
            "Frage": [str(item["nr"]) for item in answers_log],
            "Sekunden": [item["time_sec"] for item in answers_log],
            "Ergebnis": [
                "Richtig" if item["is_correct"] else "Falsch" for item in answers_log
            ],
        }
    )
    st.subheader("Dein Tempo", icon=":material/timer:")
    datasets = []
    series = []
    for name in ("Richtig", "Falsch"):
        subset = frame[frame["Ergebnis"] == name]
        if subset.empty:
            continue
        datasets.append({"source": subset})
        series.append(
            {
                "type": "scatter",
                "name": name,
                "datasetIndex": len(datasets) - 1,
                "encode": {"x": "Frage", "y": "Sekunden"},
            }
        )
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "item"},
            "dataset": datasets,
            "xAxis": {"type": "category", "name": "Frage"},
            "yAxis": {"name": "Sekunden"},
            "series": series,
        },
        height=280,
        alt="Antwortzeit je Frage, getrennt nach richtigen und falschen Antworten",
    )
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": frame[["Frage", "Sekunden"]]},
            "xAxis": {"type": "category", "name": "Frage"},
            "yAxis": {"name": "Sekunden"},
            "series": [{"type": "bar", "encode": {"x": "Frage", "y": "Sekunden"}}],
        },
        height=280,
        alt="Sekunden pro Frage, von der ersten bis zur letzten",
    )


def _share_text(summary: dict, subject_label: str, total_sec: float) -> str:
    name = st.session_state.get("player_id") or "Gast"
    lines = [
        f"{name} · {subject_label}",
        (
            f"{summary['correct_count']} von {summary['answered_count']} richtig · "
            f"{summary['score']} Punkte · {_format_duration(total_sec)}"
        ),
    ]
    page_url = ""
    try:
        page_url = st.context.url or ""
    except Exception:
        page_url = ""
    base = page_url.split("?", 1)[0]
    query = urlencode(
        {
            "shared": "1",
            "subject": subject_label,
            "correct": summary["correct_count"],
            "total": summary["answered_count"],
            "score": summary["score"],
            "time_sec": round(total_sec, 1),
        }
    )
    lines.append(f"{base}?{query}" if base else f"?{query}")
    return "\n".join(lines)


def _render_summary_screen() -> None:
    run_data = st.session_state["run_data"]
    summary = st.session_state["summary"] or {}
    answers_log = st.session_state["answers_log"]
    total_sec = st.session_state["total_elapsed_sec"]
    subject_label, _, _ = _subject_meta(run_data["subject"])
    correct = int(summary.get("correct_count", 0))
    answered = int(summary.get("answered_count", 0))
    headline, detail = _outcome_copy(correct, answered)

    if answered and correct / answered >= 0.8 and not st.session_state["celebrated"]:
        st.balloons()
        st.session_state["celebrated"] = True

    st.title(headline, icon=":material/emoji_events:")
    st.markdown(detail)

    col1, col2, col3 = st.columns(3)
    col1.metric(
        "Richtige Antworten",
        f"{correct} von {answered}",
        border=True,
    )
    col2.metric("Benötigte Zeit", _format_duration(total_sec), border=True)
    col3.metric("Punkte", int(summary.get("score", 0)), border=True)

    if answers_log:
        _render_charts(answers_log)
        st.subheader("Deine Antworten", icon=":material/fact_check:")
        for item in answers_log:
            status = "Richtig" if item["is_correct"] else "Falsch"
            with st.container(border=True):
                st.markdown(
                    f"**Frage {item['nr']}** · {status} · {item['difficulty_label']} · "
                    f"{item['time_sec']} s · {item['points']} Punkte"
                )
                st.write(item["prompt"])
                st.caption(f"Deine Antwort: {item['user_answer'] or '–'}")
                if not item["is_correct"]:
                    st.caption(f"Lösung: {item['correct_answer']}")

    st.subheader("Ergebnis teilen", icon=":material/ios_share:")
    st.code(_share_text(summary, subject_label, total_sec), language="text")
    st.button(
        "Noch eine Runde",
        key="another_round",
        type="primary",
        icon=":material/replay:",
        width="stretch",
        on_click=_back_to_setup,
    )


def main() -> None:
    st.set_page_config(
        page_title="Lern- und Quiz-Arena",
        page_icon=":material/school:",
        layout="centered",
    )
    _init_session_state()
    _ensure_db()

    if st.session_state["screen"] != "setup" and not st.session_state.get("run_data"):
        st.session_state["screen"] = "setup"

    screen = st.session_state["screen"]
    if screen == "setup":
        _render_setup_screen()
    elif screen == "quiz":
        _render_quiz_screen()
    elif screen == "feedback":
        _render_feedback_screen()
    elif screen == "summary":
        _render_summary_screen()


if __name__ == "__main__":
    main()
