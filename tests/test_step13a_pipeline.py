"""Schritt 13a - Gate-Test der Pipeline: Universum bauen, Budget halten, Listings sichern.

Spezifikation: docs/PLAN.md Nutzerfluss (Schritte 2-4), 3.4, 3.1, 3.2, 3.3, 1.3, 2.3 und
Aenderungsprotokoll v7.1 #20-#23. Getestet wird `src/tradeup/pipeline.py`: das Modul, das aus
den statischen Daten (Schritt 7) und den Clients (Schritte 9/9b/10/10b) das in-memory
`search.Universe` (Schritt 12/12b) baut, dabei das Anfragebudget je Scan einhaelt und jedes
gesehene Listing in die DB schreibt.

Plan-Wortlaut, der hier umgesetzt wird
======================================

Nutzerfluss, Schritte 2-4:

    2. Suche:     Rueckwaertssuche (3.3) ueber die Datenbank, gefiltert auf C_total <= C_max
    3. Rechner:   pro Kandidat P(o), outFloat_o, sell(o), EV, ROI, HitRate
    4. Filter:    ROI > 0 UND HitRate >= HR_min UND Beschaffbarkeit UND Output-Liquiditaet

3.4 "Anfragebudget und Universum":

    "Steam: `steam_rate_limit_per_min` (Default 20). ... Bei `scan_interval_min = 30` stehen
    je Scan 600 Steam-Anfragen ... zur Verfuegung. Daraus folgt die Groesse des beobachteten
    Universums:
      - `priceoverview` stuendlich fuer alle Outcomes im Universum -> `U_out <= 300` Outcomes
      - `itemordershistogram` je Vorstufen-Skin alle 10 min -> `U_in <= 200` Input-Skins
      - Rest fuer Listing-Seiten und `pricehistory`-Nachladen ...
    `U_out` wird nach Volumen x Preis (Liquiditaet) gewaehlt und woechentlich neu bestimmt.
    Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

3.1: "sell(o) = net(P25)"; "Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)";
`V_tag` (0.1 Bed. 3 A) aus `pricehistory` zum Orderpreis.

3.2 Weg A: "`p = p_uniform(skin, Float-Budget) x p_pessimism`"; Weg B1: "C_in = Summe
Kaeuferpreis der n guenstigsten aufgeloesten Listings mit norm <= Float-Budget".

3.3: "avgNorm_max = (upper(w) - epsilon - min_o) / (max_o - min_o)".

1.3: "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."; "`float` als Text der
Originalquelle, Umwandlung in float64 erst in der Engine."; Tabelle `listings`.

v7.1 #23: Query-Actions als Primaerweg (`QueryPriceHistory`, `orderbook/Load`,
`QueryListingsForItem` mit serverseitigem Float-Bereichsfilter, `QueryDescription` fuer die
Gruppen-ID). "Jede Query-Action zaehlt als eine Steam-Anfrage (3.4)."

Entscheidungen des Teamleiters (verbindlich fuer Schritt 13a)
============================================================

1.  `build_universe(schema, collection_ids, clients, request, now, r=None) -> BuildResult`
    baut das Universum ausschliesslich aus den angegebenen Collections; eine automatische
    Auswahl nach "Volumen x Preis" (3.4) ist in 13a NICHT enthalten und bleibt offen.
    `universe_max_outcomes` / `universe_max_inputs` aus params.yaml werden VOR der ersten
    Anfrage geprueft: zu gross -> `UniverseTooLarge(ValueError)`. Nur non-StatTrak- und
    non-Souvenir-Namen (der Scan handelt nur mit normalen Items).
2.  Anfragereihenfolge je Scan:
    (a) je Outcome-Skin (naechste Rarity-Stufe, `phase_variant == none`) und je Ziel-Wear:
        `steam.price_info(steam_client.market_hash_name(name, wear, False, False))`;
    (b) je Input-Skin (Vorstufe) und Ziel-Wear:
        `float_max = max` ueber die Outcomes o mit `sell(o) > 0` von
        `floatcalc.out_float(floatcalc.avg_norm_max(wear.target_upper(w), min_o, max_o),
        min_i, max_i)`, dann `listings.query_listings(name, start=0, float_max=float_max)`;
        jedes Listing der Antwort geht per `to_db_listing(..., seen_at=now.isoformat())` in
        die DB (auch das unbrauchbare), jedes brauchbare zusaetzlich per
        `to_search_listing` ins Universum;
    (c) je Input-Skin (und Ziel-Wear): `orderhistogram` -> `order_price_cent`,
        `pricehistory` -> `v_per_day(points, now, order_price)`; fehlt eines von beiden, gibt
        es kein `BuyOrderInfo` (nie schaetzen, CLAUDE.md).
3.  Ein `RequestBudget` je Scan, von `SteamClient` und `ListingsClient` geteilt.
    `BudgetExhausted` wird in `build_universe` abgefangen: zurueck kommt das bis dahin
    gebaute Universum mit `budget_exhausted=True` und gefuelltem `skipped`.
4.  `BuildResult(universe, outcomes_in_universe, inputs_in_universe, skipped,
    budget_exhausted, requests_used)`.
5.  Gold: `gold_outcomes` aus `schema.to_search_gold_outcomes`; `gold_prices` nur bei
    `request.include_gold`. `gold_market_hash_name(item, wear)` liefert "★ Karambit"
    (Vanilla, `wear=None`), "★ Karambit | Fade (Factory New)" und
    "★ Sport Gloves | Vice (Field-Tested)".
6.  `run_scan(schema, collection_ids, request, clients, now) -> ScanResult(build, result)`.
7.  `@dataclass Clients(steam, listings, budget)`; gebaut wird sie erst in Schritt 13b (CLI).

Entscheidungen dieses Tests (Fortsetzung; pessimistisch und deterministisch, CLAUDE.md)
=======================================================================================

8.  `outcomes_in_universe` / `inputs_in_universe` sind aufsteigend sortierte **Skin-Ids**:
    "Was nicht im Universum ist, wird nicht gescannt" (3.4) ist eine Aussage ueber Skins,
    und `Universe.skins` ist nach Skin-Id geschluesselt. `skipped` dagegen fuehrt
    **Market-Hash-Namen**, weil ein Skin je Wear-Stufe getrennt ausfallen kann.
9.  `skipped` ist eine Folge von `(market_hash_name, reason)` mit genau fuenf Gruenden, die
    das Modul als Konstanten fuehrt: `REASON_NO_PRICE` (Outcome ohne P25 und ohne Buy Order
    -> `sell = 0`), `REASON_NO_LISTINGS` (Input ohne ein einziges verwertbares Listing ->
    Weg B1 nicht beschaffbar; Teamleiter-Entscheidung zur offenen Frage unten),
    `REASON_NO_ORDERBOOK` (Input ohne Orderbuch -> Weg A nicht bewertbar),
    `REASON_NO_HISTORY` (Input mit Orderbuch, aber ohne Historie -> kein `V_tag`),
    `REASON_BUDGET` (nach 3.4 gar nicht mehr angefragt). Reihenfolge = Anfragereihenfolge,
    jedes Paar `(name, reason)` steht hoechstens einmal darin.
10. Faellt das Orderbuch eines Input-Skins aus, wird seine `pricehistory` NICHT angefragt:
    ohne Orderpreis gaebe es kein `V_tag` (`v_per_day` braucht den Orderpreis) und damit
    kein `BuyOrderInfo`; die Anfrage waere verschwendetes Budget (3.4). Das macht
    `requests_used` deterministisch.
11. `requests_used` ist das in diesem Scan verbrauchte Budget (`limit - remaining` ueber den
    Lauf), nicht die Zahl der Transportaufrufe: Cache-Treffer kosten kein Budget (v7.1 #21),
    und Gruppen-/Property-Anfragen des `ListingsClient` zaehlen mit (3.4).
12. Je `(Input-Skin, Ziel-Wear)` entsteht hoechstens ein `BuyOrderInfo`; bei mehreren
    Ziel-Wears kann derselbe Skin mehrere haben, und `search` waehlt nach 3.2 den
    guenstigsten Weg (search-Festlegung 8). `BuyOrderInfo` traegt keine Wear-Stufe.
13. `csfloat_listings` bleibt leer: es gibt keinen CSFloat-Client (v7.1 #22 hat den
    Inspect-Weg gestrichen). Weg B2 wird damit nie beschafft - pessimistisch korrekt.
14. Ohne `r` kommt der Wechselkurs aus `procurement.default_r()` (A6, `fx_r_initial`).
15. Ziel-Wears kommen aus `request.target_wears`, sonst aus `params["target_wears"]`.
16. Eine unbekannte Collection-Id ist ein `ValueError` (nie raten); `collection_ids = ()`
    ergibt ein leeres Universum ohne eine einzige Anfrage.
17. `build_universe` stellt nie eine Netzanfrage selbst: das Modul importiert weder
    `urllib` noch `http` noch `socket`; alles laeuft ueber die injizierten Clients.

Fixtures (Herkunft in tests/fixtures/README.md)
===============================================

Real (Nutzer, 2026-09-07):
    steam_actions_listings_ak47_safari_mesh_float_le_007.json  20 FN-Listings, total 163
    steam_actions_description_ak47_safari_mesh_fn.json         Gruppen-ID G180720483004

Synthetisch (dieses Repo, Format der Original-Antworten):
    skins_snapshot_dust2_mini.synthetic.json
        Auszug aus `skins_snapshot.json`: die drei Mil-Spec-Skins der Dust-2-Collection
        (vollstaendige Stufe, deshalb bleibt P(o) = 1/3 echt) und zwei ihrer fuenf
        Industrial-Skins (AK-47 | Safari Mesh, Tec-9 | VariCamo). Werte unveraendert, nur
        die vom Loader benutzten Felder. Die Kuerzung der Input-Stufe aendert nichts an der
        Rechnung: Inputs tragen kein Gewicht in P(o).
    steam_actions_pricehistory_*.synthetic.json    je 5 Stundenpunkte im 30-Tage-Fenster
    steam_actions_orderbook_*.synthetic.json       je `amtMaxBuyOrder` und Kompaktlisten
    steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json   total_count 0

Der Fake-Transport beantwortet eine URL nach `q=<Aktion>` und dem ersten Argument aus `qp`
(Market-Hash-Name bzw. Gruppen-ID). Den `float_max`-Wert der Listings-Anfrage ignoriert er:
die reale Fixture wurde mit `float_max = 0.07` geholt, die Suche fragt mit 0.14621: der
Server liefert dafuer eine Obermenge, und der exakte Test `norm <= avgNorm_max` liegt
ohnehin in `search` (steam_listings-Befund F). Fehlt ein Koerper, wirft der Fake einen
Transportfehler - genau so entsteht im Gate-Szenario der Ausfall von PP-Bizon und Tec-9.

Handrechnung des Gate-Szenarios (Collection "The Dust 2 Collection", Ziel-Wear nur FN)
======================================================================================

Universum: Outcomes = die drei Mil-Spec-Skins, Inputs = die zwei Industrial-Skins.

    Preise (synthetisch, FN):
      M4A1-S | VariCamo   P25 = 250.00 S = 25000 ct, Volumen 5 x 24 = 120 -> L = 0.00
      SG 553 | Damascus   P25 = 200.00 S = 20000 ct, Volumen 120        -> L = 0.00
      PP-Bizon | Brass    beide Anfragen scheitern -> PriceInfo(None, 0, None), sell = 0,
                          Volumen 0 -> L = 1
      sell = net(P25) nach der stueckweisen Gebuehrenformel:
          net(25000) = 21739     net(20000) = 17392
    Inputs (real): AK-47 | Safari Mesh, Buy Order 700 ct, V_tag = 150 Kaeufe / 30 d = 5/Tag;
      Tec-9 | VariCamo: keine Listings (total_count 0), kein Orderbuch.

    Float-Budget der Listings-Anfrage fuer Safari Mesh (0.06 - 0.8), Ziel-Wear FN:
      target_upper(FN) = 0.07 - 0.0001 = 0.0699
      avgNorm_max(M4A1-S, 0 - 0.6)   = 0.0699 / 0.6 = 0.1165  -> float_max = 0.14621
      avgNorm_max(SG 553, 0 - 1)     = 0.0699             -> float_max = 0.111726
      PP-Bizon zaehlt nicht (sell = 0)          =>  float_max = max = 0.14621

    Weg B1 (3.2): die 10 guenstigsten der 20 aufgeloesten FN-Listings (Kaeuferpreis
    unPrice + unFee, aufsteigend):
      1078 + 1092 + 1092 + 1112 + 1129 + 1170 + 1174 + 1197 + 1200 + 1231 = 11475 = C_in
      churn_cost = 0  ->  C_total = 11475 <= C_max = 12000
      avgNorm der zehn Floats = 0.006481613661791831

    Ziel-Outcome: nur SG 553 kommt durch den Vorfilter aus 3.3. Fuer M4A1-S als Ziel ist
    avgNorm_max = 0.1165, damit landen SG 553 und PP-Bizon im schlechtesten Fall in MW -
    dafuer hat das Universum keinen Preis (Ziel-Wear ist nur FN), also 1/3 < HR_min = 0.5.
    Fuer SG 553 als Ziel liegt jedes o' in FN: 2 von 3 ueber C_lower = 10 x 700 = 7000.
    PP-Bizon ist mit sell = 0 nie Ziel (3.3: "fuer jedes Outcome o mit sell(o) > 0").

    outFloat_o = avgNorm x (max_o - min_o) + min_o:
      M4A1-S  0.006481... x 0.6 = 0.0038889681970750985 -> FN
      SG 553  0.006481613661791831                      -> FN
      PP-Bizon 0.006481613661791831                     -> FN (ohne Preis, sell = 0)

    P(o) = 1/3 je Outcome (Single-Collection, vollstaendige Mil-Spec-Stufe):
      EV  = (21739 + 17392 + 0) / 3 = 39131/3 = 13043.67 ct  -> ev_cent 13043
      ROI = 39131/3 / 11475 - 1 = 4706/34425 = 0.13670...  > roi_min 0.10
      HitRate = 2/3 (21739 > 11475 und 17392 > 11475, 0 nicht)  >= 0.5

    Anfragen (3.4), Handzaehlung = 11:
      3 Outcomes x (QueryPriceHistory + orderbook/Load)      = 6
      2 Inputs   x QueryListingsForItem                      = 2
      Safari Mesh: orderbook/Load + QueryPriceHistory        = 2
      Tec-9: orderbook/Load (scheitert, danach keine History) = 1
    Gruppen-ID und Property-Ids liegen im Gate-Szenario schon in der DB (Schritt 10b); ohne
    sie kostet `QueryDescription` eine weitere Anfrage (eigener Test: 12).

    DB (1.3): alle 20 gesehenen Listings stehen in `listings`; `candidate_listings` liefert
    nur die mit aufgeloestem Float.

Beruehrte Annahmen aus Anhang A: A6 (`r = 0.70` als Platzhalter, hier nur als Default
uebernommen), A7 (`pricehistory` faellt aus -> `sell` faellt auf die Buy Order bzw. auf 0),
A8 (Steam-Float gleich In-Game-Float, weiterhin offen - der Originaltext wird nur
durchgereicht), A9/A10 (Preisobergrenze, hier nicht beruehrt: alle Preise < steam_max_price).

Offene Fragen (im Bericht an den Teamleiter)
============================================

* Die automatische Universumsauswahl nach "Volumen x Preis" (3.4) fehlt bewusst (13a nimmt
  die Collections der Vorgabe).
* Ob `skipped` auch Input-Skins ohne jedes Listing aufnehmen soll, ist entschieden:
  Entscheidung 9 fuehrt `REASON_NO_LISTINGS` als fuenften Grund.
"""
import ast
import datetime
import inspect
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
    probability,
    procurement,
    search,
    steam_client,
    steam_listings,
    wear,
)
from tradeup import schema as schema_pkg

