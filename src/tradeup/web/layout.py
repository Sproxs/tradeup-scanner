"""Schritt 14c1/14c2 - `web/layout.py`: Geruest, Kopfzeile und die Pfade der Bildschirme.

Spezifikation: `docs/TASKS.md` Zeilen 14c1 (verhaltensneutraler Umbau von `webapp.py`) und
14c2 (Kandidatenliste und Detail) und der Entwurf `design/Tradeup Scanner.dc.html` (`header`,
`sortOptions`) mit `design/README.md`.

Warum ein eigenes Modul und nicht `web/html.py` oder ein Bildschirm
===================================================================

`document` (das HTML-Geruest) und `header` (Marke, Planstand, Reiter) sind kein Baustein wie
`element` oder `kicker`: sie kennen die Seite als Ganzes und die Pfade, unter denen die
Bildschirme erreichbar sind. In `web/html.py` haetten sie darum nichts zu suchen - das Modul
soll von Pfaden und Bildschirmen nichts wissen. In einem Bildschirm waeren sie ebenso falsch:
Kopfzeile und Reiter gehoeren allen dreien. Damit ist `layout.py` auch der Ort der Pfade: der
Reiter verlinkt sie, das Geruest verlinkt das Stylesheet, `web/candidates.py` verlinkt von
der Liste auf das Detail, und `webapp.py` routet nach denselben Konstanten und reicht sie
unveraendert nach aussen weiter.

Das Modul kennt `viewmodel` nicht: es weiss, *wo* ein Bildschirm liegt und wie die Seite
aussen aussieht, nicht, was er zeigt. Die Sortierung eines Bildschirms steht darum nicht hier,
sondern in `web/candidates.py` - hier stehen nur ihre Namen (Schluessel und Beschriftung), weil
der Reiterbau sie verlinkt.

Entscheidung 4 (Teamleiter, 14b) und Entscheidung 1 (14c2)
==========================================================

`GET /` -> Uebersicht, `GET /_ds/styles.css` -> das Design-System, `GET /kandidaten` (mit
`?sort=<ev|roi|kosten>`) -> die Liste, `GET /kandidat/<index>` -> das Detail. `<index>` ist
`viewmodel.CandidateView.index`, nicht die Position in der sortierten Liste; angenommen wird
genau die Zeichenkette, die `detail_path` erzeugt (Entscheidung B3 des Teamleiters:
`/kandidat/01` ist eine andere Adresse und wird nicht umgedeutet).

Korrektur K1 des Teamleiters (Reiter, die ins Leere fuehren)
============================================================

Ein committeter Zustand, in dem ein Reiter 404 liefert, ist ein Fehler. Seit 14c2 sind
"Uebersicht" und "Kandidaten" Links; der Reiter des gerade gezeigten Bildschirms traegt
`aria-current="page"`. Auf dem Detail ist das "Kandidaten" - das Detail ist kein eigener
Reiter (Abweichung vom Entwurf, der dort "Uebersicht" hervorhebt: der Weg dorthin fuehrt
ueber die Liste). "Params" bleibt bis 14f ohne `href` und `aria-disabled="true"`.

Zahlen im Modul
===============

Keine.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

from tradeup.web.html import (
    CLASS_CHIP_OFF,
    STYLE_MAIN,
    STYLE_NAV,
    TRUE,
    element,
    text,
    void,
)

OVERVIEW_PATH = "/"
"""Bildschirm 1 des Entwurfs (Entscheidung 4)."""

STYLESHEET_PATH = "/_ds/styles.css"
"""Das Design-System wird unter demselben Pfad ausgeliefert, unter dem der Entwurf es sucht."""

CANDIDATES_PATH = "/kandidaten"
"""Bildschirm 2 des Entwurfs (`isList`), Schritt 14c2."""

DETAIL_PREFIX = "/kandidat/"
"""Bildschirm 3 des Entwurfs (`isDetail`); dahinter steht der `index` des Kandidaten."""

SCAN_PATH = "/scan"
"""Der Start eines Scans (14d2, Entscheidung D8): kein Bildschirm, nur `POST`.

