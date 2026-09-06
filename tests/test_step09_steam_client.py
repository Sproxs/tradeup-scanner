"""Schritt 9 - Gate-Test Steam-Market-Client (PLAN.md 3.1, 3.4, 0.1 Bed. 3, v7.1 #20/#21).

Plan-Wortlaut, der hier geprueft wird:

3.1 "Waehrungsraum und Preisquelle":

    | Endpunkt | Liefert | Login | Cache-TTL |
    | `priceoverview` | Median 24 h, niedrigstes Listing, Volumen | nein | 60 min |
    | `pricehistory` | Stundenmediane mit Stueckzahl (letzter Monat), davor Tagesmediane |
      Session-Cookie | 24 h |
    | `itemordershistogram` | Buy-/Sell-Orders mit Tiefe | nein | 10 min |

    "`pricehistory` liefert keine Einzelverkaeufe. Alle 'Perzentile' sind volumengewichtet
    ueber Stundenmediane. `pricehistory` nur ueber ein separates, nicht handelndes Konto
    abrufen."

        P25 = volumengewichtetes 25. Perzentil der Stundenmediane von o in Wear w, 30 d
        sell(o) = net(P25)
        sell(o) = 0, wenn Volumen_30d < N_sales_min oder P25 > steam_max_price
        Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)

3.4 "Anfragebudget und Universum": "Steam: `steam_rate_limit_per_min` (Default 20). ... Bei
`scan_interval_min = 30` stehen je Scan 600 Steam-Anfragen ... zur Verfuegung." Daraus
`U_out <= 300`, `U_in <= 200`.

0.1 Bed. 3 A: "`V_tag` = Verkaeufe pro Tag zu Kaeuferpreis <= Orderpreis aus `pricehistory`
(30-Tage-Mittel)".

v7.1 #20: "`item_nameid` ... wird nie aus dem Seiten-HTML geparst ..., sondern je
Market-Hash-Name persistent in der DB gehalten (Tabelle `item_nameids`, einmalig
ermittelt/nachgetragen). Ohne bekannte `item_nameid` ist ein Skin fuer `itemordershistogram`
nicht abfragbar und faellt pessimistisch aus dem Universum, bis die ID nachgetragen ist."

v7.1 #21: "Cache der Endpunkt-Antworten mit den TTLs aus `price_cache_ttl_min` liegt
persistent in der DB (Tabelle `api_cache`), damit das Anfragebudget je Scan (3.4) ueber Scans
hinweg gilt. Das 30-Tage-Fenster fuer `pricehistory`/`V_tag` steht als
`pricehistory_window_days` in params.yaml; `appid` und Waehrungs-ID des Steam-Markts als
`steam_appid`/`steam_currency_id`."

2.3 (v7.1 #19): Outcomes ohne Float-Range bekommen den Market-Hash-Name ohne Wear-Suffix
(z. B. `★ Bayonet`).

Gate aus docs/TASKS.md Zeile 16: "Fixtures priceoverview/pricehistory (vorhanden),
orderhistogram (offen bis Fixture); Anfragebudget je Scan wird eingehalten; `item_nameid` aus
DB, nie aus HTML".

Kein Netzwerk (CLAUDE.md): der Client bekommt seinen Transport injiziert
(`Callable[[str], str]`, URL -> Antworttext); alle Antworttexte kommen aus
`tests/fixtures/`. Der echte `urllib`-Transport wird nur auf Existenz geprueft und einmal
aufgerufen, um zu belegen, dass er wirklich Netzwerk braucht (conftest.py sperrt Sockets und
meldet `RuntimeError`).

Geld ist Cent als `int`, `V_tag` ist `Fraction` (CLAUDE.md). In dieser Datei steht keine
App-Zahl als Konstante: appid, Waehrung, Fenster, TTLs, Rate Limit und Scan-Intervall werden
aus `params.load()` gelesen; die Zahlen in den Sollwerten sind aus den Fixtures ausgerechnet
und im Kopf der jeweiligen Testgruppe hergeleitet.

Festgelegte oeffentliche API von `src/tradeup/steam_client.py`:

    WEAR_NAMES: dict[str, str]
        Domaenentabelle FN -> "Factory New", MW -> "Minimal Wear", FT -> "Field-Tested",
        WW -> "Well-Worn", BS -> "Battle-Scarred"; Schluessel = Schluessel von
        `params["wear_bounds"]`.
    ENDPOINT_PRICEOVERVIEW / ENDPOINT_PRICEHISTORY / ENDPOINT_ORDERHISTOGRAM: str
        Namen der Endpunkte; identisch mit den Schluesseln von `price_cache_ttl_min`.
    REASON_NO_NAMEID / REASON_NO_COOKIE / REASON_TRANSPORT_ERROR / REASON_NOT_SUCCESSFUL: str
        Gruende in `SteamClient.unavailable`.

    market_hash_name(name, wear: str | None, is_stattrak: bool, is_souvenir: bool) -> str
    priceoverview_url(name) -> str
    pricehistory_url(name) -> str
    orderhistogram_url(item_nameid: int) -> str

    parse_price_cent(text: str, *, prefix: str = "", suffix: str = "") -> int
    parse_decimal_cent(text: str) -> int
    parse_steam_timestamp(text: str) -> datetime

    @dataclass(frozen=True) PriceOverview(success, lowest_price_cent, median_price_cent,
        volume)
    parse_priceoverview(body: str) -> PriceOverview
    @dataclass(frozen=True) HistoryPoint(at: datetime, median_cent: int, volume: int)
    parse_pricehistory(body: str) -> tuple[HistoryPoint, ...] | None
    @dataclass(frozen=True) OrderBook(highest_buy_order_cent, lowest_sell_order_cent,
        buy_orders: tuple[tuple[int, int], ...], sell_orders: tuple[tuple[int, int], ...])
    parse_orderhistogram(body: str) -> OrderBook | None

    history_window(points, now: datetime) -> tuple[HistoryPoint, ...]
    volume_30d(points, now) -> int
    p25_30d(points, now) -> int | None
    v_per_day(points, now, order_price_cent: int) -> Fraction

    class BudgetExhausted(RuntimeError)
    class RequestBudget:
        RequestBudget(limit: int); RequestBudget.from_params() -> RequestBudget
        .limit: int; .remaining: int; .spend() -> None

    class SteamClient:
        SteamClient(conn, transport, now, budget, session_cookie: str | None = None)
        .unavailable: dict[tuple[str, str], str]   # (market_hash_name, endpoint) -> Grund
        .priceoverview(name) -> PriceOverview | None
        .pricehistory(name) -> tuple[HistoryPoint, ...] | None
        .orderhistogram(name) -> OrderBook | None
        .price_info(name) -> search.PriceInfo
    urllib_transport(session_cookie: str | None = None) -> Callable[[str], str]

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Ergaenzungen in `src/tradeup/db.py` (v7.1 #20/#21):

    Tabelle item_nameids(market_hash_name TEXT PRIMARY KEY, item_nameid INTEGER NOT NULL
        CHECK (item_nameid > 0), recorded_at TEXT NOT NULL, source TEXT NOT NULL)
    Tabelle api_cache(endpoint TEXT NOT NULL, key TEXT NOT NULL, fetched_at TEXT NOT NULL,
        body TEXT NOT NULL, PRIMARY KEY (endpoint, key))
    set_item_nameid(conn, market_hash_name, item_nameid, recorded_at, source) -> None
    get_item_nameid(conn, market_hash_name) -> int | None
    put_cached(conn, endpoint, key, fetched_at, body) -> None
    get_cached(conn, endpoint, key) -> tuple[str, str] | None    # (fetched_at, body)

Entscheidungen des Teamleiters, die der Plan offen laesst (verbindlich fuer Schritt 9):

1. params.yaml bekommt `steam_appid: 730`, `steam_currency_id: 3` (EUR-Wallet des Nutzers,
   v7.1 #21) und `pricehistory_window_days: 30`. Keine dieser Zahlen steht im Code.
2. Kein Netzwerk im Modultest: Transport wird injiziert. Der echte Transport ist
   `urllib`-basiert (nur Standardbibliothek) und traegt fuer `pricehistory` einen
   Session-Cookie.
3. Geld: Marktpreis-Strings ("0,08€", "1.234,56€") werden exakt in Cent gewandelt, nie ueber
   float. JSON-Zahlen (pricehistory-Mediane, Graph-Preise) werden mit `parse_float=str`
   gelesen und ueber `Decimal` verarbeitet; Zehntelcent werden **abgerundet**
   (0.086 -> 8 ct), weil abrunden pessimistisch ist (weniger Erloes).
4. Zeit: `now` wird injiziert. `"Sep 06 2026 16: +0"` -> `datetime(2026, 9, 6, 16, tzinfo=UTC)`;
   Fenster = `pricehistory_window_days` vor `now`.
5. `item_nameid` kommt ausschliesslich aus der DB (v7.1 #20). Ohne ID: kein Request, Ergebnis
   `None`, Grund in `SteamClient.unavailable`.
6. `api_cache` liegt in der DB; der Client prueft die TTL aus `price_cache_ttl_min` gegen
   `now` und stellt einen frischen Treffer ohne Anfrage zu.
7. Anfragebudget je Scan: `limit = steam_rate_limit_per_min x scan_interval_min` (= 600 bei
   den aktuellen Defaults). Ist es aufgebraucht, wird keine Anfrage mehr gestellt und
   `BudgetExhausted` geworfen; nichts wird geschaetzt. Cache-Treffer kosten kein Budget.
8. Fehlende reale `itemordershistogram`-Fixture: Tests dagegen werden uebersprungen; die
   Rechnung wird gegen `steam_orderhistogram_ak47_safari_mesh_ft.synthetic.json` gesichert.
9. `market_hash_name` mit Wear-Klarnamen, `wear=None` ohne Suffix (Vanilla, 2.3 v7.1),
   Praefixe `StatTrak™ ` / `Souvenir `.
10. URLs mit `appid`/`currency` aus params und `urllib.parse.quote` fuer den Namen.

Entscheidungen dieses Tests (Ergaenzungen zu 1.-10., pessimistisch, CLAUDE.md):

11. Fenstergrenze ist **exklusiv**: im Fenster liegt ein Punkt mit `at > now - window`. Der
    Punkt exakt auf der Grenze faellt heraus (weniger Volumen = pessimistisch). Bei der
    realen Fixture ist das genau ein Punkt (Aug 07 2026 17:00 UTC, Volumen 28).
12. TTL-Grenze ist ebenfalls exklusiv: ein Cache-Eintrag gilt, solange
    `now < fetched_at + TTL`; genau auf der Grenze wird neu geholt.
13. `fetched_at` wird als `now.isoformat()` gespeichert (UTC-aware, ISO-8601 wie alle
    Zeitstempel in `db.py`).
14. `now()` muss zeitzonenbewusst sein; ein naives `datetime` ist ein `ValueError` (eine
    Zeitzone raten waere eine Schaetzung).
15. `parse_price_cent`: Trennzeichen mit genau 3 folgenden Ziffern ist ein Tausenderpunkt,
    mit 1-2 Ziffern das Dezimaltrennzeichen; alles andere ist ein `ValueError`. Kein
    Ergebnis wird geraten.
16. `parse_steam_timestamp` akzeptiert nur den Offset `+0` (so liefert Steam es); jeder
    andere Offset ist ein `ValueError` statt einer stillen Annahme.
17. Ein Antwortkoerper mit `success` false/0 wird **nicht** gecacht (der naechste Scan
    versucht es erneut), das Budget ist aber verbraucht - die Anfrage lief.
18. `SteamClient.unavailable` ist `dict[(name, endpunkt), grund]` (Entscheidung des
    Teamleiters 06.09.2026): ein Skin kann an einem Endpunkt fehlschlagen und an einem
    anderen liefern (z. B. pricehistory ohne Cookie, orderhistogram in Ordnung), und beide
    Gruende muessen nebeneinander stehen bleiben. Der Grund des letzten Fehlschlags je Paar
    gewinnt, Eintraege werden nicht automatisch geloescht. Die Universumsauswahl (spaeterer
    Schritt) entscheidet damit pessimistisch.
19. `price_info(name)` nimmt **kein** zweites `now` entgegen (Abweichung vom API-Vorschlag):
    der Client hat bereits eine injizierte Uhr, und zwei Uhren koennten TTL-Pruefung und
    30-Tage-Fenster auseinanderlaufen lassen. Die reinen Funktionen
    (`history_window`, `volume_30d`, `p25_30d`, `v_per_day`) bekommen `now` weiter explizit.
20. Graph-Preise (`buy_order_graph`, `sell_order_graph`) werden wie alle JSON-Zahlen auf
    Cent abgerundet. In Geld-Entscheidungen geht nach 3.1 nur `highest_buy_order` ein; die
    Sell-Seite wird nur mitgefuehrt.
"""
import datetime
import inspect
import json
import sqlite3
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

