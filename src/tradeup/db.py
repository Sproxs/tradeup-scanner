"""Schritt 8 - Trade-Log und Listings. Spezifikation: docs/PLAN.md 1.2, 1.3.

Plan-Wortlaut, der hier umgesetzt wird:

1.2 "Trade-Log (SQLite, ab Tag 1)":

    purchases: id, asset_id, skin_id, float, price, currency in {S,E}, marketplace,
               way in {A,B1,B2}, bought_at, purpose in {input, reject, p_test},
               contract_id (nullable), hold_until
    sales:     id, asset_id, buyer_price, net, currency, marketplace, sold_at, listed_at,
               purpose in {output, reject}
    contracts: id, executed_at, n, input_asset_ids[], is_stattrak, avgNorm_predicted,
               outcome_asset_id, outcome_skin_id, outFloat_predicted, outFloat_actual,
               C_in, churn_cost, revenue, roi_realised
    fx_rates:  measured_at, r, method

    "Betraege in Cent als Integer. `roi_realised = revenue / (C_in + churn_cost) - 1`."

1.3 "Float-Aufloesung je Listing":

    listings: listing_id, marketplace, skin_id, price, inspect_link, float (Text, nullable),
              paintseed, resolved_at, seen_at, gone_at

    "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."
    "`float` als Text der Originalquelle, Umwandlung in float64 erst in der Engine."

Aenderungsprotokoll v7.1 #20 (zu 3.1/1.2): "`item_nameid` (fuer `itemordershistogram`) wird
nie aus dem Seiten-HTML geparst ..., sondern je Market-Hash-Name persistent in der DB
gehalten (Tabelle `item_nameids`, einmalig ermittelt/nachgetragen)."

Aenderungsprotokoll v7.1 #21 (zu 3.1/1.2): "Cache der Endpunkt-Antworten mit den TTLs aus
`price_cache_ttl_min` liegt persistent in der DB (Tabelle `api_cache`), damit das
Anfragebudget je Scan (3.4) ueber Scans hinweg gilt."

Aenderungsprotokoll v7.1 #23 (zu 3.1/1.3/1.2): "`strItemName` akzeptiert nur die Gruppen-ID
`G...`, die je Market-Hash-Name ueber `QueryDescription` ... ermittelt und persistent in
`market_groups` gehalten wird; die Wear-/Paintseed-Property-IDs werden einmalig aus dem
`AssetPropertySchema` der Listing-Seite gelesen und in `asset_properties` persistiert."

    item_nameids:     market_hash_name, item_nameid, recorded_at, source
    api_cache:        endpoint, key, fetched_at, body
    market_groups:    market_hash_name, group_id, bucket_id, recorded_at
    asset_properties: name, property_id, recorded_at

docs/TASKS.md Zeile 14d4 (Nutzerfluss 5): "Das Ergebnis des letzten Scans ueberlebt den
Neustart des Servers." Dafuer kommt eine Tabelle dazu, die nicht aus 1.2 stammt:

    last_scan:        id (genau eine Zeile), version, body

Dieses Modul ist die Speicherschicht und rechnet nicht. Es braucht keine Stellschraube aus
params.yaml und hat deshalb kein `_params()` (anders als fees/wear/rules/valuation): die
Aufzaehlungen `currency in {S,E}`, `way in {A,B1,B2}` und die beiden `purpose`-Mengen sind
Domaenenwerte aus 1.2, keine Parameter, und stehen genau einmal im `CREATE TABLE` als
CHECK-Constraint. Schritt 7 (statische Daten, 1.1) ist uebersprungen; `skin_id` ist hier ein
reiner Textschluessel ohne Fremdschluessel auf statische Daten.

Geld ist Cent als `int`, Floats sind der Originaltext der Quelle als `str` (CLAUDE.md). Ein
`float` an einer Geld- oder Float-Stelle ist ein TypeError, kein still gerundeter Wert; `r`
(fx_rates) und `roi_realised` sind ebenfalls Text, damit nie ein float in die Datenbank kommt.
Zeitstempel sind ISO-8601-Text (UTC), kein `datetime`: sonst muesste diese Schicht eine
Zeitzone raten.

Signaturen:

    connect(path: str | Path = ":memory:") -> sqlite3.Connection
        Oeffnet die Datenbank, setzt `PRAGMA foreign_keys = ON` und
        `row_factory = sqlite3.Row` und legt das Schema idempotent an
        (`CREATE TABLE IF NOT EXISTS`).

    Purchase(id, asset_id, skin_id, float, price, currency, marketplace, way, bought_at,
        purpose, contract_id, hold_until)
    Sale(id, asset_id, buyer_price, net, currency, marketplace, sold_at, listed_at, purpose)
    Contract(id, executed_at, n, input_asset_ids, is_stattrak, avg_norm_predicted,
        outcome_asset_id, outcome_skin_id, out_float_predicted, out_float_actual, c_in,
        churn_cost, revenue, roi_realised)
    FxRate(id, measured_at, r, method)
    Listing(listing_id, marketplace, skin_id, price, inspect_link, float, paintseed,
        resolved_at, seen_at, gone_at)
        Frozen Dataclasses; Feldnamen wie in 1.2/1.3, nur in snake_case
        (`avgNorm_predicted` -> `avg_norm_predicted`, `C_in` -> `c_in`). `id` ist
        `int | None`: `None` -> SQLite vergibt die Id, ein gesetztes `id` wird unveraendert
        gespeichert (Wiederherstellen aus einem Backup).

    insert_purchase / insert_sale / insert_contract / insert_fx_rate (conn, obj) -> int
    get_purchase / get_sale / get_contract / get_fx_rate (conn, id) -> obj | None
    list_purchases / list_sales / list_contracts / list_fx_rates (conn) -> list[obj]
        Insert-Reihenfolge (`ORDER BY id`), leere Tabelle -> `[]`.

    upsert_listing(conn, listing) -> None      # Schluessel `(marketplace, listing_id)`
    get_listing(conn, marketplace, listing_id) -> Listing | None
    list_listings(conn) -> list[Listing]       # Reihenfolge des ersten Sehens (`rowid`)
    candidate_listings(conn) -> list[Listing]  # `float IS NOT NULL AND gone_at IS NULL`

    set_item_nameid(conn, market_hash_name, item_nameid, recorded_at, source) -> None
    get_item_nameid(conn, market_hash_name) -> int | None    # unbekannt -> None (v7.1 #20)
    put_cached(conn, endpoint, key, fetched_at, body) -> None    # Schluessel (endpoint, key)
    get_cached(conn, endpoint, key) -> tuple[str, str] | None    # (fetched_at, body)
        Beides Upserts; der Antworttext wird unveraendert gespeichert. Die TTL-Pruefung
        gehoert nicht hierher (diese Schicht rechnet nicht), sondern in den Client.

    put_last_scan(conn, version, body) -> None         # ersetzt den einen Stand (14d4)
    get_last_scan(conn) -> tuple[str, str] | None      # (version, body); kein Stand -> None
        Wie `api_cache` ohne Blick in den Rumpf; das Format gehoert `scanstore`.

    set_market_group(conn, market_hash_name, group_id, bucket_id, recorded_at) -> None
    get_market_group(conn, market_hash_name) -> tuple[str, str | None] | None   # v7.1 #23
    set_asset_property(conn, name, property_id, recorded_at) -> None
    get_asset_property(conn, name) -> int | None                                # v7.1 #23
        Upserts ohne TTL: beide Werte sind stabil (die Gruppe eines Items und die Ids des
        `AssetPropertySchema` aendern sich nicht). Unbekannt ist `None`, nie ein Platzhalter.

    roi_realised_fraction(revenue, c_in, churn_cost) -> Fraction
    format_roi(value: Fraction) -> str         # `str(Fraction)`, z. B. "8/17", "0"
    parse_roi(text: str) -> Fraction           # Umkehrung

Entscheidungen, die der Plan offen laesst (pessimistisch, CLAUDE.md):

1. Typfehler vs. Wertfehler: Typen prueft der Python-Layer (`__post_init__`) und meldet
   TypeError schon beim Konstruieren, also vor jedem Insert. Ein `bool` gilt dabei nicht als
   `int` (Geld) und ein `int` nicht als `bool` (`is_stattrak`). Die Wertemengen aus 1.2
   (currency/way/purpose) prueft die Datenbank per CHECK und meldet `sqlite3.IntegrityError`.
   So gibt es genau eine Stelle je Regel.
2. Nullable ist genau das, was der Plan markiert, plus die Felder, die beim Schreiben
   nachweislich noch nicht existieren: purchases `contract_id` (1.2 markiert) und
   `hold_until` (kein Hold bekannt); contracts `outcome_asset_id`, `outcome_skin_id`,
   `out_float_actual` (Outcome erst nach Inspect), `revenue` und `roi_realised` (erst nach
   dem Verkauf); listings `float`, `paintseed`, `resolved_at` und `gone_at` (1.3). Alles
   andere ist NOT NULL - insbesondere `purchases.float`: 1.3 markiert `float` ausdruecklich
   als nullable, 1.2 nicht, und ein Item ohne aufgeloesten Float wird nicht als Input
   verbucht (CLAUDE.md: fehlender Float -> `float_unknown`, nicht rechnen).
3. `roi_realised` wird als Bruchtext "p/q" gespeichert (`format_roi`), nicht als REAL: 1.2
   verlangt Exaktheit ueber Cent-Betraege, und ein float waere gerundet.
4. `input_asset_ids[]` wird als JSON-Text gespeichert (SQLite kennt keine Listen); die
   Reihenfolge bleibt die des Contracts. Eine Liste wird beim Konstruieren in ein Tupel
   gewandelt, ein einzelner `str` ist ein TypeError (er waere sonst eine Folge von Zeichen).
5. `list_listings` liefert die Reihenfolge des ersten Sehens (`rowid`); ein `upsert_listing`
   auf ein bekanntes Listing aendert die Position nicht.
6. `n == len(input_asset_ids)` wird hier NICHT erzwungen - 1.2 sagt dazu nichts und fuehrt
   `n` als eigenes Feld; die Contract-Regeln stehen in `rules.py` (2.4).
7. Negative Betraege sind ein ValueError (Python-Layer) und per CHECK >= 0 im Schema
   verboten - auch fuer `listings.price`, damit jede Geldspalte dieselbe Regel hat.

8. `item_nameids` und `api_cache` (v7.1 #20/#21) sind Beiwerk der Preisquelle, keine
   Trade-Log-Tabellen: sie haben deshalb keine Dataclass, sondern nur die vier Funktionen
   oben. `item_nameid` ist eine Steam-Id, kein Betrag: sie muss `int` und positiv sein
   (Python-Layer meldet TypeError/ValueError, das Schema haelt zusaetzlich per CHECK
   dagegen). `api_cache.body` ist der unveraenderte Antworttext (v7.1 #21) - er wird hier
   nie geparst, sonst muesste die Speicherschicht das Antwortformat kennen.

9. `market_groups` und `asset_properties` (v7.1 #23) sind wie `item_nameids` Beiwerk der
   Preisquelle und ohne Dataclass. `group_id` ist ein nicht leerer Text (ein leerer waere ein
   stillschweigendes "unbekannt"), `bucket_id` ist nullable (er gilt je Wear-Stufe und ist
   nur Beleg), `property_id` ist eine Steam-Id: `int` und positiv, im Schema zusaetzlich per
   CHECK. Beide Tabellen haben kein `recorded_at`-Verfallsdatum; wer neu ermittelt,
   ueberschreibt die Zeile (Upsert).

10. `last_scan` (14d4) ist wie `api_cache` Beiwerk und ohne Dataclass: `version` und `body`
    sind Text, der Rumpf wird hier nie geparst. Die Tabelle haelt genau eine Zeile - "Letzter
    Scan" ist Einzahl, ein neuer Stand ersetzt den alten, es sammelt sich kein Verlauf an
    (sonst muesste jemand entscheiden, welcher Eintrag "der letzte" ist). Das Schema haelt die
    Regel per `CHECK (id = 1)`, das Schreiben per Upsert auf denselben Schluessel. Dass `db`
    die `ScanView` nicht kennt, ist Absicht: `viewmodel` importiert `db`, der umgekehrte Weg
    waere ein Ringschluss.

`fx_rates` hat im Plan keinen Schluessel; es bekommt ein `id` als Autoincrement, damit
`get_fx_rate` einen Schluessel hat (dokumentierte Ergaenzung). `listings` hat kein `id`, der
Primaerschluessel ist `(marketplace, listing_id)`.
"""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS contracts (
    id                  INTEGER PRIMARY KEY,
    executed_at         TEXT    NOT NULL,
    n                   INTEGER NOT NULL,
    input_asset_ids     TEXT    NOT NULL,
    is_stattrak         INTEGER NOT NULL CHECK (is_stattrak IN (0, 1)),
    avg_norm_predicted  TEXT    NOT NULL,
    outcome_asset_id    TEXT,
    outcome_skin_id     TEXT,
    out_float_predicted TEXT    NOT NULL,
    out_float_actual    TEXT,
    c_in                INTEGER NOT NULL CHECK (c_in >= 0),
    churn_cost          INTEGER NOT NULL CHECK (churn_cost >= 0),
    revenue             INTEGER CHECK (revenue IS NULL OR revenue >= 0),
    roi_realised        TEXT
);

