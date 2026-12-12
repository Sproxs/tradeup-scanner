"""Schritte 9 und 9b - Steam-Market-Client. Spezifikation: docs/PLAN.md 3.1, 3.4,
0.1 Bed. 3, v7.1 #20/#21/#23.

Plan-Wortlaut, der hier umgesetzt wird:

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
`scan_interval_min = 30` stehen je Scan 600 Steam-Anfragen ... zur Verfuegung."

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

v7.1 #23 (Schritt 9b): "Steam-Beta-Market Query-Actions als Primaerweg:
`GET https://steamcommunity.com/market/actions?q=<Aktion>&qp=<JSON-Array der Argumente>` bzw.
`/market/orderbook?q=Load&qp=[appid, market_hash_name]`, Header
`x-valve-request-type: queryAction`, Antwort `{"data": ...}`; ohne Login, ohne `item_nameid`.
Aktionen: `QueryListingsForItem` ... , `QueryPriceHistory` (qp = `[appid, market_hash_name]`
-> `prices[{time, price_median (float-Text), purchases}]`, kein Session-Cookie),
`orderbook/Load` (qp = `[appid, market_hash_name]` -> `amtMaxBuyOrder`, `amtMinSellOrder`,
`cBuyOrders`, `cSellOrders`, `rgCompact*`). Die Alt-Endpunkte (`priceoverview`, `pricehistory`
mit Cookie, `itemordershistogram` mit `item_nameid`, Listing-Seite als HTML) bleiben Fallback;
#20 gilt nur fuer den Alt-Endpunkt. Jede Query-Action zaehlt als eine Steam-Anfrage (3.4),
Cache-TTL je Aktion nach `price_cache_ttl_min` (`listings`, `pricehistory`, `orderhistogram`).
Facetten-Filter (`filters`) sind ungeklaert und werden nicht verwendet."
`QueryListingsForItem` selbst gehoert zu Schritt 10b; hier steht nur der gemeinsame URL-Helfer.

2.3 (v7.1 #19): Outcomes ohne Float-Range (Vanilla-Messer) haben keine Wear-Stufe; ihr
Market-Hash-Name traegt kein Wear-Suffix.

Dieses Modul redet mit dem Steam-Markt und rechnet nur, was 3.1 dafuer verlangt (Fenster,
Volumen, P25, V_tag). Es benutzt ausschliesslich die Standardbibliothek. Geld ist Cent als
`int`, `V_tag` ist `Fraction`, Zeitstempel sind zeitzonenbewusste `datetime` (CLAUDE.md).
Ein Preis wird nie ueber `float` gerechnet: Marktpreis-Texte werden per String-Arithmetik in
Cent gewandelt, JSON-Zahlen mit `json.loads(..., parse_float=str)` als Text gelesen und ueber
`Decimal` verarbeitet.

Alle Zahlen kommen aus params.yaml (CLAUDE.md): `steam_appid`, `steam_currency_id`,
`steam_country`, `steam_language`, `pricehistory_window_days`, `price_cache_ttl_min`,
`steam_rate_limit_per_min`, `scan_interval_min`, `sell_price_percentile` (ueber
`valuation.p25_volume_weighted`). Hier steht keine appid, keine Waehrungs-Id, keine TTL und
kein Fenster als Literal. Die einzigen Zahlen im Code sind strukturelle 0/1 (leere Menge,
Grenze eines Budgets) sowie vier begruendete Formatkonstanten:

    _CENT_DECIMALS = 2     Definition von "Cent": ein Waehrungsbetrag hat zwei
                           Nachkommastellen. Keine Stellschraube, sondern die Einheit, in
                           der CLAUDE.md rechnet.
    _THOUSANDS_GROUP = 3   Ziffern hinter einem Tausendertrennzeichen (auch als
                           Ziffernanzahl in den Preis-Regexen). Schreibweise der
                           Preistexte (Festlegung 15), keine Stellschraube.
    two_factor=0           Protokoll-Flag von `itemordershistogram` (kein
                           Steam-Guard-Kontext); Steam erwartet genau diesen Wert, er
                           beschreibt keine Mechanik.
    _PAIR_LENGTH = 2       Ein Paar (Preis, Menge) in den Kompaktlisten `rgCompact*` der
                           Query-Action hat zwei Elemente - Struktur des Formats (v7.1 #23),
                           keine Stellschraube.

Signaturen:

    WEAR_NAMES: dict[str, str]
        Domaenentabelle Wear-Kuerzel -> Steam-Klarname ("FT" -> "Field-Tested"). Die
        Schluessel sind die von `params["wear_bounds"]`; die Klarnamen sind Steam-Text,
        keine Zahl und keine Stellschraube.
    ENDPOINT_PRICEOVERVIEW / ENDPOINT_PRICEHISTORY / ENDPOINT_ORDERHISTOGRAM: str
        Endpunktnamen aus 3.1; zugleich die Schluessel von `price_cache_ttl_min` und der
        Tabelle `api_cache`.
    REASON_NO_NAMEID / REASON_NO_COOKIE / REASON_TRANSPORT_ERROR / REASON_NOT_SUCCESSFUL /
    REASON_FOREIGN_CURRENCY: str
        Gruende in `SteamClient.unavailable`.

    market_hash_name(name, wear, is_stattrak, is_souvenir) -> str
    priceoverview_url(name) -> str
    pricehistory_url(name) -> str
    orderhistogram_url(item_nameid: int) -> str

    parse_price_cent(text, *, prefix="", suffix="") -> int
    parse_decimal_cent(text) -> int
    parse_steam_timestamp(text) -> datetime

    PriceOverview(success, lowest_price_cent, median_price_cent, volume)
    parse_priceoverview(body) -> PriceOverview
    HistoryPoint(at, median_cent, volume)
    parse_pricehistory(body) -> tuple[HistoryPoint, ...] | None
    OrderBook(highest_buy_order_cent, lowest_sell_order_cent, buy_orders, sell_orders,
              buy_depth=None, sell_depth=None, levels_cumulative=True)
    parse_orderhistogram(body) -> OrderBook | None

    history_window(points, now) -> tuple[HistoryPoint, ...]
    volume_30d(points, now) -> int
    p25_30d(points, now) -> int | None
    v_per_day(points, now, order_price_cent) -> Fraction

    BudgetExhausted(RuntimeError)
    RequestBudget(limit) / RequestBudget.from_params(); .limit, .remaining, .spend()

    QUERY_ACTION_HEADER / QUERY_ACTION_VALUE: str
        Header der Query-Actions (v7.1 #23): "x-valve-request-type: queryAction". Ohne ihn
        antwortet der Beta-Markt nicht; Protokolltext, keine Stellschraube.
    ACCEPT_HEADER / ACCEPT_VALUE: str
        "Accept: */*" auf jeder echten Anfrage (Schritt 19a); ohne ihn antwortet Steam auf
        `QueryPriceHistory` mit 429.
    ACTION_PRICEHISTORY / ACTION_ORDERBOOK / ACTION_LISTINGS: str
        Aktionsnamen aus #23 ("QueryPriceHistory", "Load", "QueryListingsForItem").
    ACTIONS_PATH / ORDERBOOK_PATH: str
        Pfade aus #23 ("/market/actions", "/market/orderbook").

    query_action_url(path, action, args) -> str
    ForeignCurrencyError(ValueError): `.currency` = gelieferte Waehrungs-Id (Schritt 19c)
    parse_query_response(body) -> Any
    parse_pricehistory_action(body) -> tuple[HistoryPoint, ...] | None
    parse_orderbook_action(body) -> OrderBook | None

    SteamClient(conn, transport, now, budget, session_cookie=None, query_transport=None)
        .unavailable: dict[tuple[str, str], str]   # (market_hash_name, endpunkt) -> Grund
        .foreign_currency: dict[tuple[str, str], int]   # dito -> gelieferte Waehrung (19c)
        .priceoverview(name) / .pricehistory(name) / .orderhistogram(name)
        .price_info(name) -> search.PriceInfo
    urllib_transport(session_cookie=None) -> Callable[[str], str]
    urllib_query_transport() -> Callable[[str], str]

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Festlegungen (die ersten zehn vom Teamleiter, 11-20 aus dem Gate-Test; pessimistisch,
CLAUDE.md):

1. `steam_appid`, `steam_currency_id` und `pricehistory_window_days` stehen in params.yaml
   (v7.1 #21); `steam_country`/`steam_language` ebenfalls, als Konfiguration der
   `itemordershistogram`-Anfrage (keine Mechanik).
2. Kein Netzwerk im Modul selbst: der Transport (`Callable[[str], str]`, URL ->
   Antworttext) wird injiziert. `urllib_transport` ist der einzige Ort mit echtem Netz.
3. Zehntelcent werden abgerundet (0.086 -> 8 ct): weniger Erloes ist die pessimistische
   Lesart. Das gilt fuer Stundenmediane und fuer die Graph-Preise.
4. `now` wird injiziert (Uhr als Callable); "Sep 06 2026 16: +0" ->
   `datetime(2026, 9, 6, 16, tzinfo=UTC)`.
5. `item_nameid` kommt ausschliesslich aus `db.get_item_nameid` (v7.1 #20). Ohne Id: keine
   Anfrage, Ergebnis `None`, Grund in `unavailable`. Diese Datei parst kein HTML.
6. Der Cache liegt in `api_cache`; die TTL kommt je Endpunkt aus `price_cache_ttl_min`.
7. Budget je Scan: `steam_rate_limit_per_min x scan_interval_min`. Ist es leer, wird keine
   Anfrage gestellt, sondern `BudgetExhausted` geworfen - der Scan endet, nichts wird
   geschaetzt. Cache-Treffer kosten kein Budget.
8. Der Cache-Schluessel ist fuer alle drei Endpunkte der Market-Hash-Name (nicht die URL und
   nicht die `item_nameid`): so trifft ein Eintrag auch, wenn sich Waehrung oder Sprache in
   params aendern - und eine nachgetragene `item_nameid` macht den Eintrag nicht ungueltig.
9. `market_hash_name` haengt den Wear-Klarnamen in Klammern an; `wear=None` laesst ihn weg
   (2.3, v7.1 #19). Praefixe "StatTrak™ " bzw. "Souvenir "; beides zusammen gibt es
   nicht (ValueError).
10. URLs bauen appid, Waehrung, Land und Sprache aus params ein; der Name wird
    prozentkodiert (`urllib.parse.quote`).
11. Das 30-Tage-Fenster ist unten exklusiv: im Fenster liegt ein Punkt mit
    `at > now - pricehistory_window_days`. Der Punkt genau auf der Grenze faellt heraus
    (weniger Volumen = pessimistisch).
12. Die TTL-Grenze ist ebenfalls exklusiv: ein Eintrag gilt, solange
    `now < fetched_at + TTL`; genau auf der Grenze wird neu geholt.
13. `fetched_at` wird als `now.isoformat()` gespeichert (ISO-8601 wie alle Zeitstempel in
    `db.py`).
14. Zeiten muessen zeitzonenbewusst sein - `now`, der Wert der injizierten Uhr und ein
    gespeichertes `fetched_at`. Eine naive Zeit waere eine geratene Zeitzone: ValueError.
15. `parse_price_cent`: ein Trennzeichen mit genau drei folgenden Ziffern ist ein
    Tausenderpunkt, mit ein bis zwei Ziffern das Dezimaltrennzeichen; jede andere Form ist
    ein ValueError. Es wird nichts geraten und nichts gerundet.
16. `parse_steam_timestamp` akzeptiert nur den Offset "+0" (so liefert Steam es); jeder
    andere Offset ist ein ValueError statt einer stillen Annahme. Die Monatskuerzel liest
    `strptime` in der C-Locale, so wie Steam sie schickt.
17. Eine Antwort mit `success` false/0 wird nicht gecacht (der naechste Scan versucht es
    erneut); das Budget ist aber verbraucht, die Anfrage lief. Eine Antwort, die sich nicht
    lesen laesst (kaputtes JSON, fehlende Felder), zaehlt genauso: Grund
    `REASON_NOT_SUCCESSFUL`, kein Cache-Eintrag, kein Abbruch des Scans.
18. `unavailable` ist nach `(market_hash_name, endpunkt)` geschluesselt: ein Skin kann an
    einem Endpunkt fehlschlagen und am anderen liefern, beide Gruende bleiben stehen. Der
    Grund des letzten Fehlschlags je Paar gewinnt; Eintraege werden nie geloescht. Die
    Universumsauswahl (spaeterer Schritt) entscheidet damit pessimistisch.
19. `price_info(name)` nimmt kein zweites `now`: der Client hat seine injizierte Uhr, zwei
    Uhren koennten TTL-Pruefung und 30-Tage-Fenster auseinanderlaufen lassen. Die reinen
    Funktionen bekommen `now` weiter explizit.
20. Graph-Preise (`buy_order_graph`, `sell_order_graph`) werden wie alle JSON-Zahlen auf
    Cent abgerundet; die Mengen werden unveraendert uebernommen (Steam liefert sie
    kumuliert). In Geld-Entscheidungen geht nach 3.1 nur `highest_buy_order` ein, die
    Sell-Seite wird nur mitgefuehrt.

21. Der Transport ist injiziert und darf alles werfen; welche Ausnahmeklassen das sind,
    steht nirgends fest. Deshalb faengt `_fetch` jede Ausnahme des Transports ab, vermerkt
    `REASON_TRANSPORT_ERROR` und macht weiter - "ein Netzfehler beendet den Scan nicht"
    (3.4). `BudgetExhausted` wird davon nicht beruehrt: `spend()` laeuft vor dem `try`.

Festlegungen 22 bis 26 (Teamleiter, Schritt 9b):

22. Der Query-Transport ist ein eigener injizierter `Callable[[str], str]`, weil die
    Query-Actions den Header `x-valve-request-type: queryAction` brauchen, die
    Transport-Signatur aber URL -> Antworttext bleibt. `query_transport=None` heisst: keine
    Query-Actions verfuegbar - der Client verhaelt sich exakt wie in Schritt 9.
23. `query_action_url` baut `?q=<Aktion>&qp=<json.dumps(args, separators=(",",":"))>`, beide
    Werte prozentkodiert (Festlegung 10). Die Argumente sind Daten des Aufrufers; die `appid`
    holt der Client aus params.
24. Fremdwaehrung ist ein Fehler, keine leere Antwort: `ecurrency`/`eCurrency` ungleich
    `steam_currency_id` -> ValueError in der Parse-Funktion (im Client wird daraus `None`
    plus Grund, kein Cache-Eintrag). Ein Preis in fremder Waehrung darf nie in eine
    Cent-Rechnung geraten.
25. `unavailable` bekommt nur dann einen Eintrag, wenn der Endpunkt am Ende gar nichts
    geliefert hat: faellt der Primaerweg aus und der Fallback liefert, bleibt das Register
    leer. Sind beide Wege gescheitert, gilt Festlegung 18 - der Grund des letzten Versuchs
    (des Fallbacks) gewinnt. Deshalb meldet `_fetch` den Grund an den Aufrufer zurueck,
    statt ihn selbst zu vermerken.
26. Der Cache-Schluessel bleibt `(Endpunkt, Market-Hash-Name)` (Festlegung 8), obwohl der
    Antworttext je nach Weg ein anderes Format hat. Ein Cache-Treffer wird deshalb mit
    beiden Formaten gelesen (Aktion zuerst, dann Alt-Endpunkt); passt keines, gilt der
    Eintrag als unbrauchbar und wird neu geholt. So kann ein Eintrag des einen Wegs nie zu
    falschen Zahlen des anderen Wegs fuehren.

Befunde aus den realen Fixtures (2026-09-07, `tests/fixtures/steam_actions_*`), die hier nur
dokumentiert und nicht korrigiert werden:

A. Zeitversatz: der Alt-Endpunkt schreibt den Zeitpunkt als Text ("Sep 06 2026 16: +0"), die
   Query-Action als Unix-Sekunde; fuer die gemeinsamen Punkte gilt exakt
   `Text-Zeit = Unix-Zeit + 1 h`. Jede Quelle wird mit ihrer eigenen Zeitachse gerechnet -
   eine Umrechnung waere geraten (CLAUDE.md).
B. Medianrundung: der Alt-Endpunkt liefert den Median gerundet ("0.99"), die Query-Action den
   vollen Text ("0.9897295236587524"). Nach dem Abrunden auf Cent (Festlegung 3) ist die
   Aktion nie die optimistischere Quelle (gleich oder 1 ct niedriger).
C. Die Kompaktlisten `rgCompactBuyOrders`/`rgCompactSellOrders` sind flache Paare
   `[preis_cent, menge, ...]` mit Mengen **je Preisstufe** (Summe = `cBuyOrders` bzw.
   `cSellOrders`), waehrend der Alt-Endpunkt im `buy_order_graph` kumulierte Mengen liefert.
   Das haelt `OrderBook.levels_cumulative` fest; in eine Geldentscheidung geht nach 3.1 nur
   `amtMaxBuyOrder`, die Tiefe wird mitgefuehrt.

Beruehrte Annahme aus Anhang A: A7 ("`pricehistory` stabil abrufbar, Rate Limit haelt",
Platzhalter "Fallback Buy Order"): faellt `pricehistory` aus - kein Cookie, Netzfehler,
`success` false -, liefert `price_info` `p25_cent = None` und `volume_30d = 0`; der Fallback
`sell(o) = net(hoechste Buy Order)` ist Sache von `valuation`/`search`.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_FLOOR, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, TypeVar

from tradeup import db, params, search, valuation

T = TypeVar("T")

WEAR_NAMES: dict[str, str] = {
    "FN": "Factory New",
    "MW": "Minimal Wear",
    "FT": "Field-Tested",
    "WW": "Well-Worn",
    "BS": "Battle-Scarred",
}
"""Wear-Kuerzel aus `wear_bounds` -> Klarname im Market-Hash-Name (Steam-Text, 3.1)."""

ENDPOINT_PRICEOVERVIEW = "priceoverview"
ENDPOINT_PRICEHISTORY = "pricehistory"
ENDPOINT_ORDERHISTOGRAM = "orderhistogram"

REASON_NO_NAMEID = "keine item_nameid in der DB (v7.1 #20)"
REASON_NO_COOKIE = "kein Session-Cookie fuer pricehistory (3.1)"
REASON_TRANSPORT_ERROR = "Transportfehler"
REASON_NOT_SUCCESSFUL = "Antwort ohne verwertbaren Inhalt"
REASON_FOREIGN_CURRENCY = "Antwort in fremder Waehrung (v7.1 #21)"

_COMMUNITY_BASE = "https://steamcommunity.com"
_MARKET_BASE = f"{_COMMUNITY_BASE}/market/"
_PATH_PRICEOVERVIEW = "priceoverview/"
_PATH_PRICEHISTORY = "pricehistory/"
_PATH_ORDERHISTOGRAM = "itemordershistogram/"

QUERY_ACTION_HEADER = "x-valve-request-type"
QUERY_ACTION_VALUE = "queryAction"
"""Header jeder Query-Action (v7.1 #23); ohne ihn antwortet der Beta-Markt nicht."""

ACTION_PRICEHISTORY = "QueryPriceHistory"
ACTION_ORDERBOOK = "Load"
ACTION_LISTINGS = "QueryListingsForItem"
"""Aktionsnamen aus #23; `ACTION_LISTINGS` gehoert zu Schritt 10b (hier nur der URL-Bau)."""

ACTIONS_PATH = "/market/actions"
ORDERBOOK_PATH = "/market/orderbook"
"""Pfade aus #23: das Orderbuch der Query-Actions hat einen eigenen Pfad."""

_STATTRAK_PREFIX = "StatTrak™ "
_SOUVENIR_PREFIX = "Souvenir "

_TIMESTAMP_FORMAT = "%b %d %Y %H: +0"
"""Zeitformat von `pricehistory` (Festlegung 16); nur der Offset "+0" wird akzeptiert."""

_CENT_DECIMALS = 2
"""Nachkommastellen eines Waehrungsbetrags - die Definition von "Cent", keine Stellschraube."""

_PRICE_PATTERN = re.compile(r"^\d+(?:[.,]\d+)*$")
"""Preistext nach dem Saeubern: Ziffern, dazwischen Trennzeichen (Festlegung 15)."""

_DECIMAL_PATTERN = re.compile(r"^\d+(?:\.\d+)?$")
"""JSON-Zahl als Text: keine Vorzeichen, kein Exponent, kein Komma (Festlegung 3)."""

_COUNT_PATTERN = re.compile(r"^\d{1,3}(?:[.,]\d{3})*$|^\d+$")
"""Stueckzahl als Text, mit oder ohne Tausendertrennung."""

_THOUSANDS_GROUP = 3
"""Ziffern hinter einem Tausendertrennzeichen - Schreibweise, keine Stellschraube."""

_PAIR_LENGTH = 2
"""Elemente eines Paars (Preis, Menge) in `rgCompact*` - Struktur des Formats (v7.1 #23)."""

_USER_AGENT = "tradeup-scanner (siehe docs/PLAN.md 3.1)"

ACCEPT_HEADER = "Accept"
ACCEPT_VALUE = "*/*"
"""Header jeder echten Anfrage (Schritt 19a, Live-Befund 2026-12-12): ohne `Accept` beantwortet
Steam `QueryPriceHistory` mit HTTP 429, mit `Accept: */*` mit 200 - abwechselnd im Sekundentakt
gegengeprueft, also keine Drosselung. `urllib` schickt von sich aus keinen `Accept`-Header."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _check_int(value: Any, name: str) -> int:
    """Geld und Stueckzahlen sind `int` (CLAUDE.md); `bool` ist kein Betrag."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} muss int sein, nicht {type(value).__name__}")
    return value


