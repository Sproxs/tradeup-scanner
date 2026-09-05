# CLAUDE.md — Arbeitsregeln für dieses Repo

Dieses Repo setzt `docs/PLAN.md` (CS2 Trade-up Scanner, v7) um. Der Plan ist die
Spezifikation. Bei Widerspruch zwischen Plan und Code gewinnt der Plan; bei Widerspruch
zwischen Plan und dieser Datei gewinnt der Plan.

## Vor jeder Aufgabe

1. Lies den in der Aufgabe genannten Abschnitt aus `docs/PLAN.md` vollständig.
2. Lies `docs/TASKS.md`, um zu sehen, welcher Schritt dran ist und was sein Gate ist.
3. Wenn etwas im Plan unklar ist: **fragen, nicht annehmen.**

## Harte Regeln (kein Ermessen)

- **Jede Zahl kommt aus `params.yaml`.** Keine Konstanten im Code, auch keine „offensichtlichen"
  wie 0.15, 0.07 oder 10. Zugriff nur über `tradeup.params.load()`.
- **Beträge sind Cent als `int`.** Niemals `float` für Geld.
- **Wahrscheinlichkeiten sind `fractions.Fraction`.** Niemals `float`. Summen müssen exakt 1 sein.
- **Floats von Skins werden als `str` gespeichert** (Originaltext der Quelle) und erst in der
  Engine per `float()` in float64 gewandelt. Nie runden, nie kürzen.
- **Nie schätzen.** Fehlender Float → Status `float_unknown`, nicht rechnen. Fehlender Preis
  → `sell = 0`. Kein Median, kein Mittelwert, kein „ungefähr" als Ersatz für fehlende Daten.
- **Pessimistisch bei Unsicherheit.** Wenn zwei Interpretationen möglich sind, die konservativere
  (Kandidat verwerfen, `sell = 0`, längerer Hold).
- **Tests machen keine Netzwerkanfragen.** `tests/conftest.py` blockiert Sockets. Alle
  API-Antworten kommen aus `tests/fixtures/`. Wer Netzwerk braucht, schreibt eine Fixture.
- **Tests werden nicht geändert, um sie grün zu bekommen.** Wenn ein Test falsch ist, wird
  das gemeldet und begründet, nicht still korrigiert.
- **Ein Schritt = ein Commit.** Diff über ~300 Zeilen ist ein Zeichen, dass der Schritt zu groß
  war; dann aufteilen und fragen.

## Arbeitsweise je Schritt

1. Tests für das Gate existieren (oder werden zuerst geschrieben und gezeigt).
2. Implementierung, bis `pytest` grün ist.
3. Kurze Zusammenfassung: was wurde gebaut, welche Annahme aus Anhang A wurde berührt.

## Definition „fertig"

- `pytest -q` grün
- `ruff check src tests` ohne Befund
- Kein `TODO`, kein `NotImplementedError` im bearbeiteten Modul
- Gate-Test des Schritts vorhanden und benannt nach dem Schritt (`test_step01_*`)

## Nicht tun

- Keine UI, keine Netzwerk-Clients, keine Suche bauen, bevor der zugehörige Schritt in
  `docs/TASKS.md` dran ist.
- Keine „Vereinfachungen" der Gebührenformel (`× 0.87`, `/ 1.15`). Die Formel ist stückweise
  mit Mindestgebühren; siehe PLAN.md „Definitionen".
- Keine Schätzung von `p`, `r` oder Liquidität. Diese Werte kommen aus `params.yaml`
  (pessimistische Platzhalter) oder aus dem Trade-Log.
