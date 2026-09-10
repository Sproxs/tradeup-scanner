"""Schritt 14c2 - Kandidatenliste (Bildschirm 2) und Kandidaten-Detail (Bildschirm 3).

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 5 (die Anzeigeliste ist die Spezifikation),
3.1 (`sell(o) = net(P25)`, `L(o)`), 3.2 (Beschaffungswege, `churn_cost`, T_beschaffung), 3.5
(geteilte Listings), 2.3 v7.1 #19 (`float_unknown`), Anhang A1 (5er-Pfad nur Paper-Trading),
`docs/TASKS.md` Zeile 14c2 und der Entwurf `design/Tradeup Scanner.dc.html` (Bloecke
`isList` und `isDetail`, `rowsFor` und `detailVals`) mit `design/README.md`.

Was hier geprueft wird
======================

Zwei neue Bildschirme, beide nur ueber `webapp.route` (kein Socket, wie in 14b). Die
Weboberflaeche zeigt an, was `viewmodel.ScanView` traegt, und sortiert - sie rechnet keine
Zahl und formatiert keine Zahl (Entscheidung 8 aus 14b gilt weiter). Was das Modell nicht
traegt, steht nicht auf der Seite; es ist unten als fehlender Wert benannt.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14c2)
=============================================================

1.  Routen, neu in `web/layout.py` (dort liegen seit 14c1 die Web-Pfade):
    `GET /kandidaten` (Liste), `GET /kandidaten?sort=<ev|roi|kosten>` (ausdruecklich
    sortiert), `GET /kandidat/<index>` (Detail; `<index>` ist `CandidateView.index`). Ohne
    `sort` gilt `ev` (Nutzerfluss 5: "sortiert nach EV absteigend").
2.  Fehlerfaelle, pessimistisch. Ein unbekannter `sort`-Wert ist ein Fehler, keine stille
    Vorbelegung: 400 mit dem abgelehnten Wert im Rumpf. Ein `<index>`, den kein Kandidat
    traegt, und ein nicht-numerischer Index: 404 mit dem gesuchten Index im Rumpf. Ohne Scan
    (`state.view is None`) liefern beide Bildschirme dieselbe leere Anzeige wie die
    Uebersicht (`EMPTY_NOTE`), keinen Fehler. Ein Scan ohne Kandidaten: Liste mit Kopf und
    Hinweis, kein erfundener Kandidat; `/kandidat/1` dann 404.
3.  Sortierung rechnet exakt, nie ueber den Anzeigetext und nie ueber gerundete Werte: `ev`
    ueber `ev_exact` absteigend, `roi` ueber `roi` (Fraction) absteigend, `kosten` ueber
    `c_total_cent` aufsteigend. Gleichstand bricht stabil nach `index` auf.
4.  Detail, fuenf Teile: §1 Inputs (Slot, Skin, Float mit `norm`, bei geplantem Slot statt
    `norm` das Float-Budget, Preis, Quelle aus `marketplace` und `listing_text`, Fuss `C_in`,
    dazu die geteilten Listings aus 3.5); §2 Outcome-Tabelle (Skin/Wear, `outFloat`, `P(o)`
    als Bruch UND als Prozent, `sell` mit `L`, effektiv, Gewinn/Verlust; Fuss `Σ P(o)` und
    `EV`); §3 Beschaffung (`way`, `status`, `c_in`, `churn_cost`, `c_total`, `t_days`,
    `max_repeats` - NICHT die Kacheln `p` und "Kaeufe" und NICHT die Zeitleiste des
    Entwurfs); §4 Rechenweg (die Kette des Ziel-Outcomes, jede Zeile ein Modellwert);
    §5 Preisverlauf ist 14f und kommt hier nicht vor.
5.  §4 und die Gebuehr: der Entwurf ist hier irrefuehrend - er zeigt eine Gebuehrenzeile und
    rechnet die Gebuehr in JavaScript nach. Nach PLAN 3.1 ist `sell(o) = net(P25)`, die
    exakte Gebuehrenformel steckt also schon *in* `sell`; P25 ist im Modell nicht enthalten.
    Die Gebuehr erscheint darum als Text ohne Zahl (Formel und der Hinweis, dass `sell`
    bereits netto ist, mit den params-Schluesseln `fee_steam`, `fee_game`, `fee_min_cent`).
6.  Ziel-Outcome ist das Outcome mit `skin_id == candidate.target_skin_id`. Findet sich
    keines, entfaellt die Zeile - "das letzte Outcome" des Entwurfs waere geraten.
7.  Warnungen ausschliesslich aus Merkmalen, die das Modell traegt: `paper_trading_only`
    (A1), ein Outcome mit `out_float is None` (float_unknown), ein Outcome mit
    `sell_cent == 0` (kein Preis bekannt, EV pessimistisch), ein Input mit `planned`
    (Status geplant, Float-Budget je offenem Slot), `prob_sum != 1` (ein Fehler im Modell,
    der sichtbar sein muss), nichtleere `shared_listing_ids` (3.5) und `budget_exhausted`
    des Scans. Keine Warnung, die eine Schwelle braucht, die das Modell nicht traegt.
    Das Alter der Preisdaten steht hier unbewertet da: seine zwei Schwellen kamen erst mit
    Schritt 14c3 (v7.1 #24) hinzu und werden in `viewmodel.build` angewandt, nicht in der
    Oberflaeche. Das Szenario dieses Tests hat keinen Eintrag im `api_cache` und traegt
    darum keine Stufe - hier bleibt es bei den sieben Merkmalen oben.
8.  Liste: Kopf mit Anzahl (`count_text`), die drei Sortierknoepfe als Links
    (`/kandidaten?sort=...`) mit dem aktiven ueber `data-active`, je Zeile Nummer,
    Ziel-Outcome, Collection, Status/Contract-Typ und die Zellen ROI, HitRate, Kosten
    C_total. Jede Zeile verlinkt auf ihr Detail.
9.  Navigation (vom Nutzer freigegeben): der Reiter "Kandidaten" wird ein Link, "Params"
    bleibt bis 14f inaktiv; die Zeilen der §2-Tabelle auf der Uebersicht verlinken auf das
    jeweilige Detail; das Detail traegt "← Zurueck" auf die Liste. Kein Link darf ins Leere
    fuehren - jeder `href` jeder Seite wird gegen die bedienten Routen geprueft.
10. Die eine erlaubte Testaenderung: `test_step14b_header_carries_brand_and_the_three_tabs`
    ist durch Entscheidung 9 falsch geworden (es sichert zu, dass "Kandidaten" kein `href`
    hat und dass auf der Uebersicht kein weiterer Link existiert). Die Zusicherung zieht um,
    sie wird nicht geschwaecht: sie ist in `tests/test_step14b_webapp.py` entfernt und steht
    hier erweitert als `test_step14c_header_carries_brand_and_the_three_tabs`.

Ausserdem aus `docs/TASKS.md` Zeile 14c2 (zwei Befunde des 14c1-Reviewers)
=========================================================================

11. `webapp.__all__` fuehrt die `STATUS_*`/`METHOD_*`/`*_NOTE`-Konstanten nicht, obwohl
    `ALLOW_HEADER` dort steht.
12. Die Zusicherung "kein Netzwerk, kein `print`" prueft in 14b nur die Datei von
    `inspect.getfile(webapp)` und deckt die Module unter `web/` seit dem Umbau nicht mehr ab.

Festlegungen dieses Tests (aus den Entscheidungen abgeleitet, hier gepinnt)
==========================================================================

A.  Namen der Routen und Sortierschluessel stehen in `tradeup.web.layout`:
    `CANDIDATES_PATH == "/kandidaten"`, `DETAIL_PREFIX == "/kandidat/"`,
    `detail_path(index)`, `sort_path(key)`, `SORT_PARAM == "sort"`, `SORT_EV == "ev"`,
    `SORT_ROI == "roi"`, `SORT_COST == "kosten"`, `DEFAULT_SORT == SORT_EV` und
    `SORT_OPTIONS == ((ev, "EV"), (roi, "ROI"), (kosten, "Kosten"))` (Beschriftungen des
    Entwurfs, `sortOptions`). `webapp` reicht die Pfadnamen nach aussen weiter, wie es das
    mit `OVERVIEW_PATH` und `STYLESHEET_PATH` schon tut.
B.  Kein eigener Parser: uebernommen wird der winzige HTML-Parser aus
    `tests/test_step14b_webapp.py` in derselben Form (Kopie, kein Import). Begruendung:
    `tests/` ist kein Paket, ein Import haenge damit an der Pfadmechanik von pytest und
    nicht an einer erklaerten Abhaengigkeit; vor allem aber ist das 14b-Modul gepinnt - ein
    Import machte seine Hilfsfunktionen zur Schnittstelle, und schon die eine Aenderung aus
    Entscheidung 10 haette 14c mitgerissen. Ergaenzt sind zwei Zugriffe (`descendants`,
    `by_tag` am Element), die die neuen Bildschirme brauchen.
C.  Geprueft wird Struktur (geparste Elemente, Attribute), nicht das Vorkommen einer
    Zeichenkette im Rumpf, und Textwerte werden am Blattelement geprueft: "0,00 €" steckt
    als Teilstring in "120,00 €" und in "200,00 €" (Fehler aus 14b). `_shows` sucht darum in
    den Blaettern eines Bereichs und nur an Wortgrenzen (keine Ziffer, kein Komma, kein
    Punkt und kein Vorzeichen davor oder danach).
D.  "Jede Zeile verlinkt auf ihr Detail" (Entscheidung 8) ist auf der Liste ein Link je
    Zeile, der die Zeile umschliesst (`<a href="/kandidat/<index>">` mit dem Inhalt der
    Zeile darin); in der Tabelle der Uebersicht steht der Link in der Zeile (`<a>` darf
    kein `<tr>` umschliessen). Beides traegt zugleich die Zusicherung "kein Link ins Leere":
    jeder `href` wird durch `route` geschickt und muss 200 liefern.
E.  Die Nummer einer Zeile ist `CandidateView.index`, nicht die Position in der sortierten
    Liste: sie ist der Schluessel des Details (Entscheidung 1), und eine zweite, von der
    Sortierung abhaengige Nummer waere eine zweite Aussage. Der Entwurf fuellt Nummern auf
    zwei Stellen ("01"); hier stehen sie wie in der Tabelle der Uebersicht als `str(...)` -
    das gilt auch fuer die Slot-Nummer in §1.
F.  Eine Warnung ist ein Element mit dem Attribut `data-warning` (Wert nichtleer, Wortwahl
    frei) - so ist ihre Anzahl pruefbar, ohne den Wortlaut zu diktieren. Die Zusicherung
    lautet: genau so viele Warnungen, wie das Modell Merkmale traegt (Entscheidung 7).
G.  Ueberschriften wie im Entwurf: "§1 — Inputs", "§2 — Outcome-Tabelle",
    "§3 — Beschaffung", "§4 — Rechenweg", "Warnungen" (Gedankenstrich U+2014 wie in
    `web/overview.py`). `_block` findet dazu den kleinsten Bereich, dessen Text so beginnt.
H.  Das Szenario wird von Hand gebaut (wie 14b, Festlegung G): vier Kandidaten, deren
    Reihenfolge im Modell (1, 2, 3, 4) keine der drei Sortierungen wiederholt, damit
    "sortiert" von "unveraendert durchgereicht" unterscheidbar ist. `ev_exact` von Kandidat
    1 und 2 fallen auf denselben Cent (`ev_cent`), aber in umgekehrter Reihenfolge; die
    Kosten von Kandidat 2 und 3 sind gleich (Gleichstand). Die Bewertungen sind in sich
    stimmig (`ev_cent = floor(EV)`, `ROI = EV / C_total - 1`, `HitRate` ist die Summe der
    Wahrscheinlichkeiten mit effektiv > `C_total`).
I.  Auf dem Detail ist "0,00 €" ein zulaessiger Anzeigewert und kein Fehlwert:
    `churn_cost = 0` ist bei Weg B1/B2 die Aussage aus 3.2, und `sell = 0` ist die Aussage
    "kein Preis bekannt" (CLAUDE.md). Die Null-Zusicherung aus 14b gilt hier darum nicht;
    geprueft wird stattdessen, dass jeder Betrag in §4 einem Modelltext entspricht.

Was der Entwurf zeigt und das Modell (`viewmodel.CandidateView`) heute nicht traegt
==================================================================================

Nichts davon wird hier gerechnet, geraten oder geprueft:

*   `p je Kauf` und "erwartete Kaeufe" (§3 des Entwurfs) - die Werte liegen im
    `procurement.WayA`-Objekt, das `search.Candidate` nicht traegt -> 14e.
*   Die Zeitleiste des Entwurfs (`detail.timeline`) - Reihenfolge und Dauer der Schritte
    stehen weder im Modell noch im Plan -> 14e.
*   `P25` als Zahl und die Gebuehrenzeile mit Betrag - `sell` ist bereits netto (3.1);
    P25 kommt mit dem Preisverlauf -> 14f.
*   `detail.history`, das Diagramm und "§5 - Preisverlauf" -> 14f.
*   Der "Listing-Link" aus Nutzerfluss 5 - `InputView` traegt `listing_id` und `listing_text`,
    aber keine URL; eine Steam- oder CSFloat-Adresse waere hier erfunden (CLAUDE.md: nie
    schaetzen), die Weglassung bleibt also richtig. Eine URL gaebe es erst, wenn
    `search.SteamListing` bzw. `viewmodel.InputView` eine traegt; 14e fasst `search.py`
    ohnehin an. Bis dahin steht die Quelle als Text -> 14e.
*   Eine Schwelle fuer "Preisdaten zu alt" - erledigt seit v7.1 #24 und Schritt 14c3:
    `params.yaml` traegt `price_age_notice_min` und `price_age_warn_min`, `viewmodel.build`
    macht daraus `price_age_level`, und das Detail zeigt Hinweis bzw. Warnung. Geprueft wird
    das in `tests/test_step14c3_price_age.py`; dieser Test kennt nur `price_age_text` und
    sein Szenario hat keinen Cache-Eintrag, also auch keine Stufe.
*   `resultCountText` mit "n verworfen" - verworfene Kandidaten sind 14e.

Beruehrte Annahmen aus Anhang A: A1 (Paper-Trading-Warnung am 5er-Kandidaten). Sonst keine.
"""
from __future__ import annotations

