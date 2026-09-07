"""Schritt 13b - CLI: Nutzerfluss Schritt 1 (Eingaben) und Schritt 5 (Anzeige).

Spezifikation: docs/PLAN.md "Nutzerfluss" (Schritte 1 und 5), 0.1 (`max_repeats`), 3.4
("Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"), 3.5
(Markierung geteilter Listings), Anhang C (Bankroll-Warnung), Aenderungsprotokoll v7.1
#20 (`item_nameid` nur aus der DB) und #23 (Query-Actions).

Der Plan-Wortlaut, der hier geprueft wird
=========================================

Nutzerfluss Schritt 1:

    1. Eingabe:   C_max   Hoechstpreis je Contract (S, Gesamtkosten inkl. Churn)
                  HR_min  Mindest-Gewinnchance, Default 0.50
                  optional: Ziel-Wear, Rarity-Stufe, nur 10er / nur 5er, StatTrak ja/nein,
                            Bankroll (nur fuer Warnung, siehe Anhang C)

Nutzerfluss Schritt 5 (die Anzeigeliste ist die Spezifikation der Ausgabe):

    5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
                  - die n konkreten Inputs: Skin, exakter Float, norm_i, Preis,
                    Listing-Link, Weg
                  - Status: exakt (alle Floats bekannt) oder geplant (Float-Budget je
                    offenem Slot)
                  - Outcome-Tabelle: Skin, exakter outFloat_o, Wear, P(o), sell(o),
                    Gewinn/Verlust
                  - C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung,
                    max_repeats, Alter der Preisdaten
                  - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
                    Kandidaten steckt (siehe 3.5)

0.1: "`max_repeats = min(Beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)` mit
`repeat_divisor` Default 3. Obergrenze, keine Zusage; wird angezeigt."

Anhang C: "Warnung in der App: `C_max > position_size x Bankroll` -> Hinweis, keine Sperre."

Entscheidungen des Teamleiters (verbindlich fuer Schritt 13b)
============================================================

1.  params.yaml bekommt genau einen neuen Eintrag, `position_size: 0.025` (Anhang C,
    "Positionsgroesse je Contract <= 2,5 % der Bankroll"). Er steuert nur die Warnung, nie
    die Suche. Freigegeben vom Teamleiter, deshalb hier schon vorausgesetzt.
2.  API: `main(argv, *, out, err, now=None, deps=None) -> int`. Exit 0 = Treffer bzw.
    Befehl ok, 1 = keine Treffer, 2 = Nutzerfehler, 3 = Datenfehler
    (`pipeline.UniverseTooLarge`, `schema.SchemaError`).
    `@dataclass Deps(schema_path, db_path, transport, query_transport)`; alle vier Felder
    haben den Default `None`: `None` heisst "aus den Argumenten" (Pfade) bzw. "echter
    Transport aus `steam_client.urllib_transport()` / `urllib_query_transport()`" (Netz).
    Der echte Lauf wird nicht getestet - nur, dass die CLI ihn ueber genau diese beiden
    Fabriken baut und in Tests kein Socket aufgeht (conftest sperrt Sockets).
3.  Unterbefehle: `scan`, `nameid add <market_hash_name> <id>`, `nameid list`.
4.  `scan`-Argumente, jede Vorbelegung aus params.yaml (keine Zahl im Code): `--c-max`
    (Cent, Default `c_max_default`), `--hitrate-min` (Text: Bruch "1/2" oder Dezimal
    "0.5", Default `hitrate_min_default`), `--collection` (mehrfach, mindestens eine),
    `--wear` (mehrfach, Default `target_wears`), `--gold/--no-gold` (Default AUS - A1
    laesst den 5er-Pfad nur im Paper-Trading zu; das weicht bewusst vom Default
    `include_gold=True` von `search.SearchRequest` ab), `--bankroll` (Cent, optional),
    `--db` (Default `:memory:`), `--schema` (Pflicht), `--json`.
5.  Textausgabe je Kandidat: Kopf (Collection, Ziel-Wear, Ziel-Outcome, Weg, Status,
    Contract, bei Gold zusaetzlich "nur Paper-Trading (A1)"), Inputs (Skin-Id, Float als
    Originaltext oder "-", `norm` bzw. Float-Budget je Slot, Preis, Listing-Id),
    Outcome-Tabelle (Skin, outFloat oder "float_unknown", Wear oder "-", P(o) als Bruch,
    sell, effektiver Erloes, Gewinn/Verlust gegen `C_total`), Kennzahlen (C_in,
    churn_cost, C_total, EV in Cent und als Bruch, ROI als Bruch und Prozent, HitRate als
    Bruch und Prozent, T_beschaffung, `max_repeats`, Alter der Preisdaten) und die
    Markierung geteilter Listings (3.5).
6.  `max_repeats` (0.1) = `min(verwertbare Listings der Input-Skins / n,
    V_30d(Ziel-Outcome) / repeat_divisor)` als `Fraction`; fehlt eines von beiden -> `None`
    und in der Anzeige "-".
7.  Abschnitt "nicht gescannt" (3.4) mit `skipped` (Name + Grund), `budget_exhausted` und
    `requests_used`; bei `--json` als eigene Felder.
8.  Bankroll-Warnung nur bei gesetztem `--bankroll` und `c_max > position_size x bankroll`
    -> Warnzeile auf `err`, kein Abbruch (Anhang C: "Hinweis, keine Sperre").
9.  Alter der Preisdaten: `db.get_cached(conn, "pricehistory", <Name des Ziel-Outcomes>)`
    -> `fetched_at`, Differenz zu `now` in ganzen Minuten; fehlt der Eintrag -> "-".
10. Kein `print`; alles ueber `out`/`err`; keine Farben; `now` ist UTC-aware.

Festlegungen dieses Gate-Tests (wo die Vorgabe offen war; pessimistisch/deterministisch)
=======================================================================================

A.  Ausgabeformat (Text), damit jede Zeile pruefbar ist: eine Zeile "Kandidaten: <n>",
    dann je Kandidat "Kandidat <i>:", dessen Kopf- und Kennzahlzeilen mit zwei
    Leerzeichen eingerueckt sind ("  Label: Wert") und dessen Listenzeilen (Inputs,
    Outcomes) mit vier. Danach "Nicht gescannt (3.4):" mit je einer Zeile
    "  <market_hash_name>: <Grund>", dann "Budget aufgebraucht: ja|nein" und
    "Anfragen: <n>". Die Tests lesen ueber `_field`/`_block`, sind also gegen
    Spaltenbreiten unempfindlich, nicht aber gegen Label und Werte. Die Listenzeilen:

        Inputs:
          <i>  <skin_id>  float <text oder —>  norm <wert> ODER Budget <wert>
               <preis> ct  Listing <id oder —>
        Outcomes:
          <skin_id>  outFloat <wert oder float_unknown>  <Wear oder —>  P(o) <p/q>
               sell <n> ct  effektiv <n> ct  <+/-n> ct

    (je eine Zeile; hier nur des Zeilenumbruchs wegen zweizeilig gezeigt)

    Kopf: Collection, Ziel-Wear, Ziel-Outcome, Weg, Status, Contract, bei Gold
    "Hinweis: nur Paper-Trading (A1)". Kennzahlen: C_in, churn_cost, C_total, EV, ROI,
    HitRate, T_beschaffung, max_repeats, Preisdaten, Geteilte Listings.
B.  Fehlende Werte stehen als Geviertstrich "-" (U+2014) da: Float eines A-Inputs,
    Listing-Id eines A-Inputs, Wear eines Outcomes ohne Float-Range, `max_repeats`, Alter
    der Preisdaten, leere Menge geteilter Listings. Nie eine 0 - eine 0 waere eine Aussage.
C.  Prozentangaben sind reine Anzeige (`f"{float(x) * 100:.2f} %"`); daneben steht immer
    der exakte Bruch. Gerechnet wird nur mit `Fraction` (CLAUDE.md).
D.  Gewinn/Verlust je Outcome = `effective_sell_cent - c_total_cent`, mit Vorzeichen
    ("+10264 ct", "-11475 ct"). Break-even ist kein Treffer (Definitionen), deshalb
    genuegt das Vorzeichen.
E.  "verwertbare Listings der Input-Skins" (Entscheidung 6) = die aufgeloesten Listings im
    Universum (`universe.steam_listings`), deren `skin_id` unter den Input-Skins des
    Kandidaten ist; `n` = Zahl der Input-Slots des Kandidaten. `V_30d(Ziel-Outcome)` =
    `universe.prices[(target_skin_id, target_wear)].volume_30d`; fehlt der Eintrag (jedes
    Gold-Outcome, denn `prices` fuehrt nur Skin-Ids), ist `max_repeats` `None`.
F.  Eine unbekannte Collection-Id (`pipeline` wirft `ValueError`) ist ein Nutzerfehler
    (Exit 2), kein Datenfehler: der Nutzer hat sie eingetippt. Ein fehlerhafter Snapshot
    (`SchemaError`) und ein zu grosses Universum (`UniverseTooLarge`) sind Exit 3.
G.  `nameid list` gibt je Zeile "<market_hash_name>\\t<item_nameid>", aufsteigend nach
    Name; ohne Eintrag bleibt `out` leer (Exit 0). `nameid add` schreibt mit
    `recorded_at = now.isoformat()`.
H.  Exit-Codes 0-3 sind Protokoll, keine Stellschrauben; sie duerfen als Literal im Modul
    stehen (der Zahlen-Test laesst genau {0, 1, 2, 3} zu).
I.  Die CLI ruft `pipeline.run_scan` ueber das Modulobjekt auf (wie `search` es mit
    `rules.validate_contract` haelt), damit die Verdrahtung pruefbar bleibt: die Tests der
    Anzeige stellen `run_scan` und pruefen die Ausgabe eines von Hand gebauten Ergebnisses.
J.  Das Alter der Preisdaten ist direkt nach einem frischen Scan 0 Minuten: der
    `SteamClient` legt jede Antwort mit `fetched_at = now` in `api_cache` ab (v7.1 #21).
    "-" steht nur, wenn zum Ziel-Outcome gar kein Eintrag existiert.

Handrechnung `max_repeats` im Gate (Entscheidung 6, Festlegung E)
=================================================================

Das Gate ist das Szenario aus Schritt 13a (Dust-2-Mini, `--c-max 12000`, `--wear FN`):
ein Kandidat, Weg B1, Ziel-Outcome SG 553 | Damascus Steel (FN), zehn Inputs vom Skin
AK-47 | Safari Mesh. Im Universum liegen 20 aufgeloeste Safari-Listings, also

    Beschaffbare Inputs / n = 20 / 10 = 2
    V_30d(Ziel-Outcome) / repeat_divisor = 120 / 3 = 40
    max_repeats = min(2, 40) = 2

Der Tec-9 (der zweite Input-Skin des Universums) traegt nichts bei: seine Listings-Seite
ist leer, er steht deshalb im Abschnitt "nicht gescannt".

Was dieser Gate-Test NICHT abdeckt (Bericht an den Teamleiter)
==============================================================

Ein Gold-Kandidat kann heute nicht End-to-End entstehen: `pipeline._plan` (Schritt 13a)
holt Listings nur fuer Vorstufen bis `rarity_max_standard_input` (classified), nie fuer
Covert-Inputs. Der 5er-Pfad bekommt aus der Pipeline also nie Input-Listings. Deshalb
pruefen die Gold-Tests hier zweierlei getrennt: (a) End-to-End, dass `--gold` die Preise
des Gold-Pools anfragt und `--no-gold` keine einzige Gold-Anfrage stellt, und (b) die
Anzeige eines Gold-Kandidaten gegen ein gestelltes `pipeline.run_scan` (Monkeypatch),
das einen von Hand gebauten `ScanResult` liefert - dort steht der Paper-Trading-Hinweis,
`float_unknown`, das Float-Budget je Slot (Status "geplant") und die Markierung nach 3.5.

Beruehrte Annahmen aus Anhang A: A1 (5er-Pfad nur Paper-Trading - deshalb `--gold`
standardmaessig aus und der Hinweis je Gold-Kandidat), A6 (`r` bleibt der pessimistische
Platzhalter aus params), A9/A7 mittelbar ueber die Preise des Szenarios.
"""
from __future__ import annotations

