"""Schritt 14c3 - Alter der Preisdaten zweistufig bewertet (v7.1 #24).

Spezifikation: docs/PLAN.md, Aenderungsprotokoll v7.1 Eintrag #24 (der Wortlaut steht unten),
"Nutzerfluss" Schritt 5 ("Alter der Preisdaten"), 3.1 (`pricehistory`, Cache-TTL), v7.1 #21
(`api_cache`), `docs/TASKS.md` Zeile 14c3 und der Block "Alter der Preisdaten" in `params.yaml`.

Plan-Wortlaut, der hier gesichert wird (#24)
============================================

    Nutzerfluss 5/3.1: Das Alter der Preisdaten je Kandidat ist das Alter des
    `pricehistory`-Eintrags im `api_cache` fuer das Ziel-Outcome. Es wird angezeigt
    (Geviertstrich, wenn kein Eintrag vorliegt - nie eine 0) und bewertet, zweistufig:
    `price_age_notice_min` (Default 1440 = `price_cache_ttl_min.pricehistory`; der Preis
    waere bei einem Scan jetzt neu geholt worden) und `price_age_warn_min` (Default
    10080 = 7 Tage, die Handelssperre aus `b2_trade_protection_days`/`t_days_default.hold`;
    der Preis ist aelter als die Haltefrist, die er bewerten soll). Unterhalb der ersten
    Schwelle erscheint nichts, dazwischen ein Hinweis, ab der zweiten eine Warnung. Die
    Stufe aendert nur die Anzeige: `sell(o)` und der EV bleiben unberuehrt - ein alter Preis
    wird nicht abgewertet, sondern kenntlich gemacht (nie schaetzen). Ohne Cache-Eintrag gibt
    es keine Stufe und keine Warnung, nur den Geviertstrich.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14c3)
=============================================================

E1. Die Stufe ist eine Aussage des Modells, nicht der Oberflaeche: `viewmodel.CandidateView`
    bekommt das Feld `price_age_level: str | None`, das `build()` aus `price_age_min` und den
    zwei Parametern bestimmt; dazu die oeffentlichen Konstanten `viewmodel.PRICE_AGE_NOTICE`
    und `viewmodel.PRICE_AGE_WARN`. Ob ein Preis alt ist, ist eine Eigenschaft des
    Scanergebnisses und gilt auch fuer die Kommandozeile; `web/` formatiert nur und liest
    `params.yaml` nicht (Entscheidung 8 aus 14b: die Oberflaeche rechnet und vergleicht keine
    Zahl).
E2. Die Schwellen kommen aus `params.yaml` (`price_age_notice_min`, `price_age_warn_min`),
    wie jede Zahl. Auch dieser Test schreibt keine der beiden Zahlen hin: er holt sie aus den
    Parametern und rechnet seine Grenzfaelle daraus, damit er beim Verstellen der Parameter
    mitwandert.
E3. Grenzen sind einschliesslich ("ab"): `price_age_min >= price_age_warn_min` ist die
    Warnstufe, sonst `>= price_age_notice_min` die Hinweisstufe, sonst keine (`None`). Die
    Warnstufe gewinnt gegen die Hinweisstufe. Geprueft werden alle vier Grenzfaelle.
E4. Kein Cache-Eintrag heisst keine Stufe: `price_age_min is None` ergibt
    `price_age_level is None`, keine Warnung und weiter den Geviertstrich. Eine 0 oder eine
    Stufe zu behaupten waere geschaetzt (CLAUDE.md).
E5. Ein negatives Alter (die Uhr laeuft hinter den Cache-Eintrag) ergibt keine Stufe - es
    liegt unterhalb der ersten Schwelle - und wird weiter so angezeigt, wie es ist. Der Test
    haelt das fest, damit niemand spaeter auf 0 schiebt und damit eine kaputte Uhr versteckt.
E6. `sell(o)`, `EV`, `ROI`, `HitRate` und die Kandidatenreihenfolge aendern sich durch die
    Stufe NICHT. Das ist der Kern von #24: ein alter Preis wird kenntlich gemacht, nicht
    abgewertet - abwerten waere schaetzen.
E7. Die Anzeige: die Stufe erscheint im Detail im Bereich "Warnungen" als Zeile mit
    `data-warning` wie die anderen (Festlegung F aus 14c2). Hinweis- und Warnstufe tragen
    verschiedene `data-warning`-Werte und verschiedene Wortlaute ("Hinweis" bzw. "Warnung"),
    damit sie unterscheidbar sind. Der Text nennt das Alter (`price_age_text`) und die
    ueberschrittene Schwelle. Unterhalb der ersten Schwelle erscheint keine Zeile. Die
    optische Gewichtung der beiden Stufen ist 14c4, nicht dieser Schritt.
E8. `json_payload` bleibt feldgleich: die Stufe kommt NICHT in die JSON-Ausgabe (Schritt 13b
    haelt deren Felder fest; ein zusaetzliches Feld waere eine Vertragsaenderung ohne Anlass).
E9. Die beiden 14c2-Tests, die betroffen sein koennten
    (`test_step14c_detail_without_a_reason_shows_no_warning` und
    `test_step14c_detail_shows_no_warning_that_needs_an_unknown_threshold`), bleiben
    unveraendert und bleiben wahr: im 14c2-Szenario ist der `api_cache` leer, alle vier
    Kandidaten tragen `price_age_min is None` (nachgemessen), also gibt es dort nach E4 weder
    Stufe noch Zeile.

Festlegungen dieses Tests (aus den Entscheidungen abgeleitet, hier gepinnt)
==========================================================================

A.  Namen: `viewmodel.PRICE_AGE_NOTICE` und `viewmodel.PRICE_AGE_WARN` (E1 stellt die Wahl
    frei; der Test trifft sie, weil er zuerst geschrieben wird). Ihre Werte bleiben frei -
    geprueft wird, dass es zwei verschiedene, nichtleere Zeichenketten sind.
B.  Kein eigener Parser: uebernommen ist der winzige HTML-Parser aus
    `tests/test_step14c_webapp.py` in derselben Form (Kopie, kein Import; `tests/` ist kein
    Paket, und die 14b/14c-Module sind gepinnt). Enthalten ist nur, was hier gebraucht wird.
C.  Die Altersstufe wird auf beiden Ebenen geprueft: am Modell (`viewmodel.build` liefert die
    Stufe) und an der Seite (`webapp.route` rendert die Zeile). Kein Socket, kein Netzwerk.
D.  Die Zeile zum Alter ist die Warnung, deren Text `candidate.price_age_text` enthaelt. So
    haengt der Zugriff nicht am Wortlaut, sondern an einem Wert des Modells.
E.  "Die ueberschrittene Schwelle wird genannt" gilt als erfuellt, wenn im Text entweder der
    params-Schluessel (`price_age_notice_min`/`price_age_warn_min`) oder die Zahl selbst
    steht. Beides ist zulaessig: die Oberflaeche darf die Zahl nicht selbst hinschreiben
    (E1/E2), der Schluesselname ist der Weg, den `web/detail.py` bei der Gebuehr schon geht
    (`_FEE_NOTE`: "params: fee_steam, fee_game, fee_min_cent"). Geprueft wird das an einem
    Alter, das nicht auf der Schwelle liegt - sonst stuende die Zahl schon im Alterstext.
F.  Das Szenario ist von Hand gebaut wie in 14b/14c: zwei Kandidaten mit gleicher Bewertung
    und verschiedenen Ziel-Outcomes (verschiedene Ziele, weil der Cache-Schluessel der
    Market-Hash-Name des Ziel-Outcomes ist). Keiner traegt ein anderes Warnmerkmal, damit
    jede gezaehlte Warnung die des Alters ist.
G.  Das Alter wird gesetzt, indem der Test einen `api_cache`-Eintrag mit
    `fetched_at = NOW - <Alter>` schreibt - denselben Weg, den `steam_client` geht
    (`db.put_cached(..., now.isoformat(), body)`, v7.1 #21). Der Rumpf des Eintrags spielt
    keine Rolle; das Modell liest nur den Zeitstempel.

Was hier NICHT geprueft wird
============================

*   Die optische Gewichtung der beiden Stufen (Farbe, Rang im Warnungsblock) - 14c4 arbeitet
    den Warnungsblock ohnehin um; hier ist nur zugesichert, dass die Stufen maschinell
    (`data-warning`) und im Wortlaut unterscheidbar sind.
*   Eine dritte Stufe, ein "Alter des Scans", eine Umrechnung in Stunden oder Tage (das Alter
    lesbar darzustellen ist 14c4) und jede Auswirkung der Stufe auf die Rechnung - letztere
    ist nach #24 ausgeschlossen und wird als Ausschluss geprueft (E6).
*   Ob der Cache-Eintrag inhaltlich zum Ziel-Outcome passt: das Modell liest nur den
    Zeitstempel des Eintrags (v7.1 #21), der Rumpf ist hier belanglos.

Beruehrte Annahmen aus Anhang A: keine. #24 leitet beide Schwellen aus gesetzten Parametern
ab (`price_cache_ttl_min.pricehistory`, `b2_trade_protection_days`/`t_days_default.hold`);
A3 (Handelssperre) steht hinter der zweiten Schwelle, wird hier aber nicht gemessen.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import json
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tradeup import db, params, pipeline, rules, search, steam_client, valuation, viewmodel, webapp
from tradeup import web as web_package
from tradeup.schema.model import Skin
from tradeup.web import layout

_P = params.load()
UTC = datetime.UTC
NOW = datetime.datetime(2026, 9, 10, 12, tzinfo=UTC)

# --- Die zwei Schwellen (E2: aus params.yaml, nie hier hingeschrieben) --------------------------

NOTICE_MIN = int(_P["price_age_notice_min"])
"""Ab hier ein Hinweis (#24): der Preis waere bei einem Scan jetzt neu geholt worden."""

WARN_MIN = int(_P["price_age_warn_min"])
"""Ab hier eine Warnung (#24): aelter als die Haltefrist, die er bewerten soll."""

NOTICE_KEY = "price_age_notice_min"
WARN_KEY = "price_age_warn_min"
"""Die params-Schluessel; sie duerfen im Warnungstext stehen (Festlegung E)."""

_MINUTE = datetime.timedelta(minutes=1)
"""Die Einheit des Alters (#24: "Alter ... in Minuten"); eine Umrechnung, keine Stellschraube."""

_STEP = 1
"""Ein Schritt der Einheit: "knapp unter der Schwelle" ist eine Minute darunter (E3)."""

# --- Szenario (Festlegung F) --------------------------------------------------------------------

COLLECTION = "collection-set-dust-2"

SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
SAFARI_NAME = "AK-47 | Safari Mesh"
M4A1S_NAME = "M4A1-S | VariCamo"
SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"

TARGET_NAME = {1: SAFARI_FN, 2: M4A1S_FN}
"""Der Cache-Schluessel je Kandidat: der Market-Hash-Name seines Ziel-Outcomes (#24)."""

FLOAT_EXACT = "0.06519339233636856"
NORM_EXACT = 0.007018097751849409
OUT_FLOAT = 0.0038889681970750985

LISTING_BASE = "40386551"
CACHE_BODY = "{}"
"""Der Rumpf des Cache-Eintrags; das Modell liest nur `fetched_at` (v7.1 #21)."""

C_MAX = 31000
HR_MIN = Fraction(1, 2)

PRICE_CENT = 1000
C_IN_CENT = PRICE_CENT * int(_P["n_inputs_standard"])
SELL_CENT = 13334
DISCOUNT = Fraction(1, 10)
EFFECTIVE_CENT = 12000
EV_EXACT = Fraction(EFFECTIVE_CENT)
HITRATE = Fraction(1)
"""Beide Kandidaten tragen dieselbe Bewertung - Unterschied ist allein das Alter (E6)."""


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


def _universe() -> search.Universe:
    """Zwei Skins, eine Collection; keine Preise - `max_repeats` bleibt unbekannt (0.1)."""
    return search.Universe(
        skins={SAFARI: _skin(SAFARI, SAFARI_NAME), M4A1S: _skin(M4A1S, M4A1S_NAME)},
        collections={COLLECTION: rules.CollectionInfo(collection_id=COLLECTION, gold_pool=())},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _valuation() -> valuation.Valuation:
    """Die Bewertung beider Kandidaten: `ev_cent = floor(EV)`, `ROI = EV / C_total - 1`."""
    return valuation.Valuation(
        c_in_cent=C_IN_CENT,
        churn_cost_cent=0,
        c_total_cent=C_IN_CENT,
        ev_exact=EV_EXACT,
        ev_cent=int(EV_EXACT),
        roi=EV_EXACT / C_IN_CENT - 1,
        hitrate=HITRATE,
    )


def _candidate(target_skin_id: str) -> search.Candidate:
    """Ein Kandidat ohne jedes Warnmerkmal: exakt, ein Outcome mit `P(o) = 1` und Preis."""
    return search.Candidate(
        collection=COLLECTION,
        target_wear="FN",
        target_skin_id=target_skin_id,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=tuple(
            search.CandidateInput(
                listing_id=f"{LISTING_BASE}{slot:02d}",
                marketplace=search.MARKET_STEAM,
                skin_id=SAFARI,
                float_text=FLOAT_EXACT,
                norm=NORM_EXACT,
                price_cent=PRICE_CENT,
            )
            for slot in range(1, int(_P["n_inputs_standard"]) + 1)
        ),
        outcomes=(
            search.CandidateOutcome(
                skin_id=target_skin_id,
                out_float=OUT_FLOAT,
                wear="FN",
                prob=Fraction(1),
                sell_cent=SELL_CENT,
                discount=DISCOUNT,
                effective_sell_cent=EFFECTIVE_CENT,
                gold_item=None,
            ),
        ),
        avg_norm=NORM_EXACT,
        avg_norm_max=0.07,
        float_budget_per_slot=None,
        valuation=_valuation(),
        t_days=Fraction(0),
        shared_listing_ids=frozenset(),
        contract_type=search.CONTRACT_STANDARD,
        paper_trading_only=False,
    )


def _scan_result(candidates):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde (14a)."""
    build = pipeline.BuildResult(
        universe=_universe(),
        outcomes_in_universe=(SAFARI, M4A1S),
        inputs_in_universe=(SAFARI,),
        skipped=(),
        budget_exhausted=False,
        requests_used=2,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _request() -> search.SearchRequest:
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=("FN",), include_gold=False
    )


def _view(ages) -> viewmodel.ScanView:
    """Das Modell zu zwei Kandidaten; `ages` gibt je Kandidatennummer das Alter in Minuten.

    Wer keinen Eintrag bekommen soll, fehlt in `ages` - dann gibt es zu seinem Ziel-Outcome
    keinen `pricehistory`-Eintrag im `api_cache` und das Alter bleibt unbekannt (E4).
    """
    conn = db.connect()
    try:
        for index, minutes in ages.items():
            db.put_cached(
                conn,
                steam_client.ENDPOINT_PRICEHISTORY,
                TARGET_NAME[index],
                (NOW - datetime.timedelta(minutes=minutes)).isoformat(),
                CACHE_BODY,
            )
        scan = _scan_result((_candidate(SAFARI), _candidate(M4A1S)))
        return viewmodel.build(scan, _request(), NOW, conn)
    finally:
        conn.close()


def _first(minutes: int | None) -> viewmodel.CandidateView:
    """Der erste Kandidat mit genau diesem Alter (oder ohne Cache-Eintrag)."""
    return _view({} if minutes is None else {1: minutes}).candidates[0]


def _state(ages) -> webapp.AppState:
    """Der Zustand der App zu diesen Altern (Entscheidung 3 aus 14b: injiziert)."""
    return webapp.AppState(view=_view(ages))


@pytest.fixture
def fresh() -> viewmodel.CandidateView:
    """Ein Kandidat knapp unterhalb der ersten Schwelle - der stille Fall (E3)."""
    return _first(NOTICE_MIN - _STEP)


@pytest.fixture
def noticed() -> viewmodel.CandidateView:
    """Ein Kandidat auf der ersten Schwelle: Hinweisstufe (E3)."""
    return _first(NOTICE_MIN)


@pytest.fixture
def warned() -> viewmodel.CandidateView:
    """Ein Kandidat auf der zweiten Schwelle: Warnstufe (E3)."""
    return _first(WARN_MIN)


# --- Parser (Festlegung B: Kopie aus 14c, auf das Noetige gekuerzt) -----------------------------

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
        """Alle enthaltenen Elemente, in Dokumentreihenfolge."""
        for child in self.children:
            yield child
            yield from child.descendants()

    def by_tag(self, tag):
        """Die enthaltenen Elemente eines Tags."""
        return [element for element in self.descendants() if element.tag == tag]


class _Document(HTMLParser):
    """Minimaler Strukturpruefer: unbalancierte Tags landen in `errors`."""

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


def _parse(response) -> _Document:
    """Rumpf als Dokument; unbalanciertes HTML ist ein Fehler, kein Ergebnis."""
    document = _Document()
    document.feed(response.body.decode("utf-8"))
    document.close()
    assert document.errors == [], document.errors
    assert document.stack == [], [element.tag for element in document.stack]
    return document


# --- Zugriffe auf die Seite (Festlegungen C, D) -------------------------------------------------

def _get(state, path: str):
    """Eine Antwort ohne Socket - ueber denselben Weg wie `serve` (wie in 14b/14c)."""
    return webapp.route(*webapp.parse_target(path), state)


def _main(state, candidate) -> _Element:
    """Der Inhaltsbereich der Detailseite eines Kandidaten."""
    return _parse(_get(state, layout.detail_path(candidate.index))).by_tag("main")[0]


def _values(element) -> list[str]:
    """Die Texte aller Blattelemente eines Bereichs (Festlegung C aus 14c)."""
    parts = [element, *element.descendants()]
    return [part.text for part in parts if not part.children]


def _warnings(element) -> list[_Element]:
    """Die Warnungen eines Bereichs: Elemente mit `data-warning` (Festlegung F aus 14c2)."""
    return [
        part for part in [element, *element.descendants()] if part.get("data-warning") is not None
    ]


def _age_lines(main, candidate) -> list[_Element]:
    """Die Warnungszeilen, die das Alter des Kandidaten nennen (Festlegung D)."""
    return [line for line in _warnings(main) if candidate.price_age_text in line.text]


def _age_line(state, candidate) -> _Element:
    """Genau eine Zeile zum Alter - zwei waeren eine doppelte Aussage."""
    lines = _age_lines(_main(state, candidate), candidate)
    assert len(lines) == 1, [line.text for line in lines]
    return lines[0]


def _names_threshold(text: str, key: str, minutes: int) -> bool:
    """Nennt der Text die ueberschrittene Schwelle - als Schluessel oder als Zahl? (E)"""
    return key in text or str(minutes) in text


def _order(document) -> tuple[int, ...]:
    """Die Reihenfolge der angezeigten Kandidaten, gelesen aus den Detail-Links (14c, D)."""
    return tuple(
        int((link.get("href") or "").removeprefix(layout.DETAIL_PREFIX))
        for link in document.by_tag("a")
        if (link.get("href") or "").startswith(layout.DETAIL_PREFIX)
    )


# --- Die zwei Schwellen in params.yaml (E2) ----------------------------------------------------

def test_step14c3_params_carry_both_thresholds_derived_from_other_numbers():
    """#24: beide Schwellen sind abgeleitet, keine ist frei gewaehlt.

    `price_age_notice_min` ist `price_cache_ttl_min.pricehistory` ("der Preis waere bei einem
    Scan jetzt neu geholt worden"), `price_age_warn_min` sind die 7 Tage der Handelssperre
    aus `b2_trade_protection_days` und `t_days_default.hold` ("der Preis ist aelter als die
    Haltefrist, die er bewerten soll"). Der Test rechnet die Tage in Minuten um, statt eine
    Zahl hinzuschreiben (E2).
    """
    assert NOTICE_MIN == int(_P["price_cache_ttl_min"]["pricehistory"])
    hold_days = int(_P["b2_trade_protection_days"])
    assert hold_days == int(_P["t_days_default"]["hold"])
    assert WARN_MIN == datetime.timedelta(days=hold_days) // _MINUTE
    assert NOTICE_MIN < WARN_MIN


# --- Die Stufe am Modell (E1, E3) --------------------------------------------------------------

def test_step14c3_viewmodel_carries_the_two_levels_as_public_constants():
    """E1: die Stufe ist eine Aussage des Modells - es benennt sie, nicht die Oberflaeche.

    Die Werte bleiben frei (Festlegung A); zugesichert ist, dass es zwei verschiedene,
    nichtleere Zeichenketten sind und dass `CandidateView` ein Feld `price_age_level` traegt.
    """
    assert isinstance(viewmodel.PRICE_AGE_NOTICE, str)
    assert isinstance(viewmodel.PRICE_AGE_WARN, str)
    assert viewmodel.PRICE_AGE_NOTICE.strip() != ""
    assert viewmodel.PRICE_AGE_WARN.strip() != ""
    assert viewmodel.PRICE_AGE_NOTICE != viewmodel.PRICE_AGE_WARN
    fields = {field.name: field for field in dataclasses.fields(viewmodel.CandidateView)}
    assert "price_age_level" in fields


def test_step14c3_below_the_first_threshold_there_is_no_level(fresh):
    """#24: "Unterhalb der ersten Schwelle erscheint nichts" - knapp darunter also keine Stufe."""
    assert fresh.price_age_min == NOTICE_MIN - _STEP
    assert fresh.price_age_level is None


def test_step14c3_the_first_threshold_is_inclusive(noticed):
    """#24: "dazwischen ein Hinweis" - die Grenze ist einschliesslich ("ab", E3)."""
    assert noticed.price_age_min == NOTICE_MIN
    assert noticed.price_age_level == viewmodel.PRICE_AGE_NOTICE
    assert _first(NOTICE_MIN + _STEP).price_age_level == viewmodel.PRICE_AGE_NOTICE


def test_step14c3_below_the_second_threshold_it_stays_a_notice():
    """#24: bis zur zweiten Schwelle bleibt es der Hinweis, nicht schon die Warnung (E3)."""
    candidate = _first(WARN_MIN - _STEP)
    assert candidate.price_age_min == WARN_MIN - _STEP
    assert candidate.price_age_level == viewmodel.PRICE_AGE_NOTICE


def test_step14c3_the_second_threshold_is_inclusive_and_wins(warned):
    """#24: "ab der zweiten eine Warnung" - einschliesslich, und sie gewinnt gegen den Hinweis."""
    assert warned.price_age_min == WARN_MIN
    assert warned.price_age_level == viewmodel.PRICE_AGE_WARN
    older = _first(WARN_MIN * 2)
    assert older.price_age_level == viewmodel.PRICE_AGE_WARN


def test_step14c3_without_a_cache_entry_there_is_no_level():
    """#24: "Ohne Cache-Eintrag gibt es keine Stufe und keine Warnung, nur den Geviertstrich"."""
    candidate = _first(None)
    assert candidate.price_age_min is None
    assert candidate.price_age_level is None
    assert candidate.price_age_text == viewmodel.EM_DASH


def test_step14c3_a_negative_age_has_no_level_and_is_shown_as_it_is():
    """E5: eine Uhr hinter dem Cache-Eintrag wird nicht auf 0 geschoben, sondern gezeigt.

    Ein negatives Alter liegt unterhalb der ersten Schwelle und ergibt darum keine Stufe.
    Angezeigt wird es weiter so, wie es ist - eine auf 0 geschobene Anzeige versteckte eine
    kaputte Uhr und waere die Aussage "eben erst geholt" (CLAUDE.md: nie schaetzen).
    """
    candidate = _first(-NOTICE_MIN)
    assert candidate.price_age_min == -NOTICE_MIN
    assert candidate.price_age_level is None
    assert candidate.price_age_text == f"-{viewmodel.age_text(NOTICE_MIN)} alt"


# --- Die Stufe aendert die Rechnung nicht (E6) -------------------------------------------------

def test_step14c3_the_level_changes_neither_ev_nor_roi_nor_hitrate():
    """#24: "`sell(o)` und der EV bleiben unberuehrt - ein alter Preis wird nicht abgewertet".

    Zwei sonst gleiche Kandidaten, einer mit uraltem und einer mit frischem Cache-Eintrag:
    verschiedene Stufen, aber Zahl fuer Zahl dieselbe Bewertung.
    """
    view = _view({1: WARN_MIN, 2: NOTICE_MIN - _STEP})
    stale, fresh_one = view.candidates
    assert stale.price_age_level == viewmodel.PRICE_AGE_WARN
    assert fresh_one.price_age_level is None
    assert stale.ev_cent == fresh_one.ev_cent
    assert stale.ev_exact == fresh_one.ev_exact
    assert stale.roi == fresh_one.roi
    assert stale.hitrate == fresh_one.hitrate
    for left, right in zip(stale.outcomes, fresh_one.outcomes, strict=True):
        assert left.sell_cent == right.sell_cent
        assert left.discount == right.discount
        assert left.effective_sell_cent == right.effective_sell_cent


def test_step14c3_the_level_changes_no_order_under_any_sort_key():
    """#24: die Stufe aendert nur die Anzeige - sie ist kein Sortierschluessel.

    Kandidat 1 ist der uralte. Wer die Stufe in die Reihenfolge einrechnet ("altes zuletzt"),
    schoebe ihn hinter Kandidat 2; bei Gleichstand bricht die Reihenfolge nach `index` auf
    (Entscheidung 3 aus 14c2), also bleibt es unter jedem Schluessel bei (1, 2).
    """
    stale = _state({1: WARN_MIN, 2: NOTICE_MIN - _STEP})
    none_stale = _state({1: NOTICE_MIN - _STEP, 2: NOTICE_MIN - _STEP})
    for key in layout.SORT_KEYS:
        path = layout.sort_path(key)
        assert _order(_parse(_get(stale, path))) == (1, 2), key
        assert _order(_parse(_get(stale, path))) == _order(_parse(_get(none_stale, path))), key


# --- Die Anzeige (E7) --------------------------------------------------------------------------

def test_step14c3_below_the_first_threshold_the_page_shows_no_line(fresh):
    """#24: "Unterhalb der ersten Schwelle erscheint nichts" - auch keine leere Zeile.

    Das Alter selbst steht weiter auf der Seite (Nutzerfluss 5); bewertet wird es nicht.
    """
    main = _main(_state({1: NOTICE_MIN - _STEP}), fresh)
    assert _warnings(main) == []
    assert any(fresh.price_age_text in leaf for leaf in _values(main))


def test_step14c3_without_a_cache_entry_the_page_shows_the_dash_and_no_line():
    """#24: "keine Warnung, nur den Geviertstrich" - eine Stufe waere hier geschaetzt (E4)."""
    candidate = _first(None)
    main = _main(_state({}), candidate)
    assert _warnings(main) == []
    assert any(viewmodel.EM_DASH in leaf for leaf in _values(main))


def test_step14c3_the_notice_is_a_warning_line_of_its_own_kind(noticed):
    """#24: "dazwischen ein Hinweis" - eine Zeile mit `data-warning` (Festlegung F aus 14c2).

    Der Text nennt das Alter und das Wort "Hinweis" (E7); die Schwelle prueft der naechste
    Test an einem Alter, das nicht auf ihr liegt (Festlegung E).
    """
    line = _age_line(_state({1: NOTICE_MIN}), noticed)
    assert (line.get("data-warning") or "").strip() != ""
    assert noticed.price_age_text in line.text
    assert "Hinweis" in line.text


def test_step14c3_the_notice_names_the_threshold_it_crossed():
    """#24: der Hinweis sagt, welche Schwelle ueberschritten ist (E7, Festlegung E)."""
    candidate = _first(NOTICE_MIN + _STEP)
    line = _age_line(_state({1: NOTICE_MIN + _STEP}), candidate)
    assert str(NOTICE_MIN) not in candidate.price_age_text
    assert _names_threshold(line.text, NOTICE_KEY, NOTICE_MIN), line.text


def test_step14c3_the_warning_is_a_warning_line_of_its_own_kind(warned):
    """#24: "ab der zweiten eine Warnung" - eine Zeile mit `data-warning` und dem Wort."""
    line = _age_line(_state({1: WARN_MIN}), warned)
    assert (line.get("data-warning") or "").strip() != ""
    assert warned.price_age_text in line.text
    assert "Warnung" in line.text


def test_step14c3_the_warning_names_the_threshold_it_crossed():
    """#24: die Warnung sagt, welche Schwelle ueberschritten ist (E7, Festlegung E)."""
    candidate = _first(WARN_MIN + _STEP)
    line = _age_line(_state({1: WARN_MIN + _STEP}), candidate)
    assert str(WARN_MIN) not in candidate.price_age_text
    assert _names_threshold(line.text, WARN_KEY, WARN_MIN), line.text


def test_step14c3_notice_and_warning_are_two_distinguishable_lines(noticed, warned):
    """E7: verschiedene `data-warning`-Werte und verschiedene Wortlaute - sonst waeren die
    beiden Stufen weder maschinell noch fuer den Leser zu unterscheiden."""
    notice_line = _age_line(_state({1: NOTICE_MIN}), noticed)
    warn_line = _age_line(_state({1: WARN_MIN}), warned)
    assert notice_line.get("data-warning") != warn_line.get("data-warning")
    assert notice_line.text != warn_line.text


def test_step14c3_the_kind_of_a_line_depends_only_on_the_level():
    """E7: dieselbe Stufe traegt denselben `data-warning`-Wert, egal wie alt der Preis ist."""
    state = _state({1: NOTICE_MIN, 2: WARN_MIN * 2})
    first, second = state.view.candidates
    older_notice = _age_line(_state({1: WARN_MIN - _STEP}), _first(WARN_MIN - _STEP))
    assert _age_line(state, first).get("data-warning") == older_notice.get("data-warning")
    on_threshold = _age_line(_state({1: WARN_MIN}), _first(WARN_MIN))
    assert _age_line(state, second).get("data-warning") == on_threshold.get("data-warning")


def test_step14c3_the_age_line_comes_in_addition_to_the_other_warnings():
    """E7: die Zeile ist eine Warnung wie die anderen - sie ersetzt keine und verdraengt keine.

    Der Kandidat traegt sonst kein Merkmal (Festlegung F); die Altersstufe ist damit die eine
    Zeile mehr, die zwischen dem stillen und dem alten Fall liegt.
    """
    quiet = _main(_state({1: NOTICE_MIN - _STEP}), _first(NOTICE_MIN - _STEP))
    aged_state = _state({1: WARN_MIN})
    aged = _main(aged_state, _first(WARN_MIN))
    assert len(_warnings(aged)) == len(_warnings(quiet)) + 1


# --- Die Oberflaeche rechnet und vergleicht keine Zahl (E1) ------------------------------------

def test_step14c3_no_module_of_the_web_package_reads_the_parameters():
    """E1: `web/` formatiert nur; die Stufe kommt fertig aus dem Modell.

    Geprueft wird der Import, nicht der Wortlaut: ein `web/`-Modul, das `tradeup.params`
    liest, hat die Schwelle selbst in der Hand - und damit die Entscheidung, die nach #24
    dem Modell gehoert (Entscheidung 8 aus 14b: die Oberflaeche rechnet keine Zahl).
    """
    folder = Path(web_package.__file__).parent
    for source in sorted(folder.glob("*.py")):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
                imported.update(f"{node.module}.{alias.name}" for alias in node.names)
        assert "tradeup.params" not in imported, source.name
        assert "params" not in {name.split(".")[-1] for name in imported}, source.name


# --- `cli --json` bleibt feldgleich (E8) -------------------------------------------------------

CANDIDATE_KEYS = {
    "collection",
    "target_wear",
    "target_skin_id",
    "way",
    "status",
    "contract_type",
    "paper_trading_only",
    "inputs",
    "outcomes",
    "float_budget_per_slot",
    "c_in_cent",
    "churn_cost_cent",
    "c_total_cent",
    "ev_cent",
    "ev_exact",
    "roi",
    "hitrate",
    "t_days",
    "max_repeats",
    "price_age_min",
    "shared_listing_ids",
}
"""Die Felder aus Schritt 13b/14a - unveraendert, die Stufe kommt nicht hinzu (E8)."""


def test_step14c3_json_payload_keeps_exactly_the_fields_of_step13b():
    """E8: die Stufe steht nicht in der JSON-Ausgabe; deren Felder sind vollstaendig gepinnt.

    Das Alter selbst (`price_age_min`) bleibt darin - es steht dort seit 13b. Neu ist allein
    seine Bewertung, und die ist Anzeige, kein Vertragsfeld.

    Seit Schritt 14d1 steht `requests_limit` in der Menge (Freigabe des Teamleiters, Antwort
    A4): der Nenner des Anfragebudgets (3.4) ist eine Aussage des Scans, kein Anzeigewert. Die
    Aufzaehlung bleibt vollstaendig und die Zusicherung eine Gleichheit; die Stufe des
    Preisalters gehoert weiterhin nicht hinein.
    """
    payload = viewmodel.json_payload(_view({1: WARN_MIN}))
    assert set(payload) == {
        "candidates",
        "skipped",
        "budget_exhausted",
        "requests_used",
        "requests_limit",
    }
    entry = payload["candidates"][0]
    assert set(entry) == CANDIDATE_KEYS
    assert entry["price_age_min"] == WARN_MIN
    assert "price_age_level" not in json.dumps(payload)
