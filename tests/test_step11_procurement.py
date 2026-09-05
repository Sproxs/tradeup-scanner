"""Schritt 11 - Gate-Test Beschaffung (PLAN.md 3.2, 0.1 Bed. 3, "Definitionen", Anhang A).

Plan-Wortlaut, der hier geprueft wird.

3.2 "Drei Beschaffungswege": "`C_total = min` ueber die verfuegbaren Wege; alle werden
gerechnet, der gewaehlte Weg wird angezeigt."

    Weg A - Steam Buy Orders (Float unbekannt, Status "geplant")
    p          = p_uniform(skin, Float-Budget) x p_pessimism    (p_pessimism Default 0.5, A4)
    Kaeufe     = ceil(10 / p)
    Rejects    = Kaeufe - 10
    Verlust_je_Reject = P_order - net(P_order)                  # Rueckverkauf zum Orderpreis
    churn_cost = Rejects x Verlust_je_Reject
    C_in       = 10 x P_order
    T_beschaffung = Kaeufe / V_tag

"Bei `P_order = 0.19`: `net = 0.17`, Verlust 2 ct je Reject. Mit `p = 0.125` (0.25 x 0.5):
80 Kaeufe, 70 Rejects, `churn_cost = 1,40 S` auf `C_in = 1,90 S`. Weg A ist damit fast immer
teurer als B1 - das ist die pessimistische Absicht." Das ist der Gate-Test dieses Schritts
(docs/TASKS.md Zeile 11: "Beispiel A: p=0.125 -> 80 Kaeufe, churn 140 ct").

"`p_uniform` = Anteil von `[min, max]`, der `norm <= Budget` erfuellt = Budget selbst (bei
Gleichverteilung des Roh-Floats)."

    Weg B1: C_in = Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings mit
            norm <= Float-Budget;  churn_cost = 0;  T_beschaffung = 0 (sofort kaufbar)
    Weg B2: C_in = [Summe CSFloat-Preis + Kaeufergebuehren] / r;  churn_cost = 0;
            T_beschaffung = 0 + ggf. 7 d Trade Protection (A3, pessimistisch: 7 d)

0.1 Bedingung 3 "Beschaffbarkeit": A: `T_beschaffung = ceil(10/p) / V_tag <= T_max` mit
`V_tag` = Verkaeufe pro Tag zu Kaeuferpreis <= Orderpreis, `T_max` = `t_max_days_way_a`.
B1: n Listings mit aufgeloestem Float, `norm <= Float-Budget`, Summe `<= C_in`. B2: wie B1,
Preise `/ r`.

"Definitionen": `C_in` Kaufpreis der n Inputs, `churn_cost` Reject-Verluste (0 bei B1/B2),
`C_total = C_in + churn_cost`, `r in (0,1)`, `p` = Trefferquote bei Weg A, "Funktion von
(Skin, Float-Budget), nicht Skin-Konstante". 3.1: "Bis zur ersten Messung pessimistisch
`r = 0.70`" (A6). Anhang A: A3 (7 d), A4 (`p_pessimism = 0.5`).

Dieses Modul rechnet nur; es holt keine Marktdaten. Orderpreis, Verkaeufe/Tag und
Listing-Preise kommen als Argumente vom Aufrufer (Schritte 9/10/12). Kein Netzwerk.

Alle Zahlen kommen aus params.yaml (CLAUDE.md): `p_pessimism`, `fx_r_initial`,
`t_max_days_way_a`, `b2_trade_protection_days`, `n_inputs_standard`, `n_inputs_gold`; die
Gebuehrensaetze ueber `tradeup.fees`. In dieser Datei steht keine dieser Zahlen als
Sollwert-Literal; solche Sollwerte werden aus `params.load()` abgeleitet. Handrechnungen und
die Zahlen des Plan-Beispiels (19, 17, 2, 80, 70, 140, 190) stehen als Literal, weil sie so
im Plan stehen. Insbesondere ist `n` ein Argument, keine Konstante im Modul.

Geld ist Cent als `int` (`bool` ist kein Betrag), `p`, `r` und Tage sind `Fraction`
(CLAUDE.md). Ein `float` an einer solchen Stelle ist ein `TypeError`, kein still gerundeter
Wert. Aufgerundet wird, wo Rundung noetig ist (Kaeufe, Euro->Steam-Umrechnung): pessimistisch.

Festgelegte oeffentliche API von `src/tradeup/procurement.py`:

    p_way_a(float_budget: Fraction) -> Fraction
        `p_uniform x p_pessimism` mit `p_uniform = min(max(budget, 0), 1)` (3.2: der Anteil
        von [min, max] mit norm <= Budget ist bei Gleichverteilung das Budget selbst).
        Budget <= 0 -> `Fraction(0)`. `float` -> TypeError; der Aufrufer wandelt den
        float64-Wert `avgNorm_max` aus floatcalc selbst exakt per `Fraction(avg)`.

    @dataclass(frozen=True) WayA(p: Fraction, purchases: int, rejects: int,
        loss_per_reject_cent: int, churn_cost_cent: int, c_in_cent: int, c_total_cent: int,
        t_days: Fraction | None)
        `t_days = purchases / v_per_day`, `None` bei `v_per_day == 0` (kein Durchsatz, also
        nicht beschaffbar - nicht "sofort").

    way_a(order_price_cent: int, float_budget: Fraction, n: int, v_per_day: Fraction)
            -> WayA | None
        `None`, wenn `p == 0` (kein Kauf trifft je das Budget). Sonst
        `purchases = ceil(n / p)` exakt ueber Fraction, `rejects = purchases - n`,
        `loss = P_order - fees.net_from_buyer_price(P_order)`, `churn = rejects x loss`,
        `c_in = n x P_order`, `c_total = c_in + churn`.
        `order_price_cent <= 0`, `n <= 0`, `v_per_day < 0` -> ValueError.

    way_a_procurable(w: WayA) -> bool
        0.1 Bed. 3 A: `t_days is not None and t_days <= t_max_days_way_a`.

    @dataclass(frozen=True) WayB(way: str, c_in_cent: int, churn_cost_cent: int,
        c_total_cent: int, t_days: Fraction, prices_cent: tuple[int, ...])
        `way in {"B1","B2"}` (Domaenenwerte aus 1.2). `prices_cent` sind die n gewaehlten
        Preise aufsteigend sortiert, in der Waehrung der Eingabe (B1: S, B2: E).

    way_b1(eligible_prices_cent: Sequence[int], n: int) -> WayB | None
        Eingabe: Kaeuferpreise der aufgeloesten Steam-Listings, die bereits
        `norm <= Float-Budget` erfuellen (die Filterung macht search.py, Schritt 12).
        Nimmt die n guenstigsten; weniger als n -> `None`. `churn_cost = 0`,
        `t_days = Fraction(0)`.

    way_b2(eligible_prices_eur_cent_incl_fees: Sequence[int], n: int, r: Fraction)
            -> WayB | None
        Preise in Euro-Cent, Kaeufergebuehren bereits enthalten (der Gebuehrensatz von
        CSFloat ist im Plan nicht parametrisiert; der Aufrufer liefert den Endpreis).
        `c_in = ceil(Summe der n guenstigsten / r)` (pessimistisch aufgerundet),
        `churn_cost = 0`, `t_days = Fraction(b2_trade_protection_days)`.
        `r` ausserhalb `(0,1)` -> ValueError ("Definitionen": `r in (0,1)`).

    default_r() -> Fraction
        `Fraction(str(fx_r_initial))` - A6, pessimistisch 0.70 bis zur ersten Messung (3.1).

    way_name(w: WayA | WayB) -> str  ->  "A" bzw. `w.way`
    WAY_ORDER: tuple[str, ...] = ("B1", "B2", "A")   # Vorzug bei Kostengleichstand

    choose_cheapest(ways: Sequence[WayA | WayB | None]) -> WayA | WayB | None
        3.2: Minimum von `c_total_cent` ueber die verfuegbaren Wege. `None`-Eintraege und
        ein nicht beschaffbarer WayA (0.1 Bed. 3) zaehlen nicht als verfuegbar. Bei
        Gleichstand gilt `WAY_ORDER`: B1 vor B2 vor A - B1 ist sofort kaufbar und ohne
        Churn, B2 wartet ggf. auf Trade Protection, A hat Reject-Risiko und Wartezeit.
        Nichts verfuegbar -> `None`.

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (analog `fees._params`).

Abweichung von der Vorgabe, begruendet: `v_per_day < 0` ist ein Datenfehler und ergibt
ValueError, nicht `t_days = None`. "Verkaeufe pro Tag" (0.1 Bed. 3) ist nie negativ; ein
stillschweigendes "nicht beschaffbar" wuerde den Fehler verstecken. Bei `v_per_day == 0`
bleibt es wie vorgegeben bei `t_days = None`.
"""
from __future__ import annotations

