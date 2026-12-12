"""Schritte 10 und 10b - Float-Aufloesung ueber den Steam-Market. Spezifikation: docs/PLAN.md
1.3, Aenderungsprotokoll v7.1 #22 (Listing-Seite als HTML) und #23 (Query-Actions), 3.4,
3.2 Weg B1, 3.3.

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

v7.1 #23 (Nutzerentscheidung 07.09.2026), der hier umgesetzte Teil:

    "3.1/1.3/3.4: Steam-Beta-Market Query-Actions als Primaerweg: ... Aktionen:
    `QueryListingsForItem` (qp = `[{appid, strItemName, filters, accessoryFilters,
    propertyFilters, start}]`; `propertyFilters` = `AssetPropertyFilter {property_id,
    float_min, float_max, int_min, int_max}`, Wear-Property-ID aus dem
    `AssetPropertySchema`; serverseitiger Float-Bereichsfilter fuer Weg B1; `strItemName`
    akzeptiert nur die Gruppen-ID `G...`, die je Market-Hash-Name ueber `QueryDescription`
    (qp = `[appid, market_hash_name]` -> `market_bucket_group_id`) ermittelt und persistent
    in `market_groups` gehalten wird; die Wear-/Paintseed-Property-IDs werden einmalig aus
    dem `AssetPropertySchema` der Listing-Seite gelesen und in `asset_properties`
    persistiert) ... Die Alt-Endpunkte (..., Listing-Seite als HTML) bleiben Fallback ...
    Jede Query-Action zaehlt als eine Steam-Anfrage (3.4), Cache-TTL je Aktion nach
    `price_cache_ttl_min` (`listings`, ...). Facetten-Filter (`filters`) sind ungeklaert und
    werden nicht verwendet."

3.3: "avgNorm_max = (upper(w) - epsilon - min_o) / (max_o - min_o)". Der `float_max` der
Anfrage ist die Umkehrung davon auf der Input-Range (`floatcalc.out_float`) und kommt vom
Aufrufer; dieses Modul rechnet ihn nicht aus.

3.4 "Anfragebudget und Universum": "... Rest fuer Listing-Seiten und `pricehistory`-Nachladen."
Jede Query-Action, jede Description-Anfrage und jede Seitenanfrage ist eine Steam-Anfrage.

3.2 Weg B1: "C_in = Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings mit
norm <= Float-Budget." Der Kaeuferpreis ist auf der Seite `unPrice + unFee`.

Signaturen:

    ENDPOINT_LISTINGS: str   Endpunktname; zugleich Schluessel in `price_cache_ttl_min`
                             und in der Tabelle `api_cache`.
    MARKET_STEAM: str        Wert von `listings.marketplace` (1.3).
    WEAR_PROPERTY_NAME / SEED_PROPERTY_NAME: str
                             Bezeichner des Steam-`AssetPropertySchema` (Entscheidung 4).
    REASON_TRANSPORT_ERROR / REASON_PARSE_ERROR / REASON_NO_GROUP_ID /
    REASON_NO_PROPERTY_IDS / REASON_FOREIGN_CURRENCY: str
                             Gruende in `ListingsClient.unavailable`.
    ACTION_DESCRIPTION: str  Query-Action `QueryDescription` (#23, Entscheidung 17); die
                             Aktion `QueryListingsForItem` und der URL-Bau kommen aus
                             `steam_client` (`ACTION_LISTINGS`, `ACTIONS_PATH`,
                             `query_action_url`).

    class ListingPageError(ValueError)
    class ForeignCurrencyPage(ListingPageError): `.currency` = gelieferte Waehrungs-Id (19c)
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
    listings_query_args(group_id, start: int, wear_property_id: int,
        float_max: float | None = None) -> dict        # qp-Argumente aus #23
    parse_description_group(body: str) -> tuple[str, str | None]   # (group_id, bucket_id)
    parse_listings_response(body: str, ids: PropertyIds) -> ListingPage
    usable(listing: MarketListing) -> bool
    to_search_listing(listing: MarketListing, skin_id: str) -> search.SteamListing
    to_db_listing(listing: MarketListing, skin_id: str, seen_at: str) -> db.Listing
    class ListingsClient:
        ListingsClient(conn, transport, now, budget, query_transport=None)
        .conn: sqlite3.Connection                   # die injizierte Verbindung (1.3)
        .unavailable: dict[tuple[str, str], str]    # (market_hash_name, endpunkt) -> Grund
        .foreign_currency: dict[tuple[str, str], int]    # dito -> gelieferte Waehrung (19c)
        .fetch_page(market_hash_name, start=0, count=None) -> ListingPage | None
        .iter_listings(market_hash_name, max_pages, count=None) -> Iterator[MarketListing]
        .group_id(market_hash_name) -> str | None              # DB oder QueryDescription
        .resolve_property_ids(market_hash_name) -> PropertyIds | None    # DB oder Seite
        .query_listings(market_hash_name, start=0, float_max=None) -> ListingPage | None
        .iter_query_listings(market_hash_name, max_pages, float_max=None)
            -> Iterator[MarketListing]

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

Entscheidungen zu Schritt 10b (1-6 vom Teamleiter, 17-25 aus dem Gate-Test; pessimistisch):

17. `ACTION_DESCRIPTION` steht hier, nicht in `steam_client`: nur dieses Modul braucht die
    Aktion. Pfad und URL-Bau kommen aus `steam_client` - es gibt keinen zweiten URL-Bauer.
18. `resolve_property_ids` bekommt den Market-Hash-Name: ohne Namen liesse sich keine
    Seiten-URL bauen, und eine im Modul hinterlegte Beispielseite waere ein geratener Wert.
    Die Ids selbst sind global und liegen ohne Namen in `asset_properties`.
19. Die Reihenfolge in `query_listings` ist Gruppe -> Property-Ids -> Listings; verbindlich
    sind nur Anzahl und Inhalt der Anfragen (Budget nach 3.4), nicht die Reihenfolge.
20. Gruende: `REASON_NO_GROUP_ID` (keine Gruppen-ID, auch ohne `query_transport`) und
    `REASON_NO_PROPERTY_IDS` (Wear-/Seed-Id unbekannt), beide unter
    `(market_hash_name, ENDPOINT_LISTINGS)`, damit die Universumsauswahl den Skin sieht.
21. `QueryDescription` kommt nicht in `api_cache`: das Ergebnis steht dauerhaft in
    `market_groups` und hat keine TTL (die Gruppe eines Items aendert sich nicht). Gecacht
    wird nur die Listings-Antwort.
22. Der Cache-Schluessel der Query-Antwort traegt das Aktions-Praefix
    (`f"{ACTION_LISTINGS}|{name}|{start}|{float_max!r}"`, Teamleiter-Entscheidung): sonst
    fiele er fuer `float_max=None` mit dem HTML-Schluessel `f"{name}|{start}|{count}"` aus
    Schritt 10 zusammen, obwohl der eine Eintrag JSON und der andere HTML enthaelt.
23. Ohne `query_transport` liefert `query_listings` die HTML-Seite, auch wenn ein
    `float_max` uebergeben wurde: der Fallback kennt keinen serverseitigen Filter, und die
    exakte Pruefung `norm <= avgNorm_max` (3.3) liegt ohnehin beim Aufrufer. Ein Weglassen
    des Fallbacks waere dagegen ein Datenverlust (#23: HTML bleibt Fallback).
24. Im Modul steht weiterhin keine Zahl ausser 0 und 1 (Entscheidung 16): `float_min` ist
    die strukturelle 0 des Filters, `start` beginnt strukturell bei 0.
25. Ein Cache-Eintrag, der sich mit dem erwarteten Format nicht lesen laesst, gilt als
    Fehltreffer und wird neu geholt (nie als leeres Ergebnis durchgereicht) - in beide
    Richtungen, HTML unter einem Query-Schluessel und umgekehrt.

Befunde aus den realen Fixtures (Gate-Test Schritt 10b):

F. Der Float-Filter ist nur eine Vorauswahl: der Server rechnet float32. Jede Nutzung prueft
   anschliessend `floatcalc.norm(float_text, min_i, max_i) <= avgNorm_max` exakt (3.3); in
   der Stichprobe `float_max = 0.07` erfuellen alle 20 Listings beide Bedingungen.
G. Die Antwort ist nicht streng nach Kaeuferpreis sortiert (mehrere Inversionen, vermutlich
   sortiert der Server in der Ursprungswaehrung des Listings). Kein Modul darf sich auf die
   Reihenfolge verlassen; 3.2 B1 ("n guenstigste") sortiert selbst.
H. `float_value` kommt in der Query-Action als rohe JSON-Zahl. Nur `parse_float=str` (in
   `steam_client._load`) haelt den Originaltext; ein `float()`-Zwischenschritt waere ein
   Verstoss gegen CLAUDE.md.
I. Die Listing-Struktur der Query-Action ist mit der SSR-Seite deckungsgleich, inklusive der
   Inspect-Link-Vorlage. Deshalb teilen sich beide Wege `_parse_page` und `_parse_listing`.

Beruehrte Annahme aus Anhang A: A8 ("Steam-Float == In-Game-Float") bleibt offen. Dieses
Modul reicht den Originaltext der Seite unveraendert durch; ob er dem In-Game-Wert
entspricht, muss der Nutzer an zehn Stichproben pruefen (Gate 1.3).
"""
from __future__ import annotations