Die Adresse steht hier, weil alle Pfade hier stehen - das Start-Formular der Seitenleiste
zeigt darauf, und `webapp.py` routet danach. Ein `GET` darauf ist 405: ein Scan ist keine
Adresse, die man besuchen kann.
"""

METHOD_POST = "POST"
"""Die Methode, mit der ein Scan gestartet wird (14d2, D8; hier seit 14d3).

Sie steht aus demselben Grund hier wie `SCAN_PATH`: das Start-Formular der Uebersicht traegt
sie als `method`, und `webapp.py` routet und beantwortet danach (`ALLOW_POST_HEADER`).
Schriebe `web/overview.py` das Wort selbst hin, staende dieselbe Angabe an zwei Orten - und
`webapp` von dort zu holen waere ein Ringschluss (`webapp` baut auf `web`, nicht umgekehrt).
`METHOD_GET` und `METHOD_HEAD` bleiben in `webapp.py`: sie sind reine Transportangaben, die
keine Seite in die Hand nimmt.
"""

SORT_PARAM = "sort"
"""Name des Anfrageparameters der Sortierung (Entscheidung 1)."""

SORT_EV = "ev"
"""Nutzerfluss 5: "sortiert nach EV absteigend" - die Vorbelegung."""

SORT_ROI = "roi"
"""Sortierung nach ROI absteigend (Entwurf: `sortOptions`)."""

SORT_COST = "kosten"
"""Sortierung nach `C_total` aufsteigend (Entwurf: `sortOptions`, "Kosten")."""

DEFAULT_SORT = SORT_EV
"""Ohne `sort` in der Anfrage gilt EV (Nutzerfluss 5), nicht "keine Sortierung"."""

SORT_OPTIONS = ((SORT_EV, "EV"), (SORT_ROI, "ROI"), (SORT_COST, "Kosten"))
"""Schluessel und Beschriftung der drei Schalter, in der Reihenfolge des Entwurfs."""

SORT_KEYS = tuple(key for key, _label in SORT_OPTIONS)
"""Die zulaessigen Werte von `sort`; alles andere ist ein Fehler (Entscheidung 2)."""

EMPTY_NOTE = (
    "Noch kein Kandidat. Die Uebersicht zeigt nur, was ein Scan geliefert hat - "
    "geschaetzt wird nichts."
)
"""Der leere Zustand sagt, dass er leer ist; er ist kein Fehler (14b, Festlegung F).

