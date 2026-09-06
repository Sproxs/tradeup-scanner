"""Schritt 10 - Gate-Test Float-Aufloesung ueber die Steam-Listing-Seite.

Spezifikation: docs/PLAN.md 1.3, Aenderungsprotokoll v7.1 #22, 3.4, 3.2 Weg B1.

Plan-Wortlaut, der hier geprueft wird:

1.3 "Float-Aufloesung je Listing":

    listings: listing_id, marketplace, skin_id, price, inspect_link, float (Text, nullable),
              paintseed, resolved_at, seen_at, gone_at

    "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."
    "Reihenfolge: Preisfilter (`price <= C_max / n`) -> Float-Aufloesung -> Simulation."
    "`float` als Text der Originalquelle, Umwandlung in float64 erst in der Engine."
    "v7.1 #22: Steam-Listings werden ueber das SSR-JSON der Listing-Seite aufgeloest
    (Beta-Market), nicht ueber den CSFloat-Inspect-Endpoint (lehnt Bots ab)."

Aenderungsprotokoll v7.1 #22 (Nutzerentscheidung 07.09.2026), vollstaendig:

    "1.3: Float-Aufloesung ueber die Steam-Market-Listing-Seite (Beta) statt
    CSFloat-Inspect-Endpoint: Die Seite `market/listings/730/<market_hash_name>` (leitet auf
    die Gruppen-URL `G...` weiter, `?start=&count=`) liefert ohne Login in
    `window.SSR.renderContext` (JSON) je Listing `listingid`, `assetid`, Preis und Gebuehr in
    Cent (`unPrice`, `unFee`), `description.market_hash_name` sowie `asset_properties` mit
    Paintseed und Wear (`float_value`, Originaltext). Die CSFloat-Inspect-API lehnt Bots ab
    (429, 06.09.2026, Fixture `inspect_error_bots_not_allowed.json`); ein GC-Client ist nicht
    vorgesehen. Regeln: `float_value` wird als Originaltext uebernommen (nie gerundet);
    Listing ohne `float_value` bleibt `float_unknown`; ein Parse-Fehler macht die gesamte
    Seite unbrauchbar (kein Listing der Seite ist Kandidat). Property-IDs werden aus dem in
    der Seite gelieferten `AssetPropertySchema` bestimmt, nicht hart kodiert. Offen: Filter je
    Wear-Stufe; bis dahin werden Seiten in Preisreihenfolge gelesen, Anfragebudget nach 3.4
    ('Listing-Seiten'), Cache-TTL `price_cache_ttl_min.listings`."

3.4 "Anfragebudget und Universum": "... Rest fuer Listing-Seiten und `pricehistory`-Nachladen."

3.2 Weg B1: "C_in = Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings mit
norm <= Float-Budget." Der Kaeuferpreis ist auf der Seite `unPrice + unFee`.

Gate aus docs/TASKS.md Zeile 17: "Reale Listing-Seite: 20 Listings mit Float-Originaltext,
Preis/Gebuehr in Cent, listingid/assetid; Listing ohne `float_value` bleibt unbrauchbar;
Parse-Fehler -> Seite unbrauchbar; Property-IDs aus `AssetPropertySchema`; Budget/Cache wie
Schritt 9."

Kein Netzwerk (CLAUDE.md): der Client bekommt seinen Transport injiziert
(`Callable[[str], str]`, URL -> Antworttext, Konvention aus Schritt 9); alle Antworttexte
kommen aus `tests/fixtures/`. Der echte `urllib`-Transport aus `steam_client` wird nur auf
Existenz geprueft und einmal unter der Socket-Sperre aufgerufen.

Struktur der realen Fixture `steam_listing_page_ak47_safari_mesh.html` (5,4 MB, real
abgerufen 2026-09-07 00:49 UTC, Gruppen-URL `G180720483004`, ohne Login), offline verifiziert:

    <script> ... window.SSR.renderContext=JSON.parse("<JS-Stringliteral>"); </script>
    -> Literal mit `json.JSONDecoder().raw_decode` als JSON-String lesen
    -> `json.loads(..., parse_float=str)` -> Dict mit `queryData` (JSON-Text)
    -> `json.loads(..., parse_float=str)` -> {"queries": [{"queryKey": [...], "state": {...}}]}
    -> queryKey ["market_item_search", {...}] -> state.data.pages[0]
       = {"more": true, "start": 0, "total_count": 33936, "listings": [20 Stueck], "facets": []}
    -> queryKey ["AssetPropertySchema", 730, "english"] -> state.data.property_schemas

Befund `AssetPropertySchema` (7 Eintraege, `id` / `name` / `localized_label`):

    1 #attr_set_item_texture_seed     "Pattern Template"       (int_value)   <- Paintseed
    2 #attr_set_item_texture_wear     "Wear Rating"            (float_value) <- Wear
    3 #attr_keychain_slot_seed        "Charm Template"
    4 #attr_sticker_slot_wear         "Sticker Scrape Level"
    5 #attr_custom_name_attr          "Name Tag"
    6 #attr_econ_action_preview       "Item Certificate"       (string_value)
    7 #attr_set_item_texture_prefab   "Finish Catalog"

Die Seite mischt Wear-Stufen (1x Well-Worn, 19x Field-Tested), weil sie die Gruppenseite des
Buckets ist; der Filter je Wear ist im Plan offen (#22).

Entscheidungen des Teamleiters (verbindlich fuer Schritt 10):

1. params.yaml bekommt unter `price_cache_ttl_min` den Eintrag `listings: 10` (Listing-Seiten,
   v7.1 #22, gleiche Frische wie `orderhistogram`).
   BEFUND: `tests/test_step09_steam_client.py::test_step09_params_have_budget_and_ttl_keys`
   verlangt `set(price_cache_ttl_min) == {priceoverview, pricehistory, orderhistogram}`
   (exakt drei). Der Eintrag wurde deshalb NICHT ergaenzt; der Teamleiter entscheidet
   (Bericht Schritt 10). `test_step10_params_have_listings_ttl` ist das Gate dafuer, alle
   uebrigen Tests dieses Moduls patchen die TTL-Tabelle und haengen nicht an der Datei.
2. API-Umfang (unten). Abweichungen sind bei den Entscheidungen 12-15 begruendet.
3. Kein Netzwerk: Transport injiziert; `steam_client.urllib_transport()` nur Existenzpruefung.

Festgelegte oeffentliche API von `src/tradeup/steam_listings.py`:

    ENDPOINT_LISTINGS: str = "listings"      # zugleich Schluessel in `price_cache_ttl_min`
    MARKET_STEAM: str = "steam"              # `listings.marketplace` (1.3)
    REASON_TRANSPORT_ERROR / REASON_PARSE_ERROR: str   # Gruende in `unavailable`

    class ListingPageError(ValueError)
    listing_page_url(market_hash_name: str, start: int, count: int | None = None) -> str
    extract_render_context(html: str) -> dict
    extract_query_data(html: str) -> dict
    @dataclass(frozen=True) PropertyIds(wear: int, paintseed: int)
    property_ids(query_data: dict) -> PropertyIds
    @dataclass(frozen=True) MarketListing(listing_id, asset_id, market_hash_name,
        buyer_price_cent, seller_price_cent, fee_cent, currency_id, float_text, paintseed,
        inspect_link)
    @dataclass(frozen=True) ListingPage(start: int, total_count: int, more: bool,
        listings: tuple[MarketListing, ...])
    parse_listing_page(html: str) -> ListingPage
    usable(listing: MarketListing) -> bool
    to_search_listing(listing: MarketListing, skin_id: str) -> search.SteamListing
    to_db_listing(listing: MarketListing, skin_id: str, seen_at: str) -> db.Listing
    class ListingsClient:
        ListingsClient(conn, transport, now, budget)
        .unavailable: dict[tuple[str, str], str]     # (market_hash_name, endpoint) -> Grund
        .fetch_page(market_hash_name, start=0, count=None) -> ListingPage | None
        .iter_listings(market_hash_name, max_pages, count=None) -> Iterator[MarketListing]
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Entscheidungen dieses Tests (pessimistisch, CLAUDE.md; Ergaenzung zu 1.-3.):

4.  Wear- und Paintseed-Property werden ueber den sprachunabhaengigen `name` des Schemas
    gefunden (`#attr_set_item_texture_wear`, `#attr_set_item_texture_seed`), nicht ueber
    `localized_label`: das Label haengt an der Sprache im queryKey
    (`["AssetPropertySchema", 730, "english"]`) und waere bei einem deutschen Abruf anders.
    Fehlt einer der beiden Eintraege, ist die ganze Seite unbrauchbar (#22: Parse-Fehler).
5.  `float_value` ist der Originaltext: JSON-Zahlen werden mit `parse_float=str` gelesen und
    nie gerundet. Die Seite rendert daneben einen auf 9 Nachkommastellen **gerundeten** Wert
    ("0,381399333"); bei allen 20 Listings der Fixture verliert diese Anzeige Stellen. Der
    Vergleich Text gegen Anzeige laeuft deshalb ueber `Decimal(...).quantize(9)` und nicht
    ueber einen Praefix (Praefixvergleich schlaegt bei 8 der 20 Listings fehl - z. B.
    0.28118959069252014 wird zu 0,281189591 gerundet).
6.  Ein `float_value`, das als JSON-Ganzzahl kommt (`0` statt `0.0`), ist der Originaltext
    "0" und ein gueltiger Float - kein Parse-Fehler, kein `None`.
7.  `eCurrency` muss `steam_currency_id` aus params.yaml sein; jede andere Waehrung ist ein
    `ListingPageError` (Preise einer fremden Waehrung umzurechnen waere eine Schaetzung).
8.  Geld: `seller_price_cent = unPrice`, `fee_cent = unFee`,
    `buyer_price_cent = unPrice + unFee` (3.2 B1: Kaeuferpreis). Die Invariante
    `buyer == seller + fee` prueft `MarketListing` selbst; `bool`/`float` an einer Geldstelle
    ist ein TypeError (CLAUDE.md).
9.  `usable(listing)` = `float_text is not None` (1.3: "Kein Listing ohne `float` gilt als
    Input-Kandidat"). Ein Listing ohne Wear-Property bleibt `float_unknown` und faellt in
    `db.candidate_listings` heraus.
10. Ein Parse-Fehler macht die ganze Seite unbrauchbar (#22): kein Listing wird
    zurueckgegeben, `parse_listing_page` wirft `ListingPageError`, der Client liefert `None`
    und vermerkt den Grund - er raet nichts.
11. `resolved_at` = `seen_at`, wenn ein Float da ist, sonst `None`: die Seite liefert Preis
    und Float in derselben Antwort.
12. Abweichung vom API-Vorschlag: `MarketListing` traegt `inspect_link` als eigenes Feld,
    `to_db_listing` bekommt keinen `inspect_link`-Parameter. Grund: die Seite liefert den
    Link je Listing als Vorlage `description.actions[0].link` =
    "steam://run/730//+csgo_econ_action_preview%20%propid:6%"; der Platzhalter `%propid:N%`
    wird durch den `string_value` der Property N aus **diesem** Listing ersetzt (Property 6 =
    `#attr_econ_action_preview`). Das ergibt genau die Linkform, die der Nutzer fuer A8
    aufgezeichnet hat. Ein von aussen gereichter Link waere ein geratener Wert.
    Bleibt ein Platzhalter unaufloesbar oder fehlt die Aktion, ist `inspect_link` der leere
    String ("" statt eines falschen Links; `db.Listing.inspect_link` ist NOT NULL).
13. Abweichung vom API-Vorschlag: `listing_page_url` und `fetch_page` nehmen `count` optional
    (`None` = kein `count` in der URL, Steam entscheidet die Seitengroesse). Es gibt keine
    Default-Seitengroesse im Modul, weil dafuer eine Zahl noetig waere, die nicht in
    params.yaml steht (CLAUDE.md). Die Seitengroesse zum Weiterblaettern kommt aus der
    Antwort (`page.start + len(page.listings)`), nie aus einem Literal.
14. `iter_listings(name, max_pages, count=None)` folgt `more`/`start`, bricht ab bei
    `more == False`, bei `max_pages` Seiten, bei einer unbrauchbaren Seite (`None`) und bei
    einer Seite ohne Listings (kein Fortschritt -> keine Endlosschleife).
15. Cache/Budget wie Schritt 9 (v7.1 #21, 3.4): Cache-Endpunkt `ENDPOINT_LISTINGS`,
    Schluessel `f"{name}|{start}|{count}"`, TTL `price_cache_ttl_min["listings"]`, frischer
    Treffer kostet kein Budget, `budget.spend()` vor dem Transport, `BudgetExhausted` wird
    nicht geschluckt. `unavailable` wird unter dem Market-Hash-Name (nicht unter dem
    Cache-Schluessel) gefuehrt, damit die Universumsauswahl den Skin sieht.
16. Im Modul steht keine Zahl ausser 0 und 1 (strukturelle Indizes/Schrittweiten): weder die
    appid noch eine Property-ID noch eine Seitengroesse. Geprueft ueber den AST des Moduls.

Beruehrte Annahme aus Anhang A: A8 ("Steam-Float == In-Game-Float") bleibt offen - dieser
Test prueft nur, dass der Originaltext der Seite unveraendert durchgereicht wird.
"""
import ast
import copy
import datetime
import inspect
import json
import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import db, floatcalc, params, search, steam_client, steam_listings

