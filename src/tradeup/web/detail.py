"""Schritt 14c2 - `web/detail.py`: Bildschirm 3 "Kandidaten-Detail".

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 5 (die Anzeigeliste ist die Spezifikation),
3.1 (`sell(o) = net(P25)`, `L(o)`), 3.2 (Beschaffungswege, `churn_cost`, T_beschaffung), 3.5
(geteilte Listings), 2.3 v7.1 #19 (`float_unknown`), v7.1 #24 (Stufe des Preisalters),
Anhang A1 (5er-Pfad nur Paper-Trading), `docs/TASKS.md` Zeilen 14c2 und 14c3 und der Entwurf
`design/Tradeup Scanner.dc.html` (Block `isDetail` mit `detailVals`) mit `design/README.md`.

Plan-Wortlaut, der hier umgesetzt wird
======================================

    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing-Link,
                    Weg
                  - Status: exakt (alle Floats bekannt) oder geplant (Float-Budget je offenem
                    Slot)
                  - Outcome-Tabelle: Skin, exakter outFloat_o, Wear, P(o), sell(o),
                    Gewinn/Verlust
                  - C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung, max_repeats,
                    Alter der Preisdaten
                  - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
                    Kandidaten steckt (siehe 3.5)

Signatur
========

    detail(view, candidate) -> str: die fertige Seite zu genau einem Kandidaten. `view` steht
    daneben, weil zwei Angaben am Scan haengen und nicht am Kandidaten: die Anzahl im Kopf und
    `budget_exhausted` (3.4). Welchen Kandidaten die Adresse meint, entscheidet `webapp.py`.

Entscheidungen des Teamleiters, die hier gelten (14c2)
======================================================

4.  Fuenf Teile, davon vier in diesem Schritt: §1 Inputs (Slot, Skin, Float mit `norm`, bei
    geplantem Slot das Float-Budget statt `norm`, Preis, Quelle, Fuss `C_in`, dazu die
    geteilten Listings aus 3.5); §2 Outcome-Tabelle (Skin/Wear, `outFloat`, `P(o)` als Bruch
    und als Prozent, `sell` mit `L`, effektiv, Gewinn/Verlust, Fuss `Σ P(o)` und `EV`); §3
    Beschaffung (genau die sieben Werte des Modells, NICHT die Kacheln `p` und "erwartete
    Kaeufe" und NICHT die Zeitleiste des Entwurfs); §4 Rechenweg (jede Zeile ein Modellwert).
    "§5 - Preisverlauf" ist 14f und kommt hier nicht vor, auch nicht als Platzhalter.
5.  Der Entwurf ist bei der Gebuehr irrefuehrend: er zeigt eine Gebuehrenzeile und rechnet sie
    in JavaScript nach. Nach 3.1 ist `sell(o) = net(P25)` - die exakte Gebuehrenformel steckt
    schon *in* `sell`, und P25 traegt das Modell nicht. Die Gebuehr steht darum als Text ohne
    Zahl, mit ihren params-Schluesseln (`fee_steam`, `fee_game`, `fee_min_cent`) und dem
    Hinweis, dass `sell` bereits netto ist.
6.  Ziel-Outcome ist das Outcome mit `skin_id == candidate.target_skin_id`. Findet sich keines,
    entfallen die drei Zeilen, die es braeuchte - "das letzte Outcome" des Entwurfs waere
    geraten (CLAUDE.md: nie schaetzen).
7.  Warnungen ausschliesslich aus Merkmalen, die das Modell traegt: ein Input mit `planned`,
    ein Outcome ohne `out_float`, ein Outcome mit `sell_cent == 0`, geteilte Listings (3.5),
    `paper_trading_only` (A1), `prob_sum != 1` (ein Fehler im Modell, der sichtbar sein muss),
    `budget_exhausted` des Scans und seit Schritt 14c3 `price_age_level` (v7.1 #24). Keine
    Warnung, die eine Schwelle braucht, die das Modell nicht traegt: die zwei Schwellen des
    Preisalters stehen in `params.yaml` und werden in `viewmodel.build` angewandt: hierher
    kommt die fertige Stufe, kein Alter zum Vergleichen (v7.1 #24). Ein Kandidat ohne Merkmal
    bekommt keinen Warnungsbereich, nicht einen leeren.
8.  Kein `float`, kein `Fraction`, das die Oberflaeche selbst rechnet, keine eigene
    Zahlenformatierung: angezeigt werden ausschliesslich die fertigen `*_text` des Modells
    (Entscheidung 8 aus 14b).
9.  Das Detail traegt "← Zurueck" auf die Liste; im Reiter ist "Kandidaten" aktiv.

Festlegungen dieses Moduls
==========================

F.  Eine Warnung ist ein Element mit `data-warning`; der Wert benennt das Merkmal des Modells,
    das sie ausgeloest hat. So ist ihre Anzahl pruefbar, ohne dass der Wortlaut festgeschrieben
    waere.
S.  Die Markierung eines geteilten Listings sitzt zusaetzlich an der betroffenen Input-Zeile
    (`data-shared`), nicht nur als Sammeltext unter der Tabelle: Nutzerfluss 5 verlangt die
    Markierung je Input-Listing. Verglichen werden dafuer zwei Felder des Modells
    (`InputView.listing_id` gegen `CandidateView.shared_listing_ids`) - gerechnet wird nichts.
E.  Slot-Nummern stehen als `str(slot)`; die auf zwei Stellen aufgefuellte Zahl des Entwurfs
    ("01") waere eine zweite Schreibweise.

Was der Entwurf verlangt und das Modell (`viewmodel.CandidateView`) heute nicht liefert
======================================================================================

Nichts davon wird hier gerechnet, geraten oder angezeigt; jeder Punkt hat einen Adressaten:

*   `p je Kauf` und "erwartete Kaeufe" (§3 des Entwurfs) - die Werte liegen im
    `procurement.WayA`-Objekt, das `search.Candidate` nicht traegt -> 14e.
*   Die Zeitleiste (`detail.timeline`) - Reihenfolge und Dauer der Schritte stehen weder im
    Modell noch im Plan -> 14e.
*   Ein Anzeigename fuer `marketplace` ("Steam Community Market") und fuer die Collection -
    angezeigt wird der rohe Wert, kein geratener Name -> 14e.
*   Der "Listing-Link" aus Nutzerfluss 5 - `InputView` traegt `listing_id` und `listing_text`,
    aber keine URL; eine Steam- oder CSFloat-Adresse waere hier erfunden (CLAUDE.md: nie
    schaetzen), die Weglassung bleibt also richtig. Eine URL gaebe es erst, wenn
    `search.SteamListing` bzw. `viewmodel.InputView` eine traegt; 14e fasst `search.py`
    ohnehin an. Bis dahin steht die Quelle als Text -> 14e.
*   `P25` als Zahl und die Gebuehrenzeile mit Betrag - `sell` ist bereits netto (3.1) -> 14f.
*   `detail.history`, das Diagramm und "§5 - Preisverlauf" -> 14f.

Abweichungen vom Entwurf (bewusst, nicht vertagt)
=================================================

Hier fehlt nichts am Modell; die Oberflaeche entscheidet anders als der Entwurf:

*   `inputHead` ("<k> von <n> Floats bekannt") wird nicht gezeigt: das waere eine Zaehlung,
    die die Oberflaeche selbst anstellte (Entscheidung 8: sie rechnet nichts). Dass ein Slot
    offen ist, sagt seine Zeile in §1 selbst.
*   Die Gebuehrenzeile steht als Text ohne Betrag (Entscheidung 5), die Kacheln `p` und
    "erwartete Kaeufe" und die Zeitleiste entfallen (Entscheidung 4), Slot-Nummern stehen
    ungefuellt (Festlegung E).

Zahlen im Modul
===============

Zwei, und beide sind keine Stellschraube:

*   `_PROB_SUM_EXACT = Fraction(1)` - die Zusicherung aus 2.1 ("Summen muessen exakt 1
    sein"), gegen die hier geprueft wird.
*   `outcome.sell_cent == 0` in `_warnings` - die 0 ist das Sentinel aus 3.1 ("fehlender
    Preis -> `sell = 0`"), gegen das hier verglichen wird, kein Betrag.

Die Stufe des Preisalters bringt keine dritte: sie kommt fertig aus dem Modell
(`candidate.price_age_level`), das Modul prueft nur, ob sie da ist, und schlaegt den Wortlaut
dazu in `_PRICE_AGE_MESSAGES` nach. Ein Alter wird hier nie gegen eine Schwelle gehalten
(v7.1 #24).

Beruehrte Annahmen aus Anhang A: A1 (Paper-Trading-Warnung am 5er-Kandidaten).
"""
from __future__ import annotations