def _check_aware(value: datetime, name: str) -> datetime:
    """Zeitzonenbewusste Zeit verlangen (Festlegung 14): naiv hiesse Zeitzone raten."""
    if not isinstance(value, datetime):
        raise TypeError(f"{name} muss datetime sein, nicht {type(value).__name__}")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} muss zeitzonenbewusst sein: {value!r}")
    return value


# --- Market-Hash-Name und URLs (3.1, 2.3) -------------------------------------------------------

def market_hash_name(
    name: str, wear: str | None, is_stattrak: bool, is_souvenir: bool
) -> str:
    """Market-Hash-Name aus Basisname, Wear-Stufe und Praefix (Festlegung 9).

    `wear=None` ist ein Item ohne Float-Range (Vanilla-Messer, 2.3 v7.1): kein Suffix.
    Unbekannte Wear-Stufe oder StatTrak und Souvenir zugleich sind ein ValueError.
    """
    if not isinstance(name, str):
        raise TypeError(f"name muss str sein, nicht {type(name).__name__}")
    if is_stattrak and is_souvenir:
        raise ValueError(f"StatTrak und Souvenir zugleich gibt es nicht: {name!r}")
    prefix = ""
    if is_stattrak:
        prefix = _STATTRAK_PREFIX
    elif is_souvenir:
        prefix = _SOUVENIR_PREFIX
    if wear is None:
        return f"{prefix}{name}"
    if wear not in WEAR_NAMES:
        raise ValueError(f"Unbekannte Wear-Stufe: {wear!r}")
    return f"{prefix}{name} ({WEAR_NAMES[wear]})"


