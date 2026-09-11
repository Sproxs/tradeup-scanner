"""Schritt 14c1/14c2/14d3 - `web/overview.py`: Bildschirm 1 "Uebersicht".

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritte 1 und 5, 3.4, Anhang C (Bankroll-Warnung),
`docs/TASKS.md` Zeilen 14b, 14c1, 14c2, 14d1 und 14d3 und der Entwurf
`design/Tradeup Scanner.dc.html` (Bildschirm 1, "Uebersicht") mit `design/README.md`.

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

    overview(status, now) -> str: die fertige Seite. `status` ist der `runner.ScanStatus` aus
    `webapp.scan_status` - er traegt das Ergebnis des letzten fertigen Laufs (`status.view`,
    eine `viewmodel.ScanView` oder `None`), den Zustand des Scans, seinen Fortschritt, seinen
    Fehler und die Auskunft, ob ein Start moeglich ist. `now` ist die Uhr (eine Funktion,
    siehe Festlegung D). Der Zustand der App (`webapp.AppState`) bleibt draussen: dieses Modul
    rendert, es haelt nichts - und es startet nichts, es zeigt nur den Knopf dafuer.

Entscheidungen des Teamleiters, die hier gelten (14b)
====================================================

3.  Ohne Ergebnis (`status.view is None`) rendert die Uebersicht einen leeren Zustand mit
    Hinweis, keinen Fehler. Das Ausloesen eines Scans kam in 14d2/14d3 dazu.
5.  Inhalt nach dem Entwurf: Kopfzeile, Statuszeile (Anfragen je Scan, Budget, Letzter Scan,
    Universum), "§1 - Bester Kandidat", "§2 - Kandidaten" als Tabelle, "§4 - Nicht gescannt
    (3.4)" und die Seitenleiste "Auftrag"/"Filter". Seit 14d3 ist der Knopf "Scan starten" ein
    eigenes Formular auf `SCAN_PATH`; die Filter bleiben das Formular ohne Ziel, das seit 14b
    dort steht (zwei Geschwister, denn ein Formular im Formular gibt es in HTML nicht).
6.  Nicht in 14b: "§3" (14e), Kandidatenliste und Detail (`web/candidates.py`,
    `web/detail.py`, 14c2), Scan-Ausloesung und Fortschritt (14d2/14d3), Preisverlauf und
    Params-Bildschirm (14f). Keine Platzhalter fuer Dinge, deren Form noch nicht feststeht.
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
F.  Ohne Scan (`status.view is None`) erscheint `EMPTY_NOTE` und weder Statuszeile noch
    Kandidat noch Zahlen - auch keine Seitenleiste, denn ohne Scan gibt es keinen Auftrag, den
    sie zeigen koennte. Ein Scan ohne Kandidaten zeigt Statuszeile, Seitenleiste und "§4", aber
    ebenfalls den Hinweis statt eines besten Kandidaten. **Eingeschraenkt in 14d3
    (Festlegung H, freigegeben vom Teamleiter):** der Start steht trotzdem auf der leeren Seite
    - ein Knopf, den es erst gibt, wenn schon ein Ergebnis da ist, ist keiner. Die Substanz
    bleibt: es kommt dadurch keine Zahl auf die leere Seite.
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
*   Das "…" der Kacheln waehrend eines laufenden Scans (Entwurf: `s.scanning`) - erledigt in
    14d3, aber mit dem Geviertstrich statt dem "…" des Entwurfs (Festlegung F des Gate-Tests,
    entschieden vom Teamleiter): der Geviertstrich ist in dieser App das Wort fuer "wissen wir
    nicht", und zwei Zeichen fuer dieselbe Aussage waeren eine Falle. Hausregel schlaegt
    Entwurf.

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

Nachtrag Schritt 14d3 (die Anzeige des Laufs)
=============================================

Aus dem abgeschalteten Knopf der Seitenleiste ist das Start-Formular geworden (`POST` auf
`SCAN_PATH`, Entscheidung D10); der Hinweis "Der Scan wird in Schritt 14d2 ausgeloest." ist
weg. Vier Aussagen kommen dazu, alle aus dem `ScanStatus` und keine aus einer Rechnung:

*   Der Zustand steht als `data-scan` an genau einem Element (`_scan_block`, Festlegung G) und
    sichtbar als sein Wort aus `runner.SCAN_STATE_TEXT`. Die Woerter stehen dort und nicht
    hier - ein Wortlaut, ein Ort (D2).
*   Waehrend eines Laufs zeigt die Kachel "Anfragen je Scan" den Verbrauch **des laufenden**
    Scans (D6), geschrieben von `viewmodel.budget_text`; ohne Wert steht dort der
    Geviertstrich und nie eine 0.
*   Das Ergebnis des vorigen Laufs bleibt waehrenddessen stehen (D4) - `status.view` ist das
    des letzten **fertigen** Laufs. Die Seite mischt nichts dazu und rechnet nichts nach.
*   Ein gescheiterter Lauf zeigt Klasse und Meldung der Ausnahme (D5), beides escaped wie
    jeder andere Modellwert; der Stapelverlauf bleibt draussen (er geht in `runner` nach
    stderr).

Kein Skript und keine Selbstaktualisierung (D11): die Seite tut nichts von selbst, der Nutzer
laedt neu. Der Knopf ist abgeschaltet, solange nichts zu starten ist (`status.can_start`) -
waehrend eines Laufs und ohne eingerichteten Halter.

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
from tradeup.runner import SCAN_RUNNING, SCAN_STATE_TEXT, ScanError, ScanProgress, ScanStatus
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
from tradeup.web.layout import (
    EMPTY_NOTE,
    METHOD_POST,
    OVERVIEW_PATH,
    SCAN_PATH,
    detail_path,
    page,
)

_MINUTE = timedelta(minutes=1)
"""Einheit des Scan-Alters (Festlegung D); dieselbe Einheit wie im Alter der Preisdaten."""

_SCAN_ATTR = "data-scan"
"""Attribut, an dem der Zustand des Scans steht (14d3, Festlegung G).

