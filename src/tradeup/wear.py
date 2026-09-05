"""Schritt 2 — Wear-Stufen. Spezifikation: docs/PLAN.md, „Definitionen", Unterpunkt „Wear-Stufen".

FN `[0, 0.07)`, MW `[0.07, 0.15)`, FT `[0.15, 0.38)`, WW `[0.38, 0.45)`, BS `[0.45, 1.0]`.
Die Obergrenze ist exklusiv (Annahme A5), nur die letzte Stufe schliesst ihre Obergrenze ein.
Alle Grenzen stehen in params.yaml unter `wear_bounds`; hier steht kein Zahlenliteral.
Die Engine rechnet in float64 (PLAN.md „Grundsatz Float vs. Wear"), deshalb sind alle
Rueckgaben float64 und `target_upper` ist genau der float64-Ausdruck `upper − epsilon_wear`.

Signaturen:

    ORDER: tuple[str, ...]
        Wear-Stufen aufsteigend nach Untergrenze, abgeleitet aus `wear_bounds`.

    lower(w: str) -> float
        Untergrenze der Stufe w (inklusiv).

    upper(w: str) -> float
        Obergrenze der Stufe w (exklusiv; nur bei der letzten Stufe inklusiv).

    target_upper(w: str) -> float
        `upper(w) − epsilon_wear` — der Wert, den das Targeting in PLAN.md 3.3 verwendet.

    wear_from_float(f: float) -> str
        Stufe zu einem exakten Float. Ausserhalb von [0, 1], NaN oder in keiner Stufe
        enthalten -> ValueError (pessimistisch: nie raten, nie clampen).
"""
from __future__ import annotations

import math
from typing import Any

from tradeup import params

ORDER: tuple[str, ...]
"""Wear-Stufen aufsteigend nach Untergrenze; wird bei jedem Zugriff aus params.yaml gelesen."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _bounds() -> dict[str, tuple[float, float]]:
    """`wear_bounds` als float64-Paare. YAML liefert je nach Schreibweise int oder float."""
    raw = _params()["wear_bounds"]
    return {stage: (float(pair[0]), float(pair[1])) for stage, pair in raw.items()}


def _order(bounds: dict[str, tuple[float, float]] | None = None) -> tuple[str, ...]:
    """Stufen nach Untergrenze sortiert — die Reihenfolge steht nirgends hart im Code."""
    b = _bounds() if bounds is None else bounds
    return tuple(sorted(b, key=lambda stage: b[stage][0]))


def __getattr__(name: str) -> Any:
    """ORDER lazy aufloesen, damit die Reihenfolge aus den aktuellen Parametern kommt."""
    if name == "ORDER":
        return _order()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _bounds_of(w: str) -> tuple[float, float]:
    """Grenzen der Stufe w. Unbekannte Stufe -> KeyError (nie raten)."""
    bounds = _bounds()
    if w not in bounds:
        raise KeyError(f"Unbekannte Wear-Stufe: {w!r}")
    return bounds[w]


def lower(w: str) -> float:
    """Untergrenze der Stufe w (inklusiv)."""
    return _bounds_of(w)[0]


def upper(w: str) -> float:
    """Obergrenze der Stufe w (exklusiv; nur bei der letzten Stufe inklusiv, A5)."""
    return _bounds_of(w)[1]


def target_upper(w: str) -> float:
    """`upper(w) − epsilon_wear` in float64 — Zielwert des Targetings (PLAN.md 3.3)."""
    return upper(w) - float(_params()["epsilon_wear"])


def wear_from_float(f: float) -> str:
    """Wear-Stufe zu einem exakten Float.

    Die Obergrenze gehoert bereits zur naechsthoeheren Stufe (A5); nur die oberste Stufe
    schliesst ihre Obergrenze ein. Werte ausserhalb von [0, 1], NaN oder Werte, die in
    keiner Stufe liegen, sind ein Fehler — es wird nichts geschaetzt und nichts geclampt.
    """
    value = float(f)
    if math.isnan(value):
        raise ValueError("Float ist NaN — keine Wear-Stufe bestimmbar")
    bounds = _bounds()
    order = _order(bounds)
    if not order:
        raise ValueError("wear_bounds ist leer — keine Wear-Stufe bestimmbar")
    lo_all = bounds[order[0]][0]
    hi_all = bounds[order[-1]][1]
    if value < lo_all or value > hi_all:
        raise ValueError(f"Float ausserhalb von [{lo_all}, {hi_all}]: {value!r}")
    last = order[-1]
    for stage in order:
        lo, hi = bounds[stage]
        if lo <= value < hi or (stage == last and value == hi):
            return stage
    raise ValueError(f"Float liegt in keiner Wear-Stufe: {value!r}")
