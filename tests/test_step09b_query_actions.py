"""Schritt 9b - Gate-Test Steam-Query-Actions (PLAN.md 3.1, 3.4, 0.1 Bed. 3, v7.1 #23).

Plan-Wortlaut, der hier geprueft wird (Aenderungsprotokoll v7 -> v7.1, Eintrag 23):

    "3.1/1.3/3.4: Steam-Beta-Market Query-Actions als Primaerweg:
    `GET https://steamcommunity.com/market/actions?q=<Aktion>&qp=<JSON-Array der Argumente>`
    bzw. `/market/orderbook?q=Load&qp=[appid, market_hash_name]`, Header
    `x-valve-request-type: queryAction`, Antwort `{"data": ...}`; ohne Login, ohne
    `item_nameid`. Aktionen: `QueryListingsForItem` (qp = `[{appid, strItemName, filters,
    accessoryFilters, propertyFilters, start}]`; `propertyFilters` = `AssetPropertyFilter
    {property_id, float_min, float_max, int_min, int_max}`, Wear-Property-ID aus dem
    `AssetPropertySchema`; serverseitiger Float-Bereichsfilter fuer Weg B1),
    `QueryPriceHistory` (qp = `[appid, market_hash_name]` -> `prices[{time, price_median
    (float-Text), purchases}]`, kein Session-Cookie), `orderbook/Load` (qp = `[appid,
    market_hash_name]` -> `amtMaxBuyOrder`, `amtMinSellOrder`, `cBuyOrders`, `cSellOrders`,
    `rgCompact*`). Die Alt-Endpunkte (`priceoverview`, `pricehistory` mit Cookie,
    `itemordershistogram` mit `item_nameid`, Listing-Seite als HTML) bleiben Fallback; #20
    gilt nur fuer den Alt-Endpunkt. Jede Query-Action zaehlt als eine Steam-Anfrage (3.4),
    Cache-TTL je Aktion nach `price_cache_ttl_min` (`listings`, `pricehistory`,
    `orderhistogram`). Facetten-Filter (`filters`) sind ungeklaert und werden nicht
    verwendet."

3.1 bleibt unveraendert die Rechenvorschrift:

        P25 = volumengewichtetes 25. Perzentil der Stundenmediane von o in Wear w, 30 d
        sell(o) = net(P25)
        sell(o) = 0, wenn Volumen_30d < N_sales_min oder P25 > steam_max_price
        Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)

3.4: "Steam: `steam_rate_limit_per_min` (Default 20). ... Bei `scan_interval_min = 30` stehen
je Scan 600 Steam-Anfragen ... zur Verfuegung." - eine Query-Action ist eine solche Anfrage.

0.1 Bed. 3 A: "`V_tag` = Verkaeufe pro Tag zu Kaeuferpreis <= Orderpreis aus `pricehistory`
(30-Tage-Mittel)".

Gate aus docs/TASKS.md Zeile 9b: "Query-Action-Helfer (URL, Header, Budget, Cache);
`QueryPriceHistory` und `orderbook/Load` gegen reale Fixtures `steam_actions_*`;
Alt-Endpunkte als Fallback; `price_info` ohne Cookie und ohne `item_nameid`."
`QueryListingsForItem` gehoert zu Schritt 10b; hier wird davon nur der gemeinsame
URL-Helfer geprueft, kein Listing geparst.

Kein Netzwerk (CLAUDE.md): Query-Transport und Alt-Transport werden injiziert; alle
Antworttexte kommen aus `tests/fixtures/`. `urllib_query_transport` wird nur auf den Header
(mit gefaelschtem `urlopen`, ohne Socket) und einmal unter der Socket-Sperre aus
`tests/conftest.py` geprueft.

Geld ist Cent als `int`, `V_tag` ist `Fraction` (CLAUDE.md). App-Zahlen (appid, Waehrung,
Fenster, TTLs, Rate Limit, Scan-Intervall, Wear-Grenze) kommen aus `params.load()`; die
Sollwerte unten sind aus den Fixtures ausgerechnet und im Kopf der jeweiligen Testgruppe
hergeleitet.

Erweiterung der oeffentlichen API von `src/tradeup/steam_client.py` (Vorschlag des
Teamleiters, hier festgeschrieben):

    QUERY_ACTION_HEADER = "x-valve-request-type"
    QUERY_ACTION_VALUE = "queryAction"
    ACTION_PRICEHISTORY = "QueryPriceHistory"
    ACTION_ORDERBOOK = "Load"
    ACTION_LISTINGS = "QueryListingsForItem"
    ACTIONS_PATH = "/market/actions"           # Modulkonstante, hier ueber die URL geprueft
    ORDERBOOK_PATH = "/market/orderbook"       # dito

    query_action_url(path: str, action: str, args: Sequence[Any]) -> str
    parse_query_response(body: str) -> Any
    parse_pricehistory_action(body: str) -> tuple[HistoryPoint, ...] | None
    parse_orderbook_action(body: str) -> OrderBook | None

    SteamClient(conn, transport, now, budget, session_cookie=None, query_transport=None)
        .pricehistory(name)     # Primaerweg QueryPriceHistory, Fallback Alt-Endpunkt
        .orderhistogram(name)   # Primaerweg orderbook/Load, Fallback Alt-Endpunkt
        .price_info(name)       # unveraendert in der Signatur
    urllib_query_transport() -> Callable[[str], str]

Entscheidungen des Teamleiters (verbindlich fuer Schritt 9b), Nummerierung setzt die
Festlegungen aus Schritt 9 fort:

22. Der Query-Transport ist ein eigener injizierter `Callable[[str], str]`, weil die
    Query-Actions den Header `x-valve-request-type: queryAction` brauchen, die
    Transport-Signatur aber URL -> Antworttext bleibt. `query_transport=None` heisst: keine
    Query-Actions verfuegbar - der Client verhaelt sich exakt wie in Schritt 9.
23. `query_action_url` baut `?q=<Aktion>&qp=<json.dumps(args, separators=(",",":"))>`, beide
    Werte prozentkodiert (`urllib.parse.urlencode`, `quote_via=quote` wie in Schritt 9). Die
    Argumente sind Daten des Aufrufers; die `appid` holt der Client aus params.
24. Fremdwaehrung ist ein Fehler, keine leere Antwort: `ecurrency`/`eCurrency` ungleich
    `steam_currency_id` -> `ValueError` in der Parse-Funktion (im Client wird daraus `None`
    plus Grund, kein Cache-Eintrag). Eine Antwort in fremder Waehrung stillschweigend als
    "keine Daten" zu lesen waere die unklarere Lesart; ein Preis in fremder Waehrung darf nie
    in eine Cent-Rechnung geraten.
25. `unavailable` bekommt nur dann einen Eintrag, wenn der Endpunkt am Ende gar nichts
    geliefert hat. Faellt der Primaerweg aus und der Fallback liefert, steht kein Grund im
    Wegwerf-Register - der Skin bleibt im Universum, denn es liegen Daten vor. Sind beide
    Wege gescheitert, gilt Festlegung 18 unveraendert: der Grund des letzten Versuchs (also
    des Fallbacks) gewinnt.
26. Der Cache-Schluessel bleibt `(Endpunkt, Market-Hash-Name)` (Festlegung 8), auch wenn der
    Antworttext je nach Weg ein anderes Format hat. Ein Eintrag des einen Wegs darf nie zu
    falschen Zahlen des anderen Wegs fuehren; die beiden Formate sind eindeutig
    unterscheidbar (`{"data":{"prices":[{...}]}}` gegen `{"success":1,"prices":[[...]]}`),
    hier wird nur das Ergebnis geprueft, nicht der Weg dorthin (offene Frage 1 im Bericht).

Befunde aus den realen Fixtures (2026-09-07), die dieser Test festschreibt:

A. Stundenversatz zwischen den beiden Preisquellen: der Alt-Endpunkt schreibt den Zeitpunkt
   als Text ("Sep 06 2026 16: +0"), die Query-Action als Unix-Sekunde. Fuer 5372 gemeinsame
   Punkte gilt exakt `Text-Zeit = Unix-Zeit + 1 h` (der erste Punkt: Text
   "Nov 28 2013 01: +0", Unix 1385596800 = 2013-11-28 00:00 UTC). Der Versatz ist
   systematisch (kein Ausreisser) und wird hier nur dokumentiert, nicht korrigiert: jede
   Quelle wird mit ihrer eigenen Zeitachse gerechnet.
B. Genauigkeit: der Alt-Endpunkt liefert den Median auf drei Nachkommastellen gerundet
   ("0.99"), die Query-Action den vollen float-Text ("0.9897295236587524"). Nach der
   Abrundung auf Cent (Festlegung 3) sind 5125 der 5372 gemeinsamen Punkte gleich, 247
   unterscheiden sich um genau 1 ct, und zwar immer `alt = Aktion + 1`. Die Query-Action ist
   damit nie die optimistischere Quelle - sie passt zu CLAUDE.md "pessimistisch".
C. Stueckzahlen: 5371 der 5372 gemeinsamen Punkte sind identisch. Der eine Unterschied liegt
   am Uebergang von Tages- auf Stundenaufloesung (Alt-Text "Aug 06 2026 01: +0" 522 gegen
   Aktion 2026-08-06 00:00 UTC 911); die beiden Abrufe liegen Stunden auseinander, der
   Tagespunkt wuchs dazwischen. Deshalb vergleicht dieser Test Stueckzahlen nur als Menge
   von Abweichungen, nicht punktweise.
D. `rgCompactBuyOrders`/`rgCompactSellOrders` sind flache Listen aus Paaren
   `[preis_cent, menge, preis_cent, menge, ...]`, Preise als Cent-Integer, Kaufseite absteigend,
   Verkaufsseite aufsteigend. Die Mengen sind **je Preisstufe** (nicht kumuliert): ihre Summe
   ist exakt `cBuyOrders` = 268447 bzw. `cSellOrders` = 17497. Der Alt-Endpunkt liefert im
   `buy_order_graph` dieselben Preise, aber kumulierte Mengen (12103, 92819, 166526, ...);
   die Kumulierung der Aktionsmengen trifft ihn bis auf einen Marktdrift von 1 Stueck. Nach
   3.1 geht in eine Geldentscheidung nur `amtMaxBuyOrder` ein, die Tiefe wird mitgefuehrt.
E. Spitzen der Orderbuecher: `amtMaxBuyOrder` 7 ct deckt sich mit `highest_buy_order` "7" des
   Alt-Endpunkts. Die Verkaufsseite driftet (Aktion 8 ct gegen alt 9 ct) - die beiden Abrufe
   sind Minuten auseinander; nur die Kaufseite wird deshalb gegeneinander gepinnt.
"""
import datetime
import inspect
import json
import urllib.request
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import db, params, search, steam_client, valuation