import json
import re
import sqlite3
import urllib.parse
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from tradeup import db, params, search
from tradeup.steam_client import (
    ACTION_LISTINGS,
    ACTIONS_PATH,
    RequestBudget,
    _check_aware,
    _check_int,
    parse_query_response,
    query_action_url,
)

ENDPOINT_LISTINGS = "listings"
"""Endpunktname der Listing-Seiten (#22); Schluessel in `price_cache_ttl_min` und `api_cache`."""

MARKET_STEAM = "steam"
"""Wert von `listings.marketplace` fuer den Steam-Markt (1.3)."""

WEAR_PROPERTY_NAME = "#attr_set_item_texture_wear"
"""Bezeichner der Wear-Property im `AssetPropertySchema` der Seite (Entscheidung 4)."""

SEED_PROPERTY_NAME = "#attr_set_item_texture_seed"
"""Bezeichner der Paintseed-Property im `AssetPropertySchema` der Seite (Entscheidung 4)."""

ACTION_DESCRIPTION = "QueryDescription"
"""Query-Action, die zu einem Market-Hash-Name die Gruppen-ID `G...` liefert (#23, 17)."""

REASON_TRANSPORT_ERROR = "Transportfehler"
REASON_PARSE_ERROR = "Listing-Seite nicht lesbar (v7.1 #22)"
REASON_NO_GROUP_ID = "Gruppen-ID unbekannt (v7.1 #23)"
REASON_NO_PROPERTY_IDS = "Property-Ids unbekannt (v7.1 #23)"
REASON_FOREIGN_CURRENCY = "Listings in fremder Waehrung (v7.1 #21)"