# Zeitpunkt des Scans in allen Fixture-Rechnungen: eine Stunde nach dem letzten Punkt der
# realen pricehistory-Fixture (Sep 06 2026 16:00 UTC).
NOW = datetime.datetime(2026, 9, 6, 17, tzinfo=UTC)
NOW_NAIVE = NOW.replace(tzinfo=None)   # fuer die Pruefung aus Entscheidung 14

# Sollwerte, aus tests/fixtures/steam_pricehistory_ak47_safari_mesh_ft.json ausgerechnet
# (Fenster: at > NOW - 30 d = 2026-08-07 17:00 UTC, Entscheidung 11):
#   719 Punkte im Fenster, Volumensumme 23166
#   Volumen je Cent-Preis: 7 -> 5294, 8 -> 15730, 9 -> 1994, 10 -> 21, 11 -> 73, 12 -> 16,
#                          13 -> 15, 14 -> 23
#   P25-Schwelle = 0.25 x 23166 = 5791.5; kumuliert bei 7 ct: 5294 < 5791.5,
#   bei 8 ct: 21024 >= 5791.5  ->  P25 = 8 ct
#   V_tag zu Orderpreis 8 ct = (5294 + 15730) / 30 = 21024/30 = 3504/5 (= 700.8 Stueck/Tag)
REAL_POINT_COUNT = 5378
REAL_WINDOW_POINT_COUNT = 719
REAL_VOLUME_30D = 23166
REAL_P25 = 8
REAL_VOLUME_AT_OR_BELOW_P25 = 21024
REAL_V_PER_DAY_AT_P25 = Fraction(REAL_VOLUME_AT_OR_BELOW_P25, WINDOW_DAYS)
# Grenzpunkt genau auf now - 30 d, faellt nach Entscheidung 11 aus dem Fenster:
BOUNDARY_AT = datetime.datetime(2026, 8, 7, 17, tzinfo=UTC)
BOUNDARY_VOLUME = 28