import dataclasses
import math
from fractions import Fraction

import pytest

from tradeup import fees, params, procurement

_P = params.load()
P_PESSIMISM = Fraction(str(_P["p_pessimism"]))
T_MAX = Fraction(str(_P["t_max_days_way_a"]))
R_INITIAL = Fraction(str(_P["fx_r_initial"]))
B2_HOLD = Fraction(str(_P["b2_trade_protection_days"]))
N_STANDARD = int(_P["n_inputs_standard"])
N_GOLD = int(_P["n_inputs_gold"])


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step01_fees.py)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(procurement, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


def _hand_built_way_a(c_total_cent, t_days):
    """WayA mit gesetzten Kosten/Zeit fuer `choose_cheapest`; die Rechnung prueft `way_a`."""
    return procurement.WayA(
        p=Fraction(1, 8),
        purchases=80,
        rejects=80 - N_STANDARD,
        loss_per_reject_cent=2,
        churn_cost_cent=140,
        c_in_cent=c_total_cent - 140,
        c_total_cent=c_total_cent,
        t_days=t_days,
    )


def _hand_built_way_b(way, c_total_cent):
    """WayB mit gesetzten Kosten fuer `choose_cheapest`; die Rechnung prueft `way_b1/way_b2`."""
    return procurement.WayB(
        way=way,
        c_in_cent=c_total_cent,
        churn_cost_cent=0,
        c_total_cent=c_total_cent,
        t_days=Fraction(0) if way == "B1" else B2_HOLD,
        prices_cent=(),
    )


# --- params und Modulzugriff ------------------------------------------------------------------

def test_step11_params_have_required_keys():
    for key in (
        "p_pessimism",
        "fx_r_initial",
        "t_max_days_way_a",
        "b2_trade_protection_days",
        "n_inputs_standard",
        "n_inputs_gold",
    ):
        assert key in _P, f"params.yaml: {key} fehlt"
    assert Fraction(0) < P_PESSIMISM <= Fraction(1)
    assert Fraction(0) < R_INITIAL < Fraction(1), "Definitionen: r in (0,1)"
    assert T_MAX > 0 and N_STANDARD > N_GOLD > 0


def test_step11_pessimistic_placeholders_of_annex_a():
    """A3: 7 d Trade Protection fuer B2; A6: r <= 0.70; A4: p_pessimism <= 0.5."""
    assert B2_HOLD >= Fraction(7), "A3, pessimistisch: mindestens 7 d"
    assert R_INITIAL <= Fraction(7, 10), "A6, pessimistisch: hoechstens 0.70"
    assert P_PESSIMISM <= Fraction(1, 2), "A4, pessimistisch: hoechstens 0.5"


def test_step11_module_reads_params_through_one_helper():
    """`procurement._params()` ist der einzige Zugriff des Moduls auf params.yaml."""
    assert procurement._params() == params.load()


def test_step11_module_does_no_network_access():
    """3.2 rechnet nur; Marktdaten kommen als Argumente (CLAUDE.md, conftest sperrt Sockets)."""
    source = (procurement.__file__ or "").replace("\\", "/")
    assert source.endswith("src/tradeup/procurement.py")
    with open(source, encoding="utf-8") as fh:
        text = fh.read()
    for forbidden in ("import requests", "import urllib", "import http", "import socket"):
        assert forbidden not in text, f"Weg-Modul darf nicht netzwerken: {forbidden}"


# --- GATE: Weg-A-Beispiel aus 3.2 -------------------------------------------------------------

def test_step11_gate_way_a_example_from_plan():
    """3.2: P_order 0.19, p = 0.125 -> 80 Kaeufe, 70 Rejects, churn 1,40 S auf C_in 1,90 S."""
    assert P_PESSIMISM == Fraction(1, 2), "Plan-Beispiel gilt fuer p_pessimism 0.5 (A4)"
    assert fees.net_from_buyer_price(19) == 17, "3.2: net(0.19) = 0.17"
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    assert w.p == Fraction(1, 8)
    assert w.purchases == 80
    assert w.rejects == 70
    assert w.loss_per_reject_cent == 2
    assert w.churn_cost_cent == 140
    assert w.c_in_cent == 190
    assert w.c_total_cent == 330
    assert w.t_days == Fraction(8)  # 80 Kaeufe / 10 Verkaeufe je Tag


def test_step11_gate_p_is_derived_from_params_not_hardcoded():
    """`p = p_uniform x p_pessimism`: 0.125 folgt aus 0.25 und dem Parameter, nicht aus Code."""
    assert procurement.p_way_a(Fraction(1, 4)) == Fraction(1, 4) * P_PESSIMISM


def test_step11_gate_example_is_not_procurable_within_t_max():
    """0.1 Bed. 3 A: 8 d Beschaffung > `t_max_days_way_a` -> kein Treffer ueber Weg A."""
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    assert w.t_days > T_MAX
    assert procurement.way_a_procurable(w) is False


def test_step11_way_a_is_more_expensive_than_b1_in_the_plan_example():
    """3.2: "Weg A ist damit fast immer teurer als B1" - 330 gegen 190 bei gleichem Preis."""
    a = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(100))
    b1 = procurement.way_b1([19] * N_STANDARD, n=N_STANDARD)
    assert b1.c_total_cent == 190
    assert a.c_total_cent == 330
    assert procurement.choose_cheapest([a, b1]) is b1