UTC = datetime.UTC
FIXTURES = Path(__file__).parent / "fixtures"
PAGE_FILE = FIXTURES / "steam_listing_page_ak47_safari_mesh.html"

_P = params.load()
APPID = int(_P["steam_appid"])
CURRENCY_ID = int(_P["steam_currency_id"])
TTL_MIN = dict(_P["price_cache_ttl_min"])
# Solange Entscheidung 1 offen ist: TTL der Listing-Seiten = TTL des orderhistogram.
LISTINGS_TTL_MIN = int(
    TTL_MIN.get(steam_listings.ENDPOINT_LISTINGS, TTL_MIN[steam_client.ENDPOINT_ORDERHISTOGRAM])
)

# Zeitpunkt des Scans: kurz nach dem Abruf der Fixture (2026-09-07 00:49 UTC).
NOW = datetime.datetime(2026, 9, 7, 1, tzinfo=UTC)

GROUP_NAME = "AK-47 | Safari Mesh"
SKIN_ID = "skin-430436880a99"          # ByMykel-Id aus tests/fixtures/skins_snapshot.json

# Sollwerte der realen Seite (offline aus der Fixture gelesen):
PAGE_START = 0
PAGE_TOTAL_COUNT = 33936
PAGE_MORE = True
PAGE_SIZE = 20