from fractions import Fraction

from tradeup import viewmodel
from tradeup.web.html import (
    STYLE_COLUMNS,
    STYLE_HEAD,
    STYLE_LINE,
    STYLE_PANEL,
    STYLE_RIGHT,
    STYLE_ROW,
    STYLE_TAGS,
    STYLE_WARNING,
    element,
    kicker,
    metric,
    muted,
    text,
)
from tradeup.web.layout import CANDIDATES_PATH, EMPTY_NOTE, note_page, page

_PROB_SUM_EXACT = Fraction(1)
"""2.1: "Summen muessen exakt 1 sein" - jede andere Summe ist ein Fehler im Modell."""

BACK_LABEL = "← Zurück"
"""Der Weg von hier fuehrt auf die Liste (Entwurf: `goBack`, Entscheidung 9)."""

HEAD_INPUTS = "§1 — Inputs"
HEAD_OUTCOMES = "§2 — Outcome-Tabelle"
HEAD_PROCUREMENT = "§3 — Beschaffung"
HEAD_MATH = "§4 — Rechenweg"
HEAD_WARNINGS = "Warnungen"
"""Die Ueberschriften des Entwurfs, mit Gedankenstrich U+2014 wie in `web/overview.py`."""

_SEPARATOR = " · "
"""Trennzeichen der Kopfzeilen (Entwurf: `head1`, `head2`)."""

