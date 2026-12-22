# Lern- und Quiz-Arena

Ein kleines Lernquiz mit 180 Multiple-Choice-Fragen. Jede Frage hat vier Antworten. Es gibt eine Web-Oberfläche und eine Konsole.

## Fächer

Je 30 Fragen, aufgeteilt in leicht, mittel und schwer (je 10):

- Mathematik
- Erdkunde
- Biologie
- Physik
- Film
- Sport

Die Fragen stehen in `data/questions.json`. Beim Start werden sie in `data/quiz_analytics.db` geladen. Einträge, die nicht mehr in der Datei stehen, werden inaktiv und kommen nicht mehr ins Quiz. In derselben Datenbank liegen die Spielstände und Antwortzeiten.

## Antworten mischen

Zu Beginn jeder Runde mischt das Programm die vier Antworten. Die Reihenfolge bleibt für diese Frage stabil, bis die Runde vorbei ist. Die nächste Runde mischt neu. Gewertet wird der Antworttext, nicht die Position.

## Installation

Im Projektordner, mit dem vorhandenen virtuellen Environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Web-App starten

```powershell
.\.venv\Scripts\python.exe -m streamlit run src\web_app.py
```

Im Browser:

1. Namen eintragen. Leer lassen gilt als Gast.
2. Ein Fach auf der Karte wählen.
3. Leicht, Mittel oder Schwer einstellen.
4. Quiz starten. Eine Antwort ist ein Klick auf das Kästchen.
5. Nach jeder Frage siehst du, ob sie richtig war, und danach das Ergebnis.

Hell und Dunkel schaltest du in den Streamlit-Einstellungen. Die Oberfläche ist warm und papierfarben, die Knöpfe sind türkis.

## Konsole starten

```powershell
.\.venv\Scripts\python.exe -m src.app
```

Die Konsole fragt das Fach ab und spielt Level mit je 10 Fragen. Antworten gibst du als Buchstabe (A–D), als Zahl (1–4) oder als Text ein.

Bestanden ist ein Level ab 60 % richtiger Antworten. Danach steigt das Level, und die Schwierigkeit geht höchstens bis 3. Darunter bleibt das Level auf derselben Stufe.

## Hinweise

Fremdsprachen und eine Mathe-Klassenstufe sind nicht im Fragenkatalog. Die Konsole bietet sie deshalb nicht an.

Neue Fragen gehören nach `data/questions.json` und danach einmal neu in die Datenbank, zum Beispiel über einen Neustart der App in einem neuen Browser-Tab.
