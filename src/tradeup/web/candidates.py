"""Schritt 14c2 - `web/candidates.py`: Bildschirm 2 "Kandidatenliste" mit der Sortierung.

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 5 ("sortiert nach EV absteigend"),
`docs/TASKS.md` Zeile 14c2 und der Entwurf `design/Tradeup Scanner.dc.html` (Block `isList`
mit `rowsFor` und `sortOptions`) mit `design/README.md`.

Signaturen
==========

    candidates(view, sort_key) -> str: die fertige Seite; `view` ist die `viewmodel.ScanView`
    des letzten Scans oder `None`, `sort_key` einer aus `layout.SORT_KEYS`.
    in_order(view, sort_key) -> tuple[viewmodel.CandidateView, ...]: die sortierte Liste.
    Ein `sort_key`, der nicht in `layout.SORT_KEYS` steht, ist ein `ValueError`.

Warum die Sortierung hier steht und nicht in `web/layout.py`
============================================================

`layout.py` kennt `viewmodel` nicht und soll es nicht kennen: es weiss, wo ein Bildschirm
liegt, nicht, was er zeigt. Sortiert wird ueber Felder des Anzeigemodells, und geprueft wird
die Sortierung an der Reihenfolge der Zeilen dieses Bildschirms - sie gehoert damit hierher.
In `layout.py` stehen nur die Namen der drei Sortierungen (`SORT_OPTIONS`), weil der Kopf
dieser Seite sie als Links braucht und `webapp.py` einen unbekannten Wert abweisen muss.

Entscheidungen des Teamleiters, die hier gelten (14c2)
======================================================

1.  `GET /kandidaten` und `GET /kandidaten?sort=<ev|roi|kosten>`; ohne `sort` gilt `ev`
    (Nutzerfluss 5). Ohne Scan (`view is None`) steht hier dieselbe leere Anzeige wie auf der
    Uebersicht (`layout.EMPTY_NOTE`), kein Fehler; ein Scan ohne Kandidaten behaelt Kopf und
    Sortierschalter und sagt, dass die Liste leer ist.
3.  Sortiert wird ueber die exakten Werte des Modells, nie ueber den Anzeigetext und nie ueber
    einen gerundeten Wert: `ev` ueber `ev_exact` (`Fraction`) absteigend, `roi` ueber `roi`
    (`Fraction`) absteigend, `kosten` ueber `c_total_cent` (`int`) aufsteigend. Gleichstand
    bricht nach `index` auf. Gerechnet wird dabei nichts - auch kein Vorzeichenwechsel: die
    Liste wird erst nach `index` geordnet und dann mit `reverse=True` stabil umsortiert, was
    die Reihenfolge gleicher Werte erhaelt.
8.  Kopf mit `count_text`, die drei Sortierschalter als Links (`layout.sort_path`) mit dem
    aktiven ueber `data-active`, je Zeile `index`, Ziel-Outcome, Collection, Status und
    Contract-Typ sowie die drei Zellen ROI, HitRate und Kosten C. Jede Zeile ist als Ganzes
    ein Link auf ihr Detail (Festlegung D des Gate-Tests).
E.  Die Nummer einer Zeile ist `CandidateView.index` und nicht ihre Position in der sortierten
    Liste: sie ist der Schluessel des Details. Sie steht als `str(index)`; die auf zwei
    Stellen aufgefuellte Nummer des Entwurfs ("01") waere eine zweite Schreibweise desselben
    Schluessels.

Was der Entwurf zeigt und das Modell (`viewmodel.ScanView`) heute nicht liefert
==============================================================================

Nichts davon wird hier gerechnet, geraten oder angezeigt:

*   `resultCountText` mit "n verworfen" - verworfene Kandidaten mit Begruendung -> 14e.
*   `roiMin` aus dem Filterblock des Entwurfs - `ScanView` traegt `c_max_cent` und
    `hitrate_min` (Nutzerfluss 1), aber kein ROI_min; das wird erst in 14e eine Eingabe
    (`docs/TASKS.md` Zeile 14e). Eine Schwelle anzuzeigen, die die Suche nicht kennt, waere
    eine erfundene Aussage -> 14e.
*   Ein Anzeigename fuer `marketplace` und fuer die Collection ("The Dust 2 Collection") -
    angezeigt wird die Id, kein geratener Name -> 14e.
*   Der "Listing-Link" aus Nutzerfluss 5 - das Modell traegt keine URL (Begruendung und
    Adressat in `web/detail.py`) -> 14e.

Abweichungen vom Entwurf (bewusst, nicht vertagt)
=================================================

Hier fehlt nichts am Modell; die Oberflaeche entscheidet anders als der Entwurf:

*   Der Filterblock des Entwurfs mit `c_max` und `hrMin` steht nicht ueber der Liste, obwohl
    `ScanView` beide Werte traegt (`c_max_cent`, `hitrate_min`): gefiltert hat damit schon die
    Suche (3.3, Filter 4; Nutzerfluss 1). Ein zweiter Filter in der Anzeige waere eine zweite
    Aussage darueber, welche Kandidaten es gibt - die Liste zeigt die des Scans. Die beiden
    Werte selbst stehen auf der Uebersicht (`web/overview.py`).

Zahlen im Modul
===============

Keine.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

from tradeup import viewmodel
from tradeup.web.html import (
    STYLE_HEAD,
    STYLE_LINK_ROW,
    STYLE_NUMBER,
    STYLE_TAGS,
    STYLE_TITLE,
    chip_attrs,
    element,
    kicker,
    metric,
    muted,
    price_age_attrs,
    price_age_note,
    text,
)
from tradeup.web.layout import (
    CANDIDATES_PATH,
    EMPTY_NOTE,
    SORT_COST,
    SORT_EV,
    SORT_OPTIONS,
    SORT_ROI,
    detail_path,
    note_page,
    page,
    sort_path,
)

HEAD = "Kandidaten"
"""Ueberschrift des Bildschirms (Entwurf: "Kandidaten — {resultCountText}")."""

_HEAD_SEPARATOR = " — "
"""Der Entwurf trennt Ueberschrift und Anzahl mit einem Geviertstrich."""

_CELL_LABELS = ("ROI", "HitRate", "Kosten C")
"""Die drei Zellen einer Zeile (Entwurf: `rowsFor`, `cells`)."""

_SUB_SEPARATOR = " · "
"""Trennzeichen der Unterzeile (Entwurf: `row.collection` + `row.statusLine`)."""

UNKNOWN_SORT_ERROR = "Unbekannter Sortierschluessel: "
"""Meldung des `ValueError` aus `in_order`; der abgelehnte Schluessel steht dahinter."""


# --- Sortierung (Entscheidung 3) ----------------------------------------------------------------

def in_order(
    view: viewmodel.ScanView, sort_key: str
) -> tuple[viewmodel.CandidateView, ...]:
    """Die Kandidaten in der verlangten Reihenfolge - exakte Modellwerte, kein Anzeigetext.

    Zuerst nach `index` (der Gleichstand bricht damit auf), dann stabil nach dem Schluessel:
    Pythons `sorted` erhaelt die Reihenfolge gleicher Werte auch mit `reverse=True`.

    Ein Schluessel, der in `layout.SORT_KEYS` nicht vorkommt, ist ein `ValueError` mit dem
    abgelehnten Schluessel und keine stille Vorbelegung auf EV: `webapp.route` weist ihn
    heute schon mit 400 ab, aber eine Vorbelegung hier verstecke jeden kuenftigen Aufrufer,
    der sich vertippt (Entscheidung 2: ein stillschweigend ignorierter Parameter versteckt
    einen Fehler).
    """
    by_index = sorted(view.candidates, key=lambda candidate: candidate.index)
    if sort_key == SORT_COST:
        return tuple(sorted(by_index, key=lambda candidate: candidate.c_total_cent))
    if sort_key == SORT_ROI:
        return tuple(sorted(by_index, key=lambda candidate: candidate.roi, reverse=True))
    if sort_key == SORT_EV:
        return tuple(sorted(by_index, key=lambda candidate: candidate.ev_exact, reverse=True))
    raise ValueError(f"{UNKNOWN_SORT_ERROR}{sort_key!r}")


# --- Kopf mit den drei Schaltern (Entscheidung 8) -----------------------------------------------

def _sort_links(active: str) -> str:
    """Die drei Sortierungen als Links; der aktive traegt `data-active="true"` und den Akzent.

    Wie ein Schalter aussieht, steht in `web/html.py` (`chip_attrs`): die Sortierschalter der
    Liste und die Schalter der Seitenleiste sind dasselbe Bedienelement und sollen nicht an
    zwei Stellen gefaerbt werden (14c4, P1).
    """
    return element(
        "div",
        "".join(
            text("a", label, (("href", sort_path(key)), *chip_attrs(key == active)))
            for key, label in SORT_OPTIONS
        ),
        (("style", STYLE_TAGS),),
    )


def _head(view: viewmodel.ScanView, active: str) -> str:
    """Ueberschrift mit der Anzahl aus dem Modell und den Sortierschaltern."""
    return element(
        "div",
        kicker(f"{HEAD}{_HEAD_SEPARATOR}{view.count_text}") + _sort_links(active),
        (("style", STYLE_HEAD),),
    )


# --- Eine Zeile (Entwurf: `rowsFor`, Festlegung D) ----------------------------------------------

def _row(candidate: viewmodel.CandidateView) -> str:
    """Nummer, Ziel-Outcome, Collection und Status, ROI, HitRate, Kosten - als ein Link.

    Seit Schritt 14d1 traegt die Zeile auch das Alter der Preisdaten und, wenn das Modell eine
    Stufe nennt, deren kurzes Wort (v7.1 #24). Die Markierung `data-price-age` sitzt an der
    Zeile als Ganzem: die Aussage gilt dem Kandidaten, nicht einem Wort in ihm. Ohne Stufe
    fehlt das Attribut, statt "keine Stufe" zu behaupten - wie `data-active` an einem
    Schalter, zu dem das Modell nichts sagt.
    """
    number = element(
        "div",
        text("div", str(candidate.index), (("class", "card-title"),)),
        (("style", STYLE_NUMBER),),
    )
    level = candidate.price_age_level
    title = element(
        "div",
        text("div", candidate.target_market_hash_name_text)
        + muted(
            _SUB_SEPARATOR.join(
                (candidate.collection, candidate.status, candidate.contract_type)
            )
        )
        + price_age_note(
            candidate.price_age_text, viewmodel.PRICE_AGE_SHORT.get(level)
        ),
        (("style", STYLE_TITLE),),
    )
    cells = "".join(
        metric(label, value)
        for label, value in zip(
            _CELL_LABELS,
            (candidate.roi_text, candidate.hitrate_text, candidate.c_total_text),
            strict=True,
        )
    )
    return element(
        "a",
        number + title + cells,
        (
            ("href", detail_path(candidate.index)),
            ("style", STYLE_LINK_ROW),
            *price_age_attrs(level),
        ),
    )


# --- Die Seite (Entscheidung 1) -----------------------------------------------------------------

def candidates(view: viewmodel.ScanView | None, sort_key: str) -> str:
    """Bildschirm 2: ohne Modell nur der Hinweis, sonst Kopf, Schalter und die Zeilen."""
    if view is None:
        return note_page(CANDIDATES_PATH, EMPTY_NOTE)
    rows = "".join(_row(candidate) for candidate in in_order(view, sort_key))
    if not rows:
        rows = text("p", EMPTY_NOTE)
    return page(
        CANDIDATES_PATH,
        element("section", _head(view, sort_key) + rows, (("class", "card elev-sm"),)),
    )
