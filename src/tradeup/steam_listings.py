"""Schritt 10 - Float-Aufloesung ueber die Steam-Listing-Seite. Spezifikation: docs/PLAN.md
1.3, Aenderungsprotokoll v7.1 #22, 3.4, 3.2 Weg B1.

Plan-Wortlaut, der hier umgesetzt wird:

1.3 "Float-Aufloesung je Listing":

    listings: listing_id, marketplace, skin_id, price, inspect_link, float (Text, nullable),
              paintseed, resolved_at, seen_at, gone_at

    "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."
    "Reihenfolge: Preisfilter (`price <= C_max / n`) -> Float-Aufloesung -> Simulation."
    "`float` als Text der Originalquelle, Umwandlung in float64 erst in der Engine."

v7.1 #22 (Nutzerentscheidung 07.09.2026), vollstaendig:

    "1.3: Float-Aufloesung ueber die Steam-Market-Listing-Seite (Beta) statt
    CSFloat-Inspect-Endpoint: Die Seite `market/listings/<appid>/<market_hash_name>` (leitet
    auf die Gruppen-URL `G...` weiter, `?start=&count=`) liefert ohne Login in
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

Signaturen:

    ENDPOINT_LISTINGS: str   Endpunktname; zugleich Schluessel in `price_cache_ttl_min`
                             und in der Tabelle `api_cache`.
    MARKET_STEAM: str        Wert von `listings.marketplace` (1.3).
    WEAR_PROPERTY_NAME / SEED_PROPERTY_NAME: str
                             Bezeichner des Steam-`AssetPropertySchema` (Entscheidung 4).
    REASON_TRANSPORT_ERROR / REASON_PARSE_ERROR: str
                             Gruende in `ListingsClient.unavailable`.

    class ListingPageError(ValueError)
    listing_page_url(market_hash_name, start: int, count: int | None = None) -> str
    extract_render_context(html: str) -> dict
    extract_query_data(html: str) -> dict
    @dataclass(frozen=True) PropertyIds(wear: int, paintseed: int)
    property_ids(query_data: dict) -> PropertyIds
    @dataclass(frozen=True) MarketListing(listing_id, asset_id, market_hash_name,
        buyer_price_cent, seller_price_cent, fee_cent, currency_id, float_text, paintseed,
        inspect_link)
    @dataclass(frozen=True) ListingPage(start, total_count, more, listings)
    parse_listing_page(html: str) -> ListingPage
    usable(listing: MarketListing) -> bool
    to_search_listing(listing: MarketListing, skin_id: str) -> search.SteamListing
    to_db_listing(listing: MarketListing, skin_id: str, seen_at: str) -> db.Listing
    class ListingsClient:
        ListingsClient(conn, transport, now, budget)
        .unavailable: dict[tuple[str, str], str]    # (market_hash_name, endpunkt) -> Grund
        .fetch_page(market_hash_name, start=0, count=None) -> ListingPage | None
        .iter_listings(market_hash_name, max_pages, count=None) -> Iterator[MarketListing]

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

`_check_int` und `_check_aware` kommen aus `steam_client` (Schritt 9), damit die Geld- und
Zeitregeln aus CLAUDE.md an genau einer Stelle stehen.

Entscheidungen (1-3 vom Teamleiter, 4-16 aus dem Gate-Test; pessimistisch, CLAUDE.md):

1.  `price_cache_ttl_min` bekommt den Eintrag `listings` (v7.1 #22, gleiche Frische wie
    `orderhistogram`). Keine TTL steht im Code.
2.  Umfang der oeffentlichen API wie oben; Abweichungen sind in 12-15 begruendet.
3.  Kein Netzwerk im Modul: der Transport (`Callable[[str], str]`, URL -> Antworttext) wird
    injiziert; der echte Transport ist `steam_client.urllib_transport`.
4.  Wear- und Paintseed-Property werden ueber den sprachunabhaengigen `name` des Schemas
    gefunden (`WEAR_PROPERTY_NAME`, `SEED_PROPERTY_NAME`), nicht ueber `localized_label`:
    das Label haengt an der Sprache im queryKey und waere bei einem deutschen Abruf anders.
    Beide Namen sind Bezeichner des Steam-Schemas (Text, keine Zahl und keine Stellschraube).
    Fehlt einer der beiden Eintraege, ist die ganze Seite unbrauchbar (#22: Parse-Fehler).
5.  `float_value` ist der Originaltext: die Seite wird mit `parse_float=str` gelesen, es wird
    nie gerundet und nie gekuerzt. Die Anzeige der Seite rundet auf neun Nachkommastellen und
    wird deshalb nicht verwendet.
6.  Ein `float_value`, das als JSON-Ganzzahl kommt, ist der Originaltext dieser Ganzzahl
    (`0` -> "0") und ein gueltiger Float - kein Parse-Fehler, kein `None`. Jeder andere Typ
    ist ein `ListingPageError`, weil er geraten werden muesste.
7.  `eCurrency` muss `steam_currency_id` aus params.yaml sein; jede andere Waehrung ist ein
    `ListingPageError` (Preise einer fremden Waehrung umzurechnen waere eine Schaetzung).
8.  Geld: `seller_price_cent = unPrice`, `fee_cent = unFee`,
    `buyer_price_cent = unPrice + unFee` (3.2 B1: Kaeuferpreis). Die Invariante
    `buyer == seller + fee` prueft `MarketListing` selbst; `bool` oder `float` an einer
    Geldstelle ist ein TypeError (CLAUDE.md).
9.  `usable(listing)` = `float_text is not None` (1.3). Ein Listing ohne Wear-Property bleibt
    `float_unknown` und faellt in `db.candidate_listings` heraus.
10. Ein Parse-Fehler macht die ganze Seite unbrauchbar (#22): `parse_listing_page` wirft
    `ListingPageError`, der Client liefert `None` und vermerkt den Grund - er raet nichts,
    und kein Listing der Seite wird Kandidat.
11. `resolved_at` = `seen_at`, wenn ein Float da ist, sonst `None`: die Seite liefert Preis
    und Float in derselben Antwort.
12. `MarketListing` traegt `inspect_link` als eigenes Feld; `to_db_listing` bekommt keinen
    `inspect_link`-Parameter. Die Seite liefert den Link je Listing als Vorlage in
    `description.actions[*].link` mit Platzhaltern der Form `%propid:<id>%`; ein Platzhalter
    wird durch den `string_value` der Property mit dieser Id aus **diesem** Listing ersetzt.
    Ein von aussen gereichter Link waere ein geratener Wert. Bleibt ein Platzhalter
    unaufloesbar oder fehlt die Aktion, ist `inspect_link` der leere String (lieber kein Link
    als ein falscher; `db.Listing.inspect_link` ist NOT NULL).
13. `listing_page_url` und `fetch_page` nehmen `count` optional (`None` = kein `count` in der
    URL, Steam entscheidet die Seitengroesse). Es gibt keine Default-Seitengroesse im Modul,
    weil dafuer eine Zahl noetig waere, die nicht in params.yaml steht (CLAUDE.md). Die
    Schrittweite beim Weiterblaettern kommt aus der Antwort (`start + len(listings)`).
14. `iter_listings` folgt `more`/`start` und bricht ab bei `more == False`, nach `max_pages`
    Seiten, bei einer unbrauchbaren Seite (`None`) und bei einer Seite ohne Listings (kein
    Fortschritt -> keine Endlosschleife).
15. Cache und Budget wie Schritt 9 (v7.1 #21, 3.4): Cache-Endpunkt `ENDPOINT_LISTINGS`,
    Schluessel `f"{name}|{start}|{count}"`, TTL `price_cache_ttl_min["listings"]`, ein
    frischer Treffer kostet kein Budget, `budget.spend()` laeuft vor dem Transport,
    `BudgetExhausted` wird nicht geschluckt. `unavailable` wird unter dem Market-Hash-Name
    gefuehrt (nicht unter dem Cache-Schluessel), damit die Universumsauswahl den Skin sieht.
16. Im Modul steht keine Zahl ausser 0 und 1 (strukturelle Indizes und Schrittweiten): weder
    die appid noch eine Property-Id noch eine Seitengroesse.

Beruehrte Annahme aus Anhang A: A8 ("Steam-Float == In-Game-Float") bleibt offen. Dieses
Modul reicht den Originaltext der Seite unveraendert durch; ob er dem In-Game-Wert
entspricht, muss der Nutzer an zehn Stichproben pruefen (Gate 1.3).
"""
from __future__ import annotations

