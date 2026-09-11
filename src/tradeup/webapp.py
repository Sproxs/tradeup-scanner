"""Schritt 14b/14c1/14c2/14d2/14d3 - `webapp.py`: Transport und Routing der Weboberflaeche.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4, Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeilen 14b (Geruest), 14c1 (Umbau), 14c2 (Liste und Detail), 14d2 (Halter und
Routen) und 14d3 (Anzeige des Laufs) und der Entwurf `design/Tradeup Scanner.dc.html` mit
`design/README.md`.

Was hier steht und was nicht (Schnitt aus 14c1)
===============================================

Dieses Modul ist die Aussenseite der App: es nimmt eine Anfrage entgegen, entscheidet, was sie
beantwortet, und schreibt Bytes zurueck. Wie eine Seite aussieht, weiss es nicht mehr - das
steht seit 14c1 im Paket `tradeup.web`:

    web/html.py        HTML-Bausteine, Escaping, die Inline-Stile des Entwurfs
                       (Entscheidung 2, Festlegungen C und G)
    web/layout.py      Geruest der Seite, Kopfzeile, Reiter und die Pfade der Bildschirme
                       (Entscheidung 4, Korrektur K1)
    web/overview.py    Bildschirm 1 "Uebersicht" (Entscheidungen 3 und 5 bis 8)
    web/candidates.py  Bildschirm 2 "Kandidatenliste" mit der Sortierung (14c2)
    web/detail.py      Bildschirm 3 "Kandidaten-Detail" (14c2)

Seit 14d2 weiss es auch nicht mehr, wie ein Scan gehalten wird: der veraenderliche Zustand
(laeuft einer, was kam beim letzten heraus) sitzt in `tradeup.runner`. `webapp.py` fragt ihn
ueber `scan_status(state)` und startet ihn ueber `POST /scan` - mehr nicht. Seit 14d3 bekommt
die Uebersicht diesen Zustand als Ganzes (`overview(status, now)`): sie zeigt nicht nur das
Ergebnis, sondern auch, ob gerade einer laeuft, wie weit er ist und woran der letzte
gescheitert ist. Die beiden anderen Bildschirme zeigen davon nichts und bekommen darum
weiterhin nur `status.view`.

`webapp.py` bleibt die oeffentliche Flaeche: `OVERVIEW_PATH`, `CANDIDATES_PATH`,
`DETAIL_PREFIX`, `detail_path`, `SCAN_PATH`, `STYLESHEET_PATH` und `EMPTY_NOTE` werden von
dort
weitergereicht, damit ein Aufrufer nur eine Adresse kennen muss. Seit 14c2 gehoeren dazu auch
die Adresse der sortierten Liste und ihr Wortschatz: `sort_path`, `SORT_PARAM`, `SORT_KEYS`
und `DEFAULT_SORT`. Sie stehen mit im `__all__`, statt dass der Satz oben eingeschraenkt
wuerde - wer eine Sortierung verlinken will, braucht genau diese vier, und sie aus
`tradeup.web.layout` zu holen hiesse, zwei Module zu kennen, um eine Adresse zu bilden. Die
Namen bleiben dabei in `layout` definiert; `webapp` reicht dieselben Objekte weiter. Genauso
haelt es 14d2 mit dem Halter: `ScanRunner`, `ScanStatus`, `ScanProgress`, `ScanError`, die
vier Zustaende und ihr Wortlaut werden aus `tradeup.runner` weitergereicht, nicht nachgebaut.

Plan-Wortlaut, der die Oberflaeche traegt
=========================================

    1. Eingabe:   C_max   Hoechstpreis je Contract (S, Gesamtkosten inkl. Churn)
                  HR_min  Mindest-Gewinnchance, Default 0.50
                  optional: Ziel-Wear, Rarity-Stufe, nur 10er / nur 5er, StatTrak ja/nein,
                            Bankroll (nur fuer Warnung, siehe Anhang C)
    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - ... C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung,
                    max_repeats, Alter der Preisdaten

Signaturen
==========

    route(path, query, state, method="GET") -> Response: rein fuer `GET`; `POST /scan` startet
    scan_status(state) -> ScanStatus: der eine Ort, der den Scan-Zustand der App bestimmt
    parse_query(query) -> Mapping[str, Sequence[str]]: die Parameter einer Adresse
    parse_target(target) -> tuple[str, Mapping[str, Sequence[str]]]: Pfad und Parameter
    serve(state, host, port) -> None: der duenne `http.server`-Aufsatz
    Response(status, content_type, body, headers): frozen dataclass, `body` ist `bytes`
    AppState(view, stylesheet, now, runner): der injizierte Zustand der App
    OVERVIEW_PATH, CANDIDATES_PATH, DETAIL_PREFIX, detail_path, sort_path, SORT_PARAM,
    SORT_KEYS, DEFAULT_SORT, SCAN_PATH, STYLESHEET_PATH, STYLESHEET_FILE, HTML_CONTENT_TYPE,
    CSS_CONTENT_TYPE, TEXT_CONTENT_TYPE, EMPTY_NOTE, METHOD_POST, SCAN_STARTED_NOTE,
    SCAN_BUSY_NOTE, SCAN_UNAVAILABLE_NOTE, ScanRunner, ScanStatus, ScanProgress, ScanError,
    SCAN_IDLE, SCAN_RUNNING, SCAN_DONE, SCAN_FAILED, SCAN_STATES, SCAN_STATE_TEXT

Entscheidungen des Teamleiters, die hier gelten (14b)
====================================================

1.  Kein Socket in Tests. Transport und Inhalt sind getrennt: `route` ist eine reine Funktion
    und wird ohne Netzwerk geprueft; `serve` wird nicht unit-getestet.
    **Eingeschraenkt durch 14d2 (Entscheidung D9 des Teamleiters):** rein ist `route` ab
    hier fuer alle `GET`-Routen; `POST /scan` hat genau einen Seiteneffekt, den Start eines
    Laufs. Die Einschraenkung ist nur so viel wert wie die Zusicherung, die sie begrenzt -
    dass **keine** `GET`-Route etwas startet oder veraendert, pinnt
    `tests/test_step14d2_scanlauf.py::test_step14d2_no_get_route_starts_or_changes_anything`
    (jede Route der App, auch die mit 404 und 400, an einem Halter, dessen Arbeit und
    dessen Starter beim Ruf einen Fehler werfen wuerden).
2.  Serverseitiges Rendern, Standardbibliothek, kein Framework, kein Build-Schritt. Jede
    Antwort ist UTF-8 als `bytes`. Dass jeder Modellwert durch `html.escape` geht, sichert
    `web/html.py`.
3.  `AppState` haelt die aktuelle `viewmodel.ScanView` (oder `None`), den Pfad zum Stylesheet
    und die Uhr. Der Zustand wird injiziert; seit 14d2 kommt der Halter dazu (`runner`), und
    ohne Halter gilt genau das Verhalten von 14b. Ohne Ergebnis rendert die Uebersicht einen
    leeren Zustand mit Hinweis, keinen Fehler.
4.  Routen: `GET /` -> Uebersicht, `GET /_ds/styles.css` -> die Datei aus
    `design/_ds/styles.css` (Pfad ueber die Repo-Wurzel wie in `params.py`; fehlt sie, dann
    404 mit dem gesuchten Pfad, niemals ein geratener Ersatz), alles andere -> 404. Andere
    Methoden als GET -> 405 (seit 14d2 mit der einen Ausnahme `POST /scan`).

Entscheidungen des Teamleiters, die hier gelten (14c2)
======================================================

1.  `GET /kandidaten` (mit `?sort=<ev|roi|kosten>`) -> Bildschirm 2, `GET /kandidat/<index>`
    -> Bildschirm 3. Ohne `sort` gilt `ev` (Nutzerfluss 5).
2.  Fehlerfaelle, pessimistisch: ein unbekannter `sort`-Wert ist 400 mit dem abgelehnten Wert
    im Rumpf, ein unbekannter Index 404 mit dem gesuchten Pfad. Ohne Scan liefern beide
    Bildschirme die leere Anzeige der Uebersicht (`EMPTY_NOTE`) und keinen Fehler.
B1. Derselbe Parameter zweimal (`?sort=ev&sort=roi`) ist 400: eine mehrdeutige Anfrage wird
    abgewiesen, nicht ausgelegt.
B2. Ein unbekannter Anfrageparameter ist 400 und wird im Rumpf benannt; ein stillschweigend
    ignorierter Parameter versteckt einen Tippfehler.
B3. Angenommen wird genau die Zeichenkette, die `layout.detail_path(index)` erzeugt;
    `/kandidat/01` ist 404 und wird nicht umgedeutet.
B4. Die Uebersicht bleibt lax: sie wertet `query` nicht aus und weist auch nichts ab
    (`test_step14b_query_is_accepted_but_unused_in_this_step` sichert das zu). Dass die
    beiden Bildschirme aus 14c2 strenger sind, ist gewollt und kein Versehen: sie werten
    Parameter aus, die Uebersicht tut es nicht.

Entscheidungen des Teamleiters, die hier gelten (14d2)
======================================================

D8. `POST /scan` startet einen Lauf und antwortet mit 303 auf die Uebersicht - ein Neuladen
    der Seite loest keinen zweiten Scan aus. Ein `GET /scan` gibt es nicht: ein Scan ist
    keine Adresse, die man besuchen kann, also 405. Damit stimmt der `Allow`-Kopf nicht mehr
    global: auf `/scan` ist er `POST`, sonst weiter `GET`.
D9. Siehe Entscheidung 1 oben: `route` ist nur noch fuer die `GET`-Routen rein.
J.  Zwei Ablehnungen, beide sichtbar statt still (Festlegung J des Gate-Tests): ein Start
    waehrend eines Laufs ist 409 mit `SCAN_BUSY_NOTE` - eine Weiterleitung auf eine Seite,
    die ohnehin "laeuft" sagt, verschwiege dem Nutzer, dass sein Klick nichts bewirkt hat.
    Ohne eingerichteten Halter ist es 503 mit `SCAN_UNAVAILABLE_NOTE` - ein 303 wuerde einen
    Scan behaupten, den es nicht gibt.
E.  Was zu sehen ist, sagt `scan_status(state)` und nur sie: mit Halter der Halter, ohne
    Halter `AppState.view`. Beides zu mischen waere der halbe Stand, den D4 verbietet.

Offener Befund aus 14d3 (Hinweis 2 des 14d2-Reviewers)
======================================================

`/kandidaten` und `/kandidat/<index>` zeigen den Fortschritt eines laufenden Scans nicht; sie
brauchen nur `status.view`. Waehrend eines Laufs fragen sie die injizierte Fortschrittsquelle
trotzdem mit, denn `snapshot()` holt sie, und `snapshot()` ist der einzige Leseweg des Halters
(Festlegung C des 14d2-Gates). Beide Auswege sind zu: einen Parameter an `snapshot()` verbietet
`test_step14d2_holder_work_progress_and_starter_have_the_agreed_shape` (die Signatur ist auf
`["self"]` gepinnt, und ein Test wird nicht geaendert, um Code bequemer zu machen), einen
zweiten Leseweg neben `snapshot()` verbietet der Teamleiter ausdruecklich. Ein `ScanStatus`,
dessen `progress` "haben wir nicht gefragt" hiesse, waere ausserdem genau der halbe Stand aus
D4: `None` heisst hier "unbekannt", und zwei Bedeutungen fuer einen Wert sind eine Falle.

Was bleibt, ist darum eingegrenzt statt abgeschafft: die Quelle wird hoechstens einmal je
Anfrage gerufen (jede Anfrage nimmt genau einen Zweig), nur waehrend eines Laufs (D6), und ihr
Fehlschlag kann seit 14d3 keine Seite mehr umwerfen (`runner.snapshot`). Nach D6 ist sie das
Lesen eines `int` - kein Seiteneffekt, keine Anfrage, kein Preis. Die saubere Loesung braucht
eine Entscheidung ueber ein gepinntes Gate und steht darum beim Teamleiter, nicht hier.

Warum das Zerlegen der Anfrage eine eigene reine Funktion ist (Befund F8 des Gate-Reviewers)
===========================================================================================

`serve` bleibt nach Entscheidung 1 ungetestet. Darum darf in `serve` keine Entscheidung mehr
stehen, die eine Zusicherung traegt - sonst steht die Zusicherung an der einen Stelle, die kein
Test anfasst. Anlass ist ein Befund: `serve` rief `parse_qs(parts.query)` ohne
`keep_blank_values=True`, und `parse_qs` wirft ohne dieses Argument jeden Parameter ohne Wert
weg. Ueber den einzigen Weg, den ein Nutzer hat, kam der Fall damit nie bei `route` an:
`/kandidaten?quatsch`, `/kandidaten?quatsch=`, `/kandidaten?sort=` und `/kandidat/1?sort=`
antworteten 200 (bei `?sort=` still mit EV), obwohl B2 dafuer 400 zusagt und `route` den Fall
richtig behandelt - genau der stillschweigend ignorierte Parameter, den B2 verbietet.

`parse_query` und `parse_target` sind darum reine Funktionen des Moduls und im Gate-Test
geprueft, einzeln und als ganze Kette (`route(*parse_target(...), state)`). `parse_query` ist
der einzige Ort, der `parse_qs` ruft; `parse_target` der einzige, der `urlsplit` ruft. `serve`
benutzt nur noch `parse_target` und trifft keine Entscheidung mehr.

Auch das Zerlegen des Pfades traegt eine Zusicherung und gehoert darum heraus: dass er
*nicht* prozentdekodiert wird, ist die Aussage von B3 ("angenommen wird genau die Zeichenkette,
die `detail_path(index)` erzeugt"). `/kandidat/%31` ist damit 404 und nicht Kandidat 1. Eine
Zusicherung, die nur als fehlender `unquote`-Aufruf in `serve` existiert, kann niemand pruefen;
als Rueckgabe von `parse_target` kann sie ein Test festhalten.

Festlegungen dieses Moduls (aus den Entscheidungen abgeleitet)
=============================================================

A.  `route(path: str, query: Mapping[str, Sequence[str]], state: AppState,
    method: str = "GET") -> Response`. Die Anfrageparameter kommen bereits geparst herein
    (aus `parse_query`, also aus `urllib.parse.parse_qs`); die Form steht fest, damit
    14d/14e sie ohne Umbau benutzen koennen.
B.  404, 405, 409 und 503 antworten als `text/plain; charset=utf-8` mit einer Meldung im
    Rumpf; die 405-Antwort traegt den Kopf `Allow` mit der Methode **ihres** Pfades (auf
    `/scan` `POST`, sonst `GET`). Ein 404 wegen fehlendem Stylesheet nennt den gesuchten
    Pfad. Auch die 303 hat einen Rumpf: ein Client, der der Weiterleitung nicht folgt, soll
    nicht vor einer leeren Antwort stehen.
D.  (Teil, der hier steht) `AppState.now` ist die Uhr der Oberflaeche (Vorbelegung
    `datetime.now(UTC)`), im Test gestellt. Sie wird als Funktion an den Bildschirm gereicht;
    was er damit anzeigt, steht in `web/overview.py`.

Zahlen im Modul
===============

Ausser den HTTP-Statuscodes (200, 303, 400, 404, 405, 409, 503 - Protokollwerte aus RFC 9110,
keine Stellschrauben der Rechnung) steht im Modul keine Zahl, die etwas bedeutet. Die beiden
uebrigen Ziffern sind Stellen in einer Liste und keine Werte: `values[1:]` in `_query_error`
fragt, ob nach dem ersten Wert eines Parameters noch einer kommt, und `values[0]` in
`_candidates` nimmt den einen Wert, den es dann noch gibt.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from tradeup import params, viewmodel
from tradeup.runner import (
    SCAN_DONE,
    SCAN_FAILED,
    SCAN_IDLE,
    SCAN_RUNNING,
    SCAN_STATE_TEXT,
    SCAN_STATES,
    ScanError,
    ScanProgress,
    ScanRunner,
    ScanStatus,
)
from tradeup.web.candidates import candidates
from tradeup.web.detail import detail, empty
from tradeup.web.layout import (
    CANDIDATES_PATH,
    DEFAULT_SORT,
    DETAIL_PREFIX,
    EMPTY_NOTE,
    METHOD_POST,
    OVERVIEW_PATH,
    SCAN_PATH,
    SORT_KEYS,
    SORT_PARAM,
    STYLESHEET_PATH,
    detail_index,
    detail_path,
    sort_path,
)
from tradeup.web.overview import overview

__all__ = [
    "ALLOW_HEADER",
    "ALLOW_POST_HEADER",
    "AMBIGUOUS_PARAM_NOTE",
    "CANDIDATES_PATH",
    "CSS_CONTENT_TYPE",
    "DEFAULT_SORT",
    "DETAIL_PREFIX",
    "EMPTY_NOTE",
    "EMPTY_PARAM_NOTE",
    "HTML_CONTENT_TYPE",
    "LOCATION_HEADER",
    "METHOD_GET",
    "METHOD_HEAD",
    "METHOD_NOT_ALLOWED_NOTE",
    "METHOD_POST",
    "NOT_FOUND_NOTE",
    "OVERVIEW_PATH",
    "SCAN_BUSY_NOTE",
    "SCAN_DONE",
    "SCAN_FAILED",
    "SCAN_IDLE",
    "SCAN_PATH",
    "SCAN_RUNNING",
    "SCAN_STARTED_NOTE",
    "SCAN_STATES",
    "SCAN_STATE_TEXT",
    "SCAN_UNAVAILABLE_NOTE",
    "SORT_KEYS",
    "SORT_PARAM",
    "STATUS_BAD_REQUEST",
    "STATUS_CONFLICT",
    "STATUS_METHOD_NOT_ALLOWED",
    "STATUS_NOT_FOUND",
    "STATUS_OK",
    "STATUS_SEE_OTHER",
    "STATUS_UNAVAILABLE",
    "STYLESHEET_FILE",
    "STYLESHEET_MISSING_NOTE",
    "STYLESHEET_PATH",
    "TEXT_CONTENT_TYPE",
    "UNKNOWN_PARAM_NOTE",
    "UNKNOWN_SORT_NOTE",
    "AppState",
    "Response",
    "ScanError",
    "ScanProgress",
    "ScanRunner",
    "ScanStatus",
    "detail_path",
    "parse_query",
    "parse_target",
    "route",
    "scan_status",
    "serve",
    "sort_path",
]

STYLESHEET_FILE = params.PARAMS_PATH.parent / "design" / "_ds" / "styles.css"
"""Die Datei im Repo; die Wurzel kommt aus `params.py`, damit es nur einen Pfadanker gibt."""

HTML_CONTENT_TYPE = "text/html; charset=utf-8"
"""Entscheidung 2: jede Antwort nennt ihre Kodierung."""

CSS_CONTENT_TYPE = "text/css; charset=utf-8"
"""Das Stylesheet geht byteweise unveraendert raus; `charset` nennt die Kodierung der Datei."""

TEXT_CONTENT_TYPE = "text/plain; charset=utf-8"
"""Festlegung B: Fehlermeldungen sind Text, kein halb gerendertes HTML."""

STATUS_OK = 200
"""RFC 9110: die Antwort traegt den angefragten Inhalt (Protokollwert, keine Stellschraube)."""

STATUS_BAD_REQUEST = 400
"""RFC 9110: die Anfrage selbst ist unbeantwortbar - mehrdeutig oder mit unbekanntem Wert."""

STATUS_NOT_FOUND = 404
"""RFC 9110: es gibt unter diesem Pfad nichts - weder Umweg noch geratener Ersatz."""

STATUS_METHOD_NOT_ALLOWED = 405
"""RFC 9110: die Methode ist hier nicht vorgesehen; `Allow` nennt die, die es ist."""

STATUS_SEE_OTHER = 303
"""RFC 9110: die Antwort auf den Start steht woanders - und wird mit `GET` geholt (D8).

