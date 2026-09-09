"""Schritt 14b - `webapp.py`: Routing als reine Funktion, `_ds/styles.css`, Bildschirm Uebersicht.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4, Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeile 14b und der Entwurf `design/Tradeup Scanner.dc.html` (Bildschirm 1,
"Uebersicht") mit `design/README.md`.

Plan-Wortlaut, der hier umgesetzt wird
======================================

    1. Eingabe:   C_max   Hoechstpreis je Contract (S, Gesamtkosten inkl. Churn)
                  HR_min  Mindest-Gewinnchance, Default 0.50
                  optional: Ziel-Wear, Rarity-Stufe, nur 10er / nur 5er, StatTrak ja/nein,
                            Bankroll (nur fuer Warnung, siehe Anhang C)
    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - ... C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung,
                    max_repeats, Alter der Preisdaten

3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

Anhang C: "Warnung in der App: `C_max > position_size x Bankroll` -> Hinweis, keine Sperre."

Signaturen
==========

    route(path, query, state, method="GET") -> Response: rein, ohne Seiteneffekt
    serve(state, host, port) -> None: der duenne `http.server`-Aufsatz
    Response(status, content_type, body, headers): frozen dataclass, `body` ist `bytes`
    AppState(view, stylesheet, now): der injizierte Zustand der App
    OVERVIEW_PATH, STYLESHEET_PATH, STYLESHEET_FILE, HTML_CONTENT_TYPE, CSS_CONTENT_TYPE,
    TEXT_CONTENT_TYPE, EMPTY_NOTE

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14b)
============================================================

1.  Kein Socket in Tests. Transport und Inhalt sind getrennt: `route` ist eine reine Funktion
    und wird ohne Netzwerk geprueft; `serve` wird nicht unit-getestet.
2.  Serverseitiges Rendern, Standardbibliothek, kein Framework, kein Build-Schritt. Jeder Wert
    aus dem Modell geht durch `html.escape` - auch in Attributen (Skin-Namen tragen `|`, `*`
    und koennen `&`, `<`, `"` enthalten). Jede Antwort ist UTF-8 als `bytes`.
3.  `AppState` haelt die aktuelle `viewmodel.ScanView` (oder `None`) und den Pfad zum
    Stylesheet. Der Zustand wird injiziert; das Ausloesen eines Scans kommt in 14d. Ohne
    Ergebnis rendert die Uebersicht einen leeren Zustand mit Hinweis, keinen Fehler.
4.  Routen in 14b: `GET /` -> Uebersicht, `GET /_ds/styles.css` -> die Datei aus
    `design/_ds/styles.css` (Pfad ueber die Repo-Wurzel wie in `params.py`; fehlt sie, dann
    404 mit dem gesuchten Pfad, niemals ein geratener Ersatz), alles andere -> 404. Andere
    Methoden als GET -> 405.
5.  Inhalt nach dem Entwurf: Kopfzeile, Statuszeile (Anfragen je Scan, Budget, Letzter Scan,
    Universum), "§1 - Bester Kandidat", "§2 - Kandidaten" als Tabelle, "§4 - Nicht gescannt
    (3.4)" und die Seitenleiste "Auftrag"/"Filter". Die Seitenleiste ist ein Formular, das
    noch nichts abschickt; der Knopf ist abgeschaltet.
6.  Nicht in 14b: "§3" (14e), Kandidatenliste und Detail (14c), Scan-Ausloesung und
    Fortschritt (14d), Preisverlauf und Params-Bildschirm (14f). Keine Platzhalter fuer
    Dinge, deren Form noch nicht feststeht.
7.  Die Bankroll-Warnung (Anhang C) wird angezeigt, wenn das Modell sie traegt. Die Schwelle
    rechnet die Weboberflaeche nicht. `ScanView` traegt heute weder Bankroll noch Warnung -
    darum steht in der Seitenleiste der Geviertstrich und es erscheint keine Warnung.
8.  Kein `float`, nirgends, und keine eigene Zahlenformatierung: alle Anzeigewerte kommen
    fertig aus `viewmodel` (`*_text`).

Festlegungen dieses Moduls (aus den Entscheidungen abgeleitet)
=============================================================

A.  `route(path: str, query: Mapping[str, Sequence[str]], state: AppState,
    method: str = "GET") -> Response`. Die Anfrageparameter kommen bereits geparst herein
    (wie aus `urllib.parse.parse_qs`); in 14b wertet sie niemand aus, aber die Form steht
    fest, damit 14d/14e sie ohne Umbau benutzen koennen.
B.  404 und 405 antworten als `text/plain; charset=utf-8` mit einer Meldung im Rumpf; die
    405-Antwort traegt den Kopf `Allow: GET`. Ein 404 wegen fehlendem Stylesheet nennt den
    gesuchten Pfad.
C.  Der aktive/inaktive Zustand eines Schalters steht als `data-active="true"|"false"` am
    Element. Die Auswahlliste der Wear-Stufen kommt aus `wear.ORDER` (das seinerseits
    `params.yaml` liest); welche davon aktiv sind, sagt allein das Modell
    (`view.target_wears`). Die Collections des Universums sind kein Schalter - das Modell
    kennt keine Auswahl, nur die gescannte Menge (3.4); sie stehen darum ohne `data-active`.
D.  (korrigiert vom Teamleiter) "Letzter Scan" zeigt das Alter des Scans in ganzen Minuten,
    wie im Entwurf ("3 min"), mit dem genauen Zeitpunkt
    (`generated_at.isoformat(timespec="minutes")`) als `title`. Das Alter haengt vom
    Zeitpunkt des Aufrufs ab, nicht vom Scan: es gehoert damit in die Weboberflaeche und
    nicht ins Modell. `AppState.now` ist die Uhr (Vorbelegung: `datetime.now(UTC)`), im Test
    gestellt. `viewmodel.py` bleibt dafuer unberuehrt. Laeuft die Uhr hinter den Scan
    zurueck, zeigt die Zeile das negative Alter, wie es ist - eine auf 0 geschobene Anzeige
    wuerde eine kaputte Uhr verstecken.
E.  Traegt das Modell einen Wert der Seitenleiste nicht (ROI_min, StatTrak, Bankroll), steht
    dort `viewmodel.EM_DASH` - nie eine 0 (CLAUDE.md: eine 0 waere eine Aussage). Aus
    demselben Grund steht am besten Kandidaten `C_in` statt der Zeile "C_in + churn" des
    Entwurfs: `churn_cost` waere im Szenario "0,00 €" und damit eine Aussage ueber Kosten,
    die die Uebersicht nicht trifft; die Churn-Kosten stehen im Detail (14c).
F.  Ohne Scan (`state.view is None`) erscheint `EMPTY_NOTE` und weder Statuszeile noch
    Kandidat noch Zahlen - auch keine Seitenleiste, denn ohne Scan gibt es keinen Auftrag,
    den sie zeigen koennte. Ein Scan ohne Kandidaten zeigt Statuszeile, Seitenleiste und
    "§4", aber ebenfalls den Hinweis statt eines besten Kandidaten.
G.  Das Markup folgt dem Entwurf in Ueberschriften, Reihenfolge und Spalten und benutzt die
    Klassen und Farbtoken aus `design/_ds/styles.css` (`.nav`, `.card`, `.tag`, `.table`,
    `.btn`, `--color-divider`, `--color-accent`). Wo der Entwurf Inline-Stile benutzt,
    stehen sie hier als benannte Konstanten. Der Entwurf verwendet `var(--color-line)`;
    dieses Token gibt es im Design-System nicht (es kam aus dem Prototyp-Kopf), hier steht
    dafuer `var(--color-divider)`.

Korrekturen des Teamleiters an den Testfestlegungen
===================================================

K1. Reiter, die ins Leere fuehren. Ein committeter Zustand, in dem ein Reiter 404 liefert,
    ist ein Fehler. "Kandidaten" und "Params" stehen in 14b ohne `href` als inaktive
    Elemente (`aria-disabled="true"`); "Uebersicht" ist der aktive Reiter
    (`aria-current="page"`). 14c und 14f machen daraus Links.
K2. "Letzter Scan": siehe Festlegung D.

Was der Entwurf verlangt und das Modell (`viewmodel.ScanView`) heute nicht liefert
=================================================================================

Nichts davon wird hier gerechnet oder geraten; wo der Entwurf einen Wert zeigt, steht der
Geviertstrich, sonst fehlt das Bedienelement:

*   `roiMinText` (Seitenleiste "ROI_min", "min ..." am ROI des besten Kandidaten) -> 14e.
*   `statTrakState` ("StatTrak ja/nein" aus Nutzerfluss 1) -> 14e.
*   `bankrollEuro` und `bankrollWarning` (Anhang C) -> 14e.
*   Der Nenner des Anfragebudgets ("184 / 600"); das Modell traegt nur `requests_used` -> 14d.
*   Die Statuskachel "Budget aufgebraucht" bleibt in 14b unveraendert; 14d ueberarbeitet
    sie zusammen mit dem Nenner des Anfragebudgets -> 14d.
*   `collectionOptions` mit Klartextnamen ("The Dust 2 Collection"); angezeigt wird die Id,
    kein geratener Name -> 14e.
*   `sortOptions` (EV/ROI/Kosten) -> 14c.
*   `rejected`/"§3 - Von Filter 4 verworfen" -> 14e.

Offene Punkte am Modul selbst
=============================

*   Aufteilung in HTML-Bausteine / Seitenteile / Routing (Vorschlag des Reviewers zu 14b).
    Sie steht am Anfang von 14c, wo die naechsten Bildschirme dazukommen - nicht hier, damit
    Umbau und neue Ansichten nicht in einem Schritt zusammenfallen.

Zahlen im Modul
===============

Ausser den HTTP-Statuscodes (200, 404, 405 - Protokollwerte aus RFC 9110, keine
Stellschrauben der Rechnung) und der strukturellen 1 in `timedelta(minutes=1)` (eine Minute
als Einheit des Alters, wie in `viewmodel`) steht im Modul keine Zahl. Die Laengen- und
Abstandsangaben der Inline-Stile sind der Text des Entwurfs (`design/Tradeup Scanner.dc.html`),
keine Rechenwerte; wo sie bewusst davon abweichen, steht die Abweichung am jeweiligen Wert
(siehe `_STYLE_BIG`).

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import html
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from tradeup import params, viewmodel, wear

OVERVIEW_PATH = "/"
"""Bildschirm 1 des Entwurfs (Entscheidung 4)."""

STYLESHEET_PATH = "/_ds/styles.css"
"""Das Design-System wird unter demselben Pfad ausgeliefert, unter dem der Entwurf es sucht."""

STYLESHEET_FILE = params.PARAMS_PATH.parent / "design" / "_ds" / "styles.css"
"""Die Datei im Repo; die Wurzel kommt aus `params.py`, damit es nur einen Pfadanker gibt."""

HTML_CONTENT_TYPE = "text/html; charset=utf-8"
"""Entscheidung 2: jede Antwort nennt ihre Kodierung."""

CSS_CONTENT_TYPE = "text/css; charset=utf-8"
"""Das Stylesheet geht byteweise unveraendert raus; `charset` nennt die Kodierung der Datei."""

TEXT_CONTENT_TYPE = "text/plain; charset=utf-8"
"""Festlegung B: Fehlermeldungen sind Text, kein halb gerendertes HTML."""

EMPTY_NOTE = (
    "Noch kein Kandidat. Die Uebersicht zeigt nur, was ein Scan geliefert hat - "
    "geschaetzt wird nichts."
)
"""Festlegung F: der leere Zustand sagt, dass er leer ist; er ist kein Fehler."""

STATUS_OK = 200
"""RFC 9110: die Antwort traegt den angefragten Inhalt (Protokollwert, keine Stellschraube)."""

STATUS_NOT_FOUND = 404
"""RFC 9110: es gibt unter diesem Pfad nichts - weder Umweg noch geratener Ersatz."""

STATUS_METHOD_NOT_ALLOWED = 405
"""RFC 9110: die Methode ist hier nicht vorgesehen; `Allow` nennt die, die es ist."""

METHOD_GET = "GET"
"""Die einzige Methode in 14b; die Seitenleiste schickt noch nichts ab (Entscheidung 5)."""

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

_MINUTE = timedelta(minutes=1)
"""Einheit des Scan-Alters (Festlegung D); dieselbe Einheit wie im Alter der Preisdaten."""

_AGE_SUFFIX = "min"
"""Der Entwurf schreibt das Alter des Scans als "3 min" (Festlegung D)."""

_ON = "an"
"""Anzeige eines eingeschalteten Schalters (Entwurf, `goldState`)."""

_OFF = "aus"
"""Anzeige eines ausgeschalteten Schalters (Entwurf, `goldState`)."""

_TRUE = "true"
"""Wert von `data-active` fuer einen aktiven Schalter (Festlegung C)."""

_FALSE = "false"
"""Wert von `data-active` fuer einen inaktiven Schalter (Festlegung C)."""

_BRAND = "CS2 Trade-up Scanner"
"""Marke der Kopfzeile (Entwurf)."""

_VERSION = "Plan v7.1"
"""Der Plan, den diese App umsetzt (Entwurf)."""

_TAB_OVERVIEW = "Übersicht"
"""Reiter 1: dieser Bildschirm (Korrektur K1: der einzige verlinkte Reiter in 14b)."""

_TAB_CANDIDATES = "Kandidaten"
"""Reiter 2: Bildschirm 2, Schritt 14c - in 14b ohne Ziel (Korrektur K1)."""

_TAB_PARAMS = "Params"
"""Reiter 3: Bildschirm 4, Schritt 14f - in 14b ohne Ziel (Korrektur K1)."""

_STYLE_MAIN = (
    "max-width:1240px;margin:0 auto;padding:var(--space-6);"
    "display:flex;flex-direction:column;gap:var(--space-4)"
)
_STYLE_ROW = "display:flex;flex-wrap:wrap;gap:var(--space-3)"
_STYLE_CELL = "flex:1 1 170px;min-width:0"
_STYLE_COLUMNS = "display:flex;flex-wrap:wrap;gap:var(--space-4);align-items:flex-start"
_STYLE_WIDE = "flex:7 1 460px;min-width:0;display:flex;flex-direction:column;gap:var(--space-4)"
_STYLE_NARROW = "flex:2 1 300px;min-width:0"
_STYLE_HEAD = (
    "display:flex;flex-wrap:wrap;gap:var(--space-3);"
    "justify-content:space-between;align-items:baseline"
)
_STYLE_TAGS = "display:flex;flex-wrap:wrap;gap:var(--space-2)"
_STYLE_ENTRY = "padding:var(--space-2) 0;border-bottom:1px solid var(--color-divider)"
_STYLE_NAV = "display:flex;flex-wrap:wrap;gap:var(--space-3);align-items:baseline"
_STYLE_HERO = "background:var(--color-accent);color:var(--color-bg);padding:var(--space-4)"
_STYLE_BIG = (
    "font-family:var(--font-heading);font-weight:800;font-size:78px;"
    "letter-spacing:-.05em;line-height:.86"
)
"""Die grosse ROI-Zahl; Groesse, Laufweite und Zeilenhoehe wie im Entwurf (`top.roiShort`).