import ast
import dataclasses
import datetime
import inspect
import io
import json
import sys
from datetime import UTC
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import cli, db, params, pipeline, search, steam_client, steam_listings, valuation

FIXTURES = Path(__file__).parent / "fixtures"
_P = params.load()

# --- Szenario (identisch zu Schritt 13a, damit die Handrechnung dieselbe bleibt) ---------------

NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)

SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
COLLECTION = "collection-set-dust-2"
GOLD_SNAPSHOT = FIXTURES / "skins_snapshot_gold_mini.synthetic.json"
GOLD_COLLECTION = "collection-set-gold-mini"

SAFARI = "skin-430436880a99"
TEC9 = "skin-f0efb98b360e"
M4A1S = "skin-2d90d1532701"
SG553 = "skin-473110a625aa"
BIZON = "skin-891034135d58"

SAFARI_FN = "AK-47 | Safari Mesh (Factory New)"
SAFARI_MW = "AK-47 | Safari Mesh (Minimal Wear)"
TEC9_FN = "Tec-9 | VariCamo (Factory New)"
M4A1S_FN = "M4A1-S | VariCamo (Factory New)"
SG553_FN = "SG 553 | Damascus Steel (Factory New)"
BIZON_FN = "PP-Bizon | Brass (Factory New)"

AWP_FN = "AWP | Testmuster (Factory New)"
BAYONET_FN = "★ Bayonet | Testfade (Factory New)"
KARAMBIT_VANILLA = "★ Karambit"

GROUP_SAFARI = "G180720483004"
GROUP_TEC9 = "G000000000001"
GROUP_AWP = "G000000000002"
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1