UTC = datetime.UTC
FIXTURES = Path(__file__).parent / "fixtures"

_P = params.load()
APPID = int(_P["steam_appid"])

# Zeitpunkt des Scans: kurz nach dem Abruf der realen Fixtures (2026-09-07 01:29 UTC).
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
COLLECTION = "collection-set-dust-2"

SAFARI = "skin-430436880a99"          # AK-47 | Safari Mesh, industrial, 0.06 - 0.8
TEC9 = "skin-f0efb98b360e"            # Tec-9 | VariCamo,    industrial, 0    - 0.6
M4A1S = "skin-2d90d1532701"           # M4A1-S | VariCamo,   milspec,    0    - 0.6
SG553 = "skin-473110a625aa"           # SG 553 | Damascus Steel, milspec, 0   - 1
BIZON = "skin-891034135d58"           # PP-Bizon | Brass,    milspec,    0    - 1

SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
TEC9_FN = "Tec-9 | VariCamo (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"
SG553_FN = "SG 553 | Damascus Steel (Factory New)"
BIZON_FN = "PP-Bizon | Brass (Factory New)"
SAFARI_MW = "AK-47 | Safari Mesh (Minimal Wear)"

# Gruppen-ID aus der realen `QueryDescription`-Fixture; die des Tec-9 ist erfunden (es gibt
# keine aufgezeichnete Antwort dafuer) und nur der Schluessel des Fakes.
GROUP_SAFARI = "G180720483004"
GROUP_TEC9 = "G000000000001"
BUCKET_SAFARI_FN = "18072048300438CD99B3EA03"