# Sollwerte der synthetischen illiquiden Historie (5 Verkaeufe im Fenster, Preise 5/5/6/7/7):
ILLIQUID_VOLUME_30D = 5
ILLIQUID_P25 = 5

NAME_FT = "AK-47 | Safari Mesh (Field-Tested)"
NAME_VANILLA = "★ Bayonet"
ITEM_NAMEID = 176321160


# --- Fixture-Zugriff ---------------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


PRICEOVERVIEW_BODY = _fixture("steam_priceoverview_ak47_safari_mesh_ft.json")
PRICEHISTORY_BODY = _fixture("steam_pricehistory_ak47_safari_mesh_ft.json")
NOT_FOUND_BODY = _fixture("steam_priceoverview_notfound.synthetic.json")
ILLIQUID_BODY = _fixture("steam_pricehistory_illiquid.synthetic.json")
ORDERHISTOGRAM_BODY = _fixture("steam_orderhistogram_ak47_safari_mesh_ft.synthetic.json")
REAL_ORDERHISTOGRAM = FIXTURES / "steam_orderhistogram_ak47_safari_mesh_ft.json"


def _real_orderhistogram_body():
    """Reale itemordershistogram-Antwort oder skip (docs/TASKS.md: Fixture offen)."""
    if not REAL_ORDERHISTOGRAM.exists():
        pytest.skip(f"offen bis Fixture {REAL_ORDERHISTOGRAM.name} vom Nutzer vorliegt")
    return REAL_ORDERHISTOGRAM.read_text(encoding="utf-8")


# --- Testdoubles -------------------------------------------------------------------------------

class _Clock:
    """Injizierte Uhr (Entscheidung 4): aufrufbar, vorstellbar."""

    def __init__(self, value=NOW):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, **kwargs):
        self.value = self.value + datetime.timedelta(**kwargs)


class _Transport:
    """Transport-Fake mit Zaehler; liefert je Endpunkt einen Antworttext aus den Fixtures."""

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
    """Endpunktname aus der URL (die URL-Form pinnt test_step09_urls_use_the_plan_endpoints)."""
    if "itemordershistogram" in url:
        return steam_client.ENDPOINT_ORDERHISTOGRAM
    if "pricehistory" in url:
        return steam_client.ENDPOINT_PRICEHISTORY
    if "priceoverview" in url:
        return steam_client.ENDPOINT_PRICEOVERVIEW
    raise AssertionError(f"unbekannter Endpunkt in URL: {url}")


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step06_valuation.py)."""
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


def _client(conn, transport, clock, budget=None, session_cookie="steamLoginSecure=fake"):
    return steam_client.SteamClient(
        conn,
        transport,
        clock,
        budget if budget is not None else steam_client.RequestBudget.from_params(),
        session_cookie,
    )


def _points():
    return steam_client.parse_pricehistory(PRICEHISTORY_BODY)


# --- params und Modulzugriff -------------------------------------------------------------------

def test_step09_params_have_steam_api_keys():
    """v7.1 #21: appid, Waehrungs-ID und 30-Tage-Fenster stehen in params.yaml."""
    p = params.load()
    for key in ("steam_appid", "steam_currency_id", "pricehistory_window_days"):
        assert key in p, f"params.yaml fehlt {key}"
        assert isinstance(p[key], int) and not isinstance(p[key], bool)
    assert p["pricehistory_window_days"] > 0


def test_step09_params_have_budget_and_ttl_keys():
    """3.4: Rate Limit und Scan-Intervall; 3.1: eine TTL je Endpunkt.

    v7.1 #22 ergaenzt `listings` (Listing-Seiten, Schritt 10): die TTL-Tabelle traegt
    mindestens die drei Endpunkte aus 3.1, weitere Endpunkte spaeterer Schritte kommen dazu.
    """
    p = params.load()
    assert int(p["steam_rate_limit_per_min"]) > 0
    assert int(p["scan_interval_min"]) > 0
    assert {
        steam_client.ENDPOINT_PRICEOVERVIEW,
        steam_client.ENDPOINT_PRICEHISTORY,
        steam_client.ENDPOINT_ORDERHISTOGRAM,
    } <= set(p["price_cache_ttl_min"])
    assert all(int(v) > 0 for v in p["price_cache_ttl_min"].values())


def test_step09_module_reads_numbers_only_from_params():
    """CLAUDE.md: keine Zahl im Code. appid und Waehrung stehen nirgends als Literal."""
    source = inspect.getsource(steam_client)
    assert "_params" in source
    assert str(APPID) not in source
    assert f"currency={CURRENCY_ID}" not in source


def test_step09_params_function_returns_current_params():
    assert steam_client._params() == params.load()


# --- Preis-Strings in Cent (Entscheidungen 3 und 15) -------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0,08€", 8),
        ("0,09€", 9),
        ("1.234,56€", 123456),
        ("12€", 1200),
        ("1.234€", 123400),
        ("0,80€", 80),
    ],
)
def test_step09_parse_price_cent_german_market_strings(text, expected):
    """priceoverview liefert deutsche Preistexte; Umrechnung exakt in Cent, nie ueber float."""
    assert steam_client.parse_price_cent(text) == expected