def _query(pairs: dict[str, Any]) -> str:
    """Query-String mit prozentkodierten Werten (Festlegung 10)."""
    return urllib.parse.urlencode(pairs, quote_via=urllib.parse.quote)


def _name_query(name: str) -> str:
    """Gemeinsamer Query von `priceoverview` und `pricehistory`."""
    p = _params()
    return _query(
        {
            "appid": p["steam_appid"],
            "currency": p["steam_currency_id"],
            "market_hash_name": name,
        }
    )


def priceoverview_url(name: str) -> str:
    """URL fuer `priceoverview` (3.1)."""
    return f"{_MARKET_BASE}{_PATH_PRICEOVERVIEW}?{_name_query(name)}"


def pricehistory_url(name: str) -> str:
    """URL fuer `pricehistory` (3.1); die Anfrage braucht zusaetzlich ein Session-Cookie."""
    return f"{_MARKET_BASE}{_PATH_PRICEHISTORY}?{_name_query(name)}"


def orderhistogram_url(item_nameid: int) -> str:
    """URL fuer `itemordershistogram` (3.1) zur bekannten `item_nameid` (v7.1 #20).

    `two_factor=0` ist das Protokoll-Flag der Anfrage (kein Steam-Guard-Kontext), `country`
    und `language` kommen als Konfiguration aus params.yaml.
    """
    _check_int(item_nameid, "item_nameid")
    if item_nameid <= 0:
        raise ValueError(f"item_nameid muss positiv sein, nicht {item_nameid}")
    p = _params()
    query = _query(
        {
            "country": p["steam_country"],
            "language": p["steam_language"],
            "currency": p["steam_currency_id"],
            "item_nameid": item_nameid,
            "two_factor": 0,
        }
    )
    return f"{_MARKET_BASE}{_PATH_ORDERHISTOGRAM}?{query}"