C_MAX = 12000
HR_MIN = "1/2"

# --- Sollwerte der Handrechnung (Schritt 13a, Docstring dort) ----------------------------------

EXPECTED_LISTING_IDS = (
    "552407901322620896",
    "527638103365095773",
    "527638103365108841",
    "556911500940540454",
    "550156101486091724",
    "528764003258414558",
    "553531264692662372",
    "537768666049092252",
    "507367553966059094",
    "502863413612597238",
)
EXPECTED_PRICES = (1078, 1092, 1092, 1112, 1129, 1170, 1174, 1197, 1200, 1231)
C_IN = 11475
EV_CENT = 13043
EV_EXACT = Fraction(39131, 3)
ROI = Fraction(4706, 34425)
HITRATE = Fraction(2, 3)
SELL_M4A1S = 21739
SELL_SG553 = 17392
FIRST_FLOAT = "0.06519339233636856"
FIRST_NORM = 0.007018097751849409
OUT_FLOAT_M4A1S = 0.0038889681970750985
OUT_FLOAT_SG553 = 0.006481613661791831
VOLUME_30D = 120
USABLE_LISTINGS = 20
EXPECTED_REQUESTS = 11
MAX_REPEATS = Fraction(2)          # min(20/10, 120/3), siehe Docstring
PRICE_AGE_MIN = 12                 # gesetzter Cache-Eintrag, siehe `test_..._price_age`

EM_DASH = "—"


# --- Fixtures und Testdoubles ------------------------------------------------------------------

def _fixture(filename):
    """Antworttext aus tests/fixtures/ - Tests holen nie live (CLAUDE.md)."""
    return (FIXTURES / filename).read_text(encoding="utf-8")


LISTINGS_FN = _fixture("steam_actions_listings_ak47_safari_mesh_float_le_007.json")
LISTINGS_EMPTY = _fixture("steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json")
DESCRIPTION = _fixture("steam_actions_description_ak47_safari_mesh_fn.json")
HISTORY_M4A1S = _fixture("steam_actions_pricehistory_m4a1s_varicamo_fn.synthetic.json")
HISTORY_SG553 = _fixture("steam_actions_pricehistory_sg553_damascus_fn.synthetic.json")
HISTORY_SAFARI = _fixture("steam_actions_pricehistory_ak47_safari_mesh_fn.synthetic.json")
ORDERBOOK_M4A1S = _fixture("steam_actions_orderbook_m4a1s_varicamo_fn.synthetic.json")
ORDERBOOK_SG553 = _fixture("steam_actions_orderbook_sg553_damascus_fn.synthetic.json")
ORDERBOOK_SAFARI = _fixture("steam_actions_orderbook_ak47_safari_mesh_fn.synthetic.json")

HISTORY_BODIES = {
    M4A1S_FN: HISTORY_M4A1S,
    SG553_FN: HISTORY_SG553,
    SAFARI_FN: HISTORY_SAFARI,
}
ORDERBOOK_BODIES = {
    M4A1S_FN: ORDERBOOK_M4A1S,
    SG553_FN: ORDERBOOK_SG553,
    SAFARI_FN: ORDERBOOK_SAFARI,
}
LISTINGS_BODIES = {GROUP_SAFARI: LISTINGS_FN, GROUP_TEC9: LISTINGS_EMPTY}

GOLD_HISTORY_BODIES = {BAYONET_FN: HISTORY_M4A1S, KARAMBIT_VANILLA: HISTORY_M4A1S}
GOLD_ORDERBOOK_BODIES = {BAYONET_FN: ORDERBOOK_M4A1S, KARAMBIT_VANILLA: ORDERBOOK_M4A1S}


class _QueryTransport:
    """Schlanker Fake der Query-Actions (v7.1 #23): URL -> Antworttext, mit Aufrufliste.

    Eigener Fake, kein Import aus `test_step13a_pipeline.py`: ein Test importiert keinen
    anderen Test. Ein fehlender Koerper ist ein Transportfehler - so entstehen die
    Ausfaelle des Szenarios (leere Tec-9-Seite, PP-Bizon ohne Preis).
    """

    def __init__(self, history=None, orderbook=None, listings=None):
        self.history = dict(HISTORY_BODIES if history is None else history)
        self.orderbook = dict(ORDERBOOK_BODIES if orderbook is None else orderbook)
        self.listings = dict(LISTINGS_BODIES if listings is None else listings)
        self.calls = []

    @property
    def count(self):
        return len(self.calls)

    def __call__(self, url):
        self.calls.append(url)
        query = parse_qs(urlsplit(url).query)
        action = query["q"][0]
        args = json.loads(query["qp"][0])
        if action == steam_listings.ACTION_DESCRIPTION:
            body = DESCRIPTION
        elif action == steam_client.ACTION_LISTINGS:
            body = self.listings.get(args[0]["strItemName"])
        elif action == steam_client.ACTION_PRICEHISTORY:
            body = self.history.get(args[1])
        elif action == steam_client.ACTION_ORDERBOOK:
            body = self.orderbook.get(args[1])
        else:
            raise AssertionError(f"Fake kennt die Aktion nicht: {url}")
        if body is None:
            raise RuntimeError(f"kein Fixture (gewollter Ausfall): {url}")
        return body

    def names(self):
        """Angefragte Market-Hash-Namen bzw. Gruppen-IDs, in Anfragereihenfolge (3.4)."""
        asked = []
        for url in self.calls:
            query = parse_qs(urlsplit(url).query)
            action = query["q"][0]
            args = json.loads(query["qp"][0])
            asked.append(
                args[0]["strItemName"] if action == steam_client.ACTION_LISTINGS else args[1]
            )
        return asked


def _html_transport(url):
    """Der HTML-Fallback darf nie laufen (v7.1 #23: Query-Actions sind der Primaerweg)."""
    raise AssertionError(f"HTML-Transport benutzt: {url}")


def _seed(path, groups=(SAFARI_FN, TEC9_FN), cache=()):
    """Gruppen-IDs, Property-Ids und optionale Cache-Eintraege in die DB der CLI legen."""
    known = {SAFARI_FN: GROUP_SAFARI, TEC9_FN: GROUP_TEC9, AWP_FN: GROUP_AWP}
    conn = db.connect(path)
    for name in groups:
        db.set_market_group(conn, name, known[name], None, NOW.isoformat())
    db.set_asset_property(
        conn, steam_listings.WEAR_PROPERTY_NAME, WEAR_PROPERTY_ID, NOW.isoformat()
    )
    db.set_asset_property(
        conn, steam_listings.SEED_PROPERTY_NAME, SEED_PROPERTY_ID, NOW.isoformat()
    )
    for endpoint, key, fetched_at, body in cache:
        db.put_cached(conn, endpoint, key, fetched_at, body)
    conn.commit()
    conn.close()
    return path


@pytest.fixture
def db_path(tmp_path):
    """Eigene DB-Datei je Test: `nameid add` und der Cache muessen den Lauf ueberleben."""
    return str(tmp_path / "tradeup.sqlite3")