Darum 303 und nicht 307: ein Neuladen der Uebersicht soll den Scan nicht noch einmal
ausloesen.
"""

STATUS_CONFLICT = 409
"""RFC 9110: der Zustand der App vertraegt die Anfrage nicht - es laeuft schon ein Scan (D3).

Eine Weiterleitung waere hier still: die Uebersicht sagt ohnehin "laeuft", und der Nutzer
erfuehre nicht, dass **sein** Klick nichts ausgeloest hat.
"""

STATUS_UNAVAILABLE = 503
"""RFC 9110: diesen Dienst kann diese App gerade nicht - es ist kein Halter eingerichtet.

Ein stilles 303 wuerde einen Scan behaupten, den es nicht gibt (CLAUDE.md: pessimistisch bei
Unsicherheit).
"""

METHOD_GET = "GET"
"""Die Methode jedes Bildschirms; sie liest nur und loest nichts aus (Entscheidung D9).

`METHOD_POST` - die Methode des einen Seiteneffekts (D8) - steht seit 14d3 in
`web.layout` und wird von hier weitergereicht: das Start-Formular der Uebersicht traegt sie
als `method`, und eine Angabe, die Seite und Routing teilen, gehoert an einen Ort (dorthin,
wo auch `SCAN_PATH` steht; `webapp` baut auf `web`, nicht umgekehrt).
"""

METHOD_HEAD = "HEAD"
"""RFC 9110: dieselbe Antwort wie `GET`, nur ohne Rumpf - das entscheidet der Transport."""

ALLOW_HEADER = ("Allow", METHOD_GET)
"""Festlegung B: die 405-Antwort nennt die erlaubte Methode - auf jedem Bildschirm `GET`."""

ALLOW_POST_HEADER = ("Allow", METHOD_POST)
"""Derselbe Kopf fuer `/scan`: dort ist `POST` die erlaubte Methode und `GET` der Fehler."""

LOCATION_HEADER = "Location"
"""RFC 9110: wohin die Weiterleitung nach dem Start zeigt (auf die Uebersicht)."""

_DO_PREFIX = "do_"
"""Unter diesem Namen sucht `BaseHTTPRequestHandler` die Behandlung einer Methode."""

NOT_FOUND_NOTE = "Nicht gefunden: "
"""Meldung eines 404; der gesuchte Pfad steht dahinter (Festlegung B)."""

STYLESHEET_MISSING_NOTE = "Stylesheet fehlt: "
"""Fehlt `design/_ds/styles.css`, sagt die App genau das - ein leeres CSS waere geraten."""

METHOD_NOT_ALLOWED_NOTE = "Methode nicht erlaubt: "
"""Meldung eines 405; die Methode steht dahinter."""

UNKNOWN_SORT_NOTE = "Unbekannte Sortierung: "
"""Meldung eines 400; der abgelehnte Wert steht dahinter (Entscheidung 2)."""

UNKNOWN_PARAM_NOTE = "Unbekannter Parameter: "
"""Meldung eines 400; der Name steht dahinter - ein ignorierter Parameter versteckt einen
Tippfehler (Entscheidung B2 des Teamleiters)."""

AMBIGUOUS_PARAM_NOTE = "Parameter mehrfach angegeben: "
"""Meldung eines 400; `?sort=ev&sort=roi` wird abgewiesen, nicht ausgelegt (B1)."""

SCAN_STARTED_NOTE = "Scan gestartet."
"""Rumpf der Weiterleitung nach einem Start; ein Client, der ihr nicht folgt, sieht ihn."""

SCAN_BUSY_NOTE = "Es laeuft bereits ein Scan."
"""Meldung des 409: die Ablehnung eines zweiten Starts ist sichtbar, nicht still (D3)."""

SCAN_UNAVAILABLE_NOTE = "Kein Scan eingerichtet."
"""Meldung des 503: ohne Halter kann diese App keinen Scan starten (Festlegung J)."""

EMPTY_PARAM_NOTE = "Parameter ohne Wert: "
"""Meldung eines 400 fuer einen Parameter mit leerer Werteliste (`{"sort": []}`).