CREATE TABLE IF NOT EXISTS purchases (
    id          INTEGER PRIMARY KEY,
    asset_id    TEXT    NOT NULL,
    skin_id     TEXT    NOT NULL,
    "float"     TEXT    NOT NULL,
    price       INTEGER NOT NULL CHECK (price >= 0),
    currency    TEXT    NOT NULL CHECK (currency IN ('S', 'E')),
    marketplace TEXT    NOT NULL,
    way         TEXT    NOT NULL CHECK (way IN ('A', 'B1', 'B2')),
    bought_at   TEXT    NOT NULL,
    purpose     TEXT    NOT NULL CHECK (purpose IN ('input', 'reject', 'p_test')),
    contract_id INTEGER REFERENCES contracts(id),
    hold_until  TEXT
);

CREATE TABLE IF NOT EXISTS sales (
    id          INTEGER PRIMARY KEY,
    asset_id    TEXT    NOT NULL,
    buyer_price INTEGER NOT NULL CHECK (buyer_price >= 0),
    net         INTEGER NOT NULL CHECK (net >= 0),
    currency    TEXT    NOT NULL CHECK (currency IN ('S', 'E')),
    marketplace TEXT    NOT NULL,
    sold_at     TEXT    NOT NULL,
    listed_at   TEXT    NOT NULL,
    purpose     TEXT    NOT NULL CHECK (purpose IN ('output', 'reject'))
);

