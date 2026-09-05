"""Schritt 8 - Gate-Test Trade-Log und Listings (PLAN.md 1.2, 1.3).

Plan-Wortlaut, der hier geprueft wird:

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

Gate aus docs/TASKS.md Zeile 8: "Roundtrip aller Tabellen".

Abgrenzung: Schritt 7 (`schema/`, PLAN.md 1.1) ist uebersprungen. `db.py` importiert nichts
aus `schema/`; `skin_id` ist hier ein reiner Textschluessel ohne Fremdschluessel auf statische
Daten. Das taegliche Backup aus Phase 6 gehoert nicht zu diesem Schritt.

params.yaml: `db.py` braucht keinen Zugriff auf params.yaml und hat deshalb kein `_params()`
(anders als fees/wear/rules/valuation). Die Aufzaehlungen `currency in {S,E}`,
`way in {A,B1,B2}` und die beiden `purpose`-Mengen sind Domaenenwerte aus PLAN.md 1.2 - sie
sind keine Stellschrauben, sondern Teil des Schemas, und stehen genau einmal im
`CREATE TABLE` von `db.py` (CHECK-Constraint). Zahlen in dieser Datei sind Testdaten oder
Beispiele aus dem Plan (3.2: `C_in = 1,90 S`, `churn_cost = 1,40 S`), keine App-Parameter.

Geld ist ueberall Cent als `int`; Floats sind der Originaltext der Quelle als `str`
(CLAUDE.md). Ein `float` an einer Geld- oder Float-Stelle ist ein `TypeError`, kein
stillschweigend gerundeter Wert. `r` (fx_rates) und `roi_realised` sind ebenfalls Text,
damit nie ein float in die Datenbank kommt.

Festgelegte oeffentliche API von `src/tradeup/db.py`:

    connect(path: str | Path = ":memory:") -> sqlite3.Connection
        Oeffnet die Datenbank, setzt `PRAGMA foreign_keys = ON` und
        `row_factory = sqlite3.Row` und legt das Schema idempotent an
        (`CREATE TABLE IF NOT EXISTS`). Mehrfaches `connect` auf dieselbe Datei ist erlaubt
        und veraendert vorhandene Daten nicht.

    @dataclass(frozen=True) Purchase(id, asset_id, skin_id, float, price, currency,
        marketplace, way, bought_at, purpose, contract_id, hold_until)
    @dataclass(frozen=True) Sale(id, asset_id, buyer_price, net, currency, marketplace,
        sold_at, listed_at, purpose)
    @dataclass(frozen=True) Contract(id, executed_at, n, input_asset_ids, is_stattrak,
        avg_norm_predicted, outcome_asset_id, outcome_skin_id, out_float_predicted,
        out_float_actual, c_in, churn_cost, revenue, roi_realised)
    @dataclass(frozen=True) FxRate(id, measured_at, r, method)
    @dataclass(frozen=True) Listing(listing_id, marketplace, skin_id, price, inspect_link,
        float, paintseed, resolved_at, seen_at, gone_at)

        Feldnamen wie in 1.2/1.3, nur in snake_case (`avgNorm_predicted` ->
        `avg_norm_predicted`, `outFloat_predicted` -> `out_float_predicted`,
        `outFloat_actual` -> `out_float_actual`, `C_in` -> `c_in`). Das Feld `float` heisst
        wie im Plan `float`; es verdeckt den Builtin nur als Attributname, nicht im Modul.
        Diese Tests konstruieren ausschliesslich mit Keyword-Argumenten, die Feldreihenfolge
        ist damit frei.

        `id` ist `int | None`: `None` -> SQLite vergibt die Id, `insert_*` gibt sie zurueck;
        ein gesetztes `id` wird unveraendert als Primaerschluessel gespeichert (Wiederherstellen
        aus einem Backup). `listings` hat im Plan kein `id`; Primaerschluessel ist
        `(marketplace, listing_id)`. `fx_rates` hat im Plan kein `id`; es bekommt eines als
        Autoincrement, damit `get_fx_rate` einen Schluessel hat (dokumentierte Ergaenzung).

        Zeitstempel (`bought_at`, `hold_until`, `sold_at`, `listed_at`, `executed_at`,
        `measured_at`, `resolved_at`, `seen_at`, `gone_at`) sind ISO-8601-Text (`str`, UTC).
        Kein `datetime` in der API: sonst muesste die Schicht eine Zeitzone raten.

        `Contract.input_asset_ids` ist `tuple[str, ...]` (in SQLite JSON-Text),
        `Contract.is_stattrak` ist `bool`, `Contract.n` und `Listing.paintseed` sind `int`.

    insert_purchase(conn, purchase) -> int          get_purchase(conn, id) -> Purchase | None
    insert_sale(conn, sale) -> int                  get_sale(conn, id) -> Sale | None
    insert_contract(conn, contract) -> int          get_contract(conn, id) -> Contract | None
    insert_fx_rate(conn, fx_rate) -> int            get_fx_rate(conn, id) -> FxRate | None
    list_purchases(conn) / list_sales(conn) / list_contracts(conn) / list_fx_rates(conn)
        -> list[...] in Insert-Reihenfolge (`ORDER BY id`), leere Tabelle -> `[]`.

    upsert_listing(conn, listing) -> None
        Einfuegen oder Aktualisieren ueber `(marketplace, listing_id)`.
    get_listing(conn, marketplace, listing_id) -> Listing | None
    list_listings(conn) -> list[Listing]            # Reihenfolge des ersten Sehens
    candidate_listings(conn) -> list[Listing]
        Nur Listings mit `float IS NOT NULL AND gone_at IS NULL` (1.3: "Kein Listing ohne
        float gilt als Input-Kandidat"; ein verschwundenes Listing ist nicht kaufbar).

    roi_realised_fraction(revenue: int, c_in: int, churn_cost: int) -> Fraction
        `Fraction(revenue, c_in + churn_cost) - 1` (1.2, exakt, nie float).
        `c_in + churn_cost <= 0` -> ValueError; Nicht-int -> TypeError.
    format_roi(value: Fraction) -> str              # `str(Fraction)`, z. B. "8/17", "0"
    parse_roi(text: str) -> Fraction                # Umkehrung, TypeError bei Nicht-str

Entscheidungen, die der Plan offen laesst (pessimistisch, CLAUDE.md):

1. Typfehler vs. Wertfehler: Typen werden im Python-Layer geprueft (`__post_init__` der
   Dataclass) und schlagen schon beim Konstruieren mit `TypeError` fehl - also vor jedem
   Insert. Ein `bool` gilt dabei nicht als `int` (Geld) und ein `int` nicht als `bool`
   (`is_stattrak`). Die Wertemengen aus 1.2 (currency/way/purpose) prueft die Datenbank per
   CHECK und meldet `sqlite3.IntegrityError`. So gibt es genau eine Stelle je Regel.
2. Nullable ist genau das, was der Plan markiert, plus die Felder, die zum Zeitpunkt des
   Schreibens nachweislich noch nicht existieren:
   - purchases: `contract_id` (1.2 markiert) und `hold_until` (kein Hold bekannt).
     `float` ist NICHT nullable: 1.3 markiert `float` ausdruecklich als nullable, 1.2 nicht -
     ein gekauftes Item ohne aufgeloesten Float wird nicht als Input verbucht (CLAUDE.md:
     fehlender Float -> `float_unknown`, nicht rechnen).
   - sales: nichts (eine Zeile entsteht erst beim Verkauf).
   - contracts: `outcome_asset_id`, `outcome_skin_id`, `out_float_actual` (Outcome erst nach
     Inspect bekannt), `revenue` und `roi_realised` (erst nach dem Verkauf). `executed_at`,
     `avg_norm_predicted`, `out_float_predicted`, `c_in`, `churn_cost` sind Pflicht: die
     Zeile entsteht bei der Ausfuehrung.
   - fx_rates: nichts.
   - listings: `float`, `paintseed`, `resolved_at` (1.3: vor der Aufloesung leer) und
     `gone_at` (Listing noch da).
3. `roi_realised` wird als Bruchtext `"p/q"` gespeichert (`format_roi`), nicht als REAL: 1.2
   verlangt Exaktheit ueber Cent-Betraege, und ein float waere gerundet.
4. `input_asset_ids[]` wird als JSON-Text gespeichert (SQLite kennt keine Listen); die
   Reihenfolge bleibt die des Contracts.
5. `list_listings` liefert die Reihenfolge des ersten Sehens (`rowid`); ein `upsert_listing`
   auf ein bekanntes Listing aendert die Position nicht.
6. `n == len(input_asset_ids)` wird NICHT erzwungen - 1.2 sagt dazu nichts, und der Plan
   fuehrt `n` als eigenes Feld. Offene Frage im Bericht.
7. Negative Betraege sind ein ValueError (Python-Layer) und per CHECK >= 0 im Schema verboten.
"""
import dataclasses
import datetime
import inspect
import json
import sqlite3
from fractions import Fraction

