"""Schritt 10b - Gate-Test `QueryListingsForItem` mit serverseitigem Float-Bereichsfilter.

Spezifikation: docs/PLAN.md 1.3, 3.2 Weg B1, 3.3, 3.4, Aenderungsprotokoll v7.1 #23 (dazu #22
fuer den HTML-Fallback und #20/#21 fuer Persistenz und Cache).

Plan-Wortlaut, der hier geprueft wird (Aenderungsprotokoll v7 -> v7.1, Eintrag 23):

    "3.1/1.3/3.4: Steam-Beta-Market Query-Actions als Primaerweg:
    `GET https://steamcommunity.com/market/actions?q=<Aktion>&qp=<JSON-Array der Argumente>`
    bzw. `/market/orderbook?q=Load&qp=[appid, market_hash_name]`, Header
    `x-valve-request-type: queryAction`, Antwort `{"data": ...}`; ohne Login, ohne
    `item_nameid`. Aktionen: `QueryListingsForItem` (qp = `[{appid, strItemName, filters,
    accessoryFilters, propertyFilters, start}]`; `propertyFilters` = `AssetPropertyFilter
    {property_id, float_min, float_max, int_min, int_max}`, Wear-Property-ID aus dem
    `AssetPropertySchema`; serverseitiger Float-Bereichsfilter fuer Weg B1),
    `QueryPriceHistory` (...), `orderbook/Load` (...). Die Alt-Endpunkte (`priceoverview`,
    `pricehistory` mit Cookie, `itemordershistogram` mit `item_nameid`, Listing-Seite als
    HTML) bleiben Fallback; #20 gilt nur fuer den Alt-Endpunkt. Jede Query-Action zaehlt als
    eine Steam-Anfrage (3.4), Cache-TTL je Aktion nach `price_cache_ttl_min` (`listings`,
    `pricehistory`, `orderhistogram`). Facetten-Filter (`filters`) sind ungeklaert und werden
    nicht verwendet."

1.3: "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."; "`float` als Text der
Originalquelle, Umwandlung in float64 erst in der Engine."

3.2 Weg B1: "C_in = Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings mit
norm <= Float-Budget." Der Kaeuferpreis der Antwort ist `unPrice + unFee`.

3.3: "avgNorm_max = (upper(w) - epsilon - min_o) / (max_o - min_o)" - der Float-Filter der
Anfrage ist genau die Umkehrung davon auf der Input-Range (`floatcalc.out_float`).

3.4: "... Rest fuer Listing-Seiten und `pricehistory`-Nachladen." Jede Query-Action, jede
Description-Anfrage und jede Seitenanfrage ist eine Steam-Anfrage.

Gate aus docs/TASKS.md Zeile 10b: "`QueryListingsForItem` gegen reale Fixtures: 20 Listings
ohne Filter, 163 FN-Listings mit `float_max 0.07`; Float-Filter aus `avgNorm_max` x Range;
HTML-Seite bleibt Fallback."

Kein Netzwerk (CLAUDE.md): Query-Transport und HTML-Transport werden injiziert
(`Callable[[str], str]`, URL -> Antworttext, Konvention aus Schritt 9/9b); alle Antworttexte
kommen aus `tests/fixtures/`. `steam_client.urllib_query_transport` wird nur auf Existenz und
unter der Socket-Sperre aus `tests/conftest.py` geprueft.

Reale Fixtures (2026-09-07 01:29 bzw. 02:03-02:05 UTC, ohne Login, EUR; Herkunft und
Anfrageform in `tests/fixtures/README.md`):

    steam_actions_listings_ak47_safari_mesh_plain.json
        qp=[{"appid":730,"strItemName":"G180720483004","filters":{},"accessoryFilters":{},
             "propertyFilters":{},"start":0}]
        -> data{more:true, start:0, total_count:34020, listings:[20], facets:[]}
    steam_actions_listings_ak47_safari_mesh_float_le_007.json
        dito mit propertyFilters={"2":{"property_id":2,"float_min":0,"float_max":0.07}}
        -> total_count 163, 20 Listings, alle "(Factory New)"
    steam_actions_listings_ak47_safari_mesh_exterior_empty.json
    steam_actions_listings_ak47_safari_mesh_fn_by_name.json
    steam_actions_listings_ak47_safari_mesh_fn_by_bucket.json
        -> je total_count 0: Facetten-Filter, Market-Hash-Name und Bucket-ID sind als
           `strItemName` unbrauchbar; nur die Gruppen-ID `G...` liefert Listings.
    steam_actions_description_ak47_safari_mesh_fn.json
        QueryDescription, qp=[730,"AK-47 | Safari Mesh (Factory New)"]
        -> data.market_bucket_group_id "G180720483004",
           data.market_bucket_id "18072048300438CD99B3EA03",
           data.market_name_inside_group "Factory New"
    steam_listing_page_ak47_safari_mesh.html
        SSR-Seite aus Schritt 10 mit `AssetPropertySchema` (Wear-Id 2, Paintseed-Id 1).

Entscheidungen des Teamleiters (verbindlich fuer Schritt 10b):

1.  Gruppen-ID: `QueryListingsForItem` akzeptiert nur die Gruppen-ID `G...` als
    `strItemName` (Belege: `_fn_by_name`, `_fn_by_bucket`). Sie wird je Market-Hash-Name
    ueber `QueryDescription` (`qp=[appid, name]` -> `data.market_bucket_group_id`) ermittelt
    und persistent gehalten: Tabelle
    `market_groups(market_hash_name TEXT PRIMARY KEY, group_id TEXT NOT NULL,
    bucket_id TEXT, recorded_at TEXT NOT NULL)` mit `db.set_market_group` /
    `db.get_market_group`. Einmal ermittelt, keine weitere Anfrage (die Gruppe ist stabil).
2.  Property-IDs: die Query-Action-Antwort enthaelt kein `AssetPropertySchema` (das kommt in
    der Beta-Seite aus einer Protobuf-Web-API, die wir nicht nachbauen). Die IDs werden
    einmalig aus der SSR-Seite (`property_ids`, Schritt 10) gelesen und persistent
    gespeichert: Tabelle `asset_properties(name TEXT PRIMARY KEY,
    property_id INTEGER NOT NULL CHECK (property_id > 0), recorded_at TEXT NOT NULL)` mit
    `db.set_asset_property` / `db.get_asset_property`; Schluessel sind die Schema-Namen
    `#attr_set_item_texture_wear` / `#attr_set_item_texture_seed` (Konstanten aus Schritt
    10). Fehlen sie in der DB, holt der Client sie ueber eine Seitenanfrage und speichert
    sie. Keine hart kodierte 1 oder 2.
3.  Float-Filter: `listings_query_args(group_id, start, wear_property_id, float_max)` liefert
    `{"appid": <params>, "strItemName": group_id, "filters": {}, "accessoryFilters": {},
    "propertyFilters": {str(id): {"property_id": id, "float_min": 0, "float_max": float_max}},
    "start": start}`; ohne `float_max` ist `propertyFilters` leer. `float_max` ist float64 vom
    Aufrufer (search: `floatcalc.out_float(avg_norm_max, min_i, max_i)`, also die Obergrenze
    des Input-Floats). Der Server rechnet float32; der Filter ist nur Vorauswahl - jede
    Nutzung prueft anschliessend `floatcalc.norm(float_text, min_i, max_i) <= avg_norm_max`
    exakt (das tut `search._steam_fillers` bereits). `float_min` ist die strukturelle 0.
4.  Parser: `parse_listings_response(body, ids)` -> `steam_client.parse_query_response(body)`
    -> Seiten-Dict -> dieselbe Listing-Logik wie `parse_listing_page` (`eCurrency` gegen
    params, `float_value` als Originaltext). Jeder Fehler ist ein `ListingPageError`.
5.  Client: `ListingsClient(conn, transport, now, budget, query_transport=None)` mit
    `group_id`, `resolve_property_ids`, `query_listings(name, start=0, float_max=None)`
    (Cache-Endpunkt `ENDPOINT_LISTINGS`, Schluessel
    `f"{ACTION_LISTINGS}|{name}|{start}|{float_max!r}"` - das Aktions-Praefix trennt die
    Query-Antwort vom HTML-Eintrag aus Schritt 10 (Antwort des Teamleiters zu Entscheidung
    22), `repr` macht den Schluessel reproduzierbar und unterscheidet `None` von `0.0`; TTL
    `price_cache_ttl_min.listings`; Budget vor dem Transport; Fehler -> `None` plus Grund in
    `unavailable[(name, ENDPOINT_LISTINGS)]`; ohne `query_transport` Fallback auf
    `fetch_page`) und `iter_query_listings(name, max_pages, float_max=None)` (folgt `more`,
    `start += len(listings)`). `BudgetExhausted` wird nie geschluckt.
6.  Die Tests der Schritte 9, 9b und 10 bleiben unveraendert gruen; `ListingsClient` ohne
    `query_transport` verhaelt sich exakt wie in Schritt 10.

Entscheidungen dieses Tests (Fortsetzung der Nummerierung aus Schritt 10; pessimistisch,
CLAUDE.md), jeweils mit Begruendung:

17. `ACTION_DESCRIPTION = "QueryDescription"` steht in `steam_listings`, nicht in
    `steam_client`: nur dieses Modul braucht die Aktion, und Schritt 9b bleibt unberuehrt
    (Entscheidung 6). Pfad und URL-Bau kommen aus `steam_client` (`ACTIONS_PATH`,
    `ACTION_LISTINGS`, `query_action_url`) - es gibt keinen zweiten URL-Bauer.
18. ABWEICHUNG von der Skizze des Teamleiters: `resolve_property_ids` bekommt den
    Market-Hash-Name als Argument (`resolve_property_ids(market_hash_name) ->
    PropertyIds | None`). Ohne einen Namen laesst sich keine Seiten-URL bauen (die
    Seiten-URL ist `market/listings/<appid>/<name>`); eine im Modul hinterlegte
    Beispielseite waere ein geratener Wert. Die Ids selbst sind global und liegen ohne Namen
    in `asset_properties`.
19. Die Reihenfolge im Client ist nicht festgeschrieben (Gruppe zuerst oder Property-Ids
    zuerst): geprueft werden Anzahl der Anfragen, Inhalt der Anfragen und die DB-Wirkung,
    nicht die Reihenfolge. Sonst wuerde der Test die Implementierung erraten.
20. Gruende in `unavailable`: `REASON_NO_GROUP_ID` (keine Gruppen-ID zu diesem Namen - auch
    wenn gar kein `query_transport` da ist) und `REASON_NO_PROPERTY_IDS` (Wear-/Seed-Id
    unbekannt). Beide stehen unter `(market_hash_name, ENDPOINT_LISTINGS)`, damit die
    Universumsauswahl den Skin sieht (Entscheidung 15 aus Schritt 10).
21. `QueryDescription` wird nicht in `api_cache` gelegt: das Ergebnis steht dauerhaft in
    `market_groups` und hat keine TTL (die Gruppe eines Items aendert sich nicht). Gecacht
    wird nur die Listings-Antwort.
22. Ohne Praefix fiele der Cache-Schluessel fuer `float_max=None` mit dem Schluessel von
    `fetch_page(name, start, count=None)` aus Schritt 10 zusammen ("<name>|0|None"), obwohl
    der eine Eintrag JSON und der andere HTML enthaelt. Der Teamleiter hat dafuer das
    Aktions-Praefix entschieden (Entscheidung 5). Dieser Test schreibt das Ergebnis fest:
    ein HTML-Eintrag darf `query_listings` niemals zu einem falschen oder leeren Ergebnis
    fuehren - und umgekehrt.
23. Ohne `query_transport` liefert `query_listings` die HTML-Seite (Schritt 10) auch dann,
    wenn ein `float_max` uebergeben wurde - der Fallback kennt keinen serverseitigen Filter.
    Das ist zulaessig, weil der exakte Float-Test ohnehin beim Aufrufer liegt
    (Entscheidung 3); ein Weglassen des Fallbacks waere dagegen ein Datenverlust.
24. Im Modul steht weiterhin keine Zahl ausser 0 und 1 (Entscheidung 16 aus Schritt 10):
    weder appid noch Property-Id noch eine Seitengroesse; die 0 ist die strukturelle
    Untergrenze des Filters (`float_min`) und der Start der ersten Seite.

Befunde aus den realen Fixtures, die dieser Test festschreibt:

F. Der Float-Filter ist nur eine Vorauswahl, in dieser Stichprobe aber ausreichend scharf:
   alle 20 Listings der Fixture `_float_le_007` erfuellen sowohl `float <= 0.07` als auch
   `floatcalc.norm(float, "0.06", "0.8") <= floatcalc.avg_norm_max(wear.target_upper("FN"),
   "0.06", "0.8")` (= 0.013378378378378387) - 20 von 20. Der groesste Float der Seite ist
   0.0696249008178711 und liegt unter der epsilon-Grenze 0.0699. Die Nachpruefung im
   Aufrufer bleibt trotzdem Pflicht (float32 auf dem Server, Entscheidung 3) - dieser Befund
   ist eine Stichprobe, keine Zusage.
G. Die Antwort ist NICHT streng nach Kaeuferpreis sortiert, anders als es
   `tests/fixtures/README.md` nahelegt: in `_float_le_007` sind die Kaeuferpreise
   [1078, 1092, 1092, 1112, 1129, 1174, 1170, 1200, 1197, ...] - drei Inversionen
   (Index 5/6, 7/8 und 17/18), vermutlich sortiert der Server nach dem Preis in der
   Ursprungswaehrung des Listings. Der guenstigste Kaeuferpreis der Seite (1078 ct) steht
   zwar an erster Stelle, aber kein Modul darf sich auf die Reihenfolge verlassen; 3.2 B1
   ("n guenstigste") sortiert selbst (`floatcalc.sort_fillers`).
H. `float_value` kommt in der Query-Action als rohe JSON-Zahl
   ("float_value":0.3505477011203766), nicht als Text. Nur `parse_float=str` (in
   `steam_client._load`) haelt den Originaltext fest; ein `float()`-Zwischenschritt waere
   ein Verstoss gegen CLAUDE.md.
I. Die Listing-Struktur der Query-Action ist mit der SSR-Seite deckungsgleich
   (`listingid`, `unPrice`, `unFee`, `eCurrency`, `description.market_hash_name`,
   `asset.assetid`, `asset.asset_properties`), inklusive der Inspect-Link-Vorlage
   `%propid:6%`. Deshalb teilen sich beide Wege eine Listing-Logik (Entscheidung 4).

Beruehrte Annahme aus Anhang A: A8 ("Steam-Float == In-Game-Float") bleibt offen; dieser
Test prueft nur, dass der Originaltext der Antwort unveraendert durchgereicht wird.
"""
import ast
import datetime
import inspect
import json
import sqlite3
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import db, floatcalc, params, steam_client, steam_listings, wear