# --- Weg A: p ----------------------------------------------------------------------------------

def test_step11_p_way_a_uses_p_pessimism_from_params(monkeypatch):
    """A4-Faktor kommt aus params: mit 1.0 trifft jeder vierte Kauf -> 40 statt 80 Kaeufe."""
    _patch_params(monkeypatch, p_pessimism=1.0)
    assert procurement.p_way_a(Fraction(1, 4)) == Fraction(1, 4)
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    assert w.purchases == 40 and w.rejects == 30
    assert w.churn_cost_cent == 60 and w.c_in_cent == 190 and w.c_total_cent == 250


def test_step11_p_way_a_caps_budget_at_one():
    """`p_uniform` ist ein Anteil: ein Budget ueber 1 kann die Trefferquote nicht erhoehen."""
    assert procurement.p_way_a(Fraction(3, 2)) == P_PESSIMISM
    assert procurement.p_way_a(Fraction(1)) == P_PESSIMISM


@pytest.mark.parametrize("budget", [Fraction(0), Fraction(-1, 4), Fraction(-3)])
def test_step11_p_way_a_is_zero_without_budget(budget):
    """Budget <= 0: kein Roh-Float erfuellt `norm <= Budget`."""
    assert procurement.p_way_a(budget) == Fraction(0)


