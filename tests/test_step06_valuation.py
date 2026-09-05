"""Schritt 6 - Gate-Test Bewertung (PLAN.md "Definitionen", 3.1, 0.1, Nutzerfluss).

Plan-Wortlaut, der hier geprueft wird:

"Definitionen": `sell(o)` realisierbarer Nettoerloes, `L(o) in [0,1]` Liquiditaetsabschlag,
`C_in` Kaufpreis der n Inputs, `churn_cost` Reject-Verluste, `C_total = C_in + churn_cost`,
`EV = Summe P(o) * sell(o) * (1 - L(o))`, `ROI = EV / C_total - 1`,
`HitRate = Summe P(o) * [sell(o) * (1 - L(o)) > C_total]` - "Break-even ist kein Treffer".

3.1 "Realisierbarer Erloes":
    P25 = volumengewichtetes 25. Perzentil der Stundenmediane von o in Wear w, 30 d
    sell(o) = net(P25)                      # exakte Gebuehrenformel
    sell(o) = 0, wenn Volumen_30d < N_sales_min oder P25 > steam_max_price
    Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)

3.1 "Liquiditaetsabschlag L(o)": Volumen/30 d >= 100 -> 0.00; 30-99 -> 0.05; 10-29 -> 0.15;
< 10 -> `sell = 0`. Gold-Outputs zusaetzlich +0.10, bis >= 10 verkaufte Gold-Outputs im Log.

0.1 "Erfolgskriterium", Bedingungen 0, 1, 2 (4 und 5 stecken in `sell`):
    0. `C_total <= C_max`
    1. `ROI >= ROI_min` (Default +10 %; harte Untergrenze 0, nicht unterschreitbar)
    2. `HitRate >= HR_min` (Nutzereingabe, Default 50 %)

Nutzerfluss ("Warum zwei Kriterien"): "60 % Chance auf 11 S und 40 % auf 5 S bei 10 S Kosten:
HitRate 60 %, EV 8,60 S, Verlust bei Wiederholung" und "die App zeigt nie Contracts mit
`ROI <= 0`". Das ist der Gate-Test dieses Schritts.

Alle Zahlen kommen aus params.yaml (CLAUDE.md): `n_sales_min`, `steam_max_price`,
`liquidity_discount` (Schluessel `ge100/ge30/ge10`), `gold_extra_discount`, `roi_min`,
`hitrate_min_default`, `c_max_default`, `sell_price_percentile` sowie die Gebuehrensaetze
ueber `tradeup.fees`. In dieser Datei steht kein 10, kein 180000, kein 0.05 und kein 0.25 als
Sollwert aus params; solche Sollwerte werden aus `params.load()` abgeleitet. Handrechnungen
(z. B. 860 aus dem 60/40-Beispiel) stehen als Literal, weil sie so im Plan stehen.

Geld ist ueberall Cent als `int`, Wahrscheinlichkeiten und Abschlaege sind `Fraction`
(CLAUDE.md). Ein `float` an einer Geld- oder Wahrscheinlichkeitsstelle ist ein `TypeError`,
kein stillschweigend gerundeter Wert.

Festgelegte oeffentliche API von `src/tradeup/valuation.py`:

    p25_volume_weighted(entries: Sequence[tuple[int, int]]) -> int
        `entries` sind `(kaeuferpreis_cent, volumen)` je Stundenmedian, Reihenfolge beliebig,
        Preise duerfen mehrfach vorkommen (Volumen wird aufaddiert). Ergebnis: kleinster
        Preis p, bei dem das kumulierte Volumen aller Eintraege mit Preis <= p mindestens
        `sell_price_percentile * Gesamtvolumen` erreicht. Der Vergleich laeuft exakt ueber
        `Fraction`, nie ueber float. Leere Liste oder Gesamtvolumen 0 -> ValueError (kein
        Preis; der Aufrufer setzt dann `sell = 0`). Negative Preise oder Volumina ->
        ValueError, Nicht-int -> TypeError.

    sell_from_p25(p25_cent: int, volume_30d: int) -> int
        0, wenn `volume_30d < n_sales_min` oder `p25_cent > steam_max_price`,
        sonst `fees.net_from_buyer_price(p25_cent)`.

    sell_from_buy_order(highest_buy_order_cent: int | None, volume_30d: int) -> int
        Fallback aus 3.1, gleiche Nullregeln (Volumen, Preisobergrenze). Kein Preis
        (`None` oder 0) -> 0.

    liquidity_discount(volume_30d: int, is_gold: bool) -> Fraction
        Aus `params["liquidity_discount"]`. Die Schwellen 100/30/10 stehen nicht als eigene
        Keys in params.yaml, sondern nur als Suffix der Keys `ge100/ge30/ge10`; sie werden
        aus den Key-Namen abgeleitet (`int(key[2:])`), damit keine Schwelle als Konstante im
        Code steht. Unterhalb der kleinsten Schwelle -> `Fraction(1)` (voller Abschlag; dort
        ist `sell` nach 3.1 ohnehin 0), das Gold-Extra wird dort nicht mehr addiert, weil 1
        der Maximalwert von `L` ist. Sonst gilt der Wert der groessten erreichten Schwelle,
        bei `is_gold` zuzueglich `gold_extra_discount`. Ergebnis > 1 ist ein
        Konfigurationsfehler -> ValueError (nicht kappen).

    effective_sell(sell_cent: int, discount: Fraction) -> int
        `floor(sell * (1 - L))`, pessimistisch abgerundet, Ergebnis `int`.

    @dataclass(frozen=True) Outcome(prob: Fraction, sell_cent: int, discount: Fraction)

    @dataclass(frozen=True) Valuation(c_in_cent: int, churn_cost_cent: int,
        c_total_cent: int, ev_exact: Fraction, ev_cent: int, roi: Fraction,
        hitrate: Fraction)
        `ev_exact = Summe prob * effective_sell`, `ev_cent = floor(ev_exact)`,
        `roi = ev_exact / c_total - 1`, `hitrate = Summe prob ueber Outcomes mit
        effective_sell > c_total` (strikt, Break-even zaehlt nicht).

    evaluate(outcomes: Sequence[Outcome], c_in_cent: int, churn_cost_cent: int) -> Valuation
        ValueError bei Summe(prob) != 1 (exakt), prob <= 0, sell < 0, discount ausserhalb
        [0,1], c_in <= 0, churn < 0; TypeError bei float-Geld oder float-Wahrscheinlichkeit.

    is_hit(v: Valuation, c_max_cent: int, hitrate_min: Fraction) -> bool
        `c_total <= c_max` und `roi > 0` und `roi >= roi_min` (params) und
        `hitrate >= hitrate_min`. `hitrate_min` liefert der Aufrufer als `Fraction`
        (Default `Fraction(str(params["hitrate_min_default"]))`).

    `_params()` -> dict: einziger Zugriff des Moduls auf params.yaml (monkeypatchbar,
        analog `fees._params` / `rules._params`).

Entscheidungen, die der Plan offen laesst (pessimistisch, CLAUDE.md):

1. Perzentil-Definition: 3.1 sagt "volumengewichtetes 25. Perzentil der Stundenmediane",
   nennt aber keine Interpolationsregel. Verwendet wird die untere Grenze ohne
   Interpolation (kleinster Preis, dessen kumuliertes Volumen die Schwelle erreicht) - das
   ist der niedrigere und damit pessimistische der beiden ueblichen Werte. Das Perzentil
   selbst steht als `sell_price_percentile` in params.yaml.
2. Unterhalb der kleinsten Schwelle liefert `liquidity_discount` `Fraction(1)` statt eines
   Fehlers: 3.1 sagt dort `sell = 0`, das entscheidet der Aufrufer ueber `sell_from_p25`.
   `L = 1` haelt jede Rechnung, die trotzdem einen sell mitschleppt, konservativ bei 0.
3. Die Gold-Bedingung "bis >= 10 verkaufte Gold-Outputs im Log" ist nicht Sache dieses
   Moduls; `is_gold` kommt als Flag vom Aufrufer (Trade-Log, Schritt 8).
4. `is_hit` prueft `roi > 0` zusaetzlich zu `roi >= roi_min`, damit ein auf 0 gesetztes
   `roi_min` (harte Untergrenze aus 0.1) nie einen Contract mit `ROI = 0` durchlaesst
   (Nutzerfluss: "die App zeigt nie Contracts mit ROI <= 0").
"""
import dataclasses
from fractions import Fraction

