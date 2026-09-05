"""Schritt 6 - Bewertung. Spezifikation: docs/PLAN.md "Definitionen", 3.1, 0.1, Nutzerfluss.

Plan-Wortlaut, der hier umgesetzt wird:

"Definitionen": `sell(o)` realisierbarer Nettoerloes, `L(o) in [0,1]` Liquiditaetsabschlag,
`C_in` Kaufpreis der n Inputs, `churn_cost` Reject-Verluste, `C_total = C_in + churn_cost`,
`EV = Summe_o P(o) x sell(o) x (1 - L(o))`, `ROI = EV / C_total - 1`,
`HitRate = Summe_o P(o) x [sell(o) x (1 - L(o)) > C_total]` - "Break-even ist kein Treffer".

3.1 "Realisierbarer Erloes":

    P25 = volumengewichtetes 25. Perzentil der Stundenmediane von o in Wear w, 30 d
    sell(o) = net(P25)                      # exakte Gebuehrenformel
    sell(o) = 0, wenn Volumen_30d < N_sales_min oder P25 > steam_max_price
    Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)

3.1 "Liquiditaetsabschlag L(o)": Volumen/30 d >= 100 -> 0.00; 30-99 -> 0.05; 10-29 -> 0.15;
< 10 -> `sell = 0`. Gold-Outputs zusaetzlich +0.10, bis >= 10 verkaufte Gold-Outputs im Log.

0.1 "Erfolgskriterium", Bedingungen 0-2 (4 und 5 stecken in `sell`):
0. `C_total <= C_max`; 1. `ROI >= ROI_min` (Default +10 %, harte Untergrenze 0);
2. `HitRate >= HR_min` (Nutzereingabe, Default 50 %).

Nutzerfluss: "60 % Chance auf 11 S und 40 % auf 5 S bei 10 S Kosten: HitRate 60 %, EV 8,60 S,
Verlust bei Wiederholung" und "die App zeigt nie Contracts mit `ROI <= 0`".

Alle Zahlen kommen aus params.yaml (CLAUDE.md): `n_sales_min`, `steam_max_price`,
`liquidity_discount` (Schluessel `ge100/ge30/ge10`), `gold_extra_discount`, `roi_min`,
`sell_price_percentile`; die Gebuehrensaetze ueber `tradeup.fees`. Hier steht kein 10, kein
180000, kein 0.05 und kein 0.25. Geld ist Cent als `int`, Wahrscheinlichkeiten und Abschlaege
sind `Fraction`; ein `float` an einer solchen Stelle ist ein `TypeError`, kein still
gerundeter Wert. Vergleiche gegen 0 und 1 sind strukturelle Grenzen (leere Summe, volle
Wahrscheinlichkeit, voller Abschlag), keine Parameter.

Signaturen:

    p25_volume_weighted(entries: Sequence[tuple[int, int]]) -> int
        `entries` sind `(kaeuferpreis_cent, volumen)` je Stundenmedian, Reihenfolge beliebig,
        Preise duerfen mehrfach vorkommen (Volumen wird aufaddiert). Ergebnis: kleinster
        Preis p, dessen kumuliertes Volumen `sell_price_percentile x Gesamtvolumen` erreicht.
        Leere Liste oder Gesamtvolumen 0 -> ValueError; negative Werte -> ValueError;
        Nicht-int -> TypeError.

    sell_from_p25(p25_cent: int, volume_30d: int) -> int
        0 bei `volume_30d < n_sales_min` oder `p25_cent > steam_max_price`, sonst
        `fees.net_from_buyer_price(p25_cent)`.

    sell_from_buy_order(highest_buy_order_cent: int | None, volume_30d: int) -> int
        Fallback aus 3.1 mit denselben Nullregeln; kein Preis (`None` oder 0) -> 0.

    liquidity_discount(volume_30d: int, is_gold: bool) -> Fraction
        Wert der groessten erreichten Schwelle aus `liquidity_discount`, bei `is_gold`
        zuzueglich `gold_extra_discount`; unterhalb der kleinsten Schwelle `Fraction(1)`.

    effective_sell(sell_cent: int, discount: Fraction) -> int
        `floor(sell x (1 - L))`, pessimistisch abgerundet.

    Outcome(prob, sell_cent, discount) / Valuation(c_in_cent, churn_cost_cent, c_total_cent,
        ev_exact, ev_cent, roi, hitrate): frozen Dataclasses.

    evaluate(outcomes, c_in_cent, churn_cost_cent) -> Valuation
    is_hit(v: Valuation, c_max_cent: int, hitrate_min: Fraction) -> bool

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (analog `fees._params`).

Entscheidungen, die der Plan offen laesst (pessimistisch, CLAUDE.md):

1. Perzentil-Definition: 3.1 nennt keine Interpolationsregel. Verwendet wird die untere
   Grenze ohne Interpolation (kleinster Preis, dessen kumuliertes Volumen die Schwelle
   erreicht) - der niedrigere und damit pessimistische der beiden ueblichen Werte. Das
   Perzentil selbst steht als `sell_price_percentile` in params.yaml.
2. Unterhalb der kleinsten Schwelle liefert `liquidity_discount` `Fraction(1)` statt eines
   Fehlers: 3.1 sagt dort `sell = 0`, das entscheidet der Aufrufer ueber `sell_from_p25`.
   `L = 1` haelt jede Rechnung, die trotzdem einen sell mitschleppt, konservativ bei 0; das
   Gold-Extra wird dort nicht mehr addiert, weil 1 der Maximalwert von `L` ist.
3. Die Gold-Bedingung "bis >= 10 verkaufte Gold-Outputs im Log" ist nicht Sache dieses
   Moduls; `is_gold` kommt als Flag vom Aufrufer (Trade-Log, Schritt 8).
4. `is_hit` prueft `roi > 0` zusaetzlich zu `roi >= roi_min`, damit ein auf 0 gesetztes
   `roi_min` (harte Untergrenze aus 0.1) nie einen Contract mit `ROI = 0` durchlaesst.
5. 0.1 Bedingung 4 nennt die Volumenschwelle nur fuer Outcomes mit `P(o) >= 5 %`, 3.1
   dagegen ohne Bedingung an `P(o)`. Gelesen wird pessimistisch die Fassung aus 3.1: die
   Liquiditaetsregel gilt fuer ALLE Outcomes. Dafuer gibt es keinen Parameter; `sell_from_*`
   kennt die Wahrscheinlichkeit eines Outcomes gar nicht.

Die Schwellen 100/30/10 stehen nicht als eigene Keys in params.yaml, sondern nur als Suffix
der Keys `ge100/ge30/ge10`; sie werden aus den Key-Namen abgeleitet (`int(key[2:])`, das
Praefix "ge" ist Teil des params-Formats), damit keine Schwelle als Konstante im Code steht.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from tradeup import fees, params

_THRESHOLD_PREFIX = "ge"
"""Praefix der Schwellen-Keys in `params["liquidity_discount"]`; danach steht die Schwelle."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _rate(key: str) -> Fraction:
    """Satz aus params als exakter Bruch. str() umgeht die float64-Ungenauigkeit von 0.25."""
    return Fraction(str(_params()[key]))