UTC = datetime.UTC
FIXTURES = Path(__file__).parent / "fixtures"

_P = params.load()
APPID = int(_P["steam_appid"])
CURRENCY_ID = int(_P["steam_currency_id"])
WINDOW_DAYS = int(_P["pricehistory_window_days"])
TTL_MIN = dict(_P["price_cache_ttl_min"])
N_SALES_MIN = int(_P["n_sales_min"])
BUDGET_LIMIT = int(_P["steam_rate_limit_per_min"]) * int(_P["scan_interval_min"])
FN_MAX_FLOAT = _P["wear_bounds"]["FN"][1]

NAME_FT = "AK-47 | Safari Mesh (Field-Tested)"
NAME_VANILLA = "★ Bayonet"
ITEM_NAMEID = 2384364          # reale Id des Nutzers (v7.1 #20, tests/fixtures/README.md)
GROUP_NAME = "G180720483004"   # Gruppen-Name der Beta-Market-Seite (Schritt 10b)

# Zeitpunkt des Scans in allen Fixture-Rechnungen dieses Schritts: 2026-09-07 02:00 UTC,
# rund eine halbe Stunde nach dem Abruf der Fixtures (2026-09-07 01:29 UTC).
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

# --- Sollwerte aus steam_actions_pricehistory_ak47_safari_mesh_ft.json --------------------------
# Fenster: at > NOW - 30 d = 2026-08-08 02:00 UTC (Festlegung 11, unten exklusiv).
#   715 Punkte im Fenster, Volumensumme 23124
#   Volumen je Cent-Preis: 6 -> 29, 7 -> 5498, 8 -> 16243, 9 -> 1227, 10 -> 6, 11 -> 67,
#                          12 -> 16, 13 -> 15, 14 -> 23
#   P25-Schwelle = 0.25 x 23124 = 5781; kumuliert bei 6 ct: 29, bei 7 ct: 5527 < 5781,
#   bei 8 ct: 21770 >= 5781  ->  P25 = 8 ct
#   V_tag zu Orderpreis 8 ct = (29 + 5498 + 16243) / 30 = 21770/30 = 2177/3
ACTION_POINT_COUNT = 5378
ACTION_FIRST_AT = datetime.datetime(2013, 11, 28, 0, tzinfo=UTC)   # Unix 1385596800
ACTION_FIRST_CENT = 291                                            # "2.9167721271514893"
ACTION_FIRST_VOLUME = 30
ACTION_LAST_AT = datetime.datetime(2026, 9, 6, 21, tzinfo=UTC)     # Unix 1788728400
ACTION_LAST_CENT = 8                                               # "0.08800990879535675"
ACTION_LAST_VOLUME = 30
ACTION_WINDOW_POINT_COUNT = 715
ACTION_VOLUME_30D = 23124
ACTION_P25 = 8
ACTION_VOLUME_AT_OR_BELOW_P25 = 21770
ACTION_V_PER_DAY_AT_P25 = Fraction(ACTION_VOLUME_AT_OR_BELOW_P25, WINDOW_DAYS)
# Punkt genau auf now - 30 d, faellt nach Festlegung 11 aus dem Fenster:
BOUNDARY_AT = datetime.datetime(2026, 8, 8, 2, tzinfo=UTC)
BOUNDARY_VOLUME = 10

