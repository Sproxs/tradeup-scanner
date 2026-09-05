"""Schritt 3 — Gate-Test Float-Rechnung (PLAN.md 2.2 und „Definitionen", Float-Zeilen).

Plan-Wortlaut („Definitionen und Notation"):

    norm_i     = (float_i - min_i) / (max_i - min_i)          in [0, 1]
    avgNorm    = Summe norm_i / n
    outFloat_o = min_o + avgNorm * (max_o - min_o)

PLAN.md 2.2 nennt als Unit-Test AK-47 Safari Mesh (Range 0.06-0.80, Float 0.069999 ->
norm 0.0135) und die Filler-Sortierung „nach norm_i aufsteigend, sekundaer nach Preis".
PLAN.md 2.4, letzte Regel: `min_i <= float_i <= max_i`, Verstoss ist ein Fehler.
PLAN.md 3.3 kehrt die outFloat-Formel um: `avgNorm_max = (upper(w) - eps - min_o) /
(max_o - min_o)`; ist das Ergebnis <= 0, ist der Kandidat unbrauchbar.
PLAN.md 2.5 (Gate): drei reale Contracts, `outFloat` auf 1e-5 identisch.

Grundsatz Float vs. Wear (PLAN.md, CLAUDE.md): Floats der Quelle sind Originaltext als
`str` und werden genau hier per `float()` in float64 gewandelt — nie gerundet, nie
gekuerzt. Deshalb nehmen alle Funktionen, die Quelldaten lesen, `str` entgegen; nur
bereits berechnete Groessen (avgNorm, Ziel-Obergrenze) sind `float`.

Festgelegte oeffentliche API von `src/tradeup/floatcalc.py`:

    norm(float_text: str, min_text: str, max_text: str) -> float
        `(float - min) / (max - min)` in float64. Argumente sind die Original-Strings der
        Quelle; ein Nicht-`str` ist ein TypeError (Schutz gegen vorgerundete Werte), ein
        nicht konvertierbarer oder nicht endlicher Text ein ValueError. Fehler statt
        Clamping bei `max <= min` und bei Verstoss gegen `min <= float <= max` (2.4).
        Ergebnis liegt in [0, 1].

    avg_norm(norms: Sequence[float]) -> float
        `Summe / len`. n kommt aus der Laenge (10er und 5er) und steht nirgends im Code.
        Leere Sequenz -> ValueError.

    out_float(avg: float, min_text: str, max_text: str) -> float
        `min + avg * (max - min)` in float64. Range-Regeln wie bei `norm`.

    avg_norm_max(target_upper: float, min_text: str, max_text: str) -> float
        `(target_upper - min) / (max - min)` (PLAN.md 3.3). Der Wert wird NICHT geclampt
        und nicht auf Brauchbarkeit geprueft: <= 0 und > 1 sind zulaessige Rueckgaben,
        ueber die der Aufrufer entscheidet („wenn <= 0: weiter"). Range-Regeln wie `norm`.

    sort_fillers(items, key_norm, key_price) -> list
        Stabile Sortierung nach `key_norm` aufsteigend, sekundaer nach `key_price`
        aufsteigend (PLAN.md 2.2, Filler-Suche). Gibt eine neue Liste zurueck.

Alle Rueckgaben sind `float` (float64) — keine `Fraction`, keine `Decimal`; Geld kommt in
diesem Modul nicht vor. Zahlenliterale stehen hier nur als *Eingaben* (Floats und Ranges
konkreter Skins aus PLAN.md 2.2); jeder Sollwert wird als float64-Ausdruck derselben
Formel gegengerechnet, Wear-Grenzen kommen ueber `tradeup.wear` aus params.yaml.
"""
import json
from pathlib import Path

import pytest

from tradeup import floatcalc, wear

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "contracts_real.json"

# AK-47 Safari Mesh, PLAN.md 2.2
SAFARI_MIN = "0.06"
SAFARI_MAX = "0.80"
SAFARI_FLOAT = "0.069999"
SAFARI_FLOAT_FULL = "0.069999009370803833"


# --- Gate: Safari Mesh ----------------------------------------------------------------------

def test_step03_safari_mesh_norm_matches_plan():
    """PLAN.md 2.2: Range 0.06-0.80, Float 0.069999 -> norm 0.0135."""
    assert floatcalc.norm(SAFARI_FLOAT, SAFARI_MIN, SAFARI_MAX) == pytest.approx(0.0135, abs=5e-5)


def test_step03_safari_mesh_norm_is_the_exact_float64_expression():
    expected = (0.069999 - 0.06) / (0.80 - 0.06)
    assert floatcalc.norm(SAFARI_FLOAT, SAFARI_MIN, SAFARI_MAX) == expected