`parse_query` erzeugt das nicht - dort hat jeder Name mindestens einen Wert, ein Name ohne
Wert den leeren (`[""]`). Ein Aufrufer, der `route` direkt benutzt, kann es aber bauen; dann
ist die Anfrage unbeantwortbar, und zwar aus einem anderen Grund als eine mehrdeutige. Sie
mit `AMBIGUOUS_PARAM_NOTE` ("mehrfach angegeben") zu beantworten waere eine falsche Auskunft.
"""


# --- Antwort und Zustand (Entscheidungen 1 und 3) -----------------------------------------------

@dataclass(frozen=True)
class Response:
    """Eine fertige HTTP-Antwort: Status, Content-Type, Rumpf als `bytes`, Kopfzeilen."""

    status: int
    content_type: str
    body: bytes
    headers: tuple[tuple[str, str], ...] = ()


def _utc_now() -> datetime:
    """Vorbelegung der Uhr in `AppState` (Festlegung D): `datetime.now(UTC)`."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class AppState:
    """Der injizierte Zustand: Anzeigemodell, Stylesheet, Uhr und seit 14d2 der Halter.

    Ohne Halter (`runner is None`) bleibt alles wie in 14b: `view` ist das Ergebnis, und der
    Knopf "Scan starten" ist aus - es gibt nichts zu starten. Mit Halter sagt allein der
    Halter, was zu sehen ist; `view` wird dann nicht dazugemischt (Festlegung E des
    Gate-Tests). Zwei Quellen fuer dasselbe Ergebnis waeren genau der halbe Stand, den D4
    verbietet.
    """

    view: viewmodel.ScanView | None = None
    stylesheet: Path = STYLESHEET_FILE
    now: Callable[[], datetime] = field(default=_utc_now)
    runner: ScanRunner | None = None