def _run(argv, *, transport=None, now=NOW, deps=True):
    """`cli.main` mit abgefangenen Stroemen; gibt `(code, out, err)` zurueck."""
    out, err = io.StringIO(), io.StringIO()
    kwargs = {}
    if deps:
        kwargs["deps"] = cli.Deps(transport=_html_transport, query_transport=transport)
    code = cli.main(list(argv), out=out, err=err, now=now, **kwargs)
    return code, out.getvalue(), err.getvalue()


def _scan_argv(db_path, *extra, schema=SNAPSHOT, collection=COLLECTION):
    """Die Eingabe aus Nutzerfluss Schritt 1 als Kommandozeile."""
    argv = [
        "scan",
        "--schema", str(schema),
        "--db", db_path,
        "--collection", collection,
        "--c-max", str(C_MAX),
        "--hitrate-min", HR_MIN,
    ]
    return argv + list(extra)


@pytest.fixture
def gate(db_path):
    """Das Gate: ein vollstaendiger Scan des Dust-2-Szenarios ueber die Kommandozeile."""
    _seed(db_path)
    transport = _QueryTransport()
    code, out, err = _run(_scan_argv(db_path, "--wear", "FN"), transport=transport)
    return code, out, err, transport


# --- Hilfen zum Lesen der Ausgabe --------------------------------------------------------------

def _field(text, label):
    """Wert der Zeile "<label>: <wert>" (Festlegung A); genau eine Zeile darf passen."""
    prefix = f"{label}:"
    hits = [line.strip()[len(prefix):].strip() for line in text.splitlines()
            if line.strip().startswith(prefix)]
    assert len(hits) == 1, f"Zeile {label!r} kommt {len(hits)}x vor"
    return hits[0]


def _block(text, label):
    """Die eingerueckten Listenzeilen unter "<label>:" (Festlegung A)."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith(f"{label}:"):
            rest = lines[index + 1:]
            break
    else:
        raise AssertionError(f"Abschnitt fehlt: {label}")
    block = []
    for line in rest:
        if not line.startswith("    "):
            break
        block.append(line.strip())
    return block


def _skipped_lines(text):
    """Die Zeilen des Abschnitts "nicht gescannt" (3.4, Entscheidung 7)."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Nicht gescannt"))
    block = []
    for line in lines[start + 1:]:
        if not line.startswith("  "):
            break
        block.append(line.strip())
    return block


# --- Modul, API, Stroeme (CLAUDE.md, Entscheidungen 2 und 10) ----------------------------------

def test_step13b_public_api_is_complete():
    """Entscheidung 2: genau `main` und `Deps` - mehr braucht die UI (Schritt 14) nicht."""
    assert hasattr(cli, "main")
    assert dataclasses.is_dataclass(cli.Deps)
    fields = dataclasses.fields(cli.Deps)
    assert [f.name for f in fields] == ["schema_path", "db_path", "transport", "query_transport"]
    assert all(f.default is None for f in fields)


def test_step13b_main_signature_is_the_agreed_one():
    """Entscheidung 2: `main(argv, *, out, err, now=None, deps=None) -> int`."""
    signature = inspect.signature(cli.main)
    assert list(signature.parameters) == ["argv", "out", "err", "now", "deps"]
    for name in ("out", "err", "now", "deps"):
        assert signature.parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
    assert signature.parameters["now"].default is None
    assert signature.parameters["deps"].default is None


def test_step13b_module_writes_only_to_the_given_streams():
    """Entscheidung 10: kein `print`, kein eigenes Netz - Ausgabe nur nach `out`/`err`."""
    source = inspect.getsource(cli)
    tree = ast.parse(source)
    called = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert "print" not in called
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & {"urllib", "http", "socket", "requests"}


def test_step13b_module_holds_no_number_of_its_own():
    """Jede Zahl kommt aus params.yaml (CLAUDE.md); 0-3 sind die Exit-Codes (Festlegung H)."""
    numbers = {
        node.value
        for node in ast.walk(ast.parse(inspect.getsource(cli)))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and not isinstance(node.value, bool)
    }
    assert numbers <= {0, 1, 2, 3}, f"Zahlen im Modul: {sorted(numbers - {0, 1, 2, 3})}"


def test_step13b_params_carry_the_position_size():
    """Entscheidung 1: die Positionsgroesse aus Anhang C steht in params.yaml."""
    assert Fraction(str(_P["position_size"])) == Fraction(1, 40)


# --- Nutzerfluss Schritt 1: Eingaben (Entscheidung 4) ------------------------------------------

def test_step13b_defaults_come_from_params(db_path, monkeypatch):
    """Nutzerfluss 1: C_max, HR_min, Ziel-Wears und der 5er-Schalter ohne Angabe."""
    seen = {}

    def _capture(schema, collection_ids, request, clients, now):
        seen["request"] = request
        seen["collections"] = tuple(collection_ids)
        seen["now"] = now
        return _empty_scan()

    monkeypatch.setattr(pipeline, "run_scan", _capture)
    _seed(db_path)
    code, _out, _err = _run(
        ["scan", "--schema", str(SNAPSHOT), "--db", db_path, "--collection", COLLECTION],
        transport=_QueryTransport(),
    )
    assert code == 1
    request = seen["request"]
    assert request.c_max_cent == int(_P["c_max_default"])
    assert request.hitrate_min == Fraction(str(_P["hitrate_min_default"]))
    assert isinstance(request.hitrate_min, Fraction)
    assert request.target_wears == tuple(str(w) for w in _P["target_wears"])
    assert request.include_gold is False
    assert seen["collections"] == (COLLECTION,)
    assert seen["now"] == NOW


def test_step13b_hitrate_min_accepts_fraction_and_decimal(db_path, monkeypatch):
    """Entscheidung 4: "1/2" und "0.5" sind dieselbe exakte Zahl (nie float, CLAUDE.md)."""
    seen = []

    def _capture(schema, collection_ids, request, clients, now):
        seen.append(request.hitrate_min)
        return _empty_scan()

    monkeypatch.setattr(pipeline, "run_scan", _capture)
    _seed(db_path)
    for text in ("1/2", "0.5"):
        _run(_scan_argv(db_path)[:-1] + [text], transport=_QueryTransport())
    assert seen == [Fraction(1, 2), Fraction(1, 2)]


def test_step13b_default_wears_are_requested(db_path):
    """Entscheidung 4: ohne `--wear` scannt die App FN und MW (params `target_wears`)."""
    _seed(db_path)
    transport = _QueryTransport()
    code, _out, _err = _run(_scan_argv(db_path), transport=transport)
    assert code == 0
    asked = transport.names()
    assert SAFARI_FN in asked
    assert SAFARI_MW in asked