def test_step03_norm_keeps_full_precision_of_the_source_string():
    """Voller Inspect-Float: keine Rundung, keine Kuerzung (CLAUDE.md)."""
    expected = (float(SAFARI_FLOAT_FULL) - float(SAFARI_MIN)) / (
        float(SAFARI_MAX) - float(SAFARI_MIN)
    )
    assert floatcalc.norm(SAFARI_FLOAT_FULL, SAFARI_MIN, SAFARI_MAX) == expected


def test_step03_norm_distinguishes_truncated_from_full_float():
    """Die beiden Safari-Floats sind verschieden; Runden wuerde sie gleichmachen."""
    short = floatcalc.norm(SAFARI_FLOAT, SAFARI_MIN, SAFARI_MAX)
    full = floatcalc.norm(SAFARI_FLOAT_FULL, SAFARI_MIN, SAFARI_MAX)
    assert short != full


# --- norm: Randwerte und Wertebereich -------------------------------------------------------

def test_step03_norm_at_range_minimum_is_zero():
    assert floatcalc.norm(SAFARI_MIN, SAFARI_MIN, SAFARI_MAX) == 0.0


def test_step03_norm_at_range_maximum_is_one():
    assert floatcalc.norm(SAFARI_MAX, SAFARI_MIN, SAFARI_MAX) == 1.0


@pytest.mark.parametrize(
    "float_text, min_text, max_text",
    [
        ("0.00", "0.00", "1.00"),
        ("1.00", "0.00", "1.00"),
        ("0.5", "0.00", "1.00"),
        ("0.069999009370803833", "0.06", "0.80"),
        ("0.38", "0.10", "0.90"),
        ("0.6", "0.14", "0.65"),
    ],
)
def test_step03_norm_is_inside_unit_interval(float_text, min_text, max_text):
    value = floatcalc.norm(float_text, min_text, max_text)
    assert 0.0 <= value <= 1.0


def test_step03_norm_returns_plain_float():
    assert type(floatcalc.norm(SAFARI_FLOAT, SAFARI_MIN, SAFARI_MAX)) is float


# --- norm: Fehlerfaelle, kein Clamping (PLAN.md 2.4) ----------------------------------------

@pytest.mark.parametrize(
    "float_text, min_text, max_text",
    [
        ("0.059999", "0.06", "0.80"),   # float < min
        ("0.0", "0.06", "0.80"),
        ("0.800001", "0.06", "0.80"),   # float > max
        ("1.0", "0.06", "0.80"),
    ],
)
def test_step03_norm_outside_range_raises(float_text, min_text, max_text):
    with pytest.raises(ValueError):
        floatcalc.norm(float_text, min_text, max_text)


@pytest.mark.parametrize("min_text, max_text", [("0.40", "0.40"), ("0.80", "0.06")])
def test_step03_norm_degenerate_range_raises(min_text, max_text):
    with pytest.raises(ValueError):
        floatcalc.norm("0.40", min_text, max_text)


@pytest.mark.parametrize("text", ["", " ", "abc", "0,07", "None", "0.07x", "nan", "inf", "-inf"])
def test_step03_norm_non_numeric_or_non_finite_text_raises(text):
    with pytest.raises(ValueError):
        floatcalc.norm(text, "0.06", "0.80")


@pytest.mark.parametrize("text", ["", "abc", "nan", "inf"])
def test_step03_norm_bad_range_text_raises(text):
    with pytest.raises(ValueError):
        floatcalc.norm("0.40", text, "0.80")
    with pytest.raises(ValueError):
        floatcalc.norm("0.40", "0.06", text)


@pytest.mark.parametrize(
    "float_text, min_text, max_text",
    [
        (0.069999, "0.06", "0.80"),
        ("0.069999", 0.06, "0.80"),
        ("0.069999", "0.06", 0.80),
        (None, "0.06", "0.80"),
    ],
)
def test_step03_norm_requires_source_strings(float_text, min_text, max_text):
    """Quelldaten sind Originaltext; ein schon gewandelter Wert koennte gerundet sein."""
    with pytest.raises(TypeError):
        floatcalc.norm(float_text, min_text, max_text)


# --- avg_norm: n kommt aus der Laenge -------------------------------------------------------

def test_step03_avg_norm_ten_inputs():
    norms = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    assert floatcalc.avg_norm(norms) == sum(norms) / 10


def test_step03_avg_norm_five_inputs():
    norms = [0.05, 0.15, 0.25, 0.35, 0.45]
    assert floatcalc.avg_norm(norms) == sum(norms) / 5


def test_step03_avg_norm_of_identical_values_is_that_value():
    assert floatcalc.avg_norm([0.25] * 10) == 0.25
    assert floatcalc.avg_norm([0.5] * 5) == 0.5
    assert floatcalc.avg_norm([0.1] * 10) == pytest.approx(0.1, abs=1e-15)