# Vergleich mit dem Alt-Endpunkt (Befunde A bis C im Kopf):
LEGACY_OFFSET = datetime.timedelta(hours=1)
SHARED_POINT_COUNT = 5372
CENT_EQUAL_COUNT = 5125
CENT_OFF_BY_ONE_COUNT = 247
VOLUME_MISMATCH_AT = datetime.datetime(2026, 8, 6, 1, tzinfo=UTC)   # Alt-Zeitachse
VOLUME_MISMATCH_LEGACY = 522
VOLUME_MISMATCH_ACTION = 911

# --- Sollwerte aus steam_actions_orderbook_ak47_safari_mesh_ft.json -----------------------------
ACTION_HIGHEST_BUY = 7
ACTION_LOWEST_SELL = 8
ACTION_BUY_LEVELS = ((7, 12103), (6, 80716), (5, 73706), (4, 30597), (3, 71325))
ACTION_BUY_TOTAL = 268447          # == cBuyOrders
ACTION_SELL_LEVEL_COUNT = 809
ACTION_FIRST_SELL_LEVEL = (8, 8)
ACTION_LAST_SELL_LEVEL = (169742, 1)
ACTION_SELL_TOTAL = 17497          # == cSellOrders
LEGACY_HIGHEST_BUY = 7
LEGACY_LOWEST_SELL = 9
LEGACY_BUY_CUMULATED = ((7, 12103), (6, 92819), (5, 166526), (4, 197123), (3, 268448))

# --- Erwartete URLs (Befund: `qp` ist kompaktes JSON, beides prozentkodiert) --------------------
EXPECTED_PRICEHISTORY_URL = (
    "https://steamcommunity.com/market/actions?q=QueryPriceHistory"
    f"&qp=%5B{APPID}%2C%22AK-47%20%7C%20Safari%20Mesh%20%28Field-Tested%29%22%5D"
)
EXPECTED_ORDERBOOK_URL = (
    "https://steamcommunity.com/market/orderbook?q=Load"
    f"&qp=%5B{APPID}%2C%22AK-47%20%7C%20Safari%20Mesh%20%28Field-Tested%29%22%5D"
)
# Argumente, mit denen der Nutzer die Listings-Fixture geholt hat (tests/fixtures/README.md);
# `float_max` ist die FN-Obergrenze aus params.yaml, `property_id` 2 kommt aus dem
# AssetPropertySchema der Seite (Schritt 10b, hier nur URL-Bau).
LISTINGS_PROPERTY_ID = 2
LISTINGS_ARGS = [
    {
        "appid": APPID,
        "strItemName": GROUP_NAME,
        "filters": {},
        "accessoryFilters": {},
        "propertyFilters": {
            str(LISTINGS_PROPERTY_ID): {
                "property_id": LISTINGS_PROPERTY_ID,
                "float_min": 0,
                "float_max": FN_MAX_FLOAT,
            }
        },
        "start": 0,
    }
]


# --- Fixture-Zugriff ---------------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


ACTION_PRICEHISTORY_BODY = _fixture("steam_actions_pricehistory_ak47_safari_mesh_ft.json")
ACTION_ORDERBOOK_BODY = _fixture("steam_actions_orderbook_ak47_safari_mesh_ft.json")
LEGACY_PRICEHISTORY_BODY = _fixture("steam_pricehistory_ak47_safari_mesh_ft.json")
LEGACY_ORDERHISTOGRAM_BODY = _fixture("steam_orderhistogram_ak47_safari_mesh_ft.json")
NOT_FOUND_BODY = _fixture("steam_priceoverview_notfound.synthetic.json")

# Dieselben Antworten in fremder Waehrung (Entscheidung 24): nur die Waehrungs-Id getauscht.
FOREIGN_CURRENCY_ID = CURRENCY_ID + 1
FOREIGN_PRICEHISTORY_BODY = ACTION_PRICEHISTORY_BODY.replace(
    f'"ecurrency":{CURRENCY_ID}', f'"ecurrency":{FOREIGN_CURRENCY_ID}'
)
FOREIGN_ORDERBOOK_BODY = ACTION_ORDERBOOK_BODY.replace(
    f'"eCurrency":{CURRENCY_ID}', f'"eCurrency":{FOREIGN_CURRENCY_ID}'
)


def _action_points():
    return steam_client.parse_pricehistory_action(ACTION_PRICEHISTORY_BODY)


def _legacy_points():
    return steam_client.parse_pricehistory(LEGACY_PRICEHISTORY_BODY)


# --- Testdoubles -------------------------------------------------------------------------------

class _Clock:
    """Injizierte Uhr (Festlegung 4): aufrufbar, vorstellbar."""

    def __init__(self, value=NOW):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, **kwargs):
        self.value = self.value + datetime.timedelta(**kwargs)


class _QueryTransport:
    """Fake des Query-Transports: Antworttext je Aktion (`q=`), mit Zaehler."""

    def __init__(self, bodies=None, default=None):
        self.bodies = dict(bodies or {})
        self.default = default
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        action = parse_qs(urlsplit(url).query)["q"][0]
        body = self.bodies.get(action, self.default)
        if body is None:
            raise AssertionError(f"Query-Fake hat keine Antwort fuer {url}")
        if isinstance(body, BaseException):
            raise body
        return body


class _Transport:
    """Fake des Alt-Transports (Muster aus test_step09_steam_client.py), mit Zaehler."""

    def __init__(self, bodies=None, default=None):
        self.bodies = dict(bodies or {})
        self.default = default
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        body = self.bodies.get(_endpoint_of(url), self.default)
        if body is None:
            raise AssertionError(f"Transport-Fake hat keine Antwort fuer {url}")
        if isinstance(body, BaseException):
            raise body
        return body