def scan_status(state: AppState) -> ScanStatus:
    """Der eine Ort, der aus dem Zustand der App einen Scan-Zustand macht (Festlegung E).

    Ohne Halter gibt es nichts zu starten und nichts, was laufen koennte: dann ist ein
    vorhandenes Ergebnis "fertig" und ein fehlendes "nichts gelaufen" - genau das Verhalten
    aus 14b, nur benannt.

    Jede `GET`-Route der drei Bildschirme ruft diese Funktion genau einmal; was ein Bildschirm
    davon zeigt, entscheidet er selbst. Dass die beiden Bildschirme aus 14c2 dabei den
    Fortschritt mitfragen, ohne ihn zu zeigen, ist der offene Befund oben.
    """
    if state.runner is None:
        return ScanStatus(
            state=SCAN_DONE if state.view is not None else SCAN_IDLE,
            view=state.view,
            progress=None,
            error=None,
            can_start=False,
        )
    return state.runner.snapshot()


# --- Routing (Entscheidung 4, Festlegungen A und B) ---------------------------------------------

def _plain(status: int, message: str, headers: tuple[tuple[str, str], ...] = ()) -> Response:
    """Eine Textantwort; sie bleibt nie leer, damit niemand ein Ergebnis hineinliest (B)."""
    return Response(
        status=status,
        content_type=TEXT_CONTENT_TYPE,
        body=message.encode("utf-8"),
        headers=headers,
    )


