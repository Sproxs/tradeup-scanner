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
keine Netzanfrage und ruft kein `print`: alles geht nach `out`/`err` (Entscheidung 10). Das
eine Socket des Programms gehoert `webapp.serve` (14b Entscheidung 1). Seit `cli` in 14d5
`webapp` importiert, haengen `http.server` und `urllib.parse` mittelbar mit drin; der frueher
hier stehende Satz "kein Import von `urllib`, `http`, `socket`" versprach darum mehr, als
`test_step13b_module_writes_only_to_the_given_streams` haelt - der prueft die **direkten**
Importe. Geld ist Cent als `int`, Wahrscheinlichkeiten und Quoten sind `Fraction`, Floats
bleiben Originaltext (CLAUDE.md). Jede Vorbelegung kommt aus
params.yaml; die einzigen Zahlen im Code sind die Exit-Codes 0-3 (Festlegung H) und die
strukturelle 1 (erster Input-Slot, erster Kandidat, eine Minute).

Signaturen
==========

    Deps(schema_path=None, db_path=None, transport=None, query_transport=None)
    main(argv, *, out, err, now=None, deps=None) -> int
    ScanJob(schema, collection_ids, request, db_path, deps): ein zusammengebauter Scan
    build_job(args, *, err, deps) -> ScanJob: der eine Zusammenbau (14d5 E1)
    ScanWork(job, clock, err): `__call__() -> viewmodel.ScanView` ist die Arbeit des Halters,
        `progress() -> runner.ScanProgress | None` seine Fortschrittsquelle
    _run_job(job, now, *, on_budget=None, on_view=None, err=None) -> viewmodel.ScanView: ein
        Lauf mit seiner eigenen Verbindung; mit `err` meldet er fremde Waehrung (19c)
    _serve(args, *, out, err, clock, deps) -> int: der Einstiegspunkt der Weboberflaeche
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

Gold-Kandidaten (seit Schritt 13c)
==================================

`--gold` fragt die Preise des Gold-Pools ab und seit Schritt 13c auch die Covert-Inputs
(Listings und Orderbuecher der Rarity `rarity_gold_input`, `pipeline._fetch_gold_listings`).
Ein Gold-Kandidat entsteht damit End-to-End; die Anzeige bleibt unveraendert
(Paper-Trading-Hinweis nach A1, `float_unknown`, Float-Budget je Slot, 3.5).

Anzeigemodell (seit Schritt 14a)
================================

`max_repeats` (Entscheidung 6, Festlegung E), das Alter der Preisdaten (Entscheidung 9,
Festlegung J), der Ziel-Outcome-Name, die Fehlwerte (Festlegung B: `EM_DASH`,
`FLOAT_UNKNOWN`, der Paper-Trading-Hinweis) und das JSON-Dokument (`--json`) stehen jetzt in
`tradeup.viewmodel`; `cli.py` holt sie ueber `viewmodel.build(scan, request, now, conn)`.
Die Textausgabe bleibt hier und formatiert weiter selbst: sie ist das englische Format der
Kommandozeile ("13.67 %"), das Modell das deutsche der Weboberflaeche ("13,67 %") - zwei
Zielformate, zwei Formatierer (14a Festlegung G).

Stufe des Preisalters (seit Schritt 14c5)
=========================================

