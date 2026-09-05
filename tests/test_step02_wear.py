"""Schritt 2 — Gate-Test Wear-Stufen (PLAN.md „Definitionen", Unterpunkt „Wear-Stufen").

Plan-Wortlaut: FN `[0, 0.07)`, MW `[0.07, 0.15)`, FT `[0.15, 0.38)`, WW `[0.38, 0.45)`,
BS `[0.45, 1.0]`. Obergrenze exklusiv (Annahme A5), BS-Obergrenze 1.0 inklusiv. Die Engine
rechnet in float64 und zieht beim Targeting `ε = epsilon_wear` von jeder Wear-Obergrenze ab
(PLAN.md 3.3: `avgNorm_max = (upper(w) − ε − min_o) / (max_o − min_o)`).

Festgelegte öffentliche API von `src/tradeup/wear.py`:

    ORDER: tuple[str, ...]
        Wear-Stufen aufsteigend nach Float: ("FN", "MW", "FT", "WW", "BS").

    lower(w: str) -> float
        Untergrenze der Stufe w aus params.yaml `wear_bounds` (inklusiv).

    upper(w: str) -> float
        Obergrenze der Stufe w aus params.yaml `wear_bounds` (exklusiv; nur bei der
        letzten Stufe inklusiv).

    target_upper(w: str) -> float
        `upper(w) − epsilon_wear` — der Wert, den das Targeting in 3.3 verwendet.

    wear_from_float(f: float) -> str
        Stufe zu einem exakten Float. f ausserhalb [0, 1] oder NaN -> ValueError
        (pessimistisch: nie raten, nie clampen).

Alle Grenzen kommen aus params.yaml. Zahlenliterale stehen in dieser Datei nur als
*Eingaben* fuer `wear_from_float` (die im Gate genannten Werte 0.07 / 0.069999 / 0.0699 und
die analogen Werte an den uebrigen Grenzen); jeder *Sollwert* wird aus `params.load()`
berechnet.
"""
import math

import pytest

from tradeup import params, wear


def _bounds():
    """wear_bounds aus params.yaml — die einzige Quelle fuer Sollgrenzen."""
    return params.load()["wear_bounds"]


def _epsilon():
    return float(params.load()["epsilon_wear"])


# --- Gate: exakte Grenzwerte, Literale nur als Eingabe -------------------------------------

@pytest.mark.parametrize(
    "value, stage",
    [
        # FN/MW-Grenze — die im Gate ausdruecklich genannten Werte
        (0.07, "MW"),
        (0.069999, "FN"),
        (0.0699, "FN"),
        # MW/FT-Grenze
        (0.15, "FT"),
        (0.149999, "MW"),
        (0.1499, "MW"),
        # FT/WW-Grenze
        (0.38, "WW"),
        (0.379999, "FT"),
        (0.3799, "FT"),
        # WW/BS-Grenze
        (0.45, "BS"),
        (0.449999, "WW"),
        (0.4499, "WW"),
        # Raender
        (0.0, "FN"),
        (1.0, "BS"),
    ],
)
def test_wear_from_float_at_boundaries(value, stage):
    assert wear.wear_from_float(value) == stage


def test_stage_at_boundary_is_the_upper_stage():
    """Obergrenze exklusiv (A5): der Grenzwert selbst gehoert zur naechsthoeheren Stufe,
    der naechstkleinere darstellbare float64 noch zur unteren."""
    for lo_stage, hi_stage in zip(wear.ORDER, wear.ORDER[1:]):
        boundary = wear.upper(lo_stage)
        assert wear.wear_from_float(boundary) == hi_stage
        assert wear.wear_from_float(math.nextafter(boundary, 0.0)) == lo_stage


def test_every_stage_contains_its_own_lower_bound():
    for stage in wear.ORDER:
        assert wear.wear_from_float(wear.lower(stage)) == stage


# --- Lueckenlosigkeit und Ueberlappungsfreiheit --------------------------------------------