import datetime
import inspect
import math
import re
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tradeup import db, params, pipeline, rules, search, valuation, viewmodel, webapp
from tradeup.schema.model import Skin
from tradeup.web import html as web_html
from tradeup.web import layout

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

# --- Szenario (Festlegung H) --------------------------------------------------------------------

COLLECTION = "collection-set-dust-2"
COLLECTION_GOLD = "collection-set-mirage"

SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
TEC9 = "skin-7f1c0d5b2e64"
SAFARI_NAME = "AK-47 | Safari Mesh"
M4A1S_NAME = "M4A1-S | VariCamo"
TEC9_NAME = "Tec-9 | VariCamo"
SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"
TEC9_FN = "Tec-9 | VariCamo (Factory New)"
GOLD_ITEM = ("Bayonet", "Slaughter", False)
GOLD_FN = "★ Bayonet | Slaughter (Factory New)"

FLOAT_EXACT = "0.06519339233636856"
NORM_EXACT = 0.007018097751849409
NORM_TEXT = "0.007018097751849409"
OUT_FLOAT = 0.0038889681970750985
OUT_FLOAT_TEXT = "0.0038889681970750985"
BUDGET = 0.0699
BUDGET_TEXT = "0.0699"

LISTING_BASE = "40386551"
SHARED_LISTING = "4038702118"
CS_LISTING_BASE = "cf-88120"

C_MAX = 31000
HR_MIN = Fraction(1, 2)

# Die Anzeigetexte der vier Kandidaten, gepinnt nach ihrem `index` im Modell (Festlegung H).
EV_TEXT = {1: "133,43 €", 2: "133,43 €", 3: "125,25 €", 4: "390,00 €"}
EV_EXACT_TEXT = {1: "40030/3", 2: "40031/3", 3: "25051/2", 4: "39000"}
ROI_TEXT = {1: "16,33 %", 2: "28,30 %", 3: "20,44 %", 4: "30,00 %"}
ROI_EXACT_TEXT = {1: "562/3441", 2: "8831/31200", 3: "327/1600", 4: "3/10"}
HITRATE_TEXT = {1: "66,67 %", 2: "66,67 %", 3: "50,00 %", 4: "100,00 %"}
C_TOTAL_TEXT = {1: "114,70 €", 2: "104,00 €", 3: "104,00 €", 4: "300,00 €"}
C_IN_TEXT = {1: "114,70 €", 2: "90,00 €", 3: "104,00 €", 4: "300,00 €"}
CHURN_TEXT = {1: "0,00 €", 2: "14,00 €", 3: "0,00 €", 4: "0,00 €"}
TARGET_NAME = {1: M4A1S_FN, 2: SAFARI_FN, 3: TEC9_FN, 4: GOLD_FN}
T_DAYS_TEXT = {1: "0", 2: "11", 3: "0", 4: "7"}
MAX_REPEATS_TEXT = {1: "1", 2: "—", 3: "—", 4: "—"}
COLLECTION_OF = {1: COLLECTION, 2: COLLECTION, 3: COLLECTION, 4: COLLECTION_GOLD}

MODEL_ORDER = (1, 2, 3, 4)
"""Die Reihenfolge des Modells; keine der drei Sortierungen wiederholt sie (H)."""

ORDER_EV = (4, 2, 1, 3)
"""`ev` ueber `ev_exact` absteigend (Entscheidung 3)."""

ORDER_EV_CENT = (4, 1, 2, 3)
"""Was eine Sortierung ueber den gerundeten `ev_cent` liefern wuerde - der Gegenfall."""

ORDER_ROI = (4, 2, 3, 1)
"""`roi` ueber die Fraction absteigend (Entscheidung 3)."""

ORDER_COST = (2, 3, 1, 4)
"""`kosten` ueber `c_total_cent` aufsteigend; 2 und 3 sind gleich teuer (Gleichstand)."""

HEAD_INPUTS = "§1 — Inputs"
HEAD_OUTCOMES = "§2 — Outcome-Tabelle"
HEAD_PROCUREMENT = "§3 — Beschaffung"
HEAD_MATH = "§4 — Rechenweg"
HEAD_WARNINGS = "Warnungen"
HEAD_LIST = "Kandidaten"
BACK_LABEL = "Zurück"

FEE_PARAM_KEYS = ("fee_steam", "fee_game", "fee_min_cent")
"""Entscheidung 5: die Gebuehrenformel steht als Text mit ihren params-Schluesseln."""

PROCUREMENT_LABELS = (
    "Weg",
    "Status",
    "C_in",
    "churn_cost",
    "C_total",
    "T_beschaffung",
    "max_repeats",
)
"""§3 zeigt genau diese sieben Werte des Modells (Entscheidung 4)."""

FORBIDDEN_IN_PROCUREMENT = ("Käufe", "p je Kauf", "Zeitleiste")
"""Die Kacheln `p`/"Kaeufe" und die Zeitleiste des Entwurfs liegen nicht im Modell (14e)."""


def _skin(skin_id: str, name: str) -> Skin:
    """Ein Stammdatensatz, damit das Modell einen Market-Hash-Namen bilden kann (14a, I)."""
    return Skin(
        skin_id=skin_id,
        name=name,
        weapon=name.split(" | ")[0],
        collection=COLLECTION,
        rarity="milspec",
        min_float="0",
        max_float="1",
        has_stattrak=False,
        has_souvenir=False,
        phase_variant=str(_P["phase_variant_none"]),
    )


def _universe(skins=None) -> search.Universe:
    """Drei Skins, zwei Collections; ein Preis, damit ein `max_repeats` bekannt ist (0.1)."""
    return search.Universe(
        skins={
            SAFARI: _skin(SAFARI, SAFARI_NAME),
            M4A1S: _skin(M4A1S, M4A1S_NAME),
            TEC9: _skin(TEC9, TEC9_NAME),
        }
        if skins is None
        else skins,
        collections={
            COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=()),
            COLLECTION_GOLD: rules.CollectionInfo(
                collection_id=COLLECTION_GOLD, gold_pool=(GOLD_ITEM,)
            ),
        },
        prices={
            (M4A1S, "FN"): search.PriceInfo(
                p25_cent=21739, volume_30d=30, highest_buy_order_cent=None
            )
        },
        steam_listings=tuple(
            search.SteamListing(
                listing_id=f"{LISTING_BASE}{slot:02d}",
                skin_id=SAFARI,
                price_cent=1147,
                float_text=FLOAT_EXACT,
            )
            for slot in range(1, int(_P["n_inputs_standard"]) + 1)
        ),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation(
    c_in_cent: int, churn_cost_cent: int, ev_exact: Fraction, hitrate: Fraction
) -> valuation.Valuation:
    """Die Bewertung nach "Definitionen": `ev_cent = floor(EV)`, `ROI = EV / C_total - 1`."""
    c_total_cent = c_in_cent + churn_cost_cent
    return valuation.Valuation(
        c_in_cent=c_in_cent,
        churn_cost_cent=churn_cost_cent,
        c_total_cent=c_total_cent,
        ev_exact=ev_exact,
        ev_cent=math.floor(ev_exact),
        roi=ev_exact / c_total_cent - 1,
        hitrate=hitrate,
    )


def _outcome(
    skin_id: str,
    prob: Fraction,
    sell_cent: int,
    discount: Fraction,
    effective_sell_cent: int,
    *,
    wear: str | None = "FN",
    out_float: float | None = OUT_FLOAT,
    gold_item: tuple[str, str, bool] | None = None,
) -> search.CandidateOutcome:
    """Eine Outcome-Zeile des Szenarios; `effective` ist `floor(sell x (1 - L))`."""
    return search.CandidateOutcome(
        skin_id=skin_id,
        out_float=out_float,
        wear=wear,
        prob=prob,
        sell_cent=sell_cent,
        discount=discount,
        effective_sell_cent=effective_sell_cent,
        gold_item=gold_item,
    )


def _steam_input(price_cent: int, listing_id: str) -> search.CandidateInput:
    """Ein aufgeloestes Steam-Listing (Weg B1, Status exakt)."""
    return search.CandidateInput(
        listing_id=listing_id,
        marketplace=search.MARKET_STEAM,
        skin_id=SAFARI,
        float_text=FLOAT_EXACT,
        norm=NORM_EXACT,
        price_cent=price_cent,
    )