def query_action_url(path: str, action: str, args: Sequence[Any]) -> str:
    """URL einer Query-Action (v7.1 #23, Festlegung 23).

    `?q=<Aktion>&qp=<kompaktes JSON der Argumente>`, beide Werte prozentkodiert. `path` ist
    `ACTIONS_PATH` oder `ORDERBOOK_PATH`; die Argumente kommen unveraendert vom Aufrufer
    (die `appid` holt der Client aus params) - hier wird nichts ergaenzt und nichts geraten.
    """
    if not isinstance(path, str):
        raise TypeError(f"path muss str sein, nicht {type(path).__name__}")
    if not isinstance(action, str):
        raise TypeError(f"action muss str sein, nicht {type(action).__name__}")
    query = _query({"q": action, "qp": json.dumps(list(args), separators=(",", ":"))})
    return f"{_COMMUNITY_BASE}{path}?{query}"


# --- Geld: Text -> Cent (Festlegungen 3 und 15) -------------------------------------------------

def _strip_currency(text: str, prefix: str, suffix: str) -> str:
    """Waehrungszeichen abschneiden: erst das gemeldete Praefix/Suffix, dann Beiwerk am Rand."""
    cleaned = text.strip()
    if prefix and cleaned.startswith(prefix):
        cleaned = cleaned[len(prefix):]
    if suffix and cleaned.endswith(suffix):
        cleaned = cleaned[: -len(suffix)]
    return cleaned.strip().strip("€$£  ")   # Waehrungszeichen und (geschuetzte) Leerzeichen


