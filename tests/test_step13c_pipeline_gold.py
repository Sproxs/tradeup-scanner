"""Schritt 13c - Gate-Test: die Pipeline beschafft auch die Gold-Eingabestufe (Covert).

Spezifikation: docs/PLAN.md 2.1 (5er, Gold-Pool, A1/A2), 2.3 in Version 7.1 (Outcomes ohne
Float-Range), 3.3, 3.4 und Aenderungsprotokoll v7.1 #23. Getestet wird `src/tradeup/pipeline.py`.

Der Befund aus docs/TASKS.md Zeile 13c
======================================

Der 5er-Pfad in `search` (Schritt 12b) braucht Inputs der Stufe `rarity_gold_input` (Covert):
Listings fuer Weg B1 und Buy Orders fuer Weg A. `pipeline._plan` kennt bisher nur Vorstufen,
deren naechste Rarity-Stufe besetzt ist (Umsetzung B aus 13a) - Covert hat keine naechste
Stufe, also holt die Pipeline nie einen Covert-Input, und `--gold` kann keinen Kandidaten
erzeugen. Dieser Test beschreibt die fehlende Stufe.

Plan-Wortlaut, der hier umgesetzt wird
======================================

2.1: "5er:  P(k) = Inputs aus k / 5;   Pool(k) = gold_pool(k), bei StatTrak nur is_glove =
false;  P(o in k) = P(k) / |Pool(k)|"; A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading.";
A2: "5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab."

2.3 (v7.1): "Outcomes ohne Float-Range (Vanilla-Messer im Gold-Pool): Diese Items haben keinen
Float und genau einen Marktpreis. `sell(o)` wird ohne Wear-Stufe aus `pricehistory` bzw.
`priceoverview` des Items bestimmt ...; `outFloat_o` entfaellt und wird als `float_unknown`
angezeigt. Liquiditaetsregel, `steam_max_price` und der Gold-Abschlag `L(o)` gelten
unveraendert."

3.3: "avgNorm_max = (upper(w) - epsilon - min_o) / (max_o - min_o)"; "Inputs = n guenstigste
zulaessige Items (B1/B2: aufgeloest, norm <= avgNorm_max ...)".

3.4: "`priceoverview` stuendlich fuer alle Outcomes im Universum -> `U_out <= 300`";
"`itemordershistogram` je Vorstufen-Skin alle 10 min -> `U_in <= 200` Input-Skins"; "Was nicht
im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

v7.1 #23: "Jede Query-Action zaehlt als eine Steam-Anfrage (3.4)."

Entscheidungen des Teamleiters (verbindlich fuer Schritt 13c)
============================================================

1.  Planung: `_plan` bekommt bei `request.include_gold` zusaetzlich eine Gold-Stufe je
    Collection mit nicht leerem `gold_pool`. Input-Skins sind die Skins der Collection mit
    `rarity == rarity_gold_input` und `phase_variant == phase_variant_none`; "Outcomes" der
    Stufe sind die Gold-Pool-Items, keine Rarity-Stufe. Ohne `include_gold` aendert sich
    nichts. Eine Collection ohne Gold-Pool erzeugt keine Gold-Stufe (A2).
2.  Grenzen (3.4): Gold-Pool-Items zaehlen in `universe_max_outcomes`, Covert-Input-Skins in
    `universe_max_inputs`; beide Pruefungen bleiben vor der ersten Anfrage.
3.  Anfragereihenfolge wie in 13a: (a) Preise - fuer die Gold-Ziele ueber `_fetch_gold_prices`
    (Vanilla `(item, None)`, sonst je Ziel-Wear), (b) Listings je Covert-Input-Skin und
    Ziel-Wear mit `float_max`, (c) Buy Orders je Covert-Input-Skin und Ziel-Wear. Die
    Gold-Stufe wird nach den Standard-Stufen abgearbeitet, damit `requests_used` und die
    Reihenfolge pruefbar bleiben.
4.  `float_max` fuer Covert-Inputs: Maximum ueber die Gold-Pool-Items mit `sell > 0` von
    `floatcalc.out_float(avg_norm_max, min_i, max_i)`. Dabei ist `avg_norm_max` fuer ein Item
    MIT Float-Range `floatcalc.avg_norm_max(wear.target_upper(w), min_o, max_o)` und fuer ein
    Item OHNE Range (Vanilla, 2.3 v7.1) `1.0` - jeder Input-Float ist zulaessig, weil es keine
    Wear-Grenze gibt. Gedeckelt auf 1.0. Hat kein Pool-Item einen Preis, gibt es kein
    `float_max` und keine Anfrage.
5.  Ziel-Wears: fuer Items ohne Range ist die Wear gegenstandslos. Je (Covert-Input-Skin,
    Ziel-Wear) darf es trotzdem nur EINE Listings-Anfrage geben. Umsetzung: `float_max` ist
    das Maximum ueber alle Pool-Items (Entscheidung 4), also entsteht je Ziel-Wear genau ein
    Wert und genau eine Anfrage - unabhaengig davon, wie viele Pool-Items es gibt und ob sie
    eine Range haben (`test_step13c_one_listing_request_per_covert_skin_and_wear`).
6.  `Universe.collections` traegt je gewaehlter Collection `rules.CollectionInfo` mit
    gefuelltem `gold_pool` (A2, `rules.validate_contract`). Das liefert 13a schon ueber
    `Collection.to_collection_info()`; hier steht es als Regression.
6b. `skipped` (3.4): dieselben Gruende wie in 13a. Ein Gold-Pool-Item ohne Preis kommt mit
    `REASON_NO_PRICE` unter seinem Market-Hash-Namen (`pipeline.gold_market_hash_name`)
    hinein, ein Covert-Input ohne verwertbares Listing mit `REASON_NO_LISTINGS`, ohne
    Orderbuch mit `REASON_NO_ORDERBOOK`. Ein `skipped`-Eintrag betrifft immer nur den
    ausgefallenen Beschaffungsweg: faellt etwa das Listing aus, bleibt Weg A mit Orderbuch
    und Historie zulaessig, und `search` liefert weiter einen Kandidaten (3.2: alle Wege
    werden gerechnet, `C_total = min` ueber die verfuegbaren).
7.  A1 bleibt: die Pipeline setzt kein Flag; `paper_trading_only` kommt aus `search`.

Entscheidungen dieses Tests (Fortsetzung; im Bericht als offene Frage gemeldet)
==============================================================================

8.  Covert-Input-Skins stehen bei `include_gold` in `inputs_in_universe`. Begruendung:
    Entscheidung 2 zaehlt sie in `universe_max_inputs`, und 3.4 sagt "Was nicht im Universum
    ist, wird nicht gescannt" - gescannt werden sie, also gehoeren sie sichtbar hinein. Ohne
    `include_gold` stehen sie nicht darin (Entscheidung 1: es aendert sich nichts).
9.  Gold-Pool-Items stehen NICHT in `outcomes_in_universe`: das Feld fuehrt Skin-Ids (13a,
    Entscheidung 8), und Gold-Items sind keine Skins (Schema-Festlegung 1). Sichtbar sind sie
    ueber `universe.gold_prices` und `universe.collections[...].gold_pool`.

Fixtures (Herkunft in tests/fixtures/README.md)
===============================================

Vorhanden (Schritt 13b):
    skins_snapshot_gold_mini.synthetic.json
        Collection "The Gold Mini Collection": ein Covert-Skin (AWP | Testmuster, 0.06-0.8)
        und ein Gold-Pool aus zwei Finishes - "★ Bayonet | Testfade" (0-1) und dem
        Vanilla-Karambit "★ Karambit" (ohne Float-Range, 2.3 v7.1).
    skins_snapshot_dust2_mini.synthetic.json (Schritt 13a): Collection ohne Gold-Pool (A2).
    steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json: total_count 0.

Neu in diesem Schritt (synthetisch, Format der Original-Antworten):
    skins_snapshot_gold_mix_mini.synthetic.json
        Wie oben, aber mit einer besetzten Classified-Stufe (P250 | Testlack, 0-1): die
        Collection hat damit eine Standard-Stufe (classified -> covert) UND eine Gold-Stufe
        (covert -> Gold-Pool). Nur damit ist die Reihenfolge aus Entscheidung 3 pruefbar.
    steam_actions_listings_awp_testmuster_fn.synthetic.json
        Sechs FN-Listings des Covert-Inputs mit Float-Originaltext; Kaeuferpreise
        `unPrice + unFee` = 1000, 1010, 1020, 1030, 1040 und 5000 Cent.
    steam_actions_pricehistory_awp_testmuster_fn.synthetic.json   5 x 9.00 S, je 24 Stueck
    steam_actions_orderbook_awp_testmuster_fn.synthetic.json      amtMaxBuyOrder 990
    steam_actions_pricehistory_karambit_vanilla.synthetic.json    5 x 300.00 S, je 24 Stueck
    steam_actions_orderbook_karambit_vanilla.synthetic.json       amtMaxBuyOrder 28000
    steam_actions_pricehistory_bayonet_testfade_fn.synthetic.json 5 x 400.00 S, je 24 Stueck
    steam_actions_orderbook_bayonet_testfade_fn.synthetic.json    amtMaxBuyOrder 38000

Der Fake-Transport ist der aus Schritt 13a: er beantwortet eine URL nach `q=<Aktion>` und dem
ersten Argument aus `qp` (Market-Hash-Name bzw. Gruppen-ID) und ignoriert `float_max`; ein
fehlender Koerper ist ein Transportfehler - so entsteht der gewollte Ausfall des Bayonet.

Handrechnung des Gate-Szenarios (Collection "The Gold Mini Collection", Ziel-Wear FN)
=====================================================================================

Universum: keine Standard-Stufe (Covert hat keine naechste Rarity), also keine Outcome-Skins.
Gold-Stufe: Input-Skin AWP | Testmuster (covert, 0.06-0.8), Pool = {Bayonet | Testfade (0-1),
Karambit | Vanilla (ohne Range)}.

    Preise (3.1):
      ★ Karambit (ohne Wear-Suffix, 2.3 v7.1): P25 = 300.00 S = 30000 ct, Volumen 5 x 24 = 120
          sell = net(30000) = 26088 ct;  L = 0.00 (Volumen >= 100) + 0.10 Gold = 0.10
          effektiv = floor(26088 x 0.9) = 23479 ct
      ★ Bayonet | Testfade (Factory New): beide Anfragen scheitern -> PriceInfo(None, 0, None)
          -> `REASON_NO_PRICE`, sell = 0, Volumen 0 -> L = 1, effektiv 0
      AWP | Testmuster (FN) als Input: Buy Order 990 ct, Historie 900 ct x 120 Stueck
          -> V_tag = 120 / 30 d = 4/Tag

    Float-Budget der Listings-Anfrage fuer den Covert-Input (Entscheidung 4), Ziel-Wear FN:
      Bayonet zaehlt nicht (sell = 0). Karambit hat keine Range -> avgNorm_max = 1.0
      -> float_max = out_float(1.0, 0.06, 0.8) = 0.8 = max_i des Inputs.

    Weg B1 (3.2): die 5 guenstigsten aufgeloesten Listings (Kaeuferpreis unPrice + unFee):
      1000 + 1010 + 1020 + 1030 + 1040 = 5100 = C_in;  churn = 0;  C_total = 5100 <= C_max 6000
      Floats 0.10 / 0.12 / 0.14 / 0.16 / 0.18 -> norm = (f - 0.06) / 0.74
      -> avgNorm = 0.10810810810810811
    Weg A (3.2) steht zur Wahl und verliert: p = 1.0 x 0.5 = 0.5 -> 10 Kaeufe, 5 Rejects,
      Verlust je Reject 990 - net(990) = 990 - 861 = 129 -> churn 645, C_total = 4950 + 645
      = 5595 > 5100. Weg B2 gibt es nicht (v7.1 #22).

    Outcome-Tabelle (2.1 A1: Gleichverteilung ueber den Pool, P(k) = 5/5 = 1):
      Bayonet | Testfade  P = 1/2, outFloat = 0.10810810810810811 -> MW, kein Preis fuer MW
                          -> sell 0, L = 1, effektiv 0
      Karambit | Vanilla  P = 1/2, outFloat = None, wear = None (float_unknown, 2.3 v7.1),
                          sell 26088, L = 1/10, effektiv 23479
      Summe P = 1/2 + 1/2 = 1 exakt.

      EV  = 1/2 x 23479 + 1/2 x 0 = 23479/2 = 11739.5 ct -> ev_cent 11739
      ROI = (23479/2) / 5100 - 1 = 13279/10200 = 1.3018...  > roi_min 0.10
      HitRate = 1/2 (nur Karambit ist > C_total)  >= HR_min = 1/2
      contract_type = gold, paper_trading_only = True (A1), target_wear = "any" (WEAR_ANY).

    Anfragen (3.4), Handzaehlung = 7:
      Gold-Preise: Bayonet FN (QueryPriceHistory + orderbook/Load, beide scheitern)   = 2
                   ★ Karambit  (QueryPriceHistory + orderbook/Load)                   = 2
      Covert-Input: QueryListingsForItem                                              = 1
      Covert-Input: orderbook/Load + QueryPriceHistory                                = 2
    Gruppen-ID und Property-Ids liegen vorab in der DB (Schritt 10b), kosten also nichts.

Handrechnung der gemischten Collection ("The Gold Mix Collection", Ziel-Wear FN)
===============================================================================

Standard-Stufe classified -> covert (Outcome AWP | Testmuster, Input P250 | Testlack) plus
Gold-Stufe covert -> Gold-Pool. Reihenfolge nach Entscheidung 3, Transportaufrufe:

      1. QueryPriceHistory  AWP | Testmuster (Factory New)      # (a) Outcome-Preis
      2. orderbook/Load     AWP | Testmuster (Factory New)
      3. QueryPriceHistory  ★ Bayonet | Testfade (Factory New)  # (a) Gold-Preise, scheitert
      4. orderbook/Load     ★ Bayonet | Testfade (Factory New)  # scheitert
      5. QueryPriceHistory  ★ Karambit
      6. orderbook/Load     ★ Karambit
      7. QueryListingsForItem  Gruppe P250                      # (b) Standard-Input
      8. orderbook/Load     P250 | Testlack (Factory New)       # (c) scheitert, keine Historie
      9. QueryListingsForItem  Gruppe AWP                       # (b) der Gold-Stufe
    Die Buy Orders des Covert-Inputs (c der Gold-Stufe) sind Cache-Treffer aus 1./2. und
    kosten weder Anfrage noch Budget (v7.1 #21, 13a Umsetzung F). requests_used = 9.

Ohne `include_gold` bleiben davon genau die Zeilen 1, 2, 7 und 8 uebrig (requests_used = 4):
kein Gold-Preis, keine Covert-Anfrage - das Ergebnis der Standard-Stufe ist unveraendert.

Beruehrte Annahmen aus Anhang A: A1 (5er-Mechanik unverifiziert - der Kandidat bleibt
`paper_trading_only`), A2 (Collection ohne Gold-Pool erzeugt keine Gold-Stufe), A6 (`r` als
pessimistischer Platzhalter, hier nur Default), A7 (`pricehistory` faellt aus -> `sell` faellt
auf die Buy Order bzw. auf 0), A8 (Steam-Float gleich In-Game-Float, weiterhin offen),
A9/A10 (Preisobergrenze, hier nicht beruehrt: alle Preise < steam_max_price).

Offene Fragen (im Bericht an den Teamleiter)
============================================

* Entscheidung 8 (Covert-Inputs in `inputs_in_universe`) ist eine Ableitung aus 3.4, keine
  ausdrueckliche Vorgabe.
* Ob ein Covert-Input ohne jedes Float-Budget (kein Pool-Item mit Preis) einen eigenen
  `skipped`-Eintrag bekommen soll, bleibt wie in 13a offen: er bekommt keinen, weil gar keine
  Anfrage lief (`test_step13c_float_max_needs_a_priced_pool_item`).
"""
import datetime
import json
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import (
    db,
    floatcalc,
    params,
    pipeline,
    procurement,
    search,
    steam_client,
    steam_listings,
    wear,
)
from tradeup import schema as schema_pkg