def _planned_input(price_cent: int) -> search.CandidateInput:
    """Ein offener Slot (Weg A, Status geplant): kein Listing, kein Float (1.3, 3.2)."""
    return search.CandidateInput(
        listing_id=None,
        marketplace=search.MARKET_STEAM,
        skin_id=SAFARI,
        float_text=None,
        norm=None,
        price_cent=price_cent,
    )


def _candidate(
    *,
    target_skin_id: str,
    way: str,
    status: str,
    inputs: tuple[search.CandidateInput, ...],
    outcomes: tuple[search.CandidateOutcome, ...],
    value: valuation.Valuation,
    t_days: Fraction,
    collection: str = COLLECTION,
    float_budget_per_slot: float | None = None,
    shared_listing_ids: frozenset[str] = frozenset(),
    contract_type: str = search.CONTRACT_STANDARD,
    paper_trading_only: bool = False,
) -> search.Candidate:
    """Ein Kandidat von Hand - nur die Zahlen, die die Anzeige braucht (14b, Festlegung G)."""
    return search.Candidate(
        collection=collection,
        target_wear="FN",
        target_skin_id=target_skin_id,
        way=way,
        status=status,
        inputs=inputs,
        outcomes=outcomes,
        avg_norm=NORM_EXACT,
        avg_norm_max=0.07,
        float_budget_per_slot=float_budget_per_slot,
        valuation=value,
        t_days=t_days,
        shared_listing_ids=shared_listing_ids,
        contract_type=contract_type,
        paper_trading_only=paper_trading_only,
    )


def _ten_inputs(price_cent: int) -> tuple[search.CandidateInput, ...]:
    """`n_inputs_standard` aufgeloeste Listings; die Summe ist `C_in` des Kandidaten."""
    return tuple(
        _steam_input(price_cent, f"{LISTING_BASE}{slot:02d}")
        for slot in range(1, int(_P["n_inputs_standard"]) + 1)
    )


def _k1() -> search.Candidate:
    """Kandidat 1: Weg B1, exakt, ohne jedes Warnmerkmal - der stille Fall."""
    return _candidate(
        target_skin_id=M4A1S,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=_ten_inputs(1147),
        outcomes=(
            _outcome(M4A1S, Fraction(2, 3), 21739, Fraction(1, 10), 19565),
            _outcome(SAFARI, Fraction(1, 3), 1000, Fraction(1, 10), 900),
        ),
        value=_valuation(11470, 0, Fraction(40030, 3), Fraction(2, 3)),
        t_days=Fraction(0),
    )


def _k2() -> search.Candidate:
    """Kandidat 2: Weg A, geplant, ein Outcome ohne Float und eines ohne Preis (3.2, 2.3)."""
    return _candidate(
        target_skin_id=SAFARI,
        way="A",
        status=search.STATUS_PLANNED,
        inputs=tuple(_planned_input(900) for _slot in range(int(_P["n_inputs_standard"]))),
        outcomes=(
            _outcome(SAFARI, Fraction(2, 3), 22223, Fraction(1, 10), 20000),
            _outcome(M4A1S, Fraction(1, 6), 0, Fraction(0), 0),
            _outcome(TEC9, Fraction(1, 6), 69, Fraction(1, 10), 62, wear=None, out_float=None),
        ),
        value=_valuation(9000, 1400, Fraction(40031, 3), Fraction(2, 3)),
        t_days=Fraction(11),
        float_budget_per_slot=BUDGET,
    )


def _k3() -> search.Candidate:
    """Kandidat 3: Weg B1 mit einem Listing, das auch ein anderer Kandidat braucht (3.5)."""
    return _candidate(
        target_skin_id=TEC9,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=(
            _steam_input(1040, SHARED_LISTING),
            *(
                _steam_input(1040, f"{LISTING_BASE}{slot:02d}")
                for slot in range(2, int(_P["n_inputs_standard"]) + 1)
            ),
        ),
        outcomes=(
            _outcome(TEC9, Fraction(1, 2), 27735, Fraction(1, 10), 24961),
            _outcome(SAFARI, Fraction(1, 2), 100, Fraction(1, 10), 90),
        ),
        value=_valuation(10400, 0, Fraction(25051, 2), Fraction(1, 2)),
        t_days=Fraction(0),
        shared_listing_ids=frozenset({SHARED_LISTING}),
    )


def _k4() -> search.Candidate:
    """Kandidat 4: der 5er-Gold-Pfad ueber CSFloat - nur Paper-Trading (A1)."""
    return _candidate(
        collection=COLLECTION_GOLD,
        target_skin_id=GOLD_FN,
        way="B2",
        status=search.STATUS_EXACT,
        inputs=tuple(
            search.CandidateInput(
                listing_id=f"{CS_LISTING_BASE}{slot:02d}",
                marketplace=search.MARKET_CSFLOAT,
                skin_id=M4A1S,
                float_text=FLOAT_EXACT,
                norm=NORM_EXACT,
                price_cent=6000,
            )
            for slot in range(1, int(_P["n_inputs_gold"]) + 1)
        ),
        outcomes=(
            _outcome(
                GOLD_FN,
                Fraction(1),
                48751,
                Fraction(1, 5),
                39000,
                out_float=0.05,
                gold_item=GOLD_ITEM,
            ),
        ),
        value=_valuation(30000, 0, Fraction(39000), Fraction(1)),
        t_days=Fraction(7),
        contract_type=search.CONTRACT_GOLD,
        paper_trading_only=True,
    )


def _scan_result(candidates=(), *, budget_exhausted=False, universe=None):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a)."""
    build = pipeline.BuildResult(
        universe=_universe() if universe is None else universe,
        outcomes_in_universe=(M4A1S, SAFARI, TEC9),
        inputs_in_universe=(SAFARI,),
        skipped=(),
        budget_exhausted=budget_exhausted,
        requests_used=11,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN, 5er-Pfad zugelassen."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=("FN",), include_gold=True
    )


def _view(scan) -> viewmodel.ScanView:
    """Das Anzeigemodell zu einem `ScanResult`; `conn` nur fuer das Alter der Preisdaten."""
    conn = db.connect()
    try:
        return viewmodel.build(scan, _request(), NOW, conn)
    finally:
        conn.close()


def _state(*candidates, budget_exhausted=False, universe=None) -> webapp.AppState:
    """Ein Zustand mit genau diesen Kandidaten (Entscheidung 3 aus 14b: injiziert)."""
    scan = _scan_result(candidates, budget_exhausted=budget_exhausted, universe=universe)
    return webapp.AppState(view=_view(scan))


@pytest.fixture
def view() -> viewmodel.ScanView:
    """Das Modell des Gate-Szenarios: vier Kandidaten in der Reihenfolge 1, 2, 3, 4."""
    return _view(_scan_result((_k1(), _k2(), _k3(), _k4())))


@pytest.fixture
def state(view) -> webapp.AppState:
    """Der Zustand der App: das Modell plus der Pfad zum Stylesheet (14b, Entscheidung 3)."""
    return webapp.AppState(view=view)


# --- Parser (Festlegung B: Kopie aus 14b, um zwei Zugriffe ergaenzt) ----------------------------

_VOID = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)


class _Element:
    """Ein geschlossenes Element: Tag, Attribute, der enthaltene Text."""

    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parts: list[str] = []
        self.children: list[_Element] = []

    @property
    def text(self) -> str:
        return " ".join("".join(self.parts).split())

    def get(self, name):
        return self.attrs.get(name)

    def descendants(self):
        """Alle enthaltenen Elemente, in Dokumentreihenfolge (Ergaenzung zu 14b)."""
        for child in self.children:
            yield child
            yield from child.descendants()

    def by_tag(self, tag):
        """Die enthaltenen Elemente eines Tags (Ergaenzung zu 14b)."""
        return [element for element in self.descendants() if element.tag == tag]


class _Document(HTMLParser):
    """Minimaler Strukturpruefer: unbalancierte Tags landen in `errors` (kein `float` noetig)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[_Element] = []
        self.elements: list[_Element] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            self.elements.append(_Element(tag, attrs))
            return
        self.stack.append(_Element(tag, attrs))

    def handle_startendtag(self, tag, attrs):
        self.elements.append(_Element(tag, attrs))

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if not self.stack:
            self.errors.append(f"</{tag}> ohne offenes Element")
            return
        element = self.stack.pop()
        if element.tag != tag:
            self.errors.append(f"</{tag}> schliesst <{element.tag}>")
        self.elements.append(element)
        if self.stack:
            self.stack[-1].parts.append(f" {element.text} ")
            self.stack[-1].children.append(element)

    def handle_data(self, data):
        if self.stack:
            self.stack[-1].parts.append(data)

    def by_tag(self, tag):
        return [element for element in self.elements if element.tag == tag]

    def with_text(self, text):
        return [element for element in self.elements if element.text == text]


def _parse(response) -> _Document:
    """Rumpf als Dokument; unbalanciertes HTML ist ein Fehler, kein Ergebnis."""
    document = _Document()
    document.feed(response.body.decode("utf-8"))
    document.close()
    assert document.errors == [], document.errors
    assert document.stack == [], [element.tag for element in document.stack]
    return document


def _body(response) -> str:
    """Rumpf als Text - fuer Aussagen ueber sichtbare Texte."""
    return response.body.decode("utf-8")


# --- Zugriffe auf die Seite (Festlegungen C, D, F, G) -------------------------------------------

def _get(state, path: str):
    """Eine Antwort ohne Socket - bewusst ueber denselben Weg wie `serve`.

    Zerlegt wird mit `webapp.parse_target`, nicht von Hand: ein Test soll die Anfrage nie
    milder zerlegen als der Transport, sonst bliebe ein Befund wie F8 (leerer Parameter faellt
    ohne `keep_blank_values` weg) hier unbemerkt.
    """
    return webapp.route(*webapp.parse_target(path), state)


def _values(element) -> list[str]:
    """Die Texte aller Blattelemente eines Bereichs (Festlegung C)."""
    parts = [element, *element.descendants()]
    return [part.text for part in parts if not part.children]


def _shows(element, value: str) -> bool:
    """Ein Blatt des Bereichs zeigt diesen Wert - an Wortgrenzen, nie als Teilzahl (C)."""
    pattern = r"(?<![\d.,+\-])" + re.escape(value) + r"(?![\d.,])"
    return any(re.search(pattern, leaf) for leaf in _values(element))


def _block(document, prefix: str, contains=None):
    """Der kleinste Bereich, dessen Text mit `prefix` beginnt und mehr als ihn zeigt (G).

    `contains` grenzt weiter ein (z. B. "muss die Tabelle enthalten"), damit die Zusicherung
    nicht daran haengt, ob zwischen Ueberschrift und Inhalt noch ein `div` steht.
    """
    blocks = [
        element
        for element in document.elements
        if element.text.startswith(prefix)
        and len(_values(element)) > 1
        and (contains is None or contains(element))
    ]
    assert blocks != [], prefix
    return min(blocks, key=lambda element: len(list(element.descendants())))


def _has_block(document, prefix: str) -> bool:
    """Gibt es diesen Bereich ueberhaupt? (Fuer "kein Platzhalter"-Zusicherungen.)"""
    return any(
        element.text.startswith(prefix) and len(_values(element)) > 1
        for element in document.elements
    )