Das Alter der Preisdaten (Entscheidung 9, Festlegung J) wird nicht nur genannt, sondern
bewertet (v7.1 #24). Traegt der Kandidat eine Stufe, folgt unmittelbar hinter
`Preisdaten: <Alter>` die Zeile `Preisalter: <Satz>` mit dem Wortlaut aus
`viewmodel.PRICE_AGE_MESSAGES` - genau dort, weil die Stufe dieses eine Alter bewertet; am
Ende des Blocks muesste der Leser zwischen Aussage und Bewertung hin und her springen. Der
Paper-Trading-Hinweis bleibt, wo er steht: er gehoert zum Kandidaten als Ganzem, nicht zu
einer einzelnen Kennzahl. Unterhalb der ersten Schwelle und ohne Cache-Eintrag entsteht keine
Zeile - dann ist die Textausgabe Zeichen fuer Zeichen die von vor 14c5. Die zwei Schwellen
stehen in params.yaml und werden in `viewmodel.build` angewandt; die CLI haelt kein Alter
gegen eine Zahl.

Das Etikett `Preisalter:` gehoert der Zeile und nicht dem Satz: der Wortlaut beginnt selbst
mit "Hinweis:" bzw. "Warnung:", und `paper_trading_only` schreibt hier schon eine Zeile
"Hinweis: ...". Ohne eigenes Etikett truege ein Gold-Kandidat mit altem Preis zwei Zeilen
mit demselben Etikett - gegen die Lesekonvention `<Etikett>: <Wert>` aus 13b (Festlegung A).
Geaendert wird deshalb die Zeile, nicht der Satz: den sagt das Detail der Weboberflaeche
Zeichen fuer Zeichen genauso.

Der Wortlaut liegt im Modell und nicht hier, weil das Detail der Weboberflaeche denselben Satz
sagt (`web/detail.py`); zweimal geschrieben liefe er auseinander. `--json` bleibt feldgleich
und wertgleich (Vertrag aus 13b): die Stufe kommt nicht in das Dokument. Ein maschineller
Leser nimmt ohnehin `--json` - dort steht `price_age_min`, und mit `price_age_notice_min` und
`price_age_warn_min` aus params.yaml ist die Stufe daraus abzuleiten. Die Textausgabe hat
keine Metadaten und bekommt fuer die Stufe auch keine.

Der eine Zusammenbau und der Server (seit Schritt 14d5)
=======================================================

`scan` und `serve` bauen denselben Scan, und zwar an derselben Stelle: `build_job` prueft die
Eingaben aus Nutzerfluss 1, liest den Snapshot, schreibt die Bankroll-Warnung (Anhang C) und
gibt einen `ScanJob`; `_run_job` fuehrt ihn genau einmal aus. Zwei Zusammenbauten liefen
irgendwann auseinander, und dann waere nicht mehr zu sagen, was ein Scan ist (14d5 E1). Dass
der Umbau am Verhalten von `scan` nichts geaendert hat, steht in `tests/test_step13b_cli.py`
und in der Golden-Fixture `tests/fixtures/step14c5_cli_text_ohne_stufe.json`: beide sind dabei
unveraendert geblieben.

`serve` haengt denselben `ScanJob` als `ScanWork` an den Halter aus `runner.py`, laedt vor dem
Start den letzten Scan (`scanstore.load`) und legt nach jedem fertigen Lauf den neuen ab
(`scanstore.save`). Scheitert das Speichern, bleibt der Lauf fertig: das Ergebnis liegt im
Halter und ist gut, nur seine Ablage misslang - der Fehlschlag geht laut nach `err` und
verwirft nichts. Jeder Lauf bekommt ein frisches Budget (3.4: das Budget gilt je Scan) und
oeffnet seine eigene Verbindung: `sqlite3` prueft die Fadenzugehoerigkeit, und der Scan laeuft
in einem anderen Faden als der Start und als jede Anfrage (14d5 E4). Eine Anfrage fasst gar
keine Verbindung an - gerendert wird das fertige Anzeigemodell aus dem Halter.

Die Bankroll-Warnung (Anhang C) haengt am Zusammenbau und erscheint darum auch beim
Serverstart auf `err`. Dass dieselbe Warnung spaeter zusaetzlich auf der Seite steht (Schritt
14e, Eingabemaske), ist keine Doppelung aus Versehen: die Zeile auf `err` gilt dem Betreiber,
der den Server mit `--bankroll` startet, die Zeile auf der Seite dem Nutzer, der die Maske
ausfuellt.

`--db :memory:` lehnt `serve` ab (Exit 2, `MEMORY_DB_REFUSED`). Der Server lebt vom
Ueberdauern: eine Datenbank im Arbeitsspeicher stirbt mit ihrer Verbindung, also bekaeme jeder
Lauf eine eigene leere Datenbank - kein Cache ueber Laeufe hinweg, und der letzte Scan waere
nach jedem Lauf wieder weg. Ein Modus, der richtig aussieht und alles vergisst, ist schlimmer
als eine Nachfrage. Eine eigene Vorbelegung fuer `serve` gibt es deshalb nicht: einen
Dateipfad zu erfinden hiesse raten. Das Argument `--db` selbst bleibt das von `scan`, mit
derselben Vorbelegung - geprueft wird es nur zusaetzlich.

Beruehrte Annahmen aus Anhang A: A1 (5er-Pfad nur Paper-Trading - deshalb `--gold`
standardmaessig aus und der Hinweis je Gold-Kandidat), A6 (`r` bleibt der pessimistische
Platzhalter aus params, den `pipeline` setzt), A7/A9 mittelbar ueber die Preise des Scans.
"""
from __future__ import annotations

import argparse
import json as json_lib
import sqlite3
import sys
import threading
import traceback
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from typing import Any, TextIO

from tradeup import (
    db,
    params,
    pipeline,
    runner,
    scanstore,
    search,
    steam_client,
    steam_listings,
    viewmodel,
    wear,
    webapp,
)
from tradeup import schema as schema_pkg

EXIT_OK = 0
"""Treffer bzw. Befehl ausgefuehrt (Entscheidung 2, Festlegung H)."""

EXIT_NO_CANDIDATE = 1
"""Kein Kandidat: Nutzerfluss Schritt 4 hat alles gefiltert - kein Fehler."""

EXIT_USER_ERROR = 2
"""Nutzerfehler: Argumente, unbekannte Collection, unbrauchbare `item_nameid`."""

EXIT_DATA_ERROR = 3
"""Datenfehler: `pipeline.UniverseTooLarge` oder `schema.SchemaError` (Festlegung F)."""

NAMEID_SOURCE = "CLI nameid add (v7.1 #20, von Hand nachgetragen)"
"""Herkunft der `item_nameid` (Festlegung G); geparst wird sie nie."""

MEMORY_DB = ":memory:"
"""Vorbelegung von `--db`: ohne Angabe ueberlebt nichts den Lauf (Entscheidung 4)."""

COMMAND_SCAN = "scan"
"""Unterbefehl der Suche (Entscheidung 3)."""

COMMAND_SERVE = "serve"
"""Unterbefehl der Weboberflaeche (14d5): derselbe Scan, nur im Browser statt auf der Konsole."""

MEMORY_DB_REFUSED = (
    f"{COMMAND_SERVE}: --db {MEMORY_DB} haelt nichts fest. Eine Datenbank im Arbeitsspeicher "
    "stirbt mit ihrer Verbindung: jeder Lauf faende eine eigene leere Datenbank vor (kein "
    "Cache ueber Laeufe hinweg), und der letzte Scan waere nach jedem Lauf wieder weg. Der "
    "Server lebt vom Ueberdauern - bitte einen Dateipfad angeben."
)
"""Warum `serve` `:memory:` ablehnt (Exit 2); geraten wird kein Pfad an seiner Stelle."""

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


def _add_scan_arguments(parser: _Parser, p: dict[str, Any]) -> None:
    """Die Eingaben aus Nutzerfluss Schritt 1; jede Vorbelegung aus params (Entscheidung 4).

    `scan` und `serve` fragen dasselbe ab (14d5 E1): wer den Scan ueber den Browser startet,
    gibt nichts anderes an als auf der Konsole. Zwei Argumentlisten liefen auseinander, und
    dann waere `--c-max` auf zwei Wegen zweierlei.
    """
    parser.add_argument("--schema", required=True, help="Snapshot der statischen Daten (1.1)")
    parser.add_argument("--db", default=MEMORY_DB, help="SQLite-Datei (1.2/1.3)")
    parser.add_argument(
        "--collection",
        action="append",
        required=True,
        help="Collection-Id des Universums (3.4); mehrfach angebbar",
    )
    parser.add_argument(
        "--c-max",
        dest="c_max",
        type=int,
        default=int(p["c_max_default"]),
        help="C_max je Contract in Cent (Nutzerfluss 1)",
    )
    parser.add_argument(
        "--hitrate-min",
        dest="hitrate_min",
        default=str(p["hitrate_min_default"]),
        help='HR_min als Bruch "1/2" oder Dezimal "0.5" (Nutzerfluss 1)',
    )
    parser.add_argument(
        "--wear",
        action="append",
        choices=tuple(wear.ORDER),
        help="Ziel-Wear (3.3); mehrfach angebbar, Vorbelegung `target_wears`",
    )
    parser.add_argument(
        "--gold",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="5er-Gold-Pfad einbeziehen (A1: nur Paper-Trading)",
    )
    parser.add_argument(
        "--bankroll",
        type=int,
        default=None,
        help="Bankroll in Cent, nur fuer die Warnung (Anhang C)",
    )


def _build_parser(p: dict[str, Any]) -> _Parser:
    """Argumente aus Nutzerfluss Schritt 1; jede Vorbelegung aus params (Entscheidung 4)."""
    parser = _Parser(prog="tradeup", description="CS2 Trade-up Scanner (docs/PLAN.md)")
    commands = parser.add_subparsers(
        dest="command",
        required=True,
        metavar=f"{{{COMMAND_SCAN},{COMMAND_SERVE},{COMMAND_NAMEID}}}",
    )

    scan = commands.add_parser(COMMAND_SCAN, help="Nutzerfluss 1-5: suchen und anzeigen")
    _add_scan_arguments(scan, p)
    scan.add_argument(
        "--json", dest="as_json", action="store_true", help="Ausgabe als JSON statt als Text"
    )

    serve = commands.add_parser(COMMAND_SERVE, help="Nutzerfluss 1-5 im Browser (14d5)")
    _add_scan_arguments(serve, p)
    serve.add_argument(
        "--host", default=str(p["web_host"]), help="Adresse der Weboberflaeche (`web_host`)"
    )
    serve.add_argument(
        "--port", type=int, default=int(p["web_port"]), help="Port der Weboberflaeche (`web_port`)"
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


def _warn_foreign_currency(clients: pipeline.Clients, err: TextIO) -> None:
    """Schritt 19c: Antworten in fremder Waehrung melden statt sie stumm zu verwerfen.

    Ohne Login waehlt Steam die Waehrung nach dem Land der IP-Adresse; aus einer Umgebung im
    Ausland kommt dann alles z. B. in USD. Die Clients verwerfen solche Antworten (Festlegung 24
    bzw. Entscheidung 7) - umgerechnet wird nie, das waere geraten. Die Anzeige sagte bisher
    nur "kein Preis"/"kein Orderbuch"; dieser Hinweis nennt den eigentlichen Grund.
    """
    seen = {**clients.steam.foreign_currency, **clients.listings.foreign_currency}
    if not seen:
        return
    received = ", ".join(str(currency) for currency in sorted(set(seen.values())))
    expected = int(_params()["steam_currency_id"])
    err.write(
        f"Hinweis (v7.1 #21): Steam hat {len(seen)} Antwort(en) in Waehrung {received} statt "
        f"{expected} (steam_currency_id) geliefert - verworfen, umgerechnet wird nichts. "
        "Ohne Login waehlt Steam die Waehrung nach dem Land der IP-Adresse.\n"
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


def _db_path(args: argparse.Namespace, deps: Deps) -> str:
    """Der wirksame Pfad der Datenbank: `--db`, sofern `deps` ihn nicht ersetzt (Entscheidung 2)."""
    return args.db if deps.db_path is None else deps.db_path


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


# --- Der eine Zusammenbau und der eine Lauf (14d5 E1 bis E4) -----------------------------------

@dataclass(frozen=True)
class ScanJob:
    """Ein zusammengebauter Scan: alles, was ein Lauf braucht, und nichts, was ihn ausfuehrt.

    Der Auftrag ist unveraenderlich und haelt keine Verbindung: dieselbe Beschreibung laesst
    sich beliebig oft ausfuehren (der Server tut genau das), und jeder Lauf oeffnet seine
    eigene Verbindung zu `db_path` (14d5 E4). `deps` reist mit, weil erst der Lauf die
    Transporte baut - nie beim Zusammenbau und nie beim Import.
    """

    schema: schema_pkg.Schema
    collection_ids: tuple[str, ...]
    request: search.SearchRequest
    db_path: str
    deps: Deps


def build_job(args: argparse.Namespace, *, err: TextIO, deps: Deps) -> ScanJob:
    """Nutzerfluss Schritt 1: Eingaben pruefen, Snapshot lesen, Anfrage bauen (14d5 E1).

    Der eine Ort, an dem aus Argumenten ein Scan wird - `scan` und `serve` gehen beide hier
    durch. Ein zweiter Zusammenbau waere eine zweite Wahrheit darueber, was ein Scan ist.

    Die Reihenfolge ist die von 13b und bleibt es: erst die Zahlen (Exit 2, ohne dass eine
    Datei angefasst wird), dann die Bankroll-Warnung (Anhang C: Hinweis, keine Sperre), dann
    der Snapshot. Die Datenbank wird hier **nicht** geoeffnet: sie gehoert dem Lauf.
    """
    p = _params()
    c_max_cent = _positive_cent(args.c_max, "--c-max")
    hitrate_min = _fraction(args.hitrate_min, "--hitrate-min")
    wears = _target_wears(args.wear, p)
    _warn_bankroll(args.bankroll, c_max_cent, p, err)
    loaded = _load_schema(args.schema if deps.schema_path is None else deps.schema_path)
    return ScanJob(
        schema=loaded,
        collection_ids=tuple(args.collection),
        request=search.SearchRequest(
            c_max_cent=c_max_cent,
            hitrate_min=hitrate_min,
            target_wears=wears,
            include_gold=args.gold,
        ),
        db_path=_db_path(args, deps),
        deps=deps,
    )


_job = build_job
"""Der Name, unter dem die Aufrufstellen den Zusammenbau erreichen (14d5 E1).

Beide Unterbefehle rufen `_job(...)` und nicht `build_job(...)`, damit **eine** Stelle
auszutauschen genuegt, wenn ein Test den Zusammenbau beobachten will
(`test_step14d5_scan_and_serve_build_the_same_job`). Es ist dasselbe Objekt: `build_job` ist
der Name nach aussen, `_job` der Weg dorthin.
"""


def _run_job(
    job: ScanJob,
    now: datetime,
    *,
    on_budget: Callable[[steam_client.RequestBudget], None] | None = None,
    on_view: Callable[[sqlite3.Connection, viewmodel.ScanView], None] | None = None,
    err: TextIO | None = None,
) -> viewmodel.ScanView:
    """Nutzerfluss 2-5: ein Lauf des Auftrags, mit seiner eigenen Verbindung (14d5 E4).

    Die Verbindung wird hier geoeffnet und hier geschlossen; sie wandert nie in einen anderen
    Faden (`sqlite3` prueft das, und `db.connect` schaltet die Pruefung nicht ab). Das Budget
    entsteht in `_clients` und damit je Lauf frisch (3.4: das Budget gilt je Scan) -
    `on_budget` reicht es weiter, solange der Lauf noch unterwegs ist, damit ein Zuschauer den
    Fortschritt dieses Laufs sehen kann. `on_view` bekommt das fertige Modell, **bevor** die
    Verbindung zugeht: wer es ablegen will, braucht sie dafuer. Mit `err` geht der Hinweis
    auf Antworten in fremder Waehrung dorthin (19c); ohne `err` bleibt der Lauf stumm wie vorher.
    """
    conn = _connect(job.db_path)
    try:
        clients = _clients(conn, now, job.deps)
        if on_budget is not None:
            on_budget(clients.budget)
        try:
            scan = pipeline.run_scan(job.schema, job.collection_ids, job.request, clients, now)
        except pipeline.UniverseTooLarge:
            raise
        except ValueError as error:
            raise _UsageError(str(error)) from error
        if err is not None:
            _warn_foreign_currency(clients, err)
        view = viewmodel.build(scan, job.request, now, conn)
        if on_view is not None:
            on_view(conn, view)
        return view
    finally:
        conn.close()


class ScanWork:
    """Die Arbeit des Halters (`runner.ScanRunner`) und seine Fortschrittsquelle (14d5 E2, E3).

    Ein Aufruf ist ein Lauf des Auftrags: frisches Budget, eigene Verbindung, und am Ende der
    Stand im Speicher (`scanstore.save`). Gescheitert ist ein Lauf nur, wenn der Scan selbst
    scheitert - eine misslungene Ablage verwirft nichts, sie geht laut nach `err` (E3).
    """

    def __init__(self, job: ScanJob, clock: Callable[[], datetime], err: TextIO) -> None:
        self._job = job
        self._clock = clock
        self._err = err
        self._lock = threading.Lock()
        self._budget: steam_client.RequestBudget | None = None

    def __call__(self) -> viewmodel.ScanView:
        """Ein Lauf; sein Ergebnis geht an den Halter und in den Speicher (E3).

        Das Budget wird am Anfang **und** im `finally` am Ende geloescht: die Quelle zeigt auf
        das Budget des laufenden Laufs (E2), und zwischen zwei Laeufen laeuft keiner. Ohne das
        `finally` stuende dort noch das Budget des vorigen Laufs, und dass das heute niemandem
        auffaellt, laege allein daran, dass `runner` den Fortschritt nur bei `SCAN_RUNNING`
        abfragt - eine Eigenschaft eines **anderen** Moduls (14d5 Nacharbeit F2).
        """
        self._set_budget(None)
        try:
            return _run_job(
                self._job,
                self._clock(),
                on_budget=self._set_budget,
                on_view=self._store,
                err=self._err,
            )
        finally:
            self._set_budget(None)

    def progress(self) -> runner.ScanProgress | None:
        """Der Verbrauch des laufenden Laufs gegen seinen Nenner; ohne Lauf unbekannt (D6).

        Vor dem ersten Lauf, zwischen zwei Laeufen und in der Spanne, bevor ein Lauf sein
        Budget hat, ist die Antwort `None` - "wir wissen es nicht" und nie eine geratene 0
        (CLAUDE.md).
        """
        with self._lock:
            budget = self._budget
        if budget is None:
            return None
        return runner.ScanProgress(used=budget.limit - budget.remaining, limit=budget.limit)

    def _set_budget(self, budget: steam_client.RequestBudget | None) -> None:
        """Das Budget des laufenden Laufs merken; `None` heisst "gerade keines" (E2).

        Geschrieben wird im Scanfaden, gelesen im Anfragefaden - darum das Schloss, aus
        demselben Grund wie in `runner.py` (D1). Es schuetzt einen Schnappschuss fuer die
        Anzeige: der darf hinterherhinken, an ihm haengt keine Entscheidung, und das Lesen
        eines `int` ist unter CPython ohnehin unteilbar. Ohne echten Faden laesst sich diese
        Stelle nicht pruefen; die Tests dieses Schritts starten keinen (E7), und eine
        unpruefbare Stelle, die als solche dasteht, ist besser als eine, die sich pruefbar
        anfuehlt.
        """
        with self._lock:
            self._budget = budget

    def _store(self, conn: sqlite3.Connection, view: viewmodel.ScanView) -> None:
        """Den fertigen Lauf ablegen (E3); ein Fehlschlag geht nach `err` und verwirft nichts.

        Das Ergebnis ist gut - nur seine Ablage misslang. Ein Ausnahmefall beim Speichern darf
        einen fertigen Lauf nicht nachtraeglich zu einem gescheiterten machen; verschluckt wird
        er trotzdem nicht, sondern steht mit Stapelverlauf da, wo der Betreiber ihn sucht (wie
        in 14d2/14d3/14d4). Gefangen wird `Exception` und nicht `BaseException`:
        `KeyboardInterrupt` und `SystemExit` gehoeren dem Prozess.
        """
        try:
            scanstore.save(conn, view)
        except Exception:  # noqa: BLE001 - die Ablage misslang, der Lauf ist trotzdem fertig
            traceback.print_exc(file=self._err)


_ScanWork = ScanWork
"""Dasselbe Objekt unter dem Namen, unter dem der Gate-Test von 14d5 die Arbeit anfasst.

`_serve` nimmt `ScanWork`: der oeffentliche Name ist der richtige, denn die Arbeit ist die
Schnittstelle zwischen Zusammenbau und Halter (E1) und kein Innenleben.
"""


# --- Anzeige (Nutzerfluss Schritt 5) ------------------------------------------------------------

def _percent(value: Fraction) -> str:
    """Prozent als reine Anzeige neben dem exakten Bruch (Festlegung C).

    Das englische Format der Kommandozeile ("13.67 %"); die deutsche Anzeige der
    Weboberflaeche steht in `viewmodel.percent` (Schritt 14a, Festlegung G).
    """
    return format(float(value), _PERCENT_FORMAT).replace(_PERCENT_SIGN, _PERCENT_SPACED)


def _norm_field(entry: viewmodel.InputView, candidate: viewmodel.CandidateView) -> str:
    """`norm_i` bei bekanntem Float, sonst das Float-Budget des offenen Slots (Schritt 5)."""
    if entry.norm is None:
        return f"Budget {candidate.float_budget_text}"
    return f"norm {entry.norm}"


def _input_line(entry: viewmodel.InputView, candidate: viewmodel.CandidateView) -> str:
    """"die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing-Link"."""
    return (
        f"{_LIST_INDENT}{entry.slot}{_SEP}{entry.skin_id}{_SEP}float {entry.float_text}"
        f"{_SEP}{_norm_field(entry, candidate)}{_SEP}{entry.price_cent} ct"
        f"{_SEP}Listing {entry.listing_text}"
    )


def _outcome_line(outcome: viewmodel.OutcomeView) -> str:
    """"Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust" (Festlegung D)."""
    return (
        f"{_LIST_INDENT}{outcome.skin_id}{_SEP}outFloat {outcome.out_float_text}"
        f"{_SEP}{outcome.wear_text}{_SEP}P(o) {outcome.prob_text}"
        f"{_SEP}sell {outcome.sell_cent} ct"
        f"{_SEP}effektiv {outcome.effective_sell_cent} ct{_SEP}{outcome.profit_cent:+d} ct"
    )


def _shared_text(listing_ids: Iterable[str]) -> str:
    """3.5: Markierung geteilter Listings; die leere Menge ist ein Fehlwert (Festlegung B)."""
    shared = sorted(listing_ids)
    return _SEP.join(shared) if shared else viewmodel.EM_DASH


def _candidate_lines(candidate: viewmodel.CandidateView) -> list[str]:
    """Kopf, Inputs, Outcome-Tabelle, Kennzahlen und 3.5 eines Kandidaten (Festlegung A)."""
    lines = [
        f"{_INDENT}Collection: {candidate.collection}",
        f"{_INDENT}Ziel-Wear: {candidate.target_wear}",
        f"{_INDENT}Ziel-Outcome: {candidate.target_skin_id}",
        f"{_INDENT}Weg: {candidate.way}",
        f"{_INDENT}Status: {candidate.status}",
        f"{_INDENT}Contract: {candidate.contract_type}",
    ]
    if candidate.paper_trading_only:
        lines.append(f"{_INDENT}Hinweis: {viewmodel.PAPER_TRADING_NOTE}")
    lines.append(f"{_INDENT}Inputs:")
    lines.extend(_input_line(entry, candidate) for entry in candidate.inputs)
    lines.append(f"{_INDENT}Outcomes:")
    lines.extend(_outcome_line(outcome) for outcome in candidate.outcomes)
    lines.extend(
        [
            f"{_INDENT}C_in: {candidate.c_in_cent} ct",
            f"{_INDENT}churn_cost: {candidate.churn_cost_cent} ct",
            f"{_INDENT}C_total: {candidate.c_total_cent} ct",
            f"{_INDENT}EV: {candidate.ev_cent} ct ({candidate.ev_exact_text})",
            f"{_INDENT}ROI: {candidate.roi_exact_text} ({_percent(candidate.roi)})",
            f"{_INDENT}HitRate: {candidate.hitrate_exact_text} ({_percent(candidate.hitrate)})",
            f"{_INDENT}T_beschaffung: {candidate.t_days_text} Tage",
            f"{_INDENT}max_repeats: {candidate.max_repeats_text}",
            f"{_INDENT}Preisdaten: {candidate.price_age_text}",
        ]
    )
    if candidate.price_age_level is not None:
        message = viewmodel.PRICE_AGE_MESSAGES[candidate.price_age_level]
        lines.append(f"{_INDENT}Preisalter: {message.format(age=candidate.price_age_text)}")
    lines.append(f"{_INDENT}Geteilte Listings: {_shared_text(candidate.shared_listing_ids)}")
    return lines


def _write_text(out: TextIO, view: viewmodel.ScanView) -> None:
    """Nutzerfluss Schritt 5 als Text, danach der Abschnitt aus 3.4 (Entscheidung 7)."""
    lines = [f"Kandidaten: {view.count_text}"]
    for candidate in view.candidates:
        lines.append(f"Kandidat {candidate.index}:")
        lines.extend(_candidate_lines(candidate))
    lines.append("Nicht gescannt (3.4):")
    lines.extend(f"{_INDENT}{entry.market_hash_name}: {entry.reason}" for entry in view.skipped)
    lines.append(f"Budget aufgebraucht: {view.budget_exhausted_text}")
    lines.append(f"Anfragen: {view.requests_used_text}")
    out.write("\n".join(lines))
    out.write("\n")


def _write_json(out: TextIO, view: viewmodel.ScanView) -> None:
    """Dieselben Daten als JSON; das Dokument baut `viewmodel` (Schritt 14a, Festlegung H)."""
    json_lib.dump(viewmodel.json_payload(view), out, ensure_ascii=False)
    out.write("\n")


# --- Unterbefehle -------------------------------------------------------------------------------

def _scan(args: argparse.Namespace, *, out: TextIO, err: TextIO, now: datetime, deps: Deps) -> int:
    """Nutzerfluss 1-5: Eingaben pruefen (E1), Universum scannen (13a), Ergebnis anzeigen."""
    view = _run_job(_job(args, err=err, deps=deps), now, err=err)
    if args.as_json:
        _write_json(out, view)
    else:
        _write_text(out, view)
    return EXIT_OK if view.candidates else EXIT_NO_CANDIDATE


def _serve(
    args: argparse.Namespace, *, out: TextIO, err: TextIO, clock: Callable[[], datetime], deps: Deps
) -> int:
    """Der Einstiegspunkt der Weboberflaeche: derselbe Scan, nur im Browser (14d5).

    Gebaut wird der Auftrag an derselben Stelle wie fuer `scan` (E1), gehalten wird er von
    `runner.ScanRunner`, gestartet wird er hier von niemandem: einen Lauf loest der Nutzer mit
    `POST /scan` aus. Vor dem Server wird der letzte Scan geladen und - wenn es einen gibt -
    als Anfangsbild in den Halter gelegt (`restore`, E8); der Rueckgabewert kann hier nur
    `True` sein, denn der Halter ist eben erst entstanden und hat noch nichts gesehen.

    Die Verbindung des Ladens gehoert dem Startfaden und wird geschlossen, bevor der Server
    laeuft (E4): sie darf weder in einen Scanfaden noch in einen Anfragefaden geraten.

    `--db :memory:` wird abgelehnt, bevor eine Datei angefasst wird (Exit 2,
    `MEMORY_DB_REFUSED`) - dieselbe Reihenfolge wie in `build_job`: erst die Argumente, dann
    der Snapshot. Ein Server im Arbeitsspeicher haelt nichts fest; der Grund steht in der
    Meldung.

    `out` bleibt leer. Was der Server zu sagen hat, sagt er auf seinen Seiten; eine Zeile auf
    der Konsole waere die zweite, schlechtere Anzeige desselben Standes.
    """
    if _db_path(args, deps) == MEMORY_DB:
        raise _UsageError(MEMORY_DB_REFUSED)
    job = _job(args, err=err, deps=deps)
    work = ScanWork(job, clock, err)
    holder = runner.ScanRunner(work, work.progress)
    conn = _connect(job.db_path)
    try:
        stored = scanstore.load(conn)
    finally:
        conn.close()
    if stored is not None:
        holder.restore(stored)
    webapp.serve(webapp.AppState(now=clock, runner=holder), args.host, args.port)
    return EXIT_OK


def _nameid(args: argparse.Namespace, *, out: TextIO, now: datetime, deps: Deps) -> int:
    """v7.1 #20: `item_nameid` nachtragen oder zeigen - nur DB, kein Netz (Entscheidung 3)."""
    conn = _connect(_db_path(args, deps))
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
        if args.command == COMMAND_SERVE:
            return _serve(args, out=out, err=err, clock=_clock(moment), deps=settings)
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