UTC = datetime.UTC
FIXTURES = Path(__file__).parent / "fixtures"

# Zeitpunkt des Scans wie in Schritt 13a: kurz nach dem Abruf der realen Fixtures.
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

GOLD_SNAPSHOT = FIXTURES / "skins_snapshot_gold_mini.synthetic.json"
GOLD_COLLECTION = "collection-set-gold-mini"
MIX_SNAPSHOT = FIXTURES / "skins_snapshot_gold_mix_mini.synthetic.json"
MIX_COLLECTION = "collection-set-gold-mix"
DUST2_SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
DUST2_COLLECTION = "collection-set-dust-2"

AWP = "skin-gold-awp"                 # AWP | Testmuster, covert, 0.06 - 0.8
MIX_AWP = "skin-mix-awp"
MIX_P250 = "skin-mix-p250"            # P250 | Testlack, classified, 0 - 1

AWP_FN = "AWP | Testmuster (Factory New)"
AWP_MW = "AWP | Testmuster (Minimal Wear)"
P250_FN = "P250 | Testlack (Factory New)"
BAYONET_FN = "★ Bayonet | Testfade (Factory New)"
KARAMBIT = "★ Karambit"

BAYONET_ITEM = ("Bayonet", "Testfade", False)
KARAMBIT_ITEM = ("Karambit", "Vanilla", False)
BAYONET_ID = "Bayonet | Testfade"
KARAMBIT_ID = "Karambit | Vanilla"