def parse_price_cent(text: str, *, prefix: str = "", suffix: str = "") -> int:
    """Marktpreis-Text exakt in Cent wandeln - ohne `float`, ohne Raten (Festlegung 15).

    "0,08€" -> 8, "1.234,56€" -> 123456, "12€" -> 1200, "1.234€" -> 123400.
    Ein Trennzeichen mit genau drei folgenden Ziffern trennt Tausender, mit ein bis zwei
    Ziffern die Nachkommastellen. Jede andere Form ist ein ValueError.
    """
    if not isinstance(text, str):
        raise TypeError(f"Preistext muss str sein, nicht {type(text).__name__}")
    cleaned = _strip_currency(text, prefix, suffix)
    if not _PRICE_PATTERN.match(cleaned):
        raise ValueError(f"unlesbarer Preistext: {text!r}")
    groups = re.split(r"[.,]", cleaned)
    integer_digits = groups[0]
    decimal_digits = ""
    for index, group in enumerate(groups[1:], start=1):
        is_last = index == len(groups) - 1
        if len(group) == _THOUSANDS_GROUP:
            integer_digits += group
        elif is_last and 0 < len(group) < _THOUSANDS_GROUP:
            decimal_digits = group
        else:
            raise ValueError(f"unlesbarer Preistext: {text!r}")
    return int(integer_digits + decimal_digits.ljust(_CENT_DECIMALS, "0"))


def parse_decimal_cent(text: str) -> int:
    """JSON-Zahl (als Text) auf Cent abrunden (Festlegung 3): "0.086" -> 8, "2.917" -> 291.

    Nur Dezimalschreibweise ohne Vorzeichen und ohne Exponent; alles andere ist ein
    ValueError, weil es geraten werden muesste.
    """
    if not isinstance(text, str):
        raise TypeError(f"Zahltext muss str sein, nicht {type(text).__name__}")
    if not _DECIMAL_PATTERN.match(text.strip()):
        raise ValueError(f"unlesbare Zahl: {text!r}")
    try:
        value = Decimal(text.strip())
    except InvalidOperation as error:
        raise ValueError(f"unlesbare Zahl: {text!r}") from error
    cent = value.scaleb(_CENT_DECIMALS).to_integral_value(rounding=ROUND_FLOOR)
    return int(cent)


def _parse_count(text: str) -> int:
    """Stueckzahl aus dem Antworttext ("743", "1.234"); nichts wird geraten."""
    cleaned = str(text).strip()
    if not _COUNT_PATTERN.match(cleaned):
        raise ValueError(f"unlesbare Stueckzahl: {text!r}")
    return int(re.sub(r"[.,]", "", cleaned))


def parse_steam_timestamp(text: str) -> datetime:
    """"Sep 06 2026 16: +0" -> `datetime(2026, 9, 6, 16, tzinfo=UTC)` (Festlegung 16)."""
    if not isinstance(text, str):
        raise TypeError(f"Zeittext muss str sein, nicht {type(text).__name__}")
    return datetime.strptime(text.strip(), _TIMESTAMP_FORMAT).replace(tzinfo=UTC)


# --- Antworten lesen (3.1) ----------------------------------------------------------------------

def _load(body: str) -> Any:
    """Antworttext als JSON; Gleitkommazahlen bleiben Text (CLAUDE.md: nie ueber float)."""
    return json.loads(body, parse_float=str)


def _is_successful(data: Any) -> bool:
    """`success` der Antwort; fehlt es oder ist es falsch, gibt es keine Daten (3.1)."""
    return isinstance(data, dict) and bool(data.get("success"))


@dataclass(frozen=True)
class PriceOverview:
    """Antwort von `priceoverview` (3.1). Ohne Erfolg ist jedes Feld `None` - nie geschaetzt."""

    success: bool
    lowest_price_cent: int | None
    median_price_cent: int | None
    volume: int | None


def parse_priceoverview(body: str) -> PriceOverview:
    """`priceoverview` lesen: niedrigstes Listing, Median 24 h, Volumen 24 h."""
    data = _load(body)
    if not _is_successful(data):
        return PriceOverview(False, None, None, None)
    prefix = str(data.get("price_prefix", ""))
    suffix = str(data.get("price_suffix", ""))
    lowest = data.get("lowest_price")
    median = data.get("median_price")
    volume = data.get("volume")
    return PriceOverview(
        True,
        None if lowest is None else parse_price_cent(str(lowest), prefix=prefix, suffix=suffix),
        None if median is None else parse_price_cent(str(median), prefix=prefix, suffix=suffix),
        None if volume is None else _parse_count(str(volume)),
    )


@dataclass(frozen=True)
class HistoryPoint:
    """Ein Stundenmedian aus `pricehistory` (3.1): Zeitpunkt, Median in Cent, Stueckzahl."""

    at: datetime
    median_cent: int
    volume: int


def parse_pricehistory(body: str) -> tuple[HistoryPoint, ...] | None:
    """`pricehistory` lesen; ohne Erfolg `None` (dann greift der Fallback aus 3.1)."""
    data = _load(body)
    if not _is_successful(data) or "prices" not in data:
        return None
    points = []
    for entry in data["prices"]:
        at, median, volume = entry[0], entry[1], entry[2]
        points.append(
            HistoryPoint(
                at=parse_steam_timestamp(str(at)),
                median_cent=parse_decimal_cent(str(median)),
                volume=_parse_count(str(volume)),
            )
        )
    return tuple(points)


@dataclass(frozen=True)
class OrderBook:
    """Antwort von `itemordershistogram` (3.1): Spitzen der Orderbuecher und ihre Tiefe.

    `buy_orders`/`sell_orders` sind `(preis_cent, menge)` in der Reihenfolge der Antwort
    (Festlegung 20). `levels_cumulative` sagt, wie die Mengen zu lesen sind: der
    Alt-Endpunkt liefert sie kumuliert (`True`, Vorgabe), die Query-Action `orderbook/Load`
    je Preisstufe (`False`, Befund C). `buy_depth`/`sell_depth` sind `cBuyOrders`/
    `cSellOrders` der Query-Action; der Alt-Endpunkt nennt keine Tiefe (`None`, nicht
    geschaetzt). In eine Geldentscheidung geht nach 3.1 nur `highest_buy_order_cent`.
    """

    highest_buy_order_cent: int | None
    lowest_sell_order_cent: int | None
    buy_orders: tuple[tuple[int, int], ...]
    sell_orders: tuple[tuple[int, int], ...]
    buy_depth: int | None = None
    sell_depth: int | None = None
    levels_cumulative: bool = True


def _parse_graph(entries: Any) -> tuple[tuple[int, int], ...]:
    """Ein Order-Graph: `[preis, menge, text]` je Eintrag; Preis auf Cent abgerundet."""
    if not entries:
        return ()
    return tuple(
        (parse_decimal_cent(str(entry[0])), _parse_count(str(entry[1]))) for entry in entries
    )


def parse_orderhistogram(body: str) -> OrderBook | None:
    """`itemordershistogram` lesen; ohne Erfolg `None`. Es wird nie HTML geparst (v7.1 #20)."""
    data = _load(body)
    if not _is_successful(data):
        return None
    highest = data.get("highest_buy_order")
    lowest = data.get("lowest_sell_order")
    return OrderBook(
        highest_buy_order_cent=None if highest in (None, "") else _parse_count(str(highest)),
        lowest_sell_order_cent=None if lowest in (None, "") else _parse_count(str(lowest)),
        buy_orders=_parse_graph(data.get("buy_order_graph")),
        sell_orders=_parse_graph(data.get("sell_order_graph")),
    )