UTC = datetime.UTC
FIXTURES = Path(__file__).parent / "fixtures"

_P = params.load()
APPID = int(_P["steam_appid"])
CURRENCY_ID = int(_P["steam_currency_id"])
LISTINGS_TTL_MIN = int(_P["price_cache_ttl_min"][steam_listings.ENDPOINT_LISTINGS])

# Zeitpunkt des Scans: kurz nach dem Abruf der Fixtures (2026-09-07 01:29 UTC).
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

NAME_FT = "AK-47 | Safari Mesh (Field-Tested)"
NAME_FN = "AK-47 | Safari Mesh (Factory New)"
GROUP_ID = "G180720483004"                     # data.market_bucket_group_id
BUCKET_ID_FN = "18072048300438CD99B3EA03"      # data.market_bucket_id (je Wear)
SKIN_ID = "skin-430436880a99"                  # ByMykel-Id aus skins_snapshot.json

# Float-Range von AK-47 | Safari Mesh (ByMykel, Originaltext der Quelle).
RANGE_MIN = "0.06"
RANGE_MAX = "0.8"

# Property-Ids aus dem `AssetPropertySchema` der SSR-Seite (Schritt 10).
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1
IDS = steam_listings.PropertyIds(wear=WEAR_PROPERTY_ID, paintseed=SEED_PROPERTY_ID)

# Filterwerte: 0.07 ist der Wert, mit dem der Nutzer die Fixture geholt hat (FN-Obergrenze
# aus params.yaml); FN_TARGET_FLOAT_MAX ist der Wert, den die Suche nach 3.3 bilden wuerde.
FN_MAX_FLOAT = float(_P["wear_bounds"]["FN"][1])
FN_AVG_NORM_MAX = floatcalc.avg_norm_max(wear.target_upper("FN"), RANGE_MIN, RANGE_MAX)
FN_TARGET_FLOAT_MAX = floatcalc.out_float(FN_AVG_NORM_MAX, RANGE_MIN, RANGE_MAX)

PLAIN_START = 0
PLAIN_TOTAL_COUNT = 34020
PLAIN_MORE = True
PAGE_SIZE = 20

FN_TOTAL_COUNT = 163
FN_CHEAPEST_BUYER_CENT = 1078
FN_MAX_FLOAT_TEXT = "0.0696249008178711"

# Sollwerte der SSR-Seite aus Schritt 10 (Fallback-Weg, unveraendert).
HTML_TOTAL_COUNT = 33936
HTML_FIRST_LISTING_ID = "550156101507232724"

