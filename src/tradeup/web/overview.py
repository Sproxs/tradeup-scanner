"""Schritt 14c1/14c2 - `web/overview.py`: Bildschirm 1 "Uebersicht" (aus `webapp.py` herausgeloest).

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4, Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeilen 14b, 14c1 und 14c2 und der Entwurf `design/Tradeup Scanner.dc.html`
(Bildschirm 1, "Uebersicht") mit `design/README.md`.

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

Signatur
========

    overview(view, now) -> str: die fertige Seite. `view` ist die `viewmodel.ScanView` des
    letzten Scans oder `None`; `now` ist die Uhr (eine Funktion, siehe Festlegung D). Der
    Zustand der App (`webapp.AppState`) bleibt draussen: dieses Modul rendert, es haelt nichts.

Entscheidungen des Teamleiters, die hier gelten (14b)
====================================================

3.  Ohne Ergebnis (`view is None`) rendert die Uebersicht einen leeren Zustand mit Hinweis,
    keinen Fehler. Das Ausloesen eines Scans kommt in 14d2.
5.  Inhalt nach dem Entwurf: Kopfzeile, Statuszeile (Anfragen je Scan, Budget, Letzter Scan,
    Universum), "§1 - Bester Kandidat", "§2 - Kandidaten" als Tabelle, "§4 - Nicht gescannt
    (3.4)" und die Seitenleiste "Auftrag"/"Filter". Die Seitenleiste ist ein Formular, das
    noch nichts abschickt; der Knopf ist abgeschaltet.
6.  Nicht in 14b: "§3" (14e), Kandidatenliste und Detail (`web/candidates.py`,
    `web/detail.py`, 14c2), Scan-Ausloesung und
    Fortschritt (14d2), Preisverlauf und Params-Bildschirm (14f). Keine Platzhalter fuer
    Dinge, deren Form noch nicht feststeht.
7.  Die Bankroll-Warnung (Anhang C) wird angezeigt, wenn das Modell sie traegt. Die Schwelle
    rechnet die Weboberflaeche nicht. `ScanView` traegt heute weder Bankroll noch Warnung -
    darum steht in der Seitenleiste der Geviertstrich und es erscheint keine Warnung.
8.  Kein `float`, nirgends, und keine eigene Zahlenformatierung: alle Anzeigewerte kommen
    fertig aus `viewmodel` (`*_text`).

Festlegungen
============

C.  Die Auswahlliste der Wear-Stufen kommt aus `wear.ORDER` (das seinerseits `params.yaml`
    liest); welche davon aktiv sind, sagt allein das Modell (`view.target_wears`). Die
    Collections des Universums sind kein Schalter - das Modell kennt keine Auswahl, nur die
    gescannte Menge (3.4); sie stehen darum ohne `data-active`. Wie ein Zustand am Element
    steht, sagt `web/html.py` (`tag_chip`).
D.  (korrigiert vom Teamleiter; zugleich Korrektur K2; Schreibweise seit 14c4 aus
    `viewmodel.age_text`) "Letzter Scan" zeigt das Alter des Scans in ganzen Minuten -
    unter einer Stunde wie im Entwurf ("3 min"), darueber lesbar zerlegt
    ("2 d 16 h 30 min") -, mit dem genauen Zeitpunkt
    (`generated_at.isoformat(timespec="minutes")`) als `title`. Das Alter haengt vom Zeitpunkt
    des Aufrufs ab, nicht vom Scan: es gehoert damit in die Weboberflaeche und nicht ins
    Modell. Die Uhr wird hereingereicht (`webapp.AppState.now`, Vorbelegung
    `datetime.now(UTC)`), im Test gestellt. `viewmodel.py` bleibt dafuer unberuehrt. Laeuft
    die Uhr hinter den Scan zurueck, zeigt die Zeile das negative Alter, wie es ist - eine auf
    0 geschobene Anzeige wuerde eine kaputte Uhr verstecken. Ohne Scan wird die Uhr nicht
    gelesen: die leere Seite kennt kein Alter.
E.  Traegt das Modell einen Wert der Seitenleiste nicht (ROI_min, StatTrak, Bankroll), steht
    dort `viewmodel.EM_DASH` - nie eine 0 (CLAUDE.md: eine 0 waere eine Aussage). Aus
    demselben Grund steht am besten Kandidaten `C_in` statt der Zeile "C_in + churn" des
    Entwurfs: `churn_cost` waere im Szenario "0,00 €" und damit eine Aussage ueber Kosten,
    die die Uebersicht nicht trifft; die Churn-Kosten stehen im Detail (14c2).
F.  Ohne Scan (`view is None`) erscheint `EMPTY_NOTE` und weder Statuszeile noch Kandidat noch
    Zahlen - auch keine Seitenleiste, denn ohne Scan gibt es keinen Auftrag, den sie zeigen
    koennte. Ein Scan ohne Kandidaten zeigt Statuszeile, Seitenleiste und "§4", aber ebenfalls
    den Hinweis statt eines besten Kandidaten.
G.  Das Markup folgt dem Entwurf in Ueberschriften, Reihenfolge und Spalten; die Klassen,
    Farbtoken und Inline-Stile stehen in `web/html.py`.
H.  (14c2, Entscheidung 9) Die Zeilen von "§2 - Kandidaten" verlinken auf das Detail; der
    Link sitzt am Namen des Ziel-Outcomes und nicht um die Zeile, weil ein `<a>` keine `<tr>`
    umschliessen darf. Sortiert wird hier weiterhin nicht: die Reihenfolge kommt aus dem
    Modell (EV absteigend), und `?sort=...` bleibt auf diesem Bildschirm ohne Wirkung
    (Entscheidung B4 des Teamleiters, zugesichert von
    `test_step14b_query_is_accepted_but_unused_in_this_step`). Die Liste (`web/candidates.py`)
    weist einen unbekannten Parameter dagegen mit 400 ab - der Unterschied ist gewollt.

Was der Entwurf verlangt und das Modell (`viewmodel.ScanView`) heute nicht liefert
=================================================================================

Nichts davon wird hier gerechnet oder geraten; wo der Entwurf einen Wert zeigt, steht der
Geviertstrich, sonst fehlt das Bedienelement:

*   `roiMinText` (Seitenleiste "ROI_min", "min ..." am ROI des besten Kandidaten) -> 14e.
*   `statTrakState` ("StatTrak ja/nein" aus Nutzerfluss 1) -> 14e.
*   `bankrollEuro` und `bankrollWarning` (Anhang C) -> 14e.
*   `collectionOptions` mit Klartextnamen ("The Dust 2 Collection"); angezeigt wird die Id,
    kein geratener Name -> 14e.
*   `rejected`/"§3 - Von Filter 4 verworfen" -> 14e.
*   Das "…" der Kacheln waehrend eines laufenden Scans (Entwurf: `s.scanning`) -> 14d2; heute
    kennt die Seite keinen laufenden Scan, sondern nur ein Ergebnis.

Nachtrag Schritt 14d1 (Nenner und Altersstufe)
==============================================

Der Nenner des Anfragebudgets steht jetzt da: die Kachel "Anfragen je Scan" zeigt
`view.requests_budget_text` ("<verbraucht> / <Nenner>", Entwurf "184 / 600"), die Kachel
heisst wie im Entwurf "Budget" und zeigt den Zustand im Wortlaut des Entwurfs
(`view.budget_state_text`). Beide Texte kommen fertig aus dem Modell; die Zahl selbst stammt
aus dem Budget, das der Scan benutzt hat (`BuildResult.requests_limit`) - hier wird nichts
nachgerechnet und `params.yaml` nicht gelesen (Entscheidung 8). Ist der Nenner unbekannt,
steht dort der Geviertstrich und keine geratene Zahl.

Dazu die Stufe des Preisalters (v7.1 #24) an zwei Stellen dieses Bildschirms: am besten
Kandidaten (§1) und je Zeile der Tabelle (§2). Sie steht als `data-price-age` mit der Stufe
des Modells daran und sichtbar als das kurze Wort dazu (`viewmodel.PRICE_AGE_SHORT`); der
lange Satz (`PRICE_AGE_MESSAGES`) gehoert in den Warnungsblock des Details und steht hier
nicht. Unterhalb der ersten Schwelle und ohne Cache-Eintrag erscheint keine Stufe - das
Attribut fehlt dann ganz, statt "keine Stufe" zu behaupten. In §2 sitzt die Markierung am
`<tr>` und nicht am Link: die Zeile als Ganzes traegt die Aussage, und ein `<a>` darf keine
Tabellenzeile umschliessen (Festlegung H). Dieselbe Zeile in der Liste
(`web/candidates.py`) traegt sie ebenso - ein Bildschirm, der weniger zeigt als der andere,
waere der unzuverlaessigere von beiden. An Rechnung und Reihenfolge aendert die Stufe nichts.

Zahlen im Modul
===============

Ausser der strukturellen 1 in `timedelta(minutes=1)` (eine Minute als Einheit des Alters, wie
in `viewmodel`) steht im Modul keine Zahl. Die Schreibweise des Alters liegt seit 14c4 in
`viewmodel.age_text`; hier bleibt allein die Umrechnung der Zeitspanne in Minuten.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from tradeup import viewmodel, wear
from tradeup.web.html import (
    CLASS_CHIP_OFF,
    OFF,
    ON,
    STYLE_BIG,
    STYLE_COLUMNS,
    STYLE_HEAD,
    STYLE_HERO,
    STYLE_NARROW,
    STYLE_RIGHT,
    STYLE_ROW,
    STYLE_TAGS,
    STYLE_WIDE,
    element,
    entry,
    kicker,
    metric,
    muted,
    pair,
    price_age_attrs,
    price_age_note,
    status_cell,
    tag_chip,
    text,
)
from tradeup.web.layout import EMPTY_NOTE, OVERVIEW_PATH, detail_path, note_page, page

_MINUTE = timedelta(minutes=1)
"""Einheit des Scan-Alters (Festlegung D); dieselbe Einheit wie im Alter der Preisdaten."""


def _params_wears() -> tuple[str, ...]:
    """Die Wear-Stufen der Auswahlliste (Festlegung C); `wear.ORDER` liest `params.yaml`."""
    return tuple(wear.ORDER)


# --- Statuszeile (Entwurf: `statusCells`, Festlegung D) -----------------------------------------

def _scan_age_text(view: viewmodel.ScanView, now: datetime) -> str:
    """Alter des Scans in ganzen Minuten zum Zeitpunkt des Aufrufs (Festlegung D).

    Geschrieben wird es von `viewmodel.age_text`: dasselbe Format wie am Alter der
    Preisdaten, damit auf einer Seite nicht zwei Schreibweisen desselben Wertes stehen
    (14c4). Hier bleibt nur die Umrechnung der Zeitspanne in Minuten.
    """
    return viewmodel.age_text((now - view.generated_at) // _MINUTE)


def _status_row(view: viewmodel.ScanView, now: datetime) -> str:
    """Anfragen je Scan, Budget, Letzter Scan, Universum (3.4).

    Seit 14d1 steht in der ersten Kachel "<verbraucht> / <Nenner>" (Entwurf: "184 / 600") und
    in der zweiten der Zustand im Wortlaut des Entwurfs ("nicht aufgebraucht"). Beide Texte
    kommen fertig aus dem Modell (Entscheidung 8): zusammengesetzt wird hier nichts.
    """
    return element(
        "section",
        status_cell("Anfragen je Scan", view.requests_budget_text)
        + status_cell("Budget", view.budget_state_text)
        + status_cell(
            "Letzter Scan",
            _scan_age_text(view, now),
            view.generated_at.isoformat(timespec="minutes"),
        )
        + status_cell("Universum", view.collection_count_text),
        (("style", STYLE_ROW),),
    )


def _price_age(candidate: viewmodel.CandidateView, marked: bool) -> str:
    """Das Alter der Preisdaten mit der Stufe (v7.1 #24, Schritt 14d1).

    Das kurze Wort zur Stufe kommt aus dem Modell (`viewmodel.PRICE_AGE_SHORT`), nicht von
    hier; ohne Stufe gibt es keines. `marked` sagt, ob die Markierung an dieser Zeile selbst
    sitzt (§1) oder an der Zeile, die sie enthaelt (§2, dort am `<tr>`).
    """
    level = candidate.price_age_level
    attrs = price_age_attrs(level) if marked else ()
    return price_age_note(
        candidate.price_age_text, viewmodel.PRICE_AGE_SHORT.get(level), attrs
    )


# --- §1 Bester Kandidat (Nutzerfluss 5) ---------------------------------------------------------

def _best_head(best: viewmodel.CandidateView) -> str:
    """Collection, Ziel-Outcome, Status/Weg/Contract als Tags (Entwurf: `top`)."""
    tags = [best.status, f"Weg {best.way}", best.contract_type]
    if best.paper_trading_only:
        tags.append(best.paper_trading_text)
    return element(
        "div",
        kicker(best.collection)
        + text("h4", best.target_market_hash_name_text)
        + element(
            "div",
            "".join(text("span", label, (("class", "tag tag-outline"),)) for label in tags),
            (("style", STYLE_TAGS),),
        ),
        (),
    )


def _best_roi(best: viewmodel.CandidateView) -> str:
    """Die grosse ROI-Zahl des Entwurfs, daneben der exakte Bruch und `min` (ROI_min: 14e)."""
    return element(
        "div",
        kicker("ROI")
        + text("div", best.roi_text, (("style", STYLE_BIG),))
        + text("div", f"exakt {best.roi_exact_text} · min {viewmodel.EM_DASH}"),
        (("style", STYLE_RIGHT),),
    )


def _best_section(view: viewmodel.ScanView) -> str:
    """"§1 - Bester Kandidat"; ohne Kandidat steht hier der Hinweis (Festlegung F)."""
    best = view.best
    head = element(
        "div",
        text("h6", "§1 — Bester Kandidat")
        + muted(f"{view.count_text} Kandidaten · sortiert nach EV"),
        (("style", STYLE_HEAD),),
    )
    if best is None:
        return element("section", head + text("p", EMPTY_NOTE), (("class", "card elev-sm"),))
    hero = element(
        "div",
        element("div", _best_head(best) + _best_roi(best), (("style", STYLE_HEAD),)),
        (("style", STYLE_HERO),),
    )
    metrics = element(
        "div",
        metric("EV", best.ev_text, f"exakt {best.ev_exact_text}")
        + metric("HitRate", best.hitrate_text, "Outcomes über C_total")
        + metric("C_total", best.c_total_text, f"C_in {best.c_in_text}")
        + metric("Contract", f"Weg {best.way}", best.contract_type),
        (("style", STYLE_ROW),),
    )
    footer = muted(
        f"T_beschaffung {best.t_days_text} Tage · max_repeats {best.max_repeats_text}"
    ) + _price_age(best, marked=True)
    return element("section", head + hero + metrics + footer, (("class", "card elev-sm"),))


# --- §2 Kandidaten (Entwurf: Tabelle) -----------------------------------------------------------

def _candidate_row(candidate: viewmodel.CandidateView) -> str:
    """Eine Zeile der Tabelle: Nr, Ziel-Outcome, ROI, HitRate, Kosten C.

    Der Name des Ziel-Outcomes ist zugleich der Link auf das Detail (Entscheidung 9 zu 14c2,
    Festlegung D): in einer Tabelle darf ein `<a>` keine `<tr>` umschliessen, der Link steht
    darum *in* der Zeile und nicht um sie herum.
    """
    target = (
        text(
            "a",
            candidate.target_market_hash_name_text,
            (("href", detail_path(candidate.index)),),
        )
        + muted(
            f"{candidate.collection} · Weg {candidate.way} · {candidate.status}"
            f" · EV {candidate.ev_text}"
        )
        + _price_age(candidate, marked=False)
    )
    return element(
        "tr",
        text("td", str(candidate.index))
        + element("td", target)
        + text("td", candidate.roi_text, (("style", STYLE_RIGHT),))
        + text("td", candidate.hitrate_text, (("style", STYLE_RIGHT),))
        + text("td", candidate.c_total_text, (("style", STYLE_RIGHT),)),
        price_age_attrs(candidate.price_age_level),
    )


def _candidate_section(view: viewmodel.ScanView) -> str:
    """"§2 - Kandidaten"; die Reihenfolge kommt aus dem Modell, sortiert wird hier nicht."""
    head = "".join(
        text("th", label)
        for label in ("Nr", "Ziel-Outcome", "ROI", "HitRate", "Kosten C")
    )
    body = "".join(_candidate_row(candidate) for candidate in view.candidates)
    table = element(
        "table",
        element("thead", element("tr", head)) + element("tbody", body),
        (("class", "table"),),
    )
    return element(
        "section",
        text("h6", "§2 — Kandidaten") + table,
        (("class", "card elev-sm"),),
    )


# --- §4 Nicht gescannt (3.4) --------------------------------------------------------------------

def _skipped_section(view: viewmodel.ScanView) -> str:
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    entries = "".join(entry(item.market_hash_name, item.reason) for item in view.skipped)
    return element(
        "section",
        text("h6", "§4 — Nicht gescannt (3.4)") + entries,
        (("class", "card elev-sm"),),
    )


# --- Seitenleiste Auftrag/Filter (Nutzerfluss 1) ------------------------------------------------

def _sidebar(view: viewmodel.ScanView) -> str:
    """Der Auftrag aus Schritt 1; was das Modell nicht traegt, ist ein Geviertstrich (E)."""
    order = (
        text("h6", "Auftrag")
        + pair("C_max je Contract", view.c_max_text)
        + text(
            "button",
            "Scan starten",
            (("class", "btn btn-primary btn-block"), ("type", "button"), ("disabled", "disabled")),
        )
        + muted("Der Scan wird in Schritt 14d2 ausgelöst.")
    )
    wears = element(
        "div",
        "".join(
            tag_chip(stage, stage in view.target_wears) for stage in _params_wears()
        ),
        (("style", STYLE_TAGS),),
    )
    collections = element(
        "div",
        "".join(
            text("span", collection, (("class", CLASS_CHIP_OFF),))
            for collection in view.collection_ids
        ),
        (("style", STYLE_TAGS),),
    )
    filters = (
        text("h6", "Filter")
        + pair("HR_min", view.hitrate_min_text)
        + pair("ROI_min", viewmodel.EM_DASH)
        + kicker("Ziel-Wear")
        + wears
        + kicker("Collections im Universum")
        + collections
        + kicker("Optionen")
        + element(
            "div",
            tag_chip(f"5er-Gold-Pfad · {ON if view.include_gold else OFF}", view.include_gold)
            + tag_chip(f"StatTrak zulassen · {viewmodel.EM_DASH}", None),
            (("style", STYLE_TAGS),),
        )
        + pair("Bankroll (nur Warnung)", viewmodel.EM_DASH)
    )
    return element(
        "aside",
        element("form", order + filters, (("class", "card elev-sm"),)),
        (("style", STYLE_NARROW),),
    )


# --- Die Seite (Entscheidung 5, Festlegung F) ---------------------------------------------------

def overview(view: viewmodel.ScanView | None, now: Callable[[], datetime]) -> str:
    """Bildschirm 1: ohne Modell nur der Hinweis, sonst Statuszeile, §1, §2, §4, Seitenleiste.

    `now` kommt als Funktion und nicht als Zeitpunkt herein: ohne Scan gibt es kein Alter, und
    dann wird die Uhr auch nicht gelesen (Festlegung D).
    """
    if view is None:
        return note_page(OVERVIEW_PATH, EMPTY_NOTE)
    columns = element(
        "div",
        element(
            "div",
            _best_section(view) + _candidate_section(view) + _skipped_section(view),
            (("style", STYLE_WIDE),),
        )
        + _sidebar(view),
        (("style", STYLE_COLUMNS),),
    )
    return page(OVERVIEW_PATH, _status_row(view, now()) + columns)