# --- Query-Actions lesen (v7.1 #23) -------------------------------------------------------------

def parse_query_response(body: str) -> Any:
    """Nutzlast einer Query-Action; #23: die Antwort ist `{"data": ...}`.

    Fehlt der Umschlag, ist es keine Query-Action-Antwort (etwa ein Alt-Endpunkt-Koerper aus
    dem Cache): ValueError statt einer geratenen Nutzlast (Festlegung 26).
    """
    payload = _load(body)
    if not isinstance(payload, dict) or "data" not in payload:
        raise ValueError("Antwort ohne `data`: keine Query-Action-Antwort")
    return payload["data"]


class ForeignCurrencyError(ValueError):
    """Die Antwort traegt eine andere Waehrungs-Id als `steam_currency_id` (Schritt 19c).

    Unterklasse von `ValueError`, damit Festlegung 24 unveraendert gilt; sie gibt dem Client
    nur die Moeglichkeit, diesen Fall vom unlesbaren Koerper zu unterscheiden und zu melden.
    `currency` ist die Id, die Steam geliefert hat - umgerechnet wird nie.
    """

    def __init__(self, message: str, currency: int) -> None:
        super().__init__(message)
        self.currency = currency


def _check_currency(data: dict[str, Any], field: str) -> None:
    """Festlegung 24: eine fremde Waehrung ist ein Fehler, keine leere Antwort."""
    currency = data.get(field)
    if currency is True or currency is False:      # ein Flag ist keine Waehrungs-Id
        raise ValueError(f"Antwort ohne lesbare Waehrung: {field}={currency!r}")
    if isinstance(currency, int) and currency != int(_params()["steam_currency_id"]):
        raise ForeignCurrencyError(
            f"Antwort in fremder oder fehlender Waehrung: {field}={currency!r}", currency
        )
    if currency != int(_params()["steam_currency_id"]):
        raise ValueError(f"Antwort in fremder oder fehlender Waehrung: {field}={currency!r}")


def _action_payload(body: str, action: str) -> dict[str, Any]:
    """Nutzlast als Objekt; alles andere waere geraten (Festlegung 26): TypeError."""
    data = parse_query_response(body)
    if not isinstance(data, dict):
        raise TypeError(f"`data` von {action} ist kein Objekt: {type(data).__name__}")
    return data


def parse_pricehistory_action(body: str) -> tuple[HistoryPoint, ...] | None:
    """`QueryPriceHistory` lesen (#23): dieselben Stundenmediane wie 3.1, ohne Cookie.

    `time` ist eine Unix-Sekunde in UTC (Befund A: der Alt-Endpunkt liegt eine Stunde davor;
    beide Reihen werden mit ihrer eigenen Zeitachse gerechnet), `price_median` der volle
    float-Text (auf Cent abgerundet, Festlegung 3), `purchases` die Stueckzahl. Ohne
    `prices` gibt es keine Historie: `None`, damit der Aufrufer auf die Buy Order faellt.
    """
    data = _action_payload(body, ACTION_PRICEHISTORY)
    _check_currency(data, "ecurrency")
    if "prices" not in data:
        return None
    points = []
    for entry in data["prices"]:
        points.append(
            HistoryPoint(
                at=datetime.fromtimestamp(_check_int(entry["time"], "time"), UTC),
                median_cent=parse_decimal_cent(str(entry["price_median"])),
                volume=_check_int(entry["purchases"], "purchases"),
            )
        )
    return tuple(points)


def _parse_compact(entries: Any) -> tuple[tuple[int, int], ...]:
    """`rgCompact*` (#23): flache Paare `[preis_cent, menge, ...]`, Mengen je Preisstufe.

    Eine unvollstaendige Liste (ungerade Laenge) wird nicht halb gelesen: ValueError.
    """
    if not entries:
        return ()
    values = list(entries)
    if len(values) % _PAIR_LENGTH:
        raise ValueError(f"Kompaktliste ohne vollstaendige Paare: {len(values)} Werte")
    return tuple(
        (
            _check_int(values[index], "Orderpreis"),
            _check_int(values[index + 1], "Ordermenge"),
        )
        for index in range(0, len(values), _PAIR_LENGTH)
    )


def parse_orderbook_action(body: str) -> OrderBook | None:
    """`orderbook/Load` lesen (#23): Spitzen und Tiefe ohne `item_nameid` (#20 gilt nur alt).

    `success` falsch heisst kein Orderbuch (`None`, nichts wird geschaetzt). Die Preise sind
    bereits Cent-Integer, die Mengen gelten je Preisstufe (Befund C), darum
    `levels_cumulative=False`; ihre Summe ist `cBuyOrders` bzw. `cSellOrders`.
    """
    data = _action_payload(body, ACTION_ORDERBOOK)
    if not data.get("success"):
        return None
    book = data.get("data")
    if not isinstance(book, dict):
        raise TypeError("orderbook/Load ohne inneres `data`")
    _check_currency(book, "eCurrency")
    highest = book.get("amtMaxBuyOrder")
    lowest = book.get("amtMinSellOrder")
    buy_depth = book.get("cBuyOrders")
    sell_depth = book.get("cSellOrders")
    return OrderBook(
        highest_buy_order_cent=(
            None if highest is None else _check_int(highest, "amtMaxBuyOrder")
        ),
        lowest_sell_order_cent=(
            None if lowest is None else _check_int(lowest, "amtMinSellOrder")
        ),
        buy_orders=_parse_compact(book.get("rgCompactBuyOrders")),
        sell_orders=_parse_compact(book.get("rgCompactSellOrders")),
        buy_depth=None if buy_depth is None else _check_int(buy_depth, "cBuyOrders"),
        sell_depth=None if sell_depth is None else _check_int(sell_depth, "cSellOrders"),
        levels_cumulative=False,
    )


def _parse_priceoverview_successful(body: str) -> PriceOverview | None:
    """`priceoverview` mit `success`; ohne Erfolg `None` (Festlegung 17)."""
    overview = parse_priceoverview(body)
    return overview if overview.success else None


def _try_parse(parse: Callable[[str], T | None], body: str) -> T | None:
    """Antworttext lesen; unlesbar oder erfolglos ist `None` (Festlegung 17).

    `ForeignCurrencyError` geht durch (Schritt 19c): der Aufrufer entscheidet, ob er den
    Fall meldet (`SteamClient._fetch`) oder wie jeden Fehltreffer behandelt (Cache).
    """
    try:
        return parse(body)
    except ForeignCurrencyError:
        raise
    except (ValueError, TypeError, KeyError, IndexError):
        return None


_CACHE_PARSERS: dict[str, tuple[Callable[[str], Any], ...]] = {
    ENDPOINT_PRICEOVERVIEW: (_parse_priceoverview_successful,),
    ENDPOINT_PRICEHISTORY: (parse_pricehistory_action, parse_pricehistory),
    ENDPOINT_ORDERHISTOGRAM: (parse_orderbook_action, parse_orderhistogram),
}
"""Festlegung 26: ein Cache-Eintrag wird mit beiden Formaten gelesen - Aktion zuerst."""


