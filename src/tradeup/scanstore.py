"""Schritt 14d4 - `scanstore.py`: der letzte Scan ueberlebt den Neustart.

Spezifikation: docs/PLAN.md 1.2 (Datenbank) und "Nutzerfluss" Schritt 5 (die Anzeigeliste -
das, was nach einem Neustart wieder dastehen muss), `docs/TASKS.md` Zeile 14d4. Der Gate-Test
ist `tests/test_step14d4_scanspeicher.py`; seine Entscheidungen E1-E9 gelten hier woertlich.

Was hier steht und was nicht
============================

Dieses Modul legt eine `viewmodel.ScanView` ab und holt sie exakt zurueck. Es rechnet nichts,
es formatiert nichts und es baut kein Modell: die Texte des Anzeigemodells sind beim Speichern
schon fertig und werden mitgespeichert, statt beim Laden neu gerechnet zu werden - eine zweite
Rechenstelle liefe irgendwann auseinander.

Gespeichert wird die `ScanView` und nicht das `ScanResult` (E1): das Ergebnis traegt das ganze
Universum und waere um Groessenordnungen groesser, die Oberflaeche braucht das Anzeigemodell.

Nicht hier (das ist 14d5, E8): das Laden beim Serverstart, das Speichern nach einem fertigen
Lauf und das Verdrahten mit dem Halter aus `runner.py`. Dieser Schritt liefert Speichern und
Laden; dass der Speicher danach noch von niemandem gerufen wird, steht so in TASKS 14d4/14d5.

Die Schichtung (E7)
===================

`viewmodel` importiert `db`; `db` darf darum weder `viewmodel` noch dieses Modul importieren,
sonst gaebe es einen Ringschluss. `db.py` traegt nur die Tabelle `last_scan` im Schema-Skript
und die zwei SQL-Zugriffe (`put_last_scan`/`get_last_scan`) - wie bei `api_cache` liest die
Speicherschicht den Rumpf nie. Das Format des Rumpfes gehoert diesem Modul, das beide
importiert und selbst von keinem der beiden importiert wird.

Das Format (E2, E3, E4)
=======================

JSON, aber ohne JSON-Zahlen: jeder Wert steht als `{"t": <Art>, ...}` da, und alles Zahlenhafte
steht als Text. Ein `int` wird zu seiner Dezimalschreibweise (`"9007199254740993"`), ein
`Fraction` zu `"1/3"`, ein `datetime` zu seinem `isoformat()`. So kann kein Leser einen Betrag
oder einen Bruch versehentlich durch float64 schicken - `2**53 + 1` Cent kaeme dabei als gerade
Zahl zurueck und `Fraction(1, 3)` als 0.3333333333333333 (CLAUDE.md: Geld ist Cent als `int`,
Wahrscheinlichkeiten sind `Fraction`, nie runden). `viewmodel.json_payload` ist ausdruecklich
kein Vorbild: es ist die Serialisierungsgrenze nach aussen und darf runden - hier nicht.

Ein Beispiel, stark gekuerzt:

    {"t": "view", "c": "SkippedView", "f": {
        "market_hash_name": {"t": "str", "v": "AK-47 | Redline (Minimal Wear)"},
        "reason": {"t": "str", "v": ""}}}

Die Felder kommen aus `dataclasses.fields`, nicht aus einer gepflegten Liste, und ein Wert,
dessen Art dieses Modul nicht kennt, **wirft** mit dem Pfad des Feldes in der Meldung (E3): ein
stillschweigend uebersprungenes Feld waere Drift, die niemand sieht. Aus demselben Grund kennt
auch das Laden keine Nachsicht - ein fehlendes oder unbekanntes Feld ist ein Fehler und kein
halbes Modell.

Die Zeile traegt die Formatversion in einer eigenen Spalte (E4), damit eine fremde Zeile
erkannt wird, **ohne** ihren Rumpf zu lesen: wer erst parsen muss, um zu merken, dass er nicht
parsen darf, hat schon verloren. Eine fremde Version und ein kaputter Rumpf gelten beide als
"kein Scan" - ein halb verstandener Stand ist schlimmer als keiner (CLAUDE.md: pessimistisch
bei Unsicherheit). Verschluckt wird der Fehlschlag dabei nicht: er geht nach stderr, wie in
14d2/14d3. Geworfen wird beim Laden nie - ein alter Stand darf den Serverstart nicht
verhindern.

Ein gescheitertes `save` laesst den vorigen Stand stehen: erst wird der ganze Rumpf gebaut,
dann geschrieben. Ein halber neuer Stand ist schlimmer als ein ganzer alter (dieselbe Regel wie
D4 in `runner.py`).

Signaturen
==========

    FORMAT_VERSION: str                              die Version des gespeicherten Formats
    save(conn, view: viewmodel.ScanView) -> None     ersetzt den Stand und schreibt ihn fest
    load(conn) -> viewmodel.ScanView | None          der Stand oder "kein Scan"

Zahlen im Modul
===============

Keine. Dieses Modul speichert und liest, es rechnet nichts und liest deshalb auch nichts aus
`params.yaml`. Die Zeichenketten des Formats (`"t"`, `"int"`, ...) sind Namen, keine
Stellschrauben, und stehen je einmal als Konstante da.

Beruehrte Annahmen aus Anhang A: keine.
"""
from __future__ import annotations

