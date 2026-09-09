"""Schritt 14b/14c1 - `webapp.py`: Transport und Routing der Weboberflaeche.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4, Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeilen 14b (Geruest) und 14c1 (Umbau) und der Entwurf
`design/Tradeup Scanner.dc.html` mit `design/README.md`.

Was hier steht und was nicht (Schnitt aus 14c1)
===============================================

Dieses Modul ist die Aussenseite der App: es nimmt eine Anfrage entgegen, entscheidet, was sie
beantwortet, und schreibt Bytes zurueck. Wie eine Seite aussieht, weiss es nicht mehr - das
steht seit 14c1 im Paket `tradeup.web`:

    web/html.py      HTML-Bausteine, Escaping, die Inline-Stile des Entwurfs (Entscheidung 2,
                     Festlegungen C und G)
    web/layout.py    Geruest der Seite, Kopfzeile, Reiter und die Pfade der Bildschirme
                     (Entscheidung 4, Korrektur K1)
    web/overview.py  Bildschirm 1 "Uebersicht" (Entscheidungen 3 und 5 bis 8, Festlegungen D
                     bis F)

`webapp.py` bleibt die oeffentliche Flaeche: `OVERVIEW_PATH`, `STYLESHEET_PATH` und
`EMPTY_NOTE` werden von dort weitergereicht, damit ein Aufrufer nur eine Adresse kennen muss.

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

    route(path, query, state, method="GET") -> Response: rein, ohne Seiteneffekt
    serve(state, host, port) -> None: der duenne `http.server`-Aufsatz
    Response(status, content_type, body, headers): frozen dataclass, `body` ist `bytes`
    AppState(view, stylesheet, now): der injizierte Zustand der App
    OVERVIEW_PATH, STYLESHEET_PATH, STYLESHEET_FILE, HTML_CONTENT_TYPE, CSS_CONTENT_TYPE,
    TEXT_CONTENT_TYPE, EMPTY_NOTE

Entscheidungen des Teamleiters, die hier gelten (14b)
====================================================

1.  Kein Socket in Tests. Transport und Inhalt sind getrennt: `route` ist eine reine Funktion
    und wird ohne Netzwerk geprueft; `serve` wird nicht unit-getestet.
2.  Serverseitiges Rendern, Standardbibliothek, kein Framework, kein Build-Schritt. Jede
    Antwort ist UTF-8 als `bytes`. Dass jeder Modellwert durch `html.escape` geht, sichert
    `web/html.py`.
3.  `AppState` haelt die aktuelle `viewmodel.ScanView` (oder `None`), den Pfad zum Stylesheet
    und die Uhr. Der Zustand wird injiziert; das Ausloesen eines Scans kommt in 14d. Ohne
    Ergebnis rendert die Uebersicht einen leeren Zustand mit Hinweis, keinen Fehler.
4.  Routen: `GET /` -> Uebersicht, `GET /_ds/styles.css` -> die Datei aus
    `design/_ds/styles.css` (Pfad ueber die Repo-Wurzel wie in `params.py`; fehlt sie, dann
    404 mit dem gesuchten Pfad, niemals ein geratener Ersatz), alles andere -> 404. Andere
    Methoden als GET -> 405.

Festlegungen dieses Moduls (aus den Entscheidungen abgeleitet)
=============================================================

A.  `route(path: str, query: Mapping[str, Sequence[str]], state: AppState,
    method: str = "GET") -> Response`. Die Anfrageparameter kommen bereits geparst herein
    (wie aus `urllib.parse.parse_qs`); heute wertet sie niemand aus, aber die Form steht
    fest, damit 14d/14e sie ohne Umbau benutzen koennen.
B.  404 und 405 antworten als `text/plain; charset=utf-8` mit einer Meldung im Rumpf; die
    405-Antwort traegt den Kopf `Allow: GET`. Ein 404 wegen fehlendem Stylesheet nennt den
    gesuchten Pfad.
D.  (Teil, der hier steht) `AppState.now` ist die Uhr der Oberflaeche (Vorbelegung
    `datetime.now(UTC)`), im Test gestellt. Sie wird als Funktion an den Bildschirm gereicht;
    was er damit anzeigt, steht in `web/overview.py`.

Zahlen im Modul
===============

Ausser den HTTP-Statuscodes (200, 404, 405 - Protokollwerte aus RFC 9110, keine
Stellschrauben der Rechnung) steht im Modul keine Zahl.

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
from tradeup.web.layout import OVERVIEW_PATH, STYLESHEET_PATH
from tradeup.web.overview import EMPTY_NOTE, overview

__all__ = [
    "ALLOW_HEADER",
    "CSS_CONTENT_TYPE",
    "EMPTY_NOTE",
    "HTML_CONTENT_TYPE",
    "OVERVIEW_PATH",
    "STYLESHEET_FILE",
    "STYLESHEET_PATH",
    "TEXT_CONTENT_TYPE",
    "AppState",
    "Response",
    "route",
    "serve",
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

STATUS_NOT_FOUND = 404
"""RFC 9110: es gibt unter diesem Pfad nichts - weder Umweg noch geratener Ersatz."""

STATUS_METHOD_NOT_ALLOWED = 405
"""RFC 9110: die Methode ist hier nicht vorgesehen; `Allow` nennt die, die es ist."""

METHOD_GET = "GET"
"""Die einzige Methode bis 14d; die Seitenleiste schickt noch nichts ab (Entscheidung 5)."""

METHOD_HEAD = "HEAD"
"""RFC 9110: dieselbe Antwort wie `GET`, nur ohne Rumpf - das entscheidet der Transport."""

ALLOW_HEADER = ("Allow", METHOD_GET)
"""Festlegung B: die 405-Antwort nennt die erlaubte Methode."""

_DO_PREFIX = "do_"
"""Unter diesem Namen sucht `BaseHTTPRequestHandler` die Behandlung einer Methode."""

NOT_FOUND_NOTE = "Nicht gefunden: "
"""Meldung eines 404; der gesuchte Pfad steht dahinter (Festlegung B)."""

STYLESHEET_MISSING_NOTE = "Stylesheet fehlt: "
"""Fehlt `design/_ds/styles.css`, sagt die App genau das - ein leeres CSS waere geraten."""

METHOD_NOT_ALLOWED_NOTE = "Methode nicht erlaubt: "
"""Meldung eines 405; die Methode steht dahinter."""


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
    """Der injizierte Zustand: das Anzeigemodell, das Stylesheet und die Uhr (Festlegung D)."""

    view: viewmodel.ScanView | None = None
    stylesheet: Path = STYLESHEET_FILE
    now: Callable[[], datetime] = field(default=_utc_now)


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


def route(
    path: str,
    query: Mapping[str, Sequence[str]],
    state: AppState,
    method: str = METHOD_GET,
) -> Response:
    """Die Antwort auf eine Anfrage - rein, ohne Seiteneffekt (Entscheidung 1, Festlegung A).

    `query` kommt geparst herein (wie aus `urllib.parse.parse_qs`); heute wertet sie noch
    niemand aus - die Form steht fest, damit 14d/14e sie ohne Umbau benutzen koennen.
    """
    del query
    if method != METHOD_GET:
        return _plain(
            STATUS_METHOD_NOT_ALLOWED, f"{METHOD_NOT_ALLOWED_NOTE}{method}", (ALLOW_HEADER,)
        )
    if path == OVERVIEW_PATH:
        return Response(
            status=STATUS_OK,
            content_type=HTML_CONTENT_TYPE,
            body=overview(state.view, state.now).encode("utf-8"),
        )
    if path == STYLESHEET_PATH:
        return _stylesheet(state)
    return _plain(STATUS_NOT_FOUND, f"{NOT_FOUND_NOTE}{path}")


# --- Transport (Entscheidung 1: duenn und ungetestet) -------------------------------------------

def serve(state: AppState, host: str, port: int) -> None:
    """Der `http.server`-Aufsatz um `route`: nimmt entgegen, gibt weiter, schreibt zurueck.

    Jede Methode geht durch `route`. `BaseHTTPRequestHandler` sucht die Behandlung als
    `do_<COMMAND>` und antwortet, wenn es sie nicht findet, selbst mit 501 und ohne `Allow`;
    das in `route` zugesagte 405 mit `Allow: GET` erreichte dann nie einen Client. Statt einer
    Liste `do_POST`, `do_PUT`, `do_DELETE` - die jede weitere Methode (`PATCH`, `TRACE`, was
    ein Client sonst schickt) wieder auf 501 fallen liesse - liefert `__getattr__` fuer jedes
    `do_*` denselben Antwortpfad. `handle_one_request` bleibt dafuer unangetastet: das Zerlegen
    der Anfragezeile ist Sache der Standardbibliothek, nicht dieses Moduls.

    `HEAD` wird als `GET` geroutet und nur um den Rumpf gekuerzt (RFC 9110: gleicher Status,
    gleiche Kopfzeilen, kein Inhalt) - `route` selbst kennt weiterhin nur `GET` und "alles
    andere ist 405".
    """

    class _Handler(BaseHTTPRequestHandler):
        """Ein Handler ohne eigene Logik; jede Entscheidung faellt in `route`."""

        def _answer(self, method: str) -> None:
            parts = urlsplit(self.path)
            head = method == METHOD_HEAD
            response = route(
                parts.path, parse_qs(parts.query), state, METHOD_GET if head else method
            )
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