@pytest.mark.parametrize("budget", [Fraction(0), Fraction(-1, 4)])
def test_step11_way_a_without_chance_is_none(budget):
    """`p == 0`: `ceil(n/p)` existiert nicht - Weg A ist nicht verfuegbar, nicht "teuer"."""
    assert procurement.way_a(19, budget, n=N_STANDARD, v_per_day=Fraction(10)) is None


@pytest.mark.parametrize("budget", [0.25, 1.0])
def test_step11_budget_must_be_a_fraction(budget):
    """CLAUDE.md: Wahrscheinlichkeiten sind Fraction; float wird nicht still uebernommen."""
    with pytest.raises(TypeError):
        procurement.p_way_a(budget)
    with pytest.raises(TypeError):
        procurement.way_a(19, budget, n=N_STANDARD, v_per_day=Fraction(10))


# --- Weg A: Kaeufe, Rejects, Churn -------------------------------------------------------------

def test_step11_way_a_rounds_purchases_up():
    """`Kaeufe = ceil(n/p)`: Budget 0.30 -> p = 0.15 -> 10/0.15 = 66,67 -> 67 Kaeufe."""
    assert P_PESSIMISM == Fraction(1, 2), "Handrechnung gilt fuer p_pessimism 0.5 (A4)"
    w = procurement.way_a(100, Fraction(3, 10), n=N_STANDARD, v_per_day=Fraction(10))
    assert w.p == Fraction(3, 20)
    assert w.purchases == 67 == math.ceil(Fraction(N_STANDARD) / Fraction(3, 20))
    assert w.rejects == 57


