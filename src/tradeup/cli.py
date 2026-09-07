"""Schritt 13b - CLI: Nutzerfluss Schritt 1 (Eingaben) und Schritt 5 (Anzeige).

Spezifikation: docs/PLAN.md "Nutzerfluss" (Schritte 1 und 5), 0.1 (`max_repeats`), 3.4
("Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App"), 3.5
(Markierung geteilter Listings), Anhang C (Bankroll-Warnung) und das Aenderungsprotokoll
v7.1 #20 (`item_nameid` nur aus der DB) und #23 (Query-Actions).

Plan-Wortlaut, der hier umgesetzt wird
======================================

Nutzerfluss Schritt 1:

    1. Eingabe:   C_max   Hoechstpreis je Contract (S, Gesamtkosten inkl. Churn)
                  HR_min  Mindest-Gewinnchance, Default 0.50
                  optional: Ziel-Wear, Rarity-Stufe, nur 10er / nur 5er, StatTrak ja/nein,
                            Bankroll (nur fuer Warnung, siehe Anhang C)

Nutzerfluss Schritt 5:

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

3.4: "Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

Anhang C: "Warnung in der App: `C_max > position_size x Bankroll` -> Hinweis, keine Sperre."

Umfang und Ausschluesse
=======================

Das Modul rechnet nichts nach: es liest Argumente, verdrahtet `schema`, `db`,
`steam_client`, `steam_listings` und `pipeline` und schreibt das Ergebnis. Es stellt selbst
keine Netzanfrage (kein Import von `urllib`, `http`, `socket`) und ruft kein `print`: alles
geht nach `out`/`err` (Entscheidung 10). Geld ist Cent als `int`, Wahrscheinlichkeiten und
Quoten sind `Fraction`, Floats bleiben Originaltext (CLAUDE.md). Jede Vorbelegung kommt aus
params.yaml; die einzigen Zahlen im Code sind die Exit-Codes 0-3 (Festlegung H) und die
strukturelle 1 (erster Input-Slot, erster Kandidat, eine Minute).

Signaturen
==========

    Deps(schema_path=None, db_path=None, transport=None, query_transport=None)
    main(argv, *, out, err, now=None, deps=None) -> int
    _console_main() -> int: Einstieg des Prozesses (`python -m tradeup.cli`, Skript
        `tradeup` aus pyproject `[project.scripts]`); verdrahtet nur `sys.argv`,
        `sys.stdout` und `sys.stderr` mit `main` und reicht den Exit-Code durch.
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Exit-Codes (Entscheidung 2, Festlegung H)
=========================================

    0  Treffer bzw. Befehl ausgefuehrt
    1  kein Kandidat (Nutzerfluss Schritt 4 hat alles gefiltert)
    2  Nutzerfehler (Argumente, unbekannte Collection, unbrauchbare `item_nameid`,
       unlesbarer `--schema`-Pfad, nicht zu oeffnende `--db`; Festlegung K)
    3  Datenfehler (`pipeline.UniverseTooLarge`, `schema.SchemaError`)

Entscheidungen des Teamleiters (verbindlich fuer Schritt 13b)
============================================================

1.  params.yaml traegt `position_size: 0.025` (Anhang C, "Positionsgroesse je Contract
    <= 2,5 % der Bankroll"). Der Wert steuert nur die Warnung, nie die Suche.
2.  API: `main(argv, *, out, err, now=None, deps=None) -> int`; `Deps` traegt vier Felder mit
    dem Default `None`: `None` heisst "aus den Argumenten" (Pfade) bzw. "echter Transport aus
    `steam_client.urllib_transport()` / `urllib_query_transport()`" (Netz).
3.  Unterbefehle: `scan`, `nameid add <market_hash_name> <id>`, `nameid list`.
4.  `scan`-Argumente, jede Vorbelegung aus params.yaml: `--c-max` (Cent, `c_max_default`),
    `--hitrate-min` (Bruch "1/2" oder Dezimal "0.5", `hitrate_min_default`), `--collection`
    (mehrfach, mindestens eine), `--wear` (mehrfach, `target_wears`), `--gold/--no-gold`
    (Default AUS - A1 laesst den 5er-Pfad nur im Paper-Trading zu; das weicht bewusst vom
    Default `include_gold=True` von `search.SearchRequest` ab), `--bankroll` (Cent,
    optional), `--db` (Default `:memory:`), `--schema` (Pflicht), `--json`.
5.  Textausgabe je Kandidat: Kopf (Collection, Ziel-Wear, Ziel-Outcome, Weg, Status,
    Contract, bei Gold der Paper-Trading-Hinweis), Inputs, Outcome-Tabelle, Kennzahlen und
    die Markierung geteilter Listings (3.5).
6.  `max_repeats` (0.1) = `min(verwertbare Listings der Input-Skins / n,
    V_30d(Ziel-Outcome) / repeat_divisor)` als `Fraction`; fehlt eines von beiden -> `None`.
7.  Abschnitt "nicht gescannt" (3.4) mit `skipped`, `budget_exhausted`, `requests_used`.
8.  Bankroll-Warnung nur bei gesetztem `--bankroll` und `c_max > position_size x bankroll`;
    Warnzeile auf `err`, kein Abbruch (Anhang C: "Hinweis, keine Sperre").
9.  Alter der Preisdaten: `db.get_cached(conn, "pricehistory", <Ziel-Outcome>)` ->
    `fetched_at`, Differenz zu `now` in ganzen Minuten; ohne Eintrag unbekannt.
10. Kein `print`; alles ueber `out`/`err`; keine Farben; `now` ist UTC-aware.

Festlegungen dieses Moduls (Gate-Test Schritt 13b, pessimistisch/deterministisch)
================================================================================

A.  Ausgabeformat: "Kandidaten: <n>", je Kandidat "Kandidat <i>:" mit Kopf- und
    Kennzahlzeilen um zwei und Listenzeilen um vier Leerzeichen eingerueckt; danach
    "Nicht gescannt (3.4):" mit je einer Zeile "  <market_hash_name>: <Grund>", dann
    "Budget aufgebraucht: ja|nein" und "Anfragen: <n>". Die Listenzeilen:

        Inputs:
          <i>  <skin_id>  float <text oder EM_DASH>  norm <wert> ODER Budget <wert>
               <preis> ct  Listing <id oder EM_DASH>
        Outcomes:
          <skin_id>  outFloat <wert oder float_unknown>  <Wear oder EM_DASH>  P(o) <p/q>
               sell <n> ct  effektiv <n> ct  <+/-n> ct

    (je eine Zeile; hier nur des Zeilenumbruchs wegen zweizeilig gezeigt)
B.  Fehlende Werte stehen als Geviertstrich (U+2014, `EM_DASH`) da, nie als 0: eine 0 waere
    eine Aussage. Betroffen: Float und Listing-Id eines A-Inputs, Wear eines Outcomes ohne
    Float-Range, `max_repeats`, Alter der Preisdaten, leere Menge geteilter Listings.
C.  Prozentangaben sind reine Anzeige (zwei Nachkommastellen); daneben steht immer der
    exakte Bruch. Gerechnet wird nur mit `Fraction` (CLAUDE.md).
D.  Gewinn/Verlust je Outcome = `effective_sell_cent - c_total_cent`, mit Vorzeichen.
E.  "verwertbare Listings der Input-Skins" (Entscheidung 6) = die aufgeloesten Listings im
    Universum (`universe.steam_listings`), deren `skin_id` unter den Input-Skins des
    Kandidaten ist; `n` = Zahl der Input-Slots. `V_30d(Ziel-Outcome)` =
    `universe.prices[(target_skin_id, target_wear)].volume_30d`; fehlt der Eintrag (jedes
    Gold-Outcome, denn `prices` fuehrt nur Skin-Ids), ist `max_repeats` unbekannt.
F.  Eine unbekannte Collection-Id (`pipeline` wirft `ValueError`) ist ein Nutzerfehler
    (Exit 2): der Nutzer hat sie eingetippt. Ein fehlerhafter Snapshot (`SchemaError`) und
    ein zu grosses Universum (`UniverseTooLarge`) sind Exit 3.
G.  `nameid list` gibt je Zeile "<market_hash_name>\t<item_nameid>", aufsteigend nach Name;
    ohne Eintrag bleibt `out` leer. `nameid add` schreibt `recorded_at = now.isoformat()`
    und haelt in `source` fest, dass die Id von Hand nachgetragen wurde (v7.1 #20).
H.  Exit-Codes 0-3 sind Protokoll, keine Stellschrauben; sie stehen als Literal im Modul.
I.  `pipeline.run_scan` wird ueber das Modulobjekt aufgerufen (wie `search` es mit
    `rules.validate_contract` haelt), damit die Verdrahtung pruefbar bleibt.
J.  Das Alter der Preisdaten ist direkt nach einem frischen Scan 0 Minuten: der
    `SteamClient` legt jede Antwort mit `fetched_at = now` in `api_cache` ab (v7.1 #21).
    Ein Fehlwert steht nur, wenn zum Ziel-Outcome gar kein Eintrag existiert.
K.  Pfade sind Eingaben: `OSError` (darunter `FileNotFoundError`) beim Lesen des Snapshots
    und `OSError`/`sqlite3.Error` beim Oeffnen der DB sind Nutzerfehler (Exit 2) mit dem
    Pfad in der Meldung - kein Traceback. Ist der Pfad dagegen lesbar und nur sein Inhalt
    unbrauchbar (`json.JSONDecodeError` bei kaputtem JSON, `UnicodeDecodeError` bei
    kaputter Kodierung), ist das ein Datenfehler: die CLI macht daraus einen `SchemaError`
    und meldet ihn mit dem Pfad als Exit 3 - wie jeder inhaltlich fehlerhafte Snapshot
    (Festlegung F).

Bekannte Einschraenkung (Schritt 13c)
=====================================

`--gold` fragt die Gold-Preise ab, kann aber bis Schritt 13c keinen Gold-Kandidaten
liefern, weil die Pipeline keine Covert-Inputs holt: `pipeline._plan` beschafft Listings nur
fuer Vorstufen bis `rarity_max_standard_input`. Der 5er-Pfad bekommt aus der Pipeline also
nie Input-Listings; die Anzeige eines Gold-Kandidaten ist hier trotzdem vollstaendig
umgesetzt (Paper-Trading-Hinweis nach A1, `float_unknown`, Float-Budget je Slot, 3.5).

Beruehrte Annahmen aus Anhang A: A1 (5er-Pfad nur Paper-Trading - deshalb `--gold`
standardmaessig aus und der Hinweis je Gold-Kandidat), A6 (`r` bleibt der pessimistische
Platzhalter aus params, den `pipeline` setzt), A7/A9 mittelbar ueber die Preise des Scans.
"""
from __future__ import annotations