def _stylesheet(state: AppState) -> Response:
    """Das Design-System byteweise unveraendert; fehlt die Datei, sagt die Antwort welche (B).

    `read_bytes`, nicht `read_text(...).encode(...)`: Lesen als Text uebersetzt CRLF still zu
    LF (universal newlines). Da `core.autocrlf=true` gesetzt ist, legt ein frischer Klon
    `design/_ds/styles.css` mit CRLF ab; ausgeliefert wuerde dann nicht die Datei, sondern eine
    Umschrift - im Widerspruch zu design/README.md ("Die App laedt diese Datei unveraendert").
    Byteweise gelesen faellt ausserdem keine Datei aus, die nicht als UTF-8 lesbar ist.
    """
    path = state.stylesheet
    if not path.is_file():
        return _plain(STATUS_NOT_FOUND, f"{STYLESHEET_MISSING_NOTE}{path}")
    return Response(
        status=STATUS_OK,
        content_type=CSS_CONTENT_TYPE,
        body=path.read_bytes(),
    )


def _page(markup: str) -> Response:
    """Eine gerenderte Seite als UTF-8-Bytes (Entscheidung 2)."""
    return Response(status=STATUS_OK, content_type=HTML_CONTENT_TYPE, body=markup.encode("utf-8"))


def _query_error(
    query: Mapping[str, Sequence[str]], allowed: Sequence[str]
) -> Response | None:
    """Ein unbekannter, leerer oder mehrfach genannter Parameter ist ein Fehler (B1, B2).

    Ein stillschweigend ignorierter Parameter versteckt einen Tippfehler, und eine Anfrage,
    die denselben Parameter zweimal nennt, ist mehrdeutig; sie auszulegen ("die erste",
    "die letzte") waere geraten (CLAUDE.md: pessimistisch bei Unsicherheit). Ein Name ohne
    jeden Wert bekommt seine eigene Meldung (`EMPTY_PARAM_NOTE`): er ist nicht mehrdeutig.
    """
    for name, values in query.items():
        if name not in allowed:
            return _plain(STATUS_BAD_REQUEST, f"{UNKNOWN_PARAM_NOTE}{name}")
        if not values:
            return _plain(STATUS_BAD_REQUEST, f"{EMPTY_PARAM_NOTE}{name}")
        if values[1:]:
            return _plain(STATUS_BAD_REQUEST, f"{AMBIGUOUS_PARAM_NOTE}{name}")
    return None


