"""Schritt 11 - Beschaffung. Spezifikation: docs/PLAN.md 3.2, 0.1 Bed. 3, "Definitionen".

Plan-Wortlaut, der hier umgesetzt wird:

3.2 "Drei Beschaffungswege": "`C_total = min` ueber die verfuegbaren Wege; alle werden
gerechnet, der gewaehlte Weg wird angezeigt."

    Weg A - Steam Buy Orders (Float unbekannt, Status "geplant")
    p          = p_uniform(skin, Float-Budget) x p_pessimism   (p_pessimism Default 0.5, A4)
    Kaeufe     = ceil(10 / p)
    Rejects    = Kaeufe - 10
    Verlust_je_Reject = P_order - net(P_order)                 # Rueckverkauf zum Orderpreis
    churn_cost = Rejects x Verlust_je_Reject
    C_in       = 10 x P_order
    T_beschaffung = Kaeufe / V_tag

    Weg B1: C_in = Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings mit
            norm <= Float-Budget;  churn_cost = 0;  T_beschaffung = 0 (sofort kaufbar)
    Weg B2: C_in = [Summe CSFloat-Preis + Kaeufergebuehren] / r;  churn_cost = 0;
            T_beschaffung = 0 + ggf. 7 d Trade Protection (A3, pessimistisch: 7 d)

"`p_uniform` = Anteil von `[min, max]`, der `norm <= Budget` erfuellt = Budget selbst (bei
Gleichverteilung des Roh-Floats)."

0.1 Bed. 3 "Beschaffbarkeit": A: `T_beschaffung = ceil(10/p) / V_tag <= T_max` mit `V_tag` =
Verkaeufe pro Tag zu Kaeuferpreis <= Orderpreis, `T_max` = `t_max_days_way_a`. B1: n Listings
mit aufgeloestem Float, `norm <= Float-Budget`. B2: wie B1, Preise `/ r`.

"Definitionen": `C_in` Kaufpreis der n Inputs, `churn_cost` Reject-Verluste (0 bei B1/B2),
`C_total = C_in + churn_cost`, `r in (0,1)`.

Dieses Modul rechnet nur. Orderpreis, Verkaeufe je Tag und Listing-Preise kommen als
Argumente vom Aufrufer (Schritte 9/10/12); es werden keine Marktdaten geholt (CLAUDE.md).

Alle Zahlen kommen aus params.yaml: `p_pessimism`, `fx_r_initial`, `t_max_days_way_a`,
`b2_trade_protection_days`; die Gebuehrensaetze ueber `tradeup.fees`. `n` ist ein Argument,
keine Konstante. Geld ist Cent als `int` (`bool` ist kein Betrag), `p`, `r` und Tage sind
`Fraction`; ein `float` an einer solchen Stelle ist ein `TypeError`, kein still gerundeter
Wert. Vergleiche gegen 0 und 1 sind strukturelle Grenzen (kein Budget, voller Anteil, offene
Grenzen von `r`), keine Parameter.

Signaturen:

    p_way_a(float_budget: Fraction) -> Fraction
        `p_uniform x p_pessimism` mit `p_uniform = min(max(budget, 0), 1)`; Budget <= 0 ->
        `Fraction(0)`. Der Aufrufer wandelt den float64-Wert `avgNorm_max` aus floatcalc
        selbst exakt per `Fraction(avg)`.

    WayA(p, purchases, rejects, loss_per_reject_cent, churn_cost_cent, c_in_cent,
        c_total_cent, t_days) - frozen Dataclass.
    way_a(order_price_cent: int, float_budget: Fraction, n: int, v_per_day: Fraction)
            -> WayA | None
    way_a_procurable(w: WayA) -> bool

    WayB(way, c_in_cent, churn_cost_cent, c_total_cent, t_days, prices_cent) - frozen.
    way_b1(eligible_prices_cent: Sequence[int], n: int) -> WayB | None
    way_b2(eligible_prices_eur_cent_incl_fees: Sequence[int], n: int, r: Fraction)
            -> WayB | None
    default_r() -> Fraction
    way_name(w: WayA | WayB) -> str
    WAY_ORDER: tuple[str, ...]
    choose_cheapest(ways: Sequence[WayA | WayB | None]) -> WayA | WayB | None

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (analog `fees._params`).

Entscheidungen, die der Plan offen laesst (pessimistisch, CLAUDE.md):

1. `v_per_day < 0` ist ein Datenfehler und ergibt ValueError, nicht `t_days = None`.
   "Verkaeufe pro Tag" (0.1 Bed. 3) ist nie negativ; ein stillschweigendes "nicht
   beschaffbar" wuerde den Fehler verstecken. Bei `v_per_day == 0` gibt es keinen
   Durchsatz: `t_days = None` und damit nicht beschaffbar - nicht "sofort".
2. `way_b2` bekommt Euro-Cent-Endpreise, in denen die CSFloat-Kaeufergebuehren bereits
   stecken; dieser Satz ist im Plan nicht parametrisiert, also bleibt er beim Aufrufer.
   `prices_cent` bleibt deshalb bei B2 in Euro-Cent (Waehrung der Eingabe), umgerechnet
   wird nur die Summe: `c_in = ceil(Summe / r)` in Steam-Cent, genau eine Division.
3. B1/B2 lesen 0.1 Bed. 3 als "es existieren n zulaessige Listings": weniger als n
   Eingabepreise -> `None`. Die Filterung auf `norm <= Float-Budget` macht der Aufrufer
   (search.py, Schritt 12); die Teilbedingung "Summe <= C_in" ist hier gegenstandslos,
   weil `C_in` genau diese Summe ist.
4. Kostengleichstand in `choose_cheapest` entscheidet `WAY_ORDER`: B1 (sofort kaufbar,
   kein Churn) vor B2 (ggf. Trade Protection) vor A (Reject-Risiko und Wartezeit).
5. Aufgerundet wird, wo Rundung noetig ist (Kaeufe, Euro->Steam-Umrechnung): pessimistisch
   zulasten des Kandidaten.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from tradeup import fees, params


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _rate(key: str) -> Fraction:
    """Satz aus params als exakter Bruch. str() umgeht die float64-Ungenauigkeit von 0.7."""
    return Fraction(str(_params()[key]))


def _days(key: str) -> Fraction:
    """Tagesangabe aus params als exakter Bruch; Tage sind ganze Tage (A3, T_max)."""
    return Fraction(int(_params()[key]))


def _check_int(value: Any, name: str) -> int:
    """Geld und Stueckzahl sind `int` (CLAUDE.md). `bool` ist kein Betrag, auch wenn es int ist."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} muss int sein (Cent bzw. Stueck), nicht {type(value).__name__}")
    return value