# (listingid, assetid, unPrice, unFee, float_value, paintseed, market_hash_name)
EXPECTED_PLAIN = [
    ("526512203463087013", "53536068577", 6, 2, "0.3505477011203766", 850, NAME_FT),
    ("526512203463088201", "53538328931", 6, 2, "0.35961875319480896", 457, NAME_FT),
    ("526512203463098065", "53393285271", 6, 2, "0.3499961197376251", 23, NAME_FT),
    ("526512203463100477", "53444712200", 6, 2, "0.3554050624370575", 272, NAME_FT),
    ("526512203463099001", "53396681688", 6, 2, "0.2716338336467743", 297, NAME_FT),
    ("526512203463085213", "53489904713", 6, 2, "0.20824646949768066", 121, NAME_FT),
    ("526512203463089101", "53541305382", 6, 2, "0.29240062832832336", 331, NAME_FT),
    ("532141702997535153", "53266313144", 6, 2, "0.2721727788448334", 67, NAME_FT),
    ("525386303563268615", "51010428305", 7, 2, "0.2638508081436157", 256, NAME_FT),
    ("552407901326157500", "47373513482", 7, 2, "0.35912150144577026", 348, NAME_FT),
    ("536645302619510959", "50410245093", 7, 2, "0.182918980717659", 746, NAME_FT),
    ("525386303561074199", "53566684634", 7, 2, "0.24727168679237366", 603, NAME_FT),
    ("525386303561081759", "53566683060", 7, 2, "0.25607597827911377", 982, NAME_FT),
    ("525386303561063003", "53566702464", 7, 2, "0.29445308446884155", 766, NAME_FT),
    ("525386303561064983", "53566696637", 7, 2, "0.3718351423740387", 814, NAME_FT),
    ("525386303561065955", "53566692567", 7, 2, "0.322255939245224", 650, NAME_FT),
    ("525386303561064407", "53566698325", 7, 2, "0.246175155043602", 219, NAME_FT),
    ("525386303561065523", "53566693095", 7, 2, "0.2525269389152527", 23, NAME_FT),
    ("525386303561066639", "53566692005", 7, 2, "0.29607313871383667", 37, NAME_FT),
    ("525386303561063975", "53566700841", 7, 2, "0.2763669788837433", 895, NAME_FT),
]

EXPECTED_FN = [
    ("552407901322620896", "50534321211", 939, 139, "0.06519339233636856", 709, NAME_FN),
    ("527638103365095773", "53049409856", 950, 142, "0.06424442678689957", 157, NAME_FN),
    ("527638103365108841", "52794035357", 950, 142, "0.06574583053588867", 340, NAME_FN),
    ("556911500940540454", "53499277750", 968, 144, "0.06804078072309494", 49, NAME_FN),
    ("550156101486091724", "52837385500", 982, 147, "0.061029672622680664", 659, NAME_FN),
    ("553531264692662372", "38318144089", 1021, 153, "0.06562652438879013", 189, NAME_FN),
    ("528764003258414558", "47200435282", 1019, 151, "0.06456383317708969", 924, NAME_FN),
    ("507367553966059094", "38833371215", 1044, 156, "0.06484062969684601", 343, NAME_FN),
    ("537768666049092252", "48013431860", 1041, 156, "0.06483684480190277", 136, NAME_FN),
    ("502863413612597238", "52588247705", 1071, 160, "0.06384200602769852", 352, NAME_FN),
    ("524257232879810267", "45642294072", 1092, 163, "0.06125723570585251", 527, NAME_FN),
    ("556908964450387121", "53110327255", 1141, 171, "0.06726904213428497", 315, NAME_FN),
    ("556908964450386761", "53110327308", 1141, 171, "0.0696249008178711", 679, NAME_FN),
    ("556908964450387049", "53110327266", 1141, 171, "0.06921984255313873", 465, NAME_FN),
    ("556908964450387481", "53110327253", 1141, 171, "0.06448757648468018", 345, NAME_FN),
    ("801229977111370526", "44832697690", 1143, 171, "0.06915062665939331", 566, NAME_FN),
    ("535519402689874979", "19942443355", 1143, 171, "0.061316367238759995", 751, NAME_FN),
    ("724666235978930959", "52380678604", 1167, 174, "0.0679672360420227", 221, NAME_FN),
    ("524256052554465617", "51258582730", 1155, 172, "0.06871236860752106", 758, NAME_FN),
    ("542274168260829451", "52434664943", 1175, 175, "0.06956149637699127", 542, NAME_FN),
]

FIRST_PLAIN_INSPECT_LINK = (
    "steam://run/730//+csgo_econ_action_preview%20"
    "9A8A7B3D642D5D9B829DBAD2B298AA9EA2676F576F99DA489CF2F5EA82A33F474C"
)


# --- Fixture-Zugriff ---------------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


PLAIN_BODY = _fixture("steam_actions_listings_ak47_safari_mesh_plain.json")
FN_BODY = _fixture("steam_actions_listings_ak47_safari_mesh_float_le_007.json")
EMPTY_BODIES = {
    "exterior_facet": _fixture("steam_actions_listings_ak47_safari_mesh_exterior_empty.json"),
    "market_hash_name": _fixture("steam_actions_listings_ak47_safari_mesh_fn_by_name.json"),
    "bucket_id": _fixture("steam_actions_listings_ak47_safari_mesh_fn_by_bucket.json"),
}
DESCRIPTION_BODY = _fixture("steam_actions_description_ak47_safari_mesh_fn.json")
PAGE_HTML = _fixture("steam_listing_page_ak47_safari_mesh.html")

FOREIGN_LISTINGS_BODY = PLAIN_BODY.replace(
    f'"eCurrency":{CURRENCY_ID}', f'"eCurrency":{CURRENCY_ID + 1}'
)


def _data(body):
    """Nutzlast einer Fixture als Dict; Floats bleiben Text (Befund H)."""
    return json.loads(body, parse_float=str)["data"]


def _wrap(data):
    """Ein veraendertes Seiten-Dict wieder als Query-Action-Antwort verpacken."""
    return json.dumps({"data": data})


def _sub_page(data, start, listings, more):
    """Synthetische Teilseite aus der realen Fixture (nur Kopf und Auswahl geaendert)."""
    page = dict(data)
    page["start"] = start
    page["listings"] = list(listings)
    page["more"] = more
    return page


# --- Testdoubles -------------------------------------------------------------------------------

class _Clock:
    """Injizierte Uhr (Schritt 9, Festlegung 14): aufrufbar, vorstellbar."""

    def __init__(self, value=NOW):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, **kwargs):
        self.value = self.value + datetime.timedelta(**kwargs)


def _qp(url):
    """Die Argumente einer Query-Action-URL zurueckdecodieren (Muster aus Schritt 9b)."""
    return json.loads(parse_qs(urlsplit(url).query)["qp"][0])


def _action_of(url):
    return parse_qs(urlsplit(url).query)["q"][0]


def _filter_of(args):
    """`(start, float_max)` einer Listings-Anfrage - der Schluessel des Query-Fakes."""
    filters = args["propertyFilters"]
    if not filters:
        return args["start"], None
    (only,) = list(filters.values())
    return args["start"], only["float_max"]


class _QueryTransport:
    """Fake des Query-Transports: URL -> Antworttext, mit Zaehler.

    `QueryDescription` wird aus `description` beantwortet, `QueryListingsForItem` ueber
    `(start, float_max)` aus `listings`; fehlt der Schluessel, ist das ein Testfehler.
    """

    def __init__(self, description=DESCRIPTION_BODY, listings=None):
        self.description = description
        self.listings = dict(
            listings
            if listings is not None
            else {(PLAIN_START, None): PLAIN_BODY, (PLAIN_START, FN_MAX_FLOAT): FN_BODY}
        )
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def calls_for(self, action):
        return [url for url in self.calls if _action_of(url) == action]

    def __call__(self, url):
        self.calls.append(url)
        action = _action_of(url)
        if action == steam_listings.ACTION_DESCRIPTION:
            body = self.description
        elif action == steam_client.ACTION_LISTINGS:
            body = self.listings[_filter_of(_qp(url)[0])]
        else:
            raise AssertionError(f"Query-Fake kennt die Aktion nicht: {url}")
        if isinstance(body, BaseException):
            raise body
        return body