def test_step09_parse_price_cent_uses_prefix_and_suffix():
    """price_prefix/price_suffix der Antwort werden abgeschnitten (hier Punkt als Dezimalzeichen)."""
    assert steam_client.parse_price_cent("$0.08", prefix="$") == 8
    assert steam_client.parse_price_cent("0,08€", suffix="€") == 8


def test_step09_parse_price_cent_returns_int_not_float():
    value = steam_client.parse_price_cent("0,08€")
    assert isinstance(value, int) and not isinstance(value, bool)


@pytest.mark.parametrize(
    "text",
    ["", "   ", "abc", "€", "0,08,9€", "-0,08€", "0,8888€", "0.08.09€", ",08€"],
)
def test_step09_parse_price_cent_rejects_nonsense(text):
    """Unlesbarer Preis ist ein Fehler, kein geratener Wert (CLAUDE.md)."""
    with pytest.raises(ValueError):
        steam_client.parse_price_cent(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [("0.086", 8), ("0.089", 8), ("2.917", 291), ("1.67", 167), ("0.08", 8), ("0", 0)],
)
def test_step09_parse_decimal_cent_floors_tenth_cents(text, expected):
    """Entscheidung 3: Zehntelcent werden abgerundet - weniger Erloes ist pessimistisch."""
    value = steam_client.parse_decimal_cent(text)
    assert value == expected
    assert isinstance(value, int) and not isinstance(value, bool)


@pytest.mark.parametrize("text", ["", "abc", "-0.08", "0,08", "1e2"])
def test_step09_parse_decimal_cent_rejects_nonsense(text):
    with pytest.raises(ValueError):
        steam_client.parse_decimal_cent(text)


# --- priceoverview -----------------------------------------------------------------------------

def test_step09_gate_parse_priceoverview_real_fixture():
    """Reale Antwort: lowest 0,08€, median 0,09€, Volumen 743 (24 h)."""
    overview = steam_client.parse_priceoverview(PRICEOVERVIEW_BODY)
    assert overview.success is True
    assert overview.lowest_price_cent == 8
    assert overview.median_price_cent == 9
    assert overview.volume == 743
    for value in (overview.lowest_price_cent, overview.median_price_cent, overview.volume):
        assert isinstance(value, int) and not isinstance(value, bool)


def test_step09_parse_priceoverview_not_found():
    """`{"success":false}`: kein Preis, keine Schaetzung."""
    overview = steam_client.parse_priceoverview(NOT_FOUND_BODY)
    assert overview.success is False
    assert overview.lowest_price_cent is None
    assert overview.median_price_cent is None
    assert overview.volume is None


# --- Zeitstempel -------------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Sep 06 2026 16: +0", datetime.datetime(2026, 9, 6, 16, tzinfo=UTC)),
        ("Nov 28 2013 01: +0", datetime.datetime(2013, 11, 28, 1, tzinfo=UTC)),
        ("Jan 01 2020 00: +0", datetime.datetime(2020, 1, 1, 0, tzinfo=UTC)),
    ],
)
def test_step09_parse_steam_timestamp(text, expected):
    """Steam-Format "Mon DD YYYY HH: +0" (Entscheidung 4)."""
    parsed = steam_client.parse_steam_timestamp(text)
    assert parsed == expected
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() == datetime.timedelta(0)


@pytest.mark.parametrize(
    "text",
    ["", "Sep 06 2026", "Sep 06 2026 16:", "Sep 06 2026 16: +1", "Foo 06 2026 16: +0",
     "Sep 06 2026 25: +0"],
)
def test_step09_parse_steam_timestamp_rejects_unknown_form(text):
    """Entscheidung 16: nur der Offset +0; alles andere ist ein Fehler statt einer Annahme."""
    with pytest.raises(ValueError):
        steam_client.parse_steam_timestamp(text)


# --- pricehistory: Punkte ----------------------------------------------------------------------

def test_step09_gate_parse_pricehistory_real_fixture_shape():
    """5378 Punkte; erster und letzter exakt wie in der Fixture, Mediane abgerundet."""
    points = _points()
    assert len(points) == REAL_POINT_COUNT
    first, last = points[0], points[-1]
    assert first.at == datetime.datetime(2013, 11, 28, 1, tzinfo=UTC)
    assert (first.median_cent, first.volume) == (291, 30)          # 2.917 -> 291 (abgerundet)
    assert last.at == datetime.datetime(2026, 9, 6, 16, tzinfo=UTC)
    assert (last.median_cent, last.volume) == (8, 56)              # 0.086 -> 8 (abgerundet)