_LISTINGS_BASE = "https://steamcommunity.com/market/listings/"

_MARKER = "window.SSR.renderContext=JSON.parse("
"""Stelle, an der die Seite ihr SSR-JSON als JS-Stringliteral ablegt (#22, Stand 2026-09)."""

_SSR_DATA_MARKER = 'id="valve-ssr-data"'
"""Stand 2026-12 (Schritt 19b): die Seite legt alles SSR-JSON in einem einzigen
`<script type="application/json" id="valve-ssr-data">`-Block ab; `renderContext` ist dort ein
Objekt unter dem gleichnamigen Schluessel, `queryData` darin unveraendert ein JSON-Text."""

_TAG_END = ">"
_RENDER_CONTEXT_KEY = "renderContext"

_QUERY_DATA_KEY = "queryData"
_MARKET_QUERY = "market_item_search"
_SCHEMA_QUERY = "AssetPropertySchema"

_PLACEHOLDER = re.compile(r"%propid:(\d+)%")
"""Platzhalter in `description.actions[*].link` (Entscheidung 12)."""

_GROUP_ID_FIELD = "market_bucket_group_id"
_BUCKET_ID_FIELD = "market_bucket_id"
"""Felder der `QueryDescription`-Nutzlast (#23, Entscheidung 1)."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


class ListingPageError(ValueError):
    """Die Listing-Seite ist unbrauchbar (#22): kein Listing der Seite ist Kandidat."""


class ForeignCurrencyPage(ListingPageError):
    """Ein Listing traegt eine andere Waehrungs-Id als `steam_currency_id` (Schritt 19c).

    Die Seite bleibt unbrauchbar wie bisher (Entscheidung 7); die Unterklasse laesst den
    Client nur diesen Fall erkennen und melden. `currency` ist die gelieferte Id.
    """

    def __init__(self, message: str, currency: int) -> None:
        super().__init__(message)
        self.currency = currency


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


# --- Argumente der Query-Actions (v7.1 #23) -----------------------------------------------------

def _check_positive_id(value: Any, name: str) -> int:
    """Eine Property-Id ist `int` und positiv; 0 waere ein stillschweigendes "unbekannt"."""
    _check_int(value, name)
    if value <= 0:
        raise ValueError(f"{name} muss positiv sein: {value}")
    return value


def _check_float_max(value: Any) -> float:
    """Obergrenze des Float-Filters: eine Zahl, nicht negativ (Entscheidung 3).

    Ein Text oder ein Flag waere eine geratene Anfrage; `bool` ist keine Zahl (CLAUDE.md).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"float_max muss eine Zahl sein, nicht {type(value).__name__}")
    if value < 0:
        raise ValueError(f"float_max darf nicht negativ sein: {value}")
    return value


def listings_query_args(
    group_id: str,
    start: int,
    wear_property_id: int,
    float_max: float | None = None,
) -> dict[str, Any]:
    """Argumente von `QueryListingsForItem` (#23): ein Objekt, wie die Fixtures es zeigen.

    `strItemName` ist die Gruppen-ID `G...` (Entscheidung 1: Hash-Name und Bucket-Id liefern
    nichts), `propertyFilters` traegt genau einen `AssetPropertyFilter` mit der Wear-Id aus
    dem Schema (Entscheidung 2). Ohne `float_max` bleibt der Filter leer; `float_min` ist die
    strukturelle 0. Facetten-Filter (`filters`) bleiben leer (#23: ungeklaert).
    """
    _text(group_id, "group_id")
    if not group_id:
        raise ValueError("group_id darf nicht leer sein")
    _check_int(start, "start")
    if start < 0:
        raise ValueError(f"start darf nicht negativ sein: {start}")
    _check_positive_id(wear_property_id, "wear_property_id")
    property_filters: dict[str, Any] = {}
    if float_max is not None:
        property_filters[str(wear_property_id)] = {
            "property_id": wear_property_id,
            "float_min": 0,
            "float_max": _check_float_max(float_max),
        }
    return {
        "appid": int(_params()["steam_appid"]),
        "strItemName": group_id,
        "filters": {},
        "accessoryFilters": {},
        "propertyFilters": property_filters,
        "start": start,
    }


def parse_description_group(body: str) -> tuple[str, str | None]:
    """`QueryDescription` lesen: `(group_id, bucket_id)` des Market-Hash-Namens (#23).

    Ohne Gruppen-ID ist die Antwort unbrauchbar - `strItemName` waere sonst geraten
    (Entscheidung 1). Die Bucket-Id gilt je Wear-Stufe und ist nur Beleg: fehlt sie, steht
    dort `None`; ein leerer oder andersartiger Wert bleibt ein Fehler.
    """
    try:
        data = parse_query_response(body)
    except (ValueError, TypeError) as error:
        raise ListingPageError(f"QueryDescription nicht lesbar: {error}") from error
    if not isinstance(data, dict):
        raise ListingPageError(f"QueryDescription ohne Objekt: {type(data).__name__}")
    group_id = data.get(_GROUP_ID_FIELD)
    if not isinstance(group_id, str) or not group_id:
        raise ListingPageError(f"{_GROUP_ID_FIELD} fehlt oder ist leer: {group_id!r}")
    bucket_id = data.get(_BUCKET_ID_FIELD)
    if bucket_id is None:
        return group_id, None
    if not isinstance(bucket_id, str) or not bucket_id:
        raise ListingPageError(f"{_BUCKET_ID_FIELD} ist unlesbar: {bucket_id!r}")
    return group_id, bucket_id


# --- SSR-JSON aus der Seite (#22) ---------------------------------------------------------------

def extract_render_context(html: str) -> dict[str, Any]:
    """`renderContext` der Seite als Dict; jeder Fehler ist ein `ListingPageError`.

    Zwei Formen sind bekannt, beide real aufgezeichnet:

    - Stand 2026-12 (Schritt 19b): ein `<script type="application/json"
      id="valve-ssr-data">`-Block; `renderContext` ist ein Objekt darin.
    - Stand 2026-09 (#22): `window.SSR.renderContext=JSON.parse(<JS-Stringliteral>)`.
      `raw_decode` liest genau dieses Literal (JS- und JSON-Stringliteral sind hier
      deckungsgleich), danach wird der Inhalt gelesen.

    Gelesen wird immer mit `parse_float=str`: Floats bleiben Originaltext (Entscheidung 5).
    Traegt die Seite den neuen Block, gilt nur er - ist er kaputt, ist die Seite unbrauchbar,
    es wird nicht still auf die alte Form ausgewichen.
    """
    try:
        _text(html, "html")
        if _SSR_DATA_MARKER in html:
            begin = html.index(_TAG_END, html.index(_SSR_DATA_MARKER)) + len(_TAG_END)
            ssr, _ = json.JSONDecoder(parse_float=str).raw_decode(html, begin)
            context = ssr[_RENDER_CONTEXT_KEY]
        else:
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
        raise ForeignCurrencyPage(f"fremde Waehrung {currency}, erwartet {expected}", currency)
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


def _parse_page(page: Any, ids: PropertyIds) -> ListingPage:
    """Ein Seiten-Dict lesen; beide Wege teilen sich diese Logik (Befund I, Entscheidung 4).

    Das Dict kommt entweder aus dem SSR-JSON der Seite (#22) oder aus der Nutzlast von
    `QueryListingsForItem` (#23): Kopf und Listings sind deckungsgleich.
    """
    try:
        start = _check_int(page["start"], "start")
        total_count = _check_int(page["total_count"], "total_count")
        more = page["more"]
        raw_listings = page["listings"]
    except (KeyError, TypeError, IndexError) as error:
        raise ListingPageError(f"Seite nicht lesbar: {error}") from error
    if not isinstance(more, bool):
        raise ListingPageError(f"`more` ist kein Wahrheitswert: {more!r}")
    if not isinstance(raw_listings, list):
        raise ListingPageError(f"`listings` ist keine Liste: {type(raw_listings).__name__}")
    listings = tuple(_parse_listing(raw, ids) for raw in raw_listings)
    return ListingPage(start=start, total_count=total_count, more=more, listings=listings)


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
    except (KeyError, TypeError, IndexError) as error:
        raise ListingPageError(f"Seite nicht lesbar: {error}") from error
    return _parse_page(page, ids)


def parse_listings_response(body: str, ids: PropertyIds) -> ListingPage:
    """Antwort von `QueryListingsForItem` lesen (#23, Entscheidung 4).

    `{"data": {start, total_count, more, listings}}`; die Property-Ids kommen vom Aufrufer,
    weil die Antwort kein `AssetPropertySchema` mitliefert (Entscheidung 2). Jeder Fehler
    macht die ganze Antwort unbrauchbar (#22) - es wird nichts geraten.
    """
    try:
        data = parse_query_response(body)
    except (ValueError, TypeError) as error:
        raise ListingPageError(f"Listings-Antwort nicht lesbar: {error}") from error
    if not isinstance(data, dict):
        raise ListingPageError(f"Listings-Antwort ohne Objekt: {type(data).__name__}")
    return _parse_page(data, ids)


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


# --- Client mit Cache und Budget (3.4, v7.1 #21/#22/#23) ----------------------------------------

def _read_or_none(read: Callable[[str], Any], body: str) -> Any:
    """Antworttext lesen; ist er unbrauchbar, ist er kein Treffer (Entscheidung 25)."""
    try:
        return read(body)
    except ListingPageError:
        return None


class ListingsClient:
    """Listings holen, mit DB-Cache (v7.1 #21) und Anfragebudget (3.4).

    `transport` ist eine Funktion URL -> Antworttext (Entscheidung 3), `now` eine Uhr ohne
    Argumente. `query_transport` ist der zweite Transport fuer die Query-Actions aus v7.1 #23
    (eigener Header, `steam_client.urllib_query_transport`); ohne ihn verhaelt sich der
    Client genau wie in Schritt 10 und liest nur die HTML-Seite. Ausfaelle landen in
    `unavailable` und beenden den Scan nicht; nur `BudgetExhausted` schlaegt durch.
    """

    def __init__(
        self,
        conn: Any,
        transport: Callable[[str], str],
        now: Callable[[], datetime],
        budget: RequestBudget,
        query_transport: Callable[[str], str] | None = None,
    ) -> None:
        self._conn = conn
        self._transport = transport
        self._now = now
        self._budget = budget
        self._query_transport = query_transport
        self.unavailable: dict[tuple[str, str], str] = {}
        self.foreign_currency: dict[tuple[str, str], int] = {}

    @property
    def conn(self) -> sqlite3.Connection:
        """Die Verbindung, in die der Client schreibt (1.3).

        `pipeline` persistiert darueber die gesehenen Listings; je Scan ist es dieselbe
        Verbindung, in der auch der Cache liegt (v7.1 #21).
        """
        return self._conn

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

    @staticmethod
    def _query_key(market_hash_name: str, start: int, float_max: float | None) -> str:
        """Cache-Schluessel je Query-Antwort (Entscheidung 5 und 22).

        Das Aktions-Praefix trennt die JSON-Antwort vom HTML-Eintrag derselben Seite, `repr`
        macht den Schluessel reproduzierbar und unterscheidet `None` von `0.0`.
        """
        return f"{ACTION_LISTINGS}|{market_hash_name}|{start}|{float_max!r}"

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

    def _fetched(
        self,
        market_hash_name: str,
        key: str,
        url: str,
        transport: Callable[[str], str],
        now: datetime,
        read: Callable[[str], Any],
    ) -> Any:
        """Antwort aus dem Cache oder frisch, fuer beide Wege gleich (v7.1 #21, 3.4).

        Reihenfolge wie in Schritt 9: ein frischer, lesbarer Cache-Treffer kostet weder
        Budget noch Anfrage; sonst erst `budget.spend()` (3.4), dann der Transport. Ein
        Cache-Eintrag im falschen Format zaehlt als Fehltreffer (Entscheidung 25), ein
        Transportfehler und eine unbrauchbare Antwort werden vermerkt und nicht gecacht;
        `BudgetExhausted` beendet den Scan.
        """
        cached = self._cached_body(key, now)
        if cached is not None:
            parsed = _read_or_none(read, cached)
            if parsed is not None:
                return parsed
        self._budget.spend()
        try:
            body = transport(url)
        except Exception:  # noqa: BLE001 - jeder Transportfehler ist ein Ausfall (3.4)
            self._mark(market_hash_name, REASON_TRANSPORT_ERROR)
            return None
        try:
            parsed = read(body)
        except ForeignCurrencyPage as error:
            # Schritt 19c: eigens vermerkt, damit der Scan den Grund melden kann.
            self.foreign_currency[(market_hash_name, ENDPOINT_LISTINGS)] = error.currency
            self._mark(market_hash_name, REASON_FOREIGN_CURRENCY)
            return None
        except ListingPageError:
            parsed = None
        if parsed is None:
            self._mark(market_hash_name, REASON_PARSE_ERROR)
            return None
        db.put_cached(self._conn, ENDPOINT_LISTINGS, key, now.isoformat(), body)
        return parsed

    def fetch_page(
        self, market_hash_name: str, start: int = 0, count: int | None = None
    ) -> ListingPage | None:
        """Eine Listing-Seite (HTML, #22), aus dem Cache oder frisch; `None` bei Ausfall."""
        return self._fetched(
            market_hash_name,
            self._key(market_hash_name, start, count),
            listing_page_url(market_hash_name, start, count),
            self._transport,
            self._current_time(),
            parse_listing_page,
        )

    # --- Query-Actions (v7.1 #23) ---------------------------------------------------------

    def group_id(self, market_hash_name: str) -> str | None:
        """Gruppen-ID `G...` des Namens: aus der DB, sonst ueber `QueryDescription` (#23).

        Nur die Gruppen-ID ist als `strItemName` brauchbar (Entscheidung 1). Sie ist stabil
        und wird deshalb ohne TTL in `market_groups` gehalten, nicht in `api_cache`
        (Entscheidung 21): einmal ermittelt, keine zweite Anfrage. Ohne Query-Transport und
        bei jedem Ausfall ist das Ergebnis `None` mit Grund - es wird kein Name geraten.
        """
        known = db.get_market_group(self._conn, market_hash_name)
        if known is not None:
            return known[0]
        if self._query_transport is None:
            self._mark(market_hash_name, REASON_NO_GROUP_ID)
            return None
        now = self._current_time()
        url = query_action_url(
            ACTIONS_PATH, ACTION_DESCRIPTION, [int(_params()["steam_appid"]), market_hash_name]
        )
        self._budget.spend()
        try:
            body = self._query_transport(url)
        except Exception:  # noqa: BLE001 - jeder Transportfehler ist ein Ausfall (3.4)
            self._mark(market_hash_name, REASON_NO_GROUP_ID)
            return None
        try:
            group, bucket = parse_description_group(body)
        except ListingPageError:
            self._mark(market_hash_name, REASON_NO_GROUP_ID)
            return None
        db.set_market_group(self._conn, market_hash_name, group, bucket, now.isoformat())
        return group

    def resolve_property_ids(self, market_hash_name: str) -> PropertyIds | None:
        """Wear- und Paintseed-Id: aus der DB, sonst aus dem Schema der Seite (#23).

        Die Query-Antwort liefert kein `AssetPropertySchema` (Entscheidung 2), deshalb kommen
        die Ids aus der SSR-Seite dieses Namens (Entscheidung 18: ohne Namen gaebe es keine
        URL) und bleiben in `asset_properties`. Fehlt eine der beiden Ids, wird neu gelesen -
        halbe Kenntnis ist keine Kenntnis; ein Ausfall ist `None` mit Grund.
        """
        wear = db.get_asset_property(self._conn, WEAR_PROPERTY_NAME)
        seed = db.get_asset_property(self._conn, SEED_PROPERTY_NAME)
        if wear is not None and seed is not None:
            return PropertyIds(wear=wear, paintseed=seed)
        now = self._current_time()
        start = 0
        ids = self._fetched(
            market_hash_name,
            self._key(market_hash_name, start, None),
            listing_page_url(market_hash_name, start),
            self._transport,
            now,
            lambda body: property_ids(extract_query_data(body)),
        )
        if ids is None:
            self._mark(market_hash_name, REASON_NO_PROPERTY_IDS)
            return None
        stamp = now.isoformat()
        db.set_asset_property(self._conn, WEAR_PROPERTY_NAME, ids.wear, stamp)
        db.set_asset_property(self._conn, SEED_PROPERTY_NAME, ids.paintseed, stamp)
        return ids

    def query_listings(
        self,
        market_hash_name: str,
        start: int = 0,
        float_max: float | None = None,
    ) -> ListingPage | None:
        """Eine Seite ueber `QueryListingsForItem`, mit serverseitigem Float-Filter (#23).

        Ablauf: Gruppen-ID (DB oder `QueryDescription`), Property-Ids (DB oder Seite), dann
        die Query-Action mit `float_max` als Obergrenze des Input-Floats. Ohne
        `query_transport` bleibt die HTML-Seite der Weg (#23: "Listing-Seite als HTML bleibt
        Fallback"); sie kennt keinen Filter, die exakte Pruefung `norm <= avgNorm_max` liegt
        ohnehin beim Aufrufer (Entscheidungen 3 und 23).
        """
        if self._query_transport is None:
            return self.fetch_page(market_hash_name, start)
        now = self._current_time()
        group = self.group_id(market_hash_name)
        if group is None:
            return None
        ids = self.resolve_property_ids(market_hash_name)
        if ids is None:
            return None
        args = listings_query_args(group, start, ids.wear, float_max)
        return self._fetched(
            market_hash_name,
            self._query_key(market_hash_name, start, float_max),
            query_action_url(ACTIONS_PATH, ACTION_LISTINGS, [args]),
            self._query_transport,
            now,
            lambda body: parse_listings_response(body, ids),
        )

    def iter_query_listings(
        self,
        market_hash_name: str,
        max_pages: int,
        float_max: float | None = None,
    ) -> Iterator[MarketListing]:
        """Listings ueber mehrere Query-Seiten; der Filter gilt auf jeder Seite (#23).

        Abbruch wie in Entscheidung 14: `more == False`, `max_pages`, unbrauchbare Antwort,
        Seite ohne Listings (kein Fortschritt -> keine Endlosschleife).
        """
        _check_int(max_pages, "max_pages")
        start = 0
        seen_pages = 0
        while seen_pages < max_pages:
            page = self.query_listings(market_hash_name, start, float_max)
            seen_pages += 1
            if page is None or not page.listings:
                return
            yield from page.listings
            if not page.more:
                return
            start += len(page.listings)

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