# (listingid, assetid, unPrice, unFee, float_value, paintseed, market_hash_name)
EXPECTED = [
    ("550156101507232724", "17398311439", 6, 2, "0.38139933347702026", 786,
     "AK-47 | Safari Mesh (Well-Worn)"),
    ("524260403648307003", "53446822493", 7, 2, "0.3291664123535156", 479,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("528764003282685758", "53111909335", 7, 2, "0.16149555146694183", 362,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("552407901326157500", "47373513482", 7, 2, "0.35912150144577026", 348,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561062031", "53566707299", 7, 2, "0.3732738494873047", 145,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561089823", "53566657995", 7, 2, "0.28118959069252014", 512,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561061923", "53566707848", 7, 2, "0.3782438039779663", 501,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561083811", "53566675901", 7, 2, "0.37518396973609924", 611,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561074199", "53566684634", 7, 2, "0.24727168679237366", 603,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561081759", "53566683060", 7, 2, "0.25607597827911377", 982,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561063003", "53566702464", 7, 2, "0.29445308446884155", 766,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561064983", "53566696637", 7, 2, "0.3718351423740387", 814,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561065955", "53566692567", 7, 2, "0.322255939245224", 650,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561064407", "53566698325", 7, 2, "0.246175155043602", 219,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561065523", "53566693095", 7, 2, "0.2525269389152527", 23,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561066639", "53566692005", 7, 2, "0.29607313871383667", 37,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561063975", "53566700841", 7, 2, "0.2763669788837433", 895,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561065163", "53566696131", 7, 2, "0.356655478477478", 174,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561066315", "53566692469", 7, 2, "0.3502277135848999", 599,
     "AK-47 | Safari Mesh (Field-Tested)"),
    ("525386303561062895", "53566702837", 7, 2, "0.3712308704853058", 428,
     "AK-47 | Safari Mesh (Field-Tested)"),
]

FIRST_INSPECT_LINK = (
    "steam://run/730//+csgo_econ_action_preview%20"
    "AABA257E3E42EAB2AD8AE282A89AAE926C27275CA9EA38ACC8AFA2AABA4FB7C8AFA2ABBA63B6C8A0A2A8BA"
    "50B7B761C1B595C8AFA2A9BA54B0C2A2DAAEFF52B3FF"
)

# Property-Ids und Schema-Namen der Fixture (Befund oben):
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1
WEAR_PROPERTY_NAME = "#attr_set_item_texture_wear"
SEED_PROPERTY_NAME = "#attr_set_item_texture_seed"
CERT_PROPERTY_ID = 6

# Float-Range von AK-47 | Safari Mesh aus tests/fixtures/skins_snapshot.json (ByMykel,
# Originaltext der Quelle): min 0.06, max 0.8.
RANGE_MIN = "0.06"
RANGE_MAX = "0.8"

# Anzeige der Seite: "Wear Rating<!-- -->: <span ...>0,381399333</span>" (9 Nachkommastellen,
# gerundet - Entscheidung 5).
RENDERED_WEAR = re.compile(r"Wear Rating<!-- -->: <span[^>]*>([0-9.,]+)</span>")
RENDERED_SEED = re.compile(r"Pattern Template<!-- -->: <span[^>]*>([0-9.,]+)</span>")
RENDER_DIGITS = Decimal("1.000000000")

MARKER = "window.SSR.renderContext=JSON.parse("


# --- Fixture-Zugriff ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page_html():
    """Reale Listing-Seite; 5,4 MB, deshalb einmal je Modul (CLAUDE.md: nie live)."""
    return PAGE_FILE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def query_data(page_html):
    return steam_listings.extract_query_data(page_html)


@pytest.fixture(scope="module")
def page(page_html):
    return steam_listings.parse_listing_page(page_html)


# --- Testdoubles und Helfer --------------------------------------------------------------------

def _wrap_text(query_data_text):
    """Minimale HTML-Huelle in der Form der echten Seite: renderContext als JS-Stringliteral."""
    literal = json.dumps(json.dumps({"queryData": query_data_text}))
    return f"<html><body><script>window.SSR={{}};{MARKER}{literal}); </script></body></html>"


def _wrap(query_data):
    return _wrap_text(json.dumps(query_data))


def _market_query(query_data):
    for query in query_data["queries"]:
        if query["queryKey"][0] == "market_item_search":
            return query
    raise AssertionError("market_item_search fehlt in der Fixture")


def _schema_query(query_data):
    for query in query_data["queries"]:
        if query["queryKey"][0] == "AssetPropertySchema":
            return query
    raise AssertionError("AssetPropertySchema fehlt in der Fixture")


def _page_dict(query_data):
    return _market_query(query_data)["state"]["data"]["pages"][0]


def _with_page(query_data, page_dict):
    """Kopie des Query-Data mit genau einer Seite."""
    copied = copy.deepcopy(query_data)
    _market_query(copied)["state"]["data"]["pages"] = [page_dict]
    return copied


def _sub_page(query_data, start, listings, more):
    page_dict = copy.deepcopy(_page_dict(query_data))
    page_dict["start"] = start
    page_dict["listings"] = copy.deepcopy(listings)
    page_dict["more"] = more
    page_dict["total_count"] = PAGE_TOTAL_COUNT
    return page_dict


class _Clock:
    def __init__(self, value=NOW):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, **kwargs):
        self.value = self.value + datetime.timedelta(**kwargs)


class _Transport:
    """Transport-Fake mit Zaehler: URL -> Antworttext (Konvention aus Schritt 9)."""

    def __init__(self, body=None, by_start=None):
        self.body = body
        self.by_start = dict(by_start or {})
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        if self.by_start:
            start = int(parse_qs(urlsplit(url).query)["start"][0])
            return self.by_start[start]
        if isinstance(self.body, BaseException):
            raise self.body
        if self.body is None:
            raise AssertionError(f"Transport-Fake hat keine Antwort fuer {url}")
        return self.body


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step09_steam_client.py)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(steam_listings, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


def _patch_ttl(monkeypatch, minutes=None):
    """TTL-Tabelle mit Eintrag `listings` (Entscheidung 1 ist noch offen)."""
    ttl = dict(TTL_MIN)
    ttl[steam_listings.ENDPOINT_LISTINGS] = LISTINGS_TTL_MIN if minutes is None else minutes
    return _patch_params(monkeypatch, price_cache_ttl_min=ttl)


@pytest.fixture
def conn():
    return db.connect()


@pytest.fixture
def clock():
    return _Clock()


@pytest.fixture
def ttl(monkeypatch):
    _patch_ttl(monkeypatch)
    return LISTINGS_TTL_MIN


def _client(conn, transport, clock, budget=None):
    return steam_listings.ListingsClient(
        conn,
        transport,
        clock,
        budget if budget is not None else steam_client.RequestBudget.from_params(),
    )


def _cache_key(name, start, count):
    return f"{name}|{start}|{count}"


# --- params und Modulzugriff -------------------------------------------------------------------

def test_step10_params_have_listings_ttl():
    """v7.1 #22: Cache-TTL der Listing-Seiten steht als `price_cache_ttl_min.listings`.

    Gate zu Entscheidung 1 des Teamleiters: der Eintrag fehlt noch, weil
    `test_step09_params_have_budget_and_ttl_keys` genau drei Schluessel verlangt.
    """
    ttl = params.load()["price_cache_ttl_min"]
    assert steam_listings.ENDPOINT_LISTINGS in ttl, "params.yaml: price_cache_ttl_min.listings"
    assert isinstance(ttl[steam_listings.ENDPOINT_LISTINGS], int)
    assert ttl[steam_listings.ENDPOINT_LISTINGS] > 0


def test_step10_params_function_returns_current_params():
    assert steam_listings._params() == params.load()


def test_step10_module_holds_no_number_of_its_own():
    """CLAUDE.md/Entscheidung 16: nur 0 und 1 als strukturelle Zahlen, sonst nichts."""
    source = inspect.getsource(steam_listings)
    numbers = {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    }
    assert numbers <= {0, 1}, f"Zahlen im Modul: {sorted(numbers - {0, 1})}"
    assert str(APPID) not in source
    assert "_params" in source


def test_step10_endpoint_and_marketplace_names():
    """Endpunktname = Schluessel der TTL-Tabelle; `marketplace` fuellt `listings` (1.3)."""
    assert steam_listings.ENDPOINT_LISTINGS == "listings"
    assert steam_listings.MARKET_STEAM == "steam"


# --- URL (v7.1 #22) ----------------------------------------------------------------------------

def test_step10_listing_page_url_uses_appid_and_quoted_name():
    """#22: `market/listings/730/<market_hash_name>`; appid aus params, Name prozentkodiert."""
    url = steam_listings.listing_page_url(EXPECTED[0][6], PAGE_START)
    parts = urlsplit(url)
    assert parts.scheme == "https"
    assert parts.netloc == "steamcommunity.com"
    assert parts.path == f"/market/listings/{APPID}/AK-47%20%7C%20Safari%20Mesh%20%28Well-Worn%29"
    assert " " not in url and "|" not in url


def test_step10_listing_page_url_carries_start_and_count():
    """#22: `?start=&count=`; ohne `count` steht kein `count` in der URL (Entscheidung 13)."""
    query = parse_qs(urlsplit(steam_listings.listing_page_url(GROUP_NAME, 20, 20)).query)
    assert query["start"] == ["20"]
    assert query["count"] == ["20"]
    without = parse_qs(urlsplit(steam_listings.listing_page_url(GROUP_NAME, 0)).query)
    assert without["start"] == ["0"]
    assert "count" not in without


def test_step10_listing_page_url_follows_the_appid_from_params(monkeypatch):
    _patch_params(monkeypatch, steam_appid=440)
    assert urlsplit(steam_listings.listing_page_url(GROUP_NAME, 0)).path.startswith(
        "/market/listings/440/"
    )


def test_step10_listing_page_url_rejects_a_negative_start():
    with pytest.raises(ValueError):
        steam_listings.listing_page_url(GROUP_NAME, -1)


# --- SSR-JSON aus der Seite --------------------------------------------------------------------

def test_step10_extract_render_context_reads_the_ssr_json(page_html):
    context = steam_listings.extract_render_context(page_html)
    assert isinstance(context, dict)
    assert "queryData" in context and "localizationSettings" in context


def test_step10_extract_query_data_returns_the_queries(query_data):
    keys = [query["queryKey"][0] for query in query_data["queries"]]
    assert "market_item_search" in keys
    assert "AssetPropertySchema" in keys


def test_step10_extract_query_data_keeps_floats_as_text(query_data):
    """Entscheidung 5: `parse_float=str`; Ganzzahlen bleiben Ganzzahlen (`propertyid`, Cent)."""
    first = _page_dict(query_data)["listings"][0]
    assert type(first["unPrice"]) is int
    assert type(first["eCurrency"]) is int
    props = {prop["propertyid"]: prop for prop in first["asset"]["asset_properties"]}
    assert type(props[WEAR_PROPERTY_ID]["float_value"]) is str
    assert props[WEAR_PROPERTY_ID]["float_value"] == EXPECTED[0][4]
    assert props[SEED_PROPERTY_ID]["int_value"] == str(EXPECTED[0][5])


def test_step10_extract_without_marker_raises():
    """#22: ohne `window.SSR.renderContext` ist die Seite unbrauchbar, nicht leer."""
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context("<html><body>kein SSR</body></html>")


def test_step10_extract_with_broken_literal_raises():
    html = f'<html><script>{MARKER}"{{kaputt"); </script></html>'
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(html)


def test_step10_extract_with_unterminated_literal_raises():
    html = f'<html><script>{MARKER}"unbeendet</script></html>'
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(html)


def test_step10_page_without_market_item_search_is_unusable(query_data):
    """#22: fehlt die Suchantwort, ist die ganze Seite unbrauchbar."""
    stripped = copy.deepcopy(query_data)
    stripped["queries"] = [
        query for query in stripped["queries"] if query["queryKey"][0] != "market_item_search"
    ]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listing_page(_wrap(stripped))


# --- Property-Ids aus dem AssetPropertySchema (#22) --------------------------------------------

def test_step10_property_ids_come_from_the_page_schema(query_data):
    """#22: Ids aus dem Schema der Seite; in der Fixture Wear = 2, Paintseed = 1."""
    ids = steam_listings.property_ids(query_data)
    assert (ids.wear, ids.paintseed) == (WEAR_PROPERTY_ID, SEED_PROPERTY_ID)
    schema = {
        entry["id"]: entry
        for entry in _schema_query(query_data)["state"]["data"]["property_schemas"]
    }
    assert schema[ids.wear]["name"] == WEAR_PROPERTY_NAME
    assert schema[ids.wear]["localized_label"] == "Wear Rating"
    assert schema[ids.paintseed]["name"] == SEED_PROPERTY_NAME
    assert schema[ids.paintseed]["localized_label"] == "Pattern Template"


def test_step10_property_ids_follow_the_schema_not_the_number(query_data):
    """Entscheidung 4: andere Id, anderes Label - der Parser folgt dem `name` des Schemas."""
    moved = copy.deepcopy(query_data)
    schema = _schema_query(moved)["state"]["data"]["property_schemas"]
    for entry in schema:
        if entry["name"] == WEAR_PROPERTY_NAME:
            entry["id"] = 42
            entry["localized_label"] = "Abnutzungsgrad"
        elif entry["name"] == SEED_PROPERTY_NAME:
            entry["id"] = 43
            entry["localized_label"] = "Mustervorlage"
    for listing in _page_dict(moved)["listings"]:
        for prop in listing["asset"]["asset_properties"]:
            if prop["propertyid"] == WEAR_PROPERTY_ID:
                prop["propertyid"] = 42
            elif prop["propertyid"] == SEED_PROPERTY_ID:
                prop["propertyid"] = 43
    ids = steam_listings.property_ids(moved)
    assert (ids.wear, ids.paintseed) == (42, 43)
    parsed = steam_listings.parse_listing_page(_wrap(moved))
    assert parsed.listings[0].float_text == EXPECTED[0][4]
    assert parsed.listings[0].paintseed == EXPECTED[0][5]


def test_step10_property_ids_without_schema_query_raise(query_data):
    stripped = copy.deepcopy(query_data)
    stripped["queries"] = [
        query for query in stripped["queries"] if query["queryKey"][0] != "AssetPropertySchema"
    ]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.property_ids(stripped)
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listing_page(_wrap(stripped))


def test_step10_property_ids_without_wear_entry_raise(query_data):
    """Ohne Wear-Eintrag im Schema wird nichts geraten - die Seite faellt aus."""
    stripped = copy.deepcopy(query_data)
    data = _schema_query(stripped)["state"]["data"]
    data["property_schemas"] = [
        entry for entry in data["property_schemas"] if entry["name"] != WEAR_PROPERTY_NAME
    ]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.property_ids(stripped)


def test_step10_property_ids_without_seed_entry_raise(query_data):
    stripped = copy.deepcopy(query_data)
    data = _schema_query(stripped)["state"]["data"]
    data["property_schemas"] = [
        entry for entry in data["property_schemas"] if entry["name"] != SEED_PROPERTY_NAME
    ]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.property_ids(stripped)


# --- Reale Seite: Kopf und Listings (Gate) -----------------------------------------------------

def test_step10_real_page_header(page):
    """#22: `more`, `start`, `total_count` der realen Seite; 20 Listings."""
    assert page.start == PAGE_START
    assert page.total_count == PAGE_TOTAL_COUNT
    assert page.more is PAGE_MORE
    assert len(page.listings) == PAGE_SIZE
    assert isinstance(page.listings, tuple)


def test_step10_real_page_first_listing_is_exact(page):
    listing = page.listings[0]
    listing_id, asset_id, price, fee, float_text, seed, name = EXPECTED[0]
    assert listing.listing_id == listing_id
    assert listing.asset_id == asset_id
    assert listing.market_hash_name == name
    assert listing.seller_price_cent == price
    assert listing.fee_cent == fee
    assert listing.buyer_price_cent == price + fee
    assert listing.currency_id == CURRENCY_ID
    assert listing.float_text == float_text
    assert type(listing.float_text) is str
    assert listing.paintseed == seed
    assert listing.inspect_link == FIRST_INSPECT_LINK


@pytest.mark.parametrize("index", range(PAGE_SIZE))
def test_step10_real_page_listings_match_the_fixture(page, index):
    listing = page.listings[index]
    listing_id, asset_id, price, fee, float_text, seed, name = EXPECTED[index]
    assert (listing.listing_id, listing.asset_id) == (listing_id, asset_id)
    assert (listing.seller_price_cent, listing.fee_cent) == (price, fee)
    assert listing.market_hash_name == name
    assert listing.float_text == float_text
    assert listing.paintseed == seed


def test_step10_real_page_money_is_cent_int_and_adds_up(page):
    """Entscheidung 8: Kaeuferpreis = Verkaeuferpreis + Gebuehr, alles `int` in Cent."""
    for listing in page.listings:
        for value in (listing.buyer_price_cent, listing.seller_price_cent, listing.fee_cent):
            assert type(value) is int
        assert listing.buyer_price_cent == listing.seller_price_cent + listing.fee_cent


def test_step10_real_page_ids_are_text(page):
    """Listing- und Asset-Id sind 64-Bit-Zahlen und bleiben Text (1.3)."""
    for listing in page.listings:
        assert type(listing.listing_id) is str
        assert type(listing.asset_id) is str
        assert type(listing.market_hash_name) is str


def test_step10_real_page_all_listings_are_usable(page):
    """Alle 20 Listings der Fixture haben `float_value` (#22)."""
    assert all(steam_listings.usable(listing) for listing in page.listings)
    assert all(listing.float_text is not None for listing in page.listings)


def test_step10_real_page_float_text_matches_the_rendered_wear_rating(page, page_html):
    """Entscheidung 5: die Anzeige rundet auf 9 Stellen; der Text ist der volle Originalwert."""
    rendered = [value.replace(",", ".") for value in RENDERED_WEAR.findall(page_html)]
    assert len(rendered) == PAGE_SIZE
    for listing, shown in zip(page.listings, rendered, strict=True):
        assert Decimal(listing.float_text).quantize(RENDER_DIGITS) == Decimal(shown)


def test_step10_real_page_float_text_is_more_precise_than_the_html(page, page_html):
    """Begruendung fuer den Originaltext: alle 20 Anzeigewerte verlieren Stellen."""
    rendered = [value.replace(",", ".") for value in RENDERED_WEAR.findall(page_html)]
    losses = sum(
        Decimal(listing.float_text) != Decimal(shown)
        for listing, shown in zip(page.listings, rendered, strict=True)
    )
    assert losses == PAGE_SIZE


def test_step10_real_page_paintseeds_match_the_rendered_pattern_template(page, page_html):
    rendered = [int(value) for value in RENDERED_SEED.findall(page_html)]
    assert [listing.paintseed for listing in page.listings] == rendered
    assert all(type(listing.paintseed) is int for listing in page.listings)


def test_step10_real_page_floats_normalise_into_the_safari_mesh_range(page):
    """2.2/3.2 B1: der Text der Seite geht unveraendert in `floatcalc.norm` (Range ByMykel)."""
    for listing in page.listings:
        value = floatcalc.norm(listing.float_text, RANGE_MIN, RANGE_MAX)
        assert 0.0 <= value <= 1.0
    assert page.listings[0].float_text == EXPECTED[0][4]
    assert floatcalc.norm(page.listings[0].float_text, RANGE_MIN, RANGE_MAX) == floatcalc.norm(
        EXPECTED[0][4], RANGE_MIN, RANGE_MAX
    )


def test_step10_real_page_inspect_link_resolves_the_property_placeholder(page, query_data):
    """Entscheidung 12: `%propid:6%` wird durch den `string_value` dieses Listings ersetzt."""
    first = _page_dict(query_data)["listings"][0]
    template = first["description"]["actions"][0]["link"]
    assert template == "steam://run/730//+csgo_econ_action_preview%20%propid:6%"
    certificate = next(
        prop["string_value"]
        for prop in first["asset"]["asset_properties"]
        if prop["propertyid"] == CERT_PROPERTY_ID
    )
    assert page.listings[0].inspect_link == template.replace("%propid:6%", certificate)
    assert "%propid" not in page.listings[0].inspect_link
    assert all(type(listing.inspect_link) is str for listing in page.listings)


# --- Waehrung (Entscheidung 7) -----------------------------------------------------------------

def test_step10_foreign_currency_makes_the_page_unusable(query_data):
    foreign = copy.deepcopy(query_data)
    for listing in _page_dict(foreign)["listings"]:
        listing["eCurrency"] = CURRENCY_ID + 1
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listing_page(_wrap(foreign))


def test_step10_currency_comes_from_params(page_html, monkeypatch):
    """Die erwartete Waehrung ist `steam_currency_id`, keine Konstante im Modul."""
    _patch_params(monkeypatch, steam_currency_id=CURRENCY_ID + 1)
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listing_page(page_html)


# --- Listing ohne Wear-Property (1.3, #22) -----------------------------------------------------

def _without_wear(query_data):
    """Erstes Listing der realen Seite ohne Wear-Property (sonst unveraendert)."""
    changed = copy.deepcopy(query_data)
    first = _page_dict(changed)["listings"][0]
    first["asset"]["asset_properties"] = [
        prop
        for prop in first["asset"]["asset_properties"]
        if prop["propertyid"] != WEAR_PROPERTY_ID
    ]
    return changed


def test_step10_listing_without_wear_property_has_no_float_text(query_data):
    """#22: Listing ohne `float_value` bleibt `float_unknown` - die Seite bleibt gueltig."""
    parsed = steam_listings.parse_listing_page(_wrap(_without_wear(query_data)))
    assert len(parsed.listings) == PAGE_SIZE
    first = parsed.listings[0]
    assert first.float_text is None
    assert steam_listings.usable(first) is False
    assert first.paintseed == EXPECTED[0][5]
    assert first.buyer_price_cent == EXPECTED[0][2] + EXPECTED[0][3]
    assert all(steam_listings.usable(listing) for listing in parsed.listings[1:])


def test_step10_listing_without_seed_property_keeps_the_float(query_data):
    """Fehlender Paintseed ist kein Grund, den Float zu verwerfen (1.3: nur `float` zaehlt)."""
    changed = copy.deepcopy(query_data)
    first = _page_dict(changed)["listings"][0]
    first["asset"]["asset_properties"] = [
        prop
        for prop in first["asset"]["asset_properties"]
        if prop["propertyid"] != SEED_PROPERTY_ID
    ]
    parsed = steam_listings.parse_listing_page(_wrap(changed))
    assert parsed.listings[0].paintseed is None
    assert parsed.listings[0].float_text == EXPECTED[0][4]
    assert steam_listings.usable(parsed.listings[0]) is True


def test_step10_integer_float_value_stays_original_text(query_data):
    """Entscheidung 6: `"float_value": 0` (JSON-Ganzzahl) ist der Originaltext "0"."""
    changed = copy.deepcopy(query_data)
    first = _page_dict(changed)["listings"][0]
    for prop in first["asset"]["asset_properties"]:
        if prop["propertyid"] == WEAR_PROPERTY_ID:
            prop["float_value"] = "@@ZERO@@"
    html = _wrap_text(json.dumps(changed).replace('"@@ZERO@@"', "0"))
    parsed = steam_listings.parse_listing_page(html)
    assert parsed.listings[0].float_text == "0"
    assert type(parsed.listings[0].float_text) is str
    assert steam_listings.usable(parsed.listings[0]) is True


def test_step10_inspect_link_without_action_is_empty(query_data):
    """Entscheidung 12: lieber kein Link als ein falscher (`db.Listing` ist NOT NULL)."""
    changed = copy.deepcopy(query_data)
    first = _page_dict(changed)["listings"][0]
    first["description"]["actions"] = []
    first["description"]["market_actions"] = []
    parsed = steam_listings.parse_listing_page(_wrap(changed))
    assert parsed.listings[0].inspect_link == ""


def test_step10_inspect_link_with_unresolvable_placeholder_is_empty(query_data):
    changed = copy.deepcopy(query_data)
    first = _page_dict(changed)["listings"][0]
    link = "steam://run/730//+csgo_econ_action_preview%20%propid:9%"
    first["description"]["actions"] = [{"link": link, "name": "Inspect in Game..."}]
    first["description"]["market_actions"] = [{"link": link, "name": "Inspect in Game..."}]
    parsed = steam_listings.parse_listing_page(_wrap(changed))
    assert parsed.listings[0].inspect_link == ""


# --- MarketListing als Datensatz ---------------------------------------------------------------

def _listing(**overrides):
    values = {
        "listing_id": EXPECTED[0][0],
        "asset_id": EXPECTED[0][1],
        "market_hash_name": EXPECTED[0][6],
        "buyer_price_cent": EXPECTED[0][2] + EXPECTED[0][3],
        "seller_price_cent": EXPECTED[0][2],
        "fee_cent": EXPECTED[0][3],
        "currency_id": CURRENCY_ID,
        "float_text": EXPECTED[0][4],
        "paintseed": EXPECTED[0][5],
        "inspect_link": FIRST_INSPECT_LINK,
    }
    values.update(overrides)
    return steam_listings.MarketListing(**values)


def test_step10_market_listing_rejects_an_inconsistent_sum():
    with pytest.raises(ValueError):
        _listing(buyer_price_cent=EXPECTED[0][2] + EXPECTED[0][3] + 1)


def test_step10_market_listing_rejects_float_and_bool_money():
    with pytest.raises(TypeError):
        _listing(seller_price_cent=0.06)
    with pytest.raises(TypeError):
        _listing(fee_cent=True)


def test_step10_market_listing_rejects_a_float_as_float_text():
    """CLAUDE.md: der Float ist Text; eine float64-Zahl waere ein gerundeter Wert."""
    with pytest.raises(TypeError):
        _listing(float_text=0.38139933347702026)


# --- Uebergabe an search und db (1.3, 3.2 B1) --------------------------------------------------

def test_step10_to_search_listing_carries_buyer_price_and_float_text(page):
    listing = steam_listings.to_search_listing(page.listings[0], SKIN_ID)
    assert isinstance(listing, search.SteamListing)
    assert listing.listing_id == EXPECTED[0][0]
    assert listing.skin_id == SKIN_ID
    assert listing.price_cent == EXPECTED[0][2] + EXPECTED[0][3]
    assert listing.float_text == EXPECTED[0][4]


def test_step10_to_search_listing_without_float_stays_unresolved(query_data):
    parsed = steam_listings.parse_listing_page(_wrap(_without_wear(query_data)))
    listing = steam_listings.to_search_listing(parsed.listings[0], SKIN_ID)
    assert listing.float_text is None


def test_step10_to_db_listing_roundtrip_keeps_the_original_text(conn, page):
    """1.3: `float` als Text der Originalquelle; Roundtrip durch die DB veraendert ihn nicht."""
    seen_at = NOW.isoformat()
    row = steam_listings.to_db_listing(page.listings[0], SKIN_ID, seen_at)
    assert row.marketplace == steam_listings.MARKET_STEAM
    assert row.price == EXPECTED[0][2] + EXPECTED[0][3]
    assert row.float == EXPECTED[0][4]
    assert row.paintseed == EXPECTED[0][5]
    assert row.inspect_link == FIRST_INSPECT_LINK
    assert row.seen_at == seen_at
    assert row.resolved_at == seen_at
    assert row.gone_at is None
    db.upsert_listing(conn, row)
    stored = db.candidate_listings(conn)
    assert [item.listing_id for item in stored] == [EXPECTED[0][0]]
    assert stored[0].float == EXPECTED[0][4]
    assert type(stored[0].float) is str


def test_step10_to_db_listing_without_float_is_no_candidate(conn, query_data):
    """1.3: "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."."""
    parsed = steam_listings.parse_listing_page(_wrap(_without_wear(query_data)))
    seen_at = NOW.isoformat()
    row = steam_listings.to_db_listing(parsed.listings[0], SKIN_ID, seen_at)
    assert row.float is None
    assert row.resolved_at is None
    db.upsert_listing(conn, row)
    assert db.candidate_listings(conn) == []
    for listing in parsed.listings[1:]:
        db.upsert_listing(conn, steam_listings.to_db_listing(listing, SKIN_ID, seen_at))
    assert len(db.candidate_listings(conn)) == PAGE_SIZE - 1


def test_step10_to_db_listing_stores_all_twenty(conn, page):
    seen_at = NOW.isoformat()
    for listing in page.listings:
        db.upsert_listing(conn, steam_listings.to_db_listing(listing, SKIN_ID, seen_at))
    stored = db.candidate_listings(conn)
    assert len(stored) == PAGE_SIZE
    assert [item.float for item in stored] == [row[4] for row in EXPECTED]


# --- ListingsClient: Cache, Budget, Ausfaelle (3.4, v7.1 #21/#22) ------------------------------

def test_step10_client_first_call_requests_once_and_caches(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, clock)
    result = client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert len(result.listings) == PAGE_SIZE
    assert transport.count == 1
    cached = db.get_cached(
        conn,
        steam_listings.ENDPOINT_LISTINGS,
        _cache_key(GROUP_NAME, PAGE_START, PAGE_SIZE),
    )
    assert cached == (NOW.isoformat(), page_html)
    assert client.unavailable == {}


def test_step10_client_second_call_within_ttl_makes_no_request(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, clock)
    first = client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    clock.advance(minutes=ttl - 1)
    second = client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert transport.count == 1
    assert second == first


def test_step10_client_refetches_at_the_ttl_boundary(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, clock)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    clock.advance(minutes=ttl)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert transport.count == 2


def test_step10_client_ttl_comes_from_the_listings_key(conn, clock, monkeypatch, page_html):
    """#22: die TTL der Listing-Seiten ist `price_cache_ttl_min["listings"]`."""
    _patch_ttl(monkeypatch, minutes=1)
    transport = _Transport(page_html)
    client = _client(conn, transport, clock)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    clock.advance(minutes=1)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert transport.count == 2


def test_step10_client_cache_key_separates_pages(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, clock)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    client.fetch_page(GROUP_NAME, PAGE_SIZE, PAGE_SIZE)
    assert transport.count == 2
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(GROUP_NAME, PAGE_SIZE, PAGE_SIZE)
    ) is not None


