"""Schritt 3 — Float-Rechnung. Spezifikation: docs/PLAN.md, „Definitionen" (Float-Zeilen),
2.2, 2.4 (letzte Regel) und 3.3 (`avgNorm_max`).

    norm_i     = (float_i − min_i) / (max_i − min_i)
    avgNorm    = Σ norm_i / n
    outFloat_o = min_o + avgNorm × (max_o − min_o)

Floats der Quelle sind Originaltext als `str` und werden genau hier per `float()` in float64
gewandelt — nie gerundet, nie gekuerzt (CLAUDE.md, PLAN.md „Grundsatz Float vs. Wear").
Deshalb ist ein Nicht-`str` als Quellfloat oder Range-Grenze ein `TypeError`: ein bereits
gewandelter Wert koennte gerundet sein. Nichts wird geclampt und nichts geschaetzt; ein
Verstoss gegen `min_i ≤ float_i ≤ max_i` (PLAN.md 2.4) ist ein Fehler. In diesem Modul kommt
kein Geld vor, alle Rueckgaben sind float64; `n` kommt aus der Laenge der Eingabe.

Signaturen:

    norm(float_text: str, min_text: str, max_text: str) -> float
        `(float − min) / (max − min)` in [0, 1].

    avg_norm(norms: Sequence[float]) -> float
        `Σ norms / len(norms)`; leere Sequenz -> ValueError.

    out_float(avg: float, min_text: str, max_text: str) -> float
        `min + avg × (max − min)`.

    avg_norm_max(target_upper: float, min_text: str, max_text: str) -> float
        `(target_upper − min) / (max − min)` (PLAN.md 3.3). Kein Clamping, keine Pruefung auf
        Brauchbarkeit — ueber „wenn ≤ 0: weiter" entscheidet der Aufrufer.

    sort_fillers(items, key_norm, key_price) -> list
        Stabile Sortierung nach norm aufsteigend, sekundaer nach Preis (PLAN.md 2.2).
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from typing import Any, TypeVar

T = TypeVar("T")


def _parse_float_text(text: str) -> float:
    """Originaltext der Quelle in float64. Nicht-`str` -> TypeError (koennte gerundet sein)."""
    if not isinstance(text, str):
        raise TypeError(f"Float muss der Originaltext der Quelle als str sein: {text!r}")
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"Float ist nicht endlich: {text!r}")
    return value


def _parse_range(min_text: str, max_text: str) -> tuple[float, float]:
    """Float-Range als float64-Paar. `max <= min` ist ein Fehler — nie clampen, nie raten."""
    lo = _parse_float_text(min_text)
    hi = _parse_float_text(max_text)
    if hi <= lo:
        raise ValueError(f"Ungueltige Float-Range: min={min_text!r}, max={max_text!r}")
    return lo, hi


def norm(float_text: str, min_text: str, max_text: str) -> float:
    """`(float − min) / (max − min)` in float64; Float und Range als Originaltext.

    Ein Float ausserhalb von `[min, max]` verletzt PLAN.md 2.4 und ist ein ValueError.
    """
    value = _parse_float_text(float_text)
    lo, hi = _parse_range(min_text, max_text)
    if value < lo or value > hi:
        raise ValueError(
            f"Float {float_text!r} liegt ausserhalb der Range [{min_text!r}, {max_text!r}]"
        )
    return (value - lo) / (hi - lo)


def avg_norm(norms: Sequence[float]) -> float:
    """`Σ norms / len(norms)` in float64. n kommt aus der Laenge, nie aus einer Konstanten."""
    count = len(norms)
    if not count:
        raise ValueError("avg_norm braucht mindestens einen norm-Wert")
    return sum(norms) / count


def out_float(avg: float, min_text: str, max_text: str) -> float:
    """`min + avg × (max − min)` in float64; Range als Originaltext der Quelle."""
    lo, hi = _parse_range(min_text, max_text)
    return lo + avg * (hi - lo)


def avg_norm_max(target_upper: float, min_text: str, max_text: str) -> float:
    """`(target_upper − min) / (max − min)` (PLAN.md 3.3) — umgekehrte outFloat-Formel.

    Der Wert wird nicht geclampt: Ergebnisse ≤ 0 (Range beginnt oberhalb der Zielstufe) und
    > 1 (Range endet unterhalb) sind zulaessig; der Aufrufer entscheidet darueber.
    """
    lo, hi = _parse_range(min_text, max_text)
    return (target_upper - lo) / (hi - lo)


def sort_fillers(
    items: Iterable[T],
    key_norm: Callable[[T], Any],
    key_price: Callable[[T], Any],
) -> list[T]:
    """Filler nach norm aufsteigend, sekundaer nach Preis aufsteigend (PLAN.md 2.2).

    Stabil bei vollstaendigem Gleichstand; gibt immer eine neue Liste zurueck.
    """
    return sorted(items, key=lambda item: (key_norm(item), key_price(item)))