def test_step03_avg_norm_single_value():
    assert floatcalc.avg_norm([0.0135]) == 0.0135


def test_step03_avg_norm_accepts_any_sequence():
    norms = [0.2, 0.4, 0.6]
    assert floatcalc.avg_norm(tuple(norms)) == floatcalc.avg_norm(norms)


def test_step03_avg_norm_empty_raises():
    with pytest.raises(ValueError):
        floatcalc.avg_norm([])


def test_step03_avg_norm_returns_plain_float():
    assert type(floatcalc.avg_norm([0.25] * 10)) is float


# --- out_float -------------------------------------------------------------------------------

def test_step03_out_float_half_of_unit_range():
    assert floatcalc.out_float(0.5, "0.00", "1.00") == 0.5


def test_step03_out_float_hand_checked_example():
    """min 0.10, max 0.50, avg 0.25 -> 0.10 + 0.25 * 0.40 = 0.20."""
    assert floatcalc.out_float(0.25, "0.10", "0.50") == pytest.approx(0.20, abs=1e-15)


def test_step03_out_float_is_the_exact_float64_expression():
    expected = 0.06 + 0.0135 * (0.80 - 0.06)
    assert floatcalc.out_float(0.0135, "0.06", "0.80") == expected


@pytest.mark.parametrize(
    "min_text, max_text", [("0.00", "1.00"), ("0.06", "0.80"), ("0.14", "0.65")]
)
def test_step03_out_float_at_avg_zero_and_one_hits_the_range_ends(min_text, max_text):
    assert floatcalc.out_float(0.0, min_text, max_text) == float(min_text)
    assert floatcalc.out_float(1.0, min_text, max_text) == pytest.approx(
        float(max_text), abs=1e-15
    )


@pytest.mark.parametrize("min_text, max_text", [("0.40", "0.40"), ("0.80", "0.06")])
def test_step03_out_float_degenerate_range_raises(min_text, max_text):
    with pytest.raises(ValueError):
        floatcalc.out_float(0.5, min_text, max_text)


@pytest.mark.parametrize("text", ["", "abc", "nan", "inf"])
def test_step03_out_float_bad_range_text_raises(text):
    with pytest.raises(ValueError):
        floatcalc.out_float(0.5, text, "0.80")


def test_step03_out_float_requires_range_strings():
    with pytest.raises(TypeError):
        floatcalc.out_float(0.5, 0.06, "0.80")


def test_step03_out_float_returns_plain_float():
    assert type(floatcalc.out_float(0.5, "0.00", "1.00")) is float


# --- Roundtrip norm -> avg_norm -> out_float -------------------------------------------------

def test_step03_roundtrip_on_same_range_gives_mean_of_raw_floats():
    """Gleiche Range fuer Input und Outcome: outFloat ist das Mittel der Roh-Floats."""
    raw = [
        "0.069999009370803833", "0.12", "0.2534", "0.31", "0.4001",
        "0.55", "0.6", "0.712345", "0.79", "0.06",
    ]
    norms = [floatcalc.norm(text, SAFARI_MIN, SAFARI_MAX) for text in raw]
    out = floatcalc.out_float(floatcalc.avg_norm(norms), SAFARI_MIN, SAFARI_MAX)
    expected = sum(float(text) for text in raw) / len(raw)
    assert out == pytest.approx(expected, abs=1e-12)


def test_step03_roundtrip_five_inputs_into_another_range():
    raw = ["0.10", "0.20", "0.30", "0.40", "0.25"]
    norms = [floatcalc.norm(text, "0.00", "0.50") for text in raw]
    out = floatcalc.out_float(floatcalc.avg_norm(norms), "0.00", "1.00")
    assert out == pytest.approx(0.5, abs=1e-12)


# --- avg_norm_max (PLAN.md 3.3) --------------------------------------------------------------

def test_step03_avg_norm_max_is_the_exact_float64_expression():
    target = wear.target_upper("FN")
    expected = (target - 0.06) / (0.80 - 0.06)
    assert floatcalc.avg_norm_max(target, SAFARI_MIN, SAFARI_MAX) == expected


def test_step03_avg_norm_max_positive_when_range_covers_the_wear_stage():
    target = wear.target_upper("FN")
    value = floatcalc.avg_norm_max(target, "0.00", "1.00")
    assert value > 0.0
    assert value == target


def test_step03_avg_norm_max_not_positive_when_range_starts_above_the_wear_stage():
    """min_o oberhalb der FN-Grenze -> unbrauchbar (Aufrufer: „wenn <= 0: weiter")."""
    target = wear.target_upper("FN")
    assert floatcalc.avg_norm_max(target, "0.10", "0.90") <= 0.0