# Property-Ids aus dem `AssetPropertySchema` der SSR-Seite (Schritt 10).
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1

C_MAX = 12000
HR_MIN = Fraction(1, 2)

# --- Sollwerte der Handrechnung (Docstring) ----------------------------------------------------

EXPECTED_INPUT_PRICES = (1078, 1092, 1092, 1112, 1129, 1170, 1174, 1197, 1200, 1231)
EXPECTED_INPUT_LISTING_IDS = (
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
C_IN = 11475
EV_EXACT = Fraction(39131, 3)
EV_CENT = 13043
ROI = Fraction(4706, 34425)
HITRATE = Fraction(2, 3)
SELL_M4A1S = 21739
SELL_SG553 = 17392
P25_M4A1S = 25000
P25_SG553 = 20000
VOLUME_30D = 120
ORDER_PRICE_SAFARI = 700
V_PER_DAY_SAFARI = Fraction(5)
AVG_NORM = 0.006481613661791831
OUT_FLOAT_M4A1S = 0.0038889681970750985
LISTINGS_ON_PAGE = 20
EXPECTED_REQUESTS = 11

# Float-Budget der Listings-Anfrage - gerechnet, nicht abgeschrieben (3.3).
FLOAT_MAX_SAFARI = floatcalc.out_float(
    floatcalc.avg_norm_max(wear.target_upper("FN"), "0", "0.6"), "0.06", "0.8"
)
FLOAT_MAX_SAFARI_WITHOUT_M4A1S = floatcalc.out_float(
    floatcalc.avg_norm_max(wear.target_upper("FN"), "0", "1"), "0.06", "0.8"
)
FLOAT_MAX_TEC9 = floatcalc.out_float(
    floatcalc.avg_norm_max(wear.target_upper("FN"), "0", "0.6"), "0", "0.6"
)


# --- Fixtures und Testdoubles ------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


LISTINGS_FN = _fixture("steam_actions_listings_ak47_safari_mesh_float_le_007.json")
LISTINGS_EMPTY = _fixture("steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json")
DESCRIPTION_SAFARI_FN = _fixture("steam_actions_description_ak47_safari_mesh_fn.json")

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


def _without_wear_property(body):
    """Erstes Listing der realen Antwort ohne Wear-Property: bleibt `float_unknown` (1.3)."""
    data = json.loads(body, parse_float=str)
    asset = data["data"]["listings"][0]["asset"]
    asset["asset_properties"] = [
        entry for entry in asset["asset_properties"]
        if entry["propertyid"] != WEAR_PROPERTY_ID
    ]
    return json.dumps(data)


def _html_transport(url):
    """Der HTML-Fallback darf in Schritt 13a nie laufen (v7.1 #23: Query-Actions zuerst)."""
    raise AssertionError(f"HTML-Transport benutzt: {url}")


class _QueryTransport:
    """Fake der Query-Actions: URL -> Antworttext, mit Aufrufliste (Muster aus Schritt 10b).

    Beantwortet wird nach Aktion und erstem Argument; `float_max` und `start` werden
    ignoriert (Docstring). Ein fehlender Koerper ist ein Transportfehler - so entstehen die
    Ausfaelle des Gate-Szenarios.
    """

    def __init__(self, history=None, orderbook=None, listings=None,
                 description=DESCRIPTION_SAFARI_FN):
        self.history = dict(HISTORY_BODIES if history is None else history)
        self.orderbook = dict(ORDERBOOK_BODIES if orderbook is None else orderbook)
        self.listings = dict(LISTINGS_BODIES if listings is None else listings)
        self.description = description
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
        elif action == steam_listings.ACTION_DESCRIPTION:
            body = self.description
        elif action == steam_client.ACTION_LISTINGS:
            body = self.listings.get(args[0]["strItemName"])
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
        """Der `float_max` der Listings-Anfrage zu einer Gruppe (3.3), aus der URL gelesen."""
        values = []
        for url in self.calls:
            if _action_of(url) != steam_client.ACTION_LISTINGS:
                continue
            args = _qp(url)[0]
            if args["strItemName"] != group_id:
                continue
            filters = args["propertyFilters"]
            values.append(
                None if not filters else next(iter(filters.values()))["float_max"]
            )
        return values


def _qp(url):
    """Argumente einer Query-Action-URL zurueckdecodieren (Muster aus Schritt 9b/10b)."""
    return json.loads(parse_qs(urlsplit(url).query)["qp"][0])


def _action_of(url):
    return parse_qs(urlsplit(url).query)["q"][0]


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus Schritt 9/10/10b)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(pipeline, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


@pytest.fixture(scope="module")
def schema():
    """Die Mini-Collection; einmal je Modul geladen (grosse Fixtures nie mehrfach lesen)."""
    return schema_pkg.load(SNAPSHOT)


@pytest.fixture
def conn():
    return db.connect()


def _seed_known(conn, groups=(SAFARI_FN, TEC9_FN)):
    """Gruppen-IDs und Property-Ids vorab in die DB (Schritt 10b): keine Zusatzanfragen."""
    known = {SAFARI_FN: GROUP_SAFARI, TEC9_FN: GROUP_TEC9}
    for name in groups:
        db.set_market_group(conn, name, known[name], None, NOW.isoformat())
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    db.set_asset_property(
        conn, steam_listings.SEED_PROPERTY_NAME, SEED_PROPERTY_ID, NOW.isoformat()
    )


def _clients(conn, transport, budget):
    """`Clients` nach Entscheidung 7: beide Clients, ein Budget, dieselbe Uhr."""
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


def _request(**overrides):
    """Die Eingabe des Nutzerflusses; Ziel-Wear nur FN, kein 5er-Gold-Pfad."""
    values = {
        "c_max_cent": C_MAX,
        "hitrate_min": HR_MIN,
        "target_wears": ("FN",),
        "include_gold": False,
    }
    values.update(overrides)
    return search.SearchRequest(**values)


def _scan(conn, transport, schema, *, budget_limit=600, request=None,
          groups=(SAFARI_FN, TEC9_FN)):
    """Ein vollstaendiger Scan gegen den Fake - der Weg, den Schritt 13b spaeter geht."""
    _seed_known(conn, groups=groups)
    budget = steam_client.RequestBudget(budget_limit)
    clients = _clients(conn, transport, budget)
    return pipeline.run_scan(
        schema, (COLLECTION,), request if request is not None else _request(), clients, NOW
    )


@pytest.fixture
def gate(conn, schema):
    """Das Gate-Szenario der Handrechnung: ein Scan, ein Fake, eine DB."""
    transport = _QueryTransport()
    result = _scan(conn, transport, schema)
    return result, transport, conn


# --- Modul, API, params (CLAUDE.md) ------------------------------------------------------------

def test_step13a_module_makes_no_network_call_of_its_own():
    """Entscheidung 17: Netz gibt es nur ueber die injizierten Clients (Schritt 9/10)."""
    tree = ast.parse(inspect.getsource(pipeline))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"urllib", "http", "socket", "requests"}