def test_step09_pricehistory_points_are_ints_and_aware():
    points = _points()
    for point in (points[0], points[len(points) // 2], points[-1]):
        assert isinstance(point.median_cent, int) and not isinstance(point.median_cent, bool)
        assert isinstance(point.volume, int) and not isinstance(point.volume, bool)
        assert point.at.tzinfo is not None


def test_step09_parse_pricehistory_returns_none_on_failure():
    """Ohne `success` gibt es keine Historie - der Aufrufer faellt auf die Buy Order zurueck."""
    assert steam_client.parse_pricehistory(NOT_FOUND_BODY) is None


# --- pricehistory: Fenster, Volumen, P25, V_tag ------------------------------------------------

def test_step09_history_window_boundary_is_exclusive():
    """Entscheidung 11: der Punkt exakt auf `now - 30 d` faellt heraus (pessimistisch)."""
    points = _points()
    window = steam_client.history_window(points, NOW)
    assert len(window) == REAL_WINDOW_POINT_COUNT
    assert window[0].at > BOUNDARY_AT
    assert all(p.at > NOW - datetime.timedelta(days=WINDOW_DAYS) for p in window)
    assert BOUNDARY_AT not in [p.at for p in window]
    boundary = [p for p in points if p.at == BOUNDARY_AT]
    assert len(boundary) == 1 and boundary[0].volume == BOUNDARY_VOLUME


def test_step09_history_window_uses_window_days_from_params(monkeypatch):
    """Das Fenster kommt aus `pricehistory_window_days`, nicht aus einer Konstante."""
    points = _points()
    _patch_params(monkeypatch, pricehistory_window_days=1)
    window = steam_client.history_window(points, NOW)
    assert all(p.at > NOW - datetime.timedelta(days=1) for p in window)
    assert len(window) < REAL_WINDOW_POINT_COUNT


def test_step09_history_window_requires_aware_now():
    """Entscheidung 14: eine naive Zeit haette eine geratene Zeitzone."""
    with pytest.raises(ValueError):
        steam_client.history_window(_points(), NOW_NAIVE)


def test_step09_gate_volume_30d_real_fixture():
    """Summe der Stueckzahlen im 30-Tage-Fenster = 23166 (>= n_sales_min)."""
    volume = steam_client.volume_30d(_points(), NOW)
    assert volume == REAL_VOLUME_30D
    assert volume >= N_SALES_MIN
    assert isinstance(volume, int) and not isinstance(volume, bool)


def test_step09_gate_p25_30d_real_fixture_matches_valuation():
    """P25 ist volumengewichtet (3.1) und identisch mit `valuation.p25_volume_weighted`."""
    points = _points()
    window = steam_client.history_window(points, NOW)
    expected = valuation.p25_volume_weighted([(p.median_cent, p.volume) for p in window])
    assert expected == REAL_P25
    assert steam_client.p25_30d(points, NOW) == REAL_P25


def test_step09_gate_sell_from_p25_real_fixture_is_positive():
    """3.1: `sell(o) = net(P25)` - mit diesen Fixture-Werten groesser 0."""
    points = _points()
    sell = valuation.sell_from_p25(
        steam_client.p25_30d(points, NOW), steam_client.volume_30d(points, NOW)
    )
    assert sell > 0


def test_step09_p25_30d_is_none_without_volume():
    """Kein Volumen im Fenster -> kein P25; geschaetzt wird nichts (CLAUDE.md)."""
    points = tuple(
        steam_client.HistoryPoint(at=NOW - datetime.timedelta(days=days), median_cent=8, volume=0)
        for days in (1, 2, 3)
    )
    assert steam_client.p25_30d(points, NOW) is None


def test_step09_p25_30d_is_none_without_points():
    assert steam_client.p25_30d((), NOW) is None


def test_step09_gate_v_per_day_real_fixture():
    """0.1 Bed. 3 A: Verkaeufe/Tag zu Kaeuferpreis <= Orderpreis, 30-Tage-Mittel, als Fraction."""
    points = _points()
    v_tag = steam_client.v_per_day(points, NOW, REAL_P25)
    assert isinstance(v_tag, Fraction)
    assert v_tag == REAL_V_PER_DAY_AT_P25 == Fraction(21024, 30)


def test_step09_v_per_day_counts_only_prices_at_or_below_the_order_price():
    """Zu einem Orderpreis unter allen Medianen wird nichts verkauft."""
    points = _points()
    assert steam_client.v_per_day(points, NOW, 0) == Fraction(0)
    assert steam_client.v_per_day(points, NOW, REAL_P25 - 1) < REAL_V_PER_DAY_AT_P25
    assert steam_client.v_per_day(points, NOW, 10**6) == Fraction(REAL_VOLUME_30D, WINDOW_DAYS)


def test_step09_v_per_day_uses_window_days_from_params(monkeypatch):
    """Nenner und Fenster kommen beide aus `pricehistory_window_days`."""
    points = _points()
    _patch_params(monkeypatch, pricehistory_window_days=15)
    window = steam_client.history_window(points, NOW)
    expected = Fraction(sum(p.volume for p in window if p.median_cent <= REAL_P25), 15)
    assert steam_client.v_per_day(points, NOW, REAL_P25) == expected


def test_step09_v_per_day_requires_int_price():
    with pytest.raises(TypeError):
        steam_client.v_per_day(_points(), NOW, 8.0)


def test_step09_gate_illiquid_history_yields_sell_zero():
    """3.1: Volumen_30d < n_sales_min -> `sell(o) = 0` (synthetische Fixture)."""
    points = steam_client.parse_pricehistory(ILLIQUID_BODY)
    volume = steam_client.volume_30d(points, NOW)
    p25 = steam_client.p25_30d(points, NOW)
    assert volume == ILLIQUID_VOLUME_30D < N_SALES_MIN
    assert p25 == ILLIQUID_P25
    assert valuation.sell_from_p25(p25, volume) == 0


# --- itemordershistogram -----------------------------------------------------------------------

def test_step09_parse_orderhistogram_synthetic():
    """Rechnung gegen das synthetische Beispiel; die reale Struktur pruefen die Tests unten."""
    book = steam_client.parse_orderhistogram(ORDERHISTOGRAM_BODY)
    assert book.highest_buy_order_cent == 8
    assert book.lowest_sell_order_cent == 9
    assert book.buy_orders == ((8, 12), (7, 50), (6, 120))
    assert book.sell_orders == ((9, 7), (10, 25), (11, 40))
    for price, quantity in book.buy_orders + book.sell_orders:
        assert isinstance(price, int) and isinstance(quantity, int)


def test_step09_parse_orderhistogram_feeds_the_fallback_of_31():
    """3.1 Fallback ohne pricehistory: `sell(o) = net(hoechste Buy Order)`."""
    book = steam_client.parse_orderhistogram(ORDERHISTOGRAM_BODY)
    assert valuation.sell_from_buy_order(book.highest_buy_order_cent, REAL_VOLUME_30D) > 0


def test_step09_parse_orderhistogram_returns_none_on_failure():
    assert steam_client.parse_orderhistogram(NOT_FOUND_BODY) is None


def test_step09_parse_orderhistogram_real_fixture():
    """Gegen die echte Antwort, sobald sie vorliegt (docs/TASKS.md: Fixture offen)."""
    book = steam_client.parse_orderhistogram(_real_orderhistogram_body())
    assert book is not None
    assert isinstance(book.highest_buy_order_cent, int) and book.highest_buy_order_cent > 0
    assert isinstance(book.lowest_sell_order_cent, int) and book.lowest_sell_order_cent > 0
    assert book.highest_buy_order_cent <= book.lowest_sell_order_cent
    assert book.buy_orders and book.sell_orders
    assert book.buy_orders[0][0] == book.highest_buy_order_cent


# --- Market-Hash-Name und URLs -----------------------------------------------------------------

def test_step09_wear_names_cover_the_params_wear_bounds():
    """Die Wear-Schluessel des Clients sind genau die aus `wear_bounds`."""
    assert set(steam_client.WEAR_NAMES) == set(params.load()["wear_bounds"])


@pytest.mark.parametrize(
    ("name", "wear", "is_stattrak", "is_souvenir", "expected"),
    [
        ("AK-47 | Safari Mesh", "FT", False, False, "AK-47 | Safari Mesh (Field-Tested)"),
        ("AK-47 | Safari Mesh", "FN", False, False, "AK-47 | Safari Mesh (Factory New)"),
        ("AK-47 | Safari Mesh", "MW", False, False, "AK-47 | Safari Mesh (Minimal Wear)"),
        ("AK-47 | Safari Mesh", "WW", False, False, "AK-47 | Safari Mesh (Well-Worn)"),
        ("AK-47 | Safari Mesh", "BS", False, False, "AK-47 | Safari Mesh (Battle-Scarred)"),
        ("AK-47 | Redline", "FT", True, False, "StatTrak™ AK-47 | Redline (Field-Tested)"),
        ("AWP | Dragon Lore", "FN", False, True, "Souvenir AWP | Dragon Lore (Factory New)"),
        ("★ Bayonet", None, False, False, "★ Bayonet"),
        ("★ Bayonet", None, True, False, "StatTrak™ ★ Bayonet"),
    ],
)
def test_step09_market_hash_name(name, wear, is_stattrak, is_souvenir, expected):
    """Namensbau nach 3.1/2.3 (v7.1 #19: ohne Float-Range kein Wear-Suffix)."""
    assert steam_client.market_hash_name(name, wear, is_stattrak, is_souvenir) == expected


def test_step09_market_hash_name_rejects_unknown_wear():
    with pytest.raises(ValueError):
        steam_client.market_hash_name("AK-47 | Safari Mesh", "XX", False, False)


def test_step09_market_hash_name_rejects_stattrak_souvenir_combination():
    """Ein Item ist entweder StatTrak oder Souvenir; beides zusammen gibt es nicht."""
    with pytest.raises(ValueError):
        steam_client.market_hash_name("AWP | Dragon Lore", "FN", True, True)


def test_step09_urls_use_the_plan_endpoints():
    """Endpunktnamen aus 3.1 stehen in der URL (darauf routet auch der Transport-Fake)."""
    assert "/market/priceoverview" in steam_client.priceoverview_url(NAME_FT)
    assert "/market/pricehistory" in steam_client.pricehistory_url(NAME_FT)
    assert "/market/itemordershistogram" in steam_client.orderhistogram_url(ITEM_NAMEID)
    for url in (
        steam_client.priceoverview_url(NAME_FT),
        steam_client.pricehistory_url(NAME_FT),
        steam_client.orderhistogram_url(ITEM_NAMEID),
    ):
        assert url.startswith("https://steamcommunity.com/market/")


def _query(url):
    return parse_qs(urlsplit(url).query)


@pytest.mark.parametrize("builder", ["priceoverview_url", "pricehistory_url"])
def test_step09_name_urls_carry_appid_currency_and_quoted_name(builder):
    """appid und Waehrung kommen aus params; der Name ist prozentkodiert."""
    url = getattr(steam_client, builder)(NAME_FT)
    query = _query(url)
    assert query["appid"] == [str(APPID)]
    assert query["currency"] == [str(CURRENCY_ID)]
    assert query["market_hash_name"] == [NAME_FT]
    assert NAME_FT not in url                      # roh steht der Name nie in der URL
    assert "%7C" in url or "%7c" in url            # das Pipe-Zeichen ist kodiert


def test_step09_name_urls_quote_non_ascii_names():
    url = steam_client.pricehistory_url(NAME_VANILLA)
    assert _query(url)["market_hash_name"] == [NAME_VANILLA]
    assert "★" not in url


def test_step09_orderhistogram_url_carries_item_nameid_and_currency():
    url = steam_client.orderhistogram_url(ITEM_NAMEID)
    query = _query(url)
    assert query["item_nameid"] == [str(ITEM_NAMEID)]
    assert query["currency"] == [str(CURRENCY_ID)]


def test_step09_urls_follow_params(monkeypatch):
    """Geaenderte params.yaml wirkt sofort - keine Zahl steckt im Code."""
    _patch_params(monkeypatch, steam_appid=APPID + 1, steam_currency_id=CURRENCY_ID + 1)
    assert _query(steam_client.priceoverview_url(NAME_FT))["appid"] == [str(APPID + 1)]
    assert _query(steam_client.orderhistogram_url(ITEM_NAMEID))["currency"] == [
        str(CURRENCY_ID + 1)
    ]


def test_step09_orderhistogram_url_requires_positive_int_id():
    """Ohne echte ID gibt es keine URL (v7.1 #20: nie aus HTML raten)."""
    with pytest.raises(TypeError):
        steam_client.orderhistogram_url("176321160")
    with pytest.raises(ValueError):
        steam_client.orderhistogram_url(0)


# --- db: item_nameids (v7.1 #20) ---------------------------------------------------------------

def test_step09_db_has_the_two_new_tables(conn):
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"item_nameids", "api_cache"} <= names


def test_step09_db_item_nameid_roundtrip(conn):
    """Die ID wird persistent gehalten, mit Zeitpunkt und Quelle (v7.1 #20)."""
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, "2026-09-06T17:00:00+00:00", "manuell")
    assert db.get_item_nameid(conn, NAME_FT) == ITEM_NAMEID
    row = conn.execute(
        "SELECT market_hash_name, item_nameid, recorded_at, source FROM item_nameids"
    ).fetchone()
    assert tuple(row) == (NAME_FT, ITEM_NAMEID, "2026-09-06T17:00:00+00:00", "manuell")