def _check_fraction(value: Any, name: str) -> Fraction:
    """Wahrscheinlichkeiten, Wechselkurs und Tage sind `Fraction` (CLAUDE.md), nie float."""
    if not isinstance(value, Fraction):
        raise TypeError(f"{name} muss Fraction sein, nicht {type(value).__name__}")
    return value


def _check_n(n: Any) -> int:
    """`n` ist die Zahl der Inputs (10 oder 5, "Definitionen") und kommt vom Aufrufer."""
    _check_int(n, "n")
    if n <= 0:
        raise ValueError(f"n muss positiv sein: {n}")
    return n


def _cheapest_prices(prices: Sequence[Any], n: int) -> tuple[int, ...] | None:
    """Die n guenstigsten Preise aufsteigend; weniger als n zulaessige Listings -> None.

    Geprueft wird die ganze Eingabe, nicht nur die Auswahl: ein Preis von 0 oder darunter ist
    ein Datenfehler und wird gemeldet, nicht uebergangen (CLAUDE.md, nichts schaetzen).
    """
    checked: list[int] = []
    for price in prices:
        _check_int(price, "Preis")
        if price <= 0:
            raise ValueError(f"Preis muss positiv sein: {price}")
        checked.append(price)
    if len(checked) < n:
        return None
    return tuple(sorted(checked)[:n])


def p_way_a(float_budget: Fraction) -> Fraction:
    """Trefferquote bei Weg A (3.2): `p_uniform x p_pessimism`.

    `p_uniform` ist der Anteil von `[min, max]` mit `norm <= Budget` und damit bei
    Gleichverteilung das Budget selbst, gekappt auf `[0, 1]`: ein Budget ueber 1 kann keine
    hoehere Trefferquote bedeuten, ein Budget von 0 oder darunter trifft nie.
    """
    _check_fraction(float_budget, "Float-Budget")
    p_uniform = min(max(float_budget, Fraction(0)), Fraction(1))
    return p_uniform * _rate("p_pessimism")


@dataclass(frozen=True)
class WayA:
    """Weg A - Steam Buy Orders (3.2). `t_days` ist `None`, wenn `V_tag = 0` ist."""

    p: Fraction
    purchases: int
    rejects: int
    loss_per_reject_cent: int
    churn_cost_cent: int
    c_in_cent: int
    c_total_cent: int
    t_days: Fraction | None


@dataclass(frozen=True)
class WayB:
    """Weg B1/B2 - gekaufte Listings (3.2). `prices_cent` in der Waehrung der Eingabe."""

    way: str
    c_in_cent: int
    churn_cost_cent: int
    c_total_cent: int
    t_days: Fraction
    prices_cent: tuple[int, ...]