class _Transport:
    """Fake des HTML-Transports (Schritt 10): URL -> Seitentext, mit Zaehler."""

    def __init__(self, body=PAGE_HTML):
        self.body = body
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        if isinstance(self.body, BaseException):
            raise self.body
        return self.body


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus Schritt 9/10)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(steam_listings, "_params", lambda: p, raising=False)
    monkeypatch.setattr(steam_client, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


@pytest.fixture
def conn():
    return db.connect()


@pytest.fixture
def clock():
    return _Clock()


def _client(conn, clock, *, transport=None, query_transport=None, budget=None):
    """Client wie in Schritt 10, zusaetzlich mit dem Query-Transport aus #23."""
    return steam_listings.ListingsClient(
        conn,
        transport if transport is not None else _Transport(),
        clock,
        budget if budget is not None else steam_client.RequestBudget.from_params(),
        query_transport=query_transport,
    )


def _seed_known(conn, name=NAME_FT, wear_id=WEAR_PROPERTY_ID, seed_id=SEED_PROPERTY_ID):
    """Gruppe und Property-Ids vorab in die DB legen: dann kostet nur die Listings-Anfrage."""
    db.set_market_group(conn, name, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, wear_id, NOW.isoformat())
    db.set_asset_property(conn, steam_listings.SEED_PROPERTY_NAME, seed_id, NOW.isoformat())


def _cache_key(name, start, float_max):
    """Cache-Schluessel der Listings-Antwort (Entscheidung 5, mit Aktions-Praefix)."""
    return f"{steam_client.ACTION_LISTINGS}|{name}|{start}|{float_max!r}"


def _cache_rows(conn):
    return conn.execute("SELECT endpoint, key, body FROM api_cache").fetchall()


# --- Modul, Konstanten, params (CLAUDE.md, Entscheidungen 17 und 24) ---------------------------

def test_step10b_action_constant_is_the_query_description_action():
    """Entscheidung 17: die Aktion steht hier, Pfad und URL-Bau kommen aus `steam_client`."""
    assert steam_listings.ACTION_DESCRIPTION == "QueryDescription"
    assert steam_client.ACTION_LISTINGS == "QueryListingsForItem"
    assert steam_client.ACTIONS_PATH == "/market/actions"


def test_step10b_reasons_are_distinct_texts():
    """Entscheidung 20: jeder Ausfallgrund ist unterscheidbar (Anzeige im Universum)."""
    reasons = {
        steam_listings.REASON_TRANSPORT_ERROR,
        steam_listings.REASON_PARSE_ERROR,
        steam_listings.REASON_NO_GROUP_ID,
        steam_listings.REASON_NO_PROPERTY_IDS,
    }
    assert len(reasons) == 4
    assert all(isinstance(reason, str) and reason for reason in reasons)


def test_step10b_module_holds_no_number_of_its_own():
    """Entscheidung 24: nur 0 und 1 als strukturelle Zahlen; appid und Property-Id nie."""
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
    assert GROUP_ID not in source


def test_step10b_params_supply_appid_currency_and_ttl():
    """Jede Zahl kommt aus params.yaml (CLAUDE.md); der Test rechnet mit denselben Werten."""
    p = steam_listings._params()
    assert p["steam_appid"] == APPID
    assert p["steam_currency_id"] == CURRENCY_ID
    assert p["price_cache_ttl_min"][steam_listings.ENDPOINT_LISTINGS] == LISTINGS_TTL_MIN


# --- listings_query_args (v7.1 #23, Entscheidung 3) --------------------------------------------

def test_step10b_query_args_without_filter_match_the_recorded_request():
    """Genau die Argumente, mit denen die Fixture `_plain` geholt wurde (README)."""
    args = steam_listings.listings_query_args(GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID)
    assert args == {
        "appid": APPID,
        "strItemName": GROUP_ID,
        "filters": {},
        "accessoryFilters": {},
        "propertyFilters": {},
        "start": PLAIN_START,
    }


def test_step10b_query_args_with_float_max_match_the_recorded_request():
    """Genau die Argumente der Fixture `_float_le_007`: ein `AssetPropertyFilter` (#23)."""
    args = steam_listings.listings_query_args(
        GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID, FN_MAX_FLOAT
    )
    assert args["propertyFilters"] == {
        str(WEAR_PROPERTY_ID): {
            "property_id": WEAR_PROPERTY_ID,
            "float_min": 0,
            "float_max": FN_MAX_FLOAT,
        }
    }
    assert args["filters"] == {} and args["accessoryFilters"] == {}
    assert args["strItemName"] == GROUP_ID


def test_step10b_query_args_use_the_property_id_of_the_caller():
    """Entscheidung 2: die Wear-Id kommt aus dem Schema/der DB, nie als Literal aus dem Modul."""
    other = WEAR_PROPERTY_ID + SEED_PROPERTY_ID + 1
    args = steam_listings.listings_query_args(GROUP_ID, PLAIN_START, other, FN_MAX_FLOAT)
    assert set(args["propertyFilters"]) == {str(other)}
    assert args["propertyFilters"][str(other)]["property_id"] == other


def test_step10b_query_args_carry_the_start_of_the_page():
    args = steam_listings.listings_query_args(GROUP_ID, PAGE_SIZE, WEAR_PROPERTY_ID)
    assert args["start"] == PAGE_SIZE


def test_step10b_query_args_take_the_appid_from_params(monkeypatch):
    _patch_params(monkeypatch, steam_appid=APPID + 1)
    args = steam_listings.listings_query_args(GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID)
    assert args["appid"] == APPID + 1


def test_step10b_query_args_float_min_is_the_structural_zero():
    """Entscheidung 3: die Untergrenze ist strukturell 0 - keine Stellschraube."""
    args = steam_listings.listings_query_args(
        GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID, FN_TARGET_FLOAT_MAX
    )
    only = args["propertyFilters"][str(WEAR_PROPERTY_ID)]
    assert only["float_min"] == 0
    assert only["float_max"] == FN_TARGET_FLOAT_MAX


@pytest.mark.parametrize("bad", ["0.07", True, b"0.07"])
def test_step10b_query_args_reject_a_float_max_that_is_not_a_number(bad):
    """Ein Text oder ein Flag im Filter waere eine geratene Anfrage (CLAUDE.md)."""
    with pytest.raises(TypeError):
        steam_listings.listings_query_args(GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID, bad)


def test_step10b_query_args_reject_a_negative_float_max():
    with pytest.raises(ValueError):
        steam_listings.listings_query_args(GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID, -0.01)


def test_step10b_query_args_reject_a_negative_start():
    with pytest.raises(ValueError):
        steam_listings.listings_query_args(GROUP_ID, -1, WEAR_PROPERTY_ID)


def test_step10b_query_args_reject_a_non_positive_property_id():
    with pytest.raises(ValueError):
        steam_listings.listings_query_args(GROUP_ID, PLAIN_START, 0)


def test_step10b_query_args_reject_an_empty_or_non_text_group_id():
    with pytest.raises(ValueError):
        steam_listings.listings_query_args("", PLAIN_START, WEAR_PROPERTY_ID)
    with pytest.raises(TypeError):
        steam_listings.listings_query_args(APPID, PLAIN_START, WEAR_PROPERTY_ID)


def test_step10b_query_args_survive_the_url_encoding_unchanged():
    """#23: `?q=<Aktion>&qp=<JSON>`; zurueckdecodiert steht exakt dasselbe Objekt da."""
    args = steam_listings.listings_query_args(
        GROUP_ID, PAGE_SIZE, WEAR_PROPERTY_ID, FN_MAX_FLOAT
    )
    url = steam_client.query_action_url(
        steam_client.ACTIONS_PATH, steam_client.ACTION_LISTINGS, [args]
    )
    assert url.startswith(
        "https://steamcommunity.com/market/actions?q=QueryListingsForItem&qp="
    )
    assert _qp(url) == [args]
    for raw in (" ", '"', "{", "}", "[", "]", ","):
        assert raw not in url.split("qp=", 1)[1]


# --- parse_listings_response: reale Antwort ohne Filter (Gate) ---------------------------------

@pytest.fixture(scope="module")
def plain_page():
    return steam_listings.parse_listings_response(PLAIN_BODY, IDS)


@pytest.fixture(scope="module")
def fn_page():
    return steam_listings.parse_listings_response(FN_BODY, IDS)


def test_step10b_gate_plain_response_header(plain_page):
    """Gate: 20 Listings ohne Filter, `total_count` 34020, `more`, `start` 0."""
    assert plain_page.start == PLAIN_START
    assert plain_page.total_count == PLAIN_TOTAL_COUNT
    assert plain_page.more is PLAIN_MORE
    assert len(plain_page.listings) == PAGE_SIZE
    assert isinstance(plain_page.listings, tuple)


def test_step10b_gate_plain_first_listing_is_exact(plain_page):
    """Erstes Listing der realen Antwort, Feld fuer Feld (Befund I)."""
    listing = plain_page.listings[0]
    listing_id, asset_id, price, fee, float_text, seed, name = EXPECTED_PLAIN[0]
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
    assert listing.inspect_link == FIRST_PLAIN_INSPECT_LINK


@pytest.mark.parametrize("index", range(PAGE_SIZE))
def test_step10b_plain_listings_match_the_fixture(plain_page, index):
    listing = plain_page.listings[index]
    listing_id, asset_id, price, fee, float_text, seed, name = EXPECTED_PLAIN[index]
    assert (listing.listing_id, listing.asset_id) == (listing_id, asset_id)
    assert (listing.seller_price_cent, listing.fee_cent) == (price, fee)
    assert listing.market_hash_name == name
    assert listing.float_text == float_text
    assert listing.paintseed == seed


def test_step10b_plain_money_is_cent_int_and_adds_up(plain_page):
    """3.2 B1: Kaeuferpreis = `unPrice + unFee`, alles `int` in Cent (CLAUDE.md)."""
    for listing in plain_page.listings:
        for value in (listing.buyer_price_cent, listing.seller_price_cent, listing.fee_cent):
            assert type(value) is int
        assert listing.buyer_price_cent == listing.seller_price_cent + listing.fee_cent


def test_step10b_plain_listings_are_all_usable(plain_page):
    """1.3: alle 20 Listings der Antwort haben einen Float und sind damit Kandidaten."""
    assert all(steam_listings.usable(listing) for listing in plain_page.listings)
    assert all(type(listing.float_text) is str for listing in plain_page.listings)


def test_step10b_float_value_arrives_as_json_number_and_stays_text(plain_page):
    """Befund H: die Antwort schreibt eine rohe JSON-Zahl; nur `parse_float=str` haelt sie."""
    raw = f'"float_value":{EXPECTED_PLAIN[0][4]}'
    assert raw in PLAIN_BODY
    assert f'"float_value":"{EXPECTED_PLAIN[0][4]}"' not in PLAIN_BODY
    assert plain_page.listings[0].float_text == EXPECTED_PLAIN[0][4]


def test_step10b_plain_floats_normalise_into_the_safari_mesh_range(plain_page):
    """2.2: der Originaltext geht unveraendert in `floatcalc.norm` (Range aus dem Schema)."""
    for listing in plain_page.listings:
        assert 0.0 <= floatcalc.norm(listing.float_text, RANGE_MIN, RANGE_MAX) <= 1.0


def test_step10b_parser_follows_the_property_ids_it_is_given(plain_page):
    """Entscheidung 2/4: Wear und Paintseed kommen aus den uebergebenen Ids, nie aus 1/2."""
    swapped = steam_listings.parse_listings_response(
        PLAIN_BODY,
        steam_listings.PropertyIds(wear=SEED_PROPERTY_ID, paintseed=WEAR_PROPERTY_ID),
    )
    assert swapped.listings[0].float_text is None
    assert swapped.listings[0].paintseed is None
    assert plain_page.listings[0].float_text == EXPECTED_PLAIN[0][4]


# --- parse_listings_response: reale Antwort mit Float-Filter (Gate) ----------------------------

def test_step10b_gate_float_filtered_response_header(fn_page):
    """Gate: `float_max 0.07` liefert `total_count` 163 und 20 Listings der ersten Seite."""
    assert fn_page.start == PLAIN_START
    assert fn_page.total_count == FN_TOTAL_COUNT
    assert fn_page.more is True
    assert len(fn_page.listings) == PAGE_SIZE


@pytest.mark.parametrize("index", range(PAGE_SIZE))
def test_step10b_float_filtered_listings_match_the_fixture(fn_page, index):
    listing = fn_page.listings[index]
    listing_id, asset_id, price, fee, float_text, seed, name = EXPECTED_FN[index]
    assert (listing.listing_id, listing.asset_id) == (listing_id, asset_id)
    assert (listing.seller_price_cent, listing.fee_cent) == (price, fee)
    assert listing.buyer_price_cent == price + fee
    assert listing.market_hash_name == name
    assert listing.float_text == float_text
    assert listing.paintseed == seed


def test_step10b_gate_float_filter_returns_only_factory_new(fn_page):
    """Gate: der serverseitige Bereichsfilter waehlt die Wear-Stufe (Entscheidung 1)."""
    assert all(
        listing.market_hash_name.endswith("(Factory New)") for listing in fn_page.listings
    )
    assert all(float(listing.float_text) <= FN_MAX_FLOAT for listing in fn_page.listings)
    assert max(float(listing.float_text) for listing in fn_page.listings) == float(
        FN_MAX_FLOAT_TEXT
    )


def test_step10b_gate_every_filtered_listing_passes_the_exact_norm_check(fn_page):
    """Befund F: 20 von 20 erfuellen `norm <= avgNorm_max(FN)` - die Nachpruefung bleibt Pflicht.

    Der Server rechnet float32 und filtert gegen `float_max`; verbindlich ist 3.3
    (`norm <= avgNorm_max`). Hier stimmen beide ueberein, das ist eine Stichprobe.
    """
    passing = [
        listing
        for listing in fn_page.listings
        if floatcalc.norm(listing.float_text, RANGE_MIN, RANGE_MAX) <= FN_AVG_NORM_MAX
    ]
    assert len(passing) == PAGE_SIZE
    assert FN_AVG_NORM_MAX == 0.013378378378378387
    assert all(float(listing.float_text) <= FN_TARGET_FLOAT_MAX for listing in fn_page.listings)


def test_step10b_gate_cheapest_filtered_listing_is_the_pinned_price(fn_page):
    """3.2 B1: der guenstigste Kaeuferpreis der Seite ist 1078 ct (`unPrice + unFee`)."""
    prices = [listing.buyer_price_cent for listing in fn_page.listings]
    assert min(prices) == FN_CHEAPEST_BUYER_CENT
    assert prices[0] == FN_CHEAPEST_BUYER_CENT


def test_step10b_response_order_is_not_strictly_ascending_by_buyer_price(fn_page):
    """Befund G: drei Inversionen - kein Modul darf sich auf die Reihenfolge verlassen."""
    prices = [listing.buyer_price_cent for listing in fn_page.listings]
    inversions = [i for i in range(len(prices) - 1) if prices[i] > prices[i + 1]]
    assert inversions == [5, 7, 17]
    assert prices != sorted(prices)


# --- Belege: leere Antworten sind gueltig (Entscheidung 1) -------------------------------------

@pytest.mark.parametrize("case", sorted(EMPTY_BODIES))
def test_step10b_empty_responses_are_valid_pages_without_listings(case):
    """`strItemName` als Hash-Name/Bucket-ID und der Facettenfilter liefern nichts - kein Fehler."""
    page = steam_listings.parse_listings_response(EMPTY_BODIES[case], IDS)
    assert page.total_count == 0
    assert page.listings == ()
    assert page.more is False
    assert page.start == PLAIN_START


# --- parse_listings_response: Fehlerfaelle (Entscheidung 4, #22 "Seite unbrauchbar") -----------

def test_step10b_foreign_currency_makes_the_response_unusable():
    """Entscheidung 7 aus Schritt 10: eine fremde Waehrung wird nie umgerechnet."""
    assert FOREIGN_LISTINGS_BODY != PLAIN_BODY
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listings_response(FOREIGN_LISTINGS_BODY, IDS)


def test_step10b_currency_expectation_comes_from_params(monkeypatch):
    _patch_params(monkeypatch, steam_currency_id=CURRENCY_ID + 1)
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listings_response(PLAIN_BODY, IDS)


@pytest.mark.parametrize(
    "body",
    [
        "kein JSON",
        "{}",
        '{"success": true}',
        '{"data": []}',
        '{"data": {"start": 0, "total_count": 1, "more": true}}',
        '{"data": {"start": 0, "total_count": 1, "listings": []}}',
        '{"data": {"start": 0, "more": true, "listings": []}}',
        '{"data": {"start": 0, "total_count": 1, "more": "ja", "listings": []}}',
    ],
)
def test_step10b_unreadable_response_raises_listing_page_error(body):
    """#22/Entscheidung 4: jeder Fehler macht die ganze Antwort unbrauchbar, nichts wird geraten."""
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listings_response(body, IDS)


def test_step10b_html_page_is_not_a_query_action_response():
    """Entscheidung 22: der HTML-Fallbacktext ist keine Query-Action-Antwort."""
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_listings_response(PAGE_HTML, IDS)


def test_step10b_listing_without_wear_property_stays_float_unknown():
    """1.3: ein Listing ohne `float_value` bleibt `float_unknown`, die Seite bleibt gueltig."""
    data = _data(PLAIN_BODY)
    first = json.loads(json.dumps(data["listings"][0]))
    first["asset"]["asset_properties"] = [
        prop
        for prop in first["asset"]["asset_properties"]
        if prop["propertyid"] != WEAR_PROPERTY_ID
    ]
    page = steam_listings.parse_listings_response(
        _wrap(_sub_page(data, PLAIN_START, [first], True)), IDS
    )
    assert page.listings[0].float_text is None
    assert steam_listings.usable(page.listings[0]) is False
    assert page.listings[0].paintseed == EXPECTED_PLAIN[0][5]


# --- parse_description_group (Entscheidung 1) --------------------------------------------------

def test_step10b_gate_description_yields_group_and_bucket_id():
    """`QueryDescription` liefert die Gruppen-ID `G...` und die Bucket-ID dieser Wear."""
    assert steam_listings.parse_description_group(DESCRIPTION_BODY) == (
        GROUP_ID,
        BUCKET_ID_FN,
    )


def test_step10b_description_belongs_to_the_requested_wear():
    """Beleg fuer Entscheidung 1: die Gruppe ist wear-uebergreifend, der Bucket ist es nicht."""
    data = json.loads(DESCRIPTION_BODY)["data"]
    assert data["market_hash_name"] == NAME_FN
    assert data["market_name_inside_group"] == "Factory New"
    assert data["market_bucket_group_id"] == GROUP_ID
    assert data["market_bucket_id"] != GROUP_ID


@pytest.mark.parametrize("field", ["market_bucket_group_id", "market_bucket_id"])
def test_step10b_description_without_a_field_is_unusable(field):
    """Ohne die Gruppen-ID wird nichts geraten: `ListingPageError` statt eines Namens.

    Die Bucket-ID ist nur Beleg (Entscheidung 1) und darf fehlen (Antwort des Teamleiters):
    dann steht dort `None`, nie ein geratener Wert.
    """
    data = json.loads(DESCRIPTION_BODY)["data"]
    data.pop(field)
    body = json.dumps({"data": data})
    if field == "market_bucket_id":
        assert steam_listings.parse_description_group(body) == (GROUP_ID, None)
        return
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_description_group(body)


@pytest.mark.parametrize("body", ["kein JSON", "{}", '{"data": []}', '{"data": null}'])
def test_step10b_unreadable_description_raises_listing_page_error(body):
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_description_group(body)


def test_step10b_description_with_empty_group_id_is_unusable():
    data = json.loads(DESCRIPTION_BODY)["data"]
    data["market_bucket_group_id"] = ""
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.parse_description_group(json.dumps({"data": data}))


# --- db: market_groups (1.2, Entscheidung 1) ---------------------------------------------------

def test_step10b_db_market_group_roundtrip(conn):
    db.set_market_group(conn, NAME_FN, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    assert db.get_market_group(conn, NAME_FN) == (GROUP_ID, BUCKET_ID_FN)


def test_step10b_db_market_group_unknown_name_is_none(conn):
    """Ohne Eintrag wird nichts geraten - der Client fragt dann `QueryDescription`."""
    assert db.get_market_group(conn, NAME_FN) is None


def test_step10b_db_market_group_upsert_replaces_the_row(conn):
    db.set_market_group(conn, NAME_FN, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    later = (NOW + datetime.timedelta(days=1)).isoformat()
    db.set_market_group(conn, NAME_FN, "G999", "B999", later)
    assert db.get_market_group(conn, NAME_FN) == ("G999", "B999")
    (count,) = conn.execute("SELECT COUNT(*) FROM market_groups").fetchone()
    assert count == 1
    (recorded,) = conn.execute(
        "SELECT recorded_at FROM market_groups WHERE market_hash_name = ?", (NAME_FN,)
    ).fetchone()
    assert recorded == later


def test_step10b_db_market_group_allows_a_missing_bucket_id(conn):
    """`bucket_id` ist nur Beleg (je Wear); die Gruppen-ID ist das Arbeitsdatum."""
    db.set_market_group(conn, NAME_FN, GROUP_ID, None, NOW.isoformat())
    assert db.get_market_group(conn, NAME_FN) == (GROUP_ID, None)


def test_step10b_db_market_group_keeps_names_apart(conn):
    db.set_market_group(conn, NAME_FN, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    assert db.get_market_group(conn, NAME_FT) is None


@pytest.mark.parametrize("bad", [APPID, None, b"G1"])
def test_step10b_db_market_group_rejects_a_non_text_group_id(conn, bad):
    with pytest.raises(TypeError):
        db.set_market_group(conn, NAME_FN, bad, BUCKET_ID_FN, NOW.isoformat())


def test_step10b_db_market_group_rejects_an_empty_group_id(conn):
    with pytest.raises(ValueError):
        db.set_market_group(conn, NAME_FN, "", BUCKET_ID_FN, NOW.isoformat())


# --- db: asset_properties (1.2, Entscheidung 2) ------------------------------------------------

def test_step10b_db_asset_property_roundtrip(conn):
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    db.set_asset_property(
        conn, steam_listings.SEED_PROPERTY_NAME, SEED_PROPERTY_ID, NOW.isoformat()
    )
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) == WEAR_PROPERTY_ID
    assert db.get_asset_property(conn, steam_listings.SEED_PROPERTY_NAME) == SEED_PROPERTY_ID


def test_step10b_db_asset_property_unknown_name_is_none(conn):
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) is None


def test_step10b_db_asset_property_upsert_replaces_the_row(conn):
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    later = (NOW + datetime.timedelta(days=1)).isoformat()
    db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID + 1, later)
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) == WEAR_PROPERTY_ID + 1
    (count,) = conn.execute("SELECT COUNT(*) FROM asset_properties").fetchone()
    assert count == 1