@pytest.mark.parametrize(
    "argv, needle",
    [
        (["scan", "--schema", "S", "--db", "D", "--c-max", "12000"], "collection"),
        (
            ["scan", "--schema", "S", "--db", "D", "--collection", COLLECTION,
             "--wear", "XX"],
            "wear",
        ),
        (
            ["scan", "--schema", "S", "--db", "D", "--collection", COLLECTION,
             "--c-max", "-1"],
            "c-max",
        ),
        (
            ["scan", "--schema", "S", "--db", "D", "--collection", COLLECTION,
             "--hitrate-min", "viel"],
            "hitrate",
        ),
        (["scan", "--db", "D", "--collection", COLLECTION], "schema"),
        (["quatsch"], "quatsch"),
        ([], "scan"),
    ],
)
def test_step13b_user_errors_exit_two_without_any_request(argv, needle, db_path):
    """Entscheidung 2: Nutzerfehler = Exit 2, Meldung auf `err`, keine einzige Anfrage."""
    argv = [str(SNAPSHOT) if part == "S" else db_path if part == "D" else part
            for part in argv]
    transport = _QueryTransport()
    code, out, err = _run(argv, transport=transport)
    assert code == 2
    assert out == ""
    assert needle.lower() in err.lower()
    assert transport.count == 0


def test_step13b_unknown_collection_is_a_user_error(db_path):
    """Festlegung F: eine eingetippte Collection-Id, die es nicht gibt, ist Exit 2."""
    _seed(db_path)
    transport = _QueryTransport()
    code, _out, err = _run(
        _scan_argv(db_path, collection="collection-gibt-es-nicht"), transport=transport
    )
    assert code == 2
    assert "collection-gibt-es-nicht" in err
    assert transport.count == 0


# --- Nutzerfluss Schritt 5: Anzeige, Gate End-to-End -------------------------------------------

def test_step13b_gate_scan_exits_zero_with_one_candidate(gate):
    """Nutzerfluss 2-5: das Szenario aus Schritt 13a liefert genau einen Kandidaten."""
    code, out, err, _ = gate
    assert code == 0
    assert _field(out, "Kandidaten") == "1"
    assert out.count("Kandidat 1:") == 1
    assert err == ""


def test_step13b_gate_header_names_collection_wear_target_way_and_status(gate):
    """Anzeige: Kopf je Kandidat (Entscheidung 5)."""
    out = gate[1]
    assert _field(out, "Collection") == COLLECTION
    assert _field(out, "Ziel-Wear") == "FN"
    assert _field(out, "Ziel-Outcome") == SG553
    assert _field(out, "Weg") == "B1"
    assert _field(out, "Status") == search.STATUS_EXACT
    assert _field(out, "Contract") == search.CONTRACT_STANDARD
    assert "Paper-Trading" not in out


def test_step13b_gate_inputs_show_skin_float_norm_price_and_listing(gate):
    """Anzeige: "die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing"."""
    inputs = _block(gate[1], "Inputs")
    assert len(inputs) == len(EXPECTED_LISTING_IDS)
    for line, listing_id, price in zip(inputs, EXPECTED_LISTING_IDS, EXPECTED_PRICES):
        assert SAFARI in line
        assert listing_id in line
        assert f"{price} ct" in line
        assert "norm " in line
    assert FIRST_FLOAT in inputs[0]
    assert str(FIRST_NORM) in inputs[0]


def test_step13b_gate_outcome_table_is_complete(gate):
    """Anzeige: "Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust"."""
    rows = {line.split()[0]: line for line in _block(gate[1], "Outcomes")}
    assert set(rows) == {M4A1S, SG553, BIZON}
    for line in rows.values():
        assert "P(o) 1/3" in line
        assert " FN " in line
    assert f"sell {SELL_M4A1S} ct" in rows[M4A1S]
    assert str(OUT_FLOAT_M4A1S) in rows[M4A1S]
    assert f"{SELL_M4A1S - C_IN:+d} ct" in rows[M4A1S]
    assert f"sell {SELL_SG553} ct" in rows[SG553]
    assert str(OUT_FLOAT_SG553) in rows[SG553]
    assert f"{SELL_SG553 - C_IN:+d} ct" in rows[SG553]
    assert "sell 0 ct" in rows[BIZON]
    assert f"{-C_IN:+d} ct" in rows[BIZON]


def test_step13b_gate_key_figures_match_the_hand_computation(gate):
    """Anzeige: C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung."""
    out = gate[1]
    assert _field(out, "C_in") == f"{C_IN} ct"
    assert _field(out, "churn_cost") == "0 ct"
    assert _field(out, "C_total") == f"{C_IN} ct"
    assert _field(out, "EV") == f"{EV_CENT} ct ({EV_EXACT.numerator}/{EV_EXACT.denominator})"
    assert _field(out, "ROI") == f"{ROI.numerator}/{ROI.denominator} (13.67 %)"
    assert _field(out, "HitRate") == f"{HITRATE.numerator}/{HITRATE.denominator} (66.67 %)"
    assert _field(out, "T_beschaffung") == "0 Tage"


def test_step13b_gate_max_repeats_is_the_hand_computed_fraction(gate):
    """0.1: `min(20/10, 120/3) = 2` (Handrechnung im Docstring)."""
    assert _field(gate[1], "max_repeats") == str(MAX_REPEATS)
    assert Fraction(_field(gate[1], "max_repeats")) == MAX_REPEATS


def test_step13b_gate_shows_no_shared_listings(gate):
    """3.5: es gibt nur einen Kandidaten - kein Listing ist doppelt vergeben."""
    assert _field(gate[1], "Geteilte Listings") == EM_DASH


def test_step13b_gate_price_age_is_zero_right_after_the_scan(gate):
    """Festlegung J: der Scan legt die Antwort mit `fetched_at = now` ab (v7.1 #21)."""
    assert _field(gate[1], "Preisdaten") == "0 min alt"


def test_step13b_price_age_comes_from_the_cache_entry(db_path):
    """Entscheidung 9: Alter = `now` - `fetched_at` des Ziel-Outcomes in Minuten."""
    fetched_at = (NOW - datetime.timedelta(minutes=PRICE_AGE_MIN)).isoformat()
    _seed(
        db_path,
        cache=((steam_client.ENDPOINT_PRICEHISTORY, SG553_FN, fetched_at, HISTORY_SG553),),
    )
    code, out, _err = _run(
        _scan_argv(db_path, "--wear", "FN"), transport=_QueryTransport()
    )
    assert code == 0
    assert _field(out, "Preisdaten") == f"{PRICE_AGE_MIN} min alt"


def test_step13b_gate_not_scanned_section_is_visible(gate):
    """3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"."""
    out = gate[1]
    lines = _skipped_lines(out)
    assert lines == [
        f"{BIZON_FN}: {pipeline.REASON_NO_PRICE}",
        f"{TEC9_FN}: {pipeline.REASON_NO_LISTINGS}",
        f"{TEC9_FN}: {pipeline.REASON_NO_ORDERBOOK}",
    ]
    assert _field(out, "Budget aufgebraucht") == "nein"
    assert _field(out, "Anfragen") == str(EXPECTED_REQUESTS)


def test_step13b_gate_requests_are_the_eleven_of_the_plan(gate):
    """3.4: das Anfragebudget je Scan ist die Zahl aus Schritt 13a - die CLI addiert nichts."""
    assert gate[3].count == EXPECTED_REQUESTS