import argparse
import json as json_lib
import sqlite3
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from typing import Any, TextIO

from tradeup import db, params, pipeline, search, steam_client, steam_listings, wear
from tradeup import schema as schema_pkg

EXIT_OK = 0
"""Treffer bzw. Befehl ausgefuehrt (Entscheidung 2, Festlegung H)."""

EXIT_NO_CANDIDATE = 1
"""Kein Kandidat: Nutzerfluss Schritt 4 hat alles gefiltert - kein Fehler."""

EXIT_USER_ERROR = 2
"""Nutzerfehler: Argumente, unbekannte Collection, unbrauchbare `item_nameid`."""

EXIT_DATA_ERROR = 3
"""Datenfehler: `pipeline.UniverseTooLarge` oder `schema.SchemaError` (Festlegung F)."""

EM_DASH = "—"
"""Fehlwert in der Anzeige (Festlegung B); nie eine 0 - eine 0 waere eine Aussage."""

FLOAT_UNKNOWN = "float_unknown"
"""2.3 v7.1 #19: Outcome ohne Float-Range - "`outFloat_o` entfaellt"."""

PAPER_TRADING_NOTE = "nur Paper-Trading (A1)"
"""A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading" - steht an jedem 5er-Kandidaten."""

NAMEID_SOURCE = "CLI nameid add (v7.1 #20, von Hand nachgetragen)"
"""Herkunft der `item_nameid` (Festlegung G); geparst wird sie nie."""