def _hrefs(document) -> list[str]:
    """Alle `href`-Werte der Seite - `<a>` ohne Ziel ist ein Fehler (Festlegung D)."""
    links = document.by_tag("a")
    for link in links:
        assert link.get("href") is not None, link.text
    return [link.get("href") for link in links]


def _detail_links(document) -> list[_Element]:
    """Die Links auf ein Detail, in Dokumentreihenfolge (Festlegung D)."""
    return [
        link
        for link in document.by_tag("a")
        if (link.get("href") or "").startswith(layout.DETAIL_PREFIX)
    ]


def _order(document) -> tuple[int, ...]:
    """Die Reihenfolge der angezeigten Kandidaten, gelesen aus den Detail-Links."""
    return tuple(
        int((link.get("href") or "").removeprefix(layout.DETAIL_PREFIX))
        for link in _detail_links(document)
    )


def _warnings(element) -> list[_Element]:
    """Die Warnungen eines Bereichs: Elemente mit `data-warning` (Festlegung F)."""
    return [
        part
        for part in [element, *element.descendants()]
        if part.get("data-warning") is not None
    ]


def _row_for(document, candidate) -> _Element:
    """Die Zeile eines Kandidaten: ihr Link auf das Detail umschliesst sie (Festlegung D)."""
    rows = [
        link
        for link in _detail_links(document)
        if link.get("href") == layout.detail_path(candidate.index)
    ]
    assert len(rows) == 1, candidate.index
    return rows[0]


def _has_body(element) -> bool:
    """Enthaelt der Bereich genau eine Tabelle mit `tbody`? (Eingrenzung fuer `_block`.)"""
    return len(element.by_tag("tbody")) == 1


def _outcome_rows(document) -> list[_Element]:
    """Die Zeilen der Outcome-Tabelle aus §2 (ohne Kopf- und Fusszeile)."""
    section = _block(document, HEAD_OUTCOMES, _has_body)
    return section.by_tag("tbody")[0].by_tag("tr")


def _input_rows(document) -> list[_Element]:
    """Die Zeilen der Input-Tabelle aus §1 (ohne Kopf- und Fusszeile)."""
    section = _block(document, HEAD_INPUTS, _has_body)
    return section.by_tag("tbody")[0].by_tag("tr")


# --- Namen der Routen (Festlegung A) -----------------------------------------------------------

def test_step14c_layout_carries_the_paths_and_the_three_sort_keys():
    """Festlegung A: Pfade und Sortierschluessel stehen in `web/layout.py`, nicht im Code."""
    assert layout.CANDIDATES_PATH == "/kandidaten"
    assert layout.DETAIL_PREFIX == "/kandidat/"
    assert layout.detail_path(3) == "/kandidat/3"
    assert layout.SORT_PARAM == "sort"
    assert layout.SORT_EV == "ev"
    assert layout.SORT_ROI == "roi"
    assert layout.SORT_COST == "kosten"
    assert layout.DEFAULT_SORT == layout.SORT_EV
    assert layout.SORT_OPTIONS == (
        (layout.SORT_EV, "EV"),
        (layout.SORT_ROI, "ROI"),
        (layout.SORT_COST, "Kosten"),
    )
    assert layout.sort_path(layout.SORT_ROI) == "/kandidaten?sort=roi"


def test_step14c_webapp_passes_the_new_paths_to_the_outside():
    """`webapp` bleibt die oeffentliche Flaeche - ein Aufrufer kennt nur eine Adresse."""
    assert webapp.CANDIDATES_PATH is layout.CANDIDATES_PATH
    assert webapp.DETAIL_PREFIX is layout.DETAIL_PREFIX
    assert webapp.detail_path is layout.detail_path
    for name in ("CANDIDATES_PATH", "DETAIL_PREFIX", "detail_path"):
        assert name in webapp.__all__, name


def test_step14c_webapp_all_lists_every_public_protocol_constant():
    """TASKS 14c2, Befund 1: die `STATUS_*`/`METHOD_*`/`*_NOTE`-Konstanten fehlen in `__all__`."""
    pattern = re.compile(r"(STATUS|METHOD)_[A-Z_]+|[A-Z][A-Z_]*_NOTE")
    public = {name for name in vars(webapp) if pattern.fullmatch(name)}
    assert len(public) >= 8, sorted(public)
    assert public <= set(webapp.__all__), sorted(public - set(webapp.__all__))
    for name in webapp.__all__:
        assert hasattr(webapp, name), name


def test_step14c_no_module_of_the_web_package_reaches_the_network_or_prints():
    """TASKS 14c2, Befund 2: die Zusicherung aus 14b deckt die Module unter `web/` mit ab."""
    root = Path(inspect.getfile(webapp))
    sources = [root, *sorted((root.parent / "web").glob("*.py"))]
    assert len(sources) >= 5, [path.name for path in sources]
    for path in sources:
        source = path.read_text(encoding="utf-8")
        assert "import requests" not in source, path.name
        assert "urllib.request" not in source, path.name
        assert re.search(r"^\s*print\(", source, re.MULTILINE) is None, path.name


# --- Das Szenario (Festlegung H) ---------------------------------------------------------------

def test_step14c_the_scenario_carries_the_pinned_numbers(view):
    """Festlegung H: die gepinnten Texte sind die des Modells - sonst prueft der Rest nichts."""
    assert view.count_text == "4"
    assert tuple(candidate.index for candidate in view.candidates) == MODEL_ORDER
    for candidate in view.candidates:
        index = candidate.index
        assert candidate.ev_text == EV_TEXT[index], index
        assert candidate.ev_exact_text == EV_EXACT_TEXT[index], index
        assert candidate.roi_text == ROI_TEXT[index], index
        assert candidate.roi_exact_text == ROI_EXACT_TEXT[index], index
        assert candidate.hitrate_text == HITRATE_TEXT[index], index
        assert candidate.c_total_text == C_TOTAL_TEXT[index], index
        assert candidate.c_in_text == C_IN_TEXT[index], index
        assert candidate.churn_cost_text == CHURN_TEXT[index], index
        assert candidate.target_market_hash_name_text == TARGET_NAME[index], index
        assert candidate.t_days_text == T_DAYS_TEXT[index], index
        assert candidate.max_repeats_text == MAX_REPEATS_TEXT[index], index
        assert candidate.collection == COLLECTION_OF[index], index
        assert candidate.prob_sum == Fraction(1), index


def test_step14c_the_scenario_separates_the_three_orders(view):
    """Festlegung H: jede Sortierung liefert eine andere Reihenfolge als das Modell."""
    by_index = {candidate.index: candidate for candidate in view.candidates}
    ev = sorted(by_index, key=lambda i: (-by_index[i].ev_exact, i))
    ev_cent = sorted(by_index, key=lambda i: (-by_index[i].ev_cent, i))
    roi = sorted(by_index, key=lambda i: (-by_index[i].roi, i))
    cost = sorted(by_index, key=lambda i: (by_index[i].c_total_cent, i))
    assert tuple(ev) == ORDER_EV
    assert tuple(ev_cent) == ORDER_EV_CENT
    assert tuple(roi) == ORDER_ROI
    assert tuple(cost) == ORDER_COST
    assert len({ORDER_EV, ORDER_EV_CENT, ORDER_ROI, ORDER_COST, MODEL_ORDER}) == 5


# --- Routing der beiden neuen Bildschirme (Entscheidungen 1 und 2) -----------------------------

def test_step14c_candidate_list_answers_200_as_utf8_html(state):
    """Entscheidung 1: `GET /kandidaten` liefert Bildschirm 2 als HTML in UTF-8."""
    response = _get(state, layout.CANDIDATES_PATH)
    assert response.status == 200
    assert response.content_type == webapp.HTML_CONTENT_TYPE
    assert isinstance(response.body, bytes)
    assert _body(response).startswith("<!DOCTYPE html>")


def test_step14c_detail_answers_200_for_every_index_of_the_model(state, view):
    """Entscheidung 1: `/kandidat/<index>` ist der `index` des Modells, nicht die Position."""
    for candidate in view.candidates:
        response = _get(state, layout.detail_path(candidate.index))
        assert response.status == 200, candidate.index
        assert response.content_type == webapp.HTML_CONTENT_TYPE
        document = _parse(response)
        assert _body(response).startswith("<!DOCTYPE html>")
        assert _shows(document.by_tag("main")[0], candidate.target_market_hash_name_text)


def test_step14c_detail_shows_exactly_the_requested_candidate(state, view):
    """Ein Detail zeigt einen Kandidaten - nicht den ersten, nicht den besten (Entscheidung 1).

    Unterschieden wird ueber `roi_exact_text` und `ev_exact_text`: die vier Kandidaten teilen
    sich Namen (die Outcomes des einen sind die Ziele des anderen) und Betraege, aber diese
    beiden Brueche sind je Kandidat verschieden.
    """
    for candidate in view.candidates:
        document = _parse(_get(state, layout.detail_path(candidate.index)))
        main = document.by_tag("main")[0]
        assert _shows(main, candidate.roi_exact_text), candidate.index
        assert _shows(main, candidate.ev_exact_text), candidate.index
        for other in view.candidates:
            if other.index == candidate.index:
                continue
            assert not _shows(main, other.roi_exact_text), (candidate.index, other.index)
            assert not _shows(main, other.ev_exact_text), (candidate.index, other.index)


def test_step14c_unknown_sort_value_is_400_with_the_rejected_value(state):
    """Entscheidung 2: ein still ignorierter Parameter versteckt einen Fehler."""
    for value in ("quatsch", "EV", "cost", "ev "):
        response = _get(state, f"{layout.CANDIDATES_PATH}?{layout.SORT_PARAM}={value}")
        assert response.status == 400, value
        assert response.content_type == webapp.TEXT_CONTENT_TYPE, value
        assert value.strip() in _body(response), value
    blank = webapp.route(layout.CANDIDATES_PATH, {layout.SORT_PARAM: [""]}, state)
    assert blank.status == 400
    assert blank.body != b""


def test_step14c_unknown_index_is_404_with_the_index_in_the_body(state):
    """Entscheidung 2: kein Kandidat unter diesem Index - kein Umweg, kein Ersatz."""
    for wanted in ("0", "5", "abc", "1.5", "-1"):
        response = _get(state, f"{layout.DETAIL_PREFIX}{wanted}")
        assert response.status == 404, wanted
        assert response.content_type == webapp.TEXT_CONTENT_TYPE, wanted
        assert wanted in _body(response), wanted


def test_step14c_both_new_screens_answer_405_for_other_methods(state):
    """Festlegung B aus 14b: die neuen Bildschirme schicken nichts ab - POST hat kein Ziel."""
    for path in (layout.CANDIDATES_PATH, layout.detail_path(1)):
        for method in ("POST", "PUT", "DELETE"):
            response = webapp.route(path, {}, state, method)
            assert response.status == 405, (path, method)
            assert ("Allow", "GET") in tuple(response.headers)
            assert _body(response).strip() != ""


def test_step14c_new_screens_without_a_scan_show_the_empty_note():
    """Entscheidung 2: ohne Scan ist die Anzeige leer und sagt das - sie ist kein Fehler."""
    empty = webapp.AppState()
    for path in (layout.CANDIDATES_PATH, layout.detail_path(1)):
        response = _get(empty, path)
        assert response.status == 200, path
        assert response.content_type == webapp.HTML_CONTENT_TYPE, path
        document = _parse(response)
        text = _body(response)
        assert webapp.EMPTY_NOTE in text, path
        assert _detail_links(document) == [], path
        assert re.search(r"\d,\d\d\s*[€%]", text) is None, path