def _parse_cached(endpoint: str, body: str) -> Any:
    """Gecachten Koerper lesen; passt kein Format, ist der Eintrag unbrauchbar (`None`)."""
    for parse in _CACHE_PARSERS[endpoint]:
        try:
            parsed = _try_parse(parse, body)
        except ForeignCurrencyError:     # Cache-Eintrag aus anderer Waehrung: Fehltreffer
            parsed = None
        if parsed is not None:
            return parsed
    return None


# --- Fenster, Volumen, P25, V_tag (3.1, 0.1 Bed. 3) ---------------------------------------------

def _window_days() -> int:
    """Fensterlaenge aus params (v7.1 #21) - hier steht keine 30."""
    return int(_params()["pricehistory_window_days"])


def history_window(
    points: Sequence[HistoryPoint], now: datetime
) -> tuple[HistoryPoint, ...]:
    """Punkte im Fenster `pricehistory_window_days` vor `now`, unten exklusiv (Festlegung 11)."""
    _check_aware(now, "now")
    cutoff = now - timedelta(days=_window_days())
    return tuple(point for point in points if point.at > cutoff)


def volume_30d(points: Sequence[HistoryPoint], now: datetime) -> int:
    """`Volumen_30d` (3.1): Summe der Stueckzahlen im Fenster."""
    return sum(point.volume for point in history_window(points, now))


def p25_30d(points: Sequence[HistoryPoint], now: datetime) -> int | None:
    """`P25` (3.1) volumengewichtet ueber die Stundenmediane des Fensters.

    Ohne Volumen im Fenster gibt es kein Perzentil: `None`. Der Aufrufer setzt dann
    `sell = 0` (3.1) - geschaetzt wird nichts (CLAUDE.md).
    """
    window = history_window(points, now)
    if sum(point.volume for point in window) <= 0:
        return None
    return valuation.p25_volume_weighted(
        [(point.median_cent, point.volume) for point in window]
    )


def v_per_day(
    points: Sequence[HistoryPoint], now: datetime, order_price_cent: int
) -> Fraction:
    """`V_tag` (0.1 Bed. 3 A): Verkaeufe pro Tag zu Kaeuferpreis <= Orderpreis, exakt als Bruch."""
    _check_int(order_price_cent, "order_price_cent")
    window = history_window(points, now)
    volume = sum(point.volume for point in window if point.median_cent <= order_price_cent)
    return Fraction(volume, _window_days())


# --- Anfragebudget (3.4) ------------------------------------------------------------------------

class BudgetExhausted(RuntimeError):
    """Das Anfragebudget des Scans ist leer (3.4); es wird nichts mehr geholt und nichts geraten."""


class RequestBudget:
    """Anfragen je Scan (3.4). `spend()` vor jeder echten Anfrage; Cache-Treffer zahlen nicht."""

    def __init__(self, limit: int) -> None:
        _check_int(limit, "limit")
        if limit < 0:
            raise ValueError(f"limit darf nicht negativ sein: {limit}")
        self.limit = limit
        self.remaining = limit

    @classmethod
    def from_params(cls) -> RequestBudget:
        """3.4: `steam_rate_limit_per_min x scan_interval_min` Anfragen je Scan."""
        p = _params()
        return cls(int(p["steam_rate_limit_per_min"]) * int(p["scan_interval_min"]))

    def spend(self) -> None:
        """Eine Anfrage abbuchen; ist nichts mehr da, endet der Scan mit `BudgetExhausted`."""
        if self.remaining <= 0:
            raise BudgetExhausted(f"Anfragebudget je Scan aufgebraucht (limit {self.limit})")
        self.remaining -= 1


# --- Client (3.1, 3.4, v7.1 #20/#21) ------------------------------------------------------------