def test_step13b_gate_listings_are_persisted_in_the_given_db(db_path):
    """1.3: die CLI arbeitet auf der DB aus `--db`; dort stehen die gesehenen Listings."""
    _seed(db_path)
    code, _, _ = _run(_scan_argv(db_path, "--wear", "FN"), transport=_QueryTransport())
    assert code == 0
    conn = db.connect(db_path)
    rows = db.list_listings(conn)
    conn.close()
    assert len(rows) == USABLE_LISTINGS
    assert {row.skin_id for row in rows} == {SAFARI}


# --- Ausgabe als JSON (Entscheidung 4/7) -------------------------------------------------------

def test_step13b_json_output_carries_the_same_numbers(db_path):
    """`--json`: gueltiges JSON, Geld als int, Brueche als "p/q" (CLAUDE.md)."""
    _seed(db_path)
    transport = _QueryTransport()
    code, out, _err = _run(
        _scan_argv(db_path, "--wear", "FN", "--json"), transport=transport
    )
    assert code == 0
    data = json.loads(out)
    assert data["requests_used"] == EXPECTED_REQUESTS
    assert data["budget_exhausted"] is False
    assert [(entry["market_hash_name"], entry["reason"]) for entry in data["skipped"]] == [
        (BIZON_FN, pipeline.REASON_NO_PRICE),
        (TEC9_FN, pipeline.REASON_NO_LISTINGS),
        (TEC9_FN, pipeline.REASON_NO_ORDERBOOK),
    ]
    assert len(data["candidates"]) == 1
    candidate = data["candidates"][0]
    assert candidate["collection"] == COLLECTION
    assert candidate["target_wear"] == "FN"
    assert candidate["target_skin_id"] == SG553
    assert candidate["way"] == "B1"
    assert candidate["status"] == search.STATUS_EXACT
    assert candidate["contract_type"] == search.CONTRACT_STANDARD
    assert candidate["paper_trading_only"] is False
    assert candidate["c_in_cent"] == C_IN
    assert candidate["churn_cost_cent"] == 0
    assert candidate["c_total_cent"] == C_IN
    assert candidate["ev_cent"] == EV_CENT
    assert candidate["ev_exact"] == "39131/3"
    assert Fraction(candidate["roi"]) == ROI
    assert Fraction(candidate["hitrate"]) == HITRATE
    assert Fraction(candidate["max_repeats"]) == MAX_REPEATS
    assert candidate["price_age_min"] == 0
    assert candidate["shared_listing_ids"] == []
    for key in ("c_in_cent", "churn_cost_cent", "c_total_cent", "ev_cent"):
        assert isinstance(candidate[key], int)


def test_step13b_json_inputs_and_outcomes_are_complete(db_path):
    """`--json`: dieselben Felder wie die Textanzeige (Nutzerfluss Schritt 5)."""
    _seed(db_path)
    code, out, _ = _run(
        _scan_argv(db_path, "--wear", "FN", "--json"), transport=_QueryTransport()
    )
    assert code == 0
    candidate = json.loads(out)["candidates"][0]
    inputs = candidate["inputs"]
    assert tuple(entry["listing_id"] for entry in inputs) == EXPECTED_LISTING_IDS
    assert tuple(entry["price_cent"] for entry in inputs) == EXPECTED_PRICES
    assert inputs[0]["float"] == FIRST_FLOAT
    assert inputs[0]["norm"] == FIRST_NORM
    assert inputs[0]["skin_id"] == SAFARI
    assert inputs[0]["marketplace"] == search.MARKET_STEAM
    outcomes = {entry["skin_id"]: entry for entry in candidate["outcomes"]}
    assert set(outcomes) == {M4A1S, SG553, BIZON}
    assert all(Fraction(entry["prob"]) == Fraction(1, 3) for entry in outcomes.values())
    assert outcomes[M4A1S]["out_float"] == OUT_FLOAT_M4A1S
    assert outcomes[M4A1S]["wear"] == "FN"
    assert outcomes[M4A1S]["sell_cent"] == SELL_M4A1S
    assert outcomes[M4A1S]["effective_sell_cent"] == SELL_M4A1S
    assert outcomes[M4A1S]["profit_cent"] == SELL_M4A1S - C_IN
    assert outcomes[BIZON]["sell_cent"] == 0
    assert Fraction(outcomes[BIZON]["discount"]) == 1


# --- Keine Treffer (Nutzerfluss Schritt 4) -----------------------------------------------------

def test_step13b_no_candidate_exits_one_and_still_shows_what_was_not_scanned(db_path):
    """Exit 1 = keine Treffer; der Abschnitt aus 3.4 bleibt trotzdem sichtbar."""
    _seed(db_path)
    transport = _QueryTransport()
    argv = _scan_argv(db_path, "--wear", "FN")
    argv[argv.index("--c-max") + 1] = "3000"
    code, out, _err = _run(argv, transport=transport)
    assert code == 1
    assert _field(out, "Kandidaten") == "0"
    assert _skipped_lines(out)
    assert _field(out, "Anfragen") == str(EXPECTED_REQUESTS)


# --- Datenfehler (Exit 3) ----------------------------------------------------------------------

def test_step13b_universe_too_large_exits_three_without_any_request(db_path, monkeypatch):
    """3.4: das Universum wird vor der ersten Anfrage geprueft (Schritt 13a)."""
    patched = dict(params.load())
    patched["universe_max_outcomes"] = 1
    monkeypatch.setattr(params, "load", lambda *a, **k: patched)
    monkeypatch.setattr(pipeline, "_params", lambda: patched, raising=False)
    _seed(db_path)
    transport = _QueryTransport()
    code, out, err = _run(_scan_argv(db_path, "--wear", "FN"), transport=transport)
    assert code == 3
    assert out == ""
    assert err.strip()
    assert transport.count == 0


def test_step13b_broken_schema_exits_three(tmp_path, db_path):
    """Festlegung F: ein fehlerhafter Snapshot ist ein Datenfehler, kein Nutzerfehler."""
    broken = tmp_path / "kaputt.json"
    broken.write_text(json.dumps([{"id": "skin-x", "name": "X"}]), encoding="utf-8")
    _seed(db_path)
    transport = _QueryTransport()
    code, out, err = _run(
        _scan_argv(db_path, schema=broken), transport=transport
    )
    assert code == 3
    assert out == ""
    assert err.strip()
    assert transport.count == 0


def test_step13b_broken_snapshot_json_exits_three(tmp_path, db_path):
    """Festlegung F/K: gueltiger Pfad, unbrauchbarer Inhalt - Datenfehler, kein Traceback."""
    broken = tmp_path / "kaputt-json.json"
    broken.write_text("{ kaputt", encoding="utf-8")
    transport = _QueryTransport()
    code, out, err = _run(_scan_argv(db_path, schema=broken), transport=transport)
    assert code == 3
    assert out == ""
    assert str(broken) in err
    assert transport.count == 0