def _endpoint_of(url):
    if "itemordershistogram" in url:
        return steam_client.ENDPOINT_ORDERHISTOGRAM
    if "pricehistory" in url:
        return steam_client.ENDPOINT_PRICEHISTORY
    if "priceoverview" in url:
        return steam_client.ENDPOINT_PRICEOVERVIEW
    raise AssertionError(f"unbekannter Endpunkt in URL: {url}")


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step09_steam_client.py)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(steam_client, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


@pytest.fixture
def conn():
    return db.connect()


@pytest.fixture
def clock():
    return _Clock()


def _client(
    conn,
    clock,
    *,
    transport=None,
    query_transport=None,
    budget=None,
    session_cookie=None,
):
    """Client mit beiden Wegen; ohne `query_transport` ist es der Client aus Schritt 9."""
    return steam_client.SteamClient(
        conn,
        transport if transport is not None else _Transport(),
        clock,
        budget if budget is not None else steam_client.RequestBudget.from_params(),
        session_cookie=session_cookie,
        query_transport=query_transport,
    )


def _query_client(conn, clock, budget=None):
    """Reiner Primaerweg: beide Fixtures ueber den Query-Transport, kein Cookie, keine Id."""
    query = _QueryTransport(
        {
            steam_client.ACTION_PRICEHISTORY: ACTION_PRICEHISTORY_BODY,
            steam_client.ACTION_ORDERBOOK: ACTION_ORDERBOOK_BODY,
        }
    )
    transport = _Transport()
    return _client(
        conn, clock, transport=transport, query_transport=query, budget=budget
    ), query, transport


def _qp(url):
    """Die Argumente einer Query-Action-URL zurueckdecodieren."""
    return json.loads(parse_qs(urlsplit(url).query)["qp"][0])


def _action_of(url):
    return parse_qs(urlsplit(url).query)["q"][0]


# --- Protokoll: Konstanten und URL-Bau (v7.1 #23, Entscheidung 23) -----------------------------

def test_step09b_module_exposes_the_query_action_api():
    """Die Erweiterung aus #23 ist vollstaendig oeffentlich (Namen wie oben festgeschrieben)."""
    for name in (
        "QUERY_ACTION_HEADER",
        "QUERY_ACTION_VALUE",
        "ACTION_PRICEHISTORY",
        "ACTION_ORDERBOOK",
        "ACTION_LISTINGS",
    ):
        assert isinstance(getattr(steam_client, name), str)
    for name in (
        "query_action_url",
        "parse_query_response",
        "parse_pricehistory_action",
        "parse_orderbook_action",
        "urllib_query_transport",
    ):
        assert callable(getattr(steam_client, name))


def test_step09b_query_action_header_and_action_names_are_from_the_plan():
    """#23 nennt Header und Aktionsnamen woertlich; sie sind Protokoll, keine Stellschraube."""
    assert steam_client.QUERY_ACTION_HEADER == "x-valve-request-type"
    assert steam_client.QUERY_ACTION_VALUE == "queryAction"
    assert steam_client.ACTION_PRICEHISTORY == "QueryPriceHistory"
    assert steam_client.ACTION_ORDERBOOK == "Load"
    assert steam_client.ACTION_LISTINGS == "QueryListingsForItem"


def test_step09b_gate_query_action_url_for_pricehistory_is_exact():
    """`/market/actions?q=QueryPriceHistory&qp=[appid,name]`, kompaktes JSON, prozentkodiert."""
    url = steam_client.query_action_url(
        steam_client.ACTIONS_PATH, steam_client.ACTION_PRICEHISTORY, [APPID, NAME_FT]
    )
    assert url == EXPECTED_PRICEHISTORY_URL
    assert _action_of(url) == steam_client.ACTION_PRICEHISTORY
    assert _qp(url) == [APPID, NAME_FT]


def test_step09b_gate_query_action_url_for_orderbook_is_exact():
    """`/market/orderbook?q=Load&qp=[appid,name]` - eigener Pfad, gleiche Argumentform."""
    url = steam_client.query_action_url(
        steam_client.ORDERBOOK_PATH, steam_client.ACTION_ORDERBOOK, [APPID, NAME_FT]
    )
    assert url == EXPECTED_ORDERBOOK_URL
    assert _qp(url) == [APPID, NAME_FT]


def test_step09b_query_action_url_for_listings_carries_the_float_filter():
    """Schritt 10b, hier nur der URL-Bau: `propertyFilters` ueberlebt die Kodierung exakt."""
    url = steam_client.query_action_url(
        steam_client.ACTIONS_PATH, steam_client.ACTION_LISTINGS, LISTINGS_ARGS
    )
    assert url.startswith("https://steamcommunity.com/market/actions?q=QueryListingsForItem&qp=")
    assert _qp(url) == LISTINGS_ARGS
    assert _qp(url)[0]["propertyFilters"][str(LISTINGS_PROPERTY_ID)]["float_max"] == FN_MAX_FLOAT
    for raw in (" ", '"', "{", "}", "[", "]", ","):
        assert raw not in url.split("qp=", 1)[1]


def test_step09b_query_action_url_quotes_non_ascii_names():
    """Vanilla-Messer (2.3 v7.1): das Sternchen steht nie roh in der URL."""
    url = steam_client.query_action_url(
        steam_client.ACTIONS_PATH, steam_client.ACTION_PRICEHISTORY, [APPID, NAME_VANILLA]
    )
    assert "★" not in url
    assert _qp(url) == [APPID, NAME_VANILLA]


def test_step09b_query_action_url_paths_are_the_plan_paths():
    assert steam_client.ACTIONS_PATH == "/market/actions"
    assert steam_client.ORDERBOOK_PATH == "/market/orderbook"


# --- parse_query_response (Antwort `{"data": ...}`) --------------------------------------------

def test_step09b_parse_query_response_unwraps_data():
    """#23: die Nutzlast steht unter `data`."""
    data = steam_client.parse_query_response(ACTION_PRICEHISTORY_BODY)
    assert set(data) == {"ecurrency", "prices"}
    assert len(data["prices"]) == ACTION_POINT_COUNT


def test_step09b_parse_query_response_keeps_floats_as_text():
    """CLAUDE.md: `price_median` ist eine JSON-Zahl und darf nie ueber float laufen."""
    assert '"price_median":2.9167721271514893' in ACTION_PRICEHISTORY_BODY   # roh eine Zahl
    first = steam_client.parse_query_response(ACTION_PRICEHISTORY_BODY)["prices"][0]
    assert first["price_median"] == "2.9167721271514893"
    assert isinstance(first["price_median"], str)
    assert isinstance(first["time"], int) and isinstance(first["purchases"], int)


@pytest.mark.parametrize("body", ["", "{", "[]", "null", '{"prices":[]}', '{"success":true}'])
def test_step09b_parse_query_response_rejects_bodies_without_data(body):
    """Ohne `data` ist es keine Query-Action-Antwort: Fehler statt geratener Nutzlast."""
    with pytest.raises(ValueError):
        steam_client.parse_query_response(body)


# --- QueryPriceHistory gegen die reale Fixture -------------------------------------------------

def test_step09b_gate_parse_pricehistory_action_real_fixture_shape():
    """5378 Punkte; erster und letzter exakt wie in der Fixture, Mediane abgerundet."""
    points = _action_points()
    assert len(points) == ACTION_POINT_COUNT
    first, last = points[0], points[-1]
    assert first.at == ACTION_FIRST_AT
    assert (first.median_cent, first.volume) == (ACTION_FIRST_CENT, ACTION_FIRST_VOLUME)
    assert last.at == ACTION_LAST_AT
    assert (last.median_cent, last.volume) == (ACTION_LAST_CENT, ACTION_LAST_VOLUME)


def test_step09b_pricehistory_action_points_are_ints_and_aware():
    """Geld ist `int` (Cent), Zeit ist zeitzonenbewusst (CLAUDE.md, Festlegung 14)."""
    points = _action_points()
    assert all(isinstance(p, steam_client.HistoryPoint) for p in points[:5])
    for point in (points[0], points[len(points) // 2], points[-1]):
        assert isinstance(point.median_cent, int) and not isinstance(point.median_cent, bool)
        assert isinstance(point.volume, int) and not isinstance(point.volume, bool)
        assert point.at.tzinfo is not None and point.at.utcoffset() == datetime.timedelta(0)


def test_step09b_pricehistory_action_is_sorted_in_time():
    points = _action_points()
    assert list(points) == sorted(points, key=lambda p: p.at)


def test_step09b_pricehistory_action_floors_tenth_cents():
    """Festlegung 3: 0.08800990879535675 -> 8 ct; abrunden ist die pessimistische Lesart."""
    body = json.dumps({"data": {"ecurrency": CURRENCY_ID, "prices": [
        {"time": 1385596800, "price_median": 0.086, "purchases": 3},
        {"time": 1385683200, "price_median": 0.089, "purchases": 4},
    ]}})
    points = steam_client.parse_pricehistory_action(body)
    assert [p.median_cent for p in points] == [8, 8]
    assert [p.volume for p in points] == [3, 4]


def test_step09b_parse_pricehistory_action_rejects_foreign_currency():
    """Entscheidung 24: fremde Waehrung ist ein Fehler, keine leere Historie."""
    with pytest.raises(ValueError):
        steam_client.parse_pricehistory_action(FOREIGN_PRICEHISTORY_BODY)


def test_step09b_parse_pricehistory_action_without_prices_is_none():
    """Antwort ohne `prices`: keine Historie (der Aufrufer faellt auf die Buy Order zurueck)."""
    body = json.dumps({"data": {"ecurrency": CURRENCY_ID}})
    assert steam_client.parse_pricehistory_action(body) is None


def test_step09b_parse_pricehistory_action_rejects_the_legacy_body():
    """Die Formate werden nicht verwechselt: der Alt-Koerper hat kein `data`."""
    with pytest.raises(ValueError):
        steam_client.parse_pricehistory_action(LEGACY_PRICEHISTORY_BODY)


# --- Fenster, Volumen, P25, V_tag auf der Aktionsreihe (3.1, 0.1 Bed. 3) -----------------------

def test_step09b_gate_history_window_of_the_action_fixture():
    """Festlegung 11: 715 Punkte im Fenster; der Punkt genau auf der Grenze faellt heraus."""
    points = _action_points()
    window = steam_client.history_window(points, NOW)
    assert len(window) == ACTION_WINDOW_POINT_COUNT
    assert all(p.at > NOW - datetime.timedelta(days=WINDOW_DAYS) for p in window)
    assert BOUNDARY_AT not in [p.at for p in window]
    boundary = [p for p in points if p.at == BOUNDARY_AT]
    assert len(boundary) == 1 and boundary[0].volume == BOUNDARY_VOLUME


def test_step09b_gate_volume_30d_of_the_action_fixture():
    """Summe der Stueckzahlen im 30-Tage-Fenster = 23124 (>= n_sales_min)."""
    volume = steam_client.volume_30d(_action_points(), NOW)
    assert volume == ACTION_VOLUME_30D
    assert volume >= N_SALES_MIN
    assert isinstance(volume, int) and not isinstance(volume, bool)


def test_step09b_gate_p25_30d_of_the_action_fixture_matches_valuation():
    """3.1: P25 ist volumengewichtet und identisch mit `valuation.p25_volume_weighted`."""
    points = _action_points()
    window = steam_client.history_window(points, NOW)
    expected = valuation.p25_volume_weighted([(p.median_cent, p.volume) for p in window])
    assert expected == ACTION_P25
    assert steam_client.p25_30d(points, NOW) == ACTION_P25


def test_step09b_gate_v_per_day_of_the_action_fixture():
    """0.1 Bed. 3 A: 21770 Stueck zu <= 8 ct in 30 Tagen = 2177/3 Stueck/Tag, exakt als Bruch."""
    v_tag = steam_client.v_per_day(_action_points(), NOW, ACTION_P25)
    assert isinstance(v_tag, Fraction)
    assert v_tag == ACTION_V_PER_DAY_AT_P25 == Fraction(2177, 3)


def test_step09b_gate_sell_from_p25_of_the_action_fixture_is_positive():
    """3.1: `sell(o) = net(P25)` - mit diesen Werten groesser 0."""
    points = _action_points()
    sell = valuation.sell_from_p25(
        steam_client.p25_30d(points, NOW), steam_client.volume_30d(points, NOW)
    )
    assert sell > 0


# --- Vergleich mit dem Alt-Endpunkt (Befunde A bis C) ------------------------------------------

def test_step09b_action_and_legacy_history_have_the_same_length():
    """Beide Quellen liefern dieselbe Reihe; die Fenster liegen nur um Stunden versetzt."""
    assert len(_action_points()) == len(_legacy_points()) == ACTION_POINT_COUNT


def test_step09b_legacy_timestamps_are_one_hour_ahead_of_the_action_timestamps():
    """Befund A: `Text-Zeit = Unix-Zeit + 1 h` fuer 5372 gemeinsame Punkte, systematisch."""
    action_at = {p.at for p in _action_points()}
    legacy = _legacy_points()
    shared = [p for p in legacy if p.at - LEGACY_OFFSET in action_at]
    assert len(shared) == SHARED_POINT_COUNT
    assert len([p for p in legacy if p.at in action_at]) < SHARED_POINT_COUNT


def test_step09b_action_medians_are_never_higher_than_the_legacy_medians():
    """Befund B: 5125 Punkte gleich, 247 genau 1 ct niedriger - die Aktion ist pessimistischer."""
    action = {p.at: p for p in _action_points()}
    equal = 0
    lower = 0
    for point in _legacy_points():
        counterpart = action.get(point.at - LEGACY_OFFSET)
        if counterpart is None:
            continue
        difference = point.median_cent - counterpart.median_cent
        assert difference in (0, 1), (point.at, difference)
        equal += difference == 0
        lower += difference == 1
    assert (equal, lower) == (CENT_EQUAL_COUNT, CENT_OFF_BY_ONE_COUNT)


def test_step09b_action_and_legacy_volumes_differ_only_at_the_resolution_change():
    """Befund C: genau ein Punkt weicht ab (Tages- gegen Stundenaufloesung, Abrufversatz)."""
    action = {p.at: p for p in _action_points()}
    mismatches = []
    for point in _legacy_points():
        counterpart = action.get(point.at - LEGACY_OFFSET)
        if counterpart is not None and point.volume != counterpart.volume:
            mismatches.append((point.at, point.volume, counterpart.volume))
    assert mismatches == [
        (VOLUME_MISMATCH_AT, VOLUME_MISMATCH_LEGACY, VOLUME_MISMATCH_ACTION)
    ]


# --- orderbook/Load gegen die reale Fixture ----------------------------------------------------

def test_step09b_gate_parse_orderbook_action_real_fixture():
    """Spitzen des Orderbuchs: hoechste Buy Order 7 ct, niedrigste Sell Order 8 ct."""
    book = steam_client.parse_orderbook_action(ACTION_ORDERBOOK_BODY)
    assert isinstance(book, steam_client.OrderBook)
    assert book.highest_buy_order_cent == ACTION_HIGHEST_BUY
    assert book.lowest_sell_order_cent == ACTION_LOWEST_SELL
    assert book.highest_buy_order_cent < book.lowest_sell_order_cent
    for value in (book.highest_buy_order_cent, book.lowest_sell_order_cent):
        assert isinstance(value, int) and not isinstance(value, bool)
    # Tiefe und Mengenart der Aktion (Befund D): `cBuyOrders`/`cSellOrders` als Tiefe, die
    # Mengen der Kompaktlisten sind je Preisstufe - anders als beim Alt-Endpunkt.
    assert book.buy_depth == ACTION_BUY_TOTAL
    assert book.sell_depth == ACTION_SELL_TOTAL
    assert book.levels_cumulative is False


def test_step09b_gate_orderbook_compact_lists_are_price_quantity_pairs():
    """Befund D: flache Paare `[preis_cent, menge, ...]`, Kaufseite absteigend, Verkauf aufsteigend."""
    book = steam_client.parse_orderbook_action(ACTION_ORDERBOOK_BODY)
    assert book.buy_orders == ACTION_BUY_LEVELS
    assert len(book.sell_orders) == ACTION_SELL_LEVEL_COUNT
    assert book.sell_orders[0] == ACTION_FIRST_SELL_LEVEL
    assert book.sell_orders[-1] == ACTION_LAST_SELL_LEVEL
    assert [price for price, _ in book.buy_orders] == sorted(
        [price for price, _ in book.buy_orders], reverse=True
    )
    assert [price for price, _ in book.sell_orders] == sorted(
        price for price, _ in book.sell_orders
    )
    for price, quantity in book.buy_orders + book.sell_orders:
        assert isinstance(price, int) and isinstance(quantity, int)
        assert price > 0 and quantity > 0


def test_step09b_gate_orderbook_quantities_are_per_level_not_cumulated():
    """Befund D: die Mengen summieren sich exakt auf `cBuyOrders`/`cSellOrders` der Antwort."""
    raw = json.loads(ACTION_ORDERBOOK_BODY)["data"]["data"]
    book = steam_client.parse_orderbook_action(ACTION_ORDERBOOK_BODY)
    assert sum(quantity for _, quantity in book.buy_orders) == raw["cBuyOrders"]
    assert sum(quantity for _, quantity in book.sell_orders) == raw["cSellOrders"]
    assert (raw["cBuyOrders"], raw["cSellOrders"]) == (ACTION_BUY_TOTAL, ACTION_SELL_TOTAL)


def test_step09b_orderbook_buy_side_matches_the_legacy_endpoint():
    """Befund E: die Kaufseite deckt sich mit `itemordershistogram` (kumuliert, Drift 1 Stueck)."""
    book = steam_client.parse_orderbook_action(ACTION_ORDERBOOK_BODY)
    legacy = steam_client.parse_orderhistogram(LEGACY_ORDERHISTOGRAM_BODY)
    assert legacy.highest_buy_order_cent == LEGACY_HIGHEST_BUY == book.highest_buy_order_cent
    assert legacy.buy_orders == LEGACY_BUY_CUMULATED
    cumulated = []
    running = 0
    for price, quantity in book.buy_orders:
        running += quantity
        cumulated.append((price, running))
    assert [price for price, _ in cumulated] == [price for price, _ in legacy.buy_orders]
    for (_, mine), (_, theirs) in zip(cumulated, legacy.buy_orders, strict=True):
        assert abs(mine - theirs) <= 1
    # Verkaufsseite driftet zwischen den beiden Abrufen und wird nicht gepinnt:
    assert legacy.lowest_sell_order_cent == LEGACY_LOWEST_SELL


def test_step09b_orderbook_action_feeds_the_fallback_of_31():
    """3.1 Fallback ohne pricehistory: `sell(o) = net(hoechste Buy Order)`."""
    book = steam_client.parse_orderbook_action(ACTION_ORDERBOOK_BODY)
    assert valuation.sell_from_buy_order(book.highest_buy_order_cent, ACTION_VOLUME_30D) > 0


def test_step09b_parse_orderbook_action_returns_none_without_success():
    """`success` false: kein Orderbuch, keine Schaetzung."""
    body = json.dumps({"data": {"success": False}})
    assert steam_client.parse_orderbook_action(body) is None


def test_step09b_parse_orderbook_action_rejects_foreign_currency():
    """Entscheidung 24: eine fremde Waehrung darf nie in eine Cent-Rechnung geraten."""
    with pytest.raises(ValueError):
        steam_client.parse_orderbook_action(FOREIGN_ORDERBOOK_BODY)


def test_step09b_parse_orderbook_action_rejects_the_legacy_body():
    with pytest.raises(ValueError):
        steam_client.parse_orderbook_action(LEGACY_ORDERHISTOGRAM_BODY)


# --- Client: Primaerweg ohne Cookie und ohne item_nameid ---------------------------------------

def test_step09b_gate_client_pricehistory_without_cookie(conn, clock):
    """#23: `QueryPriceHistory` braucht kein Session-Cookie; eine Anfrage, ein Cache-Eintrag."""
    client, query, transport = _query_client(conn, clock)
    points = client.pricehistory(NAME_FT)
    assert len(points) == ACTION_POINT_COUNT
    assert query.count == 1
    assert transport.count == 0
    assert _action_of(query.calls[0]) == steam_client.ACTION_PRICEHISTORY
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT) == (
        NOW.isoformat(),
        ACTION_PRICEHISTORY_BODY,
    )
    assert client.unavailable == {}


def test_step09b_gate_client_orderhistogram_without_nameid(conn, clock):
    """#23: `orderbook/Load` braucht keine `item_nameid` (#20 gilt nur fuer den Alt-Endpunkt)."""
    client, query, transport = _query_client(conn, clock)
    book = client.orderhistogram(NAME_FT)
    assert book.highest_buy_order_cent == ACTION_HIGHEST_BUY
    assert query.count == 1
    assert transport.count == 0
    assert _action_of(query.calls[0]) == steam_client.ACTION_ORDERBOOK
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT) == (
        NOW.isoformat(),
        ACTION_ORDERBOOK_BODY,
    )
    assert db.get_item_nameid(conn, NAME_FT) is None
    assert client.unavailable == {}


def test_step09b_gate_price_info_without_cookie_and_without_nameid(conn, clock):
    """Gate 9b: `price_info` liefert ueber die Query-Actions ein vollstaendiges `PriceInfo`."""
    client, query, transport = _query_client(conn, clock)
    info = client.price_info(NAME_FT)
    assert isinstance(info, search.PriceInfo)
    assert info.p25_cent == ACTION_P25
    assert info.volume_30d == ACTION_VOLUME_30D
    assert info.highest_buy_order_cent == ACTION_HIGHEST_BUY
    assert query.count == 2
    assert transport.count == 0
    assert client.unavailable == {}


def test_step09b_client_second_call_within_ttl_makes_no_request(conn, clock):
    """v7.1 #21: die TTL je Aktion kommt aus `price_cache_ttl_min` (gleiche Endpunktnamen)."""
    client, query, _ = _query_client(conn, clock)
    first = client.pricehistory(NAME_FT)
    clock.advance(minutes=TTL_MIN[steam_client.ENDPOINT_PRICEHISTORY] - 1)
    second = client.pricehistory(NAME_FT)
    assert query.count == 1
    assert second == first


def test_step09b_client_refetches_the_action_at_the_ttl_boundary(conn, clock):
    """Festlegung 12: genau auf der TTL-Grenze wird neu geholt."""
    client, query, _ = _query_client(conn, clock)
    client.orderhistogram(NAME_FT)
    clock.advance(minutes=TTL_MIN[steam_client.ENDPOINT_ORDERHISTOGRAM])
    client.orderhistogram(NAME_FT)
    assert query.count == 2
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT)[0] == (
        clock.value.isoformat()
    )