# Gruppen-IDs des Fakes (erfunden: es gibt keine aufgezeichnete Antwort fuer diese Skins).
GROUP_AWP = "G000000000002"
GROUP_P250 = "G000000000003"
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1

C_MAX = 6000
HR_MIN = Fraction(1, 2)

# --- Sollwerte der Handrechnung (Docstring) ---------------------------------------------------

EXPECTED_INPUT_PRICES = (1000, 1010, 1020, 1030, 1040)
EXPECTED_INPUT_LISTING_IDS = (
    "770000000000000001",
    "770000000000000002",
    "770000000000000003",
    "770000000000000004",
    "770000000000000005",
)
EXPECTED_INPUT_FLOATS = ("0.10", "0.12", "0.14", "0.16", "0.18")
C_IN = 5100
EV_EXACT = Fraction(23479, 2)
EV_CENT = 11739
ROI = Fraction(13279, 10200)
HITRATE = Fraction(1, 2)
SELL_KARAMBIT = 26088
DISCOUNT_KARAMBIT = Fraction(1, 10)
EFFECTIVE_KARAMBIT = 23479
P25_KARAMBIT = 30000
VOLUME_30D = 120
ORDER_PRICE_AWP = 990
V_PER_DAY_AWP = Fraction(4)
AVG_NORM = 0.10810810810810811
OUT_FLOAT_BAYONET = 0.10810810810810811
LISTINGS_ON_PAGE = 6