_INPUT_COLUMNS = ("#", "Skin", "float", "Preis", "Quelle")
"""Spalten von §1 (Entwurf)."""

_OUTCOME_COLUMNS = ("Skin / Wear", "outFloat", "P(o)", "sell / L", "G/V")
"""Spalten von §2 (Entwurf)."""

_PROB_SUM_LABEL = "Σ P(o)"
"""Fuss von §2 (Entwurf)."""

_SHARED_LABEL = "Geteilte Listings (3.5): "
"""Fuss von §1 (Entwurf: `detail.shared`)."""

_SHARED_MARK = "3.5"
"""Wert von `data-shared` und sichtbare Markierung der Zeile (Festlegung S)."""

_FEE_NOTE = (
    "Gebühr stückweise mit Mindestgebühr — params: fee_steam, fee_game, fee_min_cent. "
    "sell(o) = net(P25) ist bereits netto; die Gebühr steckt darin, P25 selbst trägt das "
    "Modell nicht."
)
"""Entscheidung 5: die Formel steht als Text, ohne Zahl und ohne Nachrechnen."""

_WARNING_PLANNED = "planned"
_WARNING_FLOAT_UNKNOWN = "float_unknown"
_WARNING_NO_PRICE = "sell_zero"
_WARNING_SHARED = "shared_listing"
_WARNING_PAPER = "paper_trading"
_WARNING_PROB_SUM = "prob_sum"
_WARNING_BUDGET = "budget_exhausted"
"""Werte von `data-warning` (Festlegung F): das Merkmal, das die Warnung ausgeloest hat."""

_PRICE_AGE_MESSAGES = {
    viewmodel.PRICE_AGE_NOTICE: (
        "Hinweis: der Preis des Ziel-Outcomes ist {age} — Schwelle price_age_notice_min "
        "erreicht; ein Scan würde ihn jetzt neu holen (#24). sell(o) und EV bleiben "
        "unverändert."
    ),
    viewmodel.PRICE_AGE_WARN: (
        "Warnung: der Preis des Ziel-Outcomes ist {age} — Schwelle price_age_warn_min "
        "erreicht; er ist älter als die Haltefrist, die er bewerten soll (#24). sell(o) und "
        "EV bleiben unverändert."
    ),
}
"""Je Stufe des Modells ein Wortlaut (v7.1 #24); das Alter selbst kommt als `price_age_text`.

`data-warning` traegt die Stufe selbst - so sind die beiden Stufen maschinell zu
unterscheiden, und der Wert benennt wie bei den anderen Warnungen das Merkmal des Modells
(Festlegung F). Unterhalb der ersten Schwelle traegt der Kandidat keine Stufe und es gibt
keine Zeile; ohne Cache-Eintrag ebenso wenig, dort bleibt es beim Geviertstrich.
"""


# --- Kopf (Entwurf: `head1`, `head2`, `detail.metrics`) -----------------------------------------