def test_step09b_client_query_urls_carry_the_appid_from_params(conn, clock, monkeypatch):
    """CLAUDE.md: die appid steht in params.yaml, nicht im Code - geaendert wirkt sie sofort."""
    client, query, _ = _query_client(conn, clock)
    client.pricehistory(NAME_FT)
    assert _qp(query.calls[0]) == [APPID, NAME_FT]
    _patch_params(monkeypatch, steam_appid=APPID + 1)
    client.orderhistogram(NAME_FT)
    assert _qp(query.calls[1]) == [APPID + 1, NAME_FT]


# --- Client: Budget (3.4) ----------------------------------------------------------------------

def test_step09b_gate_query_action_costs_one_request_from_the_budget(conn, clock):
    """#23: "Jede Query-Action zaehlt als eine Steam-Anfrage"; ein Cache-Treffer kostet nichts."""
    budget = steam_client.RequestBudget.from_params()
    client, query, _ = _query_client(conn, clock, budget=budget)
    client.pricehistory(NAME_FT)
    assert budget.remaining == BUDGET_LIMIT - 1
    client.orderhistogram(NAME_FT)
    assert budget.remaining == BUDGET_LIMIT - 2
    client.pricehistory(NAME_FT)
    client.orderhistogram(NAME_FT)
    assert budget.remaining == BUDGET_LIMIT - 2
    assert query.count == 2