def test_step13a_module_holds_no_number_of_its_own():
    """Jede Zahl kommt aus params.yaml (CLAUDE.md); 0 und 1 sind strukturell."""
    source = inspect.getsource(pipeline)
    numbers = {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    }
    assert numbers <= {0, 1}, f"Zahlen im Modul: {sorted(numbers - {0, 1})}"
    assert str(APPID) not in source


def test_step13a_public_api_is_complete():
    """Entscheidungen 1-7: das ist die Oberflaeche, auf die Schritt 13b baut."""
    for name in (
        "build_universe",
        "run_scan",
        "gold_market_hash_name",
        "Clients",
        "BuildResult",
        "ScanResult",
        "UniverseTooLarge",
        "REASON_NO_PRICE",
        "REASON_NO_LISTINGS",
        "REASON_NO_ORDERBOOK",
        "REASON_NO_HISTORY",
        "REASON_BUDGET",
    ):
        assert hasattr(pipeline, name), name
    assert issubclass(pipeline.UniverseTooLarge, ValueError)


def test_step13a_signatures_are_the_agreed_ones():
    """Entscheidungen 1 und 6: Parameterreihenfolge steht fest (Schritt 13b ruft so auf)."""
    build = inspect.signature(pipeline.build_universe)
    assert list(build.parameters) == ["schema", "collection_ids", "clients", "request", "now", "r"]
    assert build.parameters["r"].default is None
    scan = inspect.signature(pipeline.run_scan)
    assert list(scan.parameters) == ["schema", "collection_ids", "request", "clients", "now"]


def test_step13a_reasons_are_distinct_texts():
    """Entscheidung 9: jeder Ausfallgrund ist unterscheidbar (Anzeige nach 3.4)."""
    reasons = {
        pipeline.REASON_NO_PRICE,
        pipeline.REASON_NO_LISTINGS,
        pipeline.REASON_NO_ORDERBOOK,
        pipeline.REASON_NO_HISTORY,
        pipeline.REASON_BUDGET,
    }
    assert len(reasons) == 5
    assert all(isinstance(reason, str) and reason for reason in reasons)


def test_step13a_params_supply_the_universe_limits():
    """3.4: `U_out <= 300`, `U_in <= 200` stehen in params.yaml, nie im Code."""
    p = pipeline._params()
    assert p["universe_max_outcomes"] == _P["universe_max_outcomes"]
    assert p["universe_max_inputs"] == _P["universe_max_inputs"]
    assert p["target_wears"] == _P["target_wears"]


# --- Universumsgrenzen aus 3.4 (Entscheidung 1) ------------------------------------------------

def test_step13a_universe_too_large_by_outcomes_before_any_request(conn, schema, monkeypatch):
    """3.4: zu viele Outcomes -> Abbruch, bevor eine einzige Anfrage laeuft."""
    _patch_params(monkeypatch, universe_max_outcomes=2)
    _seed_known(conn)
    transport = _QueryTransport()
    budget = steam_client.RequestBudget(600)
    clients = _clients(conn, transport, budget)
    with pytest.raises(pipeline.UniverseTooLarge):
        pipeline.build_universe(schema, (COLLECTION,), clients, _request(), NOW)
    assert transport.count == 0
    assert budget.remaining == budget.limit


