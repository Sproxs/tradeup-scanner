"""Schritt 14c1 - `web/html.py`: die HTML-Bausteine der Weboberflaeche.

Spezifikation: `docs/TASKS.md` Zeile 14c1 (verhaltensneutraler Umbau von `webapp.py`, Befund
des 14b-Reviewers) und der Entwurf `design/Tradeup Scanner.dc.html` mit `design/README.md`.
Wer die Bausteine zusammensetzt, steht in `web/layout.py` (Geruest und Kopfzeile) und
`web/overview.py` (Bildschirm 1).

Das Modul kennt weder `viewmodel` noch einen Bildschirm. Es baut Elemente aus Text und
Attributen und haelt die Inline-Stile des Entwurfs als benannte Konstanten. Es rechnet nichts
und formatiert keine Zahl: alle Anzeigewerte kommen fertig aus `viewmodel` (`*_text`,
Entscheidung 8 des Teamleiters zu 14b).

Entscheidung 2 (Teamleiter, 14b), soweit sie hier gilt
======================================================

Serverseitiges Rendern, Standardbibliothek, kein Framework, kein Build-Schritt. Jeder Wert aus
dem Modell geht durch `html.escape` - auch in Attributen (Skin-Namen tragen `|`, `*` und
koennen `&`, `<`, `"` enthalten). Darum gibt es genau zwei Stellen, an denen Modellwerte in
die Seite kommen: `text(...)` fuer den Inhalt und `attributes(...)` fuer die Attributwerte.
`element(...)` erwartet bereits fertigen, also escapten Inhalt.

Festlegung C (Teamleiter, 14b), soweit sie hier gilt
====================================================

Der aktive/inaktive Zustand eines Schalters steht als `data-active="true"|"false"` am Element
(`TRUE`/`FALSE`). `tag_chip(label, None)` heisst: das Modell sagt nichts zu diesem Schalter -
dann traegt das Element gar kein `data-active`, statt einen Zustand zu behaupten.

Festlegung G (Teamleiter, 14b)
==============================

Das Markup folgt dem Entwurf in Ueberschriften, Reihenfolge und Spalten und benutzt die
Klassen und Farbtoken aus `design/_ds/styles.css` (`.nav`, `.card`, `.tag`, `.table`, `.btn`,
`--color-divider`, `--color-accent`). Wo der Entwurf Inline-Stile benutzt, stehen sie hier als
benannte Konstanten. Der Entwurf verwendet `var(--color-line)`; dieses Token gibt es im
Design-System nicht (es kam aus dem Prototyp-Kopf), hier steht dafuer `var(--color-divider)`.

Zahlen im Modul
===============

Keine. Die Laengen- und Abstandsangaben der Inline-Stile sind der Text des Entwurfs
(`design/Tradeup Scanner.dc.html`), keine Rechenwerte; wo sie bewusst davon abweichen, steht
die Abweichung am jeweiligen Wert (siehe `STYLE_BIG`).

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import html
from collections.abc import Sequence

ON = "an"
"""Anzeige eines eingeschalteten Schalters (Entwurf, `goldState`)."""

OFF = "aus"
"""Anzeige eines ausgeschalteten Schalters (Entwurf, `goldState`)."""

TRUE = "true"
"""Wert von `data-active` fuer einen aktiven Schalter (Festlegung C)."""

FALSE = "false"
"""Wert von `data-active` fuer einen inaktiven Schalter (Festlegung C).

`TRUE` und `FALSE` sind ein Paar und stehen darum beide oeffentlich, auch wenn `FALSE` heute
nur `tag_chip` benutzt: ein privates Gegenstueck zu einem oeffentlichen Wert waere eine Falle.
"""

STYLE_MAIN = (
    "max-width:1240px;margin:0 auto;padding:var(--space-6);"
    "display:flex;flex-direction:column;gap:var(--space-4)"
)
STYLE_ROW = "display:flex;flex-wrap:wrap;gap:var(--space-3)"
_STYLE_CELL = "flex:1 1 170px;min-width:0"
STYLE_COLUMNS = "display:flex;flex-wrap:wrap;gap:var(--space-4);align-items:flex-start"
STYLE_WIDE = "flex:7 1 460px;min-width:0;display:flex;flex-direction:column;gap:var(--space-4)"
STYLE_NARROW = "flex:2 1 300px;min-width:0"
STYLE_HEAD = (
    "display:flex;flex-wrap:wrap;gap:var(--space-3);"
    "justify-content:space-between;align-items:baseline"
)
STYLE_TAGS = "display:flex;flex-wrap:wrap;gap:var(--space-2)"
STYLE_ENTRY = "padding:var(--space-2) 0;border-bottom:1px solid var(--color-divider)"
STYLE_NAV = "display:flex;flex-wrap:wrap;gap:var(--space-3);align-items:baseline"
STYLE_HERO = "background:var(--color-accent);color:var(--color-bg);padding:var(--space-4)"
STYLE_BIG = (
    "font-family:var(--font-heading);font-weight:800;font-size:78px;"
    "letter-spacing:-.05em;line-height:.86"
)
"""Die grosse ROI-Zahl; Groesse, Laufweite und Zeilenhoehe wie im Entwurf (`top.roiShort`).