def test_step09b_client_budget_exhausted_before_the_query_transport(conn, clock):
    """3.4: ist das Budget leer, wird nichts mehr geholt und nichts geschaetzt."""
    client, query, transport = _query_client(conn, clock, budget=steam_client.RequestBudget(0))
    with pytest.raises(steam_client.BudgetExhausted):
        client.pricehistory(NAME_FT)
    assert query.count == 0
    assert transport.count == 0
    assert client.unavailable == {}


# --- Client: Fallback auf die Alt-Endpunkte ----------------------------------------------------

def test_step09b_gate_pricehistory_falls_back_to_the_legacy_endpoint(conn, clock):
    """#23: faellt die Query-Action aus, wird der Alt-Endpunkt (mit Cookie) versucht."""
    query = _QueryTransport(default=OSError("Beta-Endpunkt weg"))
    transport = _Transport({steam_client.ENDPOINT_PRICEHISTORY: LEGACY_PRICEHISTORY_BODY})
    client = _client(
        conn,
        clock,
        transport=transport,
        query_transport=query,
        session_cookie="steamLoginSecure=fake",
    )
    points = client.pricehistory(NAME_FT)
    assert len(points) == ACTION_POINT_COUNT
    assert points[-1].at == datetime.datetime(2026, 9, 6, 16, tzinfo=UTC)   # Alt-Zeitachse
    assert (query.count, transport.count) == (1, 1)
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT) == (
        NOW.isoformat(),
        LEGACY_PRICEHISTORY_BODY,
    )
    assert client.unavailable == {}   # Entscheidung 25: der Fallback hat geliefert