# Weg A als Rueckfall, wenn die Listings ausfallen (Handrechnung oben, Abschnitt "Weg A"):
# 5 x 990 = 4950 Kaufpreis, churn 645, C_total 5595; EV und HitRate haengen nur am Gold-Pool.
WAY_A_C_IN = 4950
WAY_A_CHURN = 645
WAY_A_C_TOTAL = 5595
WAY_A_ROI = Fraction(12289, 11190)
WAY_A_T_DAYS = Fraction(5, 2)

GATE_REQUESTS = 7
MIX_REQUESTS = 9
MIX_REQUESTS_WITHOUT_GOLD = 4

# Float-Budget der Listings-Anfrage - gerechnet, nicht abgeschrieben (Entscheidung 4).
FLOAT_MAX_VANILLA = floatcalc.out_float(1.0, "0.06", "0.8")
FLOAT_MAX_BAYONET = floatcalc.out_float(
    floatcalc.avg_norm_max(wear.target_upper("FN"), "0", "1"), "0.06", "0.8"
)


# --- Fixtures und Testdoubles ------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


LISTINGS_AWP = _fixture("steam_actions_listings_awp_testmuster_fn.synthetic.json")
LISTINGS_EMPTY = _fixture("steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json")

HISTORY_BODIES = {
    KARAMBIT: _fixture("steam_actions_pricehistory_karambit_vanilla.synthetic.json"),
    AWP_FN: _fixture("steam_actions_pricehistory_awp_testmuster_fn.synthetic.json"),
}
ORDERBOOK_BODIES = {
    KARAMBIT: _fixture("steam_actions_orderbook_karambit_vanilla.synthetic.json"),
    AWP_FN: _fixture("steam_actions_orderbook_awp_testmuster_fn.synthetic.json"),
}
HISTORY_BAYONET = _fixture("steam_actions_pricehistory_bayonet_testfade_fn.synthetic.json")
ORDERBOOK_BAYONET = _fixture("steam_actions_orderbook_bayonet_testfade_fn.synthetic.json")
LISTINGS_BODIES = {GROUP_AWP: LISTINGS_AWP, GROUP_P250: LISTINGS_EMPTY}


def _html_transport(url):
    """Der HTML-Fallback darf hier nie laufen (v7.1 #23: Query-Actions zuerst)."""
    raise AssertionError(f"HTML-Transport benutzt: {url}")


def _qp(url):
    """Argumente einer Query-Action-URL zurueckdecodieren (Muster aus Schritt 9b/10b/13a)."""
    return json.loads(parse_qs(urlsplit(url).query)["qp"][0])


def _action_of(url):
    return parse_qs(urlsplit(url).query)["q"][0]