def _head(view: viewmodel.ScanView, candidate: viewmodel.CandidateView) -> str:
    """Zurueck-Link, Nummer, Ziel-Outcome und die beiden Kopfzeilen des Entwurfs."""
    head1 = _SEPARATOR.join(
        (
            candidate.collection,
            f"Ziel-Wear {candidate.target_wear}",
            candidate.contract_type,
        )
    )
    head2 = _SEPARATOR.join(
        (
            f"Weg {candidate.way}",
            f"T_beschaffung {candidate.t_days_text} Tage",
            f"max_repeats {candidate.max_repeats_text}",
            f"Preisdaten {candidate.price_age_text}",
        )
    )
    tags = [candidate.status, candidate.contract_type]
    if candidate.paper_trading_only:
        tags.append(candidate.paper_trading_text)
    return element(
        "div",
        element(
            "div",
            element(
                "div",
                text("a", BACK_LABEL, (("href", CANDIDATES_PATH), ("class", "tag tag-neutral")))
                + kicker(f"Kandidat {candidate.index} von {view.count_text}"),
                (("style", STYLE_TAGS),),
            )
            + text("h4", candidate.target_market_hash_name_text)
            + muted(head1)
            + muted(head2),
        )
        + element(
            "div",
            "".join(text("span", label, (("class", "tag tag-outline"),)) for label in tags),
            (("style", STYLE_TAGS),),
        ),
        (("style", STYLE_HEAD),),
    )


def _metrics(candidate: viewmodel.CandidateView) -> str:
    """Die Kachelzeile des Entwurfs: ROI, EV, HitRate, C_in, churn_cost, C_total."""
    return element(
        "section",
        metric("ROI", candidate.roi_text, f"exakt {candidate.roi_exact_text}")
        + metric("EV", candidate.ev_text, f"exakt {candidate.ev_exact_text}")
        + metric("HitRate", candidate.hitrate_text, f"exakt {candidate.hitrate_exact_text}")
        + metric("C_in", candidate.c_in_text)
        + metric("churn_cost", candidate.churn_cost_text)
        + metric("C_total", candidate.c_total_text),
        (("style", STYLE_ROW),),
    )


# --- Warnungen (Entscheidung 7, Festlegung F) ---------------------------------------------------

def _warnings(
    view: viewmodel.ScanView, candidate: viewmodel.CandidateView
) -> tuple[tuple[str, str], ...]:
    """Je Merkmal des Modells eine Warnung - und keine, fuer die es kein Merkmal gibt."""
    found: list[tuple[str, str]] = []
    if any(entry.planned for entry in candidate.inputs):
        found.append(
            (
                _WARNING_PLANNED,
                (
                    f"Status {candidate.status}: Float-Budget "
                    f"{candidate.float_budget_text} je offenem Slot (3.2, Weg A). "
                    "Die offenen Slots sind noch nicht gekauft."
                ),
            )
        )
    for outcome in candidate.outcomes:
        if outcome.out_float is None:
            found.append(
                (
                    _WARNING_FLOAT_UNKNOWN,
                    (
                        f"{outcome.market_hash_name_text}: {outcome.out_float_text} — "
                        "ohne Float-Range entfällt outFloat_o (2.3); geschätzt wird nichts."
                    ),
                )
            )
    for outcome in candidate.outcomes:
        if outcome.sell_cent == 0:
            found.append(
                (
                    _WARNING_NO_PRICE,
                    (
                        f"{outcome.market_hash_name_text}: sell {outcome.sell_text} — kein "
                        "Preis bekannt oder zu wenig Volumen (3.1). EV ist insoweit "
                        "pessimistisch."
                    ),
                )
            )
    level = candidate.price_age_level
    if level is not None:
        found.append((level, _PRICE_AGE_MESSAGES[level].format(age=candidate.price_age_text)))
    if candidate.shared_listing_ids:
        found.append(
            (
                _WARNING_SHARED,
                (
                    f"{_SHARED_LABEL}{candidate.shared_text} — dasselbe Listing steckt in "
                    "einem anderen angezeigten Kandidaten; es gehört nur einem (3.5)."
                ),
            )
        )
    if candidate.paper_trading_only:
        found.append(
            (
                _WARNING_PAPER,
                f"{candidate.paper_trading_text}: der 5er-Pfad ist nicht in-game verifiziert.",
            )
        )
    if candidate.prob_sum != _PROB_SUM_EXACT:
        found.append(
            (
                _WARNING_PROB_SUM,
                (
                    f"{_PROB_SUM_LABEL} = {candidate.prob_sum_text} statt 1 — die "
                    "Wahrscheinlichkeiten des Modells sind unvollständig (2.1)."
                ),
            )
        )
    if view.budget_exhausted:
        found.append(
            (
                _WARNING_BUDGET,
                (
                    f"Budget aufgebraucht: {view.budget_exhausted_text} — der Scan hat "
                    "nicht alles geholt, was er brauchte (3.4)."
                ),
            )
        )
    return tuple(found)


