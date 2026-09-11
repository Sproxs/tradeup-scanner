"""Schritt 14d2 - `runner.py`: der Halter des Scanlaufs, ein Zustand hinter einem Schloss.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 1 (Eingabe) und 3.4 (Anfragebudget),
`docs/TASKS.md` Zeile 14d2 ("Halter und Routen"). Der Gate-Test ist
`tests/test_step14d2_scanlauf.py`; die Anzeige des Laufs auf der Uebersicht ist Schritt 14d3,
die Persistenz ueber den Neustart Schritt 14d4.

Was hier steht und was nicht
============================

Dieses Modul haelt den einen veraenderlichen Zustand der Weboberflaeche: laeuft gerade ein
Scan, und was ist beim letzten herausgekommen. Es baut keinen Scan zusammen. Die Arbeit
(`work`), die Fortschrittsquelle (`progress`) und der Starter (`starter`) kommen herein;
`pipeline`, `steam_client` und `search` sind diesem Modul verboten (Entscheidung D7 des
Teamleiters, gepinnt von `test_step14d2_the_holder_does_not_import_the_application`). Wer die
drei Stuecke zusammensetzt, ist nicht dieser Schritt - die Weboberflaeche darf den Scan nicht
ein zweites Mal neben `cli.py` bauen, denn zwei Zusammenbauten laufen irgendwann auseinander.

Der Halter kennt auch das Anzeigemodell nicht: er haelt, was die Arbeit liefert, und gibt es
unveraendert zurueck (`object`, nicht `viewmodel.ScanView` -
`test_step14d2_the_holder_does_not_look_into_the_result`). Was daraus eine Seite wird, weiss
`tradeup.web`.

Entscheidungen des Teamleiters, die hier gelten (14d2)
=====================================================

D1. Der veraenderliche Zustand sitzt hinter einem `threading.Lock`. Die Uebergaenge sind ohne
    echten Faden pruefbar, weil **auch der Starter** injiziert wird; die Vorbelegung
    (`thread_starter`) baut einen Daemon-Faden.
D2. Vier Zustaende: nichts gelaufen / laeuft / fertig / gescheitert, als oeffentliche
    Konstanten (`SCAN_IDLE`, `SCAN_RUNNING`, `SCAN_DONE`, `SCAN_FAILED`) mit ihrem sichtbaren
    Wort an einem Ort (`SCAN_STATE_TEXT`). Es gibt keinen Weg zurueck nach "nichts gelaufen"
    und kein Abbrechen: ein halber Scan, den die Oberflaeche wegwirft, waere ein Ergebnis,
    das niemand mehr einordnen kann.
D3. Nie zwei Scans gleichzeitig. `start()` sagt mit `True`/`False`, ob dieser Aufruf den Lauf
    ausgeloest hat; die Ablehnung wird in `webapp` sichtbar beantwortet (409), nicht still
    verschluckt.
D4. Nie ein halber Stand als ganzer: das Ergebnis des vorigen Laufs bleibt stehen, bis der
    neue fertig ist, und ein gescheiterter Lauf ersetzt es nicht.
D5. Ein Fehler ist ein Zustand, kein stiller Abbruch: `ScanError` traegt Klasse und Meldung
    der Ausnahme, der Stapelverlauf geht nach stderr (fuer den Betreiber, nicht auf die
    Seite). Nach einem gescheiterten Lauf ist ein neuer Start moeglich.
D6. Der Fortschritt ist ein Schnappschuss der injizierten Quelle und wird nur waehrend eines
    Laufs erfragt. Er darf hinterherhinken: an ihm haengt keine Entscheidung, er wird nur
    angezeigt. Ohne Quelle bleibt er unbekannt (`None`) - nie eine geratene 0. Erweitert in
    14d3 (Hinweis 1 des 14d2-Reviewers, Entscheidung des Teamleiters): auch eine Quelle, die
    wirft, ergibt "kein Fortschritt" und nicht eine gefallene Seite - ihr Stapelverlauf geht
    nach stderr, siehe `snapshot`.

Signaturen
==========

    ScanRunner(work, progress=None, starter=thread_starter)
        work:     Callable[[], object]                       - der Scan; sein Ergebnis wird
                                                               unveraendert gehalten
        progress: Callable[[], ScanProgress | None] | None   - Verbrauch des laufenden Scans
        starter:  Callable[[Callable[[], None]], None]       - fuehrt die Arbeit aus
    ScanRunner.start() -> bool        `True`, wenn dieser Aufruf den Lauf ausgeloest hat
    ScanRunner.snapshot() -> ScanStatus   der einzige Leseweg
    ScanRunner.restore(view) -> bool  ein gespeicherter Stand als Anfangsbild (14d5 E8);
                                      `True`, wenn er uebernommen wurde
    thread_starter(job) -> None       die Vorbelegung: ein Daemon-Faden auf `job`
    ScanStatus(state, view, progress, error, can_start), ScanProgress(used, limit),
    ScanError(kind, message): frozen dataclasses

Zahlen im Modul
===============

Keine.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from dataclasses import dataclass

__all__ = [
    "SCAN_DONE",
    "SCAN_FAILED",
    "SCAN_IDLE",
    "SCAN_RUNNING",
    "SCAN_STATES",
    "SCAN_STATE_TEXT",
    "ScanError",
    "ScanProgress",
    "ScanRunner",
    "ScanStatus",
    "thread_starter",
]

SCAN_IDLE = "scan_idle"
"""Nichts gelaufen: der Anfangszustand, ohne Ergebnis und ohne Fehler (D2)."""

SCAN_RUNNING = "scan_running"
"""Laeuft: genau ein Lauf ist unterwegs; ein zweiter Start wird abgelehnt (D3)."""

SCAN_DONE = "scan_done"
"""Fertig: der letzte Lauf hat ein Ergebnis geliefert (D2)."""

SCAN_FAILED = "scan_failed"
"""Gescheitert: der letzte Lauf endete mit einer Ausnahme - ein Zustand, kein Abbruch (D5)."""

SCAN_STATES = (SCAN_IDLE, SCAN_RUNNING, SCAN_DONE, SCAN_FAILED)
"""Die vier Zustaende in der Reihenfolge, in der ein Scan sie durchlaeuft (D2)."""

SCAN_STATE_TEXT = {
    SCAN_IDLE: "Noch kein Scan",
    SCAN_RUNNING: "Scan läuft",
    SCAN_DONE: "Scan fertig",
    SCAN_FAILED: "Scan gescheitert",
}
"""Das sichtbare Wort je Zustand - ein Wortlaut, ein Ort (D2, wie `viewmodel.PRICE_AGE_SHORT`).