Der Hinweis steht seit 14c2 hier und nicht mehr in `web/overview.py`: alle drei Bildschirme
zeigen ohne Scan dieselbe leere Anzeige (Entscheidung 2 des Teamleiters zu 14c2).
"""

_QUERY = "?"
"""Trennzeichen zwischen Pfad und Anfrageparametern (RFC 3986)."""

_ASSIGN = "="
"""Trennzeichen zwischen Name und Wert eines Anfrageparameters (RFC 3986)."""

_BRAND = "CS2 Trade-up Scanner"
"""Marke der Kopfzeile und Titel des Dokuments (Entwurf)."""

_VERSION = "Plan v7.1"
"""Der Plan, den diese App umsetzt (Entwurf)."""

_TAB_OVERVIEW = "Übersicht"
"""Reiter 1: Bildschirm 1."""

_TAB_CANDIDATES = "Kandidaten"
"""Reiter 2: Bildschirm 2 und 3 (Liste und Detail, Korrektur K1)."""

_TAB_PARAMS = "Params"
"""Reiter 3: Bildschirm 4, Schritt 14f - bis dahin ohne Ziel (Korrektur K1)."""

_CURRENT = "page"
"""Wert von `aria-current` am Reiter des gerade gezeigten Bildschirms."""


# --- Pfade (Entscheidung 1; `webapp.py` routet nach denselben Konstanten) -----------------------

def detail_path(index: int) -> str:
    """Die Adresse des Details eines Kandidaten; der Schluessel ist allein sein `index`."""
    return f"{DETAIL_PREFIX}{index}"


def sort_path(key: str) -> str:
    """Die Adresse der Liste mit ausdruecklich genannter Sortierung."""
    return f"{CANDIDATES_PATH}{_QUERY}{SORT_PARAM}{_ASSIGN}{key}"


def detail_index(path: str) -> int | None:
    """Der `index` hinter `DETAIL_PREFIX` - oder `None`, wenn der Pfad keiner ist.

    Angenommen wird genau die Zeichenkette, die `detail_path` erzeugt (Entscheidung B3):
    `/kandidat/01`, `/kandidat/+1`, `/kandidat/1 ` und `/kandidat/1/` sind andere Adressen
    und werden nicht umgedeutet. `isdecimal` (nicht `isdigit`) laesst nur Ziffern durch, aus
    denen `int` auch eine Zahl bilden kann; die Rueckprobe gegen `detail_path` faengt jede
    weitere Schreibweise ab, ohne dass hier eine zweite Regel steht.
    """
    if not path.startswith(DETAIL_PREFIX):
        return None
    wanted = path[len(DETAIL_PREFIX):]
    if not wanted.isdecimal():
        return None
    index = int(wanted)
    return index if detail_path(index) == path else None


# --- Kopfzeile (Entwurf: `header`, Korrektur K1) ------------------------------------------------

def _tab(label: str, path: str | None, active: str) -> str:
    """Ein Reiter: verlinkt, wenn es den Bildschirm gibt, sonst sichtbar abgeschaltet."""
    if path is None:
        return text("span", label, (("aria-disabled", TRUE), ("class", "text-muted")))
    return text(
        "a",
        label,
        (("href", path), ("aria-current", _CURRENT if path == active else None)),
    )


def _tabs(active: str) -> str:
    """Drei Reiter; "Params" fuehrt bis 14f nirgendwohin (Korrektur K1)."""
    return element(
        "nav",
        _tab(_TAB_OVERVIEW, OVERVIEW_PATH, active)
        + _tab(_TAB_CANDIDATES, CANDIDATES_PATH, active)
        + _tab(_TAB_PARAMS, None, active),
        (("style", STYLE_NAV),),
    )


def header(active: str) -> str:
    """Marke, Planstand und die Reiter - `.nav` aus dem Design-System.

    `active` ist der Pfad des Bildschirms, der gerade gezeigt wird; das Detail reicht dafuer
    `CANDIDATES_PATH` herein (es ist kein eigener Reiter).
    """
    return element(
        "header",
        text("span", _BRAND, (("class", "nav-brand"),))
        + text("span", _VERSION, (("class", CLASS_CHIP_OFF),))
        + _tabs(active),
        (("class", "nav"),),
    )


# --- Die Seite (Entscheidung 2: kein Framework, kein Build-Schritt) -----------------------------

def document(body: str) -> str:
    """Das Grundgeruest: DOCTYPE, `lang="de"`, das Stylesheet des Entwurfs, kein Skript."""
    head = (
        void("meta", (("charset", "utf-8"),))
        + void("meta", (("name", "viewport"), ("content", "width=device-width, initial-scale=1")))
        + text("title", _BRAND)
        + void("link", (("rel", "preconnect"), ("href", "https://fonts.googleapis.com")))
        + void("link", (("rel", "preconnect"), ("href", "https://fonts.gstatic.com")))
        + void("link", (("rel", "stylesheet"), ("href", STYLESHEET_PATH)))
    )
    return (
        "<!DOCTYPE html>\n<html lang=\"de\">"
        + element("head", head)
        + element("body", body)
        + "</html>"
    )


def page(active: str, content: str) -> str:
    """Eine fertige Seite: Geruest, Kopfzeile und der Inhalt eines Bildschirms."""
    return document(header(active) + element("main", content, (("style", STYLE_MAIN),)))


def note_page(active: str, note: str) -> str:
    """Eine Seite, die nur einen Hinweis traegt - der leere Zustand aller Bildschirme."""
    return page(active, element("section", text("p", note), (("class", "card elev-sm"),)))