@pytest.mark.parametrize("bad", [0, -1])
def test_step10b_db_asset_property_rejects_a_non_positive_id(conn, bad):
    """Eine Property-Id ist immer positiv; 0 waere ein stillschweigendes 'unbekannt'."""
    with pytest.raises(ValueError):
        db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, bad, NOW.isoformat())


def test_step10b_db_asset_property_check_constraint_is_in_the_schema(conn):
    """CHECK (property_id > 0) steht im Schema, nicht nur in der Python-Pruefung."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO asset_properties (name, property_id, recorded_at) VALUES (?, ?, ?)",
            (steam_listings.WEAR_PROPERTY_NAME, 0, NOW.isoformat()),
        )


@pytest.mark.parametrize("bad", [True, "2", 2.0])
def test_step10b_db_asset_property_rejects_a_non_int_id(conn, bad):
    with pytest.raises(TypeError):
        db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, bad, NOW.isoformat())


def test_step10b_db_new_tables_survive_a_reconnect(tmp_path):
    """v7.1 #20/#21: was einmal ermittelt wurde, bleibt ueber Scans hinweg bekannt."""
    path = tmp_path / "trade.sqlite"
    first = db.connect(path)
    db.set_market_group(first, NAME_FN, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    db.set_asset_property(
        first, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    first.close()
    second = db.connect(path)
    assert db.get_market_group(second, NAME_FN) == (GROUP_ID, BUCKET_ID_FN)
    assert db.get_asset_property(second, steam_listings.WEAR_PROPERTY_NAME) == WEAR_PROPERTY_ID


# --- ListingsClient.group_id (Entscheidung 1) --------------------------------------------------

def test_step10b_client_group_id_asks_query_description_once(conn, clock):
    """Erste Frage: eine `QueryDescription`-Anfrage, danach steht die Gruppe in der DB."""
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    assert client.group_id(NAME_FT) == GROUP_ID
    assert query.count == 1
    url = query.calls[0]
    assert _action_of(url) == steam_listings.ACTION_DESCRIPTION
    assert _qp(url) == [APPID, NAME_FT]
    assert db.get_market_group(conn, NAME_FT) == (GROUP_ID, BUCKET_ID_FN)
    assert client.unavailable == {}


def test_step10b_client_group_id_is_recorded_with_the_clock(conn, clock):
    query = _QueryTransport()
    _client(conn, clock, query_transport=query).group_id(NAME_FT)
    (recorded,) = conn.execute(
        "SELECT recorded_at FROM market_groups WHERE market_hash_name = ?", (NAME_FT,)
    ).fetchone()
    assert recorded == NOW.isoformat()


def test_step10b_client_group_id_comes_from_the_db_without_a_request(conn, clock):
    """Entscheidung 1: einmal ermittelt, nie wieder gefragt - die Gruppe ist stabil."""
    db.set_market_group(conn, NAME_FT, GROUP_ID, BUCKET_ID_FN, NOW.isoformat())
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    assert client.group_id(NAME_FT) == GROUP_ID
    assert query.count == 0


def test_step10b_client_group_id_is_asked_only_once_per_name(conn, clock):
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    assert client.group_id(NAME_FT) == client.group_id(NAME_FT) == GROUP_ID
    assert query.count == 1


def test_step10b_client_group_id_is_not_cached_in_api_cache(conn, clock):
    """Entscheidung 21: die Description hat keine TTL - sie steht in `market_groups`."""
    query = _QueryTransport()
    _client(conn, clock, query_transport=query).group_id(NAME_FT)
    assert all(DESCRIPTION_BODY != row["body"] for row in _cache_rows(conn))


def test_step10b_client_group_id_transport_error_marks_the_name(conn, clock):
    query = _QueryTransport(description=OSError("Verbindung abgebrochen"))
    client = _client(conn, clock, query_transport=query)
    assert client.group_id(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_NO_GROUP_ID
    )
    assert db.get_market_group(conn, NAME_FT) is None


def test_step10b_client_group_id_unreadable_description_marks_the_name(conn, clock):
    query = _QueryTransport(description='{"data": {}}')
    client = _client(conn, clock, query_transport=query)
    assert client.group_id(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_NO_GROUP_ID
    )
    assert db.get_market_group(conn, NAME_FT) is None


def test_step10b_client_without_query_transport_has_no_group_id(conn, clock):
    """Entscheidung 20: ohne Query-Weg gibt es keine Gruppen-ID - und keine Anfrage."""
    transport = _Transport()
    client = _client(conn, clock, transport=transport)
    assert client.group_id(NAME_FT) is None
    assert transport.count == 0
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_NO_GROUP_ID
    )


def test_step10b_client_group_id_costs_one_request_of_the_budget(conn, clock):
    """3.4: die Description ist eine Steam-Anfrage wie jede andere."""
    budget = steam_client.RequestBudget(1)
    client = _client(conn, clock, query_transport=_QueryTransport(), budget=budget)
    assert client.group_id(NAME_FT) == GROUP_ID
    assert budget.remaining == 0


def test_step10b_client_group_id_without_budget_raises_before_the_request(conn, clock):
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query, budget=steam_client.RequestBudget(0))
    with pytest.raises(steam_client.BudgetExhausted):
        client.group_id(NAME_FT)
    assert query.count == 0