def _candidates(
    query: Mapping[str, Sequence[str]], view: viewmodel.ScanView | None
) -> Response:
    """Bildschirm 2; ohne `sort` gilt EV, ein unbekannter Wert ist 400 (Entscheidung 2)."""
    error = _query_error(query, (SORT_PARAM,))
    if error is not None:
        return error
    values = query.get(SORT_PARAM)
    sort_key = DEFAULT_SORT if values is None else values[0]
    if sort_key not in SORT_KEYS:
        return _plain(STATUS_BAD_REQUEST, f"{UNKNOWN_SORT_NOTE}{sort_key}")
    return _page(candidates(view, sort_key))


def _detail(
    path: str, query: Mapping[str, Sequence[str]], view: viewmodel.ScanView | None
) -> Response:
    """Bildschirm 3; der Schluessel ist `index`, jede andere Schreibweise ist 404 (B3).

    Ohne Scan steht hier die leere Anzeige und kein 404: die Adresse ist in Ordnung, es gibt
    nur noch nichts (Entscheidung 2). Erst ein Scan, in dem dieser `index` fehlt, ist ein 404.
    """
    error = _query_error(query, ())
    if error is not None:
        return error
    index = detail_index(path)
    if index is None:
        return _plain(STATUS_NOT_FOUND, f"{NOT_FOUND_NOTE}{path}")
    if view is None:
        return _page(empty())
    for candidate in view.candidates:
        if candidate.index == index:
            return _page(detail(view, candidate))
    return _plain(STATUS_NOT_FOUND, f"{NOT_FOUND_NOTE}{path}")