class SteamClient:
    """Zugriff auf die Endpunkte aus 3.1 mit DB-Cache (v7.1 #21) und Budget (3.4).

    `transport` ist eine Funktion URL -> Antworttext (Festlegung 2), `now` eine Uhr ohne
    Argumente. `query_transport` ist der zweite Transport fuer die Query-Actions aus v7.1
    #23 (eigener Header, Festlegung 22); ohne ihn verhaelt sich der Client wie in Schritt 9.
    Fehlschlaege landen in `unavailable` (Festlegungen 18 und 25) und beenden den Scan
    nicht; nur `BudgetExhausted` schlaegt durch.
    """

    def __init__(
        self,
        conn: Any,
        transport: Callable[[str], str],
        now: Callable[[], datetime],
        budget: RequestBudget,
        session_cookie: str | None = None,
        query_transport: Callable[[str], str] | None = None,
    ) -> None:
        self._conn = conn
        self._transport = transport
        self._now = now
        self._budget = budget
        self.session_cookie = session_cookie
        self._query_transport = query_transport
        self.unavailable: dict[tuple[str, str], str] = {}
        self.foreign_currency: dict[tuple[str, str], int] = {}

    def _current_time(self) -> datetime:
        """Zeit der injizierten Uhr; naiv ist ein ValueError (Festlegung 14)."""
        return _check_aware(self._now(), "now()")

    def _ttl(self, endpoint: str) -> timedelta:
        """Cache-TTL des Endpunkts aus `price_cache_ttl_min` (3.1)."""
        return timedelta(minutes=int(_params()["price_cache_ttl_min"][endpoint]))

    def _mark(self, name: str, endpoint: str, reason: str) -> None:
        """Grund je `(Name, Endpunkt)` festhalten (Festlegung 18)."""
        self.unavailable[(name, endpoint)] = reason

    def _cached_body(self, endpoint: str, key: str, now: datetime) -> str | None:
        """Frischen Cache-Eintrag holen; Grenze exklusiv (Festlegung 12)."""
        cached = db.get_cached(self._conn, endpoint, key)
        if cached is None:
            return None
        fetched_at, body = cached
        stamp = _check_aware(datetime.fromisoformat(fetched_at), "fetched_at")
        if now < stamp + self._ttl(endpoint):
            return body
        return None

    def _fetch(
        self,
        endpoint: str,
        key: str,
        url: str,
        parse: Callable[[str], T | None],
        transport: Callable[[str], str],
    ) -> tuple[T | None, str]:
        """Antwort des Endpunkts ueber `transport`, aus dem Cache oder frisch.

        Ergebnis ist `(Wert, Grund)`: bei Erfolg der Wert und ein leerer Grund, sonst `None`
        und der Grund fuer `unavailable`. Vermerkt wird er nicht hier, sondern vom Aufrufer -
        erst wenn auch der Fallback nichts geliefert hat (Festlegung 25).

        Reihenfolge: ein frischer Cache-Treffer kostet weder Budget noch Anfrage (v7.1 #21)
        und wird mit beiden Formaten gelesen (Festlegung 26); passt keines, gilt der Eintrag
        als unbrauchbar und es wird neu geholt. Sonst erst `budget.spend()` (3.4), dann der
        Transport. Ein Transportfehler und eine unlesbare oder erfolglose Antwort werden
        nicht gecacht (Festlegung 17); `BudgetExhausted` beendet den Scan.
        """
        now = self._current_time()
        body = self._cached_body(endpoint, key, now)
        if body is not None:
            cached = _parse_cached(endpoint, body)
            if cached is not None:
                return cached, ""
        self._budget.spend()
        try:
            body = transport(url)
        except Exception:  # noqa: BLE001 - Festlegung 21: jeder Transportfehler ist ein Ausfall
            return None, REASON_TRANSPORT_ERROR
        try:
            parsed = _try_parse(parse, body)
        except ForeignCurrencyError as error:
            # Schritt 19c: eigens vermerkt, weil der Grund in `unavailable` vom Fallback
            # ueberschrieben werden kann (Festlegung 25) - die Meldung soll ihn trotzdem kennen.
            self.foreign_currency[(key, endpoint)] = error.currency
            return None, REASON_FOREIGN_CURRENCY
        if parsed is None:
            return None, REASON_NOT_SUCCESSFUL
        db.put_cached(self._conn, endpoint, key, now.isoformat(), body)
        return parsed, ""

    def _action_args(self, name: str) -> list[Any]:
        """Argumente der beiden Preis-Aktionen (#23): `[appid, market_hash_name]`."""
        return [int(_params()["steam_appid"]), name]

    def priceoverview(self, name: str) -> PriceOverview | None:
        """`priceoverview` zu einem Market-Hash-Name (3.1); #23 kennt dafuer keine Aktion."""
        overview, reason = self._fetch(
            ENDPOINT_PRICEOVERVIEW,
            name,
            priceoverview_url(name),
            _parse_priceoverview_successful,
            self._transport,
        )
        if overview is None:
            self._mark(name, ENDPOINT_PRICEOVERVIEW, reason)
        return overview

    def pricehistory(self, name: str) -> tuple[HistoryPoint, ...] | None:
        """Stundenmediane zu einem Market-Hash-Name (3.1).

        Primaerweg ist die Query-Action `QueryPriceHistory` (#23, kein Session-Cookie);
        faellt sie aus, wird der Alt-Endpunkt versucht, der ein Cookie braucht (3.1). Erst
        wenn beide Wege nichts liefern, steht der Grund des letzten Versuchs in
        `unavailable` (Festlegung 25).
        """
        if self._query_transport is not None:
            points, reason = self._fetch(
                ENDPOINT_PRICEHISTORY,
                name,
                query_action_url(ACTIONS_PATH, ACTION_PRICEHISTORY, self._action_args(name)),
                parse_pricehistory_action,
                self._query_transport,
            )
            if points is not None:
                return points
        if self.session_cookie is None:
            reason = REASON_NO_COOKIE
        else:
            points, reason = self._fetch(
                ENDPOINT_PRICEHISTORY,
                name,
                pricehistory_url(name),
                parse_pricehistory,
                self._transport,
            )
            if points is not None:
                return points
        self._mark(name, ENDPOINT_PRICEHISTORY, reason)
        return None

    def orderhistogram(self, name: str) -> OrderBook | None:
        """Orderbuch zu einem Market-Hash-Name (3.1).

        Primaerweg ist die Query-Action `orderbook/Load` (#23, ohne `item_nameid`); der
        Alt-Endpunkt braucht die Id aus der DB (v7.1 #20). Ohne beides gibt es kein
        Ergebnis, und der Skin faellt pessimistisch aus dem Universum.
        """
        if self._query_transport is not None:
            book, reason = self._fetch(
                ENDPOINT_ORDERHISTOGRAM,
                name,
                query_action_url(ORDERBOOK_PATH, ACTION_ORDERBOOK, self._action_args(name)),
                parse_orderbook_action,
                self._query_transport,
            )
            if book is not None:
                return book
        item_nameid = db.get_item_nameid(self._conn, name)
        if item_nameid is None:
            reason = REASON_NO_NAMEID
        else:
            book, reason = self._fetch(
                ENDPOINT_ORDERHISTOGRAM,
                name,
                orderhistogram_url(item_nameid),
                parse_orderhistogram,
                self._transport,
            )
            if book is not None:
                return book
        self._mark(name, ENDPOINT_ORDERHISTOGRAM, reason)
        return None

    def price_info(self, name: str) -> search.PriceInfo:
        """Preisdaten eines Market-Hash-Name fuer die Bewertung (3.1).

        `p25_cent` und `volume_30d` kommen aus `pricehistory`, die hoechste Buy Order aus
        `itemordershistogram`. Fehlt eine Quelle, bleibt ihr Wert leer (`None` bzw. 0) -
        geschaetzt wird nichts (CLAUDE.md); den Fallback aus 3.1 zieht `valuation`.
        """
        points = self.pricehistory(name)
        book = self.orderhistogram(name)
        if points is None:
            p25_cent: int | None = None
            volume = 0
        else:
            now = self._current_time()
            p25_cent = p25_30d(points, now)
            volume = volume_30d(points, now)
        return search.PriceInfo(
            p25_cent=p25_cent,
            volume_30d=volume,
            highest_buy_order_cent=None if book is None else book.highest_buy_order_cent,
        )


def urllib_transport(session_cookie: str | None = None) -> Callable[[str], str]:
    """Echter Transport (Festlegung 2): URL -> Antworttext, nur Standardbibliothek.

    `session_cookie` ist der Wert von `steamLoginSecure` des separaten, nicht handelnden
    Kontos (3.1); ohne ihn liefert `pricehistory` nichts. In Tests wird diese Funktion nur
    unter der Socket-Sperre aus `tests/conftest.py` aufgerufen.
    """

    def fetch(url: str) -> str:
        headers = {"User-Agent": _USER_AGENT, ACCEPT_HEADER: ACCEPT_VALUE}
        if session_cookie is not None:
            headers["Cookie"] = f"steamLoginSecure={session_cookie}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request) as response:
            return response.read().decode("utf-8")

    return fetch


def urllib_query_transport() -> Callable[[str], str]:
    """Echter Transport der Query-Actions (v7.1 #23, Festlegung 22): URL -> Antworttext.

    Traegt den Header `x-valve-request-type: queryAction` und kein Cookie - #23: "ohne
    Login". Nur Standardbibliothek; in Tests laeuft diese Funktion ausschliesslich unter der
    Socket-Sperre aus `tests/conftest.py`.
    """

    def fetch(url: str) -> str:
        headers = {
            "User-Agent": _USER_AGENT,
            ACCEPT_HEADER: ACCEPT_VALUE,
            QUERY_ACTION_HEADER: QUERY_ACTION_VALUE,
        }
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request) as response:
            return response.read().decode("utf-8")

    return fetch