# --- ListingsClient.resolve_property_ids (Entscheidungen 2 und 18) -----------------------------

def test_step10b_client_resolves_property_ids_from_the_page_once(conn, clock):
    """Die Ids kommen aus dem `AssetPropertySchema` der SSR-Seite und bleiben in der DB."""
    transport = _Transport()
    query = _QueryTransport()
    client = _client(conn, clock, transport=transport, query_transport=query)
    ids = client.resolve_property_ids(NAME_FT)
    assert ids == steam_listings.PropertyIds(wear=WEAR_PROPERTY_ID, paintseed=SEED_PROPERTY_ID)
    assert transport.count == 1
    assert query.count == 0
    assert urlsplit(transport.calls[0]).path.startswith(f"/market/listings/{APPID}/")
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) == WEAR_PROPERTY_ID
    assert db.get_asset_property(conn, steam_listings.SEED_PROPERTY_NAME) == SEED_PROPERTY_ID
    assert client.resolve_property_ids(NAME_FT) == ids
    assert transport.count == 1


def test_step10b_client_property_ids_come_from_the_db_without_a_request(conn, clock):
    """Entscheidung 2: keine hart kodierte 1/2 - und keine zweite Seitenanfrage."""
    db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, 7, NOW.isoformat())
    db.set_asset_property(conn, steam_listings.SEED_PROPERTY_NAME, 8, NOW.isoformat())
    transport = _Transport()
    client = _client(conn, clock, transport=transport)
    assert client.resolve_property_ids(NAME_FT) == steam_listings.PropertyIds(wear=7, paintseed=8)
    assert transport.count == 0


