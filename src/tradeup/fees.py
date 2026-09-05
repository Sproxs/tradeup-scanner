"""Schritt 1 — Steam-Gebührenformel. Spezifikation: docs/PLAN.md, „Definitionen", Steam-Gebühr.

Der Verkäufer nennt seinen Erlös X; der Käufer zahlt X + fee_steam(X) + fee_game(X) mit
fee_steam = max(fee_min, floor(rate_steam · X)) und fee_game = max(fee_min, floor(rate_game · X)).
Alle Beträge sind Cent als int, alle Sätze kommen aus params.yaml.

Signaturen (Cent als int):

    fees_for_net(x_cent: int) -> int
        Summe beider Gebühren, die der Käufer zusätzlich zum Verkäufererlös x zahlt.

    buyer_price_from_net(x_cent: int) -> int
        Käuferpreis, wenn der Verkäufer x erhalten will.

    net_from_buyer_price(p_cent: int) -> int
        Größtes x mit buyer_price_from_net(x) <= p. 0, wenn kein solches x >= 1 existiert.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from tradeup import params


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _rate(key: str) -> Fraction:
    """Gebührensatz als exakter Bruch. str() umgeht die float64-Ungenauigkeit von z. B. 0.05."""
    return Fraction(str(_params()[key]))


def _single_fee(x_cent: int, rate_key: str) -> int:
    """max(Mindestgebühr, floor(Satz · x)) — exakt gerechnet, nie über float."""
    min_cent = int(_params()["fee_min_cent"])
    return max(min_cent, math.floor(_rate(rate_key) * x_cent))


def fees_for_net(x_cent: int) -> int:
    """Summe aus Steam- und Spielgebühr für einen Verkäufererlös von x_cent."""
    if x_cent < 0:
        raise ValueError(f"Verkäufererlös darf nicht negativ sein: {x_cent}")
    return _single_fee(x_cent, "fee_steam") + _single_fee(x_cent, "fee_game")


def buyer_price_from_net(x_cent: int) -> int:
    """Käuferpreis, den der Verkäufer ansetzen muss, um x_cent netto zu erhalten."""
    return x_cent + fees_for_net(x_cent)


def net_from_buyer_price(p_cent: int) -> int:
    """Größtes x >= 1 mit buyer_price_from_net(x) <= p_cent, sonst 0.

    buyer_price_from_net ist monoton nicht fallend in x (Summe monotoner Terme), daher ist
    die Binärsuche exakt. Keine Näherung über p / 1.15 — die ist bei kleinen Beträgen falsch.
    """
    if p_cent < 0:
        raise ValueError(f"Käuferpreis darf nicht negativ sein: {p_cent}")
    lo, hi = 1, p_cent
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if buyer_price_from_net(mid) <= p_cent:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best
