"""Gate Schritt 19c: Antworten in fremder Waehrung werden gemeldet, nie umgerechnet.

Live-Befund vom 2026-12-12: aus einer Cloud-Umgebung mit US-IP liefert Steam ohne Login alles
in USD (`eCurrency` 1); weder `&currency=3` noch eine Waehrungs-Id in `qp` aendern das, der
Alt-Endpunkt `itemordershistogram` antwortet nur noch mit einer Fehlerseite. Der Schutz aus
Festlegung 24 (Schritt 9b) bzw. Entscheidung 7 (Schritt 10) bleibt unveraendert: eine fremde
Waehrung ist ein Fehler, umgerechnet wird nie (CLAUDE.md: nicht schaetzen). Neu ist nur, dass
der Grund nicht mehr stumm in "kein Preis"/"kein Orderbuch" verschwindet:

- `ForeignCurrencyError` (Unterklasse von `ValueError`) bzw. `ForeignCurrencyPage`
  (Unterklasse von `ListingPageError`) tragen die gelieferte Id;
- beide Clients halten `foreign_currency[(name, endpunkt)] = id` fest - unabhaengig von
  `unavailable`, dessen Grund der Fallback ueberschreiben darf (Festlegung 25);
- `cli scan` (und der Lauf hinter `serve`) schreiben einen Hinweis nach `err`.

Kein Netzwerk: alle Antworten kommen aus `tests/fixtures/` (CLAUDE.md).
"""
import datetime
import io
import json
from datetime import UTC
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tradeup import cli, db, params, steam_client, steam_listings

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime.datetime(2026, 9, 7, 2, tzinfo=UTC)
CURRENCY_ID = int(params.load()["steam_currency_id"])
FOREIGN_ID = CURRENCY_ID + 1
NAME_FT = "AK-47 | Safari Mesh (Field-Tested)"
USD_PAGE_CURRENCY = 1


def _fixture(name):
    return (FIXTURES / name).read_text("utf-8")


HISTORY_BODY = _fixture("steam_actions_pricehistory_ak47_safari_mesh_ft.json")
ORDERBOOK_BODY = _fixture("steam_actions_orderbook_ak47_safari_mesh_ft.json")
FOREIGN_HISTORY = HISTORY_BODY.replace(
    f'"ecurrency":{CURRENCY_ID}', f'"ecurrency":{FOREIGN_ID}'
)
FOREIGN_ORDERBOOK = ORDERBOOK_BODY.replace(
    f'"eCurrency":{CURRENCY_ID}', f'"eCurrency":{FOREIGN_ID}'
)
USD_PAGE = _fixture("steam_listing_page_ak47_safari_mesh_ft_ssr_usd.html")


def _failing(url):
    raise RuntimeError(f"kein Fixture (gewollter Ausfall): {url}")


class _Fixed:
    """Transport-Fake: immer derselbe Koerper, mit Zaehler."""

    def __init__(self, body):
        self.body = body
        self.count = 0

    def __call__(self, url):
        self.count += 1
        return self.body


@pytest.fixture
def conn():
    return db.connect()


def _clock():
    return NOW


def _steam(conn, query_transport, transport=_failing):
    return steam_client.SteamClient(
        conn, transport, _clock, steam_client.RequestBudget.from_params(),
        query_transport=query_transport,
    )


# --- Parse-Funktionen ---------------------------------------------------------------------------

def test_step19c_currency_swap_really_changed_the_fixtures():
    assert FOREIGN_HISTORY != HISTORY_BODY
    assert FOREIGN_ORDERBOOK != ORDERBOOK_BODY


@pytest.mark.parametrize(
    ("parse", "body"),
    [
        (steam_client.parse_pricehistory_action, FOREIGN_HISTORY),
        (steam_client.parse_orderbook_action, FOREIGN_ORDERBOOK),
    ],
)
def test_step19c_parse_raises_foreign_currency_with_the_received_id(parse, body):
    with pytest.raises(steam_client.ForeignCurrencyError) as caught:
        parse(body)
    assert caught.value.currency == FOREIGN_ID
    assert isinstance(caught.value, ValueError)          # Festlegung 24 gilt unveraendert