@pytest.mark.parametrize(
    ("order_price_cent", "expected_net", "expected_loss"),
    [(19, 17, 2), (115, 100, 15), (3, 1, 2), (1, 0, 1)],
)
def test_step11_loss_per_reject_uses_the_exact_fee_formula(
    order_price_cent, expected_net, expected_loss
):
    """3.2: `Verlust_je_Reject = P_order - net(P_order)`, exakt ueber fees, nie x 0.87."""
    assert fees.net_from_buyer_price(order_price_cent) == expected_net
    w = procurement.way_a(order_price_cent, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    assert w.loss_per_reject_cent == expected_loss
    assert w.churn_cost_cent == w.rejects * expected_loss
    assert w.c_in_cent == N_STANDARD * order_price_cent
    assert w.c_total_cent == w.c_in_cent + w.churn_cost_cent


def test_step11_way_a_n_comes_from_the_caller():
    """`n` ist Argument (10 oder 5, "Definitionen"); im Modul steht keine 10."""
    gold = procurement.way_a(19, Fraction(1, 4), n=N_GOLD, v_per_day=Fraction(10))
    assert gold.purchases == math.ceil(Fraction(N_GOLD) / (Fraction(1, 4) * P_PESSIMISM))
    assert gold.purchases == 40 and gold.rejects == 40 - N_GOLD
    assert gold.c_in_cent == N_GOLD * 19


def test_step11_way_a_money_and_probability_types():
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    for value in (
        w.purchases,
        w.rejects,
        w.loss_per_reject_cent,
        w.churn_cost_cent,
        w.c_in_cent,
        w.c_total_cent,
    ):
        assert isinstance(value, int) and not isinstance(value, bool)
    assert isinstance(w.p, Fraction) and isinstance(w.t_days, Fraction)


def test_step11_way_a_is_frozen():
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    with pytest.raises(dataclasses.FrozenInstanceError):
        w.c_total_cent = 0


def test_step11_way_b_is_frozen():
    w = procurement.way_b1([19] * N_STANDARD, n=N_STANDARD)
    with pytest.raises(dataclasses.FrozenInstanceError):
        w.c_total_cent = 0


# --- Weg A: Beschaffbarkeit (0.1 Bed. 3) -------------------------------------------------------

def test_step11_way_a_t_days_is_purchases_over_throughput():
    """`T_beschaffung = Kaeufe / V_tag`, exakt als Fraction (hier 80 / 3)."""
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(3))
    assert w.t_days == Fraction(80, 3)
    assert procurement.way_a_procurable(w) is False


def test_step11_way_a_without_throughput_has_no_t_days():
    """V_tag = 0: nichts wird verkauft, also nie beschaffbar - kein "sofort"."""
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(0))
    assert w.t_days is None
    assert procurement.way_a_procurable(w) is False