import pytest

from tradeup import fees, params, valuation

# --- Sollwerte ausschliesslich aus params.yaml ------------------------------------------------

_P = params.load()
N_SALES_MIN = int(_P["n_sales_min"])
STEAM_MAX_PRICE = int(_P["steam_max_price"])
ROI_MIN = Fraction(str(_P["roi_min"]))
HITRATE_MIN_DEFAULT = Fraction(str(_P["hitrate_min_default"]))
C_MAX_DEFAULT = int(_P["c_max_default"])
DISCOUNTS = dict(_P["liquidity_discount"])
THRESHOLDS = sorted(int(key[2:]) for key in DISCOUNTS)  # aus den Key-Namen, nicht als Konstante
GOLD_EXTRA = Fraction(str(_P["gold_extra_discount"]))
PERCENTILE = Fraction(str(_P["sell_price_percentile"]))


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step01_fees.py)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(valuation, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


def _outcome(prob, sell_cent, discount=Fraction(0)):
    return valuation.Outcome(prob=prob, sell_cent=sell_cent, discount=discount)


# --- params und Modulzugriff ------------------------------------------------------------------

def test_step06_params_have_required_keys():
    for key in (
        "n_sales_min",
        "steam_max_price",
        "liquidity_discount",
        "gold_extra_discount",
        "roi_min",
        "hitrate_min_default",
        "c_max_default",
        "sell_price_percentile",
    ):
        assert key in _P, f"params.yaml: {key} fehlt"
    assert THRESHOLDS == sorted(set(THRESHOLDS)) and len(THRESHOLDS) >= 2
    assert all(key.startswith("ge") for key in DISCOUNTS)
    assert Fraction(0) < PERCENTILE < Fraction(1)
    assert ROI_MIN >= 0, "0.1: harte Untergrenze 0"


def test_step06_module_reads_params_through_one_helper():
    """`valuation._params()` ist der einzige Zugriff des Moduls auf params.yaml."""
    assert valuation._params() == params.load()


# --- GATE: 60/40-Beispiel aus dem Nutzerfluss -------------------------------------------------

def test_step06_gate_60_40_example_from_user_flow():
    """60 % Chance auf 11 S, 40 % auf 5 S, 10 S Kosten -> HitRate 60 %, EV 8,60 S."""
    v = valuation.evaluate(
        [_outcome(Fraction(3, 5), 1100), _outcome(Fraction(2, 5), 500)],
        c_in_cent=1000,
        churn_cost_cent=0,
    )
    assert v.c_total_cent == 1000
    assert v.hitrate == Fraction(3, 5)
    assert v.ev_exact == Fraction(860)
    assert v.ev_cent == 860
    assert v.roi == Fraction(-7, 50)  # 8.60 / 10.00 - 1 = -0.14


def test_step06_gate_60_40_is_not_a_hit_although_hitrate_is_met():
    """"Verlust bei Wiederholung": HitRate 60 % >= 50 %, aber ROI < 0 -> kein Treffer.

    Zeigt, dass beide Kriterien unabhaengig geprueft werden (Nutzerfluss "Warum zwei
    Kriterien" und 0.1, Bedingungen 1 und 2).
    """
    v = valuation.evaluate(
        [_outcome(Fraction(3, 5), 1100), _outcome(Fraction(2, 5), 500)],
        c_in_cent=1000,
        churn_cost_cent=0,
    )
    assert v.hitrate >= Fraction(1, 2)
    assert v.roi < 0
    assert valuation.is_hit(v, c_max_cent=1000, hitrate_min=Fraction(1, 2)) is False


# --- EV, ROI, HitRate ---------------------------------------------------------------------------

def test_step06_c_total_is_c_in_plus_churn():
    v = valuation.evaluate([_outcome(Fraction(1), 3000)], c_in_cent=1900, churn_cost_cent=140)
    assert v.c_in_cent == 1900
    assert v.churn_cost_cent == 140
    assert v.c_total_cent == 2040
    assert v.roi == Fraction(3000, 2040) - 1


def test_step06_breakeven_is_not_a_hit():
    """Definitionen: "Break-even ist kein Treffer" - der Vergleich ist strikt `>`."""
    v = valuation.evaluate([_outcome(Fraction(1), 1000)], c_in_cent=1000, churn_cost_cent=0)
    assert v.hitrate == Fraction(0)
    assert v.roi == Fraction(0)


def test_step06_one_cent_above_breakeven_is_a_hit():
    v = valuation.evaluate([_outcome(Fraction(1), 1001)], c_in_cent=1000, churn_cost_cent=0)
    assert v.hitrate == Fraction(1)


def test_step06_hitrate_sums_probabilities_not_outcomes():
    outcomes = [
        _outcome(Fraction(1, 10), 5000),
        _outcome(Fraction(1, 10), 5000),
        _outcome(Fraction(8, 10), 100),
    ]
    v = valuation.evaluate(outcomes, c_in_cent=1000, churn_cost_cent=0)
    assert v.hitrate == Fraction(1, 5)


def test_step06_churn_cost_lowers_hitrate_and_roi():
    """C_total, nicht C_in, ist die Vergleichsgroesse (v7-Aenderung 5)."""
    without = valuation.evaluate([_outcome(Fraction(1), 1050)], 1000, 0)
    with_churn = valuation.evaluate([_outcome(Fraction(1), 1050)], 1000, 100)
    assert without.hitrate == Fraction(1)
    assert with_churn.hitrate == Fraction(0)
    assert with_churn.roi < without.roi


def test_step06_ev_cent_floors_pessimistically():
    outcomes = [
        _outcome(Fraction(1, 3), 100),
        _outcome(Fraction(1, 3), 100),
        _outcome(Fraction(1, 3), 101),
    ]
    v = valuation.evaluate(outcomes, c_in_cent=100, churn_cost_cent=0)
    assert v.ev_exact == Fraction(301, 3)
    assert v.ev_cent == 100


def test_step06_discount_enters_ev_and_hitrate():
    """EV und HitRate rechnen mit `sell * (1 - L)`, nicht mit `sell`."""
    discount = Fraction(1, 20)  # entspricht ge30 in params.yaml, siehe eigenen Test weiter unten
    v_hit = valuation.evaluate([_outcome(Fraction(1), 1100, discount)], 1044, 0)
    v_miss = valuation.evaluate([_outcome(Fraction(1), 1100, discount)], 1045, 0)
    assert v_hit.ev_exact == Fraction(1045)
    assert v_hit.hitrate == Fraction(1)
    assert v_miss.hitrate == Fraction(0), "1045 > 1045 ist falsch: Break-even zaehlt nicht"


def test_step06_full_discount_makes_worthless():
    v = valuation.evaluate([_outcome(Fraction(1), 5000, Fraction(1))], 1000, 0)
    assert v.ev_exact == Fraction(0)
    assert v.ev_cent == 0
    assert v.hitrate == Fraction(0)
    assert v.roi == Fraction(-1)


def test_step06_valuation_types_are_int_and_fraction():
    v = valuation.evaluate([_outcome(Fraction(1), 1100)], 1000, 50)
    for name in ("c_in_cent", "churn_cost_cent", "c_total_cent", "ev_cent"):
        assert isinstance(getattr(v, name), int), name
        assert not isinstance(getattr(v, name), float), name
    for name in ("ev_exact", "roi", "hitrate"):
        assert isinstance(getattr(v, name), Fraction), name


def test_step06_valuation_and_outcome_are_frozen():
    v = valuation.evaluate([_outcome(Fraction(1), 1100)], 1000, 0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        v.ev_cent = 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        _outcome(Fraction(1), 10).sell_cent = 1


# --- evaluate: Eingabepruefung ------------------------------------------------------------------

def test_step06_probabilities_must_sum_to_exactly_one():
    with pytest.raises(ValueError):
        valuation.evaluate([_outcome(Fraction(1, 2), 100), _outcome(Fraction(1, 3), 100)], 100, 0)


def test_step06_probabilities_slightly_off_are_rejected():
    outcomes = [_outcome(Fraction(1, 2), 100), _outcome(Fraction(1, 2) - Fraction(1, 10**9), 100)]
    with pytest.raises(ValueError):
        valuation.evaluate(outcomes, 100, 0)


def test_step06_float_probability_is_a_type_error():
    with pytest.raises(TypeError):
        valuation.evaluate([_outcome(1.0, 100)], 100, 0)


def test_step06_float_money_is_a_type_error():
    with pytest.raises(TypeError):
        valuation.evaluate([_outcome(Fraction(1), 100.0)], 100, 0)
    with pytest.raises(TypeError):
        valuation.evaluate([_outcome(Fraction(1), 100)], 100.0, 0)
    with pytest.raises(TypeError):
        valuation.evaluate([_outcome(Fraction(1), 100)], 100, 0.0)


def test_step06_float_discount_is_a_type_error():
    with pytest.raises(TypeError):
        valuation.evaluate([_outcome(Fraction(1), 100, 0.05)], 100, 0)


@pytest.mark.parametrize(
    "outcomes, c_in, churn",
    [
        ([], 100, 0),                                                          # keine Outcomes
        ([_outcome(Fraction(0), 100), _outcome(Fraction(1), 100)], 100, 0),    # prob = 0
        ([_outcome(Fraction(2), 100), _outcome(Fraction(-1), 100)], 100, 0),   # prob < 0
        ([_outcome(Fraction(1), -1)], 100, 0),                                 # sell < 0
        ([_outcome(Fraction(1), 100, Fraction(-1, 100))], 100, 0),             # L < 0
        ([_outcome(Fraction(1), 100, Fraction(101, 100))], 100, 0),            # L > 1
        ([_outcome(Fraction(1), 100)], 0, 0),                                  # C_in = 0
        ([_outcome(Fraction(1), 100)], -1, 0),                                 # C_in < 0
        ([_outcome(Fraction(1), 100)], 100, -1),                               # churn < 0
    ],
)
def test_step06_evaluate_rejects_invalid_input(outcomes, c_in, churn):
    with pytest.raises(ValueError):
        valuation.evaluate(outcomes, c_in, churn)


# --- effective_sell -----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "sell_cent, discount, expected",
    [
        (1100, Fraction(0), 1100),
        (1100, Fraction(1, 20), 1045),        # 1100 * 0.95 = 1045 exakt
        (1100, Fraction(3, 20), 935),         # 1100 * 0.85 = 935 exakt
        (1001, Fraction(1, 3), 667),          # 667.33... -> abrunden
        (1001, Fraction(1, 20), 950),         # 950.95 -> abrunden
        (1100, Fraction(1), 0),
        (0, Fraction(0), 0),
    ],
)
def test_step06_effective_sell_floors_pessimistically(sell_cent, discount, expected):
    result = valuation.effective_sell(sell_cent, discount)
    assert result == expected
    assert isinstance(result, int) and not isinstance(result, float)


@pytest.mark.parametrize(
    "sell_cent, discount",
    [(-1, Fraction(0)), (100, Fraction(-1, 100)), (100, Fraction(101, 100))],
)
def test_step06_effective_sell_rejects_invalid_input(sell_cent, discount):
    with pytest.raises(ValueError):
        valuation.effective_sell(sell_cent, discount)


def test_step06_effective_sell_rejects_floats():
    with pytest.raises(TypeError):
        valuation.effective_sell(100.0, Fraction(0))
    with pytest.raises(TypeError):
        valuation.effective_sell(100, 0.05)


# --- P25: volumengewichtetes Perzentil der Stundenmediane (3.1) ---------------------------------

@pytest.mark.parametrize(
    "entries, expected",
    [
        ([(100, 1), (200, 1), (300, 2)], 100),   # Gesamt 4, Schwelle 1 -> erster Preis reicht
        ([(300, 2), (100, 1), (200, 1)], 100),   # Reihenfolge egal
        ([(200, 1), (300, 2), (100, 1)], 100),
        ([(100, 1), (200, 3)], 100),             # Gesamt 4, Schwelle 1
        ([(100, 1), (200, 7)], 200),             # Gesamt 8, Schwelle 2 -> erst 200 reicht
        ([(100, 1)], 100),                       # nur ein Stundenmedian
        ([(100, 1), (100, 1), (400, 2)], 100),   # gleiche Preise werden aufaddiert
        ([(500, 3), (100, 0)], 500),             # Stunden ohne Volumen zaehlen nicht
    ],
)
def test_step06_p25_volume_weighted(entries, expected):
    assert PERCENTILE == Fraction(1, 4), "Testwerte gelten fuer sell_price_percentile 0.25"
    assert valuation.p25_volume_weighted(entries) == expected


def test_step06_p25_returns_int():
    result = valuation.p25_volume_weighted([(100, 1), (200, 3)])
    assert isinstance(result, int) and not isinstance(result, float)


def test_step06_p25_uses_percentile_from_params(monkeypatch):
    entries = [(100, 1), (200, 1), (300, 2)]
    assert valuation.p25_volume_weighted(entries) == 100
    _patch_params(monkeypatch, sell_price_percentile=0.5)
    assert valuation.p25_volume_weighted(entries) == 200


def test_step06_p25_threshold_is_compared_exactly(monkeypatch):
    """Fraction statt float: 0.28 * 25 ist als float 7.000000000000001, exakt aber 7.

    Mit float-Arithmetik wuerde der erste Preis die Schwelle knapp verfehlen und das
    Ergebnis auf 200 springen.
    """
    _patch_params(monkeypatch, sell_price_percentile=0.28)
    assert valuation.p25_volume_weighted([(100, 7), (200, 18)]) == 100


@pytest.mark.parametrize("entries", [[], [(100, 0)], [(100, 0), (200, 0)]])
def test_step06_p25_without_volume_is_a_value_error(entries):
    """Kein Preis ableitbar; der Aufrufer setzt danach `sell = 0` (3.1), nichts wird geschaetzt."""
    with pytest.raises(ValueError):
        valuation.p25_volume_weighted(entries)


@pytest.mark.parametrize("entries", [[(-1, 5)], [(100, -1)], [(100, 5), (-2, 1)]])
def test_step06_p25_rejects_negative_values(entries):
    with pytest.raises(ValueError):
        valuation.p25_volume_weighted(entries)


@pytest.mark.parametrize("entries", [[(100.0, 5)], [(100, 5.0)], [(Fraction(100), 5)]])
def test_step06_p25_rejects_non_int(entries):
    with pytest.raises(TypeError):
        valuation.p25_volume_weighted(entries)


# --- sell(o) aus P25 und aus der hoechsten Buy Order (3.1) --------------------------------------

def test_step06_sell_from_p25_uses_exact_fee_formula():
    result = valuation.sell_from_p25(11500, N_SALES_MIN)
    assert result == 10000  # Handrechnung: net(115.00 S) = 100.00 S
    assert result == fees.net_from_buyer_price(11500)
    assert isinstance(result, int) and not isinstance(result, float)


def test_step06_sell_from_p25_small_amounts_use_minimum_fees():
    """Keine Vereinfachung P/1.15: net(19) = 17 (PLAN.md 3.2)."""
    assert valuation.sell_from_p25(19, N_SALES_MIN) == 17


def test_step06_sell_is_zero_below_n_sales_min():
    """0.1 Bedingung 4 / 3.1: Volumen_30d < N_sales_min -> sell(o) = 0."""
    assert valuation.sell_from_p25(11500, N_SALES_MIN - 1) == 0
    assert valuation.sell_from_p25(11500, 0) == 0
    assert valuation.sell_from_p25(11500, N_SALES_MIN) > 0


def test_step06_sell_is_zero_above_steam_max_price():
    """0.1 Bedingung 5 / 3.1: P25 > steam_max_price -> sell(o) = 0 (A9)."""
    at_cap = valuation.sell_from_p25(STEAM_MAX_PRICE, N_SALES_MIN)
    assert at_cap == fees.net_from_buyer_price(STEAM_MAX_PRICE)
    assert valuation.sell_from_p25(STEAM_MAX_PRICE + 1, N_SALES_MIN) == 0


def test_step06_sell_from_p25_uses_params(monkeypatch):
    _patch_params(monkeypatch, n_sales_min=N_SALES_MIN + 5, steam_max_price=11499)
    assert valuation.sell_from_p25(1000, N_SALES_MIN) == 0, "n_sales_min aus params wirkt"
    assert valuation.sell_from_p25(11500, N_SALES_MIN + 5) == 0, "steam_max_price wirkt"
    assert valuation.sell_from_p25(11499, N_SALES_MIN + 5) > 0


@pytest.mark.parametrize("p25_cent, volume", [(-1, 100), (100, -1)])
def test_step06_sell_from_p25_rejects_negative(p25_cent, volume):
    with pytest.raises(ValueError):
        valuation.sell_from_p25(p25_cent, volume)


def test_step06_sell_from_p25_rejects_floats():
    with pytest.raises(TypeError):
        valuation.sell_from_p25(11500.0, N_SALES_MIN)
    with pytest.raises(TypeError):
        valuation.sell_from_p25(11500, float(N_SALES_MIN))


def test_step06_sell_from_buy_order_is_the_fallback():
    """3.1: "Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)"."""
    assert valuation.sell_from_buy_order(11500, N_SALES_MIN) == 10000
    assert valuation.sell_from_buy_order(11500, N_SALES_MIN - 1) == 0
    assert valuation.sell_from_buy_order(STEAM_MAX_PRICE + 1, N_SALES_MIN) == 0


@pytest.mark.parametrize("order", [None, 0])
def test_step06_sell_from_buy_order_without_price_is_zero(order):
    """Keine Buy Order -> kein Preis -> sell = 0, nie geschaetzt."""
    assert valuation.sell_from_buy_order(order, 1000) == 0


def test_step06_sell_from_buy_order_rejects_invalid():
    with pytest.raises(ValueError):
        valuation.sell_from_buy_order(-1, 1000)
    with pytest.raises(ValueError):
        valuation.sell_from_buy_order(100, -1)
    with pytest.raises(TypeError):
        valuation.sell_from_buy_order(100.0, 1000)


# --- Liquiditaetsabschlag L(o) (3.1) ------------------------------------------------------------

@pytest.mark.parametrize("volume", [0, 1, THRESHOLDS[0] - 1])
def test_step06_discount_below_smallest_threshold_is_full(volume):
    """3.1: "< 10 -> sell = 0". L = 1 haelt jede Rechnung dort bei 0."""
    assert valuation.liquidity_discount(volume, False) == Fraction(1)
    assert valuation.liquidity_discount(volume, True) == Fraction(1)


@pytest.mark.parametrize("is_gold", [False, True])
@pytest.mark.parametrize("volume_offset", [0, 1, -1])  # auf, knapp ueber, knapp unter der Schwelle
def test_step06_discount_at_thresholds(volume_offset, is_gold):
    for index, threshold in enumerate(THRESHOLDS):
        volume = threshold + volume_offset
        if volume < THRESHOLDS[0]:
            continue
        reached = threshold if volume_offset >= 0 else THRESHOLDS[index - 1]
        expected = Fraction(str(DISCOUNTS[f"ge{reached}"]))
        if is_gold:
            expected += GOLD_EXTRA
        assert valuation.liquidity_discount(volume, is_gold) == expected, (
            f"Volumen {volume}, Gold {is_gold}"
        )


def test_step06_discount_is_a_fraction_from_params():
    result = valuation.liquidity_discount(THRESHOLDS[1], False)
    assert isinstance(result, Fraction) and not isinstance(result, float)
    assert result == Fraction(str(DISCOUNTS[f"ge{THRESHOLDS[1]}"]))
    assert result == Fraction(1, 20), "ge30 in params.yaml ist 0.05"


def test_step06_discount_is_monotonically_falling_in_volume():
    previous = None
    for volume in [THRESHOLDS[0], THRESHOLDS[1], THRESHOLDS[-1], THRESHOLDS[-1] * 10]:
        current = valuation.liquidity_discount(volume, False)
        if previous is not None:
            assert current <= previous
        previous = current


def test_step06_gold_adds_extra_discount():
    """3.1: "Gold-Outputs zusaetzlich +0.10"."""
    volume = THRESHOLDS[-1]
    difference = (
        valuation.liquidity_discount(volume, True) - valuation.liquidity_discount(volume, False)
    )
    assert difference == GOLD_EXTRA


def test_step06_discount_reads_values_from_params(monkeypatch):
    _patch_params(
        monkeypatch,
        liquidity_discount={f"ge{t}": 0.42 for t in THRESHOLDS},
        gold_extra_discount=0.0,
    )
    assert valuation.liquidity_discount(THRESHOLDS[-1], False) == Fraction(21, 50)
    assert valuation.liquidity_discount(THRESHOLDS[0], True) == Fraction(21, 50)


def test_step06_discount_above_one_is_a_config_error(monkeypatch):
    """L in [0,1] (Definitionen). Basis + Gold-Extra > 1 ist ein Konfigurationsfehler."""
    _patch_params(
        monkeypatch,
        liquidity_discount={f"ge{t}": 0.95 for t in THRESHOLDS},
        gold_extra_discount=0.10,
    )
    assert valuation.liquidity_discount(THRESHOLDS[-1], False) == Fraction(19, 20)
    with pytest.raises(ValueError):
        valuation.liquidity_discount(THRESHOLDS[-1], True)


def test_step06_discount_rejects_invalid_volume():
    with pytest.raises(ValueError):
        valuation.liquidity_discount(-1, False)
    with pytest.raises(TypeError):
        valuation.liquidity_discount(100.0, False)


# --- Treffer-Test (0.1, Bedingungen 0-2) --------------------------------------------------------

def _good_valuation():
    """ROI +50 %, HitRate 1, C_total = c_max_default."""
    return valuation.evaluate([_outcome(Fraction(1), 3000)], C_MAX_DEFAULT, 0)


def test_step06_is_hit_true_when_all_conditions_hold():
    v = _good_valuation()
    assert v.roi == Fraction(1, 2)
    assert valuation.is_hit(v, C_MAX_DEFAULT, HITRATE_MIN_DEFAULT) is True


def test_step06_is_hit_false_above_c_max():
    """0.1 Bedingung 0: C_total <= C_max."""
    v = _good_valuation()
    assert valuation.is_hit(v, v.c_total_cent, HITRATE_MIN_DEFAULT) is True
    assert valuation.is_hit(v, v.c_total_cent - 1, HITRATE_MIN_DEFAULT) is False


def test_step06_is_hit_false_below_hitrate_min():
    """0.1 Bedingung 2: HitRate >= HR_min."""
    v = valuation.evaluate(
        [_outcome(Fraction(2, 5), 6000), _outcome(Fraction(3, 5), 100)], C_MAX_DEFAULT, 0
    )
    assert v.roi > ROI_MIN
    assert v.hitrate == Fraction(2, 5)
    assert valuation.is_hit(v, C_MAX_DEFAULT, Fraction(2, 5)) is True
    assert valuation.is_hit(v, C_MAX_DEFAULT, Fraction(1, 2)) is False


def test_step06_is_hit_uses_roi_min_from_params(monkeypatch):
    """0.1 Bedingung 1: ROI >= ROI_min, Wert aus params.yaml."""
    v = _good_valuation()
    assert valuation.is_hit(v, C_MAX_DEFAULT, HITRATE_MIN_DEFAULT) is True
    _patch_params(monkeypatch, roi_min=0.60)
    assert valuation.is_hit(v, C_MAX_DEFAULT, HITRATE_MIN_DEFAULT) is False


def test_step06_is_hit_false_at_zero_roi_even_with_roi_min_zero(monkeypatch):
    """Nutzerfluss: "die App zeigt nie Contracts mit ROI <= 0"."""
    _patch_params(monkeypatch, roi_min=0.0)
    v = valuation.evaluate([_outcome(Fraction(1), C_MAX_DEFAULT)], C_MAX_DEFAULT, 0)
    assert v.roi == Fraction(0)
    assert valuation.is_hit(v, C_MAX_DEFAULT, Fraction(0)) is False


def test_step06_is_hit_returns_bool():
    result = valuation.is_hit(_good_valuation(), C_MAX_DEFAULT, HITRATE_MIN_DEFAULT)
    assert isinstance(result, bool)
