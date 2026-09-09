"""Schritt 14c1 - `web/layout.py`: das Geruest der Seite, die Kopfzeile und die Pfade dorthin.

Spezifikation: `docs/TASKS.md` Zeile 14c1 (verhaltensneutraler Umbau von `webapp.py`) und der
Entwurf `design/Tradeup Scanner.dc.html` (`header`) mit `design/README.md`.

Warum ein eigenes Modul und nicht `web/html.py` oder `web/overview.py`
======================================================================

`document` (das HTML-Geruest) und `header` (Marke, Planstand, Reiter) sind kein Baustein wie
`element` oder `kicker`: sie kennen die Seite als Ganzes und die Pfade, unter denen die
Bildschirme erreichbar sind. In `web/html.py` haetten sie darum nichts zu suchen - das Modul
soll von Pfaden und Bildschirmen nichts wissen. In `web/overview.py` waeren sie ebenso falsch:
Kopfzeile und Reiter gehoeren allen drei Bildschirmen, und 14c2 (Kandidatenliste, Detail)
muesste sie sonst wieder herausziehen. Damit ist `layout.py` auch der Ort der Pfade: der
Reiter verlinkt sie, das Geruest verlinkt das Stylesheet, und `webapp.py` routet nach
denselben Konstanten und reicht sie unveraendert nach aussen weiter.

Entscheidung 4 (Teamleiter, 14b), soweit sie hier gilt
======================================================

`GET /` -> Uebersicht, `GET /_ds/styles.css` -> das Design-System. Die Bildschirme 2 bis 4
haben in 14b und 14c1 noch keinen Pfad; welcher Pfad hier steht, ist zugleich das, was ein
Reiter verlinken darf (Korrektur K1).

Korrektur K1 des Teamleiters (Reiter, die ins Leere fuehren)
============================================================

Ein committeter Zustand, in dem ein Reiter 404 liefert, ist ein Fehler. "Kandidaten" und
"Params" stehen ohne `href` als inaktive Elemente (`aria-disabled="true"`); "Uebersicht" ist
der aktive Reiter (`aria-current="page"`). 14c2 und 14f machen daraus Links.

Zahlen im Modul
===============

Keine.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

from tradeup.web.html import STYLE_NAV, TRUE, element, text, void

OVERVIEW_PATH = "/"
"""Bildschirm 1 des Entwurfs (Entscheidung 4)."""

STYLESHEET_PATH = "/_ds/styles.css"
"""Das Design-System wird unter demselben Pfad ausgeliefert, unter dem der Entwurf es sucht."""

_BRAND = "CS2 Trade-up Scanner"
"""Marke der Kopfzeile und Titel des Dokuments (Entwurf)."""

_VERSION = "Plan v7.1"
"""Der Plan, den diese App umsetzt (Entwurf)."""

_TAB_OVERVIEW = "Übersicht"
"""Reiter 1: Bildschirm 1 (Korrektur K1: der einzige verlinkte Reiter)."""

_TAB_CANDIDATES = "Kandidaten"
"""Reiter 2: Bildschirm 2, Schritt 14c2 - bis dahin ohne Ziel (Korrektur K1)."""

_TAB_PARAMS = "Params"
"""Reiter 3: Bildschirm 4, Schritt 14f - bis dahin ohne Ziel (Korrektur K1)."""


# --- Kopfzeile (Entwurf: `header`, Korrektur K1) ------------------------------------------------

def _tabs() -> str:
    """Drei Reiter; heute fuehrt nur "Uebersicht" irgendwohin (Korrektur K1)."""
    active = text(
        "a", _TAB_OVERVIEW, (("href", OVERVIEW_PATH), ("aria-current", "page"))
    )
    waiting = "".join(
        text("span", label, (("aria-disabled", TRUE), ("class", "text-muted")))
        for label in (_TAB_CANDIDATES, _TAB_PARAMS)
    )
    return element("nav", active + waiting, (("style", STYLE_NAV),))


def header() -> str:
    """Marke, Planstand und die Reiter - `.nav` aus dem Design-System."""
    return element(
        "header",
        text("span", _BRAND, (("class", "nav-brand"),))
        + text("span", _VERSION, (("class", "tag tag-neutral"),))
        + _tabs(),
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