def test_step11_way_a_procurable_exactly_at_t_max():
    """0.1 Bed. 3 A: `<= T_max` - der Grenzwert selbst zaehlt noch als beschaffbar."""
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(80) / T_MAX)
    assert w.t_days == T_MAX
    assert procurement.way_a_procurable(w) is True


def test_step11_way_a_not_procurable_above_t_max():
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(80) / (T_MAX + 1))
    assert w.t_days == T_MAX + 1
    assert procurement.way_a_procurable(w) is False


def test_step11_t_max_comes_from_params(monkeypatch):
    """Die Schwelle steht in params.yaml, nicht im Modul: 8 d sind mit T_max = 8 beschaffbar."""
    w = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    assert procurement.way_a_procurable(w) is False
    _patch_params(monkeypatch, t_max_days_way_a=8)
    assert procurement.way_a_procurable(w) is True


# --- Weg A: Eingabepruefung --------------------------------------------------------------------

@pytest.mark.parametrize("order_price_cent", [0, -1])
def test_step11_way_a_rejects_non_positive_order_price(order_price_cent):
    """Ein Orderpreis von 0 waere ein Gratis-Contract; es wird nichts geschaetzt (CLAUDE.md)."""
    with pytest.raises(ValueError):
        procurement.way_a(order_price_cent, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))


@pytest.mark.parametrize("order_price_cent", [19.0, Fraction(19), True])
def test_step11_way_a_rejects_non_int_order_price(order_price_cent):
    with pytest.raises(TypeError):
        procurement.way_a(order_price_cent, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))


@pytest.mark.parametrize("n", [0, -1])
def test_step11_way_a_rejects_non_positive_n(n):
    with pytest.raises(ValueError):
        procurement.way_a(19, Fraction(1, 4), n=n, v_per_day=Fraction(10))


@pytest.mark.parametrize("n", [10.0, Fraction(10), True])
def test_step11_way_a_rejects_non_int_n(n):
    with pytest.raises(TypeError):
        procurement.way_a(19, Fraction(1, 4), n=n, v_per_day=Fraction(10))


def test_step11_way_a_rejects_negative_throughput():
    """"Verkaeufe pro Tag" ist nie negativ; ein Datenfehler wird gemeldet, nicht verrechnet."""
    with pytest.raises(ValueError):
        procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(-1))


def test_step11_way_a_rejects_float_throughput():
    with pytest.raises(TypeError):
        procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=10.0)


# --- Weg B1 ------------------------------------------------------------------------------------

def test_step11_way_b1_takes_the_n_cheapest_listings():
    """3.2: "Summe Kaeuferpreis der n guenstigsten aufgeloesten Listings"; Reihenfolge egal."""
    prices = [90, 12, 55, 12, 300, 7, 41, 33, 20, 61, 8, 500]
    w = procurement.way_b1(prices, n=N_STANDARD)
    assert w.way == "B1"
    assert w.prices_cent == (7, 8, 12, 12, 20, 33, 41, 55, 61, 90)
    assert w.c_in_cent == 339 == sum(sorted(prices)[:N_STANDARD])
    assert w.churn_cost_cent == 0
    assert w.c_total_cent == 339
    assert w.t_days == Fraction(0)


def test_step11_way_b1_with_exactly_n_listings():
    w = procurement.way_b1([19] * N_STANDARD, n=N_STANDARD)
    assert len(w.prices_cent) == N_STANDARD
    assert w.c_in_cent == 190 and w.c_total_cent == 190


def test_step11_way_b1_with_too_few_listings_is_none():
    """0.1 Bed. 3 B1: "Es existieren zum Scanzeitpunkt n Listings" - sonst kein Weg B1."""
    assert procurement.way_b1([19] * (N_STANDARD - 1), n=N_STANDARD) is None
    assert procurement.way_b1([], n=N_STANDARD) is None