def test_step09_db_item_nameid_upsert(conn):
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, "2026-09-06T17:00:00+00:00", "manuell")
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID + 1, "2026-09-07T17:00:00+00:00", "nachtrag")
    assert db.get_item_nameid(conn, NAME_FT) == ITEM_NAMEID + 1
    assert conn.execute("SELECT COUNT(*) FROM item_nameids").fetchone()[0] == 1


def test_step09_db_get_item_nameid_unknown_is_none(conn):
    assert db.get_item_nameid(conn, NAME_FT) is None


@pytest.mark.parametrize("bad_id", [0, -1])
def test_step09_db_item_nameid_must_be_positive(conn, bad_id):
    with pytest.raises((sqlite3.IntegrityError, ValueError)):
        db.set_item_nameid(conn, NAME_FT, bad_id, "2026-09-06T17:00:00+00:00", "manuell")


def test_step09_db_item_nameid_rejects_non_int(conn):
    with pytest.raises(TypeError):
        db.set_item_nameid(conn, NAME_FT, "176321160", "2026-09-06T17:00:00+00:00", "manuell")


# --- db: api_cache (v7.1 #21) ------------------------------------------------------------------

def test_step09_db_api_cache_roundtrip(conn):
    db.put_cached(
        conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT, NOW.isoformat(), PRICEOVERVIEW_BODY
    )
    cached = db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT)
    assert cached == (NOW.isoformat(), PRICEOVERVIEW_BODY)


def test_step09_db_api_cache_upsert(conn):
    endpoint = steam_client.ENDPOINT_PRICEOVERVIEW
    db.put_cached(conn, endpoint, NAME_FT, NOW.isoformat(), PRICEOVERVIEW_BODY)
    later = (NOW + datetime.timedelta(hours=2)).isoformat()
    db.put_cached(conn, endpoint, NAME_FT, later, NOT_FOUND_BODY)
    assert db.get_cached(conn, endpoint, NAME_FT) == (later, NOT_FOUND_BODY)
    assert conn.execute("SELECT COUNT(*) FROM api_cache").fetchone()[0] == 1