MEMORY_DB = ":memory:"
"""Vorbelegung von `--db`: ohne Angabe ueberlebt nichts den Lauf (Entscheidung 4)."""

COMMAND_SCAN = "scan"
"""Unterbefehl der Suche (Entscheidung 3)."""

COMMAND_NAMEID = "nameid"
"""Unterbefehl der `item_nameid`-Pflege (Entscheidung 3, v7.1 #20)."""

COMMAND_ADD = "add"
"""`nameid add <market_hash_name> <id>` (Festlegung G)."""

COMMAND_LIST = "list"
"""`nameid list` (Festlegung G)."""

_INDENT = "  "
"""Einrueckung der Kopf- und Kennzahlzeilen (Festlegung A)."""

_LIST_INDENT = "    "
"""Einrueckung der Listenzeilen unter "Inputs:" und "Outcomes:" (Festlegung A)."""

_SEP = "  "
"""Trennung der Felder innerhalb einer Listenzeile (Festlegung A)."""

_YES = "ja"
"""Anzeige von `budget_exhausted = True` (3.4)."""

_NO = "nein"
"""Anzeige von `budget_exhausted = False` (3.4)."""

_PERCENT_FORMAT = ".2%"
"""Anzeigeformat der Prozentangabe (Festlegung C); gerechnet wird mit `Fraction`."""

_PERCENT_SIGN = "%"
"""Zeichen, das das Format anhaengt - die Anzeige setzt ein Leerzeichen davor."""

_PERCENT_SPACED = " %"
"""Prozentzeichen mit Abstand, wie im Plan geschrieben."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren (CLAUDE.md)."""
    return params.load()


@dataclass(frozen=True)
class Deps:
    """Einspeisung von aussen (Entscheidung 2); `None` heisst "Vorgabe des Moduls".

    `schema_path`/`db_path` ersetzen die Argumente `--schema`/`--db`, `transport` und
    `query_transport` die echten Transporte aus `steam_client`. In Tests sind beide
    Transporte gesetzt - es geht kein Socket auf (tests/conftest.py).
    """

    schema_path: str | None = None
    db_path: str | None = None
    transport: Callable[[str], str] | None = None
    query_transport: Callable[[str], str] | None = None