def test_step19c_missing_currency_is_no_foreign_currency():
    """Fehlt die Id, ist das unlesbar, nicht "fremd": `ValueError`, aber keine Unterklasse."""
    body = json.dumps({"data": {"prices": []}})
    with pytest.raises(ValueError) as caught:
        steam_client.parse_pricehistory_action(body)
    assert not isinstance(caught.value, steam_client.ForeignCurrencyError)


def test_step19c_listing_page_raises_foreign_currency_page():
    with pytest.raises(steam_listings.ForeignCurrencyPage) as caught:
        steam_listings.parse_listing_page(USD_PAGE)
    assert caught.value.currency == USD_PAGE_CURRENCY
    assert isinstance(caught.value, steam_listings.ListingPageError)


# --- SteamClient --------------------------------------------------------------------------------

def test_step19c_pricehistory_records_foreign_currency_even_after_the_fallback(conn):
    """Festlegung 25: der Grund in `unavailable` ist der des Fallbacks (kein Cookie) - die
    fremde Waehrung des Primaerwegs bleibt trotzdem in `foreign_currency` stehen."""
    client = _steam(conn, _Fixed(FOREIGN_HISTORY))
    assert client.pricehistory(NAME_FT) is None
    assert client.foreign_currency == {(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY): FOREIGN_ID}
    assert client.unavailable[(NAME_FT, steam_client.ENDPOINT_PRICEHISTORY)] == (
        steam_client.REASON_NO_COOKIE
    )
    assert db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, NAME_FT) is None


def test_step19c_orderbook_records_foreign_currency(conn):
    client = _steam(conn, _Fixed(FOREIGN_ORDERBOOK))
    assert client.orderhistogram(NAME_FT) is None
    assert client.foreign_currency == {
        (NAME_FT, steam_client.ENDPOINT_ORDERHISTOGRAM): FOREIGN_ID
    }
    assert db.get_cached(conn, steam_client.ENDPOINT_ORDERHISTOGRAM, NAME_FT) is None


def test_step19c_own_currency_records_nothing(conn):
    client = _steam(conn, _Fixed(ORDERBOOK_BODY))
    assert client.orderhistogram(NAME_FT) is not None
    assert client.foreign_currency == {}


def test_step19c_unreadable_body_is_not_reported_as_foreign_currency(conn):
    client = _steam(conn, _Fixed("kein json"))
    assert client.orderhistogram(NAME_FT) is None
    assert client.foreign_currency == {}


# --- ListingsClient -----------------------------------------------------------------------------

def test_step19c_listing_page_in_foreign_currency_is_recorded_and_not_cached(conn):
    transport = _Fixed(USD_PAGE)
    client = steam_listings.ListingsClient(
        conn, transport, _clock, steam_client.RequestBudget.from_params()
    )
    assert client.fetch_page(NAME_FT) is None
    assert transport.count == 1
    key = (NAME_FT, steam_listings.ENDPOINT_LISTINGS)
    assert client.foreign_currency == {key: USD_PAGE_CURRENCY}
    assert client.unavailable[key] == steam_listings.REASON_FOREIGN_CURRENCY
    assert db.get_cached(conn, steam_listings.ENDPOINT_LISTINGS, f"{NAME_FT}|0|None") is None


# --- Kommandozeile ------------------------------------------------------------------------------

SNAPSHOT = FIXTURES / "skins_snapshot_dust2_mini.synthetic.json"
COLLECTION = "collection-set-dust-2"