def test_step14c_scan_without_candidates_keeps_the_head_and_invents_nothing():
    """Entscheidung 2: Liste mit Kopf und Hinweis; `/kandidat/1` ist dann 404."""
    state = _state()
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    assert _has_block(document, HEAD_LIST)
    assert _shows(_block(document, HEAD_LIST), "0")
    assert _detail_links(document) == []
    assert webapp.EMPTY_NOTE in _body(_get(state, layout.CANDIDATES_PATH))
    assert _get(state, layout.detail_path(1)).status == 404


def test_step14c_the_same_parameter_twice_is_400(state):
    """Entscheidung des Teamleiters (B1): eine mehrdeutige Anfrage wird abgewiesen.

    `?sort=ev&sort=roi` nennt zwei Sortierungen. Welche gemeint ist, weiss die App nicht;
    "die erste" oder "die letzte" waere eine geratene Auslegung (CLAUDE.md: pessimistisch
    bei Unsicherheit).
    """
    response = webapp.route(
        layout.CANDIDATES_PATH,
        {layout.SORT_PARAM: [layout.SORT_EV, layout.SORT_ROI]},
        state,
    )
    assert response.status == 400
    assert response.content_type == webapp.TEXT_CONTENT_TYPE
    assert layout.SORT_PARAM in _body(response)


def test_step14c_an_unknown_query_parameter_is_400_on_both_new_screens(state):
    """Entscheidung des Teamleiters (B2): ein still ignorierter Parameter versteckt einen
    Tippfehler. Der Name des abgelehnten Parameters steht im Rumpf.
    """
    for path in (layout.CANDIDATES_PATH, layout.detail_path(1)):
        response = _get(state, f"{path}?sortt={layout.SORT_ROI}")
        assert response.status == 400, path
        assert response.content_type == webapp.TEXT_CONTENT_TYPE, path
        assert "sortt" in _body(response), path
    detail = _get(state, f"{layout.detail_path(1)}?{layout.SORT_PARAM}={layout.SORT_EV}")
    assert detail.status == 400
    assert layout.SORT_PARAM in _body(detail)


def test_step14c_a_non_canonical_index_is_404(state):
    """Entscheidung des Teamleiters (B3): angenommen wird genau `layout.detail_path(index)`.

    `/kandidat/01` und `/kandidat/1/` sind andere Adressen als `/kandidat/1`; sie umzudeuten
    hiesse, eine zweite Schreibweise desselben Kandidaten zu erfinden.
    """
    for wanted in ("01", "1 ", "+1", "1/", "\u0663"):
        response = _get(state, f"{layout.DETAIL_PREFIX}{wanted}")
        assert response.status == 404, wanted
        assert response.content_type == webapp.TEXT_CONTENT_TYPE, wanted
    assert _get(state, layout.detail_path(1)).status == 200


def test_step14c_overview_still_ignores_the_sort_parameter(state):
    """14b (Festlegung A) bleibt gueltig: Bildschirm 1 wertet `sort` nicht aus."""
    plain = _get(state, webapp.OVERVIEW_PATH)
    sorted_query = _get(state, f"{webapp.OVERVIEW_PATH}?{layout.SORT_PARAM}={layout.SORT_ROI}")
    assert sorted_query.status == 200
    assert sorted_query.body == plain.body


# --- Zerlegen der Anfrage (Befund F8 des Gate-Reviewers) ---------------------------------------

def test_step14c_parse_query_keeps_a_parameter_without_a_value():
    """Befund F8: `parse_qs` wirft ohne `keep_blank_values=True` jeden leeren Parameter weg.

    Damit kaeme `?quatsch`, `?quatsch=` oder `?sort=` bei `route` als leere Anfrage an und
    bekaeme 200, obwohl Entscheidung B2 dafuer 400 zusagt. Die Zusicherung darf nicht in
    `serve` stehen: `serve` wird nach Entscheidung 1 nicht getestet.
    """
    assert webapp.parse_query("quatsch") == {"quatsch": [""]}
    assert webapp.parse_query("quatsch=") == {"quatsch": [""]}
    assert webapp.parse_query(f"{layout.SORT_PARAM}=") == {layout.SORT_PARAM: [""]}


def test_step14c_parse_query_reads_value_repetition_and_the_empty_query():
    """Ein Wert bleibt ein Wert, zwei bleiben zwei (B1 braucht beide), keiner ist keiner."""
    assert webapp.parse_query("") == {}
    assert webapp.parse_query(f"{layout.SORT_PARAM}={layout.SORT_EV}") == {
        layout.SORT_PARAM: [layout.SORT_EV]
    }
    assert webapp.parse_query(
        f"{layout.SORT_PARAM}={layout.SORT_EV}&{layout.SORT_PARAM}={layout.SORT_ROI}"
    ) == {layout.SORT_PARAM: [layout.SORT_EV, layout.SORT_ROI]}


def test_step14c_parse_query_decodes_percent_escapes_and_plus():
    """Prozentkodierung und `+` gehoeren zur Kodierung der Adresse, nicht zum Wert."""
    assert webapp.parse_query(f"{layout.SORT_PARAM}=a%20b+c%26d") == {
        layout.SORT_PARAM: ["a b c&d"]
    }


def test_step14c_parse_target_splits_the_path_and_leaves_it_undecoded():
    """B3: der Pfad geht so weiter, wie er ankam - `/kandidat/%31` ist nicht Kandidat 1."""
    assert webapp.parse_target(layout.CANDIDATES_PATH) == (layout.CANDIDATES_PATH, {})
    sorted_list = webapp.parse_target(
        f"{layout.CANDIDATES_PATH}?{layout.SORT_PARAM}={layout.SORT_ROI}"
    )
    assert sorted_list == (layout.CANDIDATES_PATH, {layout.SORT_PARAM: [layout.SORT_ROI]})
    escaped = f"{layout.DETAIL_PREFIX}%31"
    assert webapp.parse_target(escaped) == (escaped, {})


def test_step14c_a_parameter_without_a_value_is_400_through_the_whole_chain(state):
    """Die ganze Kette, so wie `serve` sie geht: `route(*parse_target(adresse), state)`.

    `?sort=` ist auf der Liste eine unbekannte Sortierung (der leere Wert), auf dem Detail ein
    unbekannter Parameter; `?quatsch` und `?quatsch=` sind auf beiden Bildschirmen unbekannt.
    Alle vier waren vor Befund F8 ein stilles 200.
    """
    for path in (layout.CANDIDATES_PATH, layout.detail_path(1)):
        for query in (f"{layout.SORT_PARAM}=", "quatsch", "quatsch="):
            response = webapp.route(path, webapp.parse_query(query), state)
            assert response.status == 400, (path, query)
            assert response.content_type == webapp.TEXT_CONTENT_TYPE, (path, query)
            chained = webapp.route(*webapp.parse_target(f"{path}?{query}"), state)
            assert chained == response, (path, query)


def test_step14c_an_escaped_index_stays_404_through_the_whole_chain(state):
    """B3 durch die ganze Kette: `/kandidat/%31` wird nicht zu `/kandidat/1` umgedeutet."""
    response = webapp.route(*webapp.parse_target(f"{layout.DETAIL_PREFIX}%31"), state)
    assert response.status == 404
    assert webapp.route(*webapp.parse_target(layout.detail_path(1)), state).status == 200


# --- Sortierung (Entscheidung 3) ---------------------------------------------------------------

def test_step14c_default_sort_is_ev_descending(state):
    """Nutzerfluss 5: "sortiert nach EV absteigend" - auch ohne `sort` in der Anfrage."""
    plain = _get(state, layout.CANDIDATES_PATH)
    explicit = _get(state, layout.sort_path(layout.SORT_EV))
    assert _order(_parse(plain)) == ORDER_EV
    assert _order(_parse(explicit)) == ORDER_EV
    assert _order(_parse(plain)) != MODEL_ORDER


def test_step14c_sort_ev_uses_the_exact_value_and_not_the_rounded_cent(state):
    """Entscheidung 3: sortiert wird ueber `ev_exact`; `ev_cent` waere gerundet und falsch."""
    order = _order(_parse(_get(state, layout.sort_path(layout.SORT_EV))))
    assert order == ORDER_EV
    assert order != ORDER_EV_CENT


def test_step14c_sort_roi_is_descending_over_the_fraction(state):
    """Entscheidung 3: `roi` sortiert ueber die Fraction, nicht ueber "13,67 %"."""
    order = _order(_parse(_get(state, layout.sort_path(layout.SORT_ROI))))
    assert order == ORDER_ROI
    assert order != ORDER_EV


def test_step14c_sort_by_cost_is_ascending_and_a_tie_breaks_by_index(state):
    """Entscheidung 3: `kosten` ueber `c_total_cent` aufsteigend, Gleichstand nach `index`."""
    order = _order(_parse(_get(state, layout.sort_path(layout.SORT_COST))))
    assert order == ORDER_COST
    assert order.index(2) < order.index(3)


def test_step14c_sorting_never_drops_or_duplicates_a_candidate(state, view):
    """Sortieren ist eine Umordnung: jede Sortierung zeigt jeden Kandidaten genau einmal."""
    for key, _label in layout.SORT_OPTIONS:
        order = _order(_parse(_get(state, layout.sort_path(key))))
        assert sorted(order) == sorted(candidate.index for candidate in view.candidates), key


# --- Bildschirm 2: die Liste (Entscheidung 8) --------------------------------------------------

def test_step14c_list_head_shows_the_count_from_the_model(state, view):
    """Entscheidung 8: der Kopf nennt die Anzahl aus dem Modell (`count_text`)."""
    head = _block(_parse(_get(state, layout.CANDIDATES_PATH)), HEAD_LIST)
    assert _shows(head, view.count_text)
    assert view.count_text == "4"


def test_step14c_list_head_carries_the_three_sort_links(state):
    """Entscheidung 8: drei Links `/kandidaten?sort=...`, der aktive ueber `data-active`."""
    for active, _label in layout.SORT_OPTIONS:
        document = _parse(_get(state, layout.sort_path(active)))
        buttons = [
            link
            for link in document.by_tag("a")
            if (link.get("href") or "").startswith(f"{layout.CANDIDATES_PATH}?")
        ]
        assert [button.text for button in buttons] == [
            label for _key, label in layout.SORT_OPTIONS
        ], active
        assert [button.get("href") for button in buttons] == [
            layout.sort_path(key) for key, _label in layout.SORT_OPTIONS
        ], active
        states = {
            key: button.get("data-active")
            for (key, _label), button in zip(layout.SORT_OPTIONS, buttons, strict=True)
        }
        assert states[active] == "true", active
        assert all(value == "false" for key, value in states.items() if key != active), active


def test_step14c_list_marks_the_default_sort_as_active(state):
    """Entscheidung 1: ohne `sort` ist `ev` der aktive Schalter - nicht keiner."""
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    active = [
        link
        for link in document.by_tag("a")
        if link.get("data-active") == "true"
        and (link.get("href") or "").startswith(f"{layout.CANDIDATES_PATH}?")
    ]
    assert [link.get("href") for link in active] == [layout.sort_path(layout.DEFAULT_SORT)]