def test_step10b_client_property_ids_with_only_one_stored_id_are_refetched(conn, clock):
    """Halbe Kenntnis ist keine Kenntnis: fehlt eine der beiden Ids, wird neu gelesen."""
    db.set_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME, 7, NOW.isoformat())
    transport = _Transport()
    client = _client(conn, clock, transport=transport)
    assert client.resolve_property_ids(NAME_FT) == IDS
    assert transport.count == 1


def test_step10b_client_property_ids_transport_error_yields_none(conn, clock):
    transport = _Transport(OSError("Verbindung abgebrochen"))
    client = _client(conn, clock, transport=transport)
    assert client.resolve_property_ids(NAME_FT) is None
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) is None
    assert (NAME_FT, steam_listings.ENDPOINT_LISTINGS) in client.unavailable


def test_step10b_client_property_ids_from_an_unusable_page_yield_none(conn, clock):
    """#22: eine Seite ohne SSR-JSON ist unbrauchbar - es wird keine Id geraten."""
    client = _client(conn, clock, transport=_Transport("<html><body>kein SSR</body></html>"))
    assert client.resolve_property_ids(NAME_FT) is None
    assert db.get_asset_property(conn, steam_listings.SEED_PROPERTY_NAME) is None


# --- ListingsClient.query_listings (Gate: Cache, Budget, Ausfaelle) ----------------------------

def test_step10b_gate_client_first_call_resolves_group_ids_and_listings(conn, clock):
    """Erster Aufruf: 1x Description, 1x Seite (Property-Ids), 1x Listings - dann steht alles."""
    transport = _Transport()
    query = _QueryTransport()
    client = _client(conn, clock, transport=transport, query_transport=query)
    page = client.query_listings(NAME_FT)
    assert page is not None
    assert (page.start, page.total_count, page.more) == (
        PLAIN_START,
        PLAIN_TOTAL_COUNT,
        PLAIN_MORE,
    )
    assert [listing.listing_id for listing in page.listings] == [
        row[0] for row in EXPECTED_PLAIN
    ]
    assert len(query.calls_for(steam_listings.ACTION_DESCRIPTION)) == 1
    assert len(query.calls_for(steam_client.ACTION_LISTINGS)) == 1
    assert transport.count == 1
    assert db.get_market_group(conn, NAME_FT) == (GROUP_ID, BUCKET_ID_FN)
    assert db.get_asset_property(conn, steam_listings.WEAR_PROPERTY_NAME) == WEAR_PROPERTY_ID
    assert client.unavailable == {}


def test_step10b_gate_client_sends_the_group_id_and_the_stored_property_id(conn, clock):
    """Entscheidung 1/2: `strItemName` ist die Gruppen-ID, die Filter-Id kommt aus der DB."""
    _seed_known(conn, wear_id=5, seed_id=6)
    query = _QueryTransport(
        listings={(PLAIN_START, FN_MAX_FLOAT): FN_BODY, (PLAIN_START, None): PLAIN_BODY}
    )
    client = _client(conn, clock, query_transport=query)
    client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT)
    (url,) = query.calls_for(steam_client.ACTION_LISTINGS)
    args = _qp(url)[0]
    assert args == steam_listings.listings_query_args(GROUP_ID, PLAIN_START, 5, FN_MAX_FLOAT)
    assert args["strItemName"] == GROUP_ID
    assert NAME_FT not in url
    assert set(args["propertyFilters"]) == {"5"}


def test_step10b_gate_client_float_max_returns_the_factory_new_page(conn, clock):
    """Gate: mit `float_max 0.07` liefert der Server 163 Treffer, alle Factory New."""
    _seed_known(conn)
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    page = client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT)
    assert page.total_count == FN_TOTAL_COUNT
    assert len(page.listings) == PAGE_SIZE
    assert all(listing.market_hash_name == NAME_FN for listing in page.listings)
    assert min(listing.buyer_price_cent for listing in page.listings) == FN_CHEAPEST_BUYER_CENT


def test_step10b_client_caches_the_listings_response_under_the_documented_key(conn, clock):
    """Entscheidung 5: Endpunkt `listings`, Schluessel `Aktion|name|start|repr(float_max)`."""
    _seed_known(conn)
    client = _client(conn, clock, query_transport=_QueryTransport())
    client.query_listings(NAME_FT)
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(NAME_FT, PLAIN_START, None)
    ) == (NOW.isoformat(), PLAIN_BODY)


def test_step10b_client_second_call_within_ttl_makes_no_request(conn, clock):
    _seed_known(conn)
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    first = client.query_listings(NAME_FT)
    clock.advance(minutes=LISTINGS_TTL_MIN - 1)
    second = client.query_listings(NAME_FT)
    assert query.count == 1
    assert second == first


def test_step10b_client_refetches_at_the_ttl_boundary(conn, clock):
    _seed_known(conn)
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    client.query_listings(NAME_FT)
    clock.advance(minutes=LISTINGS_TTL_MIN)
    client.query_listings(NAME_FT)
    assert query.count == 2


def test_step10b_client_cache_key_separates_the_float_filter(conn, clock):
    """Ohne und mit Filter sind zwei verschiedene Antworten - nie derselbe Eintrag."""
    _seed_known(conn)
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    plain = client.query_listings(NAME_FT)
    filtered = client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT)
    assert query.count == 2
    assert plain.total_count == PLAIN_TOTAL_COUNT
    assert filtered.total_count == FN_TOTAL_COUNT
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(NAME_FT, PLAIN_START, FN_MAX_FLOAT)
    ) is not None


def test_step10b_client_cache_key_separates_pages(conn, clock):
    _seed_known(conn)
    data = _data(PLAIN_BODY)
    query = _QueryTransport(
        listings={
            (PLAIN_START, None): PLAIN_BODY,
            (PAGE_SIZE, None): _wrap(_sub_page(data, PAGE_SIZE, data["listings"][:1], False)),
        }
    )
    client = _client(conn, clock, query_transport=query)
    client.query_listings(NAME_FT)
    client.query_listings(NAME_FT, start=PAGE_SIZE)
    assert query.count == 2
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(NAME_FT, PAGE_SIZE, None)
    ) is not None


def test_step10b_client_cache_hit_costs_no_budget(conn, clock):
    """v7.1 #21: ein frischer Cache-Treffer kostet weder Anfrage noch Budget."""
    _seed_known(conn)
    budget = steam_client.RequestBudget.from_params()
    client = _client(conn, clock, query_transport=_QueryTransport(), budget=budget)
    client.query_listings(NAME_FT)
    remaining = budget.remaining
    client.query_listings(NAME_FT)
    assert budget.remaining == remaining


def test_step10b_client_first_call_costs_three_requests(conn, clock):
    """3.4: Description, Seite und Listings sind drei Steam-Anfragen."""
    budget = steam_client.RequestBudget(3)
    client = _client(conn, clock, query_transport=_QueryTransport(), budget=budget)
    assert client.query_listings(NAME_FT) is not None
    assert budget.remaining == 0


def test_step10b_client_spends_budget_before_each_transport(conn, clock):
    """3.4: das Budget wird vor der Anfrage gebucht; danach faellt der Scan aus."""
    transport = _Transport()
    query = _QueryTransport()
    budget = steam_client.RequestBudget(2)
    client = _client(conn, clock, transport=transport, query_transport=query, budget=budget)
    with pytest.raises(steam_client.BudgetExhausted):
        client.query_listings(NAME_FT)
    assert transport.count + query.count == 2
    assert budget.remaining == 0


def test_step10b_client_empty_budget_makes_no_request(conn, clock):
    transport = _Transport()
    query = _QueryTransport()
    client = _client(
        conn,
        clock,
        transport=transport,
        query_transport=query,
        budget=steam_client.RequestBudget(0),
    )
    with pytest.raises(steam_client.BudgetExhausted):
        client.query_listings(NAME_FT)
    assert transport.count == 0
    assert query.count == 0


def test_step10b_client_budget_exhausted_is_never_swallowed(conn, clock):
    """CLAUDE.md/3.4: ein leeres Budget beendet den Scan, es liefert kein leeres Ergebnis."""
    _seed_known(conn)
    client = _client(
        conn, clock, query_transport=_QueryTransport(), budget=steam_client.RequestBudget(0)
    )
    with pytest.raises(steam_client.BudgetExhausted):
        client.query_listings(NAME_FT)


def test_step10b_client_without_group_id_returns_none_with_reason(conn, clock):
    """Ohne Gruppen-ID wird nichts gefragt: `strItemName` waere geraten (Entscheidung 1)."""
    query = _QueryTransport(description='{"data": {}}')
    client = _client(conn, clock, query_transport=query)
    assert client.query_listings(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_NO_GROUP_ID
    )
    assert query.calls_for(steam_client.ACTION_LISTINGS) == []