def test_step09b_gate_orderhistogram_falls_back_to_the_legacy_endpoint(conn, clock):
    """#20 gilt nur fuer den Alt-Endpunkt: der Fallback braucht die `item_nameid` aus der DB."""
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, NOW.isoformat(), "manuell")
    query = _QueryTransport(default=OSError("Beta-Endpunkt weg"))
    transport = _Transport({steam_client.ENDPOINT_ORDERHISTOGRAM: LEGACY_ORDERHISTOGRAM_BODY})
    client = _client(conn, clock, transport=transport, query_transport=query)
    book = client.orderhistogram(NAME_FT)
    assert book.highest_buy_order_cent == LEGACY_HIGHEST_BUY
    assert (query.count, transport.count) == (1, 1)
    assert parse_qs(urlsplit(transport.calls[0]).query)["item_nameid"] == [str(ITEM_NAMEID)]
    assert client.unavailable == {}


def test_step09b_pricehistory_without_any_path_reports_the_last_reason(conn, clock):
    """Beide Wege aus: kein Ergebnis, kein Cache, Grund des letzten Versuchs (Festlegung 18)."""
    query = _QueryTransport(default=OSError("Beta-Endpunkt weg"))
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, clock, query_transport=query, budget=budget, session_cookie=None)
    assert client.pricehistory(NAME_FT) is None
    assert query.count == 1
    assert budget.remaining == BUDGET_LIMIT - 1
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY)] == (
        steam_client.REASON_NO_COOKIE
    )


