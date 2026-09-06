"""Schritt 9 - Steam-Market-Client. Spezifikation: docs/PLAN.md 3.1, 3.4, 0.1 Bed. 3, v7.1 #20/#21.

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
Grenze eines Budgets) sowie drei begruendete Formatkonstanten:

    _CENT_DECIMALS = 2     Definition von "Cent": ein Waehrungsbetrag hat zwei
                           Nachkommastellen. Keine Stellschraube, sondern die Einheit, in
                           der CLAUDE.md rechnet.
    _THOUSANDS_GROUP = 3   Ziffern hinter einem Tausendertrennzeichen (auch als
                           Ziffernanzahl in den Preis-Regexen). Schreibweise der
                           Preistexte (Festlegung 15), keine Stellschraube.
    two_factor=0           Protokoll-Flag von `itemordershistogram` (kein
                           Steam-Guard-Kontext); Steam erwartet genau diesen Wert, er
                           beschreibt keine Mechanik.

Signaturen:

    WEAR_NAMES: dict[str, str]
        Domaenentabelle Wear-Kuerzel -> Steam-Klarname ("FT" -> "Field-Tested"). Die
        Schluessel sind die von `params["wear_bounds"]`; die Klarnamen sind Steam-Text,
        keine Zahl und keine Stellschraube.
    ENDPOINT_PRICEOVERVIEW / ENDPOINT_PRICEHISTORY / ENDPOINT_ORDERHISTOGRAM: str
        Endpunktnamen aus 3.1; zugleich die Schluessel von `price_cache_ttl_min` und der
        Tabelle `api_cache`.
    REASON_NO_NAMEID / REASON_NO_COOKIE / REASON_TRANSPORT_ERROR / REASON_NOT_SUCCESSFUL: str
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
    OrderBook(highest_buy_order_cent, lowest_sell_order_cent, buy_orders, sell_orders)
    parse_orderhistogram(body) -> OrderBook | None

    history_window(points, now) -> tuple[HistoryPoint, ...]
    volume_30d(points, now) -> int
    p25_30d(points, now) -> int | None
    v_per_day(points, now, order_price_cent) -> Fraction

    BudgetExhausted(RuntimeError)
    RequestBudget(limit) / RequestBudget.from_params(); .limit, .remaining, .spend()

    SteamClient(conn, transport, now, budget, session_cookie=None)
        .unavailable: dict[tuple[str, str], str]   # (market_hash_name, endpunkt) -> Grund
        .priceoverview(name) / .pricehistory(name) / .orderhistogram(name)
        .price_info(name) -> search.PriceInfo
    urllib_transport(session_cookie=None) -> Callable[[str], str]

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

_MARKET_BASE = "https://steamcommunity.com/market/"
_PATH_PRICEOVERVIEW = "priceoverview/"
_PATH_PRICEHISTORY = "pricehistory/"
_PATH_ORDERHISTOGRAM = "itemordershistogram/"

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

_USER_AGENT = "tradeup-scanner (siehe docs/PLAN.md 3.1)"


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
    (Festlegung 20); Steam liefert die Mengen kumuliert.
    """

    highest_buy_order_cent: int | None
    lowest_sell_order_cent: int | None
    buy_orders: tuple[tuple[int, int], ...]
    sell_orders: tuple[tuple[int, int], ...]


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
    """Zugriff auf die drei Endpunkte aus 3.1 mit DB-Cache (v7.1 #21) und Budget (3.4).

    `transport` ist eine Funktion URL -> Antworttext (Festlegung 2), `now` eine Uhr ohne
    Argumente. Fehlschlaege landen in `unavailable` (Festlegung 18) und beenden den Scan
    nicht; nur `BudgetExhausted` schlaegt durch.
    """

    def __init__(
        self,
        conn: Any,
        transport: Callable[[str], str],
        now: Callable[[], datetime],
        budget: RequestBudget,
        session_cookie: str | None = None,
    ) -> None:
        self._conn = conn
        self._transport = transport
        self._now = now
        self._budget = budget
        self.session_cookie = session_cookie
        self.unavailable: dict[tuple[str, str], str] = {}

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
        self, endpoint: str, key: str, url: str, parse: Callable[[str], T | None]
    ) -> T | None:
        """Antwort des Endpunkts, aus dem Cache oder frisch; `None` bei jedem Fehlschlag.

        Reihenfolge: frischer Cache-Treffer kostet weder Budget noch Anfrage (v7.1 #21);
        sonst erst `budget.spend()` (3.4), dann der Transport. Ein Transportfehler und eine
        unlesbare oder erfolglose Antwort werden vermerkt, nicht gecacht und mit `None`
        beantwortet (Festlegung 17); `BudgetExhausted` beendet den Scan.
        """
        now = self._current_time()
        body = self._cached_body(endpoint, key, now)
        if body is not None:
            parsed = self._parse(endpoint, key, body, parse)
            if parsed is not None:
                return parsed
        self._budget.spend()
        try:
            body = self._transport(url)
        except Exception:  # noqa: BLE001 - Festlegung 21: jeder Transportfehler ist ein Ausfall
            self._mark(key, endpoint, REASON_TRANSPORT_ERROR)
            return None
        parsed = self._parse(endpoint, key, body, parse)
        if parsed is None:
            return None
        db.put_cached(self._conn, endpoint, key, now.isoformat(), body)
        return parsed

    def _parse(
        self, endpoint: str, key: str, body: str, parse: Callable[[str], T | None]
    ) -> T | None:
        """Antworttext lesen; unlesbar oder erfolglos ist `None` mit Grund (Festlegung 17)."""
        try:
            parsed = parse(body)
        except (ValueError, TypeError, KeyError, IndexError):
            parsed = None
        if parsed is None:
            self._mark(key, endpoint, REASON_NOT_SUCCESSFUL)
        return parsed

    def priceoverview(self, name: str) -> PriceOverview | None:
        """`priceoverview` zu einem Market-Hash-Name (3.1)."""

        def parse(body: str) -> PriceOverview | None:
            overview = parse_priceoverview(body)
            return overview if overview.success else None

        return self._fetch(ENDPOINT_PRICEOVERVIEW, name, priceoverview_url(name), parse)

    def pricehistory(self, name: str) -> tuple[HistoryPoint, ...] | None:
        """`pricehistory` zu einem Market-Hash-Name (3.1); ohne Session-Cookie keine Anfrage."""
        if self.session_cookie is None:
            self._mark(name, ENDPOINT_PRICEHISTORY, REASON_NO_COOKIE)
            return None
        return self._fetch(
            ENDPOINT_PRICEHISTORY, name, pricehistory_url(name), parse_pricehistory
        )

    def orderhistogram(self, name: str) -> OrderBook | None:
        """`itemordershistogram` zur `item_nameid` aus der DB (v7.1 #20).

        Ohne bekannte Id gibt es keine Anfrage und kein Ergebnis; der Skin faellt
        pessimistisch aus dem Universum, bis die Id nachgetragen ist.
        """
        item_nameid = db.get_item_nameid(self._conn, name)
        if item_nameid is None:
            self._mark(name, ENDPOINT_ORDERHISTOGRAM, REASON_NO_NAMEID)
            return None
        return self._fetch(
            ENDPOINT_ORDERHISTOGRAM,
            name,
            orderhistogram_url(item_nameid),
            parse_orderhistogram,
        )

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
        headers = {"User-Agent": _USER_AGENT}
        if session_cookie is not None:
            headers["Cookie"] = f"steamLoginSecure={session_cookie}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request) as response:
            return response.read().decode("utf-8")

    return fetch