def test_step14c_list_row_shows_number_target_collection_status_and_three_cells(state, view):
    """Entscheidung 8 und E: die Zeile traegt `index`, Ziel, Collection, Status und Zellen."""
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    for candidate in view.candidates:
        row = _row_for(document, candidate)
        assert _shows(row, str(candidate.index)), candidate.index
        assert _shows(row, candidate.target_market_hash_name_text), candidate.index
        assert _shows(row, candidate.collection), candidate.index
        assert _shows(row, candidate.status), candidate.index
        assert _shows(row, candidate.contract_type), candidate.index
        assert _shows(row, candidate.roi_text), candidate.index
        assert _shows(row, candidate.hitrate_text), candidate.index
        assert _shows(row, candidate.c_total_text), candidate.index


def test_step14c_list_cells_are_labelled_like_the_design(state):
    """Entwurf `rowsFor`: die drei Zellen heissen ROI, HitRate und Kosten C."""
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    for label in ("ROI", "HitRate", "Kosten C"):
        assert _shows(document.by_tag("main")[0], label), label


def test_step14c_every_list_row_links_to_its_detail(state, view):
    """Entscheidung 8 und Festlegung D: ein Link je Zeile, und er fuehrt auf ihr Detail."""
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    links = _detail_links(document)
    assert len(links) == len(view.candidates)
    for candidate in view.candidates:
        row = _row_for(document, candidate)
        assert row.get("href") == layout.detail_path(candidate.index)
        assert _get(state, row.get("href")).status == 200


def test_step14c_overview_rows_link_to_the_detail(state, view):
    """Entscheidung 9: die Zeilen der §2-Tabelle der Uebersicht fuehren auf das Detail."""
    document = _parse(_get(state, webapp.OVERVIEW_PATH))
    links = _detail_links(document)
    assert len(links) == len(view.candidates)
    assert _order(document) == MODEL_ORDER
    for row in document.by_tag("tr"):
        cells = [cell for cell in row.children if cell.tag == "td"]
        if not cells:
            continue
        assert [link.get("href") for link in row.by_tag("a")] != []


# --- Bildschirm 3, Kopf (Nutzerfluss 5, Entwurf `head1`/`head2`) -------------------------------

def test_step14c_detail_shows_the_age_of_the_price_data(state, view):
    """Nutzerfluss 5 nennt je Kandidat das "Alter der Preisdaten"; der Entwurf zeigt es in
    `head2`. Angezeigt wird `price_age_text` - der Wert, nicht seine Bewertung.

    Das widerspricht Entscheidung 7 nicht: die *Warnung* zum Preisalter haengt seit v7.1 #24
    (Schritt 14c3) an `price_age_level` und wird in `tests/test_step14c3_price_age.py`
    geprueft. Hier gibt es keinen Eintrag im `api_cache`, das Modell traegt also
    `price_age_min is None`, damit keine Stufe und keine Warnung; angezeigt wird der
    Geviertstrich des Modells und keine 0 - eine 0 waere die Aussage "eben erst geholt"
    (CLAUDE.md).
    """
    for candidate in view.candidates:
        document = _parse(_get(state, layout.detail_path(candidate.index)))
        ages = [leaf for leaf in _values(document.by_tag("main")[0]) if "Preisdaten" in leaf]
        assert len(ages) == 1, candidate.index
        assert candidate.price_age_min is None, candidate.index
        assert candidate.price_age_text == viewmodel.EM_DASH, candidate.index
        assert candidate.price_age_text in ages[0], candidate.index
        assert re.search(r"\d", ages[0].split("Preisdaten")[-1]) is None, candidate.index


def test_step14c_detail_head_shows_hitrate_contract_type_and_target_wear(state, view):
    """Nutzerfluss 5 nennt die HitRate je Kandidat; der Entwurf zeigt sie in der Kachelzeile.

    Dazu die beiden Werte aus `head1`, die das Modell ebenfalls traegt: `contract_type`
    (10er oder 5er) und `target_wear`. Die HitRate steht wie ROI und EV zweimal da - als
    Prozentanzeige und als exakter Bruch (Entscheidung 1 aus 14a).
    """
    for candidate in view.candidates:
        main = _parse(_get(state, layout.detail_path(candidate.index))).by_tag("main")[0]
        assert _shows(main, candidate.hitrate_text), candidate.index
        assert _shows(main, candidate.hitrate_exact_text), candidate.index
        assert _shows(main, candidate.contract_type), candidate.index
        assert _shows(main, candidate.target_wear), candidate.index


# --- Bildschirm 3, §1 Inputs (Entscheidung 4) --------------------------------------------------

def test_step14c_detail_inputs_show_slot_skin_float_norm_price_and_source(state, view):
    """Nutzerfluss 5: "Skin, exakter Float, norm_i, Preis, Listing-Link, Weg" - Fuss `C_in`."""
    candidate = view.candidates[0]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    section = _block(document, HEAD_INPUTS, _has_body)
    rows = _input_rows(document)
    assert len(rows) == len(candidate.inputs)
    for row, entry in zip(rows, candidate.inputs, strict=True):
        assert _shows(row, str(entry.slot)), entry.slot
        assert _shows(row, entry.skin_name_text), entry.slot
        assert _shows(row, entry.float_text), entry.slot
        assert _shows(row, entry.norm_text), entry.slot
        assert _shows(row, entry.price_text), entry.slot
        assert _shows(row, entry.listing_text), entry.slot
        assert _shows(row, entry.marketplace), entry.slot
    assert candidate.inputs[0].float_text == FLOAT_EXACT
    assert candidate.inputs[0].norm_text == NORM_TEXT
    assert _shows(section, candidate.c_in_text)
    assert _shows(section, "C_in")


def test_step14c_detail_planned_inputs_show_the_float_budget(state, view):
    """Nutzerfluss 5: bei Status geplant steht das Float-Budget je offenem Slot statt `norm`."""
    candidate = view.candidates[1]
    assert candidate.status == search.STATUS_PLANNED
    assert candidate.float_budget_text == BUDGET_TEXT
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    rows = _input_rows(document)
    assert len(rows) == len(candidate.inputs)
    for row, entry in zip(rows, candidate.inputs, strict=True):
        assert entry.planned is True
        assert _shows(row, candidate.float_budget_text), entry.slot
        assert _shows(row, viewmodel.EM_DASH), entry.slot
        assert _shows(row, entry.price_text), entry.slot


def test_step14c_detail_names_the_shared_listings_of_the_candidate(state, view):
    """3.5: "Markierung, wenn ein Input-Listing auch in einem anderen Kandidaten steckt"."""
    shared = view.candidates[2]
    clean = view.candidates[0]
    assert shared.shared_text == SHARED_LISTING
    assert clean.shared_text == viewmodel.EM_DASH
    section = _block(_parse(_get(state, layout.detail_path(shared.index))), HEAD_INPUTS, _has_body)
    assert _shows(section, SHARED_LISTING)
    assert _shows(section, "3.5")
    quiet = _block(_parse(_get(state, layout.detail_path(clean.index))), HEAD_INPUTS, _has_body)
    assert _shows(quiet, viewmodel.EM_DASH)
    assert not _shows(quiet, SHARED_LISTING)


def test_step14c_detail_marks_the_input_row_of_a_shared_listing(state, view):
    """Nutzerfluss 5: "Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
    Kandidaten steckt" (3.5) - je Zeile, nicht nur als Sammeltext unter der Tabelle.

    Handhabe ist `data-shared` an der Zeile, aus demselben Grund wie `data-warning` bei den
    Warnungen (Festlegung F): so ist die Markierung zaehlbar und ihr Sitz pruefbar, ohne dass
    der Test Wortlaut oder Farbe vorschreibt. Gerechnet wird nichts - verglichen werden zwei
    Felder des Modells (`InputView.listing_id` gegen `CandidateView.shared_listing_ids`).
    """
    shared = view.candidates[2]
    assert shared.shared_listing_ids == (SHARED_LISTING,)
    rows = _input_rows(_parse(_get(state, layout.detail_path(shared.index))))
    marked = [
        entry.listing_id
        for entry, row in zip(shared.inputs, rows, strict=True)
        if row.get("data-shared") is not None
    ]
    assert marked == [SHARED_LISTING]
    for row in rows:
        if row.get("data-shared") is not None:
            assert (row.get("data-shared") or "").strip() != ""
            assert _shows(row, SHARED_LISTING)
    clean = view.candidates[0]
    assert clean.shared_listing_ids == ()
    quiet = _input_rows(_parse(_get(state, layout.detail_path(clean.index))))
    assert [row for row in quiet if row.get("data-shared") is not None] == []


def test_step14c_the_input_source_is_text_and_no_screen_carries_a_foreign_url(state, view):
    """Nutzerfluss 5 nennt einen "Listing-Link" - das Modell traegt keine URL.

    `InputView` traegt `listing_id` und `listing_text`, sonst nichts; eine Steam- oder
    CSFloat-Adresse daraus zu bauen hiesse, sie zu erfinden (CLAUDE.md: nie schaetzen). Die
    Quelle steht darum als Text in §1, und keiner der beiden neuen Bildschirme traegt eine
    fremde Adresse ausser den Schriften des Entwurfs.
    """
    candidate = view.candidates[0]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    for row, entry in zip(_input_rows(document), candidate.inputs, strict=True):
        assert row.by_tag("a") == [], entry.slot
        assert _shows(row, entry.listing_text), entry.slot
        assert _shows(row, entry.marketplace), entry.slot
    for path in (layout.CANDIDATES_PATH, layout.detail_path(candidate.index)):
        text = _body(_get(state, path))
        external = re.findall(r"https?://[^\"\'\s]+", text)
        assert all(
            "fonts.googleapis.com" in url or "fonts.gstatic.com" in url for url in external
        ), path
        assert "steamcommunity.com" not in text, path
        assert "csfloat.com" not in text, path


# --- Bildschirm 3, §2 Outcome-Tabelle (Entscheidung 4) -----------------------------------------

def test_step14c_detail_outcome_table_shows_every_value_of_the_model(state, view):
    """Nutzerfluss 5: "Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust"."""
    candidate = view.candidates[0]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    rows = _outcome_rows(document)
    assert len(rows) == len(candidate.outcomes)
    for row, outcome in zip(rows, candidate.outcomes, strict=True):
        assert _shows(row, outcome.market_hash_name_text), outcome.skin_id
        assert _shows(row, outcome.wear_text), outcome.skin_id
        assert _shows(row, outcome.out_float_text), outcome.skin_id
        assert _shows(row, outcome.prob_text), outcome.skin_id
        assert _shows(row, outcome.prob_percent_text), outcome.skin_id
        assert _shows(row, outcome.sell_text), outcome.skin_id
        assert _shows(row, outcome.effective_sell_text), outcome.skin_id
        assert _shows(row, outcome.profit_text), outcome.skin_id
    assert candidate.outcomes[0].out_float_text == OUT_FLOAT_TEXT
    assert candidate.outcomes[0].profit_text == "+80,95 €"
    assert candidate.outcomes[1].profit_text == "-105,70 €"


def test_step14c_detail_outcome_table_shows_the_liquidity_discount(state, view):
    """3.1: `L(o)` gehoert an `sell(o)` - der effektive Erlös ist `sell x (1 - L)`."""
    candidate = view.candidates[0]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    rows = _outcome_rows(document)
    for row, outcome in zip(rows, candidate.outcomes, strict=True):
        assert _shows(row, outcome.discount_percent_text), outcome.skin_id
    assert _shows(_block(document, HEAD_OUTCOMES, _has_body), "L")