import json
import re
import urllib.parse
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from tradeup import db, params, search
from tradeup.steam_client import RequestBudget, _check_aware, _check_int

ENDPOINT_LISTINGS = "listings"
"""Endpunktname der Listing-Seiten (#22); Schluessel in `price_cache_ttl_min` und `api_cache`."""

MARKET_STEAM = "steam"
"""Wert von `listings.marketplace` fuer den Steam-Markt (1.3)."""

WEAR_PROPERTY_NAME = "#attr_set_item_texture_wear"
"""Bezeichner der Wear-Property im `AssetPropertySchema` der Seite (Entscheidung 4)."""

SEED_PROPERTY_NAME = "#attr_set_item_texture_seed"
"""Bezeichner der Paintseed-Property im `AssetPropertySchema` der Seite (Entscheidung 4)."""

REASON_TRANSPORT_ERROR = "Transportfehler"
REASON_PARSE_ERROR = "Listing-Seite nicht lesbar (v7.1 #22)"

_LISTINGS_BASE = "https://steamcommunity.com/market/listings/"

_MARKER = "window.SSR.renderContext=JSON.parse("
"""Stelle, an der die Seite ihr SSR-JSON als JS-Stringliteral ablegt (#22)."""

_QUERY_DATA_KEY = "queryData"
_MARKET_QUERY = "market_item_search"
_SCHEMA_QUERY = "AssetPropertySchema"