import pytest

from tradeup import db

# --- Testdaten (vollstaendig befuellte Datensaetze) --------------------------------------------

FLOAT_TEXT = "0.069999009370803833"      # 2.2: AK-47 Safari Mesh, Originaltext, 18 Stellen
OUT_FLOAT_TEXT = "0.1425366789922118"

_PURCHASE = {
    "id": None,
    "asset_id": "38495710275",
    "skin_id": "ak47_safari_mesh",
    "float": FLOAT_TEXT,
    "price": 19,
    "currency": "S",
    "marketplace": "steam",
    "way": "B1",
    "bought_at": "2026-09-05T12:00:00Z",
    "purpose": "input",
    "contract_id": None,
    "hold_until": "2026-09-12T12:00:00Z",
}

_SALE = {
    "id": None,
    "asset_id": "38495710999",
    "buyer_price": 330,
    "net": 287,
    "currency": "S",
    "marketplace": "steam",
    "sold_at": "2026-09-20T09:15:00Z",
    "listed_at": "2026-09-16T09:15:00Z",
    "purpose": "output",
}

_CONTRACT = {
    "id": None,
    "executed_at": "2026-09-12T13:00:00Z",
    "n": 10,
    "input_asset_ids": tuple(f"3849571{i:04d}" for i in range(10)),
    "is_stattrak": False,
    "avg_norm_predicted": "0.013533",
    "outcome_asset_id": "38495710999",
    "outcome_skin_id": "ak47_redline",
    "out_float_predicted": OUT_FLOAT_TEXT,
    "out_float_actual": OUT_FLOAT_TEXT,
    "c_in": 1900,
    "churn_cost": 140,
    "revenue": 3000,
    "roi_realised": "8/17",
}