def test_order_matches_params():
    assert set(wear.ORDER) == set(_bounds())
    assert len(wear.ORDER) == len(_bounds())
    lowers = [wear.lower(w) for w in wear.ORDER]
    assert lowers == sorted(lowers), "ORDER muss nach Float aufsteigend sein"


def test_stages_are_contiguous_and_non_overlapping():
    for lo_stage, hi_stage in zip(wear.ORDER, wear.ORDER[1:]):
        assert wear.upper(lo_stage) == wear.lower(hi_stage)


def test_full_range_is_covered():
    assert wear.lower(wear.ORDER[0]) == 0.0
    assert wear.upper(wear.ORDER[-1]) == 1.0


def test_bounds_match_params_exactly():
    bounds = _bounds()
    for stage in wear.ORDER:
        lo, hi = bounds[stage]
        assert wear.lower(stage) == float(lo)
        assert wear.upper(stage) == float(hi)


# --- Epsilon / Targeting -------------------------------------------------------------------

def test_target_upper_fn_is_upper_minus_epsilon():
    expected = float(_bounds()["FN"][1]) - _epsilon()
    assert wear.target_upper("FN") == expected


def test_target_upper_is_upper_minus_epsilon_for_every_stage():
    eps = _epsilon()
    bounds = _bounds()
    for stage in wear.ORDER:
        expected = float(bounds[stage][1]) - eps
        assert wear.target_upper(stage) == expected


def test_target_upper_still_lies_inside_its_stage():
    """Der ε-Abstand wirkt: der Targeting-Wert faellt nicht in die naechste Stufe."""
    for stage in wear.ORDER:
        assert wear.wear_from_float(wear.target_upper(stage)) == stage


def test_target_upper_is_below_upper():
    for stage in wear.ORDER:
        assert wear.target_upper(stage) < wear.upper(stage)


def test_epsilon_comes_from_params(monkeypatch):
    """Verzehnfachtes ε muss target_upper verschieben — kein hartcodiertes 1e-4."""
    p = dict(params.load())
    eps10 = _epsilon() * 10
    p["epsilon_wear"] = eps10
    monkeypatch.setattr(wear, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    expected = float(p["wear_bounds"]["FN"][1]) - eps10
    assert wear.target_upper("FN") == expected


# --- Alle Grenzen kommen aus params.yaml ---------------------------------------------------

def test_uses_params_not_constants(monkeypatch):
    """FN-Obergrenze auf 0.10 verschoben: 0.08 muss dann FN sein, nicht MW."""
    p = dict(params.load())
    bounds = {stage: list(pair) for stage, pair in p["wear_bounds"].items()}
    shifted = 0.10
    bounds["FN"][1] = shifted
    bounds["MW"][0] = shifted
    p["wear_bounds"] = bounds
    monkeypatch.setattr(wear, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    assert wear.upper("FN") == shifted
    assert wear.lower("MW") == shifted
    assert wear.wear_from_float(0.08) == "FN"
    assert wear.wear_from_float(shifted) == "MW"


# --- Fehlerfaelle: nie raten ---------------------------------------------------------------

@pytest.mark.parametrize("value", [-0.0001, -1.0, 1.0001, 2.0])
def test_float_outside_unit_interval_raises(value):
    with pytest.raises(ValueError):
        wear.wear_from_float(value)


def test_nan_raises():
    with pytest.raises(ValueError):
        wear.wear_from_float(float("nan"))


@pytest.mark.parametrize("stage", ["", "fn", "XX", "FN "])
def test_unknown_stage_raises(stage):
    with pytest.raises((KeyError, ValueError)):
        wear.upper(stage)


# --- Grundsatz Float vs. Wear (PLAN.md) ----------------------------------------------------

def test_string_float_from_source_is_converted_by_caller():
    """Floats der Quelle liegen als str vor und werden erst hier per float() gewandelt;
    nie runden, nie kuerzen (CLAUDE.md)."""
    raw = "0.069999009370803833"
    assert wear.wear_from_float(float(raw)) == "FN"


def test_returns_str_from_order():
    result = wear.wear_from_float(float("0.5"))
    assert isinstance(result, str)
    assert result in wear.ORDER