Abweichung, bewusst: der Entwurf erbt an dieser Stelle die Schrift des Rumpfes; hier steht das
Token `var(--font-heading)` des Design-Systems, damit die Zahl dieselbe Schrift traegt wie die
Ueberschriften (`design/_ds/styles.css`, `h1, h2, h3, h4`).
"""
STYLE_RIGHT = "text-align:right"
STYLE_LINE = (
    "display:flex;flex-wrap:wrap;gap:var(--space-3);justify-content:space-between;"
    "align-items:baseline;padding:var(--space-2) 0;border-bottom:1px solid var(--color-divider)"
)
"""Eine Zeile "Ausdruck - Wert" (Entwurf: `detail.math`, `detail.warnings`)."""

STYLE_PANEL = "flex:1 1 420px;min-width:0"
"""Ein Bereich des Details; der Entwurf setzt §1 bis §4 nebeneinander um."""

STYLE_LINK_ROW = (
    "display:flex;flex-wrap:wrap;align-items:stretch;"
    "border-bottom:1px solid var(--color-divider);color:inherit;text-decoration:none"
)
"""Eine Zeile der Kandidatenliste; sie ist als Ganzes ein Link (Entwurf: `row.open`)."""

STYLE_NUMBER = "flex:0 0 68px;padding:var(--space-3) 0 var(--space-3) var(--space-4)"
"""Die Nummernspalte der Kandidatenliste (Entwurf: `row.index`)."""

STYLE_TITLE = "flex:3 1 240px;min-width:0;padding:var(--space-3)"
"""Die Spalte mit Ziel-Outcome und Collection (Entwurf: `row.target`)."""


# --- Elemente: jeder Modellwert geht durch `html.escape` (Entscheidung 2) -----------------------

def attributes(attrs: Sequence[tuple[str, str | None]]) -> str:
    """Attribute mit escapten Werten; ein `None` laesst das Attribut ganz weg."""
    return "".join(
        f' {name}="{html.escape(str(value))}"' for name, value in attrs if value is not None
    )


def element(tag: str, content: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein Element mit bereits fertigem (escaptem) Inhalt."""
    return f"<{tag}{attributes(attrs)}>{content}</{tag}>"


def void(tag: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein leeres Element (`meta`, `link`) - ohne Inhalt und ohne schliessendes Tag."""
    return f"<{tag}{attributes(attrs)}>"


def text(tag: str, value: str, attrs: Sequence[tuple[str, str | None]] = ()) -> str:
    """Ein Element mit Text aus dem Modell - der einzige Weg, Werte in die Seite zu setzen."""
    return element(tag, html.escape(str(value)), attrs)


# --- Bausteine des Entwurfs (Festlegung G) ------------------------------------------------------

def kicker(label: str) -> str:
    """Die kleine Ueberschrift des Entwurfs (`.card-kicker` aus dem Design-System)."""
    return text("div", label, (("class", "card-kicker"),))


def muted(value: str) -> str:
    """Nebentext (`.text-muted`) - im Entwurf die graue Zeile unter einem Wert."""
    return text("div", value, (("class", "text-muted"),))


def tag_chip(label: str, active: bool | None) -> str:
    """Ein Schalter der Seitenleiste; `active is None` heisst: das Modell sagt nichts dazu."""
    style = "tag tag-accent" if active else "tag tag-neutral"
    state = None if active is None else (TRUE if active else FALSE)
    return text("span", label, (("class", style), ("data-active", state)))


def pair(label: str, value: str) -> str:
    """Eine Zeile "Bezeichnung - Wert" der Seitenleiste (Entwurf: Filter-Bloecke)."""
    return element(
        "div",
        text("span", label, (("class", "card-kicker"),))
        + text("span", value, (("class", "card-title"),)),
        (("style", STYLE_HEAD), ("class", "field")),
    )


def status_cell(label: str, value: str, title: str | None = None) -> str:
    """Eine Kachel der Statuszeile (Entwurf: `statusCells`)."""
    return element(
        "div",
        kicker(label) + text("div", value, (("class", "card-title"), ("title", title))),
        (("class", "card elev-sm"), ("style", _STYLE_CELL)),
    )


def metric(label: str, value: str, note: str | None = None) -> str:
    """Eine Kennzahl-Kachel (Entwurf: `top.cells`, `detail.metrics`, `detail.procurement`).

    Ohne Nebenzeile bleibt die graue Zeile ganz weg: ein leeres Element waere ein Wert, den
    das Modell nicht traegt (14c2, §3 zeigt nur Bezeichnung und Wert).
    """
    return element(
        "div",
        kicker(label)
        + text("div", value, (("class", "card-title"),))
        + ("" if note is None else muted(note)),
        (("style", _STYLE_CELL),),
    )


def entry(name: str, reason: str) -> str:
    """Eine Zeile aus "§4 - Nicht gescannt" (Entwurf: `skipped`)."""
    return element("div", text("div", name) + muted(reason), (("style", STYLE_ENTRY),))