def test_step13a_universe_too_large_by_inputs_before_any_request(conn, schema, monkeypatch):
    """3.4: zu viele Input-Skins -> derselbe Abbruch, ebenfalls ohne Anfrage."""
    _patch_params(monkeypatch, universe_max_inputs=1)
    _seed_known(conn)
    transport = _QueryTransport()
    budget = steam_client.RequestBudget(600)
    clients = _clients(conn, transport, budget)
    with pytest.raises(pipeline.UniverseTooLarge):
        pipeline.build_universe(schema, (COLLECTION,), clients, _request(), NOW)
    assert transport.count == 0
    assert budget.remaining == budget.limit


def test_step13a_limits_of_params_are_large_enough_for_the_gate(conn, schema):
    """Gegenprobe: mit den echten Grenzen aus params.yaml laeuft das Gate-Szenario."""
    _seed_known(conn)
    transport = _QueryTransport()
    budget = steam_client.RequestBudget(600)
    clients = _clients(conn, transport, budget)
    build = pipeline.build_universe(schema, (COLLECTION,), clients, _request(), NOW)
    assert build.outcomes_in_universe == (M4A1S, SG553, BIZON)
    assert build.inputs_in_universe == (SAFARI, TEC9)


def test_step13a_unknown_collection_is_an_error(conn, schema):
    """Entscheidung 16: eine unbekannte Collection wird nicht stillschweigend ignoriert."""
    _seed_known(conn)
    transport = _QueryTransport()
    clients = _clients(conn, transport, steam_client.RequestBudget(600))
    with pytest.raises(ValueError):
        pipeline.build_universe(schema, ("collection-set-gibt-es-nicht",), clients,
                                _request(), NOW)
    assert transport.count == 0


def test_step13a_empty_collection_list_costs_no_request(conn, schema):
    """Entscheidung 16: ohne Collection gibt es kein Universum und keine Anfrage (3.4)."""
    _seed_known(conn)
    transport = _QueryTransport()
    budget = steam_client.RequestBudget(600)
    build = pipeline.build_universe(schema, (), _clients(conn, transport, budget),
                                    _request(), NOW)
    assert transport.count == 0
    assert budget.remaining == budget.limit
    assert build.outcomes_in_universe == ()
    assert build.inputs_in_universe == ()
    assert build.universe.skins == {}
    assert build.requests_used == 0


# --- Gate: der vorgerechnete Kandidat ----------------------------------------------------------

def test_step13a_gate_scan_finds_exactly_one_candidate(gate):
    """Nutzerfluss 2-4: der Scan liefert genau den Kandidaten der Handrechnung."""
    scan = gate[0]
    assert len(scan.result.candidates) == 1
    candidate = scan.result.candidates[0]
    assert candidate.collection == COLLECTION
    assert candidate.target_wear == "FN"
    assert candidate.target_skin_id == SG553
    assert candidate.way == "B1"
    assert candidate.status == search.STATUS_EXACT
    assert candidate.contract_type == search.CONTRACT_STANDARD
    assert candidate.paper_trading_only is False


def test_step13a_gate_inputs_are_the_ten_cheapest_resolved_listings(gate):
    """3.2 Weg B1: "die n guenstigsten aufgeloesten Listings"."""
    candidate = gate[0].result.candidates[0]
    assert tuple(i.listing_id for i in candidate.inputs) == EXPECTED_INPUT_LISTING_IDS
    assert tuple(i.price_cent for i in candidate.inputs) == EXPECTED_INPUT_PRICES
    assert {i.skin_id for i in candidate.inputs} == {SAFARI}
    assert {i.marketplace for i in candidate.inputs} == {search.MARKET_STEAM}
    assert sum(EXPECTED_INPUT_PRICES) == C_IN


def test_step13a_gate_valuation_matches_the_hand_computation(gate):
    """Handrechnung: C_in 11475, EV 39131/3, ROI 4706/34425, HitRate 2/3."""
    candidate = gate[0].result.candidates[0]
    assert candidate.valuation.c_in_cent == C_IN
    assert candidate.valuation.churn_cost_cent == 0
    assert candidate.valuation.c_total_cent == C_IN
    assert candidate.valuation.ev_exact == EV_EXACT
    assert candidate.valuation.ev_cent == EV_CENT
    assert candidate.valuation.roi == ROI
    assert candidate.valuation.hitrate == HITRATE
    assert candidate.avg_norm == AVG_NORM


def test_step13a_gate_outcome_table_is_the_full_milspec_tier(gate):
    """2.3/3.1: P(o) = 1/3 je Outcome; PP-Bizon ohne Preis traegt sell = 0 und L = 1."""
    candidate = gate[0].result.candidates[0]
    rows = {row.skin_id: row for row in candidate.outcomes}
    assert set(rows) == {M4A1S, SG553, BIZON}
    assert all(row.prob == Fraction(1, 3) for row in rows.values())
    assert sum((row.prob for row in rows.values()), Fraction(0)) == 1
    assert rows[M4A1S].sell_cent == SELL_M4A1S
    assert rows[SG553].sell_cent == SELL_SG553
    assert rows[BIZON].sell_cent == 0
    assert rows[BIZON].discount == 1
    assert rows[M4A1S].out_float == OUT_FLOAT_M4A1S
    assert rows[SG553].out_float == AVG_NORM
    assert all(row.wear == "FN" for row in rows.values())


def test_step13a_gate_request_count_matches_the_hand_count(gate):
    """3.4: 6 Preis- + 2 Listings- + 3 Order-/History-Anfragen = 11 (Entscheidung 11)."""
    scan, transport, _ = gate
    assert scan.build.requests_used == EXPECTED_REQUESTS
    assert transport.count == EXPECTED_REQUESTS
    assert scan.build.budget_exhausted is False


def test_step13a_gate_request_order_follows_the_plan(gate):
    """Entscheidung 2: erst Outcome-Preise, dann Listings, dann Orderbuch/Historie."""
    assert gate[1].requested() == [
        (steam_client.ACTION_PRICEHISTORY, M4A1S_FN),
        (steam_client.ACTION_ORDERBOOK, M4A1S_FN),
        (steam_client.ACTION_PRICEHISTORY, SG553_FN),
        (steam_client.ACTION_ORDERBOOK, SG553_FN),
        (steam_client.ACTION_PRICEHISTORY, BIZON_FN),
        (steam_client.ACTION_ORDERBOOK, BIZON_FN),
        (steam_client.ACTION_LISTINGS, GROUP_SAFARI),
        (steam_client.ACTION_LISTINGS, GROUP_TEC9),
        (steam_client.ACTION_ORDERBOOK, SAFARI_FN),
        (steam_client.ACTION_PRICEHISTORY, SAFARI_FN),
        (steam_client.ACTION_ORDERBOOK, TEC9_FN),
    ]