def test_step10_client_cache_hit_costs_no_budget(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, transport, clock, budget)
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    remaining = budget.remaining
    client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert budget.remaining == remaining
    assert transport.count == 1


def test_step10_client_spends_budget_before_the_transport(conn, clock, ttl, page_html):
    """3.4: das Budget wird vor der Anfrage gebucht, nicht danach."""
    transport = _Transport(page_html)
    budget = steam_client.RequestBudget(1)
    client = _client(conn, transport, clock, budget)
    assert client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE) is not None
    assert budget.remaining == 0
    with pytest.raises(steam_client.BudgetExhausted):
        client.fetch_page(GROUP_NAME, PAGE_SIZE, PAGE_SIZE)
    assert transport.count == 1


def test_step10_client_empty_budget_makes_no_request(conn, clock, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, clock, steam_client.RequestBudget(0))
    with pytest.raises(steam_client.BudgetExhausted):
        client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)
    assert transport.count == 0


def test_step10_client_transport_error_marks_the_name(conn, clock, ttl):
    transport = _Transport(OSError("Verbindung abgebrochen"))
    client = _client(conn, transport, clock)
    assert client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE) is None
    assert client.unavailable[(GROUP_NAME, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_TRANSPORT_ERROR
    )
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(GROUP_NAME, PAGE_START, PAGE_SIZE)
    ) is None