`tradeup.web` schreibt diese Woerter nicht noch einmal hin; das pinnt
`test_step14d3_the_words_of_the_states_stand_in_one_place_only`.
"""


# --- Der Schnappschuss: was ein Leser vom Halter sieht (Festlegung D des Gate-Tests) ------------

@dataclass(frozen=True)
class ScanProgress:
    """Der Verbrauch des laufenden Scans gegen seinen Nenner (D6, 14d1).

    Die Quelle ist das `RequestBudget` **des laufenden Scans** (`limit - remaining` gegen
    `limit`), nicht der aktuelle Parameterstand: sonst liefen Anzeige und Wirklichkeit
    auseinander, wenn jemand waehrend des Laufs an `params.yaml` dreht (14d1). `limit` darf
    `None` sein - dann ist der Nenner unbekannt und wird nicht geraten.
    """

    used: int
    limit: int | None


@dataclass(frozen=True)
class ScanError:
    """Klasse und Meldung der Ausnahme - kein Stapelverlauf (D5).

    `kind` ist `type(exc).__name__`, `message` ist `str(exc)`. Der Stapelverlauf geht nach
    stderr: er gehoert dem Betreiber, und eine Seite voller Rahmenzeilen sagt dem Nutzer
    nichts ueber seinen Scan.
    """

    kind: str
    message: str


@dataclass(frozen=True)
class ScanStatus:
    """Der eine Leseweg des Halters: ein unveraenderlicher Stand zu einem Zeitpunkt.

    `view` ist das Ergebnis des letzten **fertigen** Laufs (D4: es bleibt waehrend eines neuen
    Laufs stehen und ueberlebt einen gescheiterten). `progress` steht nur waehrend eines Laufs
    und nur, wenn es eine Quelle gibt (D6). `can_start` sagt der Seite, ob der Knopf an ist.
    """

    state: str
    view: object | None
    progress: ScanProgress | None
    error: ScanError | None
    can_start: bool


# --- Der Starter (D1) ---------------------------------------------------------------------------

def thread_starter(job: Callable[[], None]) -> None:
    """Die Vorbelegung: die Arbeit laeuft in einem Daemon-Faden, damit die Seite antwortet.

    `daemon=True`, damit ein laufender Scan den Prozess beim Beenden nicht festhaelt - wer den
    Server schliesst, will nicht auf eine Steam-Abfrage warten. Der Faden wird ohne Rueckgabe
    gestartet; sein Ergebnis holt sich `_run` selbst in den Halter.
    """
    threading.Thread(target=job, daemon=True).start()


# --- Der Halter (D1 bis D6) ---------------------------------------------------------------------

class ScanRunner:
    """Haelt den Zustand eines Scans: laeuft gerade einer, und was kam beim letzten heraus.

    Arbeit, Fortschrittsquelle und Starter kommen herein (D1, D6, D7). Der veraenderliche
    Zustand sitzt hinter `_lock`; `start()` und `snapshot()` duerfen aus verschiedenen Faeden
    gerufen werden.
    """

    def __init__(
        self,
        work: Callable[[], object],
        progress: Callable[[], ScanProgress | None] | None = None,
        starter: Callable[[Callable[[], None]], None] = thread_starter,
    ) -> None:
        self._work = work
        self._progress = progress
        self._starter = starter
        self._lock = threading.Lock()
        self._state = SCAN_IDLE
        self._view: object | None = None
        self._error: ScanError | None = None

    def start(self) -> bool:
        """Einen Lauf ausloesen; `False`, wenn schon einer laeuft (D3).

        Der Zustand wird **vor** dem Ruf des Starters auf "laeuft" gesetzt und das Schloss
        davor wieder freigegeben: so sieht ein zweiter Start - aus einem anderen Faden, aus
        dem Starter heraus oder aus der laufenden Arbeit - den Lauf und wird abgelehnt, ohne
        dass jemand am Schloss haengt.

        Wirft der Starter selbst (etwa weil kein Faden mehr zu haben ist), bleibt der Halter
        nicht fuer immer in "laeuft" stehen: der Fehlschlag wird zum Zustand, und die Ausnahme
        geht weiter an den Aufrufer.
        """
        with self._lock:
            if self._state == SCAN_RUNNING:
                return False
            self._state = SCAN_RUNNING
        try:
            self._starter(self._run)
        except BaseException as exc:
            self._fail(exc)
            raise
        return True

    def snapshot(self) -> ScanStatus:
        """Der Stand jetzt - ein Schnappschuss, der nichts bewegt (D6).

        Der Fortschritt wird ausserhalb des Schlosses geholt: die Quelle ist fremder Code, und
        wer fremden Code unter dem eigenen Schloss ruft, sperrt irgendwann den ganzen Halter.
        Dass der Wert dabei einen Wimpernschlag aelter sein kann als der Zustand, ist gewollt -
        er wird angezeigt, an ihm haengt keine Entscheidung.

        Antwortet die Quelle nicht, ist das kein Grund, den Stand zu verlieren (D6, erweitert
        in 14d3): ihr Fehlschlag wird zu "kein Fortschritt" - dem Geviertstrich auf der Seite -
        und nicht zur Ausnahme, die jede Seite der Oberflaeche zu einem 500 machte. Waehrend
        eines Laufs ruft **jede** Seite diesen Weg; eine kaputte Nebensache darf nicht die
        ganze Oberflaeche hinunterziehen, und "wir wissen es nicht" ist eine gueltige Auskunft
        (CLAUDE.md: pessimistisch bei Unsicherheit). Verschluckt wird der Fehlschlag dabei
        nicht: er geht wie der Stapelverlauf eines gescheiterten Scans nach stderr (D5), wo
        der Betreiber ihn sucht. Gefangen wird `Exception` und nicht `BaseException` -
        `KeyboardInterrupt` und `SystemExit` gehoeren dem Prozess und nicht dieser Anzeige.
        """
        with self._lock:
            state = self._state
            view = self._view
            error = self._error
        progress = None
        if state == SCAN_RUNNING and self._progress is not None:
            try:
                progress = self._progress()
            except Exception:  # noqa: BLE001 - jeder Fehlschlag der Quelle ist "unbekannt" (D6)
                traceback.print_exc()
                progress = None
        return ScanStatus(
            state=state,
            view=view,
            progress=progress,
            error=error,
            can_start=state != SCAN_RUNNING,
        )

    def restore(self, view: object) -> bool:
        """Einen gespeicherten Stand als Anfangsbild uebernehmen (14d5 E8); `True`, wenn er zaehlt.

        Gedacht fuer den Serverstart: der letzte Scan aus `scanstore` soll zu sehen sein, bevor
        in diesem Prozess einer gelaufen ist. Uebernommen wird er nur aus "nichts gelaufen"
        heraus, und mehr als "fertig" kann er nicht ausloesen:

        *   D2 (kein Weg zurueck): der Zustand geht von `SCAN_IDLE` nach `SCAN_DONE`, nie
            umgekehrt und nie an einem laufenden Scan vorbei.
        *   D4 (nie ein halber Stand als ganzer): ein geladener Stand ist per Definition aelter
            als alles, was dieser Prozess selbst erarbeitet hat - er ersetzt darum weder ein
            Ergebnis noch einen Fehlschlag dieses Prozesses. `False` sagt dem Aufrufer, dass
            der Stand nicht genommen wurde; verworfen wird dabei nichts ausser dem Angebot.

        Der Halter schaut in `view` nicht hinein (wie bei `work`): was daraus eine Seite wird,
        weiss `tradeup.web`.
        """
        with self._lock:
            if self._state != SCAN_IDLE:
                return False
            self._view = view
            self._error = None
            self._state = SCAN_DONE
            return True

    def _run(self) -> None:
        """Die Arbeit ausfuehren und ihren Ausgang zum Zustand machen (D4, D5).

        Ein `BaseException`, das keine `Exception` ist (`KeyboardInterrupt`, `SystemExit`),
        wird nach dem Eintragen weitergeworfen: es ist keine Sache dieses Scans. Geschluckt
        wird es nicht - aber der Halter bleibt auch nicht in "laeuft" stehen, denn das naehme
        dem Nutzer still jeden weiteren Scan.
        """
        try:
            view = self._work()
        except BaseException as exc:
            traceback.print_exc()
            self._fail(exc)
            if not isinstance(exc, Exception):
                raise
            return
        with self._lock:
            self._view = view
            self._error = None
            self._state = SCAN_DONE

    def _fail(self, exc: BaseException) -> None:
        """Einen Fehlschlag eintragen, ohne das letzte gute Ergebnis anzuruehren (D4, D5).

        Eingetragen wird nur, solange der Lauf noch als laufend gilt: so ueberschreibt der
        Sicherungsgriff aus `start()` nicht den Fehler, den `_run` schon genauer kennt.
        """
        with self._lock:
            if self._state != SCAN_RUNNING:
                return
            self._error = ScanError(kind=type(exc).__name__, message=str(exc))
            self._state = SCAN_FAILED