def test_step13a_gate_names_carry_neither_stattrak_nor_souvenir(gate):
    """Entscheidung 1: gescannt werden nur normale Items, obwohl die Skins Souvenir kennen."""
    for _, key in gate[1].requested():
        assert "StatTrak" not in key
        assert "Souvenir" not in key


def test_step13a_gate_universe_holds_only_the_requested_collection(gate):
    """3.4: "Was nicht im Universum ist, wird nicht gescannt" - hier genau eine Collection."""
    universe = gate[0].build.universe
    assert set(universe.collections) == {COLLECTION}
    assert set(universe.skins) == {SAFARI, TEC9, M4A1S, SG553, BIZON}
    assert universe.skins[SAFARI].min_float == "0.06"
    assert universe.skins[SAFARI].max_float == "0.8"
    assert gate[0].build.outcomes_in_universe == (M4A1S, SG553, BIZON)
    assert gate[0].build.inputs_in_universe == (SAFARI, TEC9)


def test_step13a_gate_prices_are_the_synthetic_histories(gate):
    """3.1: P25 und Volumen kommen aus `pricehistory`, die Buy Order aus dem Orderbuch."""
    prices = gate[0].build.universe.prices
    assert set(prices) == {(M4A1S, "FN"), (SG553, "FN"), (BIZON, "FN")}
    assert prices[(M4A1S, "FN")] == search.PriceInfo(P25_M4A1S, VOLUME_30D, 20000)
    assert prices[(SG553, "FN")] == search.PriceInfo(P25_SG553, VOLUME_30D, 16000)
    assert prices[(BIZON, "FN")] == search.PriceInfo(None, 0, None)


def test_step13a_gate_buy_order_carries_v_per_day(gate):
    """0.1 Bed. 3 A: `V_tag` = Verkaeufe/Tag zum Orderpreis, exakt als Bruch."""
    orders = gate[0].build.universe.buy_orders
    assert len(orders) == 1
    order = orders[0]
    assert order == search.BuyOrderInfo(SAFARI, ORDER_PRICE_SAFARI, V_PER_DAY_SAFARI)
    assert isinstance(order.v_per_day, Fraction)


def test_step13a_gate_skipped_names_are_visible(gate):
    """3.4: was ausfaellt, steht sichtbar im Ergebnis (Entscheidung 9)."""
    assert gate[0].build.skipped == (
        (BIZON_FN, pipeline.REASON_NO_PRICE),
        (TEC9_FN, pipeline.REASON_NO_LISTINGS),
        (TEC9_FN, pipeline.REASON_NO_ORDERBOOK),
    )


def test_step13a_gate_listings_are_persisted(gate):
    """1.3: jedes gesehene Listing steht in `listings` - Preis in Cent, Float als Text."""
    rows = db.list_listings(gate[2])
    assert len(rows) == LISTINGS_ON_PAGE
    assert {row.marketplace for row in rows} == {steam_listings.MARKET_STEAM}
    assert {row.skin_id for row in rows} == {SAFARI}
    assert {row.seen_at for row in rows} == {NOW.isoformat()}
    assert sorted(row.price for row in rows)[: len(EXPECTED_INPUT_PRICES)] == list(
        EXPECTED_INPUT_PRICES
    )
    assert all(isinstance(row.price, int) for row in rows)
    assert all(isinstance(row.float, str) for row in rows)
    assert len(db.candidate_listings(gate[2])) == LISTINGS_ON_PAGE


def test_step13a_gate_universe_listings_are_the_resolved_ones(gate):
    """1.3: nur aufgeloeste Listings kommen als `search.SteamListing` ins Universum."""
    listings = gate[0].build.universe.steam_listings
    assert len(listings) == LISTINGS_ON_PAGE
    assert {lst.skin_id for lst in listings} == {SAFARI}
    assert all(isinstance(lst.float_text, str) for lst in listings)
    assert all(isinstance(lst.price_cent, int) for lst in listings)
    by_id = {lst.listing_id: lst for lst in listings}
    assert by_id[EXPECTED_INPUT_LISTING_IDS[0]].price_cent == EXPECTED_INPUT_PRICES[0]
    assert by_id[EXPECTED_INPUT_LISTING_IDS[0]].float_text == "0.06519339233636856"


def test_step13a_gate_no_csfloat_listings(gate):
    """Entscheidung 13: es gibt keinen CSFloat-Client (v7.1 #22) - Weg B2 bleibt leer."""
    assert gate[0].build.universe.csfloat_listings == ()


def test_step13a_gate_exchange_rate_is_the_pessimistic_default(gate):
    """Entscheidung 14 / A6: ohne Messung `fx_r_initial` aus params.yaml, als Fraction."""
    r = gate[0].build.universe.r
    assert isinstance(r, Fraction)
    assert r == procurement.default_r()


def test_step13a_explicit_exchange_rate_wins(conn, schema):
    """`r` ist ein Argument (3.1: gemessener Kurs), kein im Modul gesetzter Wert."""
    _seed_known(conn)
    transport = _QueryTransport()
    clients = _clients(conn, transport, steam_client.RequestBudget(600))
    build = pipeline.build_universe(schema, (COLLECTION,), clients, _request(), NOW,
                                    r=Fraction(4, 5))
    assert build.universe.r == Fraction(4, 5)


# --- Float-Budget der Listings-Anfrage (3.3) ---------------------------------------------------

def test_step13a_float_max_is_the_maximum_over_priced_outcomes(gate):
    """3.3: `float_max` = groesstes Float-Budget der Outcomes mit `sell > 0`."""
    assert gate[1].float_max_of(GROUP_SAFARI) == [FLOAT_MAX_SAFARI]
    assert gate[1].float_max_of(GROUP_TEC9) == [FLOAT_MAX_TEC9]
    assert FLOAT_MAX_SAFARI == 0.14621
    assert FLOAT_MAX_SAFARI > FLOAT_MAX_SAFARI_WITHOUT_M4A1S


def test_step13a_float_max_ignores_outcomes_without_price(conn, schema):
    """Ein Outcome mit `sell = 0` zaehlt nicht (3.3): ohne M4A1-S-Preis wird der Filter enger."""
    transport = _QueryTransport(
        history={SG553_FN: HISTORY_BODIES[SG553_FN], SAFARI_FN: HISTORY_BODIES[SAFARI_FN]},
        orderbook={SG553_FN: ORDERBOOK_BODIES[SG553_FN],
                   SAFARI_FN: ORDERBOOK_BODIES[SAFARI_FN]},
    )
    _scan(conn, transport, schema)
    assert transport.float_max_of(GROUP_SAFARI) == [FLOAT_MAX_SAFARI_WITHOUT_M4A1S]