def test_step11_way_b1_types():
    w = procurement.way_b1([19] * N_STANDARD, n=N_STANDARD)
    assert isinstance(w.prices_cent, tuple)
    assert all(isinstance(v, int) and not isinstance(v, bool) for v in w.prices_cent)
    assert isinstance(w.t_days, Fraction)


@pytest.mark.parametrize("bad", [0, -1])
def test_step11_way_b1_rejects_non_positive_prices(bad):
    prices = [19] * (N_STANDARD - 1) + [bad]
    with pytest.raises(ValueError):
        procurement.way_b1(prices, n=N_STANDARD)


@pytest.mark.parametrize("bad", [19.0, Fraction(19), True])
def test_step11_way_b1_rejects_non_int_prices(bad):
    prices = [19] * (N_STANDARD - 1) + [bad]
    with pytest.raises(TypeError):
        procurement.way_b1(prices, n=N_STANDARD)


@pytest.mark.parametrize("n", [0, -1])
def test_step11_way_b1_rejects_non_positive_n(n):
    with pytest.raises(ValueError):
        procurement.way_b1([19] * N_STANDARD, n=n)


# --- Weg B2 ------------------------------------------------------------------------------------

def test_step11_way_b2_divides_by_r_and_rounds_up():
    """3.2: `C_in = [Summe + Kaeufergebuehren] / r`; 1000 E-Cent / 0.70 = 1428,57 -> 1429 S."""
    prices = [100] * N_STANDARD
    w = procurement.way_b2(prices, n=N_STANDARD, r=Fraction(7, 10))
    assert w.way == "B2"
    assert w.c_in_cent == 1429 == math.ceil(Fraction(1000) / Fraction(7, 10))
    assert w.churn_cost_cent == 0
    assert w.c_total_cent == 1429
    assert w.prices_cent == tuple([100] * N_STANDARD)


def test_step11_way_b2_uses_default_r_from_params():
    """3.1/A6: bis zur ersten Messung `r = 0.70` aus params, nicht im Code."""
    assert procurement.default_r() == R_INITIAL
    w = procurement.way_b2([100] * N_STANDARD, n=N_STANDARD, r=procurement.default_r())
    assert w.c_in_cent == math.ceil(Fraction(100 * N_STANDARD) / R_INITIAL)


def test_step11_default_r_comes_from_params(monkeypatch):
    _patch_params(monkeypatch, fx_r_initial=0.8)
    assert procurement.default_r() == Fraction(4, 5)


def test_step11_way_b2_takes_the_n_cheapest_and_needs_n():
    prices = [500, 100, 250, 100, 900, 70, 410, 330, 200, 610, 80, 1200]
    w = procurement.way_b2(prices, n=N_STANDARD, r=Fraction(7, 10))
    assert w.prices_cent == (70, 80, 100, 100, 200, 250, 330, 410, 500, 610)
    assert w.c_in_cent == math.ceil(Fraction(sum(sorted(prices)[:N_STANDARD])) / Fraction(7, 10))
    assert procurement.way_b2(prices[: N_STANDARD - 1], n=N_STANDARD, r=Fraction(7, 10)) is None


def test_step11_way_b2_t_days_is_trade_protection_from_params():
    """3.2: "0 + ggf. 7 d Trade Protection (A3, pessimistisch: 7 d)"."""
    w = procurement.way_b2([100] * N_STANDARD, n=N_STANDARD, r=Fraction(7, 10))
    assert w.t_days == B2_HOLD
    assert isinstance(w.t_days, Fraction)


def test_step11_way_b2_trade_protection_comes_from_params(monkeypatch):
    _patch_params(monkeypatch, b2_trade_protection_days=3)
    w = procurement.way_b2([100] * N_STANDARD, n=N_STANDARD, r=Fraction(7, 10))
    assert w.t_days == Fraction(3)