def _scan(query: Mapping[str, Sequence[str]], state: AppState) -> Response:
    """Der eine Seiteneffekt der Anwendung: einen Lauf starten (D8, D9, Festlegung J).

    Drei Ausgaenge, alle sichtbar: gestartet (303 auf die Uebersicht - ein Neuladen loest
    keinen zweiten Scan aus), schon einer unterwegs (409 mit `SCAN_BUSY_NOTE`), kein Halter
    eingerichtet (503 mit `SCAN_UNAVAILABLE_NOTE`). Ein Anfrageparameter ist auch hier ein
    Fehler (B2): `/scan?c_max=999` sieht aus wie eine Eingabe und ist keine - die Eingabe
    kommt in 14e.
    """
    error = _query_error(query, ())
    if error is not None:
        return error
    if state.runner is None:
        return _plain(STATUS_UNAVAILABLE, SCAN_UNAVAILABLE_NOTE)
    if not state.runner.start():
        return _plain(STATUS_CONFLICT, SCAN_BUSY_NOTE)
    return _plain(STATUS_SEE_OTHER, SCAN_STARTED_NOTE, ((LOCATION_HEADER, OVERVIEW_PATH),))


def route(
    path: str,
    query: Mapping[str, Sequence[str]],
    state: AppState,
    method: str = METHOD_GET,
) -> Response:
    """Die Antwort auf eine Anfrage; rein bis auf `POST /scan` (Entscheidung 1, D9).

    `query` kommt geparst herein (aus `parse_query`). Die Uebersicht wertet sie
    weiterhin nicht aus und weist auch nichts ab (Entscheidung B4 des Teamleiters; 14b sichert
    das zu); die beiden Bildschirme aus 14c2 nehmen nur die Parameter an, die sie kennen.

    Jede `GET`-Route liest nur: keine von ihnen startet einen Scan oder veraendert den
    Zustand, auch nicht die, die 404 oder 400 antwortet
    (`test_step14d2_no_get_route_starts_or_changes_anything`). Was zu sehen ist, sagt
    `scan_status` - mit Halter der Halter, ohne ihn `AppState.view` (Festlegung E).
    """
    if path == SCAN_PATH:
        if method != METHOD_POST:
            return _plain(
                STATUS_METHOD_NOT_ALLOWED,
                f"{METHOD_NOT_ALLOWED_NOTE}{method}",
                (ALLOW_POST_HEADER,),
            )
        return _scan(query, state)
    if method != METHOD_GET:
        return _plain(
            STATUS_METHOD_NOT_ALLOWED, f"{METHOD_NOT_ALLOWED_NOTE}{method}", (ALLOW_HEADER,)
        )
    if path == OVERVIEW_PATH:
        return _page(overview(scan_status(state), state.now))
    if path == CANDIDATES_PATH:
        return _candidates(query, scan_status(state).view)
    if path.startswith(DETAIL_PREFIX):
        return _detail(path, query, scan_status(state).view)
    if path == STYLESHEET_PATH:
        return _stylesheet(state)
    return _plain(STATUS_NOT_FOUND, f"{NOT_FOUND_NOTE}{path}")