_FX_RATE = {
    "id": None,
    "measured_at": "2026-09-01T00:00:00Z",
    "r": "0.70",
    "method": "median_20_reference_items",
}

_LISTING = {
    "listing_id": "L-4711",
    "marketplace": "steam",
    "skin_id": "ak47_safari_mesh",
    "price": 19,
    "inspect_link": "steam://rungame/730/76561202255233023/+csgo_econ_action_preview%20S1A2D3",
    "float": FLOAT_TEXT,
    "paintseed": 387,
    "resolved_at": "2026-09-05T11:59:00Z",
    "seen_at": "2026-09-05T11:58:00Z",
    "gone_at": None,
}


def _purchase(**over):
    return db.Purchase(**{**_PURCHASE, **over})


def _sale(**over):
    return db.Sale(**{**_SALE, **over})


def _contract(**over):
    return db.Contract(**{**_CONTRACT, **over})


def _fx_rate(**over):
    return db.FxRate(**{**_FX_RATE, **over})


def _listing(**over):
    return db.Listing(**{**_LISTING, **over})


@pytest.fixture()
def conn():
    """In-Memory-Datenbank; kein Test schreibt ausserhalb von tmp_path eine Datei."""
    c = db.connect(":memory:")
    yield c
    c.close()


# --- Schema und Verbindung ---------------------------------------------------------------------

