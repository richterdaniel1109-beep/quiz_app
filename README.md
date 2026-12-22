# Lern- und Quiz-Arena

Schön, dass du da bist. Such dir ein Fach aus, stell die Stufe ein und leg los. Zehn Fragen warten, jede mit vier Antworten. In jeder neuen Runde stehen die Antworten an einer anderen Stelle, also hilft Auswendiglernen der Position nicht.

## Die Fächer

In jedem Fach liegen 30 Fragen: 10 leichte, 10 mittlere und 10 schwere.

| Fach | Worum es geht |
| --- | --- |
| Mathematik | Rechnen, Formen und kleine Rätsel |
| Erdkunde | Länder, Flüsse und Hauptstädte |
| Biologie | Körper, Tiere und Pflanzen |
| Physik | Kräfte, Licht und Energie |
| Film | Regie, Figuren und Filmgeschichte |
| Sport | Regeln, Rekorde und Turniere |

## Allein spielen

1. Lass die Spielart auf „Allein“.
2. Trag deinen Namen ein. Lässt du das Feld leer, spielst du als Gast.
3. Wähl ein Fach auf der Karte.
4. Stell Leicht, Mittel oder Schwer ein.
5. Tippe auf „Quiz starten“.
6. Eine Antwort ist ein Klick auf das Kästchen.
7. Danach siehst du, ob es richtig war, und am Ende Punkte, Zeit und deine Runde.

## Mehrspieler

Bis zu sechs Personen raten am selben Gerät, eine nach der anderen.

1. Stell die Spielart auf „Mehrspieler“ und wähl 2 bis 6 Spieler.
2. Tragt eure Namen ein. Ein leeres Feld heißt Spieler 1, Spieler 2 und so weiter.
3. Wählt gemeinsam Fach und Schwierigkeit.
4. Spieler 1 beantwortet alle zehn Fragen. Danach kommt Spieler 2, dann der nächste.
5. Unterwegs gibt es kein Richtig und kein Falsch. So hat jede Person dieselbe Chance.
6. Alle bekommen dieselben Fragen. Die Antworten stehen bei jedem Spieler an einer anderen Stelle.
7. Wenn die letzte Person fertig ist, kommt das Siegertreppchen. Die Lösungen stehen darunter.

Die Punktzahl entscheidet. Bei Gleichstand zählen zuerst die richtigen Antworten, dann die kürzere Zeit.

Hell und Dunkel schaltest du in den Streamlit-Einstellungen. Die Fläche ist warm und papierfarben, die Knöpfe türkis.

Unter „Fragenbestand prüfen“ kannst du nachsehen, ob der Fragenkatalog vollständig ist.

## Mitspielen am eigenen Rechner

Python 3.12 und die Pakete aus `requirements.txt` reichen.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Unter Windows öffnet ein Doppelklick auf `Start_Test.bat` die App im Browser. Das schwarze Fenster bleibt offen, solange du spielst.

Wer lieber in der Konsole rät, startet:

```powershell
python -m src.app
```

Dort gibst du die Antwort als Buchstaben A–D, als Zahl 1–4 oder als Text ein. Ab 60 Prozent richtigen Antworten ist das Level geschafft, und die nächste Stufe wartet.