def test_step09_db_api_cache_is_keyed_by_endpoint_and_key(conn):
    db.put_cached(
        conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT, NOW.isoformat(), PRICEOVERVIEW_BODY
    )
    db.put_cached(
        conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT, NOW.isoformat(), PRICEHISTORY_BODY
    )
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT)[1] == (
        PRICEOVERVIEW_BODY
    )
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT)[1] == (
        PRICEHISTORY_BODY
    )
    assert conn.execute("SELECT COUNT(*) FROM api_cache").fetchone()[0] == 2


def test_step09_db_get_cached_unknown_is_none(conn):
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT) is None


def test_step09_db_cache_body_survives_unchanged(conn):
    """Der Antworttext wird unveraendert gespeichert (auch das €-Zeichen)."""
    db.put_cached(
        conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT, NOW.isoformat(), PRICEOVERVIEW_BODY
    )
    body = db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT)[1]
    assert body == PRICEOVERVIEW_BODY
    assert json.loads(body)["lowest_price"] == json.loads(PRICEOVERVIEW_BODY)["lowest_price"]


# --- Anfragebudget (3.4) -----------------------------------------------------------------------

def test_step09_budget_limit_comes_from_params():
    """3.4: `steam_rate_limit_per_min x scan_interval_min` = 600 Anfragen je Scan."""
    budget = steam_client.RequestBudget.from_params()
    assert budget.limit == BUDGET_LIMIT == 600
    assert budget.remaining == budget.limit


def test_step09_budget_limit_follows_params(monkeypatch):
    _patch_params(monkeypatch, scan_interval_min=10, steam_rate_limit_per_min=20)
    assert steam_client.RequestBudget.from_params().limit == 200


def test_step09_budget_spend_decrements_and_then_raises():
    budget = steam_client.RequestBudget(2)
    budget.spend()
    budget.spend()
    assert budget.remaining == 0
    with pytest.raises(steam_client.BudgetExhausted):
        budget.spend()


def test_step09_budget_exhausted_is_a_runtime_error():
    assert issubclass(steam_client.BudgetExhausted, RuntimeError)


def test_step09_gate_scan_stops_at_the_request_budget(conn, clock):
    """3.4: das Budget je Scan wird eingehalten; danach keine Anfrage mehr."""
    transport = _Transport(default=PRICEOVERVIEW_BODY)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    for index in range(budget.limit):
        assert client.priceoverview(f"Skin {index} (Field-Tested)") is not None
    assert transport.count == BUDGET_LIMIT
    with pytest.raises(steam_client.BudgetExhausted):
        client.priceoverview("Skin 600 (Field-Tested)")
    assert transport.count == BUDGET_LIMIT


# --- SteamClient: Cache und TTL ----------------------------------------------------------------

def test_step09_client_first_call_requests_once_and_caches(conn, clock):
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY})
    client = _client(conn, transport, clock)
    overview = client.priceoverview(NAME_FT)
    assert overview.lowest_price_cent == 8
    assert transport.count == 1
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT) == (
        NOW.isoformat(),
        PRICEOVERVIEW_BODY,
    )


def test_step09_client_second_call_within_ttl_makes_no_request(conn, clock):
    """v7.1 #21: frischer Cache-Treffer aus der DB, keine Anfrage."""
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY})
    client = _client(conn, transport, clock)
    first = client.priceoverview(NAME_FT)
    clock.advance(minutes=TTL_MIN[steam_client.ENDPOINT_PRICEOVERVIEW] - 1)
    second = client.priceoverview(NAME_FT)
    assert transport.count == 1
    assert second == first


def test_step09_client_cache_hit_costs_no_budget(conn, clock):
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY})
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    client.priceoverview(NAME_FT)
    remaining = budget.remaining
    client.priceoverview(NAME_FT)
    assert budget.remaining == remaining
    assert transport.count == 1


def test_step09_client_refetches_at_the_ttl_boundary(conn, clock):
    """Entscheidung 12: genau auf der TTL-Grenze wird neu geholt (pessimistisch)."""
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY})
    client = _client(conn, transport, clock)
    client.priceoverview(NAME_FT)
    clock.advance(minutes=TTL_MIN[steam_client.ENDPOINT_PRICEOVERVIEW])
    client.priceoverview(NAME_FT)
    assert transport.count == 2
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT)[0] == (
        clock.value.isoformat()
    )


def test_step09_client_ttl_is_per_endpoint_from_params(conn, clock, monkeypatch):
    """3.1: je Endpunkt eine eigene TTL aus `price_cache_ttl_min`."""
    ttl = {
        steam_client.ENDPOINT_PRICEOVERVIEW: 1,
        steam_client.ENDPOINT_PRICEHISTORY: TTL_MIN[steam_client.ENDPOINT_PRICEHISTORY],
        steam_client.ENDPOINT_ORDERHISTOGRAM: TTL_MIN[steam_client.ENDPOINT_ORDERHISTOGRAM],
    }
    _patch_params(monkeypatch, price_cache_ttl_min=ttl)
    transport = _Transport(
        {
            steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY,
            steam_client.ENDPOINT_PRICEHISTORY: PRICEHISTORY_BODY,
        }
    )
    client = _client(conn, transport, clock)
    client.priceoverview(NAME_FT)
    client.pricehistory(NAME_FT)
    clock.advance(minutes=1)
    client.priceoverview(NAME_FT)      # TTL 1 min abgelaufen -> neue Anfrage
    client.pricehistory(NAME_FT)       # TTL 24 h -> Cache
    assert transport.count == 3


def test_step09_client_uses_a_cache_row_from_an_earlier_scan(conn, clock):
    """Der Cache liegt in der DB und gilt ueber Scans hinweg (v7.1 #21)."""
    db.put_cached(
        conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT, NOW.isoformat(), PRICEOVERVIEW_BODY
    )
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: PRICEOVERVIEW_BODY})
    client = _client(conn, transport, clock)
    assert client.priceoverview(NAME_FT).median_price_cent == 9
    assert transport.count == 0


def test_step09_client_requires_aware_clock(conn):
    """Entscheidung 14: naive Zeit -> ValueError, keine geratene Zeitzone."""
    transport = _Transport(default=PRICEOVERVIEW_BODY)
    client = _client(conn, transport, lambda: NOW_NAIVE)
    with pytest.raises(ValueError):
        client.priceoverview(NAME_FT)


# --- SteamClient: item_nameid und Session-Cookie -----------------------------------------------

def test_step09_client_orderhistogram_without_nameid_makes_no_request(conn, clock):
    """v7.1 #20: ohne bekannte `item_nameid` keine Anfrage; der Skin faellt heraus."""
    transport = _Transport(default=ORDERHISTOGRAM_BODY)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    assert client.orderhistogram(NAME_FT) is None
    assert transport.count == 0
    assert budget.remaining == budget.limit
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM)] == (
        steam_client.REASON_NO_NAMEID
    )