import dataclasses
import json
import sqlite3
import sys
import traceback
from datetime import datetime
from fractions import Fraction
from typing import Any

from tradeup import db, viewmodel

FORMAT_VERSION = "tradeup-scanview-1"
"""Version des gespeicherten Formats; sie steht in der Spalte `version` der Zeile (E4).

Wer das Format aendert, aendert diesen Text mit: ein Stand aus einer anderen Version wird dann
als "kein Scan" behandelt statt nach neuen Regeln falsch gelesen.
"""

_TAG = "t"
"""Schluessel der Art eines Wertes."""

_VALUE = "v"
"""Schluessel des Wertes selbst (nicht bei `none` und `view`)."""

_CLASS = "c"
"""Schluessel des Klassennamens einer Dataclass."""

_FIELDS = "f"
"""Schluessel der Felder einer Dataclass."""

_NONE = "none"
"""`None` bleibt `None` - nie ein Platzhalter, nie ein leerer Text."""

_BOOL = "bool"
"""`bool` ist eine eigene Art: in Python ist `True == 1`, im Modell ist es etwas anderes."""

_INT = "int"
"""`int` als Dezimaltext - float64 bekommt diesen Wert nie zu sehen (E2)."""

_STR = "str"
"""Text unveraendert; die Namen des Marktes tragen `|`, `&`, `★`, Backslash und Umbrueche."""

_FRACTION = "fraction"
"""`Fraction` als `"p/q"` (`str(Fraction)`), exakt und ohne Umweg (E2)."""

_DATETIME = "datetime"
"""`datetime` als `isoformat()`: Zone, Mikrosekunden und eine naive Uhr bleiben, wie sie sind."""

_TUPLE = "tuple"
"""`tuple` bleibt `tuple` und wird beim Laden nicht zur Liste."""

_VIEW = "view"
"""Eine Dataclass des Anzeigemodells, mit ihrem Namen und ihren Feldern."""

_VIEW_CLASSES: dict[str, type] = {
    name: obj
    for name, obj in vars(viewmodel).items()
    if isinstance(obj, type)
    and dataclasses.is_dataclass(obj)
    and obj.__module__ == viewmodel.__name__
}
"""Die Dataclasses des Anzeigemodells, nach Namen - aus dem Modul gelesen, nicht aufgezaehlt.

Eine sechste Kachel, die dort spaeter dazukommt, ist damit ohne Zutun speicherbar; eine
aufgezaehlte Liste waere eine zweite Stelle, an der das Modell steht (E3).
"""


def _encode(value: Any, path: str) -> dict[str, Any]:
    """Einen Wert in seine gespeicherte Form bringen; unbekannte Art ist ein `TypeError` (E3).

    Die Reihenfolge der Pruefungen ist Absicht: `bool` steht vor `int`, weil `True` in Python
    ein `int` ist - andersherum kaeme aus `False` eine 0 zurueck. Ein `float` faellt durch alle
    Zweige und wirft; das ist gewollt (CLAUDE.md: kein `float` fuer Geld, keiner fuer
    Wahrscheinlichkeiten, und Skin-Floats sind im Modell ohnehin Text).
    """
    if value is None:
        return {_TAG: _NONE}
    if isinstance(value, bool):
        return {_TAG: _BOOL, _VALUE: value}
    if isinstance(value, int):
        return {_TAG: _INT, _VALUE: str(value)}
    if isinstance(value, str):
        return {_TAG: _STR, _VALUE: value}
    if isinstance(value, Fraction):
        return {_TAG: _FRACTION, _VALUE: str(value)}
    if isinstance(value, datetime):
        return {_TAG: _DATETIME, _VALUE: value.isoformat()}
    if isinstance(value, tuple):
        return {
            _TAG: _TUPLE,
            _VALUE: [_encode(item, f"{path}[{index}]") for index, item in enumerate(value)],
        }
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        name = type(value).__name__
        if name not in _VIEW_CLASSES:
            raise TypeError(f"{path}: {name} gehoert nicht zum Anzeigemodell")
        return {
            _TAG: _VIEW,
            _CLASS: name,
            _FIELDS: {
                field.name: _encode(getattr(value, field.name), f"{path}.{field.name}")
                for field in dataclasses.fields(value)
            },
        }
    raise TypeError(f"{path}: Wert der Art {type(value).__name__} kann nicht gespeichert werden")