def test_step13a_without_any_priced_outcome_no_listing_is_requested(conn, schema):
    """Ohne Ziel-Outcome gibt es kein Float-Budget - und keine Listings-Anfrage (3.4)."""
    transport = _QueryTransport(history={}, orderbook={})
    scan = _scan(conn, transport, schema)
    assert not [pair for pair in transport.requested()
                if pair[0] == steam_client.ACTION_LISTINGS]
    assert scan.build.universe.steam_listings == ()
    assert scan.result.candidates == ()
    assert db.list_listings(conn) == []


# --- Ausfaelle einzelner Endpunkte (3.1, 1.3) --------------------------------------------------

def test_step13a_outcome_without_price_has_no_price_info_and_sells_for_zero(gate):
    """3.1/CLAUDE.md: fehlender Preis -> `PriceInfo(None, 0, None)`, `sell = 0`, nie geraten."""
    universe = gate[0].build.universe
    assert universe.prices[(BIZON, "FN")] == search.PriceInfo(None, 0, None)
    assert search.sell_for(universe, BIZON, "FN") == 0
    assert (BIZON_FN, pipeline.REASON_NO_PRICE) in gate[0].build.skipped


def test_step13a_input_without_listings_is_reported(gate):
    """Entscheidung 9: eine Antwort ohne ein einziges Listing steht sichtbar im Ergebnis."""
    assert (TEC9_FN, pipeline.REASON_NO_LISTINGS) in gate[0].build.skipped


def test_step13a_input_without_orderbook_has_no_buy_order(gate):
    """3.2 Weg A: ohne Orderpreis kein `BuyOrderInfo` (kein Schaetzen)."""
    assert [order.skin_id for order in gate[0].build.universe.buy_orders] == [SAFARI]
    assert (TEC9_FN, pipeline.REASON_NO_ORDERBOOK) in gate[0].build.skipped


def test_step13a_missing_orderbook_saves_the_pricehistory_request(gate):
    """Entscheidung 10: ohne Orderpreis waere `V_tag` nicht zu rechnen - keine Anfrage."""
    assert (steam_client.ACTION_PRICEHISTORY, TEC9_FN) not in gate[1].requested()


def test_step13a_input_without_listings_contributes_nothing(gate):
    """1.3: eine leere Antwort ist kein Fehler - sie liefert nur keine Kandidaten."""
    universe = gate[0].build.universe
    assert not [lst for lst in universe.steam_listings if lst.skin_id == TEC9]
    assert not [row for row in db.list_listings(gate[2]) if row.skin_id == TEC9]
    assert TEC9 in universe.skins


def test_step13a_input_with_orderbook_but_without_history_has_no_buy_order(conn, schema):
    """3.1/0.1: ohne Historie gibt es kein `V_tag` - dann lieber gar kein Weg A."""
    transport = _QueryTransport(
        history={M4A1S_FN: HISTORY_BODIES[M4A1S_FN], SG553_FN: HISTORY_BODIES[SG553_FN]}
    )
    scan = _scan(conn, transport, schema)
    assert scan.build.universe.buy_orders == ()
    assert (SAFARI_FN, pipeline.REASON_NO_HISTORY) in scan.build.skipped


def test_step13a_listing_without_float_is_stored_but_is_no_candidate(conn, schema):
    """1.3: "Kein Listing ohne `float` gilt als Input-Kandidat" - gesehen wird es trotzdem."""
    transport = _QueryTransport(
        listings={GROUP_SAFARI: _without_wear_property(LISTINGS_FN),
                  GROUP_TEC9: LISTINGS_EMPTY}
    )
    scan = _scan(conn, transport, schema)
    rows = db.list_listings(conn)
    assert len(rows) == LISTINGS_ON_PAGE
    unresolved = [row for row in rows if row.float is None]
    assert [row.listing_id for row in unresolved] == [EXPECTED_INPUT_LISTING_IDS[0]]
    assert unresolved[0].resolved_at is None
    assert len(db.candidate_listings(conn)) == LISTINGS_ON_PAGE - 1
    assert len(scan.build.universe.steam_listings) == LISTINGS_ON_PAGE - 1


def test_step13a_input_whose_listings_all_lack_a_float_is_reported(conn, schema):
    """Entscheidung 9: "ohne ein einziges verwertbares Listing" - auch bei voller Seite.

    1.3 ("Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2") und A8: kommt eine
    volle Seite ohne jeden Float zurueck, ist Weg B1 nicht beschaffbar. Das steht nach 3.4
    sichtbar im Ergebnis; gesehen wurden die Listings trotzdem und stehen in der DB.
    """
    data = json.loads(LISTINGS_FN, parse_float=str)
    for listing in data["data"]["listings"]:
        asset = listing["asset"]
        asset["asset_properties"] = [
            entry for entry in asset["asset_properties"]
            if entry["propertyid"] != WEAR_PROPERTY_ID
        ]
    transport = _QueryTransport(
        listings={GROUP_SAFARI: json.dumps(data), GROUP_TEC9: LISTINGS_EMPTY}
    )
    scan = _scan(conn, transport, schema)
    assert (SAFARI_FN, pipeline.REASON_NO_LISTINGS) in scan.build.skipped
    assert len(db.list_listings(conn)) == LISTINGS_ON_PAGE
    assert db.candidate_listings(conn) == []
    assert scan.build.universe.steam_listings == ()
    assert scan.result.candidates == ()


# --- Anfragebudget je Scan (3.4, Entscheidung 3) -----------------------------------------------

def test_step13a_exhausted_budget_returns_the_partial_universe(conn, schema):
    """3.4: ist das Budget leer, endet der Scan - ohne Absturz und ohne geratene Werte."""
    transport = _QueryTransport()
    scan = _scan(conn, transport, schema, budget_limit=4)
    assert scan.build.budget_exhausted is True
    assert scan.build.requests_used == 4
    assert transport.count == 4
    assert set(scan.build.universe.prices) == {(M4A1S, "FN"), (SG553, "FN")}
    assert scan.build.universe.steam_listings == ()
    assert scan.build.universe.buy_orders == ()
    assert scan.result.candidates == ()


def test_step13a_exhausted_budget_names_what_was_not_scanned(conn, schema):
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    scan = _scan(conn, _QueryTransport(), schema, budget_limit=4)
    skipped = dict(scan.build.skipped)
    assert len(scan.build.skipped) == len(skipped) == 3
    assert skipped[BIZON_FN] == pipeline.REASON_BUDGET
    assert skipped[SAFARI_FN] == pipeline.REASON_BUDGET
    assert skipped[TEC9_FN] == pipeline.REASON_BUDGET


def test_step13a_budget_is_shared_by_both_clients(conn, schema):
    """Entscheidung 3: ein Budget je Scan - Preis- und Listing-Anfragen zaehlen zusammen."""
    _seed_known(conn)
    budget = steam_client.RequestBudget(600)
    clients = _clients(conn, _QueryTransport(), budget)
    assert clients.budget is budget
    build = pipeline.build_universe(schema, (COLLECTION,), clients, _request(), NOW)
    assert budget.limit - budget.remaining == EXPECTED_REQUESTS
    assert build.requests_used == EXPECTED_REQUESTS