# --- Bankroll-Warnung (Anhang C, Entscheidung 8) -----------------------------------------------

@pytest.mark.parametrize(
    "bankroll, warns",
    [
        (100000, True),    # 2,5 % = 2500 ct < C_max 12000 ct -> Warnung
        (480000, False),   # 2,5 % = 12000 ct = C_max         -> keine Warnung (strikt >)
        (1000000, False),  # 2,5 % = 25000 ct > C_max         -> keine Warnung
    ],
)
def test_step13b_bankroll_warning_follows_position_size(db_path, bankroll, warns):
    """Anhang C: `C_max > position_size x Bankroll` -> Hinweis auf `err`, keine Sperre."""
    _seed(db_path)
    code, out, err = _run(
        _scan_argv(db_path, "--wear", "FN", "--bankroll", str(bankroll)),
        transport=_QueryTransport(),
    )
    assert code == 0
    assert _field(out, "Kandidaten") == "1"
    assert ("Bankroll" in err) is warns


def test_step13b_without_bankroll_there_is_no_warning(gate):
    """Anhang C: "Die App kennt sie nur, wenn eine Bankroll eingetragen ist"."""
    assert gate[2] == ""


# --- nameid add / list (v7.1 #20, Entscheidung 3, Festlegung G) --------------------------------

def test_step13b_nameid_add_writes_the_id_into_the_db(db_path):
    """v7.1 #20: `item_nameid` wird nachgetragen, nie aus HTML geparst."""
    code, _out, _err = _run(["nameid", "add", SAFARI_FN, "2384364", "--db", db_path])
    assert code == 0
    conn = db.connect(db_path)
    assert db.get_item_nameid(conn, SAFARI_FN) == 2384364
    row = conn.execute(
        "SELECT recorded_at, source FROM item_nameids WHERE market_hash_name = ?",
        (SAFARI_FN,),
    ).fetchone()
    conn.close()
    assert row["recorded_at"] == NOW.isoformat()
    assert row["source"].strip()


def test_step13b_nameid_list_is_sorted_by_name(db_path):
    """Festlegung G: je Zeile "<name>\\t<id>", aufsteigend nach Name."""
    _run(["nameid", "add", TEC9_FN, "2", "--db", db_path])
    _run(["nameid", "add", SAFARI_FN, "1", "--db", db_path])
    code, out, err = _run(["nameid", "list", "--db", db_path])
    assert code == 0
    assert out.splitlines() == [f"{SAFARI_FN}\t1", f"{TEC9_FN}\t2"]
    assert err == ""


def test_step13b_nameid_list_is_empty_without_entries(db_path):
    """Festlegung G: kein Eintrag, keine Zeile - der Befehl selbst ist trotzdem ok."""
    code, out, _err = _run(["nameid", "list", "--db", db_path])
    assert code == 0
    assert out == ""


@pytest.mark.parametrize("value", ["zweitausend", "-5", "0"])
def test_step13b_nameid_add_rejects_a_non_numeric_id(db_path, value):
    """v7.1 #20: `item_nameid` ist eine positive Steam-Id; nichts wird geraten."""
    code, _out, err = _run(["nameid", "add", SAFARI_FN, value, "--db", db_path])
    assert code == 2
    assert err.strip()
    conn = db.connect(db_path)
    assert db.get_item_nameid(conn, SAFARI_FN) is None
    conn.close()


# --- Gold (A1, v7.1 #19) -----------------------------------------------------------------------

def test_step13b_gold_flag_requests_the_gold_pool_prices(db_path):
    """2.3 v7.1: mit `--gold` werden Bayonet (je Wear) und das Vanilla-Karambit gefragt."""
    _seed(db_path, groups=(AWP_FN,))
    transport = _QueryTransport(
        history=GOLD_HISTORY_BODIES, orderbook=GOLD_ORDERBOOK_BODIES, listings={}
    )
    code, _out, _err = _run(
        _scan_argv(db_path, "--wear", "FN", "--gold",
                   schema=GOLD_SNAPSHOT, collection=GOLD_COLLECTION),
        transport=transport,
    )
    assert code == 1
    asked = set(transport.names())
    assert BAYONET_FN in asked
    assert KARAMBIT_VANILLA in asked


def test_step13b_without_gold_no_gold_request_is_made(db_path):
    """A1/Entscheidung 4: der 5er-Pfad ist standardmaessig aus - er kostet kein Budget."""
    _seed(db_path, groups=(AWP_FN,))
    transport = _QueryTransport(history={}, orderbook={}, listings={})
    code, out, _err = _run(
        _scan_argv(db_path, "--wear", "FN",
                   schema=GOLD_SNAPSHOT, collection=GOLD_COLLECTION),
        transport=transport,
    )
    assert code == 1
    assert transport.count == 0
    assert _field(out, "Anfragen") == "0"


# --- Anzeige eines Gold-Kandidaten und der offenen Faelle (gestelltes `run_scan`) --------------

GOLD_ITEM = ("Bayonet", "Testfade", False)
VANILLA_ITEM = ("Karambit", "Vanilla", False)
GOLD_TARGET_ID = "Bayonet | Testfade"
VANILLA_ID = "Karambit | Vanilla"
GOLD_SHARED = "552407901322620896"
GOLD_BUDGET = 0.0699


def _empty_universe():
    """Ein leeres Universum: die Anzeige braucht davon nur `skins`, `prices`, `listings`."""
    return search.Universe(
        skins={},
        collections={},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=Fraction(str(_P["fx_r_initial"])),
    )


def _empty_scan(candidates=()):
    """Ein `ScanResult` von Hand - so, wie `pipeline.run_scan` ihn liefern wuerde."""
    build = pipeline.BuildResult(
        universe=_empty_universe(),
        outcomes_in_universe=(),
        inputs_in_universe=(),
        skipped=(),
        budget_exhausted=False,
        requests_used=0,
    )
    return pipeline.ScanResult(
        build=build,
        result=search.SearchResult(candidates=tuple(candidates), way_a_throughput_by_skin={}),
    )


def _gold_candidate():
    """Ein 5er-Kandidat, wie ihn `search` baut: Weg A, geplant, Vanilla ohne Float."""
    inputs = tuple(
        search.CandidateInput(
            listing_id=None,
            marketplace=search.MARKET_STEAM,
            skin_id="skin-gold-awp",
            float_text=None,
            norm=None,
            price_cent=1000,
        )
        for _ in range(int(_P["n_inputs_gold"]))
    )
    outcomes = (
        search.CandidateOutcome(
            skin_id=GOLD_TARGET_ID,
            out_float=0.05,
            wear="FN",
            prob=Fraction(1, 2),
            sell_cent=21739,
            discount=Fraction(1, 10),
            effective_sell_cent=19565,
            gold_item=GOLD_ITEM,
        ),
        search.CandidateOutcome(
            skin_id=VANILLA_ID,
            out_float=None,
            wear=None,
            prob=Fraction(1, 2),
            sell_cent=17392,
            discount=Fraction(1, 10),
            effective_sell_cent=15652,
            gold_item=VANILLA_ITEM,
        ),
    )
    return search.Candidate(
        collection=GOLD_COLLECTION,
        target_wear="FN",
        target_skin_id=GOLD_TARGET_ID,
        way="A",
        status=search.STATUS_PLANNED,
        inputs=inputs,
        outcomes=outcomes,
        avg_norm=0.05,
        avg_norm_max=GOLD_BUDGET,
        float_budget_per_slot=GOLD_BUDGET,
        valuation=valuation.Valuation(
            c_in_cent=5000,
            churn_cost_cent=140,
            c_total_cent=5140,
            ev_exact=Fraction(35217, 2),
            ev_cent=17608,
            roi=Fraction(1),
            hitrate=Fraction(1),
        ),
        t_days=Fraction(12),
        shared_listing_ids=frozenset({GOLD_SHARED}),
        contract_type=search.CONTRACT_GOLD,
        paper_trading_only=True,
    )