def test_step08_connect_creates_all_five_tables(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    names = {row[0] for row in rows}
    assert {"purchases", "sales", "contracts", "fx_rates", "listings"} <= names


def test_step08_connect_enables_foreign_keys_and_row_factory(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.row_factory is sqlite3.Row


def test_step08_connect_is_idempotent_on_existing_file(tmp_path):
    """Zweites `connect` auf dieselbe Datei legt das Schema nicht erneut an und wirft nicht."""
    path = tmp_path / "log.sqlite"
    first = db.connect(path)
    first.close()
    second = db.connect(path)
    tables = second.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    second.close()
    assert {"purchases", "sales", "contracts", "fx_rates", "listings"} <= {r[0] for r in tables}


def test_step08_db_imports_neither_params_nor_schema():
    """Schritt 7 ist uebersprungen; db.py braucht kein params.yaml (siehe Docstring)."""
    imports = [
        line.strip()
        for line in inspect.getsource(db).splitlines()
        if line.strip().startswith(("import ", "from "))
    ]
    assert not [line for line in imports if "schema" in line]
    assert not [line for line in imports if "params" in line]
    assert not hasattr(db, "_params")


# --- GATE: Roundtrip aller fuenf Tabellen -------------------------------------------------------

def test_step08_gate_roundtrip_purchase(conn):
    purchase = _purchase(id=1)
    assert db.insert_purchase(conn, purchase) == 1
    assert db.get_purchase(conn, 1) == purchase


def test_step08_gate_roundtrip_sale(conn):
    sale = _sale(id=1)
    assert db.insert_sale(conn, sale) == 1
    assert db.get_sale(conn, 1) == sale


def test_step08_gate_roundtrip_contract(conn):
    contract = _contract(id=1)
    assert db.insert_contract(conn, contract) == 1
    assert db.get_contract(conn, 1) == contract


def test_step08_gate_roundtrip_fx_rate(conn):
    fx = _fx_rate(id=1)
    assert db.insert_fx_rate(conn, fx) == 1
    assert db.get_fx_rate(conn, 1) == fx


def test_step08_gate_roundtrip_listing(conn):
    listing = _listing()
    db.upsert_listing(conn, listing)
    assert db.get_listing(conn, listing.marketplace, listing.listing_id) == listing


def test_step08_insert_without_id_returns_the_new_id(conn):
    first = db.insert_purchase(conn, _purchase())
    second = db.insert_purchase(conn, _purchase(asset_id="38495710276"))
    assert isinstance(first, int) and isinstance(second, int) and first != second
    assert db.get_purchase(conn, first) == dataclasses.replace(_purchase(), id=first)


def test_step08_get_returns_none_for_unknown_key(conn):
    assert db.get_purchase(conn, 999) is None
    assert db.get_sale(conn, 999) is None
    assert db.get_contract(conn, 999) is None
    assert db.get_fx_rate(conn, 999) is None
    assert db.get_listing(conn, "steam", "gibt-es-nicht") is None


# --- Typen nach dem Lesen -----------------------------------------------------------------------

def test_step08_money_is_int_after_read(conn):
    """1.2: "Betraege in Cent als Integer" - kein float, kein str."""
    db.insert_purchase(conn, _purchase(id=1))
    db.insert_sale(conn, _sale(id=1))
    db.insert_contract(conn, _contract(id=1))
    db.upsert_listing(conn, _listing())
    values = [
        db.get_purchase(conn, 1).price,
        db.get_sale(conn, 1).buyer_price,
        db.get_sale(conn, 1).net,
        db.get_contract(conn, 1).c_in,
        db.get_contract(conn, 1).churn_cost,
        db.get_contract(conn, 1).revenue,
        db.get_listing(conn, "steam", "L-4711").price,
    ]
    assert all(type(value) is int for value in values)


def test_step08_float_text_survives_roundtrip_unchanged(conn):
    """1.3: "float als Text der Originalquelle" - kein Runden, kein Kuerzen."""
    db.insert_purchase(conn, _purchase(id=1))
    db.insert_contract(conn, _contract(id=1))
    db.upsert_listing(conn, _listing())
    read_purchase = db.get_purchase(conn, 1)
    read_contract = db.get_contract(conn, 1)
    read_listing = db.get_listing(conn, "steam", "L-4711")
    for value in (read_purchase.float, read_listing.float):
        assert type(value) is str
        assert value == FLOAT_TEXT
    assert read_contract.avg_norm_predicted == _CONTRACT["avg_norm_predicted"]
    assert read_contract.out_float_predicted == OUT_FLOAT_TEXT
    assert read_contract.out_float_actual == OUT_FLOAT_TEXT


def test_step08_float_columns_are_text_in_sqlite(conn):
    db.insert_purchase(conn, _purchase(id=1))
    db.upsert_listing(conn, _listing())
    assert conn.execute('SELECT typeof("float") FROM purchases').fetchone()[0] == "text"
    assert conn.execute('SELECT typeof("float") FROM listings').fetchone()[0] == "text"


def test_step08_money_columns_are_integer_in_sqlite(conn):
    db.insert_purchase(conn, _purchase(id=1))
    db.insert_contract(conn, _contract(id=1))
    assert conn.execute("SELECT typeof(price) FROM purchases").fetchone()[0] == "integer"
    row = conn.execute("SELECT typeof(c_in), typeof(revenue) FROM contracts").fetchone()
    assert tuple(row) == ("integer", "integer")


def test_step08_fx_rate_r_stays_text(conn):
    """`r` ist der Originaltext der Messung (3.1), kein float."""
    db.insert_fx_rate(conn, _fx_rate(id=1))
    assert type(db.get_fx_rate(conn, 1).r) is str
    assert db.get_fx_rate(conn, 1).r == "0.70"
    assert conn.execute("SELECT typeof(r) FROM fx_rates").fetchone()[0] == "text"


def test_step08_contract_input_asset_ids_keep_order_and_type(conn):
    db.insert_contract(conn, _contract(id=1))
    read = db.get_contract(conn, 1)
    assert type(read.input_asset_ids) is tuple
    assert read.input_asset_ids == _CONTRACT["input_asset_ids"]
    raw = conn.execute("SELECT input_asset_ids FROM contracts WHERE id = 1").fetchone()[0]
    assert json.loads(raw) == list(_CONTRACT["input_asset_ids"])


def test_step08_contract_is_stattrak_is_bool_after_read(conn):
    db.insert_contract(conn, _contract(id=1, is_stattrak=True))
    db.insert_contract(conn, _contract(id=2, is_stattrak=False))
    assert db.get_contract(conn, 1).is_stattrak is True
    assert db.get_contract(conn, 2).is_stattrak is False


def test_step08_contract_roi_realised_is_fraction_text(conn):
    db.insert_contract(conn, _contract(id=1))
    read = db.get_contract(conn, 1)
    assert type(read.roi_realised) is str
    assert read.roi_realised == "8/17"
    assert db.parse_roi(read.roi_realised) == Fraction(8, 17)


def test_step08_listing_paintseed_is_int_after_read(conn):
    db.upsert_listing(conn, _listing())
    assert type(db.get_listing(conn, "steam", "L-4711").paintseed) is int


# --- Nullable-Felder ----------------------------------------------------------------------------

def test_step08_purchase_nullable_fields_roundtrip_as_none(conn):
    """1.2: `contract_id (nullable)`; `hold_until` fehlt, solange kein Hold bekannt ist."""
    purchase = _purchase(id=1, contract_id=None, hold_until=None, purpose="p_test")
    db.insert_purchase(conn, purchase)
    read = db.get_purchase(conn, 1)
    assert read == purchase
    assert read.contract_id is None and read.hold_until is None


def test_step08_contract_nullable_fields_roundtrip_as_none(conn):
    """Ausgefuehrt, Outcome noch nicht aufgeloest und noch nicht verkauft."""
    contract = _contract(
        id=1,
        outcome_asset_id=None,
        outcome_skin_id=None,
        out_float_actual=None,
        revenue=None,
        roi_realised=None,
    )
    db.insert_contract(conn, contract)
    read = db.get_contract(conn, 1)
    assert read == contract
    assert read.revenue is None and read.roi_realised is None
    assert read.outcome_asset_id is None and read.out_float_actual is None


def test_step08_listing_nullable_fields_roundtrip_as_none(conn):
    """1.3: `float (Text, nullable)` - Listing vor der Aufloesung."""
    listing = _listing(float=None, paintseed=None, resolved_at=None, gone_at=None)
    db.upsert_listing(conn, listing)
    read = db.get_listing(conn, "steam", "L-4711")
    assert read == listing
    assert read.float is None and read.paintseed is None
    assert read.resolved_at is None and read.gone_at is None


def test_step08_purchase_float_is_mandatory():
    """1.2 markiert nur `contract_id` als nullable; ein Input ohne Float wird nicht verbucht."""
    with pytest.raises(TypeError):
        _purchase(float=None)


def test_step08_contract_predictions_are_mandatory():
    with pytest.raises(TypeError):
        _contract(avg_norm_predicted=None)
    with pytest.raises(TypeError):
        _contract(out_float_predicted=None)


# --- list_* -------------------------------------------------------------------------------------

def test_step08_list_functions_return_empty_list_on_empty_db(conn):
    assert db.list_purchases(conn) == []
    assert db.list_sales(conn) == []
    assert db.list_contracts(conn) == []
    assert db.list_fx_rates(conn) == []
    assert db.list_listings(conn) == []
    assert db.candidate_listings(conn) == []


def test_step08_list_purchases_in_insert_order(conn):
    ids = [db.insert_purchase(conn, _purchase(asset_id=f"A{i}")) for i in range(3)]
    listed = db.list_purchases(conn)
    assert [p.id for p in listed] == ids
    assert [p.asset_id for p in listed] == ["A0", "A1", "A2"]


def test_step08_list_sales_contracts_fx_rates_in_insert_order(conn):
    sale_ids = [db.insert_sale(conn, _sale(asset_id=f"A{i}")) for i in range(3)]
    contract_ids = [db.insert_contract(conn, _contract()) for _ in range(2)]
    fx_ids = [db.insert_fx_rate(conn, _fx_rate(r=text)) for text in ("0.70", "0.72")]
    assert [s.id for s in db.list_sales(conn)] == sale_ids
    assert [c.id for c in db.list_contracts(conn)] == contract_ids
    assert [f.id for f in db.list_fx_rates(conn)] == fx_ids
    assert [f.r for f in db.list_fx_rates(conn)] == ["0.70", "0.72"]


def test_step08_list_listings_in_first_seen_order(conn):
    for i in range(3):
        db.upsert_listing(conn, _listing(listing_id=f"L{i}"))
    db.upsert_listing(conn, _listing(listing_id="L0", price=17))
    assert [line.listing_id for line in db.list_listings(conn)] == ["L0", "L1", "L2"]
    assert db.list_listings(conn)[0].price == 17


# --- Wertemengen aus 1.2 (CHECK -> sqlite3.IntegrityError) --------------------------------------

@pytest.mark.parametrize("currency", ["S", "E"])
def test_step08_purchase_accepts_plan_currencies(conn, currency):
    assert db.insert_purchase(conn, _purchase(currency=currency)) > 0


@pytest.mark.parametrize("way", ["A", "B1", "B2"])
def test_step08_purchase_accepts_plan_ways(conn, way):
    assert db.insert_purchase(conn, _purchase(way=way)) > 0


@pytest.mark.parametrize("purpose", ["input", "reject", "p_test"])
def test_step08_purchase_accepts_plan_purposes(conn, purpose):
    assert db.insert_purchase(conn, _purchase(purpose=purpose)) > 0


@pytest.mark.parametrize("purpose", ["output", "reject"])
def test_step08_sale_accepts_plan_purposes(conn, purpose):
    assert db.insert_sale(conn, _sale(purpose=purpose)) > 0


def test_step08_purchase_rejects_unknown_currency(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_purchase(conn, _purchase(currency="X"))


def test_step08_purchase_rejects_unknown_way(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_purchase(conn, _purchase(way="C"))


def test_step08_purchase_rejects_unknown_purpose(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_purchase(conn, _purchase(purpose="foo"))


def test_step08_sale_rejects_unknown_currency(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_sale(conn, _sale(currency="X"))


def test_step08_sale_rejects_unknown_purpose(conn):
    """`sales.purpose in {output, reject}` - `input` ist kein Verkaufszweck."""
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_sale(conn, _sale(purpose="input"))


def test_step08_sale_rejects_purchase_only_purpose(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_sale(conn, _sale(purpose="p_test"))


# --- Typfehler vor dem Insert (TypeError) -------------------------------------------------------

@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (_purchase, "price"),
        (_sale, "buyer_price"),
        (_sale, "net"),
        (_contract, "c_in"),
        (_contract, "churn_cost"),
        (_contract, "revenue"),
        (_listing, "price"),
    ],
)
def test_step08_money_as_float_raises_typeerror(factory, field):
    """CLAUDE.md: "Betraege sind Cent als int. Niemals float fuer Geld"."""
    with pytest.raises(TypeError):
        factory(**{field: 1.5})


@pytest.mark.parametrize(
    ("factory", "field"),
    [(_purchase, "price"), (_sale, "net"), (_contract, "c_in"), (_listing, "price")],
)
def test_step08_money_as_str_raises_typeerror(factory, field):
    with pytest.raises(TypeError):
        factory(**{field: "19"})


def test_step08_money_as_bool_raises_typeerror():
    """`True` ist in Python ein int; als Geldbetrag ist es ein Programmierfehler."""
    with pytest.raises(TypeError):
        _purchase(price=True)


@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (_purchase, "float"),
        (_listing, "float"),
        (_contract, "avg_norm_predicted"),
        (_contract, "out_float_predicted"),
        (_contract, "out_float_actual"),
    ],
)
def test_step08_float_as_python_float_raises_typeerror(factory, field):
    """CLAUDE.md: Floats werden als str gespeichert, Originaltext der Quelle."""
    with pytest.raises(TypeError):
        factory(**{field: 0.07})


def test_step08_fx_rate_r_as_float_raises_typeerror():
    with pytest.raises(TypeError):
        _fx_rate(r=0.70)


def test_step08_roi_realised_as_float_raises_typeerror():
    with pytest.raises(TypeError):
        _contract(roi_realised=0.47)


def test_step08_roi_realised_as_fraction_raises_typeerror():
    """Gespeichert wird der Bruchtext aus `format_roi`, nicht das Fraction-Objekt."""
    with pytest.raises(TypeError):
        _contract(roi_realised=Fraction(8, 17))


def test_step08_contract_input_asset_ids_must_be_strings():
    with pytest.raises(TypeError):
        _contract(input_asset_ids=(1, 2, 3))
    with pytest.raises(TypeError):
        _contract(input_asset_ids="38495710000")


def test_step08_contract_is_stattrak_must_be_bool():
    with pytest.raises(TypeError):
        _contract(is_stattrak=1)


def test_step08_contract_n_must_be_int():
    with pytest.raises(TypeError):
        _contract(n="10")


def test_step08_listing_paintseed_must_be_int():
    with pytest.raises(TypeError):
        _listing(paintseed="387")


@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (_purchase, "bought_at"),
        (_purchase, "hold_until"),
        (_sale, "sold_at"),
        (_contract, "executed_at"),
        (_fx_rate, "measured_at"),
        (_listing, "seen_at"),
    ],
)
def test_step08_timestamps_must_be_iso_text(factory, field):
    """Kein datetime in der API: sonst muesste die Schicht eine Zeitzone raten."""
    with pytest.raises(TypeError):
        factory(**{field: datetime.datetime(2026, 9, 5, 12, 0, 0, tzinfo=datetime.UTC)})


def test_step08_dataclasses_are_frozen():
    purchase = _purchase()
    with pytest.raises(dataclasses.FrozenInstanceError):
        purchase.price = 20


@pytest.mark.parametrize(
    ("factory", "field"),
    [
        (_purchase, "price"),
        (_sale, "buyer_price"),
        (_sale, "net"),
        (_contract, "c_in"),
        (_contract, "churn_cost"),
        (_contract, "revenue"),
    ],
)
def test_step08_negative_money_raises_valueerror(factory, field):
    """Ein negativer Cent-Betrag ist kein Datensatz, sondern ein Fehler (Entscheidung 7)."""
    with pytest.raises(ValueError):
        factory(**{field: -1})


# --- Fremdschluessel purchases.contract_id -> contracts.id --------------------------------------

def test_step08_purchase_with_unknown_contract_id_raises_integrity_error(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_purchase(conn, _purchase(contract_id=999))


def test_step08_purchase_with_existing_contract_id_is_stored(conn):
    contract_id = db.insert_contract(conn, _contract())
    purchase_id = db.insert_purchase(conn, _purchase(contract_id=contract_id))
    assert db.get_purchase(conn, purchase_id).contract_id == contract_id


# --- Listings: upsert und Kandidaten (1.3) ------------------------------------------------------

def test_step08_upsert_listing_updates_existing_row(conn):
    """Zweimal dasselbe (marketplace, listing_id): genau eine Zeile mit den neuen Werten."""
    db.upsert_listing(conn, _listing(float=None, resolved_at=None))
    db.upsert_listing(
        conn,
        _listing(
            float=FLOAT_TEXT,
            resolved_at="2026-09-05T12:30:00Z",
            gone_at="2026-09-05T13:00:00Z",
        ),
    )
    assert conn.execute("SELECT count(*) FROM listings").fetchone()[0] == 1
    read = db.get_listing(conn, "steam", "L-4711")
    assert read.float == FLOAT_TEXT
    assert read.resolved_at == "2026-09-05T12:30:00Z"
    assert read.gone_at == "2026-09-05T13:00:00Z"


def test_step08_upsert_listing_keeps_marketplaces_apart(conn):
    db.upsert_listing(conn, _listing(marketplace="steam", price=19))
    db.upsert_listing(conn, _listing(marketplace="csfloat", price=17))
    assert conn.execute("SELECT count(*) FROM listings").fetchone()[0] == 2
    assert db.get_listing(conn, "steam", "L-4711").price == 19
    assert db.get_listing(conn, "csfloat", "L-4711").price == 17


def test_step08_candidate_listings_excludes_listings_without_float(conn):
    """1.3: "Kein Listing ohne float gilt als Input-Kandidat fuer B1/B2"."""
    db.upsert_listing(conn, _listing(listing_id="mit-float"))
    db.upsert_listing(conn, _listing(listing_id="ohne-float", float=None, resolved_at=None))
    assert [line.listing_id for line in db.candidate_listings(conn)] == ["mit-float"]


def test_step08_candidate_listings_excludes_gone_listings(conn):
    """Ein verschwundenes Listing ist nicht kaufbar (5.1, pessimistisch)."""
    db.upsert_listing(conn, _listing(listing_id="da"))
    db.upsert_listing(conn, _listing(listing_id="weg", gone_at="2026-09-05T13:00:00Z"))
    assert [line.listing_id for line in db.candidate_listings(conn)] == ["da"]


def test_step08_candidate_listings_returns_full_listings(conn):
    listing = _listing()
    db.upsert_listing(conn, listing)
    assert db.candidate_listings(conn) == [listing]


# --- Persistenz ---------------------------------------------------------------------------------

def test_step08_data_survives_reconnect(tmp_path):
    path = tmp_path / "log.sqlite"
    first = db.connect(path)
    purchase_id = db.insert_purchase(first, _purchase())
    listing = _listing()
    db.upsert_listing(first, listing)
    first.close()

    second = db.connect(path)
    read = db.get_purchase(second, purchase_id)
    read_listing = db.get_listing(second, listing.marketplace, listing.listing_id)
    second.close()

    assert read == dataclasses.replace(_purchase(), id=purchase_id)
    assert read.float == FLOAT_TEXT
    assert type(read.price) is int
    assert read_listing == listing


# --- roi_realised (1.2) -------------------------------------------------------------------------

def test_step08_roi_realised_fraction_matches_plan_formula():
    """1.2: `roi_realised = revenue / (C_in + churn_cost) - 1`, exakt als Fraction."""
    value = db.roi_realised_fraction(revenue=3000, c_in=1900, churn_cost=140)
    assert value == Fraction(3000, 2040) - 1
    assert value == Fraction(8, 17)
    assert type(value) is Fraction


def test_step08_roi_realised_fraction_break_even_with_example_from_3_2():
    """3.2, Weg A: `churn_cost = 1,40 S` auf `C_in = 1,90 S`; Erloes 3,30 S -> ROI 0."""
    assert db.roi_realised_fraction(revenue=330, c_in=190, churn_cost=140) == Fraction(0)


def test_step08_roi_realised_fraction_total_loss_is_minus_one():
    assert db.roi_realised_fraction(revenue=0, c_in=190, churn_cost=140) == Fraction(-1)


def test_step08_roi_realised_fraction_rejects_zero_denominator():
    with pytest.raises(ValueError):
        db.roi_realised_fraction(revenue=330, c_in=0, churn_cost=0)


def test_step08_roi_realised_fraction_rejects_negative_denominator():
    with pytest.raises(ValueError):
        db.roi_realised_fraction(revenue=330, c_in=-190, churn_cost=140)


@pytest.mark.parametrize("kwargs", [
    {"revenue": 330.0, "c_in": 190, "churn_cost": 140},
    {"revenue": 330, "c_in": 190.0, "churn_cost": 140},
    {"revenue": 330, "c_in": 190, "churn_cost": 1.4},
])
def test_step08_roi_realised_fraction_rejects_float_money(kwargs):
    with pytest.raises(TypeError):
        db.roi_realised_fraction(**kwargs)


@pytest.mark.parametrize("value", [Fraction(8, 17), Fraction(0), Fraction(-7, 50), Fraction(1)])
def test_step08_format_and_parse_roi_roundtrip(value):
    text = db.format_roi(value)
    assert type(text) is str
    assert db.parse_roi(text) == value


def test_step08_format_roi_is_exact_text_not_float():
    assert db.format_roi(Fraction(8, 17)) == "8/17"
    assert db.format_roi(Fraction(0)) == "0"
    assert db.format_roi(Fraction(1, 3)) == "1/3"


def test_step08_format_roi_rejects_float():
    with pytest.raises(TypeError):
        db.format_roi(0.47)


def test_step08_parse_roi_rejects_non_text():
    with pytest.raises(TypeError):
        db.parse_roi(0.47)


def test_step08_roi_realised_written_to_contract_is_readable_as_fraction(conn):
    """Zusammenspiel: rechnen -> formatieren -> speichern -> lesen -> parsen, ohne float."""
    roi = db.roi_realised_fraction(revenue=3000, c_in=1900, churn_cost=140)
    contract_id = db.insert_contract(
        conn, _contract(revenue=3000, roi_realised=db.format_roi(roi))
    )
    assert db.parse_roi(db.get_contract(conn, contract_id).roi_realised) == roi
