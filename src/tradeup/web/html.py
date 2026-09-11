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
dann traegt das Element gar kein `data-active`, statt einen Zustand zu behaupten. Seit 14c4
steht neben dem Zustand auch die Farbe des Schalters an einer einzigen Stelle (`chip_attrs`):
sichtbar ist der aktive daran, dass er mit dem Akzent gefuellt ist, nicht an einem zweiten
Weisston.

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
die Abweichung am jeweiligen Wert (siehe `STYLE_BIG`, `STYLE_LINE` und `STYLE_WARNING`).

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
nur `chip_attrs` benutzt: ein privates Gegenstueck zu einem oeffentlichen Wert waere eine
Falle.
"""

CLASS_CHIP = "tag"
"""Die Grundform eines Schalters (`.tag` des Design-Systems): Form, Groesse, Laufweite.

Der aktive Schalter traegt seine Farbe inline (`STYLE_ACTIVE`) und darum keine Tonwertklasse.
"""

CLASS_CHIP_OFF = f"{CLASS_CHIP} tag-neutral"
"""Ein inaktiver Schalter: der neutrale Tonwert des Design-Systems (`.tag-neutral`)."""

PRICE_AGE_ATTR = "data-price-age"
"""Attribut, an dem die Stufe des Preisalters steht (v7.1 #24, Schritt 14d1)."""

PRICE_AGE_LABEL = "Preisdaten"
"""Bezeichnung des Alters in einer Zeile (Nutzerfluss 5: "Alter der Preisdaten")."""

_LABEL_SEPARATOR = " "
"""Zwischen Bezeichnung und Wert steht ein Abstand, kein Doppelpunkt (Entwurf)."""

_NOTE_SEPARATOR = " · "
"""Trennzeichen des Entwurfs zwischen zwei Angaben einer Zeile (`row.statusLine`)."""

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
"""Eine Zeile "Ausdruck - Wert": Bezeichnung links, Wert rechts (Entwurf: `detail.math`).

Abweichung, bewusst: der Entwurf setzt dort `padding:11px 0` und `gap:16px`; hier stehen die
Token `var(--space-2)` (8px) und `var(--space-3)` (12px) des Design-Systems - dieselben
Abstaende wie an den uebrigen Zeilen dieses Moduls. Eine Pixelzahl, die zwischen zwei Token
faellt, waere die einzige im ganzen Modul und liesse sich beim naechsten Umbau des
Design-Systems nicht mitziehen.
"""

STYLE_WARNING = (
    "display:grid;grid-template-columns:22px minmax(0,1fr);gap:var(--space-2);"
    "padding:var(--space-2) 0;border-bottom:1px solid var(--color-divider)"
)
"""Eine Warnungszeile: das Ausrufezeichen in einer festen Spalte, der Text daneben.

Der Entwurf (`isDetail`, Block `detail.warnings`) hat dort ein Raster und nicht die Zeile
"Ausdruck - Wert": mit `STYLE_LINE` stuende das Ausrufezeichen links und der Text am rechten
Rand (14c4, P2). Die Spaltenbreite ist der Text des Entwurfs; statt seines `gap:8px` steht
hier das Token `var(--space-2)` des Design-Systems, das 8px ist - wie an den uebrigen
Abstaenden dieses Moduls. Dasselbe gilt fuer den Rand: der Entwurf setzt `padding:9px 0`,
hier steht `var(--space-2)` (8px) wie in `STYLE_LINE`, damit Warnung und Rechenzeile
untereinander nicht um ein Pixel gegeneinander versetzt stehen.
"""

STYLE_ACTIVE = "background:var(--color-accent);color:var(--color-bg)"
"""Die Fuellung eines aktiven Schalters (Entwurf: `chip(on)` - `background: accent`).

Der Entwurf schreibt die Schrift darauf als `#fff`; hier steht `var(--color-bg)` wie im
Design-System an derselben Stelle (`.btn-primary`, `.seg-opt`) und wie in `STYLE_HERO`.
Die Tonwertklassen `.tag-accent` und `.tag-neutral` reichen dafuer nicht: beide sind helle
Toene (`--color-accent-100`, `--color-neutral-100`) und auf dem Kartengrund nicht zu
unterscheiden - der aktive Schalter war damit unsichtbar (14c4, P1).
"""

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


def chip_attrs(active: bool | None) -> tuple[tuple[str, str | None], ...]:
    """Klasse, Fuellung und Zustand eines Schalters - die eine Stelle, die sein Aussehen kennt.

    Der aktive Schalter traegt den Akzent selbst (`STYLE_ACTIVE`), der inaktive den neutralen
    Tonwert des Design-Systems. `active is None` heisst: das Modell sagt nichts zu diesem
    Schalter - dann fehlt `data-active` (Festlegung C), und aussehen darf er nicht wie ein
    aktiver.

    Die Liste der Kandidaten braucht dieselben Angaben an einem `<a>` statt an einem `<span>`
    (`web/candidates.py`); darum stehen sie hier als Attribute und nicht nur in `tag_chip`.
    """
    return (
        ("class", CLASS_CHIP if active else CLASS_CHIP_OFF),
        ("style", STYLE_ACTIVE if active else None),
        ("data-active", None if active is None else (TRUE if active else FALSE)),
    )


def tag_chip(label: str, active: bool | None) -> str:
    """Ein Schalter der Seitenleiste; `active is None` heisst: das Modell sagt nichts dazu."""
    return text("span", label, chip_attrs(active))


def price_age_attrs(level: str | None) -> tuple[tuple[str, str | None], ...]:
    """Die Stufe des Preisalters am Element (v7.1 #24, Schritt 14d1).

    Der Wert ist die Stufe des Modells (`viewmodel.PRICE_AGE_NOTICE` / `PRICE_AGE_WARN`), kein
    eigenes Wort dieses Moduls - dieselbe Form wie `data-warning` im Detail. `level is None`
    heisst: das Modell nennt keine Stufe (unterhalb der ersten Schwelle oder ohne
    Cache-Eintrag); dann fehlt das Attribut ganz, statt einen Zustand zu behaupten - wie
    `data-active` bei `tag_chip(..., None)`.
    """
    return ((PRICE_AGE_ATTR, level),)


def price_age_note(
    age: str, word: str | None, attrs: Sequence[tuple[str, str | None]] = ()
) -> str:
    """"Preisdaten <Alter>" als graue Zeile, mit dem kurzen Wort der Stufe dahinter (#24).

    Ein Wortlaut, ein Ort: Uebersicht und Liste zeigen dieselbe Zeile und schreiben sie darum
    nicht zweimal. `word is None` heisst, dass das Modell keine Stufe nennt - dann steht dort
    nur das Alter (das ohne Cache-Eintrag selbst ein Geviertstrich ist), nie ein Ersatzwort.
    Wo die Markierung sitzt, entscheidet der Bildschirm: in der Liste traegt die Zeile sie als
    Ganzes, auf der Uebersicht diese Zeile selbst (`attrs`).
    """
    body = age if word is None else f"{age}{_NOTE_SEPARATOR}{word}"
    return text(
        "div",
        f"{PRICE_AGE_LABEL}{_LABEL_SEPARATOR}{body}",
        (("class", "text-muted"), *attrs),
    )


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