def test_step14c_detail_outcome_table_footer_shows_the_probability_sum_and_ev(state, view):
    """Entscheidung 4: der Fuss traegt `Σ P(o)` und `EV` - beide als Text des Modells."""
    candidate = view.candidates[0]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    section = _block(document, HEAD_OUTCOMES, lambda block: block.by_tag("tfoot"))
    footers = section.by_tag("tfoot")
    assert len(footers) == 1
    assert "Σ P(o)" in footers[0].text
    assert _shows(footers[0], candidate.prob_sum_text)
    assert _shows(footers[0], candidate.ev_text)


def test_step14c_detail_outcome_without_a_float_says_float_unknown(state, view):
    """2.3 v7.1 #19: ohne Float-Range entfaellt `outFloat_o` - geschaetzt wird nichts."""
    candidate = view.candidates[1]
    outcome = candidate.outcomes[2]
    assert outcome.out_float is None
    assert outcome.out_float_text == viewmodel.FLOAT_UNKNOWN
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    row = _outcome_rows(document)[2]
    assert _shows(row, viewmodel.FLOAT_UNKNOWN)
    assert _shows(row, outcome.wear_text)


def test_step14c_detail_outcome_without_a_price_shows_zero_and_no_estimate(state, view):
    """CLAUDE.md: fehlender Preis -> `sell = 0`; die Anzeige schreibt genau das hin."""
    candidate = view.candidates[1]
    outcome = candidate.outcomes[1]
    assert outcome.sell_cent == 0
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    row = _outcome_rows(document)[1]
    assert _shows(row, outcome.sell_text)
    assert _shows(row, outcome.effective_sell_text)
    assert _shows(row, outcome.profit_text)


# --- Bildschirm 3, §3 Beschaffung (Entscheidung 4) ---------------------------------------------

def test_step14c_detail_procurement_shows_the_seven_values_of_the_model(state, view):
    """3.2 und 0.1: Weg, Status, C_in, churn_cost, C_total, T_beschaffung, max_repeats."""
    for candidate in view.candidates:
        document = _parse(_get(state, layout.detail_path(candidate.index)))
        section = _block(document, HEAD_PROCUREMENT)
        for label in PROCUREMENT_LABELS:
            assert _shows(section, label), (candidate.index, label)
        assert _shows(section, candidate.way), candidate.index
        assert _shows(section, candidate.status), candidate.index
        assert _shows(section, candidate.c_in_text), candidate.index
        # Betraege als ganzes Blatt: "0,00 €" steckt als Teilstring in "300,00 €" (C).
        assert candidate.churn_cost_text in _values(section), candidate.index
        assert candidate.c_total_text in _values(section), candidate.index
        assert _shows(section, candidate.t_days_text), candidate.index
        # `max_repeats` ist "1" oder "—" - als Blatt, sonst traefe die "1" aus "Weg B1".
        assert candidate.max_repeats_text in _values(section), candidate.index


def test_step14c_detail_procurement_has_no_value_the_model_does_not_carry(state, view):
    """Entscheidung 4: keine Kacheln `p`/"Kaeufe", keine Zeitleiste - beides liegt in 14e."""
    for candidate in view.candidates:
        text = _body(_get(state, layout.detail_path(candidate.index)))
        for forbidden in FORBIDDEN_IN_PROCUREMENT:
            assert forbidden not in text, (candidate.index, forbidden)
        assert "p_pessimism" not in text, candidate.index
        assert "p_uniform" not in text, candidate.index


# --- Bildschirm 3, §4 Rechenweg (Entscheidungen 4, 5 und 6) ------------------------------------

def test_step14c_detail_math_chain_is_made_of_model_values_only(state, view):
    """Entscheidung 4: sell -> L -> effektiv -> EV (auch exakt) -> C_total -> ROI (auch exakt)."""
    for candidate in view.candidates:
        target = [
            outcome
            for outcome in candidate.outcomes
            if outcome.skin_id == candidate.target_skin_id
        ]
        assert len(target) == 1, candidate.index
        document = _parse(_get(state, layout.detail_path(candidate.index)))
        section = _block(document, HEAD_MATH)
        for value in (
            target[0].sell_text,
            target[0].discount_percent_text,
            target[0].effective_sell_text,
            candidate.ev_text,
            candidate.ev_exact_text,
            candidate.c_total_text,
            candidate.roi_text,
            candidate.roi_exact_text,
        ):
            assert _shows(section, value), (candidate.index, value)


def test_step14c_detail_math_shows_no_amount_that_is_not_a_model_value(state, view):
    """Entscheidung 8 aus 14b: die Weboberflaeche rechnet in §4 keine Zahl nach."""
    for candidate in view.candidates:
        target = next(
            outcome
            for outcome in candidate.outcomes
            if outcome.skin_id == candidate.target_skin_id
        )
        allowed = {
            target.sell_text,
            target.effective_sell_text,
            candidate.ev_text,
            candidate.c_total_text,
        }
        section = _block(_parse(_get(state, layout.detail_path(candidate.index))), HEAD_MATH)
        found = {
            match
            for leaf in _values(section)
            for match in re.findall(r"-?[\d.]*\d,\d\d\s€", leaf)
        }
        assert found <= allowed, (candidate.index, sorted(found - allowed))


def test_step14c_detail_fee_row_names_the_formula_without_a_number(state, view):
    """Entscheidung 5: `sell(o) = net(P25)` - die Gebuehr steckt schon drin, P25 fehlt im Modell."""
    candidate = view.candidates[0]
    section = _block(_parse(_get(state, layout.detail_path(candidate.index))), HEAD_MATH)
    text = section.text
    for key in FEE_PARAM_KEYS:
        assert key in text, key
    assert "netto" in text
    assert "0.05" not in text
    assert "0.10" not in text
    assert "0,05" not in text
    assert "0,10" not in text


def test_step14c_detail_math_chain_is_absent_without_a_target_outcome(state):
    """Entscheidung 6: ohne Outcome zum Ziel-Skin entfaellt die Zeile - kein Ersatz-Outcome."""
    orphan = _candidate(
        target_skin_id=TEC9,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=_ten_inputs(1147),
        outcomes=(
            _outcome(M4A1S, Fraction(2, 3), 21739, Fraction(1, 10), 19565),
            _outcome(SAFARI, Fraction(1, 3), 1000, Fraction(1, 10), 900),
        ),
        value=_valuation(11470, 0, Fraction(40030, 3), Fraction(2, 3)),
        t_days=Fraction(0),
    )
    state = _state(orphan)
    view = state.view
    candidate = view.candidates[0]
    assert all(
        outcome.skin_id != candidate.target_skin_id for outcome in candidate.outcomes
    )
    section = _block(_parse(_get(state, layout.detail_path(1))), HEAD_MATH)
    assert _shows(section, candidate.ev_text)
    assert _shows(section, candidate.c_total_text)
    assert _shows(section, candidate.roi_text)
    for outcome in candidate.outcomes:
        assert not _shows(section, outcome.sell_text), outcome.skin_id
        assert not _shows(section, outcome.effective_sell_text), outcome.skin_id


def test_step14c_detail_has_no_price_history_in_this_step(state, view):
    """Entscheidung 4: "§5 - Preisverlauf" ist Schritt 14f - kein Platzhalter, kein Diagramm."""
    for candidate in view.candidates:
        text = _body(_get(state, layout.detail_path(candidate.index)))
        assert "§5" not in text, candidate.index
        assert "Preisverlauf" not in text, candidate.index
        assert "<svg" not in text.lower(), candidate.index
        assert "polyline" not in text.lower(), candidate.index


# --- Bildschirm 3, Warnungen (Entscheidung 7) --------------------------------------------------

def test_step14c_detail_without_a_reason_shows_no_warning(state, view):
    """Entscheidung 7: ein Kandidat ohne Warnmerkmal bekommt keine erfundene Warnung.

    `_has_block` wird bewusst ohne weiteres Argument gerufen: zugesichert ist nicht nur
    "es gibt keinen Warnungsbereich, der Warnungen enthaelt", sondern "es gibt ueberhaupt
    keinen Warnungsbereich mit Inhalt". Das ist die staerkere Aussage und genau das, was
    `web/detail.py` mit Entscheidung 7 zusagt: ein Kandidat ohne Merkmal bekommt keinen
    Warnungsbereich, nicht einen leeren.
    """
    candidate = view.candidates[0]
    assert candidate.paper_trading_only is False
    assert candidate.shared_listing_ids == ()
    assert candidate.prob_sum == Fraction(1)
    assert all(outcome.out_float is not None for outcome in candidate.outcomes)
    assert all(outcome.sell_cent > 0 for outcome in candidate.outcomes)
    assert all(entry.planned is False for entry in candidate.inputs)
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    assert _warnings(document.by_tag("main")[0]) == []
    assert not _has_block(document, HEAD_WARNINGS)


def test_step14c_detail_warns_about_every_feature_the_model_carries(state, view):
    """Entscheidung 7: Status geplant, `float_unknown`, `sell = 0` - genau diese drei.

    Kandidat 2 traegt drei Merkmale und sonst keines; die Zahl der Warnungen ist damit
    ebenso Teil der Zusicherung wie ihr Inhalt (Festlegung F).
    """
    candidate = view.candidates[1]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    warnings = _warnings(_block(document, HEAD_WARNINGS, _warnings))
    assert len(warnings) == 3, [warning.text for warning in warnings]
    assert all((warning.get("data-warning") or "").strip() != "" for warning in warnings)
    texts = [warning.text for warning in warnings]
    assert any(candidate.status in text and BUDGET_TEXT in text for text in texts), texts
    assert any(viewmodel.FLOAT_UNKNOWN in text for text in texts), texts
    assert any(M4A1S_FN in text and "0,00 €" in text for text in texts), texts


def test_step14c_detail_warns_about_a_shared_listing(state, view):
    """3.5: "Ein Listing darf in der Anzeige nur einem Kandidaten zugeordnet werden"."""
    candidate = view.candidates[2]
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    warnings = _warnings(_block(document, HEAD_WARNINGS, _warnings))
    assert len(warnings) == 1, [warning.text for warning in warnings]
    assert SHARED_LISTING in warnings[0].text
    assert "3.5" in warnings[0].text


def test_step14c_detail_warns_that_the_gold_path_is_paper_trading_only(state, view):
    """Anhang A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading"."""
    candidate = view.candidates[3]
    assert candidate.paper_trading_only is True
    document = _parse(_get(state, layout.detail_path(candidate.index)))
    warnings = _warnings(_block(document, HEAD_WARNINGS, _warnings))
    assert len(warnings) == 1, [warning.text for warning in warnings]
    assert viewmodel.PAPER_TRADING_NOTE in warnings[0].text