def _check_int(value: Any, name: str) -> int:
    """Geld und Volumen sind `int` (CLAUDE.md). `bool` ist kein Betrag, auch wenn es int ist."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} muss int sein (Cent bzw. Stueck), nicht {type(value).__name__}")
    return value


def _check_fraction(value: Any, name: str) -> Fraction:
    """Wahrscheinlichkeiten und Abschlaege sind `Fraction` (CLAUDE.md), nie float."""
    if not isinstance(value, Fraction):
        raise TypeError(f"{name} muss Fraction sein, nicht {type(value).__name__}")
    return value


def p25_volume_weighted(entries: Sequence[tuple[int, int]]) -> int:
    """Volumengewichtetes Perzentil der Stundenmediane (3.1), untere Grenze ohne Interpolation.

    `entries` sind `(kaeuferpreis_cent, volumen)`; gleiche Preise werden aufaddiert. Ohne
    Volumen gibt es keinen Preis: ValueError, der Aufrufer setzt dann `sell = 0` (3.1). Die
    Schwelle wird exakt als `Fraction` verglichen, nie ueber float.
    """
    volume_by_price: Counter[int] = Counter()
    for price, volume in entries:
        _check_int(price, "Preis")
        _check_int(volume, "Volumen")
        if price < 0:
            raise ValueError(f"Preis darf nicht negativ sein: {price}")
        if volume < 0:
            raise ValueError(f"Volumen darf nicht negativ sein: {volume}")
        volume_by_price[price] += volume
    total = sum(volume_by_price.values())
    if total <= 0:
        raise ValueError("kein Volumen in den Stundenmedianen: P25 ist nicht ableitbar")
    threshold = _rate("sell_price_percentile") * total
    cumulative = 0
    for price in sorted(volume_by_price):
        cumulative += volume_by_price[price]
        if cumulative >= threshold:
            return price
    raise ValueError(f"Perzentil-Schwelle {threshold} liegt ueber dem Gesamtvolumen {total}")


def _validate_price_and_volume(price_cent: int, volume_30d: int) -> None:
    """Preis und Volumen sind nicht negative `int`; sonst TypeError bzw. ValueError."""
    _check_int(price_cent, "Preis")
    _check_int(volume_30d, "Volumen")
    if price_cent < 0:
        raise ValueError(f"Preis darf nicht negativ sein: {price_cent}")
    if volume_30d < 0:
        raise ValueError(f"Volumen darf nicht negativ sein: {volume_30d}")


def _sell_is_zero(price_cent: int, volume_30d: int) -> bool:
    """Nullregeln aus 3.1 / 0.1 Bed. 4 und 5: zu wenig Volumen oder ueber `steam_max_price`."""
    p = _params()
    return volume_30d < int(p["n_sales_min"]) or price_cent > int(p["steam_max_price"])


def sell_from_p25(p25_cent: int, volume_30d: int) -> int:
    """`sell(o) = net(P25)` mit den Nullregeln aus 3.1; exakte Gebuehrenformel aus `fees`."""
    _validate_price_and_volume(p25_cent, volume_30d)
    if _sell_is_zero(p25_cent, volume_30d):
        return 0
    return fees.net_from_buyer_price(p25_cent)


def sell_from_buy_order(highest_buy_order_cent: int | None, volume_30d: int) -> int:
    """Fallback ohne pricehistory (3.1): `sell(o) = net(hoechste Buy Order)`.

    Ohne Buy Order (`None` oder 0) gibt es keinen Preis; dann ist `sell = 0`. Geschaetzt wird
    nichts (CLAUDE.md).
    """
    _check_int(volume_30d, "Volumen")
    if volume_30d < 0:
        raise ValueError(f"Volumen darf nicht negativ sein: {volume_30d}")
    if highest_buy_order_cent is None:
        return 0
    _validate_price_and_volume(highest_buy_order_cent, volume_30d)
    if highest_buy_order_cent == 0:
        return 0
    if _sell_is_zero(highest_buy_order_cent, volume_30d):
        return 0
    return fees.net_from_buyer_price(highest_buy_order_cent)


def liquidity_discount(volume_30d: int, is_gold: bool) -> Fraction:
    """Liquiditaetsabschlag `L(o)` aus 3.1; die Schwellen kommen aus den Key-Namen von params.

    Unterhalb der kleinsten Schwelle `Fraction(1)` (voller Abschlag, Entscheidung 2). Sonst
    der Wert der groessten erreichten Schwelle, bei `is_gold` zuzueglich
    `gold_extra_discount`. Ein Ergebnis ausserhalb `[0,1]` ist ein Konfigurationsfehler und
    wird gemeldet, nicht gekappt.
    """
    _check_int(volume_30d, "Volumen")
    if volume_30d < 0:
        raise ValueError(f"Volumen darf nicht negativ sein: {volume_30d}")
    table = dict(_params()["liquidity_discount"])
    thresholds = sorted(
        ((int(key[len(_THRESHOLD_PREFIX):]), key) for key in table), reverse=True
    )
    for threshold, key in thresholds:
        if volume_30d >= threshold:
            discount = Fraction(str(table[key]))
            if is_gold:
                discount += _rate("gold_extra_discount")
            if not Fraction(0) <= discount <= Fraction(1):
                raise ValueError(f"Liquiditaetsabschlag liegt ausserhalb [0,1]: {discount}")
            return discount
    return Fraction(1)


def effective_sell(sell_cent: int, discount: Fraction) -> int:
    """`floor(sell x (1 - L))` in Cent; abgerundet, weil Bruchteile eines Cents nicht fliessen."""
    _check_int(sell_cent, "sell")
    _check_fraction(discount, "Abschlag")
    if sell_cent < 0:
        raise ValueError(f"sell darf nicht negativ sein: {sell_cent}")
    if not Fraction(0) <= discount <= Fraction(1):
        raise ValueError(f"Liquiditaetsabschlag liegt ausserhalb [0,1]: {discount}")
    return math.floor(sell_cent * (Fraction(1) - discount))


@dataclass(frozen=True)
class Outcome:
    """Ein Outcome eines Contracts: `P(o)`, `sell(o)` in Cent und `L(o)`."""

    prob: Fraction
    sell_cent: int
    discount: Fraction


@dataclass(frozen=True)
class Valuation:
    """Bewertung eines Kandidaten nach "Definitionen": Kosten, EV, ROI, HitRate."""

    c_in_cent: int
    churn_cost_cent: int
    c_total_cent: int
    ev_exact: Fraction
    ev_cent: int
    roi: Fraction
    hitrate: Fraction


def _validate_outcomes(outcomes: Sequence[Outcome]) -> None:
    """Typen und Wertebereiche je Outcome; Summe der Wahrscheinlichkeiten exakt 1 (2.1)."""
    if not outcomes:
        raise ValueError("keine Outcomes: EV ist nicht berechenbar")
    for outcome in outcomes:
        _check_fraction(outcome.prob, "P(o)")
        _check_fraction(outcome.discount, "L(o)")
        _check_int(outcome.sell_cent, "sell(o)")
        if outcome.prob <= Fraction(0):
            raise ValueError(f"P(o) muss positiv sein: {outcome.prob}")
        if outcome.sell_cent < 0:
            raise ValueError(f"sell(o) darf nicht negativ sein: {outcome.sell_cent}")
        if not Fraction(0) <= outcome.discount <= Fraction(1):
            raise ValueError(f"L(o) liegt ausserhalb [0,1]: {outcome.discount}")
    total = sum((outcome.prob for outcome in outcomes), Fraction(0))
    if total != Fraction(1):
        raise ValueError(f"Summe der Wahrscheinlichkeiten ist nicht exakt 1: {total}")


def evaluate(outcomes: Sequence[Outcome], c_in_cent: int, churn_cost_cent: int) -> Valuation:
    """EV, ROI und HitRate nach "Definitionen"; `C_total = C_in + churn_cost`.

    `EV = Summe P(o) x sell(o) x (1 - L(o))` exakt als `Fraction`, `ev_cent` pessimistisch
    abgerundet. `HitRate` zaehlt nur Outcomes mit `effective_sell > C_total`: Break-even ist
    kein Treffer.
    """
    _validate_outcomes(outcomes)
    _check_int(c_in_cent, "C_in")
    _check_int(churn_cost_cent, "churn_cost")
    if c_in_cent <= 0:
        raise ValueError(f"C_in muss positiv sein: {c_in_cent}")
    if churn_cost_cent < 0:
        raise ValueError(f"churn_cost darf nicht negativ sein: {churn_cost_cent}")
    c_total_cent = c_in_cent + churn_cost_cent
    ev_exact = Fraction(0)
    hitrate = Fraction(0)
    for outcome in outcomes:
        realised = effective_sell(outcome.sell_cent, outcome.discount)
        ev_exact += outcome.prob * realised
        if realised > c_total_cent:
            hitrate += outcome.prob
    return Valuation(
        c_in_cent=c_in_cent,
        churn_cost_cent=churn_cost_cent,
        c_total_cent=c_total_cent,
        ev_exact=ev_exact,
        ev_cent=math.floor(ev_exact),
        roi=ev_exact / c_total_cent - Fraction(1),
        hitrate=hitrate,
    )


def is_hit(v: Valuation, c_max_cent: int, hitrate_min: Fraction) -> bool:
    """Treffer nach 0.1, Bedingungen 0-2, plus `ROI > 0` aus dem Nutzerfluss.

    `roi > 0` steht zusaetzlich zu `roi >= roi_min`, weil `roi_min` auf 0 gesetzt werden darf
    (harte Untergrenze aus 0.1) und die App nie Contracts mit `ROI <= 0` zeigt.
    """
    _check_int(c_max_cent, "C_max")
    _check_fraction(hitrate_min, "HR_min")
    return (
        v.c_total_cent <= c_max_cent
        and v.roi > Fraction(0)
        and v.roi >= _rate("roi_min")
        and v.hitrate >= hitrate_min
    )