Abweichung, bewusst: der Entwurf erbt an dieser Stelle die Schrift des Rumpfes; hier steht das
Token `var(--font-heading)` des Design-Systems, damit die Zahl dieselbe Schrift traegt wie die
Ueberschriften (`design/_ds/styles.css`, `h1, h2, h3, h4`).
"""
_STYLE_RIGHT = "text-align:right"


def _params_wears() -> tuple[str, ...]:
    """Die Wear-Stufen der Auswahlliste (Festlegung C); `wear.ORDER` liest `params.yaml`."""
    return tuple(wear.ORDER)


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


# --- HTML: jeder Modellwert geht durch `html.escape` (Entscheidung 2) ---------------------------

def _attributes(attrs: Sequence[tuple[str, str | None]]) -> str:
    """Attribute mit escapten Werten; ein `None` laesst das Attribut ganz weg."""
    return "".join(
        f' {name}="{html.escape(str(value))}"' for name, value in attrs if value is not None
    )


def _element(tag: str, content: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein Element mit bereits fertigem (escaptem) Inhalt."""
    return f"<{tag}{_attributes(attrs)}>{content}</{tag}>"


def _void(tag: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein leeres Element (`meta`, `link`) - ohne Inhalt und ohne schliessendes Tag."""
    return f"<{tag}{_attributes(attrs)}>"


def _text(tag: str, value: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein Element mit Text aus dem Modell - der einzige Weg, Werte in die Seite zu setzen."""
    return _element(tag, html.escape(str(value)), attrs)


def _kicker(label: str) -> str:
    """Die kleine Ueberschrift des Entwurfs (`.card-kicker` aus dem Design-System)."""
    return _text("div", label, (("class", "card-kicker"),))


def _muted(value: str) -> str:
    """Nebentext (`.text-muted`) - im Entwurf die graue Zeile unter einem Wert."""
    return _text("div", value, (("class", "text-muted"),))


def _tag_chip(label: str, active: bool | None) -> str:
    """Ein Schalter der Seitenleiste; `active is None` heisst: das Modell sagt nichts dazu."""
    style = "tag tag-accent" if active else "tag tag-neutral"
    state = None if active is None else (_TRUE if active else _FALSE)
    return _text("span", label, (("class", style), ("data-active", state)))


def _pair(label: str, value: str) -> str:
    """Eine Zeile "Bezeichnung - Wert" der Seitenleiste (Entwurf: Filter-Bloecke)."""
    return _element(
        "div",
        _text("span", label, (("class", "card-kicker"),))
        + _text("span", value, (("class", "card-title"),)),
        (("style", _STYLE_HEAD), ("class", "field")),
    )


def _status_cell(label: str, value: str, title: str | None = None) -> str:
    """Eine Kachel der Statuszeile (Entwurf: `statusCells`)."""
    return _element(
        "div",
        _kicker(label) + _text("div", value, (("class", "card-title"), ("title", title))),
        (("class", "card elev-sm"), ("style", _STYLE_CELL)),
    )


def _metric(label: str, value: str, note: str) -> str:
    """Eine Kennzahl-Kachel des besten Kandidaten (Entwurf: `top.cells`)."""
    return _element(
        "div",
        _kicker(label) + _text("div", value, (("class", "card-title"),)) + _muted(note),
        (("style", _STYLE_CELL),),
    )


def _entry(name: str, reason: str) -> str:
    """Eine Zeile aus "§4 - Nicht gescannt" (Entwurf: `skipped`)."""
    return _element("div", _text("div", name) + _muted(reason), (("style", _STYLE_ENTRY),))


# --- Kopfzeile (Entwurf: `header`, Korrektur K1) ------------------------------------------------

def _tabs() -> str:
    """Drei Reiter; in 14b fuehrt nur "Uebersicht" irgendwohin (Korrektur K1)."""
    active = _text(
        "a", _TAB_OVERVIEW, (("href", OVERVIEW_PATH), ("aria-current", "page"))
    )
    waiting = "".join(
        _text("span", label, (("aria-disabled", _TRUE), ("class", "text-muted")))
        for label in (_TAB_CANDIDATES, _TAB_PARAMS)
    )
    return _element("nav", active + waiting, (("style", _STYLE_NAV),))


def _header() -> str:
    """Marke, Planstand und die Reiter - `.nav` aus dem Design-System."""
    return _element(
        "header",
        _text("span", _BRAND, (("class", "nav-brand"),))
        + _text("span", _VERSION, (("class", "tag tag-neutral"),))
        + _tabs(),
        (("class", "nav"),),
    )


# --- Statuszeile (Entwurf: `statusCells`, Festlegung D) -----------------------------------------

def _scan_age_text(view: viewmodel.ScanView, now: datetime) -> str:
    """Alter des Scans in ganzen Minuten zum Zeitpunkt des Aufrufs (Festlegung D)."""
    return f"{(now - view.generated_at) // _MINUTE} {_AGE_SUFFIX}"


def _status_row(view: viewmodel.ScanView, now: datetime) -> str:
    """Anfragen je Scan, Budget, Letzter Scan, Universum (3.4)."""
    return _element(
        "section",
        _status_cell("Anfragen je Scan", view.requests_used_text)
        + _status_cell("Budget aufgebraucht", view.budget_exhausted_text)
        + _status_cell(
            "Letzter Scan",
            _scan_age_text(view, now),
            view.generated_at.isoformat(timespec="minutes"),
        )
        + _status_cell("Universum", view.collection_count_text),
        (("style", _STYLE_ROW),),
    )


# --- §1 Bester Kandidat (Nutzerfluss 5) ---------------------------------------------------------

def _best_head(best: viewmodel.CandidateView) -> str:
    """Collection, Ziel-Outcome, Status/Weg/Contract als Tags (Entwurf: `top`)."""
    tags = [best.status, f"Weg {best.way}", best.contract_type]
    if best.paper_trading_only:
        tags.append(best.paper_trading_text)
    return _element(
        "div",
        _kicker(best.collection)
        + _text("h4", best.target_market_hash_name_text)
        + _element(
            "div",
            "".join(_text("span", label, (("class", "tag tag-outline"),)) for label in tags),
            (("style", _STYLE_TAGS),),
        ),
        (),
    )


def _best_roi(best: viewmodel.CandidateView) -> str:
    """Die grosse ROI-Zahl des Entwurfs, daneben der exakte Bruch und `min` (ROI_min: 14e)."""
    return _element(
        "div",
        _kicker("ROI")
        + _text("div", best.roi_text, (("style", _STYLE_BIG),))
        + _text("div", f"exakt {best.roi_exact_text} · min {viewmodel.EM_DASH}"),
        (("style", _STYLE_RIGHT),),
    )


def _best_section(view: viewmodel.ScanView) -> str:
    """"§1 - Bester Kandidat"; ohne Kandidat steht hier der Hinweis (Festlegung F)."""
    best = view.best
    head = _element(
        "div",
        _text("h6", "§1 — Bester Kandidat")
        + _muted(f"{view.count_text} Kandidaten · sortiert nach EV"),
        (("style", _STYLE_HEAD),),
    )
    if best is None:
        return _element("section", head + _text("p", EMPTY_NOTE), (("class", "card elev-sm"),))
    hero = _element(
        "div",
        _element("div", _best_head(best) + _best_roi(best), (("style", _STYLE_HEAD),)),
        (("style", _STYLE_HERO),),
    )
    metrics = _element(
        "div",
        _metric("EV", best.ev_text, f"exakt {best.ev_exact_text}")
        + _metric("HitRate", best.hitrate_text, "Outcomes über C_total")
        + _metric("C_total", best.c_total_text, f"C_in {best.c_in_text}")
        + _metric("Contract", f"Weg {best.way}", best.contract_type),
        (("style", _STYLE_ROW),),
    )
    footer = _muted(
        f"T_beschaffung {best.t_days_text} Tage · max_repeats {best.max_repeats_text}"
        f" · Preisdaten {best.price_age_text}"
    )
    return _element("section", head + hero + metrics + footer, (("class", "card elev-sm"),))


# --- §2 Kandidaten (Entwurf: Tabelle) -----------------------------------------------------------

def _candidate_row(entry: viewmodel.CandidateView) -> str:
    """Eine Zeile der Tabelle: Nr, Ziel-Outcome, ROI, HitRate, Kosten C."""
    target = _text("div", entry.target_market_hash_name_text) + _muted(
        f"{entry.collection} · Weg {entry.way} · {entry.status} · EV {entry.ev_text}"
    )
    return _element(
        "tr",
        _text("td", str(entry.index))
        + _element("td", target)
        + _text("td", entry.roi_text, (("style", _STYLE_RIGHT),))
        + _text("td", entry.hitrate_text, (("style", _STYLE_RIGHT),))
        + _text("td", entry.c_total_text, (("style", _STYLE_RIGHT),)),
    )


def _candidate_section(view: viewmodel.ScanView) -> str:
    """"§2 - Kandidaten"; die Reihenfolge kommt aus dem Modell, sortiert wird hier nicht."""
    head = "".join(
        _text("th", label)
        for label in ("Nr", "Ziel-Outcome", "ROI", "HitRate", "Kosten C")
    )
    body = "".join(_candidate_row(entry) for entry in view.candidates)
    table = _element(
        "table",
        _element("thead", _element("tr", head)) + _element("tbody", body),
        (("class", "table"),),
    )
    return _element(
        "section",
        _text("h6", "§2 — Kandidaten") + table,
        (("class", "card elev-sm"),),
    )


# --- §4 Nicht gescannt (3.4) --------------------------------------------------------------------

def _skipped_section(view: viewmodel.ScanView) -> str:
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    entries = "".join(_entry(entry.market_hash_name, entry.reason) for entry in view.skipped)
    return _element(
        "section",
        _text("h6", "§4 — Nicht gescannt (3.4)") + entries,
        (("class", "card elev-sm"),),
    )


# --- Seitenleiste Auftrag/Filter (Nutzerfluss 1) ------------------------------------------------

def _sidebar(view: viewmodel.ScanView) -> str:
    """Der Auftrag aus Schritt 1; was das Modell nicht traegt, ist ein Geviertstrich (E)."""
    order = (
        _text("h6", "Auftrag")
        + _pair("C_max je Contract", view.c_max_text)
        + _text(
            "button",
            "Scan starten",
            (("class", "btn btn-primary btn-block"), ("type", "button"), ("disabled", "disabled")),
        )
        + _muted("Der Scan wird in Schritt 14d ausgelöst.")
    )
    wears = _element(
        "div",
        "".join(
            _tag_chip(stage, stage in view.target_wears) for stage in _params_wears()
        ),
        (("style", _STYLE_TAGS),),
    )
    collections = _element(
        "div",
        "".join(
            _text("span", entry, (("class", "tag tag-neutral"),))
            for entry in view.collection_ids
        ),
        (("style", _STYLE_TAGS),),
    )
    filters = (
        _text("h6", "Filter")
        + _pair("HR_min", view.hitrate_min_text)
        + _pair("ROI_min", viewmodel.EM_DASH)
        + _kicker("Ziel-Wear")
        + wears
        + _kicker("Collections im Universum")
        + collections
        + _kicker("Optionen")
        + _element(
            "div",
            _tag_chip(f"5er-Gold-Pfad · {_ON if view.include_gold else _OFF}", view.include_gold)
            + _tag_chip(f"StatTrak zulassen · {viewmodel.EM_DASH}", None),
            (("style", _STYLE_TAGS),),
        )
        + _pair("Bankroll (nur Warnung)", viewmodel.EM_DASH)
    )
    return _element(
        "aside",
        _element("form", order + filters, (("class", "card elev-sm"),)),
        (("style", _STYLE_NARROW),),
    )


# --- Die Seite (Entscheidung 5, Festlegung F) ---------------------------------------------------

def _document(body: str) -> str:
    """Das Grundgeruest: DOCTYPE, `lang="de"`, das Stylesheet des Entwurfs, kein Skript."""
    head = (
        _void("meta", (("charset", "utf-8"),))
        + _void("meta", (("name", "viewport"), ("content", "width=device-width, initial-scale=1")))
        + _text("title", _BRAND)
        + _void("link", (("rel", "preconnect"), ("href", "https://fonts.googleapis.com")))
        + _void("link", (("rel", "preconnect"), ("href", "https://fonts.gstatic.com")))
        + _void("link", (("rel", "stylesheet"), ("href", STYLESHEET_PATH)))
    )
    return (
        "<!DOCTYPE html>\n<html lang=\"de\">"
        + _element("head", head)
        + _element("body", body)
        + "</html>"
    )


def _overview(state: AppState) -> str:
    """Bildschirm 1: ohne Modell nur der Hinweis, sonst Statuszeile, §1, §2, §4, Seitenleiste."""
    view = state.view
    if view is None:
        body = _element(
            "main",
            _element("section", _text("p", EMPTY_NOTE), (("class", "card elev-sm"),)),
            (("style", _STYLE_MAIN),),
        )
        return _document(_header() + body)
    columns = _element(
        "div",
        _element(
            "div",
            _best_section(view) + _candidate_section(view) + _skipped_section(view),
            (("style", _STYLE_WIDE),),
        )
        + _sidebar(view),
        (("style", _STYLE_COLUMNS),),
    )
    body = _element(
        "main", _status_row(view, state.now()) + columns, (("style", _STYLE_MAIN),)
    )
    return _document(_header() + body)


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

    `query` kommt geparst herein (wie aus `urllib.parse.parse_qs`); in 14b wertet sie noch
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
            body=_overview(state).encode("utf-8"),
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