def test_step13a_group_lookup_costs_budget_too(conn, schema):
    """v7.1 #23/3.4: ist die Gruppen-ID unbekannt, kostet `QueryDescription` eine Anfrage."""
    transport = _QueryTransport()
    scan = _scan(conn, transport, schema, groups=(TEC9_FN,))
    assert (steam_listings.ACTION_DESCRIPTION, SAFARI_FN) in transport.requested()
    assert scan.build.requests_used == EXPECTED_REQUESTS + 1
    assert db.get_market_group(conn, SAFARI_FN) == (GROUP_SAFARI, BUCKET_SAFARI_FN)
    assert len(scan.result.candidates) == 1


# --- Cache ueber Scans hinweg (v7.1 #21) -------------------------------------------------------

def test_step13a_second_scan_within_ttl_makes_no_request(conn, schema):
    """v7.1 #21: der Cache liegt in der DB - ein zweiter Scan kostet dann kein Budget."""
    history = dict(HISTORY_BODIES)
    history[BIZON_FN] = HISTORY_BODIES[SG553_FN]
    history[TEC9_FN] = HISTORY_BODIES[SAFARI_FN]
    orderbook = dict(ORDERBOOK_BODIES)
    orderbook[BIZON_FN] = ORDERBOOK_BODIES[SG553_FN]
    orderbook[TEC9_FN] = ORDERBOOK_BODIES[SAFARI_FN]
    first = _scan(conn, _QueryTransport(history=history, orderbook=orderbook), schema)
    assert first.build.requests_used == EXPECTED_REQUESTS + 1   # Tec-9 hat jetzt eine Historie

    transport = _QueryTransport(history=history, orderbook=orderbook)
    second = _scan(conn, transport, schema)
    assert transport.count == 0
    assert second.build.requests_used == 0
    assert second.build.universe.prices == first.build.universe.prices
    assert len(db.list_listings(conn)) == LISTINGS_ON_PAGE


def test_step13a_failed_requests_are_not_cached(conn, schema):
    """Schritt 9, Festlegung 17: ein Fehlschlag wird nie gecacht - der naechste Scan probiert."""
    _scan(conn, _QueryTransport(), schema=schema)
    transport = _QueryTransport()
    second = _scan(conn, transport, schema)
    assert transport.requested() == [
        (steam_client.ACTION_PRICEHISTORY, BIZON_FN),
        (steam_client.ACTION_ORDERBOOK, BIZON_FN),
        (steam_client.ACTION_ORDERBOOK, TEC9_FN),
    ]
    assert second.build.requests_used == 3
    assert len(second.result.candidates) == 1


# --- Gold (2.1, 2.3 v7.1, Entscheidung 5) ------------------------------------------------------

@pytest.mark.parametrize(
    ("item", "wear_stage", "expected"),
    [
        (("Karambit", "Vanilla", False), None, "★ Karambit"),
        (("Karambit", "Fade", False), "FN", "★ Karambit | Fade (Factory New)"),
        (("Sport Gloves", "Vice", True), "FT",
         "★ Sport Gloves | Vice (Field-Tested)"),
        (("Karambit", "Fade", False), None, "★ Karambit | Fade"),
    ],
)
def test_step13a_gold_market_hash_name(item, wear_stage, expected):
    """Entscheidung 5: Vanilla ohne Finish und ohne Wear (2.3 v7.1), sonst mit beidem."""
    assert pipeline.gold_market_hash_name(item, wear_stage) == expected


def test_step13a_gold_item_is_the_probability_tuple():
    """2.1: der Gold-Pool besteht aus `(model, finish, is_glove)` (Schema-Festlegung 1)."""
    item: probability.GoldItem = ("Karambit", "Fade", False)
    assert pipeline.gold_market_hash_name(item, "FN").startswith("★ ")


def test_step13a_include_gold_false_makes_no_gold_request(gate):
    """Entscheidung 5: ohne `include_gold` wird kein Gold-Preis geholt (Budget, 3.4)."""
    assert all("★" not in key for _, key in gate[1].requested())
    assert gate[0].build.universe.gold_prices == {}


def test_step13a_gold_outcomes_come_from_the_schema(gate, schema):
    """Entscheidung 5: die Stammdaten des Gold-Pools kosten keine Anfrage (1.1)."""
    assert gate[0].build.universe.gold_outcomes == schema_pkg.to_search_gold_outcomes(schema)


# --- Ziel-Wears und Typen ----------------------------------------------------------------------

def test_step13a_target_wears_default_to_params(conn, schema):
    """Entscheidung 15: ohne Angabe gelten die Ziel-Wears aus params.yaml (3.3)."""
    transport = _QueryTransport()
    _scan(conn, transport, schema, request=_request(target_wears=None))
    names = {key for action, key in transport.requested()
             if action != steam_client.ACTION_LISTINGS}
    assert M4A1S_FN in names
    assert "M4A1-S | VariCamo (Minimal Wear)" in names
    assert SAFARI_MW in names


def test_step13a_money_is_int_and_floats_stay_text(gate):
    """CLAUDE.md: Betraege sind Cent als `int`, Floats bleiben Originaltext als `str`."""
    universe = gate[0].build.universe
    for info in universe.prices.values():
        assert info.p25_cent is None or isinstance(info.p25_cent, int)
        assert isinstance(info.volume_30d, int)
        assert info.highest_buy_order_cent is None or isinstance(
            info.highest_buy_order_cent, int
        )
    for lst in universe.steam_listings:
        assert isinstance(lst.price_cent, int) and not isinstance(lst.price_cent, bool)
        assert isinstance(lst.float_text, str)
    for skin in universe.skins.values():
        assert isinstance(skin.min_float, str) and isinstance(skin.max_float, str)


def test_step13a_probabilities_and_rates_are_fractions(gate):
    """CLAUDE.md: Wahrscheinlichkeiten und Quoten sind `Fraction`, nie `float`."""
    candidate = gate[0].result.candidates[0]
    assert all(isinstance(row.prob, Fraction) for row in candidate.outcomes)
    assert all(isinstance(row.discount, Fraction) for row in candidate.outcomes)
    assert isinstance(candidate.valuation.roi, Fraction)
    assert isinstance(candidate.valuation.hitrate, Fraction)
    assert isinstance(gate[0].build.universe.r, Fraction)


def test_step13a_scan_result_carries_build_and_search_result(gate):
    """Entscheidung 6: `run_scan` gibt beides zurueck - Universum und Suchergebnis."""
    scan = gate[0]
    assert isinstance(scan.build, pipeline.BuildResult)
    assert isinstance(scan.result, search.SearchResult)
    assert isinstance(scan.build.skipped, tuple)
    assert isinstance(scan.build.outcomes_in_universe, tuple)
    assert isinstance(scan.build.inputs_in_universe, tuple)
    assert isinstance(scan.build.requests_used, int)
    assert isinstance(scan.build.budget_exhausted, bool)