_PLACEHOLDER = re.compile(r"%propid:(\d+)%")
"""Platzhalter in `description.actions[*].link` (Entscheidung 12)."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


class ListingPageError(ValueError):
    """Die Listing-Seite ist unbrauchbar (#22): kein Listing der Seite ist Kandidat."""


def _text(value: Any, name: str) -> str:
    """Text verlangen (Ids, Namen, Floats): eine Zahl waere ein gewandelter Wert."""
    if not isinstance(value, str):
        raise TypeError(f"{name} muss str sein, nicht {type(value).__name__}")
    return value


# --- URL der Listing-Seite (#22) ----------------------------------------------------------------

def listing_page_url(market_hash_name: str, start: int, count: int | None = None) -> str:
    """URL der Listing-Seite: `market/listings/<appid>/<market_hash_name>?start=&count=` (#22).

    `count=None` laesst den Parameter weg (Entscheidung 13); die appid kommt aus params.yaml,
    der Name wird vollstaendig prozentkodiert.
    """
    _text(market_hash_name, "market_hash_name")
    _check_int(start, "start")
    if start < 0:
        raise ValueError(f"start darf nicht negativ sein: {start}")
    pairs: dict[str, Any] = {"start": start}
    if count is not None:
        _check_int(count, "count")
        if count <= 0:
            raise ValueError(f"count muss positiv sein: {count}")
        pairs["count"] = count
    appid = _params()["steam_appid"]
    quoted = urllib.parse.quote(market_hash_name, safe="")
    query = urllib.parse.urlencode(pairs, quote_via=urllib.parse.quote)
    return f"{_LISTINGS_BASE}{appid}/{quoted}?{query}"


# --- SSR-JSON aus der Seite (#22) ---------------------------------------------------------------

def extract_render_context(html: str) -> dict[str, Any]:
    """`window.SSR.renderContext` der Seite als Dict; jeder Fehler ist ein `ListingPageError`.

    Die Seite schreibt das JSON als JS-Stringliteral. `raw_decode` liest genau dieses Literal
    (JS- und JSON-Stringliteral sind hier deckungsgleich), danach wird der Inhalt mit
    `parse_float=str` gelesen: Floats bleiben Originaltext (Entscheidung 5).
    """
    try:
        _text(html, "html")
        begin = html.index(_MARKER) + len(_MARKER)
        literal, _ = json.JSONDecoder().raw_decode(html, begin)
        context = json.loads(_text(literal, "renderContext-Literal"), parse_float=str)
    except Exception as error:
        raise ListingPageError(f"renderContext nicht lesbar: {error}") from error
    if not isinstance(context, dict):
        raise ListingPageError(f"renderContext ist kein Objekt: {type(context).__name__}")
    return context


def extract_query_data(html: str) -> dict[str, Any]:
    """`renderContext.queryData` (JSON-Text) als Dict mit den Antworten der Seite (#22)."""
    context = extract_render_context(html)
    try:
        data = json.loads(_text(context[_QUERY_DATA_KEY], _QUERY_DATA_KEY), parse_float=str)
    except Exception as error:
        raise ListingPageError(f"queryData nicht lesbar: {error}") from error
    if not isinstance(data, dict):
        raise ListingPageError(f"queryData ist kein Objekt: {type(data).__name__}")
    return data


def _find_query(query_data: dict[str, Any], key: str) -> dict[str, Any]:
    """Die Antwort mit `queryKey[0] == key`; fehlt sie, ist die Seite unbrauchbar (#22)."""
    try:
        for query in query_data["queries"]:
            if query["queryKey"][0] == key:
                return query
    except (KeyError, TypeError, IndexError) as error:
        raise ListingPageError(f"queryData ohne lesbare Abfragen: {error}") from error
    raise ListingPageError(f"Antwort {key!r} fehlt auf der Seite")


# --- Property-Ids aus dem AssetPropertySchema (#22) ---------------------------------------------

@dataclass(frozen=True)
class PropertyIds:
    """Ids der Wear- und Paintseed-Property, wie die Seite sie im Schema meldet (#22)."""

    wear: int
    paintseed: int


def property_ids(query_data: dict[str, Any]) -> PropertyIds:
    """Ids aus dem `AssetPropertySchema` der Seite bestimmen, nie hart kodieren (#22).

    Gesucht wird ueber den sprachunabhaengigen `name` (Entscheidung 4). Fehlt das Schema oder
    einer der beiden Eintraege, ist die Seite unbrauchbar - es wird nichts geraten.
    """
    query = _find_query(query_data, _SCHEMA_QUERY)
    try:
        schemas = query["state"]["data"]["property_schemas"]
        found = {
            entry["name"]: _check_int(entry["id"], "property id")
            for entry in schemas
            if entry.get("name") in (WEAR_PROPERTY_NAME, SEED_PROPERTY_NAME)
        }
    except (KeyError, TypeError, IndexError, AttributeError) as error:
        raise ListingPageError(f"AssetPropertySchema nicht lesbar: {error}") from error
    missing = [name for name in (WEAR_PROPERTY_NAME, SEED_PROPERTY_NAME) if name not in found]
    if missing:
        raise ListingPageError(f"Property fehlt im Schema der Seite: {missing}")
    return PropertyIds(wear=found[WEAR_PROPERTY_NAME], paintseed=found[SEED_PROPERTY_NAME])


# --- Listings der Seite (1.3, 3.2 B1) -----------------------------------------------------------

@dataclass(frozen=True)
class MarketListing:
    """Ein Listing der Seite (#22). `float_text is None` = `float_unknown`, kein Kandidat."""

    listing_id: str
    asset_id: str
    market_hash_name: str
    buyer_price_cent: int
    seller_price_cent: int
    fee_cent: int
    currency_id: int
    float_text: str | None
    paintseed: int | None
    inspect_link: str

    def __post_init__(self) -> None:
        _text(self.listing_id, "listing_id")
        _text(self.asset_id, "asset_id")
        _text(self.market_hash_name, "market_hash_name")
        _text(self.inspect_link, "inspect_link")
        _check_int(self.buyer_price_cent, "buyer_price_cent")
        _check_int(self.seller_price_cent, "seller_price_cent")
        _check_int(self.fee_cent, "fee_cent")
        _check_int(self.currency_id, "currency_id")
        if self.float_text is not None:
            _text(self.float_text, "float_text")
        if self.paintseed is not None:
            _check_int(self.paintseed, "paintseed")
        if self.buyer_price_cent != self.seller_price_cent + self.fee_cent:
            raise ValueError(
                "Kaeuferpreis ist Verkaeuferpreis + Gebuehr (3.2 B1): "
                f"{self.buyer_price_cent} != {self.seller_price_cent} + {self.fee_cent}"
            )


@dataclass(frozen=True)
class ListingPage:
    """Eine Seite der Listing-Suche (#22): Kopf der Antwort und die Listings dieser Seite."""

    start: int
    total_count: int
    more: bool
    listings: tuple[MarketListing, ...]


def _properties(asset: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """`asset_properties` nach `propertyid` (Entscheidung 4: die Id kommt aus dem Schema)."""
    return {
        _check_int(prop["propertyid"], "propertyid"): prop
        for prop in asset["asset_properties"]
    }


def _float_text(properties: dict[int, dict[str, Any]], wear_id: int) -> str | None:
    """Originaltext des Wear-Werts oder `None` (`float_unknown`, 1.3) - nie gerundet.

    Eine JSON-Ganzzahl ist der Text dieser Ganzzahl (Entscheidung 6); echte Floats kommen
    wegen `parse_float=str` nur als Text an, jeder andere Typ ist ein Parse-Fehler.
    """
    prop = properties.get(wear_id)
    if prop is None or "float_value" not in prop:
        return None
    value = prop["float_value"]
    if isinstance(value, str):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    raise ListingPageError(f"float_value ist kein Text: {type(value).__name__}")


def _paintseed(properties: dict[int, dict[str, Any]], seed_id: int) -> int | None:
    """Paintseed als `int` oder `None`; ein fehlender Paintseed verwirft den Float nicht (1.3)."""
    prop = properties.get(seed_id)
    if prop is None:
        return None
    value = prop.get("int_value")
    if value is None:
        return None
    if isinstance(value, bool):
        raise ListingPageError("int_value ist kein Paintseed: bool")
    if isinstance(value, int):
        return value
    try:
        return int(_text(value, "int_value"))
    except (TypeError, ValueError) as error:
        raise ListingPageError(f"int_value unlesbar: {value!r}") from error


def _resolve_link(link: str, properties: dict[int, dict[str, Any]]) -> str | None:
    """Platzhalter `%propid:<id>%` durch den `string_value` dieses Listings ersetzen (12)."""
    resolved = link
    for match in _PLACEHOLDER.finditer(link):
        prop = properties.get(int(match.group(1)))
        value = prop.get("string_value") if isinstance(prop, dict) else None
        if not isinstance(value, str):
            return None
        resolved = resolved.replace(match.group(0), value)
    return resolved


def _inspect_link(description: dict[str, Any], properties: dict[int, dict[str, Any]]) -> str:
    """Inspect-Link aus `description.actions`; unaufloesbar oder fehlend ist "" (12)."""
    for action in description.get("actions") or ():
        link = action.get("link") if isinstance(action, dict) else None
        if not isinstance(link, str):
            continue
        resolved = _resolve_link(link, properties)
        if resolved is not None:
            return resolved
    return ""


def _parse_listing(raw: dict[str, Any], ids: PropertyIds) -> MarketListing:
    """Ein Listing der Seite lesen (#22, Entscheidungen 5-8 und 12)."""
    try:
        asset = raw["asset"]
        description = raw["description"]
        listing_id = _text(raw["listingid"], "listingid")
        asset_id = _text(asset["assetid"], "assetid")
        name = _text(description["market_hash_name"], "market_hash_name")
        seller = _check_int(raw["unPrice"], "unPrice")
        fee = _check_int(raw["unFee"], "unFee")
        currency = _check_int(raw["eCurrency"], "eCurrency")
        properties = _properties(asset)
    except (KeyError, TypeError, IndexError, AttributeError) as error:
        raise ListingPageError(f"Listing nicht lesbar: {error}") from error
    expected = int(_params()["steam_currency_id"])
    if currency != expected:
        raise ListingPageError(f"fremde Waehrung {currency}, erwartet {expected}")
    return MarketListing(
        listing_id=listing_id,
        asset_id=asset_id,
        market_hash_name=name,
        buyer_price_cent=seller + fee,
        seller_price_cent=seller,
        fee_cent=fee,
        currency_id=currency,
        float_text=_float_text(properties, ids.wear),
        paintseed=_paintseed(properties, ids.paintseed),
        inspect_link=_inspect_link(description, properties),
    )


def parse_listing_page(html: str) -> ListingPage:
    """Die ganze Seite lesen; jeder Fehler macht die ganze Seite unbrauchbar (#22).

    Ablauf: SSR-JSON -> `queryData` -> Property-Ids aus dem `AssetPropertySchema` ->
    Antwort `market_item_search` -> erste Seite -> Listings dieser Seite.
    """
    query_data = extract_query_data(html)
    ids = property_ids(query_data)
    query = _find_query(query_data, _MARKET_QUERY)
    try:
        page = query["state"]["data"]["pages"][0]
        start = _check_int(page["start"], "start")
        total_count = _check_int(page["total_count"], "total_count")
        more = page["more"]
        raw_listings = page["listings"]
    except (KeyError, TypeError, IndexError) as error:
        raise ListingPageError(f"Seite nicht lesbar: {error}") from error
    if not isinstance(more, bool):
        raise ListingPageError(f"`more` ist kein Wahrheitswert: {more!r}")
    listings = tuple(_parse_listing(raw, ids) for raw in raw_listings)
    return ListingPage(start=start, total_count=total_count, more=more, listings=listings)


# --- Uebergabe an search und db (1.3) -----------------------------------------------------------

def usable(listing: MarketListing) -> bool:
    """1.3: "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."."""
    return listing.float_text is not None


def to_search_listing(listing: MarketListing, skin_id: str) -> search.SteamListing:
    """Listing fuer die Suche (3.2 B1): der Preis ist der Kaeuferpreis, der Float bleibt Text."""
    return search.SteamListing(
        listing_id=listing.listing_id,
        skin_id=skin_id,
        price_cent=listing.buyer_price_cent,
        float_text=listing.float_text,
    )


def to_db_listing(listing: MarketListing, skin_id: str, seen_at: str) -> db.Listing:
    """Zeile fuer `listings` (1.3); `resolved_at = seen_at`, wenn ein Float da ist (11)."""
    _text(seen_at, "seen_at")
    return db.Listing(
        listing_id=listing.listing_id,
        marketplace=MARKET_STEAM,
        skin_id=skin_id,
        price=listing.buyer_price_cent,
        inspect_link=listing.inspect_link,
        float=listing.float_text,
        paintseed=listing.paintseed,
        resolved_at=seen_at if usable(listing) else None,
        seen_at=seen_at,
        gone_at=None,
    )


# --- Client mit Cache und Budget (3.4, v7.1 #21/#22) --------------------------------------------

class ListingsClient:
    """Listing-Seiten holen, mit DB-Cache (v7.1 #21) und Anfragebudget (3.4).

    `transport` ist eine Funktion URL -> Antworttext (Entscheidung 3), `now` eine Uhr ohne
    Argumente. Ausfaelle landen in `unavailable` und beenden den Scan nicht; nur
    `BudgetExhausted` schlaegt durch.
    """

    def __init__(
        self,
        conn: Any,
        transport: Callable[[str], str],
        now: Callable[[], datetime],
        budget: RequestBudget,
    ) -> None:
        self._conn = conn
        self._transport = transport
        self._now = now
        self._budget = budget
        self.unavailable: dict[tuple[str, str], str] = {}

    def _current_time(self) -> datetime:
        """Zeit der injizierten Uhr; naiv ist ein ValueError (Schritt 9, Festlegung 14)."""
        return _check_aware(self._now(), "now()")

    def _ttl(self) -> timedelta:
        """Cache-TTL der Listing-Seiten aus `price_cache_ttl_min` (#22)."""
        return timedelta(minutes=int(_params()["price_cache_ttl_min"][ENDPOINT_LISTINGS]))

    def _mark(self, market_hash_name: str, reason: str) -> None:
        """Grund unter dem Market-Hash-Name festhalten (Entscheidung 15)."""
        self.unavailable[(market_hash_name, ENDPOINT_LISTINGS)] = reason

    @staticmethod
    def _key(market_hash_name: str, start: int, count: int | None) -> str:
        """Cache-Schluessel je Seite (Entscheidung 15)."""
        return f"{market_hash_name}|{start}|{count}"

    def _cached_body(self, key: str, now: datetime) -> str | None:
        """Frischen Cache-Eintrag holen; die TTL-Grenze ist exklusiv (Schritt 9)."""
        cached = db.get_cached(self._conn, ENDPOINT_LISTINGS, key)
        if cached is None:
            return None
        fetched_at, body = cached
        stamp = _check_aware(datetime.fromisoformat(fetched_at), "fetched_at")
        if now < stamp + self._ttl():
            return body
        return None

    def _parse(self, market_hash_name: str, body: str) -> ListingPage | None:
        """Seite lesen; ein Parse-Fehler macht die ganze Seite unbrauchbar (#22)."""
        try:
            return parse_listing_page(body)
        except ListingPageError:
            self._mark(market_hash_name, REASON_PARSE_ERROR)
            return None

    def fetch_page(
        self, market_hash_name: str, start: int = 0, count: int | None = None
    ) -> ListingPage | None:
        """Eine Listing-Seite, aus dem Cache oder frisch; `None` bei jedem Ausfall.

        Reihenfolge wie in Schritt 9: ein frischer Cache-Treffer kostet weder Budget noch
        Anfrage; sonst erst `budget.spend()` (3.4), dann der Transport. Ein Transportfehler
        und eine unbrauchbare Seite werden vermerkt und nicht gecacht; `BudgetExhausted`
        beendet den Scan.
        """
        now = self._current_time()
        key = self._key(market_hash_name, start, count)
        url = listing_page_url(market_hash_name, start, count)
        body = self._cached_body(key, now)
        if body is not None:
            page = self._parse(market_hash_name, body)
            if page is not None:
                return page
        self._budget.spend()
        try:
            body = self._transport(url)
        except Exception:  # noqa: BLE001 - jeder Transportfehler ist ein Ausfall (3.4)
            self._mark(market_hash_name, REASON_TRANSPORT_ERROR)
            return None
        page = self._parse(market_hash_name, body)
        if page is None:
            return None
        db.put_cached(self._conn, ENDPOINT_LISTINGS, key, now.isoformat(), body)
        return page

    def iter_listings(
        self, market_hash_name: str, max_pages: int, count: int | None = None
    ) -> Iterator[MarketListing]:
        """Listings ueber mehrere Seiten (Entscheidung 14): folgt `more`, raet nichts.

        Abbruch bei `more == False`, nach `max_pages` Seiten, bei einer unbrauchbaren Seite
        und bei einer Seite ohne Listings (kein Fortschritt -> keine Endlosschleife).
        """
        _check_int(max_pages, "max_pages")
        start = 0
        seen_pages = 0
        while seen_pages < max_pages:
            page = self.fetch_page(market_hash_name, start, count)
            seen_pages += 1
            if page is None or not page.listings:
                return
            yield from page.listings
            if not page.more:
                return
            start += len(page.listings)