def way_a(
    order_price_cent: int, float_budget: Fraction, n: int, v_per_day: Fraction
) -> WayA | None:
    """Beschaffung ueber Buy Orders nach 3.2; `None`, wenn kein Kauf je das Budget trifft.

    `Verlust_je_Reject` kommt aus der exakten Gebuehrenformel (`fees.net_from_buyer_price`),
    nie aus einem Naeherungsfaktor. `T_beschaffung = Kaeufe / V_tag` bleibt exakt als
    `Fraction`; ohne Durchsatz gibt es keine Beschaffungsdauer.
    """
    _check_int(order_price_cent, "Orderpreis")
    if order_price_cent <= 0:
        raise ValueError(f"Orderpreis muss positiv sein: {order_price_cent}")
    _check_n(n)
    _check_fraction(v_per_day, "V_tag")
    if v_per_day < Fraction(0):
        raise ValueError(f"Verkaeufe je Tag koennen nicht negativ sein: {v_per_day}")
    p = p_way_a(float_budget)
    if p == Fraction(0):
        return None
    purchases = math.ceil(Fraction(n) / p)
    rejects = purchases - n
    loss_per_reject_cent = order_price_cent - fees.net_from_buyer_price(order_price_cent)
    churn_cost_cent = rejects * loss_per_reject_cent
    c_in_cent = n * order_price_cent
    t_days = None if v_per_day == Fraction(0) else Fraction(purchases) / v_per_day
    return WayA(
        p=p,
        purchases=purchases,
        rejects=rejects,
        loss_per_reject_cent=loss_per_reject_cent,
        churn_cost_cent=churn_cost_cent,
        c_in_cent=c_in_cent,
        c_total_cent=c_in_cent + churn_cost_cent,
        t_days=t_days,
    )


def way_a_procurable(w: WayA) -> bool:
    """0.1 Bed. 3 A: `T_beschaffung <= T_max` aus `t_max_days_way_a`; ohne Dauer kein Weg A."""
    return w.t_days is not None and w.t_days <= _days("t_max_days_way_a")


def way_b1(eligible_prices_cent: Sequence[int], n: int) -> WayB | None:
    """Weg B1 (3.2): Summe der n guenstigsten aufgeloesten Steam-Listings, sofort kaufbar.

    Die Eingabe sind Kaeuferpreise in Steam-Cent, die `norm <= Float-Budget` bereits
    erfuellen; die Filterung macht der Aufrufer. Weniger als n Listings -> `None`
    (0.1 Bed. 3 B1).
    """
    _check_n(n)
    prices = _cheapest_prices(eligible_prices_cent, n)
    if prices is None:
        return None
    c_in_cent = sum(prices)
    return WayB(
        way="B1",
        c_in_cent=c_in_cent,
        churn_cost_cent=0,
        c_total_cent=c_in_cent,
        t_days=Fraction(0),
        prices_cent=prices,
    )


def way_b2(
    eligible_prices_eur_cent_incl_fees: Sequence[int], n: int, r: Fraction
) -> WayB | None:
    """Weg B2 (3.2): CSFloat-Listings in Euro, `C_in = [Summe + Kaeufergebuehren] / r`.

    Die Preise sind Euro-Cent-Endpreise inklusive Kaeufergebuehren; umgerechnet wird nur die
    Summe, aufgerundet zulasten des Kandidaten. `t_days` ist die Trade Protection aus params
    (A3, pessimistisch 7 d).
    """
    _check_n(n)
    _check_fraction(r, "r")
    if not Fraction(0) < r < Fraction(1):
        raise ValueError(f"r muss in (0,1) liegen: {r}")
    prices = _cheapest_prices(eligible_prices_eur_cent_incl_fees, n)
    if prices is None:
        return None
    c_in_cent = math.ceil(Fraction(sum(prices)) / r)
    return WayB(
        way="B2",
        c_in_cent=c_in_cent,
        churn_cost_cent=0,
        c_total_cent=c_in_cent,
        t_days=_days("b2_trade_protection_days"),
        prices_cent=prices,
    )


def default_r() -> Fraction:
    """`fx_r_initial` aus params - A6, pessimistisch 0.70 bis zur ersten Messung (3.1)."""
    return _rate("fx_r_initial")


def way_name(w: WayA | WayB) -> str:
    """Name des Wegs fuer die Anzeige (3.2) und die Reihenfolge bei Gleichstand."""
    return "A" if isinstance(w, WayA) else w.way


WAY_ORDER: tuple[str, ...] = ("B1", "B2", "A")
"""Vorzug bei Kostengleichstand: B1 vor B2 vor A (Entscheidung 4)."""


def _is_available(w: WayA | WayB | None) -> bool:
    """Verfuegbar heisst: es gibt den Weg und er ist beschaffbar (0.1 Bed. 3)."""
    if w is None:
        return False
    if isinstance(w, WayA):
        return way_a_procurable(w)
    return True


def choose_cheapest(ways: Sequence[WayA | WayB | None]) -> WayA | WayB | None:
    """3.2: `C_total = min` ueber die verfuegbaren Wege; nichts verfuegbar -> `None`."""
    available = [w for w in ways if _is_available(w)]
    if not available:
        return None
    return min(available, key=lambda w: (w.c_total_cent, WAY_ORDER.index(way_name(w))))