def _warning_section(warnings: tuple[tuple[str, str], ...]) -> str:
    """Der Bereich "Warnungen"; ohne Merkmal gibt es ihn nicht (Entscheidung 7).

    Die Zeile ist das Raster des Entwurfs (`STYLE_WARNING`): Ausrufezeichen in fester Spalte,
    Text daneben. `STYLE_LINE` waere hier falsch - er stellt "Bezeichnung links, Wert rechts"
    und schoebe den Warnungstext an den rechten Rand (14c4, P2).
    """
    if not warnings:
        return ""
    lines = "".join(
        element(
            "div",
            text("span", "!") + text("span", message),
            (("data-warning", kind), ("style", STYLE_WARNING)),
        )
        for kind, message in warnings
    )
    return element(
        "section", text("h6", HEAD_WARNINGS) + lines, (("class", "card elev-sm"),)
    )


# --- §1 Inputs (Nutzerfluss 5, Festlegung S) ----------------------------------------------------

def _input_row(
    candidate: viewmodel.CandidateView, entry: viewmodel.InputView, shared: frozenset[str]
) -> str:
    """Slot, Skin, Float mit `norm` (oder Budget), Preis, Quelle - und die 3.5-Markierung."""
    is_shared = entry.listing_id in shared
    below = (
        f"Budget {candidate.float_budget_text}" if entry.planned else f"norm {entry.norm_text}"
    )
    source = text("div", f"{entry.marketplace}{_SEPARATOR}{entry.listing_text}")
    if is_shared:
        source += muted(f"geteilt{_SEPARATOR}{_SHARED_MARK}")
    return element(
        "tr",
        text("td", str(entry.slot))
        + text("td", entry.skin_name_text)
        + element("td", text("div", entry.float_text) + muted(below))
        + text("td", entry.price_text, (("style", STYLE_RIGHT),))
        + element("td", source),
        (("data-shared", _SHARED_MARK if is_shared else None),),
    )


def _inputs_section(candidate: viewmodel.CandidateView) -> str:
    """§1: eine Zeile je Input, darunter `C_in` und die geteilten Listings (3.5)."""
    shared = frozenset(candidate.shared_listing_ids)
    table = element(
        "table",
        element("thead", element("tr", "".join(text("th", label) for label in _INPUT_COLUMNS)))
        + element(
            "tbody",
            "".join(_input_row(candidate, entry, shared) for entry in candidate.inputs),
        ),
        (("class", "table"),),
    )
    foot = element(
        "div",
        kicker("C_in") + text("div", candidate.c_in_text, (("class", "card-title"),)),
        (("style", STYLE_HEAD),),
    )
    return element(
        "section",
        text("h6", HEAD_INPUTS)
        + table
        + foot
        + muted(f"{_SHARED_LABEL}{candidate.shared_text}"),
        (("class", "card elev-sm"), ("style", STYLE_PANEL)),
    )


# --- §2 Outcome-Tabelle (Nutzerfluss 5) ---------------------------------------------------------

def _outcome_row(outcome: viewmodel.OutcomeView) -> str:
    """Skin/Wear, outFloat, P(o) als Bruch und Prozent, sell mit L, effektiv, G/V."""
    return element(
        "tr",
        element(
            "td",
            text("div", outcome.market_hash_name_text) + muted(outcome.wear_text),
        )
        + text("td", outcome.out_float_text)
        + element(
            "td",
            text("div", outcome.prob_text) + muted(outcome.prob_percent_text),
        )
        + element(
            "td",
            text("div", outcome.effective_sell_text)
            + muted(f"{outcome.sell_text}{_SEPARATOR}L {outcome.discount_percent_text}"),
            (("style", STYLE_RIGHT),),
        )
        + text("td", outcome.profit_text, (("style", STYLE_RIGHT),)),
    )