Die Form ist die von `data-price-age` (`web/html.py`), der Ort ist ein anderer: die Stufe des
Preisalters steht auf zwei Bildschirmen, der Zustand des Scans nur auf diesem. Ein Baustein in
`web/html.py` haette hier nur einen Benutzer - und ein Baustein mit einem Benutzer ist eine
Abmachung, die keine ist.
"""

_SCAN_LABEL = "Scan"
"""Die Bezeichnung ueber dem Zustand (Entwurf: Kicker der Seitenleiste)."""

_START_LABEL = "Scan starten"
"""Die Beschriftung des Knopfes aus dem Entwurf (Seitenleiste "Auftrag")."""

_REQUESTS_LABEL = "Anfragen je Scan"
"""Die Kachel, die das Anfragebudget traegt (3.4, Entwurf `statusCells`)."""

_ERROR_SEPARATOR = ": "
"""Zwischen Klasse und Meldung einer Ausnahme (D5) - wie Python selbst sie schreibt."""

_FORM_METHOD = METHOD_POST.lower()
"""Der Wert des `method`-Attributs; HTML schreibt ihn klein (die Methode selbst kommt aus
`web/layout.py`, damit das Wort an einem Ort steht)."""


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


def _progress_text(progress: ScanProgress | None) -> str:
    """Der Verbrauch des laufenden Scans gegen seinen Nenner (D6, Festlegung F).

    Geschrieben wird er von `viewmodel.budget_text` - derselben Stelle, die auch
    `requests_budget_text` des fertigen Scans schreibt. Ohne Wert steht der Geviertstrich und
    keine geratene 0: dass ein Scan laeuft, heisst nicht, dass er schon nichts verbraucht hat.
    """
    if progress is None:
        return viewmodel.EM_DASH
    return viewmodel.budget_text(progress.used, progress.limit)


def _requests_cell(status: ScanStatus, view: viewmodel.ScanView | None) -> str:
    """Die Kachel "Anfragen je Scan": waehrend eines Laufs seiner, sonst der des Ergebnisses.

    Waehrend "laeuft" zaehlt der laufende Scan (D6) - das vorige Ergebnis bliebe dort stehen
    und behauptete einen Fortschritt, den es nicht gibt. Ohne Lauf und ohne Ergebnis gibt es
    nichts zu zeigen: dann bleibt die Kachel ganz weg, statt einen Fehlwert zu melden.
    """
    if status.state == SCAN_RUNNING:
        return status_cell(_REQUESTS_LABEL, _progress_text(status.progress))
    if view is None:
        return ""
    return status_cell(_REQUESTS_LABEL, view.requests_budget_text)


def _status_row(status: ScanStatus, view: viewmodel.ScanView, now: datetime) -> str:
    """Anfragen je Scan, Budget, Letzter Scan, Universum (3.4).

    Seit 14d1 steht in der ersten Kachel "<verbraucht> / <Nenner>" (Entwurf: "184 / 600") und
    in der zweiten der Zustand im Wortlaut des Entwurfs ("nicht aufgebraucht"). Beide Texte
    kommen fertig aus dem Modell (Entscheidung 8): zusammengesetzt wird hier nichts. Seit 14d3
    zeigt die erste Kachel waehrend eines Laufs den laufenden Scan; die drei anderen bleiben
    beim vorigen Ergebnis, das waehrenddessen sichtbar bleibt (D4).
    """
    return element(
        "section",
        _requests_cell(status, view)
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


# --- Der Scanlauf: Zustand, Fehler und der Start (14d3, D5/D10, Festlegung G) -------------------

def _error_note(error: ScanError | None) -> str:
    """Klasse und Meldung der Ausnahme - kein Stapelverlauf (D5).

    Beides kommt aus dem Halter und geht wie jeder Modellwert durch `html.escape` (`text`):
    eine Ausnahmemeldung ist fremder Text wie ein Skin-Name. Ohne Fehler steht hier nichts -
    eine leere Zeile waere die Aussage "kein Fehler bekannt", und die trifft die Seite mit dem
    Zustand (`SCAN_STATE_TEXT`) schon.
    """
    if error is None:
        return ""
    return muted(f"{error.kind}{_ERROR_SEPARATOR}{error.message}")


def _start_form(can_start: bool) -> str:
    """Das Start-Formular: `POST` auf die Scan-Route (D10).

    Der Knopf ist abgeschaltet, solange nichts zu starten ist - waehrend eines Laufs (D3) und
    ohne eingerichteten Halter (Festlegung E). Abgeschaltet heisst hier ohne `disabled`-Wert
    kein Attribut: `attributes` laesst ein `None` ganz weg, wie bei `data-active`.
    """
    return element(
        "form",
        text(
            "button",
            _START_LABEL,
            (
                ("class", "btn btn-primary btn-block"),
                ("type", "submit"),
                ("disabled", None if can_start else "disabled"),
            ),
        ),
        (("method", _FORM_METHOD), ("action", SCAN_PATH)),
    )


def _scan_block(status: ScanStatus) -> str:
    """Der Zustand des Laufs, sein Fehler und der Knopf - an einem Element (Festlegung G).

    Der Zustand steht maschinenlesbar als `data-scan` daran und sichtbar als sein Wort aus
    `runner.SCAN_STATE_TEXT` darin; die Woerter schreibt dieses Modul nicht noch einmal hin
    (D2). Der Block steht in **jedem** Zustand da, auch ohne Ergebnis - sonst gaebe es keinen
    Weg, den ersten Scan zu starten (Festlegung H).
    """
    return element(
        "div",
        kicker(_SCAN_LABEL)
        + text("div", SCAN_STATE_TEXT[status.state], (("class", "card-title"),))
        + _error_note(status.error)
        + _start_form(status.can_start),
        ((_SCAN_ATTR, status.state),),
    )


# --- Seitenleiste Auftrag/Filter (Nutzerfluss 1) ------------------------------------------------

def _sidebar(status: ScanStatus, view: viewmodel.ScanView) -> str:
    """Der Auftrag aus Schritt 1; was das Modell nicht traegt, ist ein Geviertstrich (E)."""
    order = (
        text("h6", "Auftrag")
        + pair("C_max je Contract", view.c_max_text)
        + _scan_block(status)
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
        element(
            "div",
            order + element("form", filters),
            (("class", "card elev-sm"),),
        ),
        (("style", STYLE_NARROW),),
    )


# --- Die Seite (Entscheidung 5, Festlegungen F und H) -------------------------------------------

def _empty_page(status: ScanStatus) -> str:
    """Die Uebersicht ohne Ergebnis: der Hinweis und der Weg zum ersten Scan (Festlegung H).

    14b Festlegung F bleibt in der Sache: es steht keine Zahl auf dieser Seite und keine
    Seitenleiste. Nur der Start kommt dazu - ein Knopf, den es erst gibt, wenn schon ein
    Ergebnis da ist, ist keiner. Laeuft gerade der erste Scan, steht auch seine Kachel da;
    ohne Lauf und ohne Ergebnis bleibt sie weg (`_requests_cell`), sonst stuende auf der
    leeren Seite ein Fehlwert, den niemand angefragt hat.
    """
    cell = _requests_cell(status, None)
    row = element("section", cell, (("style", STYLE_ROW),)) if cell else ""
    return page(
        OVERVIEW_PATH,
        row
        + element(
            "section",
            text("p", EMPTY_NOTE) + _scan_block(status),
            (("class", "card elev-sm"),),
        ),
    )


def overview(status: ScanStatus, now: Callable[[], datetime]) -> str:
    """Bildschirm 1: ohne Ergebnis nur Hinweis und Start, sonst Statuszeile, §1, §2, §4, Leiste.

    `now` kommt als Funktion und nicht als Zeitpunkt herein: ohne Scan gibt es kein Alter, und
    dann wird die Uhr auch nicht gelesen (Festlegung D).

    Was zu sehen ist, sagt seit 14d3 allein der Scan-Zustand (`webapp.scan_status`): sein
    `view` ist das Ergebnis des letzten **fertigen** Laufs und bleibt waehrend eines neuen
    Laufs stehen (D4). Die Seite aktualisiert sich dabei nicht selbst und traegt kein Skript
    (D11) - der Nutzer laedt neu.
    """
    view = status.view
    if view is None:
        return _empty_page(status)
    columns = element(
        "div",
        element(
            "div",
            _best_section(view) + _candidate_section(view) + _skipped_section(view),
            (("style", STYLE_WIDE),),
        )
        + _sidebar(status, view),
        (("style", STYLE_COLUMNS),),
    )
    return page(OVERVIEW_PATH, _status_row(status, view, now()) + columns)