class _QueryTransport:
    """Fake der Query-Actions: URL -> Antworttext, mit Aufrufliste (Muster aus Schritt 13a).

    Beantwortet wird nach Aktion und erstem Argument; `float_max` und `start` werden
    ignoriert. Ein fehlender Koerper ist ein Transportfehler - so entsteht der gewollte
    Ausfall des Bayonet.
    """

    def __init__(self, history=None, orderbook=None, listings=None):
        self.history = dict(HISTORY_BODIES if history is None else history)
        self.orderbook = dict(ORDERBOOK_BODIES if orderbook is None else orderbook)
        self.listings = dict(LISTINGS_BODIES if listings is None else listings)
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        action = _action_of(url)
        args = _qp(url)
        if action == steam_client.ACTION_PRICEHISTORY:
            body = self.history.get(args[1])
        elif action == steam_client.ACTION_ORDERBOOK:
            body = self.orderbook.get(args[1])
        elif action == steam_client.ACTION_LISTINGS:
            body = self.listings.get(args[0]["strItemName"])
        elif action == steam_listings.ACTION_DESCRIPTION:
            raise AssertionError(f"Gruppen-ID lag schon in der DB: {url}")
        else:
            raise AssertionError(f"Fake kennt die Aktion nicht: {url}")
        if body is None:
            raise RuntimeError(f"kein Fixture (gewollter Ausfall): {url}")
        return body

    def requested(self):
        """`(Aktion, Name bzw. Gruppen-ID)` je Aufruf - die Anfragereihenfolge (3.4)."""
        pairs = []
        for url in self.calls:
            action = _action_of(url)
            args = _qp(url)
            key = args[0]["strItemName"] if action == steam_client.ACTION_LISTINGS else args[1]
            pairs.append((action, key))
        return pairs

    def float_max_of(self, group_id):
        """Der `float_max` je Listings-Anfrage einer Gruppe (3.3), aus der URL gelesen."""
        values = []
        for url in self.calls:
            if _action_of(url) != steam_client.ACTION_LISTINGS:
                continue
            args = _qp(url)[0]
            if args["strItemName"] != group_id:
                continue
            filters = args["propertyFilters"]
            values.append(None if not filters else next(iter(filters.values()))["float_max"])
        return values


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus Schritt 9/10/10b/13a)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(pipeline, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


@pytest.fixture(scope="module")
def gold_schema():
    """Die Gold-Mini-Collection; einmal je Modul geladen (grosse Fixtures nie mehrfach lesen)."""
    return schema_pkg.load(GOLD_SNAPSHOT)


@pytest.fixture(scope="module")
def mix_schema():
    """Die gemischte Collection: Standard-Stufe und Gold-Stufe in einer Collection."""
    return schema_pkg.load(MIX_SNAPSHOT)


@pytest.fixture(scope="module")
def dust2_schema():
    """Collection ohne Gold-Pool (A2) - hier darf keine Gold-Stufe entstehen."""
    return schema_pkg.load(DUST2_SNAPSHOT)


@pytest.fixture
def conn():
    return db.connect()


def _seed_known(conn, groups=((AWP_FN, GROUP_AWP),)):
    """Gruppen-IDs und Property-Ids vorab in die DB (Schritt 10b): keine Zusatzanfragen."""
    for name, group in groups:
        db.set_market_group(conn, name, group, None, NOW.isoformat())
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    db.set_asset_property(
        conn, steam_listings.SEED_PROPERTY_NAME, SEED_PROPERTY_ID, NOW.isoformat()
    )


def _clients(conn, transport, budget):
    """`Clients` nach 13a-Entscheidung 7: beide Clients, ein Budget, dieselbe Uhr."""
    def clock():
        return NOW

    return pipeline.Clients(
        steam=steam_client.SteamClient(
            conn, _html_transport, clock, budget, query_transport=transport
        ),
        listings=steam_listings.ListingsClient(
            conn, _html_transport, clock, budget, query_transport=transport
        ),
        budget=budget,
    )


def _request(include_gold=True, wears=("FN",), c_max=C_MAX):
    """Die Eingabe des Nutzerflusses; Ziel-Wear FN, 5er-Pfad nach Bedarf (A1)."""
    return search.SearchRequest(
        c_max_cent=c_max,
        hitrate_min=HR_MIN,
        target_wears=tuple(wears),
        include_gold=include_gold,
    )


def _scan(conn, schema, collection, transport, limit=100, **kwargs):
    """Ein vollstaendiger Scan gegen den Fake - der Weg, den die CLI (13b) geht."""
    clients = _clients(conn, transport, steam_client.RequestBudget(limit))
    return pipeline.run_scan(schema, [collection], _request(**kwargs), clients, NOW)


def _build(conn, schema, collection, transport, limit=100, **kwargs):
    """Nur das Universum bauen (3.4) - ohne die Suche darauf."""
    clients = _clients(conn, transport, steam_client.RequestBudget(limit))
    return pipeline.build_universe(schema, [collection], clients, _request(**kwargs), NOW)


@pytest.fixture
def gate(conn, gold_schema):
    """Das Gate-Szenario der Handrechnung: ein Scan, ein Fake, eine DB."""
    _seed_known(conn)
    transport = _QueryTransport()
    scan = _scan(conn, gold_schema, GOLD_COLLECTION, transport)
    return scan, transport, conn


# --- Gate: der 5er-Kandidat entsteht end-to-end ------------------------------------------------

def test_step13c_gate_scan_finds_exactly_one_gold_candidate(gate):
    """Nutzerfluss 2-4 mit `include_gold`: genau der 5er der Handrechnung entsteht."""
    scan, _transport, _conn = gate
    assert len(scan.result.candidates) == 1
    candidate = scan.result.candidates[0]
    assert candidate.contract_type == search.CONTRACT_GOLD
    assert candidate.paper_trading_only is True     # A1: nur Paper-Trading
    assert candidate.collection == GOLD_COLLECTION
    assert candidate.target_skin_id == KARAMBIT_ID
    assert candidate.target_wear == search.WEAR_ANY  # Vanilla-Ziel ohne Wear (2.3 v7.1)
    assert candidate.way == "B1"


def test_step13c_gate_inputs_are_five_covert_listings(gate):
    """2.1/3.2: fuenf Covert-Inputs, die fuenf guenstigsten aufgeloesten Listings (B1)."""
    scan, _transport, _conn = gate
    candidate = scan.result.candidates[0]
    assert len(candidate.inputs) == 5
    assert {slot.skin_id for slot in candidate.inputs} == {AWP}
    assert tuple(slot.price_cent for slot in candidate.inputs) == EXPECTED_INPUT_PRICES
    assert tuple(slot.listing_id for slot in candidate.inputs) == EXPECTED_INPUT_LISTING_IDS
    assert tuple(slot.float_text for slot in candidate.inputs) == EXPECTED_INPUT_FLOATS


def test_step13c_gate_valuation_matches_the_hand_computation(gate):
    """Handrechnung: C_in 5100, EV 23479/2, ROI 13279/10200, HitRate 1/2."""
    scan, _transport, _conn = gate
    v = scan.result.candidates[0].valuation
    assert v.c_in_cent == C_IN
    assert v.churn_cost_cent == 0
    assert v.c_total_cent == C_IN
    assert v.ev_exact == EV_EXACT
    assert v.ev_cent == EV_CENT
    assert v.roi == ROI
    assert v.hitrate == HITRATE
    assert scan.result.candidates[0].avg_norm == AVG_NORM


def test_step13c_gate_outcome_table_is_the_whole_gold_pool(gate):
    """2.1 A1/2.3 v7.1: beide Pool-Items, das Vanilla-Item ohne Float und ohne Wear."""
    scan, _transport, _conn = gate
    outcomes = scan.result.candidates[0].outcomes
    assert [row.skin_id for row in outcomes] == [BAYONET_ID, KARAMBIT_ID]
    assert [row.gold_item for row in outcomes] == [BAYONET_ITEM, KARAMBIT_ITEM]
    assert sum((row.prob for row in outcomes), Fraction(0)) == Fraction(1)
    bayonet, karambit = outcomes
    assert bayonet.prob == Fraction(1, 2)
    assert bayonet.out_float == OUT_FLOAT_BAYONET
    assert bayonet.wear == "MW"
    assert bayonet.sell_cent == 0                 # kein Preis -> nie geschaetzt
    assert bayonet.discount == Fraction(1)
    assert karambit.prob == Fraction(1, 2)
    assert karambit.out_float is None             # float_unknown (2.3 v7.1)
    assert karambit.wear is None
    assert karambit.sell_cent == SELL_KARAMBIT    # wearloser Preis
    assert karambit.discount == DISCOUNT_KARAMBIT
    assert karambit.effective_sell_cent == EFFECTIVE_KARAMBIT


def test_step13c_gate_request_count_and_order_match_the_hand_count(gate):
    """3.4/Entscheidung 3: 4 Gold-Preis-, 1 Listings- und 2 Order-/History-Anfragen = 7."""
    scan, transport, _conn = gate
    assert scan.build.requests_used == GATE_REQUESTS
    assert transport.count == GATE_REQUESTS
    assert transport.requested() == [
        (steam_client.ACTION_PRICEHISTORY, BAYONET_FN),
        (steam_client.ACTION_ORDERBOOK, BAYONET_FN),
        (steam_client.ACTION_PRICEHISTORY, KARAMBIT),
        (steam_client.ACTION_ORDERBOOK, KARAMBIT),
        (steam_client.ACTION_LISTINGS, GROUP_AWP),
        (steam_client.ACTION_ORDERBOOK, AWP_FN),
        (steam_client.ACTION_PRICEHISTORY, AWP_FN),
    ]
    assert scan.build.budget_exhausted is False


def test_step13c_gate_gold_prices_carry_the_wearless_price(gate):
    """2.3 v7.1: das Vanilla-Item wird ohne Wear-Suffix und ohne Wear-Schluessel gefuehrt."""
    scan, _transport, _conn = gate
    prices = scan.build.universe.gold_prices
    assert (KARAMBIT_ITEM, None) in prices
    assert prices[(KARAMBIT_ITEM, None)].p25_cent == P25_KARAMBIT
    assert prices[(KARAMBIT_ITEM, None)].volume_30d == VOLUME_30D
    assert (BAYONET_ITEM, "FN") in prices
    assert prices[(BAYONET_ITEM, "FN")].p25_cent is None
    assert search.sell_for_gold(scan.build.universe, KARAMBIT_ITEM, None) == SELL_KARAMBIT


def test_step13c_gate_covert_input_is_in_the_universe(gate):
    """Entscheidung 8: der Covert-Input wird gescannt und steht sichtbar im Universum (3.4)."""
    scan, _transport, _conn = gate
    assert scan.build.inputs_in_universe == (AWP,)
    assert scan.build.outcomes_in_universe == ()   # Entscheidung 9: Gold-Items sind keine Skins
    assert set(scan.build.universe.skins) == {AWP}


def test_step13c_gate_covert_listings_are_in_the_universe(gate):
    """1.3/3.2 B1: die Listings des Covert-Inputs stehen dem 5er als Inputs zur Verfuegung."""
    scan, _transport, _conn = gate
    listings = scan.build.universe.steam_listings
    assert len(listings) == LISTINGS_ON_PAGE
    assert {listing.skin_id for listing in listings} == {AWP}
    assert all(isinstance(listing.float_text, str) for listing in listings)


def test_step13c_gate_covert_buy_order_is_in_the_universe(gate):
    """3.2 Weg A: Orderpreis und `V_tag` des Covert-Inputs, exakt als Bruch."""
    scan, _transport, _conn = gate
    orders = scan.build.universe.buy_orders
    assert len(orders) == 1
    assert orders[0].skin_id == AWP
    assert orders[0].order_price_cent == ORDER_PRICE_AWP
    assert orders[0].v_per_day == V_PER_DAY_AWP


def test_step13c_gate_listings_are_persisted(gate):
    """1.3: jedes gesehene Listing des Covert-Inputs steht in `listings` (Preis in Cent)."""
    _scan_result, _transport, conn = gate
    rows = db.list_listings(conn)
    assert len(rows) == LISTINGS_ON_PAGE
    assert {row.skin_id for row in rows} == {AWP}
    assert all(isinstance(row.price, int) for row in rows)
    assert all(isinstance(row.float, str) for row in rows)
    assert len(db.candidate_listings(conn)) == LISTINGS_ON_PAGE


def test_step13c_gate_universe_collections_carry_the_gold_pool(gate):
    """Entscheidung 6/A2: `search` prueft `gold_pool` ueber `Universe.collections`."""
    scan, _transport, _conn = gate
    info = scan.build.universe.collections[GOLD_COLLECTION]
    assert tuple(info.gold_pool) == (BAYONET_ITEM, KARAMBIT_ITEM)
    assert search.gold_pool_of(scan.build.universe, GOLD_COLLECTION) == (
        BAYONET_ITEM,
        KARAMBIT_ITEM,
    )


def test_step13c_gate_pool_item_without_price_is_reported(gate):
    """Entscheidung 6b/3.4: das Pool-Item ohne Preis steht mit seinem Gold-Namen im Ergebnis."""
    scan, _transport, _conn = gate
    assert (BAYONET_FN, pipeline.REASON_NO_PRICE) in scan.build.skipped
    assert pipeline.gold_market_hash_name(BAYONET_ITEM, "FN") == BAYONET_FN
    assert pipeline.gold_market_hash_name(KARAMBIT_ITEM, None) == KARAMBIT


def test_step13c_gate_types_are_the_agreed_ones(gate):
    """CLAUDE.md: Geld ist `int` in Cent, P und L sind `Fraction`, Floats bleiben Text."""
    scan, _transport, _conn = gate
    candidate = scan.result.candidates[0]
    for slot in candidate.inputs:
        assert isinstance(slot.price_cent, int) and not isinstance(slot.price_cent, bool)
        assert isinstance(slot.float_text, str)
    for row in candidate.outcomes:
        assert isinstance(row.prob, Fraction)
        assert isinstance(row.discount, Fraction)
        assert isinstance(row.sell_cent, int)
        assert row.out_float is None or isinstance(row.out_float, float)
    assert isinstance(candidate.valuation.ev_exact, Fraction)
    assert isinstance(candidate.valuation.roi, Fraction)
    assert isinstance(candidate.valuation.hitrate, Fraction)
    assert scan.build.universe.r == procurement.default_r()


# --- Ohne `include_gold` aendert sich nichts (Entscheidung 1) ----------------------------------

def test_step13c_without_gold_no_covert_request_is_made(conn, gold_schema):
    """Entscheidung 1/A1: ohne den 5er-Pfad kostet die Covert-Stufe kein Budget (3.4)."""
    _seed_known(conn)
    transport = _QueryTransport()
    scan = _scan(conn, gold_schema, GOLD_COLLECTION, transport, include_gold=False)
    assert transport.count == 0
    assert scan.build.requests_used == 0
    assert scan.build.universe.gold_prices == {}
    assert scan.build.universe.steam_listings == ()
    assert scan.build.universe.buy_orders == ()
    assert scan.build.inputs_in_universe == ()
    assert scan.result.candidates == ()


def test_step13c_mixed_collection_orders_the_gold_stage_last(conn, mix_schema):
    """Entscheidung 3: erst die Standard-Stufe, dann die Gold-Stufe - Reihenfolge gepinnt."""
    _seed_known(conn, groups=((AWP_FN, GROUP_AWP), (P250_FN, GROUP_P250)))
    transport = _QueryTransport()
    build = _build(conn, mix_schema, MIX_COLLECTION, transport)
    assert transport.requested() == [
        (steam_client.ACTION_PRICEHISTORY, AWP_FN),
        (steam_client.ACTION_ORDERBOOK, AWP_FN),
        (steam_client.ACTION_PRICEHISTORY, BAYONET_FN),
        (steam_client.ACTION_ORDERBOOK, BAYONET_FN),
        (steam_client.ACTION_PRICEHISTORY, KARAMBIT),
        (steam_client.ACTION_ORDERBOOK, KARAMBIT),
        (steam_client.ACTION_LISTINGS, GROUP_P250),
        (steam_client.ACTION_ORDERBOOK, P250_FN),
        (steam_client.ACTION_LISTINGS, GROUP_AWP),
    ]
    assert build.requests_used == MIX_REQUESTS
    assert build.inputs_in_universe == (MIX_AWP, MIX_P250)


def test_step13c_mixed_collection_without_gold_keeps_the_standard_stage(conn, mix_schema):
    """Entscheidung 1: ohne `include_gold` bleiben genau die Standard-Anfragen uebrig."""
    _seed_known(conn, groups=((AWP_FN, GROUP_AWP), (P250_FN, GROUP_P250)))
    transport = _QueryTransport()
    build = _build(conn, mix_schema, MIX_COLLECTION, transport, include_gold=False)
    assert transport.requested() == [
        (steam_client.ACTION_PRICEHISTORY, AWP_FN),
        (steam_client.ACTION_ORDERBOOK, AWP_FN),
        (steam_client.ACTION_LISTINGS, GROUP_P250),
        (steam_client.ACTION_ORDERBOOK, P250_FN),
    ]
    assert build.requests_used == MIX_REQUESTS_WITHOUT_GOLD
    assert build.universe.gold_prices == {}
    assert build.inputs_in_universe == (MIX_P250,)
    assert build.outcomes_in_universe == (MIX_AWP,)


def test_step13c_collection_without_gold_pool_has_no_gold_stage(conn, dust2_schema):
    """A2: ohne `gold_pool` entsteht keine Gold-Stufe - `include_gold` kostet nichts extra."""
    with_gold = _QueryTransport(history={}, orderbook={}, listings={})
    without_gold = _QueryTransport(history={}, orderbook={}, listings={})
    build_a = _build(conn, dust2_schema, DUST2_COLLECTION, with_gold)
    build_b = _build(
        db.connect(), dust2_schema, DUST2_COLLECTION, without_gold, include_gold=False
    )
    assert with_gold.requested() == without_gold.requested()
    assert build_a.requests_used == build_b.requests_used
    assert build_a.inputs_in_universe == build_b.inputs_in_universe
    assert build_a.universe.gold_prices == {}


# --- `float_max` der Covert-Inputs (Entscheidung 4 und 5) --------------------------------------

def test_step13c_float_max_for_a_vanilla_target_is_the_input_maximum(gate):
    """Entscheidung 4: ohne Float-Range gilt `avgNorm_max = 1.0` -> `float_max = max_i`."""
    _scan_result, transport, _conn = gate
    assert transport.float_max_of(GROUP_AWP) == [FLOAT_MAX_VANILLA]
    assert FLOAT_MAX_VANILLA == float("0.8")


def test_step13c_float_max_for_a_range_target_follows_the_formula(conn, gold_schema):
    """Entscheidung 4: mit Float-Range wie im 10er - `out_float(avgNorm_max(w), min_i, max_i)`."""
    _seed_known(conn)
    transport = _QueryTransport(
        history={BAYONET_FN: HISTORY_BAYONET, AWP_FN: HISTORY_BODIES[AWP_FN]},
        orderbook={BAYONET_FN: ORDERBOOK_BAYONET, AWP_FN: ORDERBOOK_BODIES[AWP_FN]},
    )
    _build(conn, gold_schema, GOLD_COLLECTION, transport)
    assert transport.float_max_of(GROUP_AWP) == [FLOAT_MAX_BAYONET]


def test_step13c_float_max_ignores_pool_items_without_price(conn, gold_schema):
    """Entscheidung 4/3.3: ein Pool-Item ohne Preis liefert kein Float-Budget."""
    _seed_known(conn)
    both = _QueryTransport(
        history={
            BAYONET_FN: HISTORY_BAYONET,
            KARAMBIT: HISTORY_BODIES[KARAMBIT],
            AWP_FN: HISTORY_BODIES[AWP_FN],
        },
        orderbook={
            BAYONET_FN: ORDERBOOK_BAYONET,
            KARAMBIT: ORDERBOOK_BODIES[KARAMBIT],
            AWP_FN: ORDERBOOK_BODIES[AWP_FN],
        },
    )
    _build(conn, gold_schema, GOLD_COLLECTION, both)
    # Beide Pool-Items haben einen Preis: das groessere Budget (Vanilla) gewinnt.
    assert both.float_max_of(GROUP_AWP) == [max(FLOAT_MAX_VANILLA, FLOAT_MAX_BAYONET)]


def test_step13c_float_max_needs_a_priced_pool_item(conn, gold_schema):
    """3.4: ohne ein einziges bewertbares Pool-Item wird keine Listings-Anfrage gestellt."""
    _seed_known(conn)
    transport = _QueryTransport(history={}, orderbook={})
    build = _build(conn, gold_schema, GOLD_COLLECTION, transport)
    assert transport.float_max_of(GROUP_AWP) == []
    assert (steam_client.ACTION_LISTINGS, GROUP_AWP) not in transport.requested()
    assert build.universe.steam_listings == ()


def test_step13c_one_listing_request_per_covert_skin_and_wear(conn, gold_schema):
    """Entscheidung 5: zwei Pool-Items, zwei Ziel-Wears - trotzdem je Wear nur eine Anfrage."""
    _seed_known(conn, groups=((AWP_FN, GROUP_AWP), (AWP_MW, GROUP_AWP)))
    transport = _QueryTransport(
        history={
            BAYONET_FN: HISTORY_BAYONET,
            KARAMBIT: HISTORY_BODIES[KARAMBIT],
            AWP_FN: HISTORY_BODIES[AWP_FN],
        },
        orderbook={
            BAYONET_FN: ORDERBOOK_BAYONET,
            KARAMBIT: ORDERBOOK_BODIES[KARAMBIT],
            AWP_FN: ORDERBOOK_BODIES[AWP_FN],
        },
    )
    _build(conn, gold_schema, GOLD_COLLECTION, transport, wears=("FN", "MW"))
    listings_calls = [
        pair for pair in transport.requested() if pair[0] == steam_client.ACTION_LISTINGS
    ]
    assert listings_calls == [
        (steam_client.ACTION_LISTINGS, GROUP_AWP),
        (steam_client.ACTION_LISTINGS, GROUP_AWP),
    ]
    # Je Ziel-Wear genau ein Budget; das wearlose Vanilla-Item erzeugt keine dritte Anfrage.
    assert transport.float_max_of(GROUP_AWP) == [FLOAT_MAX_VANILLA, FLOAT_MAX_VANILLA]
    # Das Vanilla-Item wird nur einmal bepreist, das Item mit Range je Ziel-Wear (2.3 v7.1).
    names = [name for _action, name in transport.requested()]
    assert names.count(KARAMBIT) == 2                       # QueryPriceHistory + orderbook
    assert names.count(BAYONET_FN) == 2


# --- Grenzen des Universums (3.4, Entscheidung 2) ----------------------------------------------

def test_step13c_universe_too_large_by_gold_inputs_before_any_request(
    conn, gold_schema, monkeypatch
):
    """3.4/Entscheidung 2: Covert-Inputs zaehlen in `universe_max_inputs` - Abbruch vorab."""
    _patch_params(monkeypatch, universe_max_inputs=0)
    _seed_known(conn)
    transport = _QueryTransport()
    with pytest.raises(pipeline.UniverseTooLarge):
        _build(conn, gold_schema, GOLD_COLLECTION, transport)
    assert transport.count == 0


def test_step13c_gold_inputs_do_not_count_without_include_gold(conn, gold_schema, monkeypatch):
    """Entscheidung 1: ohne den 5er-Pfad gibt es keine Covert-Input-Stufe und keine Grenze."""
    _patch_params(monkeypatch, universe_max_inputs=0)
    _seed_known(conn)
    transport = _QueryTransport()
    build = _build(conn, gold_schema, GOLD_COLLECTION, transport, include_gold=False)
    assert build.inputs_in_universe == ()
    assert transport.count == 0


def test_step13c_universe_too_large_by_gold_outcomes_before_any_request(
    conn, gold_schema, monkeypatch
):
    """3.4/Entscheidung 2: Gold-Pool-Items zaehlen in `universe_max_outcomes`."""
    _patch_params(monkeypatch, universe_max_outcomes=1)
    _seed_known(conn)
    transport = _QueryTransport()
    with pytest.raises(pipeline.UniverseTooLarge):
        _build(conn, gold_schema, GOLD_COLLECTION, transport)
    assert transport.count == 0


# --- Ausfaelle der Gold-Stufe (Entscheidung 6b, 3.4) -------------------------------------------

def test_step13c_covert_input_without_usable_listing_is_reported(conn, gold_schema):
    """Entscheidung 6b/1.3: eine leere Antwort macht Weg B1 unbeschaffbar - sichtbar in 3.4.

    Weg A bleibt unberuehrt (Orderbuch und Historie des Covert-Inputs liegen weiter vor),
    deshalb entsteht weiter genau ein Kandidat - der Weg-A-Contract (3.2: alle Wege werden
    gerechnet, `C_total = min` ueber die verfuegbaren).
    """
    _seed_known(conn)
    transport = _QueryTransport(listings={GROUP_AWP: LISTINGS_EMPTY})
    scan = _scan(conn, gold_schema, GOLD_COLLECTION, transport)
    assert (AWP_FN, pipeline.REASON_NO_LISTINGS) in scan.build.skipped
    assert scan.build.universe.steam_listings == ()
    assert all(candidate.way != "B1" for candidate in scan.result.candidates)
    assert len(scan.result.candidates) == 1
    candidate = scan.result.candidates[0]
    assert candidate.way == "A"
    assert candidate.status == search.STATUS_PLANNED
    assert candidate.contract_type == search.CONTRACT_GOLD
    assert candidate.paper_trading_only is True     # A1: nur Paper-Trading
    v = candidate.valuation
    assert v.c_in_cent == WAY_A_C_IN
    assert v.churn_cost_cent == WAY_A_CHURN
    assert v.c_total_cent == WAY_A_C_TOTAL
    assert v.ev_exact == EV_EXACT
    assert v.roi == WAY_A_ROI
    assert v.hitrate == HITRATE
    assert candidate.t_days == WAY_A_T_DAYS


def test_step13c_covert_input_without_orderbook_is_reported(conn, gold_schema):
    """Entscheidung 6b/3.2: ohne Orderpreis kein `BuyOrderInfo` - und keine Historie-Anfrage."""
    _seed_known(conn)
    transport = _QueryTransport(orderbook={KARAMBIT: ORDERBOOK_BODIES[KARAMBIT]})
    build = _build(conn, gold_schema, GOLD_COLLECTION, transport)
    assert (AWP_FN, pipeline.REASON_NO_ORDERBOOK) in build.skipped
    assert build.universe.buy_orders == ()
    assert (steam_client.ACTION_PRICEHISTORY, AWP_FN) not in transport.requested()


def test_step13c_exhausted_budget_in_the_gold_stage_returns_the_partial_universe(
    conn, gold_schema
):
    """3.4: ist das Budget mitten in der Gold-Stufe leer, endet der Scan ohne Absturz."""
    _seed_known(conn)
    transport = _QueryTransport()
    build = _build(conn, gold_schema, GOLD_COLLECTION, transport, limit=5)
    assert build.budget_exhausted is True
    assert build.requests_used == 5
    assert len(build.universe.steam_listings) == LISTINGS_ON_PAGE
    assert build.universe.buy_orders == ()
    assert (AWP_FN, pipeline.REASON_BUDGET) in build.skipped
