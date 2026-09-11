"""Schritt 14a - `viewmodel.py`: das gemeinsame Anzeigemodell (Nutzerfluss Schritt 5).

Spezifikation: docs/PLAN.md "Nutzerfluss" Schritt 5 (die Anzeigeliste ist die Spezifikation),
0.1 (`max_repeats`), 3.4 ("Was nicht im Universum ist, wird nicht gescannt - das steht
sichtbar in der App"), 3.5 (Markierung geteilter Listings), 2.3 v7.1 #19 (`float_unknown`),
Anhang A1 (5er-Pfad nur Paper-Trading) und `design/README.md` (Bildschirme 1-3).

Plan-Wortlaut, der hier umgesetzt wird
======================================

    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - die n konkreten Inputs: Skin, exakter Float, norm_i, Preis,
                    Listing-Link, Weg
                  - Status: exakt (alle Floats bekannt) oder geplant (Float-Budget je
                    offenem Slot)
                  - Outcome-Tabelle: Skin, exakter outFloat_o, Wear, P(o), sell(o),
                    Gewinn/Verlust
                  - C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung,
                    max_repeats, Alter der Preisdaten
                  - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
                    Kandidaten steckt (siehe 3.5)

Umfang von Schritt 14a
======================

Uebersicht und Kandidaten - alles, was `cli.py` heute schon kennt: `max_repeats`, Alter der
Preisdaten, `skipped`, `budget_exhausted`, `requests_used`, Inputs und Outcome-Zeilen.
NICHT dabei (Schritte 14c/14e/14f): Beschaffungs-Zeitleiste, Rechenweg, Warnungen,
30-Tage-Preisverlauf, verworfene Kandidaten. Fuer diese vier gibt es auch keinen leeren
Platz im Modell: welche Felder sie brauchen, steht weder im Plan noch in `search`/`pipeline`
fest, und ein geratenes Feld waere eine Aussage (CLAUDE.md "nie schaetzen").
Kein HTML: das Modell ist reine Daten.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 14a)
============================================================

1.  Zweistufig: Wert und Anzeige sind getrennt. Jedes Feld, das eine Zahl traegt, behaelt
    den exakten Wert (`int` Cent, `Fraction`) UND bekommt einen fertigen Text. Namensregel:
    `x` ist der Wert, `x_text` die Anzeige. Beispiel: `roi: Fraction`,
    `roi_text: "13,67 %"`, `roi_exact_text: "4706/34425"`.
2.  Formatierung deutsch wie im Entwurf: Geld `"114,75 €"`, Prozent mit Komma und zwei
    Stellen, Brueche als `"p/q"`. Fehlwerte als Geviertstrich U+2014, nie 0.
    Die Formatierer sind oeffentlich (`euro`, `signed_euro`, `percent`, `fraction_text`,
    `dash`), damit 14b-14f sie mitbenutzen.
3.  Kein `float` im Modell, nirgends - auch nicht fuer `norm`, `outFloat` und das
    Float-Budget. Die Engine-Floats stehen als `str` darin (CLAUDE.md: "Floats von Skins
    werden als `str` gespeichert ... nie runden, nie kuerzen"); `str(x)` eines float64 ist
    verlustfrei und laesst sich mit `float()` zurueckholen.
4.  `cli --json` baut auf dem Modell auf und bleibt feldgleich: `viewmodel.json_payload`
    liefert genau das Dokument, das `cli.py` heute schreibt. `tests/test_step13b_cli.py`
    wird nicht geaendert und bleibt gruen.
5.  `build(scan, request, now, conn) -> ScanView`; `conn` nur fuer das Alter der Preisdaten
    aus `api_cache`. `params.yaml` liest das Modul selbst (`repeat_divisor`).

Nachtrag: vom Teamleiter in der Implementierungsphase freigegeben
================================================================

N1. Das Modell nennt das Universum aus 3.4: `collection_ids`, `inputs_in_universe` und
    `outcomes_in_universe`, jeweils mit Anzahl und Anzeigetext (die Statuszeile des
    Entwurfs zeigt die Zahl der Collections). Diese neun Felder gehoeren nicht zu den fuenf
    urspruenglichen Entscheidungen; sie kamen erst waehrend der Implementierung dazu.
    Beleg: `test_step14a_overview_carries_the_universe`.

Festlegungen dieses Moduls (aus dem Test heraus begruendet)
==========================================================

A.  `euro(cent)` nimmt nur `int` (Cent). Ein `float` ist ein Fehler (`TypeError`), kein
    gerundeter Betrag - Geld ist nie ein float (CLAUDE.md). Tausendertrennzeichen ist der
    Punkt wie bei `toLocaleString("de-DE")` im Entwurf: `1234567 -> "12.345,67 €"`.
B.  `percent` rundet den exakten Bruch kaufmaennisch (ROUND_HALF_UP ueber `Decimal`), nicht
    den float64 daraus: `Fraction(1, 32)` sind exakt 3,125 % und damit `"3,13 %"`; ueber
    `format(float(x), ".2%")` kaeme `"3.12%"` heraus (Rundung zur geraden Ziffer auf dem
    binaeren Naeherungswert). Der Prozentwert ist reine Anzeige; daneben steht immer der
    exakte Bruch.
C.  `fraction_text` ist der gekuerzte Quotient, ohne Nenner 1: `Fraction(2) -> "2"`,
    `Fraction(4706, 34425) -> "4706/34425"`. Das ist derselbe Text, den `str(Fraction)`
    liefert, und derselbe, den `cli --json` heute schreibt.
D.  `signed_euro` traegt bei positiven Betraegen ein "+", bei negativen das Minus aus
    `euro`, bei 0 kein Vorzeichen. Gewinn/Verlust je Outcome ist
    `effective_sell_cent - c_total_cent` (Definitionen: Break-even ist kein Treffer).
E.  Reihenfolge: das Modell sortiert nicht. `search` liefert nach EV absteigend
    (Nutzerfluss 5); ein zweites Sortieren waere eine zweite Meinung. `best` ist der erste
    Kandidat, ohne Kandidaten `None`.
F.  Das Modell haelt keine Objekte aus `search`/`pipeline`, sondern nur Zahlen, Text und
    eigene Dataclasses. Sonst haengen an ihm die Engine-Floats (`avg_norm`, `out_float`)
    und Entscheidung 3 waere durch die Hintertuer verletzt.
G.  Die Textausgabe der CLI bleibt, wo sie ist. Sie zieht ihre Werte kuenftig aus dem
    Modell, formatiert aber weiter selbst: `tests/test_step13b_cli.py` legt sie auf
    "13.67 %" (Punkt, englisches Format) fest, das Modell auf "13,67 %" (Entscheidung 2).
    Beides zugleich geht nicht, und Tests werden nicht geaendert (CLAUDE.md). Deshalb
    wandern nur Werte und JSON um: `_View`, `_max_repeats`, `_price_age_min`,
    `_target_market_hash_name` und `_json_*`. Die Zeilenbauer `_input_line`/`_outcome_line`
    bleiben in `cli.py`, weil sie das CLI-Textformat sind und die Weboberflaeche sie nicht
    benutzt.
H.  `json_payload` ist die Serialisierungsgrenze, nicht das Modell: dort stehen `norm`,
    `out_float` und `float_budget_per_slot` weiter als JSON-Zahl, weil Schritt 13b genau
    das festhaelt (Entscheidung 4). `float(str(x))` holt den Wert verlustfrei zurueck.
I.  Namen: `market_hash_name` je Outcome und `target_market_hash_name` je Kandidat stammen
    aus `universe.skins` bzw. `pipeline.gold_market_hash_name` - dieselbe Ableitung, die
    `cli._target_market_hash_name` fuer das Alter der Preisdaten schon macht. Ohne
    Stammdaten bleibt der Name `None` und der Text ein Geviertstrich, nie ein geratener
    Name.

Gate (Schritt 14a, docs/TASKS.md): die Werte des 13a-Szenarios
==============================================================

Dust-2-Mini-Universum, Ziel-Wear FN, C_max 12000 ct, HR_min 1/2, Fixtures wie in
Schritt 13a/13b: `c_in_cent 11475`, `ev_exact 39131/3`, `ev_cent 13043`,
`roi 4706/34425`, `hitrate 2/3`, `max_repeats 2`; Texte `"114,75 €"`, `"13,67 %"`,
`"66,67 %"`.

Beruehrte Annahmen aus Anhang A: A1 (Paper-Trading-Hinweis am 5er-Kandidaten). Sonst keine:
das Modell rechnet nichts nach, es zeigt an.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import inspect
import io
import json
from datetime import UTC, timedelta
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import (
    cli,
    db,
    params,
    pipeline,
    search,
    steam_client,
    steam_listings,
    valuation,
    viewmodel,
)
from tradeup import schema as schema_pkg

FIXTURES = Path(__file__).parent / "fixtures"
_P = params.load()

# --- Szenario (identisch zu Schritt 13a/13b, damit die Handrechnung dieselbe bleibt) -----------

NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
COLLECTION = "collection-set-dust-2"

SAFARI = "skin-430436880a99"
M4A1S = "skin-2d90d1532701"
SG553 = "skin-473110a625aa"
BIZON = "skin-891034135d58"

SAFARI_NAME = "AK-47 | Safari Mesh"
SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
TEC9_FN = "Tec-9 | VariCamo (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"
SG553_FN = "SG 553 | Damascus Steel (Factory New)"
BIZON_FN = "PP-Bizon | Brass (Factory New)"

GROUP_SAFARI = "G180720483004"
GROUP_TEC9 = "G000000000001"
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1

C_MAX = 12000
HR_MIN = Fraction(1, 2)

# --- Sollwerte der Handrechnung (Schritt 13a) --------------------------------------------------

EXPECTED_LISTING_IDS = (
    "552407901322620896",
    "527638103365095773",
    "527638103365108841",
    "556911500940540454",
    "550156101486091724",
    "528764003258414558",
    "553531264692662372",
    "537768666049092252",
    "507367553966059094",
    "502863413612597238",
)
EXPECTED_PRICES = (1078, 1092, 1092, 1112, 1129, 1170, 1174, 1197, 1200, 1231)
C_IN = 11475
EV_CENT = 13043
EV_EXACT = Fraction(39131, 3)
ROI = Fraction(4706, 34425)
HITRATE = Fraction(2, 3)
SELL_M4A1S = 21739
FIRST_FLOAT = "0.06519339233636856"
FIRST_NORM = 0.007018097751849409
OUT_FLOAT_M4A1S = 0.0038889681970750985
VOLUME_30D = 120
USABLE_LISTINGS = 20
N_INPUTS = int(_P["n_inputs_standard"])
EXPECTED_REQUESTS = 11
MAX_REPEATS = min(
    Fraction(USABLE_LISTINGS, N_INPUTS),
    Fraction(VOLUME_30D, int(_P["repeat_divisor"])),
)

EM_DASH = "—"
FLOAT_UNKNOWN = "float_unknown"

# --- Gold-Kandidat von Hand (Schritt 12b/13c), fuer A1 und die Fehlwerte -----------------------

GOLD_ITEM = ("Bayonet", "Testfade", False)
VANILLA_ITEM = ("Karambit", "Vanilla", False)
GOLD_TARGET_ID = "Bayonet | Testfade"
VANILLA_ID = "Karambit | Vanilla"
GOLD_TARGET_NAME = "★ Bayonet | Testfade (Factory New)"
VANILLA_NAME = "★ Karambit"
GOLD_SHARED = "552407901322620896"
GOLD_BUDGET = 0.0699
GOLD_COLLECTION = "collection-set-gold-mini"


# --- Fixtures und Testdoubles (eigener Fake: ein Test importiert keinen anderen Test) ----------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


LISTINGS_FN = _fixture("steam_actions_listings_ak47_safari_mesh_float_le_007.json")
LISTINGS_EMPTY = _fixture("steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json")
DESCRIPTION = _fixture("steam_actions_description_ak47_safari_mesh_fn.json")
HISTORY_BODIES = {
    M4A1S_FN: _fixture("steam_actions_pricehistory_m4a1s_varicamo_fn.synthetic.json"),
    SG553_FN: _fixture("steam_actions_pricehistory_sg553_damascus_fn.synthetic.json"),
    SAFARI_FN: _fixture("steam_actions_pricehistory_ak47_safari_mesh_fn.synthetic.json"),
}
ORDERBOOK_BODIES = {
    M4A1S_FN: _fixture("steam_actions_orderbook_m4a1s_varicamo_fn.synthetic.json"),
    SG553_FN: _fixture("steam_actions_orderbook_sg553_damascus_fn.synthetic.json"),
    SAFARI_FN: _fixture("steam_actions_orderbook_ak47_safari_mesh_fn.synthetic.json"),
}
LISTINGS_BODIES = {GROUP_SAFARI: LISTINGS_FN, GROUP_TEC9: LISTINGS_EMPTY}


class _QueryTransport:
    """Schlanker Fake der Query-Actions (v7.1 #23): URL -> Antworttext.

    Ein fehlender Koerper ist ein Transportfehler - so entstehen die gewollten Ausfaelle des
    Szenarios (leere Tec-9-Seite, PP-Bizon ohne Preis) und damit die drei `skipped`-Zeilen.
    """

    def __init__(self):
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        query = parse_qs(urlsplit(url).query)
        action = query["q"][0]
        args = json.loads(query["qp"][0])
        if action == steam_listings.ACTION_DESCRIPTION:
            body = DESCRIPTION
        elif action == steam_client.ACTION_LISTINGS:
            body = LISTINGS_BODIES.get(args[0]["strItemName"])
        elif action == steam_client.ACTION_PRICEHISTORY:
            body = HISTORY_BODIES.get(args[1])
        elif action == steam_client.ACTION_ORDERBOOK:
            body = ORDERBOOK_BODIES.get(args[1])
        else:
            raise AssertionError(f"Fake kennt die Aktion nicht: {url}")
        if body is None:
            raise RuntimeError(f"kein Fixture (gewollter Ausfall): {url}")
        return body


def _html_transport(url):
    """Der HTML-Fallback darf nie laufen (v7.1 #23: Query-Actions sind der Primaerweg)."""
    raise AssertionError(f"HTML-Transport benutzt: {url}")


def _seed(conn):
    """Gruppen-IDs und Property-Ids vorab in die DB (Schritt 10b): keine Zusatzanfragen."""
    for name, group in ((SAFARI_FN, GROUP_SAFARI), (TEC9_FN, GROUP_TEC9)):
        db.set_market_group(conn, name, group, None, NOW.isoformat())
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    db.set_asset_property(
        conn, steam_listings.SEED_PROPERTY_NAME, SEED_PROPERTY_ID, NOW.isoformat()
    )


def _request():
    """Die Eingabe aus Nutzerfluss Schritt 1: Ziel-Wear nur FN, kein 5er-Gold-Pfad."""
    return search.SearchRequest(
        c_max_cent=C_MAX, hitrate_min=HR_MIN, target_wears=("FN",), include_gold=False
    )


@pytest.fixture
def scan_and_conn():
    """Ein vollstaendiger Scan des 13a-Szenarios; das Modell entsteht daraus."""
    conn = db.connect()
    _seed(conn)
    budget = steam_client.RequestBudget(
        int(_P["steam_rate_limit_per_min"]) * int(_P["scan_interval_min"])
    )
    transport = _QueryTransport()

    def clock():
        return NOW

    clients = pipeline.Clients(
        steam=steam_client.SteamClient(
            conn, _html_transport, clock, budget, query_transport=transport
        ),
        listings=steam_listings.ListingsClient(
            conn, _html_transport, clock, budget, query_transport=transport
        ),
        budget=budget,
    )
    scan = pipeline.run_scan(schema_pkg.load(SNAPSHOT), (COLLECTION,), _request(), clients, NOW)
    yield scan, conn
    conn.close()


@pytest.fixture
def gate(scan_and_conn):
    """Das Anzeigemodell des Gate-Szenarios."""
    scan, conn = scan_and_conn
    return viewmodel.build(scan, _request(), NOW, conn)


@pytest.fixture
def candidate(gate):
    """Der einzige Kandidat des Gate-Szenarios."""
    assert len(gate.candidates) == 1
    return gate.candidates[0]


def _empty_universe():
    """Ein leeres Universum: die Anzeige braucht davon nur `skins`, `prices`, `listings`."""
    return search.Universe(
        skins={},
        collections={},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _scan_of(candidates=()):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde."""
    build = pipeline.BuildResult(
        universe=_empty_universe(),
        outcomes_in_universe=(),
        inputs_in_universe=(),
        skipped=(),
        budget_exhausted=False,
        requests_used=0,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _gold_candidate():
    """Ein 5er-Kandidat, wie ihn `search` baut: Weg A, geplant, Vanilla ohne Float (12b).

    Das Vanilla-Outcome hat kein `out_float` und trotzdem einen Preis (`sell_cent 17392`):
    seit PLAN v7.1 #19 bekommen Outcomes ohne Float-Range `sell(o)` ohne Wear-Stufe aus dem
    einen Marktpreis des Items, nur `outFloat_o` entfaellt (`float_unknown`). Das fruehere
    `sell = 0` galt vor dieser Aenderung; der Zustand hier ist also der regulaere.
    """
    inputs = tuple(
        search.CandidateInput(
            listing_id=None,
            marketplace=search.MARKET_STEAM,
            skin_id="skin-gold-awp",
            float_text=None,
            norm=None,
            price_cent=1000,
        )
        for _ in range(int(_P["n_inputs_gold"]))
    )
    outcomes = (
        search.CandidateOutcome(
            skin_id=GOLD_TARGET_ID,
            out_float=0.05,
            wear="FN",
            prob=Fraction(1, 2),
            sell_cent=21739,
            discount=Fraction(1, 10),
            effective_sell_cent=19565,
            gold_item=GOLD_ITEM,
        ),
        search.CandidateOutcome(
            skin_id=VANILLA_ID,
            out_float=None,
            wear=None,
            prob=Fraction(1, 2),
            sell_cent=17392,
            discount=Fraction(1, 10),
            effective_sell_cent=15652,
            gold_item=VANILLA_ITEM,
        ),
    )
    return search.Candidate(
        collection=GOLD_COLLECTION,
        target_wear="FN",
        target_skin_id=GOLD_TARGET_ID,
        way="A",
        status=search.STATUS_PLANNED,
        inputs=inputs,
        outcomes=outcomes,
        avg_norm=0.05,
        avg_norm_max=GOLD_BUDGET,
        float_budget_per_slot=GOLD_BUDGET,
        valuation=valuation.Valuation(
            c_in_cent=5000,
            churn_cost_cent=140,
            c_total_cent=5140,
            ev_exact=Fraction(35217, 2),
            ev_cent=17608,
            roi=Fraction(1),
            hitrate=Fraction(1),
        ),
        t_days=Fraction(12),
        shared_listing_ids=frozenset({GOLD_SHARED}),
        contract_type=search.CONTRACT_GOLD,
        paper_trading_only=True,
    )


@pytest.fixture
def gold():
    """Das Modell eines Gold-Kandidaten: A1-Hinweis, `float_unknown`, lauter Fehlwerte."""
    conn = db.connect()
    view = viewmodel.build(_scan_of((_gold_candidate(),)), _request(), NOW, conn)
    yield view.candidates[0]
    conn.close()


def _by_skin(candidate_view):
    """Outcome-Zeilen nach `skin_id`."""
    return {outcome.skin_id: outcome for outcome in candidate_view.outcomes}


# --- Modul und API (CLAUDE.md, Entscheidung 5) -------------------------------------------------

def test_step14a_public_api_is_complete():
    """Entscheidung 2/5: das ist die Oberflaeche, auf die `cli.py` und 14b-14f bauen."""
    for name in (
        "build",
        "json_payload",
        "euro",
        "signed_euro",
        "percent",
        "fraction_text",
        "dash",
        "ScanView",
        "CandidateView",
        "InputView",
        "OutcomeView",
        "SkippedView",
        "EM_DASH",
        "FLOAT_UNKNOWN",
        "PAPER_TRADING_NOTE",
    ):
        assert hasattr(viewmodel, name), f"fehlt: {name}"
    for name in ("ScanView", "CandidateView", "InputView", "OutcomeView", "SkippedView"):
        view_type = getattr(viewmodel, name)
        assert dataclasses.is_dataclass(view_type)
        assert view_type.__dataclass_params__.frozen


def test_step14a_build_signature_is_the_agreed_one():
    """Entscheidung 5: `build(scan, request, now, conn) -> ScanView`."""
    assert list(inspect.signature(viewmodel.build).parameters) == [
        "scan",
        "request",
        "now",
        "conn",
    ]


def test_step14a_module_neither_prints_nor_reaches_the_network():
    """Das Modell ist reine Daten: kein Netz, keine Ausgabe, kein HTML (Entscheidung 5)."""
    source = inspect.getsource(viewmodel)
    tree = ast.parse(source)
    called = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "print" not in called
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"urllib", "http", "socket", "requests", "html"}


def test_step14a_display_helpers_moved_out_of_cli():
    """docs/TASKS.md 14a: das Anzeigemodell wird aus `cli.py` herausgezogen (Festlegung G)."""
    for name in (
        "_View",
        "_max_repeats",
        "_price_age_min",
        "_target_market_hash_name",
        "_json_input",
        "_json_outcome",
        "_json_candidate",
    ):
        assert not hasattr(cli, name), f"noch in cli.py: {name}"


# --- Formatierer (Entscheidung 2, Festlegungen A-D) --------------------------------------------

def test_step14a_euro_formats_cent_in_german():
    """Geld ist Cent als `int`; die Anzeige ist deutsch mit Komma (Entscheidung 2)."""
    assert viewmodel.euro(0) == "0,00 €"
    assert viewmodel.euro(5) == "0,05 €"
    assert viewmodel.euro(C_IN) == "114,75 €"
    assert viewmodel.euro(EV_CENT) == "130,43 €"
    assert viewmodel.euro(-C_IN) == "-114,75 €"
    assert viewmodel.euro(1234567) == "12.345,67 €"


def test_step14a_euro_refuses_float_amounts():
    """Festlegung A: ein float ist kein Betrag - `euro` rundet nichts still (CLAUDE.md)."""
    with pytest.raises(TypeError):
        viewmodel.euro(114.75)
    with pytest.raises(TypeError):
        viewmodel.euro(Fraction(11475))


def test_step14a_signed_euro_carries_the_sign():
    """Festlegung D: Gewinn/Verlust steht mit Vorzeichen da, die 0 ohne."""
    assert viewmodel.signed_euro(SELL_M4A1S - C_IN) == "+102,64 €"
    assert viewmodel.signed_euro(-C_IN) == "-114,75 €"
    assert viewmodel.signed_euro(0) == "0,00 €"


def test_step14a_percent_rounds_the_exact_fraction_half_up():
    """Festlegung B: gerundet wird der Bruch, nicht der float64 daraus."""
    assert viewmodel.percent(Fraction(0)) == "0,00 %"
    assert viewmodel.percent(HR_MIN) == "50,00 %"
    assert viewmodel.percent(HITRATE) == "66,67 %"
    assert viewmodel.percent(ROI) == "13,67 %"
    assert viewmodel.percent(Fraction(1, 3)) == "33,33 %"
    assert viewmodel.percent(Fraction(-1, 3)) == "-33,33 %"
    assert viewmodel.percent(Fraction(1)) == "100,00 %"
    assert viewmodel.percent(Fraction(1, 32)) == "3,13 %"       # exakt 3,125 %
    assert format(float(Fraction(1, 32)), ".2%") == "3.12%"     # der float rundet anders


def test_step14a_fraction_text_is_the_exact_quotient():
    """Festlegung C: gekuerzt, ohne Nenner 1 - derselbe Text wie heute in `cli --json`."""
    assert viewmodel.fraction_text(ROI) == "4706/34425"
    assert viewmodel.fraction_text(EV_EXACT) == "39131/3"
    assert viewmodel.fraction_text(Fraction(2)) == "2"
    assert viewmodel.fraction_text(Fraction(4, 2)) == "2"
    assert viewmodel.fraction_text(Fraction(-1, 3)) == "-1/3"


def test_step14a_dash_marks_only_missing_values():
    """Entscheidung 2: Fehlwerte sind ein Geviertstrich, nie eine 0 - die 0 ist eine Aussage."""
    assert viewmodel.EM_DASH == EM_DASH
    assert viewmodel.dash(None) == EM_DASH
    assert viewmodel.dash(0) == "0"
    assert viewmodel.dash("") == ""
    assert viewmodel.dash(Fraction(1, 3)) == "1/3"
    assert viewmodel.dash("0.0699") == "0.0699"


# --- Gate: die Werte des 13a-Szenarios ---------------------------------------------------------

def test_step14a_gate_candidate_carries_the_known_numbers(candidate):
    """Gate (docs/TASKS.md 14a): exakt die Zahlen der Handrechnung aus Schritt 13a."""
    assert candidate.c_in_cent == C_IN
    assert candidate.churn_cost_cent == 0
    assert candidate.c_total_cent == C_IN
    assert candidate.ev_exact == EV_EXACT
    assert candidate.ev_cent == EV_CENT
    assert candidate.roi == ROI
    assert candidate.hitrate == HITRATE
    assert candidate.max_repeats == MAX_REPEATS == Fraction(2)
    assert isinstance(candidate.c_in_cent, int)
    assert isinstance(candidate.ev_exact, Fraction)
    assert isinstance(candidate.roi, Fraction)
    assert isinstance(candidate.hitrate, Fraction)


def test_step14a_gate_texts_are_the_german_display(candidate):
    """Gate: derselbe Wert zweimal - exakt und fertig formatiert (Entscheidung 1/2)."""
    assert candidate.c_in_text == "114,75 €"
    assert candidate.c_total_text == "114,75 €"
    assert candidate.churn_cost_text == "0,00 €"
    assert candidate.ev_text == "130,43 €"
    assert candidate.ev_exact_text == "39131/3"
    assert candidate.roi_text == "13,67 %"
    assert candidate.roi_exact_text == "4706/34425"
    assert candidate.hitrate_text == "66,67 %"
    assert candidate.hitrate_exact_text == "2/3"
    assert candidate.max_repeats_text == "2"
    assert candidate.t_days_text == viewmodel.fraction_text(candidate.t_days)


def test_step14a_gate_candidate_head_is_the_one_of_the_scan(candidate):
    """Nutzerfluss 5: Collection, Ziel-Outcome, Weg, Status und Contract stehen am Kopf."""
    assert candidate.index == 1
    assert candidate.collection == COLLECTION
    assert candidate.target_wear == "FN"
    assert candidate.target_skin_id == SG553
    assert candidate.target_market_hash_name == SG553_FN
    assert candidate.way == "B1"
    assert candidate.status == search.STATUS_EXACT
    assert candidate.contract_type == search.CONTRACT_STANDARD
    assert candidate.paper_trading_only is False
    assert candidate.paper_trading_text == EM_DASH


# --- Uebersicht (Nutzerfluss 5, 3.4) -----------------------------------------------------------

def test_step14a_overview_carries_count_best_and_the_request(gate):
    """Uebersicht: Anzahl Kandidaten, bester Kandidat und die Eingabe aus Schritt 1."""
    assert gate.count == 1
    assert gate.count_text == "1"
    assert gate.best is gate.candidates[0]
    assert gate.c_max_cent == C_MAX
    assert gate.c_max_text == "120,00 €"
    assert gate.hitrate_min == HR_MIN
    assert gate.hitrate_min_text == "50,00 %"
    assert gate.target_wears == ("FN",)
    assert gate.include_gold is False
    assert gate.generated_at == NOW


def test_step14a_overview_carries_what_was_not_scanned(gate):
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    assert [(entry.market_hash_name, entry.reason) for entry in gate.skipped] == [
        (BIZON_FN, pipeline.REASON_NO_PRICE),
        (TEC9_FN, pipeline.REASON_NO_LISTINGS),
        (TEC9_FN, pipeline.REASON_NO_ORDERBOOK),
    ]
    assert gate.budget_exhausted is False
    assert gate.budget_exhausted_text == "nein"
    assert gate.requests_used == EXPECTED_REQUESTS
    assert gate.requests_used_text == str(EXPECTED_REQUESTS)


def test_step14a_overview_carries_the_universe(gate, scan_and_conn):
    """Nachtrag N1: 3.4 sichtbar machen - Collections, Input- und Outcome-Skins des Scans."""
    scan, _conn = scan_and_conn
    assert gate.collection_ids == (COLLECTION,) == tuple(sorted(scan.build.universe.collections))
    assert gate.collection_count == len(gate.collection_ids) == 1
    assert gate.inputs_in_universe == scan.build.inputs_in_universe
    assert SAFARI in gate.inputs_in_universe
    assert gate.input_count == len(gate.inputs_in_universe) == 2
    assert gate.outcomes_in_universe == scan.build.outcomes_in_universe
    assert set(gate.outcomes_in_universe) == {M4A1S, SG553, BIZON}
    assert gate.outcome_count == len(gate.outcomes_in_universe) == 3
    assert gate.collection_count_text == "1 Collections"
    assert gate.input_count_text.startswith(f"{gate.input_count} ")
    assert gate.outcome_count_text.startswith(f"{gate.outcome_count} ")


def test_step14a_empty_scan_has_no_best_candidate():
    """Festlegung E: ohne Kandidaten gibt es keinen besten - `None`, nicht der leere Text."""
    conn = db.connect()
    view = viewmodel.build(_scan_of(), _request(), NOW, conn)
    conn.close()
    assert view.candidates == ()
    assert view.count == 0
    assert view.best is None


# --- Inputs (Nutzerfluss 5, Status exakt/geplant) ----------------------------------------------

def test_step14a_inputs_carry_slot_skin_float_price_and_source(candidate):
    """"die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing-Link, Weg"."""
    inputs = candidate.inputs
    assert len(inputs) == N_INPUTS
    assert tuple(entry.slot for entry in inputs) == tuple(range(1, N_INPUTS + 1))
    assert tuple(entry.listing_id for entry in inputs) == EXPECTED_LISTING_IDS
    assert tuple(entry.price_cent for entry in inputs) == EXPECTED_PRICES
    first = inputs[0]
    assert first.skin_id == SAFARI
    assert first.skin_name == SAFARI_NAME
    assert first.marketplace == search.MARKET_STEAM
    assert first.price_text == "10,78 €"
    assert first.listing_text == EXPECTED_LISTING_IDS[0]
    assert first.planned is False


def test_step14a_input_float_stays_the_original_text_of_the_source(candidate):
    """CLAUDE.md: "Floats von Skins werden als `str` gespeichert" - nie runden, nie kuerzen."""
    first = candidate.inputs[0]
    assert first.float_value == FIRST_FLOAT
    assert first.float_text == FIRST_FLOAT
    assert isinstance(first.norm, str)
    assert float(first.norm) == FIRST_NORM
    assert first.norm_text == str(FIRST_NORM)


def test_step14a_planned_inputs_show_no_float_and_the_budget_per_slot(gold):
    """Status geplant: kein Float -> Geviertstrich, dazu das Float-Budget je offenem Slot."""
    assert gold.status == search.STATUS_PLANNED
    assert len(gold.inputs) == int(_P["n_inputs_gold"])
    for entry in gold.inputs:
        assert entry.float_value is None
        assert entry.float_text == EM_DASH
        assert entry.norm is None
        assert entry.norm_text == EM_DASH
        assert entry.listing_id is None
        assert entry.listing_text == EM_DASH
        assert entry.planned is True
        assert entry.price_cent == 1000
        assert entry.price_text == "10,00 €"
    assert gold.float_budget_per_slot == str(GOLD_BUDGET)
    assert gold.float_budget_text == str(GOLD_BUDGET)


def test_step14a_input_without_master_data_has_no_guessed_name(gold):
    """Festlegung I: ohne Stammdaten bleibt der Name leer - geraten wird nichts (CLAUDE.md)."""
    assert gold.inputs[0].skin_name is None
    assert gold.inputs[0].skin_name_text == EM_DASH


# --- Outcome-Tabelle (Nutzerfluss 5, 2.1, 2.3) -------------------------------------------------

def test_step14a_outcomes_carry_probability_sell_discount_and_profit(candidate):
    """"Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust" (Festlegung D)."""
    outcomes = _by_skin(candidate)
    assert set(outcomes) == {M4A1S, SG553, BIZON}
    best = outcomes[M4A1S]
    assert best.market_hash_name == M4A1S_FN
    assert best.wear == "FN"
    assert best.wear_text == "FN"
    assert best.out_float == str(OUT_FLOAT_M4A1S)
    assert best.out_float_text == str(OUT_FLOAT_M4A1S)
    assert best.prob == Fraction(1, 3)
    assert best.prob_text == "1/3"
    assert best.prob_percent_text == "33,33 %"
    assert best.sell_cent == SELL_M4A1S
    assert best.sell_text == "217,39 €"
    assert best.discount == Fraction(0)
    assert best.discount_text == "0"
    assert best.discount_percent_text == "0,00 %"
    assert best.effective_sell_cent == SELL_M4A1S
    assert best.effective_sell_text == "217,39 €"
    assert best.profit_cent == SELL_M4A1S - C_IN
    assert best.profit_text == "+102,64 €"
    assert best.is_gold is False


def test_step14a_outcome_without_price_is_a_loss_not_a_missing_value(candidate):
    """0.1 Punkt 4/5: ohne Liquiditaet ist `sell(o) = 0` - eine echte 0, kein Fehlwert."""
    worst = _by_skin(candidate)[BIZON]
    assert worst.sell_cent == 0
    assert worst.sell_text == "0,00 €"
    assert worst.discount == Fraction(1)
    assert worst.effective_sell_cent == 0
    assert worst.profit_cent == -C_IN
    assert worst.profit_text == "-114,75 €"


def test_step14a_outcome_probabilities_sum_to_exactly_one(candidate, gold):
    """2.1: Summe der Wahrscheinlichkeiten exakt 1 - `Fraction`, nie float (CLAUDE.md)."""
    for view in (candidate, gold):
        assert sum((outcome.prob for outcome in view.outcomes), Fraction(0)) == Fraction(1)
        assert view.prob_sum == Fraction(1)
        assert view.prob_sum_text == "1"


def test_step14a_outcome_without_float_range_is_float_unknown(gold):
    """2.3 v7.1 #19: "`outFloat_o` entfaellt und wird als `float_unknown` angezeigt"."""
    outcomes = _by_skin(gold)
    vanilla = outcomes[VANILLA_ID]
    assert vanilla.out_float is None
    assert vanilla.out_float_text == FLOAT_UNKNOWN
    assert viewmodel.FLOAT_UNKNOWN == FLOAT_UNKNOWN
    assert vanilla.wear is None
    assert vanilla.wear_text == EM_DASH
    assert vanilla.market_hash_name == VANILLA_NAME
    assert vanilla.is_gold is True
    assert outcomes[GOLD_TARGET_ID].market_hash_name == GOLD_TARGET_NAME
    assert outcomes[GOLD_TARGET_ID].out_float == "0.05"


# --- Gold, 3.5 und die Fehlwerte ---------------------------------------------------------------

def test_step14a_gold_candidate_carries_contract_type_and_paper_trading(gold):
    """A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading" - der Hinweis haengt am Kandidaten."""
    assert gold.contract_type == search.CONTRACT_GOLD
    assert gold.paper_trading_only is True
    assert gold.paper_trading_text == viewmodel.PAPER_TRADING_NOTE
    assert "Paper-Trading" in viewmodel.PAPER_TRADING_NOTE
    assert "A1" in viewmodel.PAPER_TRADING_NOTE


def test_step14a_shared_listings_are_marked(gold, candidate):
    """3.5: "Markierung, wenn ein Input-Listing auch in einem anderen Kandidaten steckt"."""
    assert gold.shared_listing_ids == (GOLD_SHARED,)
    assert GOLD_SHARED in gold.shared_text
    assert candidate.shared_listing_ids == ()
    assert candidate.shared_text == EM_DASH


def test_step14a_max_repeats_uses_the_divisor_from_params(candidate, gold):
    """0.1: `min(beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)`, sonst unbekannt."""
    assert candidate.max_repeats == min(
        Fraction(USABLE_LISTINGS, N_INPUTS),
        Fraction(VOLUME_30D, int(_P["repeat_divisor"])),
    )
    assert gold.max_repeats is None
    assert gold.max_repeats_text == EM_DASH


# --- Alter der Preisdaten (Entscheidung 5, `api_cache`) ----------------------------------------

def test_step14a_price_age_is_read_from_the_api_cache(scan_and_conn):
    """Nutzerfluss 5: "Alter der Preisdaten" in ganzen Minuten, aus `api_cache` (v7.1 #21)."""
    scan, conn = scan_and_conn
    fresh = viewmodel.build(scan, _request(), NOW, conn).candidates[0]
    assert fresh.price_age_min == 0
    assert fresh.price_age_text == "0 min alt"
    later = viewmodel.build(scan, _request(), NOW + timedelta(minutes=12), conn).candidates[0]
    assert later.price_age_min == 12
    assert later.price_age_text == "12 min alt"


def test_step14a_price_age_is_unknown_without_cache_entry(gold):
    """Ohne Eintrag im Cache bleibt das Alter unbekannt - nie eine 0 (Entscheidung 2)."""
    assert gold.price_age_min is None
    assert gold.price_age_text == EM_DASH


# --- Typen: kein float im Modell (Entscheidung 3, Festlegung F) --------------------------------

def _walk(value, path="view"):
    """Alle Werte des Modells mit ihrem Pfad - Dataclasses, Tupel, Listen, Mappings."""
    yield path, value
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            yield from _walk(getattr(value, field.name), f"{path}.{field.name}")
    elif isinstance(value, (tuple, list, set, frozenset)):
        for index, item in enumerate(value):
            yield from _walk(item, f"{path}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, f"{path}[{key!r}]")


def test_step14a_model_holds_no_float(gate, gold):
    """Entscheidung 3: kein `float` im Modell - Floats von Skins stehen als `str` darin."""
    for view in (gate, gold):
        for path, value in _walk(view):
            assert not isinstance(value, float), f"float im Modell: {path} = {value!r}"


def test_step14a_model_holds_no_engine_object(gate):
    """Festlegung F: keine `search`/`pipeline`-Objekte - sonst haengen die Engine-Floats dran."""
    engine = (
        search.Candidate,
        search.CandidateInput,
        search.CandidateOutcome,
        search.Universe,
        search.SearchResult,
        pipeline.ScanResult,
        pipeline.BuildResult,
        valuation.Valuation,
    )
    for path, value in _walk(gate):
        assert not isinstance(value, engine), f"Engine-Objekt im Modell: {path}"


# --- `cli --json` bleibt feldgleich (Entscheidung 4, Festlegung H) -----------------------------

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
INPUT_KEYS = {"listing_id", "marketplace", "skin_id", "float", "norm", "price_cent"}
OUTCOME_KEYS = {
    "skin_id",
    "out_float",
    "wear",
    "prob",
    "sell_cent",
    "discount",
    "effective_sell_cent",
    "profit_cent",
}


def test_step14a_json_payload_has_exactly_the_fields_of_step13b(gate):
    """Entscheidung 4: die Felder aus 13b und seit 14d1 der Nenner - vollstaendig aufgezaehlt.

    Die Menge blieb bis Schritt 14c5 die des Schritts 13b. Schritt 14d1 (3.4) nimmt
    `requests_limit` dazu: das Budget, das der Scan hatte, ist eine Aussage des Scans und kein
    Anzeigewert - die Zahl, nie ein Text (Freigabe des Teamleiters, Antwort A4 zu 14d1). Die
    Zusicherung bleibt eine Gleichheit gegen die vollstaendig aufgezaehlte Menge: der Vertrag
    ist weiter gepinnt, er ist um genau ein Feld gewachsen.
    """
    payload = viewmodel.json_payload(gate)
    assert set(payload) == {
        "candidates",
        "skipped",
        "budget_exhausted",
        "requests_used",
        "requests_limit",
    }
    entry = payload["candidates"][0]
    assert set(entry) == CANDIDATE_KEYS
    assert set(entry["inputs"][0]) == INPUT_KEYS
    assert set(entry["outcomes"][0]) == OUTCOME_KEYS
    assert set(payload["skipped"][0]) == {"market_hash_name", "reason"}
    assert entry["c_in_cent"] == C_IN
    assert isinstance(entry["c_in_cent"], int)
    assert entry["ev_exact"] == "39131/3"
    assert Fraction(entry["roi"]) == ROI
    assert entry["inputs"][0]["norm"] == FIRST_NORM
    assert entry["inputs"][0]["float"] == FIRST_FLOAT
    assert json.loads(json.dumps(payload)) == payload


def test_step14a_cli_json_is_the_payload_of_the_model(gate, tmp_path):
    """Entscheidung 4: `cli --json` baut auf dem Modell auf - Feld fuer Feld dasselbe."""
    db_path = str(tmp_path / "tradeup.sqlite3")
    conn = db.connect(db_path)
    _seed(conn)
    conn.commit()
    conn.close()
    out, err = io.StringIO(), io.StringIO()
    argv = [
        "scan",
        "--schema", str(SNAPSHOT),
        "--db", db_path,
        "--collection", COLLECTION,
        "--c-max", str(C_MAX),
        "--hitrate-min", str(HR_MIN),
        "--wear", "FN",
        "--json",
    ]
    code = cli.main(
        argv,
        out=out,
        err=err,
        now=NOW,
        deps=cli.Deps(transport=_html_transport, query_transport=_QueryTransport()),
    )
    assert code == 0
    assert json.loads(out.getvalue()) == viewmodel.json_payload(gate)