@pytest.fixture
def gold_display(db_path, monkeypatch):
    """Anzeige eines Gold-Kandidaten; `run_scan` ist gestellt (siehe Docstring, "NICHT")."""
    monkeypatch.setattr(pipeline, "run_scan", lambda *a, **k: _empty_scan((_gold_candidate(),)))
    _seed(db_path, groups=(AWP_FN,))
    return _run(
        _scan_argv(db_path, "--gold", schema=GOLD_SNAPSHOT, collection=GOLD_COLLECTION),
        transport=_QueryTransport(),
    )


def test_step13b_gold_candidate_carries_the_paper_trading_note(gold_display):
    """A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading" - das steht am Kandidaten."""
    code, out, _err = gold_display
    assert code == 0
    assert _field(out, "Contract") == search.CONTRACT_GOLD
    assert "nur Paper-Trading (A1)" in out


def test_step13b_outcome_without_float_range_shows_float_unknown(gold_display):
    """2.3 v7.1 #19: "`outFloat_o` entfaellt und wird als `float_unknown` angezeigt"."""
    lines = _block(gold_display[1], "Outcomes")
    assert len(lines) == 2
    vanilla = next(line for line in lines if line.startswith(VANILLA_ID))
    gold = next(line for line in lines if line.startswith(GOLD_TARGET_ID))
    assert "float_unknown" in vanilla
    assert EM_DASH in vanilla
    assert "float_unknown" not in gold
    assert " FN " in gold


def test_step13b_price_age_is_unknown_without_cache_entry(gold_display):
    """Entscheidung 9 / Festlegung B: ohne `api_cache`-Eintrag steht dort "-", nie eine 0."""
    assert _field(gold_display[1], "Preisdaten") == EM_DASH


def test_step13b_planned_inputs_show_the_float_budget_per_slot(gold_display):
    """Anzeige: "Status: geplant (Float-Budget je offenem Slot)"."""
    out = gold_display[1]
    assert _field(out, "Status") == search.STATUS_PLANNED
    lines = _block(out, "Inputs")
    assert len(lines) == int(_P["n_inputs_gold"])
    for line in lines:
        assert EM_DASH in line
        assert str(GOLD_BUDGET) in line


def test_step13b_shared_listings_are_marked(gold_display):
    """3.5: "Markierung, wenn ein Input-Listing auch in einem anderen Kandidaten steckt"."""
    assert GOLD_SHARED in _field(gold_display[1], "Geteilte Listings")


def test_step13b_max_repeats_is_unknown_without_volume(gold_display):
    """0.1/Festlegung E: fehlt `V_30d(Output)`, wird nichts geschaetzt - Anzeige "-"."""
    assert _field(gold_display[1], "max_repeats") == EM_DASH


def test_step13b_churn_cost_of_way_a_is_shown(gold_display):
    """Definitionen: `C_total = C_in + churn_cost` - Weg A traegt Reject-Verluste."""
    out = gold_display[1]
    assert _field(out, "C_in") == "5000 ct"
    assert _field(out, "churn_cost") == "140 ct"
    assert _field(out, "C_total") == "5140 ct"
    assert _field(out, "T_beschaffung") == "12 Tage"


# --- Verdrahtung des echten Laufs (Entscheidung 2) ---------------------------------------------

def test_step13b_real_run_builds_the_urllib_transports(db_path, monkeypatch):
    """Ohne `deps` kommt der Transport aus `steam_client` - in Tests oeffnet nichts ein Socket."""
    built = []
    monkeypatch.setattr(
        steam_client, "urllib_transport",
        lambda *a, **k: built.append("html") or _html_transport,
    )
    monkeypatch.setattr(
        steam_client, "urllib_query_transport",
        lambda *a, **k: built.append("query") or _html_transport,
    )
    monkeypatch.setattr(pipeline, "run_scan", lambda *a, **k: _empty_scan())
    _seed(db_path)
    code, _out, _err = _run(_scan_argv(db_path, "--wear", "FN"), deps=False)
    assert code == 1
    assert set(built) == {"html", "query"}


def test_step13b_nameid_needs_no_transport_at_all(db_path):
    """Entscheidung 3: die Hilfsbefehle arbeiten nur auf der DB - kein Netz, kein Budget."""
    code, _out, _err = _run(["nameid", "add", SG553_FN, "7", "--db", db_path], deps=False)
    assert code == 0
    conn = db.connect(db_path)
    assert db.get_item_nameid(conn, SG553_FN) == 7
    conn.close()


# --- Einstiegspunkt und Dateifehler (Nachtrag Schritt 13b nach Gate-Review) --------------------

def test_step13b_missing_schema_file_is_a_user_error(tmp_path, db_path):
    """Ein eingetippter Snapshot-Pfad, den es nicht gibt, ist Exit 2 - kein Traceback."""
    missing = tmp_path / "gibtsnicht.json"
    transport = _QueryTransport()
    code, out, err = _run(_scan_argv(db_path, schema=missing), transport=transport)
    assert code == 2
    assert out == ""
    assert str(missing) in err
    assert transport.count == 0


def test_step13b_unopenable_db_is_a_user_error(tmp_path):
    """Ein Verzeichnis als `--db` ist Exit 2: die Datei laesst sich nicht oeffnen."""
    directory = tmp_path / "ordner"
    directory.mkdir()
    transport = _QueryTransport()
    code, out, err = _run(_scan_argv(str(directory)), transport=transport)
    assert code == 2
    assert out == ""
    assert str(directory) in err
    assert transport.count == 0


def test_step13b_console_entry_point_returns_the_exit_code(monkeypatch):
    """`python -m tradeup.cli` und das Skript `tradeup` reichen den Exit-Code durch."""
    assert callable(cli._console_main)
    source = inspect.getsource(cli)
    assert 'if __name__ == "__main__":' in source
    assert "raise SystemExit(" in source
    out, err = io.StringIO(), io.StringIO()
    monkeypatch.setattr(sys, "argv", ["tradeup"])
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    assert cli._console_main() == 2
    assert out.getvalue() == ""
    assert err.getvalue().strip()