def test_step10_client_parse_error_marks_the_name_and_caches_nothing(conn, clock, ttl):
    """#22: Parse-Fehler -> ganze Seite unbrauchbar; der Client liefert `None` mit Grund."""
    transport = _Transport("<html><body>kein SSR</body></html>")
    client = _client(conn, transport, clock)
    assert client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE) is None
    assert client.unavailable[(GROUP_NAME, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_PARSE_ERROR
    )
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(GROUP_NAME, PAGE_START, PAGE_SIZE)
    ) is None


def test_step10_client_requires_an_aware_clock(conn, ttl, page_html):
    transport = _Transport(page_html)
    client = _client(conn, transport, lambda: NOW.replace(tzinfo=None))
    with pytest.raises(ValueError):
        client.fetch_page(GROUP_NAME, PAGE_START, PAGE_SIZE)


# --- ListingsClient.iter_listings (3.2 B1, #22: Seiten in Preisreihenfolge) --------------------

def _two_pages(query_data):
    listings = _page_dict(query_data)["listings"]
    first = _sub_page(query_data, 0, listings[:2], True)
    second = _sub_page(query_data, 2, listings[2:3], False)
    return {
        0: _wrap(_with_page(query_data, first)),
        2: _wrap(_with_page(query_data, second)),
    }