@pytest.mark.parametrize("r", [Fraction(0), Fraction(1), Fraction(6, 5), Fraction(-1, 2)])
def test_step11_way_b2_rejects_r_outside_the_unit_interval(r):
    """"Definitionen": `r in (0,1)` - offene Grenzen, 1 und 0 sind keine Wechselkurse."""
    with pytest.raises(ValueError):
        procurement.way_b2([100] * N_STANDARD, n=N_STANDARD, r=r)


@pytest.mark.parametrize("r", [0.7, 1])
def test_step11_way_b2_rejects_non_fraction_r(r):
    with pytest.raises(TypeError):
        procurement.way_b2([100] * N_STANDARD, n=N_STANDARD, r=r)


@pytest.mark.parametrize("bad", [0, -1])
def test_step11_way_b2_rejects_non_positive_prices(bad):
    prices = [100] * (N_STANDARD - 1) + [bad]
    with pytest.raises(ValueError):
        procurement.way_b2(prices, n=N_STANDARD, r=Fraction(7, 10))


@pytest.mark.parametrize("bad", [100.0, Fraction(100), True])
def test_step11_way_b2_rejects_non_int_prices(bad):
    prices = [100] * (N_STANDARD - 1) + [bad]
    with pytest.raises(TypeError):
        procurement.way_b2(prices, n=N_STANDARD, r=Fraction(7, 10))


# --- Wegwahl (3.2: C_total = min ueber die verfuegbaren Wege) -----------------------------------

def test_step11_way_name():
    """1.2: `way in {A, B1, B2}`; der gewaehlte Weg wird angezeigt (3.2)."""
    a = procurement.way_a(19, Fraction(1, 4), n=N_STANDARD, v_per_day=Fraction(10))
    b1 = procurement.way_b1([19] * N_STANDARD, n=N_STANDARD)
    b2 = procurement.way_b2([19] * N_STANDARD, n=N_STANDARD, r=Fraction(7, 10))
    assert procurement.way_name(a) == "A"
    assert procurement.way_name(b1) == "B1"
    assert procurement.way_name(b2) == "B2"
    assert procurement.WAY_ORDER == ("B1", "B2", "A")


def test_step11_choose_cheapest_takes_the_minimum_c_total():
    a = _hand_built_way_a(c_total_cent=200, t_days=Fraction(1))
    b1 = _hand_built_way_b("B1", 300)
    b2 = _hand_built_way_b("B2", 250)
    assert procurement.choose_cheapest([a, b1, b2]) is a
    assert procurement.choose_cheapest([b1, b2]) is b2
    assert procurement.choose_cheapest([b1, None, None]) is b1


def test_step11_choose_cheapest_ignores_unprocurable_way_a():
    """0.1 Bed. 3: ein Weg A ueber `T_max` ist kein verfuegbarer Weg, auch wenn er billig ist."""
    a = _hand_built_way_a(c_total_cent=200, t_days=T_MAX + 1)
    b1 = _hand_built_way_b("B1", 300)
    assert procurement.choose_cheapest([a, b1]) is b1
    assert procurement.choose_cheapest([a]) is None
    no_throughput = _hand_built_way_a(c_total_cent=200, t_days=None)
    assert procurement.choose_cheapest([no_throughput, b1]) is b1


@pytest.mark.parametrize(
    ("candidates", "expected_name"),
    [(("B1", "B2", "A"), "B1"), (("B2", "A"), "B2"), (("B1", "A"), "B1"), (("A",), "A")],
)
def test_step11_choose_cheapest_tie_breaks_b1_then_b2_then_a(candidates, expected_name):
    """Gleichstand: B1 (sofort, kein Churn) vor B2 (Trade Protection) vor A (Rejects, Wartezeit)."""
    ways = [
        _hand_built_way_a(c_total_cent=200, t_days=T_MAX)
        if name == "A"
        else _hand_built_way_b(name, 200)
        for name in candidates
    ]
    chosen = procurement.choose_cheapest(list(reversed(ways)))
    assert procurement.way_name(chosen) == expected_name


def test_step11_choose_cheapest_without_available_ways_is_none():
    assert procurement.choose_cheapest([]) is None
    assert procurement.choose_cheapest([None, None]) is None