CREATE TABLE IF NOT EXISTS fx_rates (
    id          INTEGER PRIMARY KEY,
    measured_at TEXT NOT NULL,
    r           TEXT NOT NULL,
    method      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS listings (
    listing_id   TEXT    NOT NULL,
    marketplace  TEXT    NOT NULL,
    skin_id      TEXT    NOT NULL,
    price        INTEGER NOT NULL CHECK (price >= 0),
    inspect_link TEXT    NOT NULL,
    "float"      TEXT,
    paintseed    INTEGER,
    resolved_at  TEXT,
    seen_at      TEXT    NOT NULL,
    gone_at      TEXT,
    PRIMARY KEY (marketplace, listing_id)
);

CREATE TABLE IF NOT EXISTS item_nameids (
    market_hash_name TEXT    PRIMARY KEY,
    item_nameid      INTEGER NOT NULL CHECK (item_nameid > 0),
    recorded_at      TEXT    NOT NULL,
    source           TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS market_groups (
    market_hash_name TEXT PRIMARY KEY,
    group_id         TEXT NOT NULL,
    bucket_id        TEXT,
    recorded_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS asset_properties (
    name        TEXT    PRIMARY KEY,
    property_id INTEGER NOT NULL CHECK (property_id > 0),
    recorded_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
    endpoint   TEXT NOT NULL,
    key        TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    body       TEXT NOT NULL,
    PRIMARY KEY (endpoint, key)
);

CREATE TABLE IF NOT EXISTS last_scan (
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    version TEXT    NOT NULL,
    body    TEXT    NOT NULL
);
"""
"""Schema aus 1.2, 1.3 und v7.1 #20/#21/#23; die Wertemengen des Plans stehen hier als CHECK.

`connect` fuehrt das Skript bei jedem Oeffnen aus (`CREATE TABLE IF NOT EXISTS`), eine
bestehende Datenbank bekommt neue Tabellen also beim naechsten Verbinden.
"""


# --- Typpruefungen (Entscheidung 1) -------------------------------------------------------------

def _check_int(value: Any, name: str) -> int:
    """Geld und Stueckzahlen sind `int` (CLAUDE.md). `bool` ist kein Betrag, auch wenn es int ist."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} muss int sein, nicht {type(value).__name__}")
    return value


def _check_money(value: Any, name: str) -> int:
    """Cent-Betrag: `int` und nicht negativ (Entscheidung 7)."""
    _check_int(value, name)
    if value < 0:
        raise ValueError(f"{name} darf nicht negativ sein: {value}")
    return value


def _check_optional_money(value: Any, name: str) -> int | None:
    """Wie `_check_money`, aber `None` ist erlaubt (Entscheidung 2)."""
    return None if value is None else _check_money(value, name)


def _check_optional_int(value: Any, name: str) -> int | None:
    """Wie `_check_int`, aber `None` ist erlaubt (Entscheidung 2)."""
    return None if value is None else _check_int(value, name)


def _check_str(value: Any, name: str) -> str:
    """Floats, Zeitstempel und Schluessel sind Text (CLAUDE.md: Originaltext der Quelle)."""
    if not isinstance(value, str):
        raise TypeError(f"{name} muss str sein, nicht {type(value).__name__}")
    return value


def _check_optional_str(value: Any, name: str) -> str | None:
    """Wie `_check_str`, aber `None` ist erlaubt (Entscheidung 2)."""
    return None if value is None else _check_str(value, name)


def _check_bool(value: Any, name: str) -> bool:
    """`is_stattrak` ist ein Flag; eine 1 ist kein Flag, sondern ein Programmierfehler."""
    if not isinstance(value, bool):
        raise TypeError(f"{name} muss bool sein, nicht {type(value).__name__}")
    return value


def _check_asset_ids(value: Any, name: str) -> tuple[str, ...]:
    """`input_asset_ids[]` ist eine Folge von Asset-Ids als Text; ein einzelner str nicht."""
    if isinstance(value, str) or not isinstance(value, Sequence):
        raise TypeError(f"{name} muss eine Folge von str sein, nicht {type(value).__name__}")
    return tuple(_check_str(item, f"{name}-Eintrag") for item in value)


def _set(obj: Any, field: str, value: Any) -> None:
    """Normalisierten Wert in eine frozen Dataclass schreiben (nur aus `__post_init__`)."""
    object.__setattr__(obj, field, value)


# --- Datensaetze (1.2, 1.3) ---------------------------------------------------------------------

@dataclass(frozen=True)
class Purchase:
    """Eine Zeile aus `purchases` (1.2). Das Feld `float` heisst wie im Plan `float`."""

    id: int | None
    asset_id: str
    skin_id: str
    float: str
    price: int
    currency: str
    marketplace: str
    way: str
    bought_at: str
    purpose: str
    contract_id: int | None
    hold_until: str | None

    def __post_init__(self) -> None:
        _check_optional_int(self.id, "id")
        _check_str(self.asset_id, "asset_id")
        _check_str(self.skin_id, "skin_id")
        _check_str(self.float, "float")
        _check_money(self.price, "price")
        _check_str(self.currency, "currency")
        _check_str(self.marketplace, "marketplace")
        _check_str(self.way, "way")
        _check_str(self.bought_at, "bought_at")
        _check_str(self.purpose, "purpose")
        _check_optional_int(self.contract_id, "contract_id")
        _check_optional_str(self.hold_until, "hold_until")


@dataclass(frozen=True)
class Sale:
    """Eine Zeile aus `sales` (1.2); sie entsteht erst beim Verkauf, nichts ist nullable."""

    id: int | None
    asset_id: str
    buyer_price: int
    net: int
    currency: str
    marketplace: str
    sold_at: str
    listed_at: str
    purpose: str

    def __post_init__(self) -> None:
        _check_optional_int(self.id, "id")
        _check_str(self.asset_id, "asset_id")
        _check_money(self.buyer_price, "buyer_price")
        _check_money(self.net, "net")
        _check_str(self.currency, "currency")
        _check_str(self.marketplace, "marketplace")
        _check_str(self.sold_at, "sold_at")
        _check_str(self.listed_at, "listed_at")
        _check_str(self.purpose, "purpose")


@dataclass(frozen=True)
class Contract:
    """Eine Zeile aus `contracts` (1.2); Outcome und Erloes werden nachgetragen."""

    id: int | None
    executed_at: str
    n: int
    input_asset_ids: tuple[str, ...]
    is_stattrak: bool
    avg_norm_predicted: str
    outcome_asset_id: str | None
    outcome_skin_id: str | None
    out_float_predicted: str
    out_float_actual: str | None
    c_in: int
    churn_cost: int
    revenue: int | None
    roi_realised: str | None

    def __post_init__(self) -> None:
        _check_optional_int(self.id, "id")
        _check_str(self.executed_at, "executed_at")
        _check_int(self.n, "n")
        _set(self, "input_asset_ids", _check_asset_ids(self.input_asset_ids, "input_asset_ids"))
        _check_bool(self.is_stattrak, "is_stattrak")
        _check_str(self.avg_norm_predicted, "avg_norm_predicted")
        _check_optional_str(self.outcome_asset_id, "outcome_asset_id")
        _check_optional_str(self.outcome_skin_id, "outcome_skin_id")
        _check_str(self.out_float_predicted, "out_float_predicted")
        _check_optional_str(self.out_float_actual, "out_float_actual")
        _check_money(self.c_in, "c_in")
        _check_money(self.churn_cost, "churn_cost")
        _check_optional_money(self.revenue, "revenue")
        _check_optional_str(self.roi_realised, "roi_realised")


@dataclass(frozen=True)
class FxRate:
    """Eine Zeile aus `fx_rates` (1.2); `r` ist der Originaltext der Messung (3.1)."""

    id: int | None
    measured_at: str
    r: str
    method: str

    def __post_init__(self) -> None:
        _check_optional_int(self.id, "id")
        _check_str(self.measured_at, "measured_at")
        _check_str(self.r, "r")
        _check_str(self.method, "method")


@dataclass(frozen=True)
class Listing:
    """Eine Zeile aus `listings` (1.3); vor der Aufloesung ohne `float` und `paintseed`."""

    listing_id: str
    marketplace: str
    skin_id: str
    price: int
    inspect_link: str
    float: str | None
    paintseed: int | None
    resolved_at: str | None
    seen_at: str
    gone_at: str | None

    def __post_init__(self) -> None:
        _check_str(self.listing_id, "listing_id")
        _check_str(self.marketplace, "marketplace")
        _check_str(self.skin_id, "skin_id")
        _check_money(self.price, "price")
        _check_str(self.inspect_link, "inspect_link")
        _check_optional_str(self.float, "float")
        _check_optional_int(self.paintseed, "paintseed")
        _check_optional_str(self.resolved_at, "resolved_at")
        _check_str(self.seen_at, "seen_at")
        _check_optional_str(self.gone_at, "gone_at")


# --- Verbindung ---------------------------------------------------------------------------------

def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Datenbank oeffnen, Fremdschluessel einschalten und das Schema idempotent anlegen."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def _insert(conn: sqlite3.Connection, table: str, values: dict[str, Any]) -> int:
    """Parametrisiertes Insert; `id = None` laesst SQLite den Schluessel vergeben."""
    columns = ", ".join(f'"{name}"' for name in values)
    placeholders = ", ".join("?" for _ in values)
    cursor = conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", tuple(values.values())
    )
    conn.commit()
    return int(cursor.lastrowid)


def _fetch_one(conn: sqlite3.Connection, sql: str, args: tuple[Any, ...]) -> sqlite3.Row | None:
    """Eine Zeile oder `None`; unbekannter Schluessel ist kein Fehler."""
    return conn.execute(sql, args).fetchone()


# --- purchases ----------------------------------------------------------------------------------

def _purchase_values(purchase: Purchase) -> dict[str, Any]:
    return {
        "id": purchase.id,
        "asset_id": purchase.asset_id,
        "skin_id": purchase.skin_id,
        "float": purchase.float,
        "price": purchase.price,
        "currency": purchase.currency,
        "marketplace": purchase.marketplace,
        "way": purchase.way,
        "bought_at": purchase.bought_at,
        "purpose": purchase.purpose,
        "contract_id": purchase.contract_id,
        "hold_until": purchase.hold_until,
    }


def _row_to_purchase(row: sqlite3.Row) -> Purchase:
    return Purchase(
        id=row["id"],
        asset_id=row["asset_id"],
        skin_id=row["skin_id"],
        float=row["float"],
        price=row["price"],
        currency=row["currency"],
        marketplace=row["marketplace"],
        way=row["way"],
        bought_at=row["bought_at"],
        purpose=row["purpose"],
        contract_id=row["contract_id"],
        hold_until=row["hold_until"],
    )


def insert_purchase(conn: sqlite3.Connection, purchase: Purchase) -> int:
    """Kauf speichern und die vergebene Id zurueckgeben."""
    return _insert(conn, "purchases", _purchase_values(purchase))


def get_purchase(conn: sqlite3.Connection, purchase_id: int) -> Purchase | None:
    """Kauf zu einer Id oder `None`."""
    row = _fetch_one(conn, "SELECT * FROM purchases WHERE id = ?", (purchase_id,))
    return None if row is None else _row_to_purchase(row)


def list_purchases(conn: sqlite3.Connection) -> list[Purchase]:
    """Alle Kaeufe in Insert-Reihenfolge."""
    rows = conn.execute("SELECT * FROM purchases ORDER BY id").fetchall()
    return [_row_to_purchase(row) for row in rows]


# --- sales --------------------------------------------------------------------------------------

def _sale_values(sale: Sale) -> dict[str, Any]:
    return {
        "id": sale.id,
        "asset_id": sale.asset_id,
        "buyer_price": sale.buyer_price,
        "net": sale.net,
        "currency": sale.currency,
        "marketplace": sale.marketplace,
        "sold_at": sale.sold_at,
        "listed_at": sale.listed_at,
        "purpose": sale.purpose,
    }


def _row_to_sale(row: sqlite3.Row) -> Sale:
    return Sale(
        id=row["id"],
        asset_id=row["asset_id"],
        buyer_price=row["buyer_price"],
        net=row["net"],
        currency=row["currency"],
        marketplace=row["marketplace"],
        sold_at=row["sold_at"],
        listed_at=row["listed_at"],
        purpose=row["purpose"],
    )


def insert_sale(conn: sqlite3.Connection, sale: Sale) -> int:
    """Verkauf speichern und die vergebene Id zurueckgeben."""
    return _insert(conn, "sales", _sale_values(sale))


def get_sale(conn: sqlite3.Connection, sale_id: int) -> Sale | None:
    """Verkauf zu einer Id oder `None`."""
    row = _fetch_one(conn, "SELECT * FROM sales WHERE id = ?", (sale_id,))
    return None if row is None else _row_to_sale(row)


def list_sales(conn: sqlite3.Connection) -> list[Sale]:
    """Alle Verkaeufe in Insert-Reihenfolge."""
    rows = conn.execute("SELECT * FROM sales ORDER BY id").fetchall()
    return [_row_to_sale(row) for row in rows]


# --- contracts ----------------------------------------------------------------------------------

def _contract_values(contract: Contract) -> dict[str, Any]:
    return {
        "id": contract.id,
        "executed_at": contract.executed_at,
        "n": contract.n,
        "input_asset_ids": json.dumps(list(contract.input_asset_ids)),
        "is_stattrak": int(contract.is_stattrak),
        "avg_norm_predicted": contract.avg_norm_predicted,
        "outcome_asset_id": contract.outcome_asset_id,
        "outcome_skin_id": contract.outcome_skin_id,
        "out_float_predicted": contract.out_float_predicted,
        "out_float_actual": contract.out_float_actual,
        "c_in": contract.c_in,
        "churn_cost": contract.churn_cost,
        "revenue": contract.revenue,
        "roi_realised": contract.roi_realised,
    }


def _row_to_contract(row: sqlite3.Row) -> Contract:
    return Contract(
        id=row["id"],
        executed_at=row["executed_at"],
        n=row["n"],
        input_asset_ids=tuple(json.loads(row["input_asset_ids"])),
        is_stattrak=bool(row["is_stattrak"]),
        avg_norm_predicted=row["avg_norm_predicted"],
        outcome_asset_id=row["outcome_asset_id"],
        outcome_skin_id=row["outcome_skin_id"],
        out_float_predicted=row["out_float_predicted"],
        out_float_actual=row["out_float_actual"],
        c_in=row["c_in"],
        churn_cost=row["churn_cost"],
        revenue=row["revenue"],
        roi_realised=row["roi_realised"],
    )


def insert_contract(conn: sqlite3.Connection, contract: Contract) -> int:
    """Contract speichern und die vergebene Id zurueckgeben."""
    return _insert(conn, "contracts", _contract_values(contract))


def get_contract(conn: sqlite3.Connection, contract_id: int) -> Contract | None:
    """Contract zu einer Id oder `None`."""
    row = _fetch_one(conn, "SELECT * FROM contracts WHERE id = ?", (contract_id,))
    return None if row is None else _row_to_contract(row)


def list_contracts(conn: sqlite3.Connection) -> list[Contract]:
    """Alle Contracts in Insert-Reihenfolge."""
    rows = conn.execute("SELECT * FROM contracts ORDER BY id").fetchall()
    return [_row_to_contract(row) for row in rows]


# --- fx_rates -----------------------------------------------------------------------------------

def _fx_rate_values(fx_rate: FxRate) -> dict[str, Any]:
    return {
        "id": fx_rate.id,
        "measured_at": fx_rate.measured_at,
        "r": fx_rate.r,
        "method": fx_rate.method,
    }


def _row_to_fx_rate(row: sqlite3.Row) -> FxRate:
    return FxRate(
        id=row["id"],
        measured_at=row["measured_at"],
        r=row["r"],
        method=row["method"],
    )


def insert_fx_rate(conn: sqlite3.Connection, fx_rate: FxRate) -> int:
    """Wechselkursmessung speichern und die vergebene Id zurueckgeben."""
    return _insert(conn, "fx_rates", _fx_rate_values(fx_rate))


def get_fx_rate(conn: sqlite3.Connection, fx_rate_id: int) -> FxRate | None:
    """Messung zu einer Id oder `None`."""
    row = _fetch_one(conn, "SELECT * FROM fx_rates WHERE id = ?", (fx_rate_id,))
    return None if row is None else _row_to_fx_rate(row)


def list_fx_rates(conn: sqlite3.Connection) -> list[FxRate]:
    """Alle Messungen in Insert-Reihenfolge."""
    rows = conn.execute("SELECT * FROM fx_rates ORDER BY id").fetchall()
    return [_row_to_fx_rate(row) for row in rows]


# --- listings (1.3) -----------------------------------------------------------------------------

def _row_to_listing(row: sqlite3.Row) -> Listing:
    return Listing(
        listing_id=row["listing_id"],
        marketplace=row["marketplace"],
        skin_id=row["skin_id"],
        price=row["price"],
        inspect_link=row["inspect_link"],
        float=row["float"],
        paintseed=row["paintseed"],
        resolved_at=row["resolved_at"],
        seen_at=row["seen_at"],
        gone_at=row["gone_at"],
    )


def upsert_listing(conn: sqlite3.Connection, listing: Listing) -> None:
    """Listing anlegen oder aktualisieren; Schluessel ist `(marketplace, listing_id)`.

    Ein bekanntes Listing behaelt seine `rowid` und damit seinen Platz in `list_listings`
    (Entscheidung 5).
    """
    conn.execute(
        """
        INSERT INTO listings (
            listing_id, marketplace, skin_id, price, inspect_link,
            "float", paintseed, resolved_at, seen_at, gone_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(marketplace, listing_id) DO UPDATE SET
            skin_id = excluded.skin_id,
            price = excluded.price,
            inspect_link = excluded.inspect_link,
            "float" = excluded."float",
            paintseed = excluded.paintseed,
            resolved_at = excluded.resolved_at,
            seen_at = excluded.seen_at,
            gone_at = excluded.gone_at
        """,
        (
            listing.listing_id,
            listing.marketplace,
            listing.skin_id,
            listing.price,
            listing.inspect_link,
            listing.float,
            listing.paintseed,
            listing.resolved_at,
            listing.seen_at,
            listing.gone_at,
        ),
    )
    conn.commit()


def get_listing(conn: sqlite3.Connection, marketplace: str, listing_id: str) -> Listing | None:
    """Listing zu `(marketplace, listing_id)` oder `None`."""
    row = _fetch_one(
        conn,
        "SELECT * FROM listings WHERE marketplace = ? AND listing_id = ?",
        (marketplace, listing_id),
    )
    return None if row is None else _row_to_listing(row)


def list_listings(conn: sqlite3.Connection) -> list[Listing]:
    """Alle Listings in der Reihenfolge des ersten Sehens (Entscheidung 5)."""
    rows = conn.execute("SELECT * FROM listings ORDER BY rowid").fetchall()
    return [_row_to_listing(row) for row in rows]


def candidate_listings(conn: sqlite3.Connection) -> list[Listing]:
    """Input-Kandidaten aus 1.3: nur mit aufgeloestem `float` und noch vorhanden.

    "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2" (1.3); ein verschwundenes
    Listing ist nicht kaufbar und faellt pessimistisch ebenfalls heraus.
    """
    rows = conn.execute(
        'SELECT * FROM listings WHERE "float" IS NOT NULL AND gone_at IS NULL ORDER BY rowid'
    ).fetchall()
    return [_row_to_listing(row) for row in rows]


# --- roi_realised (1.2) -------------------------------------------------------------------------

def roi_realised_fraction(revenue: int, c_in: int, churn_cost: int) -> Fraction:
    """1.2: `roi_realised = revenue / (C_in + churn_cost) - 1`, exakt als Fraction.

    Ohne Einsatz gibt es keine Rendite: `c_in + churn_cost <= 0` ist ein ValueError, keine 0.
    """
    _check_money(revenue, "revenue")
    _check_int(c_in, "c_in")
    _check_int(churn_cost, "churn_cost")
    total = c_in + churn_cost
    if total <= 0:
        raise ValueError(f"C_in + churn_cost muss positiv sein, nicht {total}")
    return Fraction(revenue, total) - 1


def format_roi(value: Fraction) -> str:
    """Bruchtext fuer die Spalte `roi_realised` (Entscheidung 3), etwa "8/17" oder "0"."""
    if not isinstance(value, Fraction):
        raise TypeError(f"roi muss Fraction sein, nicht {type(value).__name__}")
    return str(value)


def parse_roi(text: str) -> Fraction:
    """Umkehrung von `format_roi`; nie ueber float."""
    _check_str(text, "roi")
    return Fraction(text)


# --- item_nameids (v7.1 #20) --------------------------------------------------------------------

def set_item_nameid(
    conn: sqlite3.Connection,
    market_hash_name: str,
    item_nameid: int,
    recorded_at: str,
    source: str,
) -> None:
    """`item_nameid` je Market-Hash-Name festhalten (Upsert); nie aus HTML, immer nachgetragen.

    `source` haelt fest, woher die Id stammt (v7.1 #20: "einmalig ermittelt/nachgetragen"),
    `recorded_at` ist ISO-8601-Text wie alle Zeitstempel hier.
    """
    _check_str(market_hash_name, "market_hash_name")
    _check_int(item_nameid, "item_nameid")
    if item_nameid <= 0:
        raise ValueError(f"item_nameid muss positiv sein, nicht {item_nameid}")
    _check_str(recorded_at, "recorded_at")
    _check_str(source, "source")
    conn.execute(
        """
        INSERT INTO item_nameids (market_hash_name, item_nameid, recorded_at, source)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(market_hash_name) DO UPDATE SET
            item_nameid = excluded.item_nameid,
            recorded_at = excluded.recorded_at,
            source = excluded.source
        """,
        (market_hash_name, item_nameid, recorded_at, source),
    )
    conn.commit()


def get_item_nameid(conn: sqlite3.Connection, market_hash_name: str) -> int | None:
    """Bekannte `item_nameid` oder `None` - ohne Id ist der Skin nicht abfragbar (v7.1 #20)."""
    _check_str(market_hash_name, "market_hash_name")
    row = _fetch_one(
        conn,
        "SELECT item_nameid FROM item_nameids WHERE market_hash_name = ?",
        (market_hash_name,),
    )
    return None if row is None else int(row["item_nameid"])


# --- market_groups und asset_properties (v7.1 #23) ----------------------------------------------

def set_market_group(
    conn: sqlite3.Connection,
    market_hash_name: str,
    group_id: str,
    bucket_id: str | None,
    recorded_at: str,
) -> None:
    """Gruppen-ID `G...` je Market-Hash-Name festhalten (Upsert, v7.1 #23).

    Nur die Gruppen-ID ist als `strItemName` einer Query-Action brauchbar; sie ist stabil und
    wird deshalb ohne TTL gehalten. `bucket_id` gilt je Wear-Stufe und ist nur Beleg, darf
    also fehlen (Entscheidung 9).
    """
    _check_str(market_hash_name, "market_hash_name")
    _check_str(group_id, "group_id")
    if not group_id:
        raise ValueError("group_id darf nicht leer sein")
    _check_optional_str(bucket_id, "bucket_id")
    _check_str(recorded_at, "recorded_at")
    conn.execute(
        """
        INSERT INTO market_groups (market_hash_name, group_id, bucket_id, recorded_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(market_hash_name) DO UPDATE SET
            group_id = excluded.group_id,
            bucket_id = excluded.bucket_id,
            recorded_at = excluded.recorded_at
        """,
        (market_hash_name, group_id, bucket_id, recorded_at),
    )
    conn.commit()


def get_market_group(
    conn: sqlite3.Connection, market_hash_name: str
) -> tuple[str, str | None] | None:
    """`(group_id, bucket_id)` oder `None` - ohne Eintrag wird keine Gruppe geraten (#23)."""
    _check_str(market_hash_name, "market_hash_name")
    row = _fetch_one(
        conn,
        "SELECT group_id, bucket_id FROM market_groups WHERE market_hash_name = ?",
        (market_hash_name,),
    )
    if row is None:
        return None
    bucket = row["bucket_id"]
    return (str(row["group_id"]), None if bucket is None else str(bucket))


def set_asset_property(
    conn: sqlite3.Connection, name: str, property_id: int, recorded_at: str
) -> None:
    """Property-Id des `AssetPropertySchema` je Schema-Name festhalten (Upsert, v7.1 #23).

    `name` ist der sprachunabhaengige Bezeichner (z. B. der Wear-Eintrag), `property_id` eine
    Steam-Id: `int` und positiv, nie ein Flag und nie 0 (Entscheidung 9).
    """
    _check_str(name, "name")
    _check_int(property_id, "property_id")
    if property_id <= 0:
        raise ValueError(f"property_id muss positiv sein, nicht {property_id}")
    _check_str(recorded_at, "recorded_at")
    conn.execute(
        """
        INSERT INTO asset_properties (name, property_id, recorded_at) VALUES (?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            property_id = excluded.property_id,
            recorded_at = excluded.recorded_at
        """,
        (name, property_id, recorded_at),
    )
    conn.commit()


def get_asset_property(conn: sqlite3.Connection, name: str) -> int | None:
    """Bekannte Property-Id oder `None`; ohne Id wird keine Id geraten (v7.1 #23)."""
    _check_str(name, "name")
    row = _fetch_one(
        conn, "SELECT property_id FROM asset_properties WHERE name = ?", (name,)
    )
    return None if row is None else int(row["property_id"])


# --- api_cache (v7.1 #21) -----------------------------------------------------------------------

def put_cached(
    conn: sqlite3.Connection, endpoint: str, key: str, fetched_at: str, body: str
) -> None:
    """Antworttext unveraendert ablegen (Upsert), Schluessel `(endpoint, key)`.

    Die TTL steht in `price_cache_ttl_min` und wird vom Client geprueft; diese Schicht
    speichert nur, wann der Text geholt wurde.
    """
    _check_str(endpoint, "endpoint")
    _check_str(key, "key")
    _check_str(fetched_at, "fetched_at")
    _check_str(body, "body")
    conn.execute(
        """
        INSERT INTO api_cache (endpoint, key, fetched_at, body) VALUES (?, ?, ?, ?)
        ON CONFLICT(endpoint, key) DO UPDATE SET
            fetched_at = excluded.fetched_at,
            body = excluded.body
        """,
        (endpoint, key, fetched_at, body),
    )
    conn.commit()


def get_cached(conn: sqlite3.Connection, endpoint: str, key: str) -> tuple[str, str] | None:
    """`(fetched_at, body)` oder `None`; ob der Eintrag frisch ist, entscheidet der Client."""
    _check_str(endpoint, "endpoint")
    _check_str(key, "key")
    row = _fetch_one(
        conn,
        "SELECT fetched_at, body FROM api_cache WHERE endpoint = ? AND key = ?",
        (endpoint, key),
    )
    return None if row is None else (str(row["fetched_at"]), str(row["body"]))


# --- last_scan (Schritt 14d4) -------------------------------------------------------------------

_LAST_SCAN_ROW_ID = 1
"""Der Schluessel der einen Zeile: "Letzter Scan" ist Einzahl (Entscheidung 10).

Dieselbe Zahl steht als `CHECK (id = 1)` im Schema - dort haelt die Datenbank die Regel auch
gegen einen Schreiber, der nicht durch `put_last_scan` geht.
"""


def put_last_scan(conn: sqlite3.Connection, version: str, body: str) -> None:
    """Den gespeicherten Scan ersetzen (genau eine Zeile) und festschreiben.

    Wie bei `api_cache` wird der Rumpf unveraendert abgelegt und hier nie geparst; sein Format
    gehoert `scanstore` (Entscheidung 10). Die Version steht als eigene Spalte daneben, damit
    ein fremdes Format erkannt wird, ohne den Rumpf zu lesen.
    """
    _check_str(version, "version")
    _check_str(body, "body")
    conn.execute(
        """
        INSERT INTO last_scan (id, version, body) VALUES (?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            version = excluded.version,
            body = excluded.body
        """,
        (_LAST_SCAN_ROW_ID, version, body),
    )
    conn.commit()


def get_last_scan(conn: sqlite3.Connection) -> tuple[str, str] | None:
    """`(version, body)` oder `None`, wenn noch kein Scan gespeichert ist.

    Ob die Version zu diesem Programm passt, entscheidet `scanstore`: diese Schicht kennt das
    Format nicht und darf es deshalb auch nicht beurteilen.
    """
    row = _fetch_one(
        conn, "SELECT version, body FROM last_scan WHERE id = ?", (_LAST_SCAN_ROW_ID,)
    )
    return None if row is None else (str(row["version"]), str(row["body"]))