def test_step03_avg_norm_max_is_zero_when_target_equals_range_minimum():
    target = wear.target_upper("FN")
    assert floatcalc.avg_norm_max(target, repr(target), "0.90") == 0.0


def test_step03_avg_norm_max_is_not_clamped():
    """Liegt die ganze Range unter der Zielgrenze, ist das Ergebnis > 1 — kein Clamping."""
    target = wear.target_upper("BS")
    assert floatcalc.avg_norm_max(target, "0.00", "0.50") > 1.0


def test_step03_avg_norm_max_inverts_out_float():
    target = wear.target_upper("MW")
    avg = floatcalc.avg_norm_max(target, "0.06", "0.80")
    assert floatcalc.out_float(avg, "0.06", "0.80") == pytest.approx(target, abs=1e-15)


def test_step03_avg_norm_max_result_stays_inside_the_target_wear_stage():
    """Der eps-Abstand wirkt bis in den outFloat: kein Ueberlauf in die naechste Stufe."""
    for stage in wear.ORDER:
        avg = floatcalc.avg_norm_max(wear.target_upper(stage), "0.00", "1.00")
        assert wear.wear_from_float(floatcalc.out_float(avg, "0.00", "1.00")) == stage


@pytest.mark.parametrize("min_text, max_text", [("0.40", "0.40"), ("0.80", "0.06")])
def test_step03_avg_norm_max_degenerate_range_raises(min_text, max_text):
    with pytest.raises(ValueError):
        floatcalc.avg_norm_max(wear.target_upper("FN"), min_text, max_text)


def test_step03_avg_norm_max_returns_plain_float():
    assert type(floatcalc.avg_norm_max(wear.target_upper("FN"), "0.00", "1.00")) is float


# --- Filler-Sortierung (PLAN.md 2.2) ---------------------------------------------------------

def test_step03_sort_fillers_orders_by_norm_then_price():
    items = [
        {"id": "c", "norm": 0.30, "price": 10},
        {"id": "a", "norm": 0.10, "price": 99},
        {"id": "b", "norm": 0.10, "price": 5},
        {"id": "d", "norm": 0.50, "price": 1},
    ]
    order = floatcalc.sort_fillers(items, lambda x: x["norm"], lambda x: x["price"])
    assert [x["id"] for x in order] == ["b", "a", "c", "d"]


def test_step03_sort_fillers_is_stable_on_full_ties():
    items = [
        {"id": "first", "norm": 0.2, "price": 7},
        {"id": "second", "norm": 0.2, "price": 7},
        {"id": "third", "norm": 0.2, "price": 7},
    ]
    order = floatcalc.sort_fillers(items, lambda x: x["norm"], lambda x: x["price"])
    assert [x["id"] for x in order] == ["first", "second", "third"]


def test_step03_sort_fillers_returns_new_list_and_keeps_input_unchanged():
    items = [{"norm": 0.9, "price": 1}, {"norm": 0.1, "price": 2}]
    before = list(items)
    order = floatcalc.sort_fillers(items, lambda x: x["norm"], lambda x: x["price"])
    assert isinstance(order, list)
    assert order is not items
    assert items == before


def test_step03_sort_fillers_empty():
    assert floatcalc.sort_fillers([], lambda x: x, lambda x: x) == []


# --- Gate 2.5: drei reale Contracts, outFloat auf 1e-5 ---------------------------------------

def _load_real_contracts():
    """Fixture des Nutzers; ohne sie bleibt das Gate offen (kein Netz, keine Ersatzdaten)."""
    if not FIXTURE.exists():
        pytest.skip("offen bis Fixture tests/fixtures/contracts_real.json")
    with FIXTURE.open("r", encoding="utf-8") as fh:
        return json.load(fh)["contracts"]


def test_step03_real_contracts_out_float_matches_within_1e5():
    contracts = _load_real_contracts()
    assert len(contracts) >= 3, "Gate 2.5 verlangt drei reale Contracts"
    assert any(
        len({item["collection"] for item in c["inputs"]}) > 1 for c in contracts
    ), "Gate 2.5 verlangt mindestens einen Mischcontract"
    for contract in contracts:
        inputs = contract["inputs"]
        assert contract["n"] == len(inputs), f"n passt nicht zu den Inputs: {contract['id']}"
        norms = [
            floatcalc.norm(item["float"], item["min_float"], item["max_float"])
            for item in inputs
        ]
        outcome = contract["outcome"]
        out = floatcalc.out_float(
            floatcalc.avg_norm(norms), outcome["min_float"], outcome["max_float"]
        )
        assert out == pytest.approx(float(outcome["float_actual"]), abs=1e-5), contract["id"]