class _PriceQueries:
    """Query-Fake: Preis-Aktionen mit festem Koerper, alles andere faellt aus."""

    def __init__(self, history, orderbook):
        self.history = history
        self.orderbook = orderbook

    def __call__(self, url):
        action = parse_qs(urlsplit(url).query)["q"][0]
        if action == steam_client.ACTION_PRICEHISTORY:
            return self.history
        if action == steam_client.ACTION_ORDERBOOK:
            return self.orderbook
        raise RuntimeError(f"kein Fixture (gewollter Ausfall): {url}")


def _scan(tmp_path, query_transport):
    out, err = io.StringIO(), io.StringIO()
    argv = [
        "scan", "--schema", str(SNAPSHOT), "--db", str(tmp_path / "t.sqlite3"),
        "--collection", COLLECTION, "--c-max", "12000", "--hitrate-min", "1/2",
    ]
    deps = cli.Deps(transport=_failing, query_transport=query_transport)
    code = cli.main(argv, out=out, err=err, now=NOW, deps=deps)
    return code, out.getvalue(), err.getvalue()


def test_step19c_cli_scan_names_the_foreign_currency(tmp_path):
    code, out, err = _scan(tmp_path, _PriceQueries(FOREIGN_HISTORY, FOREIGN_ORDERBOOK))
    assert code == cli.EXIT_NO_CANDIDATE
    hints = [line for line in err.splitlines() if line.startswith("Hinweis (v7.1 #21)")]
    assert len(hints) == 1
    assert f"Waehrung {FOREIGN_ID} statt {CURRENCY_ID}" in hints[0]
    assert "umgerechnet wird nichts" in hints[0]
    assert "Hinweis (v7.1 #21)" not in out                # stdout bleibt die Ergebnisanzeige


def test_step19c_cli_scan_is_silent_in_its_own_currency(tmp_path):
    _code, _out, err = _scan(tmp_path, _PriceQueries(HISTORY_BODY, ORDERBOOK_BODY))
    assert "Hinweis (v7.1 #21)" not in err


def test_step19c_run_job_without_err_stays_silent(tmp_path, monkeypatch):
    """`_run_job` ohne `err` verhaelt sich wie vor 19c: kein Hinweis wird auch nur gebaut."""
    calls = []
    monkeypatch.setattr(cli, "_warn_foreign_currency", lambda *a: calls.append(a))
    args = cli._build_parser(params.load()).parse_args([
        "scan", "--schema", str(SNAPSHOT), "--db", str(tmp_path / "t.sqlite3"),
        "--collection", COLLECTION, "--c-max", "12000", "--hitrate-min", "1/2",
    ])
    deps = cli.Deps(
        transport=_failing, query_transport=_PriceQueries(FOREIGN_HISTORY, FOREIGN_ORDERBOOK)
    )
    job = cli.build_job(args, err=io.StringIO(), deps=deps)
    cli._run_job(job, NOW)
    assert calls == []
    cli._run_job(job, NOW, err=io.StringIO())
    assert len(calls) == 1


def test_step19c_serve_run_names_the_foreign_currency(tmp_path):
    """Der Lauf hinter `serve` (`ScanWork`) gibt seinen `err` weiter: derselbe Hinweis."""
    args = cli._build_parser(params.load()).parse_args([
        "scan", "--schema", str(SNAPSHOT), "--db", str(tmp_path / "t.sqlite3"),
        "--collection", COLLECTION, "--c-max", "12000", "--hitrate-min", "1/2",
    ])
    deps = cli.Deps(
        transport=_failing, query_transport=_PriceQueries(FOREIGN_HISTORY, FOREIGN_ORDERBOOK)
    )
    err = io.StringIO()
    job = cli.build_job(args, err=io.StringIO(), deps=deps)
    cli.ScanWork(job, _clock, err)()
    hints = [line for line in err.getvalue().splitlines()
             if line.startswith("Hinweis (v7.1 #21)")]
    assert len(hints) == 1
    assert f"Waehrung {FOREIGN_ID} statt {CURRENCY_ID}" in hints[0]