def test_step10b_client_without_property_ids_returns_none_with_reason(conn, clock):
    """Ohne Wear-Id kann kein Float-Filter gebaut werden - der Skin faellt sichtbar aus."""
    query = _QueryTransport()
    client = _client(
        conn,
        clock,
        transport=_Transport("<html><body>kein SSR</body></html>"),
        query_transport=query,
    )
    assert client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_NO_PROPERTY_IDS
    )
    assert query.calls_for(steam_client.ACTION_LISTINGS) == []


def test_step10b_client_listings_transport_error_marks_the_name(conn, clock):
    _seed_known(conn)
    query = _QueryTransport(listings={(PLAIN_START, None): OSError("abgebrochen")})
    client = _client(conn, clock, query_transport=query)
    assert client.query_listings(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_TRANSPORT_ERROR
    )
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(NAME_FT, PLAIN_START, None)
    ) is None


def test_step10b_client_unreadable_listings_response_marks_the_name(conn, clock):
    """Entscheidung 4: eine unlesbare Antwort wird nicht gecacht und macht kein Listing."""
    _seed_known(conn)
    query = _QueryTransport(listings={(PLAIN_START, None): '{"data": {}}'})
    client = _client(conn, clock, query_transport=query)
    assert client.query_listings(NAME_FT) is None
    assert client.unavailable[(NAME_FT, steam_listings.ENDPOINT_LISTINGS)] == (
        steam_listings.REASON_PARSE_ERROR
    )
    assert db.get_cached(
        conn, steam_listings.ENDPOINT_LISTINGS, _cache_key(NAME_FT, PLAIN_START, None)
    ) is None


def test_step10b_client_requires_an_aware_clock(conn):
    _seed_known(conn)
    client = _client(
        conn, lambda: NOW.replace(tzinfo=None), query_transport=_QueryTransport()
    )
    with pytest.raises(ValueError):
        client.query_listings(NAME_FT)


# --- Fallback auf die HTML-Seite (#23: "Listing-Seite als HTML bleibt Fallback") ---------------

def test_step10b_gate_client_without_query_transport_uses_the_html_page(conn, clock):
    """Gate: ohne Query-Weg verhaelt sich der Client exakt wie in Schritt 10."""
    transport = _Transport()
    client = _client(conn, clock, transport=transport)
    page = client.query_listings(NAME_FT)
    assert page is not None
    assert page.total_count == HTML_TOTAL_COUNT
    assert len(page.listings) == PAGE_SIZE
    assert page.listings[0].listing_id == HTML_FIRST_LISTING_ID
    assert transport.count == 1
    assert page == client.fetch_page(NAME_FT, PLAIN_START)


def test_step10b_client_fallback_ignores_the_float_filter(conn, clock):
    """Entscheidung 23: die HTML-Seite kennt keinen serverseitigen Filter - der Aufrufer prueft."""
    transport = _Transport()
    client = _client(conn, clock, transport=transport)
    page = client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT)
    assert page.total_count == HTML_TOTAL_COUNT
    assert transport.count == 1


def test_step10b_cached_html_never_corrupts_a_query_listings_result(conn, clock):
    """Entscheidung 22: derselbe Cache-Schluessel darf die Formate nie vermischen."""
    _seed_known(conn)
    fallback = _client(conn, clock, transport=_Transport())
    assert fallback.query_listings(NAME_FT).total_count == HTML_TOTAL_COUNT
    query = _QueryTransport()
    client = _client(conn, clock, query_transport=query)
    page = client.query_listings(NAME_FT)
    assert page is not None
    assert page.total_count == PLAIN_TOTAL_COUNT
    assert [listing.listing_id for listing in page.listings] == [
        row[0] for row in EXPECTED_PLAIN
    ]


def test_step10b_cached_query_response_never_corrupts_fetch_page(conn, clock):
    """Gegenrichtung: ein JSON-Eintrag darf die HTML-Seite aus Schritt 10 nicht kaputt machen."""
    _seed_known(conn)
    client = _client(conn, clock, transport=_Transport(), query_transport=_QueryTransport())
    assert client.query_listings(NAME_FT).total_count == PLAIN_TOTAL_COUNT
    page = client.fetch_page(NAME_FT, PLAIN_START)
    assert page is not None
    assert page.total_count == HTML_TOTAL_COUNT


# --- iter_query_listings (Entscheidung 5, #22 Entscheidung 14) ---------------------------------

def _two_pages(float_max=None):
    """Zwei synthetische Seiten aus der realen Antwort: 2 Listings, dann 1 Listing."""
    data = _data(PLAIN_BODY)
    listings = data["listings"]
    return {
        (PLAIN_START, float_max): _wrap(_sub_page(data, PLAIN_START, listings[:2], True)),
        (2, float_max): _wrap(_sub_page(data, 2, listings[2:3], False)),
    }


def test_step10b_iter_query_listings_follows_more_over_two_pages(conn, clock):
    _seed_known(conn)
    query = _QueryTransport(listings=_two_pages())
    client = _client(conn, clock, query_transport=query)
    found = list(client.iter_query_listings(NAME_FT, 10))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED_PLAIN[:3]]
    assert len(query.calls_for(steam_client.ACTION_LISTINGS)) == 2
    starts = [_qp(url)[0]["start"] for url in query.calls_for(steam_client.ACTION_LISTINGS)]
    assert starts == [PLAIN_START, 2]


def test_step10b_iter_query_listings_stops_at_max_pages(conn, clock):
    _seed_known(conn)
    query = _QueryTransport(listings=_two_pages())
    client = _client(conn, clock, query_transport=query)
    found = list(client.iter_query_listings(NAME_FT, 1))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED_PLAIN[:2]]
    assert len(query.calls_for(steam_client.ACTION_LISTINGS)) == 1


def test_step10b_iter_query_listings_stops_at_an_unusable_page(conn, clock):
    """Eine unbrauchbare Antwort beendet den Durchlauf; nichts wird geraten (#22)."""
    _seed_known(conn)
    pages = _two_pages()
    pages[(2, None)] = '{"data": {}}'
    query = _QueryTransport(listings=pages)
    client = _client(conn, clock, query_transport=query)
    found = list(client.iter_query_listings(NAME_FT, 10))
    assert [listing.listing_id for listing in found] == [row[0] for row in EXPECTED_PLAIN[:2]]
    assert (NAME_FT, steam_listings.ENDPOINT_LISTINGS) in client.unavailable


def test_step10b_iter_query_listings_stops_on_a_page_without_listings(conn, clock):
    """`more` ohne Fortschritt darf keine Endlosschleife werden (Entscheidung 14)."""
    _seed_known(conn)
    data = _data(PLAIN_BODY)
    query = _QueryTransport(
        listings={(PLAIN_START, None): _wrap(_sub_page(data, PLAIN_START, [], True))}
    )
    client = _client(conn, clock, query_transport=query)
    assert list(client.iter_query_listings(NAME_FT, 10)) == []
    assert len(query.calls_for(steam_client.ACTION_LISTINGS)) == 1


def test_step10b_iter_query_listings_carries_the_float_filter_into_every_page(conn, clock):
    _seed_known(conn)
    query = _QueryTransport(listings=_two_pages(FN_MAX_FLOAT))
    client = _client(conn, clock, query_transport=query)
    assert len(list(client.iter_query_listings(NAME_FT, 10, float_max=FN_MAX_FLOAT))) == 3
    for url in query.calls_for(steam_client.ACTION_LISTINGS):
        filters = _qp(url)[0]["propertyFilters"]
        assert filters == {
            str(WEAR_PROPERTY_ID): {
                "property_id": WEAR_PROPERTY_ID,
                "float_min": 0,
                "float_max": FN_MAX_FLOAT,
            }
        }


# --- Uebergabe an die DB (1.3) ------------------------------------------------------------------

def test_step10b_query_listings_become_candidate_rows(conn, clock):
    """1.3/3.2 B1: aus der Query-Action werden dieselben `listings`-Zeilen wie in Schritt 10."""
    _seed_known(conn)
    client = _client(conn, clock, query_transport=_QueryTransport())
    page = client.query_listings(NAME_FT, float_max=FN_MAX_FLOAT)
    for listing in page.listings:
        db.upsert_listing(conn, steam_listings.to_db_listing(listing, SKIN_ID, NOW.isoformat()))
    stored = db.candidate_listings(conn)
    assert len(stored) == PAGE_SIZE
    assert [row.float for row in stored] == [row[4] for row in EXPECTED_FN]
    assert all(type(row.float) is str for row in stored)
    assert [row.price for row in stored] == [row[2] + row[3] for row in EXPECTED_FN]


# --- Echter Transport (Schritt 9b, Konvention) --------------------------------------------------

def test_step10b_urllib_query_transport_exists_and_needs_the_network():
    """CLAUDE.md: der echte Query-Transport wird nur unter der Socket-Sperre angefasst."""
    fetch = steam_client.urllib_query_transport()
    url = steam_client.query_action_url(
        steam_client.ACTIONS_PATH,
        steam_client.ACTION_LISTINGS,
        [steam_listings.listings_query_args(GROUP_ID, PLAIN_START, WEAR_PROPERTY_ID)],
    )
    with pytest.raises(Exception):  # noqa: B017 - conftest sperrt den Socket
        fetch(url)