def test_step10_iter_listings_follows_more_over_two_pages(conn, clock, ttl, query_data):
    transport = _Transport(by_start=_two_pages(query_data))
    client = _client(conn, transport, clock)
    found = list(client.iter_listings(GROUP_NAME, 10))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED[:3]]
    assert transport.count == 2


def test_step10_iter_listings_stops_at_max_pages(conn, clock, ttl, query_data):
    transport = _Transport(by_start=_two_pages(query_data))
    client = _client(conn, transport, clock)
    found = list(client.iter_listings(GROUP_NAME, 1))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED[:2]]
    assert transport.count == 1


def test_step10_iter_listings_stops_at_an_unusable_page(conn, clock, ttl, query_data):
    """#22: eine unbrauchbare Seite beendet den Durchlauf; nichts wird geraten."""
    pages = _two_pages(query_data)
    pages[2] = "<html><body>kein SSR</body></html>"
    transport = _Transport(by_start=pages)
    client = _client(conn, transport, clock)
    found = list(client.iter_listings(GROUP_NAME, 10))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED[:2]]
    assert transport.count == 2
    assert (GROUP_NAME, steam_listings.ENDPOINT_LISTINGS) in client.unavailable


def test_step10_iter_listings_stops_on_a_page_without_listings(conn, clock, ttl, query_data):
    """Entscheidung 14: `more` ohne Fortschritt darf keine Endlosschleife werden."""
    empty = _wrap(_with_page(query_data, _sub_page(query_data, 0, [], True)))
    transport = _Transport(empty)
    client = _client(conn, transport, clock)
    assert list(client.iter_listings(GROUP_NAME, 10)) == []
    assert transport.count == 1


def test_step10_iter_listings_passes_count_into_the_url(conn, clock, ttl, query_data):
    transport = _Transport(by_start=_two_pages(query_data))
    client = _client(conn, transport, clock)
    list(client.iter_listings(GROUP_NAME, 10, PAGE_SIZE))
    for url in transport.calls:
        assert parse_qs(urlsplit(url).query)["count"] == [str(PAGE_SIZE)]


# --- Echter Transport (Schritt 9, Konvention) --------------------------------------------------

def test_step10_urllib_transport_exists_and_needs_the_network():
    """CLAUDE.md: der echte Transport wird nur unter der Socket-Sperre angefasst."""
    fetch = steam_client.urllib_transport()
    with pytest.raises(Exception):  # noqa: B017 - conftest sperrt den Socket
        fetch(steam_listings.listing_page_url(GROUP_NAME, PAGE_START))