def test_step09b_orderhistogram_without_any_path_reports_the_last_reason(conn, clock):
    """Ohne Query-Action und ohne `item_nameid` faellt der Skin pessimistisch heraus (#20)."""
    query = _QueryTransport(default=OSError("Beta-Endpunkt weg"))
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, clock, query_transport=query, budget=budget)
    assert client.orderhistogram(NAME_FT) is None
    assert query.count == 1
    assert budget.remaining == BUDGET_LIMIT - 1
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM)] == (
        steam_client.REASON_NO_NAMEID
    )


def test_step09b_client_without_query_transport_behaves_like_step09(conn, clock):
    """`query_transport=None`: exakt das Verhalten aus Schritt 9, inkl. der Gruende."""
    transport = _Transport(
        {
            steam_client.ENDPOINT_PRICEHISTORY: LEGACY_PRICEHISTORY_BODY,
            steam_client.ENDPOINT_ORDERHISTOGRAM: LEGACY_ORDERHISTOGRAM_BODY,
        }
    )
    client = _client(conn, clock, transport=transport, session_cookie=None)
    assert client.pricehistory(NAME_FT) is None
    assert client.orderhistogram(NAME_FT) is None
    assert transport.count == 0
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY)] == (
        steam_client.REASON_NO_COOKIE
    )
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM)] == (
        steam_client.REASON_NO_NAMEID
    )


def test_step09b_client_without_query_transport_uses_the_legacy_endpoints(conn, clock):
    """Mit Cookie und Id liefert der Alt-Weg wie in Schritt 9 - je eine Anfrage."""
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, NOW.isoformat(), "manuell")
    transport = _Transport(
        {
            steam_client.ENDPOINT_PRICEHISTORY: LEGACY_PRICEHISTORY_BODY,
            steam_client.ENDPOINT_ORDERHISTOGRAM: LEGACY_ORDERHISTOGRAM_BODY,
        }
    )
    client = _client(
        conn, clock, transport=transport, session_cookie="steamLoginSecure=fake"
    )
    assert len(client.pricehistory(NAME_FT)) == ACTION_POINT_COUNT
    assert client.orderhistogram(NAME_FT).highest_buy_order_cent == LEGACY_HIGHEST_BUY
    assert transport.count == 2
    assert client.unavailable == {}


# --- Client: unbrauchbare Antworten (Festlegung 17, Entscheidung 24) ---------------------------

def test_step09b_foreign_currency_is_not_cached(conn, clock):
    """Entscheidung 24: fremde Waehrung -> kein Ergebnis, kein Cache, Budget ist verbraucht."""
    query = _QueryTransport(default=FOREIGN_PRICEHISTORY_BODY)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, clock, query_transport=query, budget=budget)
    assert client.pricehistory(NAME_FT) is None
    assert query.count == 1
    assert budget.remaining == BUDGET_LIMIT - 1
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT) is None
    assert (NAME_FT, steam_client.ENDPOINT_PRICEHISTORY) in client.unavailable


@pytest.mark.parametrize("body", ["kein json", "{}", '{"data":null}'])
def test_step09b_unreadable_query_response_is_not_cached(conn, clock, body):
    """Festlegung 17: unlesbare Antwort -> `None`, kein Cache, kein Abbruch des Scans."""
    query = _QueryTransport(default=body)
    client = _client(conn, clock, query_transport=query)
    assert client.orderhistogram(NAME_FT) is None
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM)] == (
        steam_client.REASON_NO_NAMEID
    )


def test_step09b_unsuccessful_orderbook_is_not_cached(conn, clock):
    """`{"data":{"success":false}}` wird nicht gecacht; der naechste Scan versucht es erneut."""
    query = _QueryTransport(default=json.dumps({"data": {"success": False}}))
    client = _client(conn, clock, query_transport=query)
    assert client.orderhistogram(NAME_FT) is None
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT) is None


def test_step09b_a_legacy_cache_row_never_yields_wrong_numbers(conn, clock):
    """Entscheidung 26: ein Alt-Koerper im Cache liefert Alt-Zahlen oder es wird neu geholt.

    Was von beidem passiert, ist Sache der Implementierung (offene Frage 1); falsch gelesene
    Zahlen oder ein Absturz sind es nicht.
    """
    db.put_cached(
        conn,
        steam_client.ENDPOINT_PRICEHISTORY,
        NAME_FT,
        NOW.isoformat(),
        LEGACY_PRICEHISTORY_BODY,
    )
    client, _, _ = _query_client(conn, clock)
    points = client.pricehistory(NAME_FT)
    assert points is not None
    assert len(points) == ACTION_POINT_COUNT
    assert points[-1].at in (ACTION_LAST_AT, datetime.datetime(2026, 9, 6, 16, tzinfo=UTC))


# --- Echter Query-Transport (Header; kein Netzwerk) --------------------------------------------

def test_step09b_urllib_query_transport_sends_the_query_action_header(monkeypatch):
    """#23: ohne `x-valve-request-type: queryAction` antwortet der Beta-Markt nicht.

    Hier wird nur die Anfrage geprueft: `urlopen` ist gefaelscht, es faellt kein Socket an.
    """
    seen = {}

    class _Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return ACTION_ORDERBOOK_BODY.encode("utf-8")

    def _fake_urlopen(request, *args, **kwargs):
        seen["url"] = request.full_url
        seen["headers"] = {key.lower(): value for key, value in request.header_items()}
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    body = steam_client.urllib_query_transport()(EXPECTED_ORDERBOOK_URL)
    assert body == ACTION_ORDERBOOK_BODY
    assert seen["url"] == EXPECTED_ORDERBOOK_URL
    assert seen["headers"][steam_client.QUERY_ACTION_HEADER] == steam_client.QUERY_ACTION_VALUE
    assert "user-agent" in seen["headers"]
    assert "cookie" not in seen["headers"]   # #23: ohne Login


def test_step09b_urllib_query_transport_really_needs_the_network():
    """conftest.py sperrt Sockets: der echte Transport meldet RuntimeError statt zu liefern."""
    transport = steam_client.urllib_query_transport()
    assert callable(transport)
    with pytest.raises(RuntimeError):
        transport(EXPECTED_PRICEHISTORY_URL)


def test_step09b_module_still_carries_no_app_numbers():
    """CLAUDE.md: appid und Waehrung stehen auch im neuen Code nicht als Literal."""
    source = inspect.getsource(steam_client)
    assert str(APPID) not in source
    assert f'"ecurrency":{CURRENCY_ID}' not in source
    assert "steam_currency_id" in source