# --- Zerlegen der Anfrage (rein, damit die Zusicherung im Test steht - Befund F8) --------------

def parse_query(query: str) -> Mapping[str, Sequence[str]]:
    """Die Anfrageparameter einer Adresse; der einzige Ort im Modul, der `parse_qs` ruft.

    `keep_blank_values=True` ist hier keine Feinheit, sondern die Zusicherung selbst: ohne das
    Argument wirft `parse_qs` jeden Parameter ohne Wert weg, und `?quatsch`, `?quatsch=` und
    `?sort=` kaemen bei `route` als leere Anfrage an - beantwortet mit 200 statt mit dem 400,
    das B2 zusagt. Ein Name ohne Wert steht darum als `{"name": [""]}` da; `route` weist ihn
    ab (unbekannter Parameter bzw. unbekannte Sortierung), statt ihn stillschweigend zu
    uebergehen.
    """
    return parse_qs(query, keep_blank_values=True)


def parse_target(target: str) -> tuple[str, Mapping[str, Sequence[str]]]:
    """Pfad und Parameter aus dem Anfrageziel (`GET <target> HTTP/1.1`) - fuer `route`.

    Der Pfad geht so weiter, wie er auf der Leitung stand: keine Prozentdekodierung, kein
    abgeschnittener Schraegstrich, kein Kleinschreiben. Das ist B3 ("angenommen wird genau die
    Zeichenkette, die `detail_path(index)` erzeugt"): `/kandidat/%31` ist 404 und nicht
    Kandidat 1. Ein Fragment (`#...`) gehoert nach RFC 3986 dem Client und erreicht den Server
    ohnehin nicht; `urlsplit` liesse es auch nicht in den Pfad.
    """
    parts = urlsplit(target)
    return parts.path, parse_query(parts.query)


# --- Transport (Entscheidung 1: duenn und ungetestet) -------------------------------------------

def serve(state: AppState, host: str, port: int) -> None:
    """Der `http.server`-Aufsatz um `route`: nimmt entgegen, gibt weiter, schreibt zurueck.

    Jede Methode geht durch `route`. `BaseHTTPRequestHandler` sucht die Behandlung als
    `do_<COMMAND>` und antwortet, wenn es sie nicht findet, selbst mit 501 und ohne `Allow`;
    das in `route` zugesagte 405 mit `Allow: GET` erreichte dann nie einen Client. Statt einer
    Liste `do_POST`, `do_PUT`, `do_DELETE` - die jede weitere Methode (`PATCH`, `TRACE`, was
    ein Client sonst schickt) wieder auf 501 fallen liesse - liefert `__getattr__` fuer jedes
    `do_*` denselben Antwortpfad. `handle_one_request` bleibt dafuer unangetastet: das Zerlegen
    der Anfragezeile ist Sache der Standardbibliothek, nicht dieses Moduls. Das Ziel zerlegt
    `parse_target`; hier faellt keine Entscheidung mehr, denn diese Funktion ist nach
    Entscheidung 1 die einzige ungetestete Stelle des Moduls (Befund F8).

    `HEAD` wird als `GET` geroutet und nur um den Rumpf gekuerzt (RFC 9110: gleicher Status,
    gleiche Kopfzeilen, kein Inhalt) - `route` selbst kennt weiterhin nur `GET` und "alles
    andere ist 405".
    """

    class _Handler(BaseHTTPRequestHandler):
        """Ein Handler ohne eigene Logik; jede Entscheidung faellt in `route`."""

        def _answer(self, method: str) -> None:
            path, query = parse_target(self.path)
            head = method == METHOD_HEAD
            response = route(path, query, state, METHOD_GET if head else method)
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            for name, value in response.headers:
                self.send_header(name, value)
            self.end_headers()
            if not head:
                self.wfile.write(response.body)

        def do_GET(self) -> None:
            """`GET` ist die Methode aus 14b; alle anderen kommen ueber `__getattr__`."""
            self._answer(METHOD_GET)

        def __getattr__(self, name: str) -> Callable[[], None]:
            """Jede andere Methode auf denselben Antwortpfad - damit das 405 aus `route` ankommt."""
            if not name.startswith(_DO_PREFIX):
                raise AttributeError(name)
            return partial(self._answer, name[len(_DO_PREFIX):])

        def log_message(self, fmt: str, *args: object) -> None:
            """Kein Protokoll auf die Konsole; die App gibt nichts aus (CLAUDE.md)."""

    HTTPServer((host, port), _Handler).serve_forever()