def test_step09_client_orderhistogram_with_nameid_uses_the_id(conn, clock):
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, NOW.isoformat(), "manuell")
    transport = _Transport({steam_client.ENDPOINT_ORDERHISTOGRAM: ORDERHISTOGRAM_BODY})
    client = _client(conn, transport, clock)
    book = client.orderhistogram(NAME_FT)
    assert book.highest_buy_order_cent == 8
    assert transport.count == 1
    assert _query(transport.calls[0])["item_nameid"] == [str(ITEM_NAMEID)]
    assert (NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM) not in client.unavailable


def test_step09_client_never_derives_the_nameid_from_html(conn, clock):
    """v7.1 #20: die ID kommt nur aus der DB - kein Fallback ueber eine Listing-Seite."""
    source = inspect.getsource(steam_client)
    assert "Market_LoadOrderSpread" not in source
    assert "get_item_nameid" in source
    transport = _Transport(default=ORDERHISTOGRAM_BODY)
    client = _client(conn, transport, clock)
    assert client.orderhistogram(NAME_FT) is None
    assert transport.count == 0


def test_step09_client_pricehistory_without_cookie_makes_no_request(conn, clock):
    """3.1: pricehistory braucht ein Session-Cookie (separates Konto)."""
    transport = _Transport(default=PRICEHISTORY_BODY)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget, session_cookie=None)
    assert client.pricehistory(NAME_FT) is None
    assert transport.count == 0
    assert budget.remaining == budget.limit
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY)] == (
        steam_client.REASON_NO_COOKIE
    )


def test_step09_client_pricehistory_with_cookie_parses_the_real_fixture(conn, clock):
    transport = _Transport({steam_client.ENDPOINT_PRICEHISTORY: PRICEHISTORY_BODY})
    client = _client(conn, transport, clock)
    points = client.pricehistory(NAME_FT)
    assert len(points) == REAL_POINT_COUNT
    assert transport.count == 1


# --- SteamClient: Fehlerfaelle -----------------------------------------------------------------

def test_step09_client_unsuccessful_response_is_not_cached(conn, clock):
    """Entscheidung 17: `success` false wird nicht gecacht; das Budget ist verbraucht."""
    transport = _Transport({steam_client.ENDPOINT_PRICEOVERVIEW: NOT_FOUND_BODY})
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    assert client.priceoverview(NAME_FT) is None
    assert budget.remaining == budget.limit - 1
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEOVERVIEW)] == (
        steam_client.REASON_NOT_SUCCESSFUL
    )


def test_step09_client_transport_error_does_not_abort_the_scan(conn, clock):
    """Ein Netzfehler beendet den Scan nicht; der Skin wird als nicht verfuegbar vermerkt."""
    transport = _Transport(default=OSError("Verbindung abgebrochen"))
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    assert client.priceoverview(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEOVERVIEW)] == (
        steam_client.REASON_TRANSPORT_ERROR
    )
    assert budget.remaining == budget.limit - 1
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEOVERVIEW, NAME_FT) is None
    assert transport.count == 1


def test_step09_client_budget_exhausted_is_not_swallowed(conn, clock):
    """BudgetExhausted beendet den Scan (3.4) - es ist kein Grund in `unavailable`."""
    transport = _Transport(default=PRICEOVERVIEW_BODY)
    client = _client(conn, transport, clock, steam_client.RequestBudget(0))
    with pytest.raises(steam_client.BudgetExhausted):
        client.priceoverview(NAME_FT)
    assert transport.count == 0
    assert client.unavailable == {}


def test_step09_client_unavailable_starts_empty(conn, clock):
    client = _client(conn, _Transport(default=PRICEOVERVIEW_BODY), clock)
    assert client.unavailable == {}


# --- SteamClient: price_info -------------------------------------------------------------------

def _price_info_client(conn, clock, cookie="steamLoginSecure=fake"):
    db.set_item_nameid(conn, NAME_FT, ITEM_NAMEID, NOW.isoformat(), "manuell")
    transport = _Transport(
        {
            steam_client.ENDPOINT_PRICEHISTORY: PRICEHISTORY_BODY,
            steam_client.ENDPOINT_ORDERHISTOGRAM: ORDERHISTOGRAM_BODY,
        }
    )
    return _client(conn, transport, clock, session_cookie=cookie), transport


def test_step09_gate_price_info_combines_history_and_orders(conn, clock):
    """3.1: P25 und Volumen aus pricehistory, hoechste Buy Order aus itemordershistogram."""
    client, transport = _price_info_client(conn, clock)
    info = client.price_info(NAME_FT)
    assert isinstance(info, search.PriceInfo)
    assert info.p25_cent == REAL_P25
    assert info.volume_30d == REAL_VOLUME_30D
    assert info.highest_buy_order_cent == 8
    assert transport.count == 2


def test_step09_price_info_without_history_has_no_p25(conn, clock):
    """Ohne pricehistory bleibt `p25_cent` None - der Fallback ist Sache von valuation/search."""
    client, _ = _price_info_client(conn, clock, cookie=None)
    info = client.price_info(NAME_FT)
    assert info.p25_cent is None
    assert info.volume_30d == 0
    assert info.highest_buy_order_cent == 8
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY)] == (
        steam_client.REASON_NO_COOKIE
    )


def test_step09_price_info_without_nameid_has_no_buy_order(conn, clock):
    """Ohne `item_nameid` gibt es keine Buy Order (v7.1 #20)."""
    transport = _Transport({steam_client.ENDPOINT_PRICEHISTORY: PRICEHISTORY_BODY})
    client = _client(conn, transport, clock)
    info = client.price_info(NAME_FT)
    assert info.p25_cent == REAL_P25
    assert info.highest_buy_order_cent is None
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM)] == (
        steam_client.REASON_NO_NAMEID
    )


def test_step09_price_info_uses_the_cache_on_the_second_scan(conn, clock):
    client, transport = _price_info_client(conn, clock)
    client.price_info(NAME_FT)
    client.price_info(NAME_FT)
    assert transport.count == 2


# --- Echter Transport (nur Existenz; conftest sperrt das Netz) ---------------------------------

def test_step09_urllib_transport_exists_and_is_callable():
    transport = steam_client.urllib_transport()
    assert callable(transport)
    assert callable(steam_client.urllib_transport("steamLoginSecure=fake"))


def test_step09_urllib_transport_really_needs_the_network():
    """conftest.py sperrt Sockets: der echte Transport meldet RuntimeError statt zu liefern."""
    transport = steam_client.urllib_transport()
    with pytest.raises(RuntimeError):
        transport(steam_client.priceoverview_url(NAME_FT))