class _UsageError(ValueError):
    """Nutzerfehler (Exit 2): falsche Argumente oder eine eingetippte Unbekannte."""


class _HelpRequest(Exception):
    """`-h`/`--help`: der Hilfetext geht nach `out`, der Lauf endet ohne Fehler."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


class _Parser(argparse.ArgumentParser):
    """`argparse`, das nichts selbst schreibt und den Prozess nicht beendet (Entscheidung 10).

    `error` wird zum `_UsageError` (Exit 2), `-h` zum `_HelpRequest`; geschrieben wird
    ausschliesslich in `main` und dort nur nach `out`/`err`.
    """

    def error(self, message: str) -> Any:
        raise _UsageError(f"{self.prog}: {message}")

    def exit(self, status: int = 0, message: str | None = None) -> Any:
        text = self.format_help() if message is None else message
        if status == EXIT_OK:
            raise _HelpRequest(text)
        raise _UsageError(text)

    def _print_message(self, message: str, file: Any = None) -> None:
        """Nichts direkt schreiben: die Stroeme kennt nur `main` (Entscheidung 10)."""


def _build_parser(p: dict[str, Any]) -> _Parser:
    """Argumente aus Nutzerfluss Schritt 1; jede Vorbelegung aus params (Entscheidung 4)."""
    parser = _Parser(prog="tradeup", description="CS2 Trade-up Scanner (docs/PLAN.md)")
    commands = parser.add_subparsers(
        dest="command", required=True, metavar=f"{{{COMMAND_SCAN},{COMMAND_NAMEID}}}"
    )

    scan = commands.add_parser(COMMAND_SCAN, help="Nutzerfluss 1-5: suchen und anzeigen")
    scan.add_argument("--schema", required=True, help="Snapshot der statischen Daten (1.1)")
    scan.add_argument("--db", default=MEMORY_DB, help="SQLite-Datei (1.2/1.3)")
    scan.add_argument(
        "--collection",
        action="append",
        required=True,
        help="Collection-Id des Universums (3.4); mehrfach angebbar",
    )
    scan.add_argument(
        "--c-max",
        dest="c_max",
        type=int,
        default=int(p["c_max_default"]),
        help="C_max je Contract in Cent (Nutzerfluss 1)",
    )
    scan.add_argument(
        "--hitrate-min",
        dest="hitrate_min",
        default=str(p["hitrate_min_default"]),
        help='HR_min als Bruch "1/2" oder Dezimal "0.5" (Nutzerfluss 1)',
    )
    scan.add_argument(
        "--wear",
        action="append",
        choices=tuple(wear.ORDER),
        help="Ziel-Wear (3.3); mehrfach angebbar, Vorbelegung `target_wears`",
    )
    scan.add_argument(
        "--gold",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="5er-Gold-Pfad einbeziehen (A1: nur Paper-Trading)",
    )
    scan.add_argument(
        "--bankroll",
        type=int,
        default=None,
        help="Bankroll in Cent, nur fuer die Warnung (Anhang C)",
    )
    scan.add_argument(
        "--json", dest="as_json", action="store_true", help="Ausgabe als JSON statt als Text"
    )

    nameid = commands.add_parser(COMMAND_NAMEID, help="item_nameid pflegen (v7.1 #20)")
    nameid_commands = nameid.add_subparsers(
        dest="nameid_command", required=True, metavar=f"{{{COMMAND_ADD},{COMMAND_LIST}}}"
    )
    add = nameid_commands.add_parser(COMMAND_ADD, help="item_nameid nachtragen")
    add.add_argument("market_hash_name", help="Market-Hash-Name des Items")
    add.add_argument("item_nameid", help="positive Steam-Id (nie geraten, nie geparst)")
    add.add_argument("--db", default=MEMORY_DB, help="SQLite-Datei (1.2)")
    known = nameid_commands.add_parser(COMMAND_LIST, help="bekannte item_nameids zeigen")
    known.add_argument("--db", default=MEMORY_DB, help="SQLite-Datei (1.2)")
    return parser


# --- Eingaben pruefen (Nutzerfluss Schritt 1) ---------------------------------------------------

def _fraction(text: str, option: str) -> Fraction:
    """HR_min exakt lesen: "1/2" und "0.5" sind dieselbe Zahl, nie ein float (CLAUDE.md)."""
    try:
        return Fraction(str(text))
    except (ValueError, ZeroDivisionError) as error:
        raise _UsageError(f"{option} ist keine Zahl: {text!r}") from error


def _positive_cent(value: int, option: str) -> int:
    """Betraege sind Cent als `int` und positiv; 0 waere kein Budget (Nutzerfluss 1)."""
    if value <= EXIT_OK:
        raise _UsageError(f"{option} muss ein positiver Betrag in Cent sein: {value}")
    return value


def _positive_id(text: str) -> int:
    """`item_nameid` ist eine positive Steam-Id (v7.1 #20); nichts wird geraten."""
    if not text.isdigit() or int(text) <= EXIT_OK:
        raise _UsageError(f"item_nameid muss eine positive Steam-Id sein: {text!r}")
    return int(text)


def _target_wears(chosen: Sequence[str] | None, p: dict[str, Any]) -> tuple[str, ...]:
    """Ziel-Wears der Eingabe, sonst `target_wears` aus params (Entscheidung 4)."""
    if chosen:
        return tuple(str(stage) for stage in chosen)
    return tuple(str(stage) for stage in p["target_wears"])


def _warn_bankroll(bankroll: int | None, c_max_cent: int, p: dict[str, Any], err: TextIO) -> None:
    """Anhang C: `C_max > position_size x Bankroll` -> Hinweis auf `err`, keine Sperre."""
    if bankroll is None:
        return
    _positive_cent(bankroll, "--bankroll")
    limit = Fraction(str(p["position_size"])) * bankroll
    if Fraction(c_max_cent) > limit:
        err.write(
            f"Hinweis (Anhang C): C_max {c_max_cent} ct liegt ueber der Positionsgroesse "
            f"{limit} ct der Bankroll {bankroll} ct - kein Abbruch\n"
        )


# --- Dateien oeffnen (Pfade sind Eingaben, also Nutzerfehler) -----------------------------------

def _load_schema(path: str) -> schema_pkg.Schema:
    """Snapshot lesen; ein unlesbarer Pfad ist ein Nutzerfehler, kein Traceback (Exit 2).

    Der Pfad kommt aus `--schema`, also vom Nutzer: fehlt die Datei oder ist sie nicht
    lesbar (`OSError`, darunter `FileNotFoundError`), meldet die App den Pfad (Exit 2,
    Festlegung K). Laesst sich die Datei oeffnen, ist aber ihr Inhalt unbrauchbar - kaputtes
    JSON (`json.JSONDecodeError`) oder kaputte Kodierung (`UnicodeDecodeError`) -, dann hat
    der Nutzer den Pfad richtig angegeben und die Daten sind falsch: das ist ein Datenfehler
    und geht als `SchemaError` denselben Weg wie jeder fehlerhafte Snapshot (Exit 3,
    Festlegung F). Beide Meldungen nennen den Pfad; ein Traceback erreicht den Nutzer nie.
    """
    try:
        return schema_pkg.load(path)
    except OSError as error:
        raise _UsageError(f"Snapshot nicht lesbar: {path}: {error}") from error
    except (json_lib.JSONDecodeError, UnicodeDecodeError) as error:
        raise schema_pkg.SchemaError(f"{path}: Snapshot ist kein lesbares JSON: {error}") from error


def _connect(path: str) -> sqlite3.Connection:
    """DB oeffnen; ein unerreichbarer Pfad aus `--db` ist ein Nutzerfehler (Exit 2)."""
    try:
        return db.connect(path)
    except (OSError, sqlite3.Error) as error:
        raise _UsageError(f"Datenbank nicht zu oeffnen: {path}: {error}") from error


# --- Verdrahtung des Scans (Nutzerfluss Schritte 2-4) -------------------------------------------

def _clock(now: datetime) -> Callable[[], datetime]:
    """Uhr der Clients: ein Scan hat genau einen Zeitpunkt (Entscheidung 10)."""

    def _at() -> datetime:
        return now

    return _at


def _clients(conn: Any, now: datetime, deps: Deps) -> pipeline.Clients:
    """Ein Budget je Scan (3.4), beide Clients auf derselben Verbindung (v7.1 #21).

    Ohne `deps` kommen die echten Transporte aus `steam_client` (Entscheidung 2); gebaut
    werden sie erst hier, also nie beim Import und nie bei einem Nutzerfehler.
    """
    transport = steam_client.urllib_transport() if deps.transport is None else deps.transport
    if deps.query_transport is None:
        query_transport = steam_client.urllib_query_transport()
    else:
        query_transport = deps.query_transport
    budget = steam_client.RequestBudget.from_params()
    clock = _clock(now)
    return pipeline.Clients(
        steam=steam_client.SteamClient(
            conn, transport, clock, budget, query_transport=query_transport
        ),
        listings=steam_listings.ListingsClient(
            conn, transport, clock, budget, query_transport=query_transport
        ),
        budget=budget,
    )


# --- Anzeige (Nutzerfluss Schritt 5) ------------------------------------------------------------

@dataclass(frozen=True)
class _View:
    """Ein Kandidat mit dem, was erst die Anzeige rechnet: `max_repeats` und Datenalter."""

    candidate: search.Candidate
    max_repeats: Fraction | None
    price_age_min: int | None


def _dash(value: Any) -> str:
    """Fehlwert als Geviertstrich (Festlegung B)."""
    return EM_DASH if value is None else str(value)


def _percent(value: Fraction) -> str:
    """Prozent als reine Anzeige neben dem exakten Bruch (Festlegung C)."""
    return format(float(value), _PERCENT_FORMAT).replace(_PERCENT_SIGN, _PERCENT_SPACED)


def _target_market_hash_name(candidate: search.Candidate, universe: search.Universe) -> str | None:
    """Market-Hash-Name des Ziel-Outcomes (Entscheidung 9); ohne Stammdaten unbekannt."""
    for outcome in candidate.outcomes:
        if outcome.skin_id == candidate.target_skin_id and outcome.gold_item is not None:
            return pipeline.gold_market_hash_name(outcome.gold_item, outcome.wear)
    skin = universe.skins.get(candidate.target_skin_id)
    if skin is None:
        return None
    stage = candidate.target_wear if candidate.target_wear in wear.ORDER else None
    return steam_client.market_hash_name(skin.name, stage, False, False)


def _price_age_min(
    candidate: search.Candidate, universe: search.Universe, conn: Any, now: datetime
) -> int | None:
    """Alter der Preisdaten in ganzen Minuten (Entscheidung 9, Festlegung J)."""
    name = _target_market_hash_name(candidate, universe)
    if name is None:
        return None
    cached = db.get_cached(conn, steam_client.ENDPOINT_PRICEHISTORY, name)
    if cached is None:
        return None
    fetched_at, _body = cached
    return (now - datetime.fromisoformat(fetched_at)) // timedelta(minutes=1)


def _max_repeats(
    candidate: search.Candidate, universe: search.Universe, p: dict[str, Any]
) -> Fraction | None:
    """0.1: `min(beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)` (Festlegung E)."""
    if not candidate.inputs:
        return None
    skin_ids = {entry.skin_id for entry in candidate.inputs}
    usable = sum(
        1
        for listing in universe.steam_listings
        if listing.skin_id in skin_ids and listing.float_text is not None
    )
    price = universe.prices.get((candidate.target_skin_id, candidate.target_wear))
    if price is None:
        return None
    return min(
        Fraction(usable, len(candidate.inputs)),
        Fraction(int(price.volume_30d), int(p["repeat_divisor"])),
    )


def _view(
    candidate: search.Candidate,
    universe: search.Universe,
    conn: Any,
    now: datetime,
    p: dict[str, Any],
) -> _View:
    """Alles, was die Anzeige eines Kandidaten ueber `search` hinaus braucht."""
    return _View(
        candidate=candidate,
        max_repeats=_max_repeats(candidate, universe, p),
        price_age_min=_price_age_min(candidate, universe, conn, now),
    )


def _norm_field(entry: search.CandidateInput, candidate: search.Candidate) -> str:
    """`norm_i` bei bekanntem Float, sonst das Float-Budget des offenen Slots (Schritt 5)."""
    if entry.norm is None:
        return f"Budget {_dash(candidate.float_budget_per_slot)}"
    return f"norm {entry.norm}"


def _input_line(slot: int, entry: search.CandidateInput, candidate: search.Candidate) -> str:
    """"die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing-Link"."""
    return (
        f"{_LIST_INDENT}{slot}{_SEP}{entry.skin_id}{_SEP}float {_dash(entry.float_text)}"
        f"{_SEP}{_norm_field(entry, candidate)}{_SEP}{entry.price_cent} ct"
        f"{_SEP}Listing {_dash(entry.listing_id)}"
    )


def _outcome_line(outcome: search.CandidateOutcome, c_total_cent: int) -> str:
    """"Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust" (Festlegung D)."""
    out_float = FLOAT_UNKNOWN if outcome.out_float is None else str(outcome.out_float)
    profit = outcome.effective_sell_cent - c_total_cent
    return (
        f"{_LIST_INDENT}{outcome.skin_id}{_SEP}outFloat {out_float}{_SEP}{_dash(outcome.wear)}"
        f"{_SEP}P(o) {outcome.prob}{_SEP}sell {outcome.sell_cent} ct"
        f"{_SEP}effektiv {outcome.effective_sell_cent} ct{_SEP}{profit:+d} ct"
    )


def _shared_text(listing_ids: Iterable[str]) -> str:
    """3.5: Markierung geteilter Listings; die leere Menge ist ein Fehlwert (Festlegung B)."""
    shared = sorted(listing_ids)
    return _SEP.join(shared) if shared else EM_DASH


def _price_age_text(minutes: int | None) -> str:
    """Alter der Preisdaten in Minuten; ohne Cache-Eintrag ein Fehlwert (Festlegung B/J)."""
    return EM_DASH if minutes is None else f"{minutes} min alt"


def _candidate_lines(view: _View) -> list[str]:
    """Kopf, Inputs, Outcome-Tabelle, Kennzahlen und 3.5 eines Kandidaten (Festlegung A)."""
    candidate = view.candidate
    value = candidate.valuation
    lines = [
        f"{_INDENT}Collection: {candidate.collection}",
        f"{_INDENT}Ziel-Wear: {candidate.target_wear}",
        f"{_INDENT}Ziel-Outcome: {candidate.target_skin_id}",
        f"{_INDENT}Weg: {candidate.way}",
        f"{_INDENT}Status: {candidate.status}",
        f"{_INDENT}Contract: {candidate.contract_type}",
    ]
    if candidate.paper_trading_only:
        lines.append(f"{_INDENT}Hinweis: {PAPER_TRADING_NOTE}")
    lines.append(f"{_INDENT}Inputs:")
    lines.extend(
        _input_line(slot, entry, candidate)
        for slot, entry in enumerate(candidate.inputs, start=1)
    )
    lines.append(f"{_INDENT}Outcomes:")
    lines.extend(_outcome_line(outcome, value.c_total_cent) for outcome in candidate.outcomes)
    lines.extend(
        [
            f"{_INDENT}C_in: {value.c_in_cent} ct",
            f"{_INDENT}churn_cost: {value.churn_cost_cent} ct",
            f"{_INDENT}C_total: {value.c_total_cent} ct",
            f"{_INDENT}EV: {value.ev_cent} ct ({value.ev_exact})",
            f"{_INDENT}ROI: {value.roi} ({_percent(value.roi)})",
            f"{_INDENT}HitRate: {value.hitrate} ({_percent(value.hitrate)})",
            f"{_INDENT}T_beschaffung: {candidate.t_days} Tage",
            f"{_INDENT}max_repeats: {_dash(view.max_repeats)}",
            f"{_INDENT}Preisdaten: {_price_age_text(view.price_age_min)}",
            f"{_INDENT}Geteilte Listings: {_shared_text(candidate.shared_listing_ids)}",
        ]
    )
    return lines


def _write_text(out: TextIO, scan: pipeline.ScanResult, views: Sequence[_View]) -> None:
    """Nutzerfluss Schritt 5 als Text, danach der Abschnitt aus 3.4 (Entscheidung 7)."""
    lines = [f"Kandidaten: {len(views)}"]
    for index, view in enumerate(views, start=1):
        lines.append(f"Kandidat {index}:")
        lines.extend(_candidate_lines(view))
    lines.append("Nicht gescannt (3.4):")
    lines.extend(f"{_INDENT}{name}: {reason}" for name, reason in scan.build.skipped)
    lines.append(f"Budget aufgebraucht: {_YES if scan.build.budget_exhausted else _NO}")
    lines.append(f"Anfragen: {scan.build.requests_used}")
    out.write("\n".join(lines))
    out.write("\n")


def _json_input(entry: search.CandidateInput) -> dict[str, Any]:
    """Ein Input-Slot als JSON: Float bleibt Originaltext, Preis ist Cent (CLAUDE.md)."""
    return {
        "listing_id": entry.listing_id,
        "marketplace": entry.marketplace,
        "skin_id": entry.skin_id,
        "float": entry.float_text,
        "norm": entry.norm,
        "price_cent": entry.price_cent,
    }


def _json_outcome(outcome: search.CandidateOutcome, c_total_cent: int) -> dict[str, Any]:
    """Eine Outcome-Zeile als JSON; Brueche als "p/q" (CLAUDE.md)."""
    return {
        "skin_id": outcome.skin_id,
        "out_float": outcome.out_float,
        "wear": outcome.wear,
        "prob": str(outcome.prob),
        "sell_cent": outcome.sell_cent,
        "discount": str(outcome.discount),
        "effective_sell_cent": outcome.effective_sell_cent,
        "profit_cent": outcome.effective_sell_cent - c_total_cent,
    }


def _json_candidate(view: _View) -> dict[str, Any]:
    """Ein Kandidat als JSON: dieselben Daten wie die Textanzeige (Entscheidung 4/7)."""
    candidate = view.candidate
    value = candidate.valuation
    return {
        "collection": candidate.collection,
        "target_wear": candidate.target_wear,
        "target_skin_id": candidate.target_skin_id,
        "way": candidate.way,
        "status": candidate.status,
        "contract_type": candidate.contract_type,
        "paper_trading_only": candidate.paper_trading_only,
        "inputs": [_json_input(entry) for entry in candidate.inputs],
        "outcomes": [
            _json_outcome(outcome, value.c_total_cent) for outcome in candidate.outcomes
        ],
        "float_budget_per_slot": candidate.float_budget_per_slot,
        "c_in_cent": value.c_in_cent,
        "churn_cost_cent": value.churn_cost_cent,
        "c_total_cent": value.c_total_cent,
        "ev_cent": value.ev_cent,
        "ev_exact": str(value.ev_exact),
        "roi": str(value.roi),
        "hitrate": str(value.hitrate),
        "t_days": str(candidate.t_days),
        "max_repeats": None if view.max_repeats is None else str(view.max_repeats),
        "price_age_min": view.price_age_min,
        "shared_listing_ids": sorted(candidate.shared_listing_ids),
    }


def _write_json(out: TextIO, scan: pipeline.ScanResult, views: Sequence[_View]) -> None:
    """Dieselben Daten als JSON; Geld bleibt `int`, Brueche werden Text (CLAUDE.md)."""
    payload = {
        "candidates": [_json_candidate(view) for view in views],
        "skipped": [
            {"market_hash_name": name, "reason": reason} for name, reason in scan.build.skipped
        ],
        "budget_exhausted": scan.build.budget_exhausted,
        "requests_used": scan.build.requests_used,
    }
    json_lib.dump(payload, out, ensure_ascii=False)
    out.write("\n")


# --- Unterbefehle -------------------------------------------------------------------------------

def _scan(args: argparse.Namespace, *, out: TextIO, err: TextIO, now: datetime, deps: Deps) -> int:
    """Nutzerfluss 1-5: Eingaben pruefen, Universum scannen (13a), Ergebnis anzeigen."""
    p = _params()
    c_max_cent = _positive_cent(args.c_max, "--c-max")
    hitrate_min = _fraction(args.hitrate_min, "--hitrate-min")
    wears = _target_wears(args.wear, p)
    _warn_bankroll(args.bankroll, c_max_cent, p, err)
    loaded = _load_schema(args.schema if deps.schema_path is None else deps.schema_path)
    conn = _connect(args.db if deps.db_path is None else deps.db_path)
    try:
        request = search.SearchRequest(
            c_max_cent=c_max_cent,
            hitrate_min=hitrate_min,
            target_wears=wears,
            include_gold=args.gold,
        )
        clients = _clients(conn, now, deps)
        try:
            scan = pipeline.run_scan(loaded, tuple(args.collection), request, clients, now)
        except pipeline.UniverseTooLarge:
            raise
        except ValueError as error:
            raise _UsageError(str(error)) from error
        views = [
            _view(candidate, scan.build.universe, conn, now, p)
            for candidate in scan.result.candidates
        ]
        if args.as_json:
            _write_json(out, scan, views)
        else:
            _write_text(out, scan, views)
    finally:
        conn.close()
    return EXIT_OK if views else EXIT_NO_CANDIDATE


def _nameid(args: argparse.Namespace, *, out: TextIO, now: datetime, deps: Deps) -> int:
    """v7.1 #20: `item_nameid` nachtragen oder zeigen - nur DB, kein Netz (Entscheidung 3)."""
    conn = _connect(args.db if deps.db_path is None else deps.db_path)
    try:
        if args.nameid_command == COMMAND_ADD:
            db.set_item_nameid(
                conn,
                args.market_hash_name,
                _positive_id(args.item_nameid),
                now.isoformat(),
                NAMEID_SOURCE,
            )
        else:
            rows = conn.execute(
                "SELECT market_hash_name, item_nameid FROM item_nameids "
                "ORDER BY market_hash_name"
            ).fetchall()
            out.writelines(
                f"{row['market_hash_name']}\t{row['item_nameid']}\n" for row in rows
            )
    finally:
        conn.close()
    return EXIT_OK


def main(
    argv: Sequence[str],
    *,
    out: TextIO,
    err: TextIO,
    now: datetime | None = None,
    deps: Deps | None = None,
) -> int:
    """Einstieg der App (Entscheidung 2); schreibt nur nach `out`/`err`, nie mit `print`."""
    moment = datetime.now(UTC) if now is None else now
    settings = Deps() if deps is None else deps
    try:
        args = _build_parser(_params()).parse_args(list(argv))
        if args.command == COMMAND_SCAN:
            return _scan(args, out=out, err=err, now=moment, deps=settings)
        return _nameid(args, out=out, now=moment, deps=settings)
    except _HelpRequest as request:
        out.write(request.text)
        return EXIT_OK
    except (pipeline.UniverseTooLarge, schema_pkg.SchemaError) as error:
        err.write(f"{error}\n")
        return EXIT_DATA_ERROR
    except _UsageError as error:
        err.write(f"{error}\n")
        return EXIT_USER_ERROR


def _console_main() -> int:
    """Einstieg der Kommandozeile: `python -m tradeup.cli` und das Skript `tradeup`.

    Verdrahtet nur die Stroeme des Prozesses mit `main` (Entscheidung 10) und gibt deren
    Exit-Code weiter; entschieden wird hier nichts.
    """
    return main(sys.argv[1:], out=sys.stdout, err=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(_console_main())