def _outcomes_section(candidate: viewmodel.CandidateView) -> str:
    """§2 mit dem Fuss aus `Σ P(o)` und `EV` (Entscheidung 4)."""
    foot = element(
        "tfoot",
        element(
            "tr",
            text("td", _PROB_SUM_LABEL)
            + text("td", candidate.prob_sum_text)
            + element("td", "")
            + text("td", "EV", (("style", STYLE_RIGHT),))
            + text("td", candidate.ev_text, (("style", STYLE_RIGHT),)),
        ),
    )
    table = element(
        "table",
        element("thead", element("tr", "".join(text("th", label) for label in _OUTCOME_COLUMNS)))
        + element("tbody", "".join(_outcome_row(outcome) for outcome in candidate.outcomes))
        + foot,
        (("class", "table"),),
    )
    return element(
        "section",
        text("h6", HEAD_OUTCOMES) + table,
        (("class", "card elev-sm"), ("style", STYLE_PANEL)),
    )


# --- §3 Beschaffung (3.2; genau die sieben Werte des Modells) -----------------------------------

def _procurement_section(candidate: viewmodel.CandidateView) -> str:
    """Weg, Status, C_in, churn_cost, C_total, T_beschaffung, max_repeats - sonst nichts."""
    values = (
        ("Weg", candidate.way),
        ("Status", candidate.status),
        ("C_in", candidate.c_in_text),
        ("churn_cost", candidate.churn_cost_text),
        ("C_total", candidate.c_total_text),
        ("T_beschaffung", candidate.t_days_text),
        ("max_repeats", candidate.max_repeats_text),
    )
    return element(
        "section",
        text("h6", HEAD_PROCUREMENT)
        + element(
            "div",
            "".join(metric(label, value) for label, value in values),
            (("style", STYLE_ROW),),
        ),
        (("class", "card elev-sm"), ("style", STYLE_PANEL)),
    )


# --- §4 Rechenweg (Entscheidungen 4, 5 und 6) ---------------------------------------------------

def _target_outcome(candidate: viewmodel.CandidateView) -> viewmodel.OutcomeView | None:
    """Das Outcome zum Ziel-Skin; gibt es keines, entfaellt seine Zeile (Entscheidung 6)."""
    for outcome in candidate.outcomes:
        if outcome.skin_id == candidate.target_skin_id:
            return outcome
    return None


def _math_section(candidate: viewmodel.CandidateView) -> str:
    """Die Kette des Ziel-Outcomes; jede Zeile ein Wert des Modells, keine Rechnung."""
    target = _target_outcome(candidate)
    lines: list[tuple[str, str]] = []
    if target is not None:
        lines.append(
            (f"sell(o) — Ziel-Outcome {target.market_hash_name_text}", target.sell_text)
        )
        lines.append(
            (
                f"L = Liquiditätsabschlag {target.discount_percent_text} → effektiv",
                target.effective_sell_text,
            )
        )
    lines.append(("EV = Σ P(o) · effektiv", candidate.ev_text))
    lines.append(("EV exakt", candidate.ev_exact_text))
    lines.append(("C_total = C_in + churn_cost", candidate.c_total_text))
    lines.append(("ROI = EV / C_total − 1", candidate.roi_text))
    lines.append(("ROI exakt", candidate.roi_exact_text))
    return element(
        "section",
        text("h6", HEAD_MATH)
        + "".join(
            element(
                "div",
                text("span", expr) + text("span", value, (("class", "card-title"),)),
                (("style", STYLE_LINE),),
            )
            for expr, value in lines
        )
        + muted(_FEE_NOTE),
        (("class", "card elev-sm"), ("style", STYLE_PANEL)),
    )


# --- Die Seite (Entscheidung 9) -----------------------------------------------------------------

def empty() -> str:
    """Ohne Scan zeigt auch das Detail die leere Anzeige der Uebersicht, keinen Fehler."""
    return note_page(CANDIDATES_PATH, EMPTY_NOTE)


def detail(view: viewmodel.ScanView, candidate: viewmodel.CandidateView) -> str:
    """Bildschirm 3: Kopf, Kacheln, Warnungen, §1 bis §4 - alles zu genau einem Kandidaten."""
    sections = element(
        "div",
        _inputs_section(candidate)
        + _outcomes_section(candidate)
        + _procurement_section(candidate)
        + _math_section(candidate),
        (("style", STYLE_COLUMNS),),
    )
    return page(
        CANDIDATES_PATH,
        element("section", _head(view, candidate), (("class", "card elev-sm"),))
        + _metrics(candidate)
        + _warning_section(_warnings(view, candidate))
        + sections,
    )