def _decoded_view(node: dict[str, Any], path: str) -> Any:
    """Eine Dataclass zurueckbauen: Klassenname und Feldmenge muessen genau stimmen (E3)."""
    name = node[_CLASS]
    view_class = _VIEW_CLASSES.get(name) if isinstance(name, str) else None
    if view_class is None:
        raise ValueError(f"{path}: {name!r} ist keine Kachel des Anzeigemodells")
    stored = node[_FIELDS]
    if not isinstance(stored, dict):
        raise TypeError(f"{path}: die Felder von {name} fehlen")
    expected = {field.name for field in dataclasses.fields(view_class)}
    if set(stored) != expected:
        raise ValueError(f"{path}: Felder von {name} passen nicht: {expected ^ set(stored)}")
    return view_class(
        **{
            field: _decode(stored[field], f"{path}.{field}")
            for field in sorted(stored)
        }
    )


def _decode(node: Any, path: str) -> Any:
    """Die Umkehrung von `_encode`; alles Unerwartete wirft, nichts wird geraten."""
    if not isinstance(node, dict) or _TAG not in node:
        raise ValueError(f"{path}: kein gespeicherter Wert")
    tag = node[_TAG]
    if tag == _NONE:
        return None
    if tag == _BOOL:
        value = node[_VALUE]
        if not isinstance(value, bool):
            raise ValueError(f"{path}: {value!r} ist kein bool")
        return value
    if tag == _INT:
        return int(_text(node[_VALUE], path))
    if tag == _STR:
        return _text(node[_VALUE], path)
    if tag == _FRACTION:
        return Fraction(_text(node[_VALUE], path))
    if tag == _DATETIME:
        return datetime.fromisoformat(_text(node[_VALUE], path))
    if tag == _TUPLE:
        items = node[_VALUE]
        if not isinstance(items, list):
            raise ValueError(f"{path}: kein gespeichertes Tupel")
        return tuple(
            _decode(item, f"{path}[{index}]") for index, item in enumerate(items)
        )
    if tag == _VIEW:
        return _decoded_view(node, path)
    raise ValueError(f"{path}: unbekannte Art {tag!r}")


def _text(value: Any, path: str) -> str:
    """Ein gespeicherter Text; alles andere ist eine kaputte Zeile und kein Rateanlass."""
    if not isinstance(value, str):
        raise TypeError(f"{path}: {value!r} ist kein Text")
    return value


def save(conn: sqlite3.Connection, view: viewmodel.ScanView) -> None:
    """Den Stand ersetzen (E6) und festschreiben, damit eine frische Verbindung ihn sieht (E5).

    Erst wird der ganze Rumpf gebaut, dann geschrieben: ein Feld, dessen Art die Serialisierung
    nicht kennt, wirft (E3) - und der vorige Stand bleibt dabei unangetastet, denn ein halber
    neuer Stand ist schlimmer als ein ganzer alter.
    """
    if not isinstance(view, viewmodel.ScanView):
        raise TypeError(f"view muss eine ScanView sein, nicht {type(view).__name__}")
    body = json.dumps(_encode(view, type(view).__name__), ensure_ascii=False)
    db.put_last_scan(conn, FORMAT_VERSION, body)


def load(conn: sqlite3.Connection) -> viewmodel.ScanView | None:
    """Der gespeicherte Stand oder `None` ("kein Scan").

    `None` heisst dreierlei: keine Zeile (eine frische Datenbank - kein Fehlschlag, darum auch
    keine Meldung), eine fremde Formatversion oder eine Zeile, die sich nicht lesen laesst
    (E4). Die beiden letzten Faelle gehen nach stderr: verschluckt wird nichts, geworfen wird
    aber auch nichts - ein alter Stand darf den Serverstart nicht verhindern.

    Gefangen wird `Exception` und nicht `BaseException`: `KeyboardInterrupt` und `SystemExit`
    gehoeren dem Prozess und nicht diesem Leseweg (wie in `runner.py`).
    """
    row = db.get_last_scan(conn)
    if row is None:
        return None
    version, body = row
    if version != FORMAT_VERSION:
        print(
            f"scanstore: gespeicherter Stand in fremdem Format {version!r} "
            f"(erwartet {FORMAT_VERSION!r}) - wird nicht gelesen",
            file=sys.stderr,
        )
        return None
    try:
        view = _decode(json.loads(body), viewmodel.ScanView.__name__)
        if not isinstance(view, viewmodel.ScanView):
            raise TypeError(f"gespeichert ist keine ScanView, sondern {type(view).__name__}")
    except Exception:  # noqa: BLE001 - eine kaputte Zeile ist "kein Scan", kein Absturz (E4)
        traceback.print_exc()
        return None
    return view