def test_step14c_detail_warns_when_the_probabilities_do_not_sum_to_one(state):
    """2.1: "Summen muessen exakt 1 sein" - ein Modell, das das bricht, muss sichtbar sein."""
    broken = _candidate(
        target_skin_id=M4A1S,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=_ten_inputs(1147),
        outcomes=(
            _outcome(M4A1S, Fraction(2, 3), 21739, Fraction(1, 10), 19565),
            _outcome(SAFARI, Fraction(1, 6), 1000, Fraction(1, 10), 900),
        ),
        value=_valuation(11470, 0, Fraction(40030, 3), Fraction(2, 3)),
        t_days=Fraction(0),
    )
    state = _state(broken)
    candidate = state.view.candidates[0]
    assert candidate.prob_sum == Fraction(5, 6)
    document = _parse(_get(state, layout.detail_path(1)))
    warnings = _warnings(_block(document, HEAD_WARNINGS, _warnings))
    assert len(warnings) == 1, [warning.text for warning in warnings]
    assert candidate.prob_sum_text in warnings[0].text
    assert "P(o)" in warnings[0].text


def test_step14c_detail_warns_when_the_request_budget_was_exhausted():
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    state = _state(_k1(), budget_exhausted=True)
    assert state.view.budget_exhausted is True
    document = _parse(_get(state, layout.detail_path(1)))
    warnings = _warnings(_block(document, HEAD_WARNINGS, _warnings))
    assert len(warnings) == 1, [warning.text for warning in warnings]
    assert "Budget" in warnings[0].text


def test_step14c_detail_shows_no_warning_that_needs_an_unknown_threshold(state, view):
    """Entscheidung 7: keine Warnung ohne ein Merkmal des Modells - hier fehlt jedes.

    Die zwei Schwellen des Preisalters gibt es seit Schritt 14c3 (v7.1 #24). Die Zusicherung
    bleibt trotzdem richtig, nur mit anderer Begruendung: das Szenario dieses Tests hat
    keinen Eintrag im `api_cache`, alle vier Kandidaten tragen `price_age_min is None` und
    damit keine Stufe - also rendert keine der vier Seiten eine Zeile zum Alter.
    `N_sales_min` und `liquidity_discount` sind Schwellen der Rechnung (3.1); sie gehoeren
    auf keine Seite als Warnung.
    """
    for candidate in view.candidates:
        text = _body(_get(state, layout.detail_path(candidate.index)))
        assert "zu alt" not in text, candidate.index
        assert "veraltet" not in text, candidate.index
        assert "N_sales_min" not in text, candidate.index
        assert "liquidity_discount" not in text, candidate.index


# --- Kopfzeile und Navigation (Entscheidungen 9 und 10) ----------------------------------------

def test_step14c_header_carries_brand_and_the_three_tabs(state):
    """Entwurf: Marke, "Plan v7.1", drei Reiter - und kein `href`, der ins Leere fuehrt.

    Diese Zusicherung stand bis 14c2 als `test_step14b_header_carries_brand_and_the_three_tabs`
    in `tests/test_step14b_webapp.py` und ist mit Entscheidung 9 dorthin falsch geworden
    ("Kandidaten" ohne `href`). Sie ist umgezogen und erweitert, nicht geschwaecht
    (Entscheidung 10): "Uebersicht" und "Kandidaten" sind verlinkt, der jeweils aktive traegt
    `aria-current="page"`, "Params" bleibt bis 14f ohne Ziel und `aria-disabled="true"`.
    """
    screens = {
        webapp.OVERVIEW_PATH: "Übersicht",
        layout.CANDIDATES_PATH: "Kandidaten",
        layout.detail_path(1): "Kandidaten",
    }
    for path, current in screens.items():
        response = _get(state, path)
        document = _parse(response)
        text = _body(response)
        assert "CS2 Trade-up Scanner" in text, path
        assert "Plan v7.1" in text, path
        navs = document.by_tag("nav")
        assert len(navs) == 1, path
        tabs = [
            (tab.text, tab.get("href"), tab.get("aria-current"), tab.get("aria-disabled"))
            for tab in navs[0].children
        ]
        assert [label for label, _h, _c, _d in tabs] == [
            "Übersicht",
            "Kandidaten",
            "Params",
        ], path
        assert [(label, href) for label, href, _c, _d in tabs if href is not None] == [
            ("Übersicht", webapp.OVERVIEW_PATH),
            ("Kandidaten", layout.CANDIDATES_PATH),
        ], path
        assert [label for label, _h, mark, _d in tabs if mark == "page"] == [current], path
        params_tab = tabs[-1]
        assert params_tab[1] is None, path
        assert params_tab[3] == "true", path
        for href in _hrefs(document):
            assert _get(state, href).status == 200, (path, href)


def test_step14c_no_link_of_any_screen_leads_nowhere(state, view):
    """Entscheidung 9: ein committeter Zustand, in dem ein Link 404 liefert, ist ein Fehler."""
    paths = [
        webapp.OVERVIEW_PATH,
        layout.CANDIDATES_PATH,
        *[layout.sort_path(key) for key, _label in layout.SORT_OPTIONS],
        *[layout.detail_path(candidate.index) for candidate in view.candidates],
    ]
    for path in paths:
        document = _parse(_get(state, path))
        hrefs = _hrefs(document)
        assert hrefs != [], path
        for href in hrefs:
            assert href.startswith("/"), (path, href)
            assert _get(state, href).status == 200, (path, href)


def test_step14c_detail_links_back_to_the_list(state, view):
    """Entscheidung 9: das Detail traegt "← Zurueck" auf die Liste."""
    for candidate in view.candidates:
        document = _parse(_get(state, layout.detail_path(candidate.index)))
        back = [
            link
            for link in document.by_tag("a")
            if link.get("href") == layout.CANDIDATES_PATH and BACK_LABEL in link.text
        ]
        assert len(back) == 1, candidate.index


# --- Escaping (Entscheidung 2 aus 14b) ---------------------------------------------------------

NASTY_FINISH = 'A & B <script> "Zoll"'
"""Ein Finish mit `&`, `<`, `>` und `"`; so etwas kommt aus den Stammdaten herein."""

NASTY_INPUT_NAME = 'AWP | <Redline> & "Rot"'
"""Ein Input-Skin mit denselben Zeichen - er steht in §1 des Details."""


def _nasty_state() -> webapp.AppState:
    """Ein Kandidat, dessen Namen `|`, `&`, `<`, `"` und `★` tragen (Entscheidung 2 aus 14b)."""
    name = pipeline.gold_market_hash_name(("Bayonet", NASTY_FINISH, False), "FN")
    candidate = _candidate(
        collection=COLLECTION_GOLD,
        target_skin_id=name,
        way="B2",
        status=search.STATUS_EXACT,
        inputs=tuple(
            search.CandidateInput(
                listing_id=f"{CS_LISTING_BASE}{slot:02d}",
                marketplace=search.MARKET_CSFLOAT,
                skin_id=SAFARI,
                float_text=FLOAT_EXACT,
                norm=NORM_EXACT,
                price_cent=6000,
            )
            for slot in range(1, int(_P["n_inputs_gold"]) + 1)
        ),
        outcomes=(
            _outcome(
                name,
                Fraction(1),
                48751,
                Fraction(1, 5),
                39000,
                out_float=0.05,
                gold_item=("Bayonet", NASTY_FINISH, False),
            ),
        ),
        value=_valuation(30000, 0, Fraction(39000), Fraction(1)),
        t_days=Fraction(7),
        contract_type=search.CONTRACT_GOLD,
        paper_trading_only=True,
    )
    skins = {
        SAFARI: _skin(SAFARI, NASTY_INPUT_NAME),
        M4A1S: _skin(M4A1S, M4A1S_NAME),
        TEC9: _skin(TEC9, TEC9_NAME),
    }
    return _state(candidate, universe=_universe(skins=skins))


def test_step14c_values_from_the_model_are_escaped_on_both_new_screens():
    """Skin-Namen tragen `|` und `★`, Quellen koennen `&`, `<` und `"` liefern.

    Die Zusicherung sitzt auf dem rohen Rumpf und auf dem geparsten Dokument zugleich: waere
    ein Wert irgendwo unescaped - im Inhalt oder in einem Attribut -, stuende der rohe Name im
    Rumpf, und `name not in text` faellt. Dass ein Attributwert dabei auch als *ein* Attribut
    heil ankommt, prueft am Baustein
    `test_step14c_html_attributes_escape_a_hostile_attribute_value`; auf diesen beiden
    Bildschirmen traegt heute kein Attribut einen Modellnamen (Begruendung dort).
    """
    state = _nasty_state()
    name = state.view.candidates[0].target_market_hash_name_text
    assert "★" in name and "|" in name and "&" in name and "<" in name and '"' in name
    for path in (layout.CANDIDATES_PATH, layout.detail_path(1)):
        response = _get(state, path)
        assert response.status == 200, path
        document = _parse(response)
        text = _body(response)
        assert name not in text, path
        assert NASTY_INPUT_NAME not in text, path
        assert "&lt;script&gt;" in text, path
        assert "&amp;" in text, path
        assert "<script" not in text.lower(), path
        assert "★" in text, path
        assert any(name == leaf for leaf in _values(document.by_tag("main")[0])), path


def test_step14c_html_attributes_escape_a_hostile_attribute_value():
    """Die zweite Haelfte von Entscheidung 2 ("auch in Attributen"), am Baustein geprueft.

    Auf beiden Bildschirmen landet heute kein Modell*name* in einem Attribut - der einzige
    modellgespeiste Attributwert ist der ISO-Zeitstempel (`web/overview.py`). Eine Zusicherung
    auf der Seite ("jeder Attributwert, der den Namen traegt, traegt ihn ganz") liefe darum
    leer und sicherte nichts zu. Sie steht deshalb hier an `web/html.py`, wo die Attributwerte
    entstehen: `attributes(...)` ist die einzige Stelle, durch die ein Wert in ein Attribut
    kommt. Kommt spaeter ein Modellname in ein Attribut (etwa ein `title`), gehoert die
    Pruefung zurueck auf die Seite - erfunden wird ein solches Attribut hier nicht.
    """
    value = 'AK-47 | "Fire Serpent" <script>&amp; Zoll'
    markup = f'<div{web_html.attributes((("data-wert", value), ("class", "card")))}></div>'
    assert value not in markup
    document = _Document()
    document.feed(markup)
    document.close()
    assert document.errors == [], document.errors
    element = document.by_tag("div")[0]
    assert element.attrs == {"data-wert": value, "class": "card"}


def test_step14c_the_detail_link_of_a_nasty_name_carries_only_the_index():
    """Der Schluessel des Details ist `index` - kein Name landet je in einer Adresse."""
    state = _nasty_state()
    document = _parse(_get(state, layout.CANDIDATES_PATH))
    links = _detail_links(document)
    assert [link.get("href") for link in links] == [layout.detail_path(1)]
    assert _get(state, links[0].get("href")).status == 200


# --- UTF-8 und Rumpf als bytes (Entscheidung 2 aus 14b) ----------------------------------------

def test_step14c_every_response_of_the_new_routes_is_utf8_bytes(state):
    """Jede Antwort nennt `charset=utf-8` und traegt einen dekodierbaren Rumpf."""
    responses = [
        _get(state, layout.CANDIDATES_PATH),
        _get(state, layout.sort_path(layout.SORT_COST)),
        _get(state, f"{layout.CANDIDATES_PATH}?{layout.SORT_PARAM}=quatsch"),
        _get(state, layout.detail_path(1)),
        _get(state, f"{layout.DETAIL_PREFIX}99"),
        webapp.route(layout.CANDIDATES_PATH, {}, state, "POST"),
    ]
    for response in responses:
        assert isinstance(response.body, bytes)
        assert "charset=utf-8" in response.content_type
        response.body.decode("utf-8")
