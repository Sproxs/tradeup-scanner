"""Schritt 4 — Gate-Test Wahrscheinlichkeiten (PLAN.md 2.1).

Plan-Wortlaut (2.1):

    10er:  P(c) = Inputs aus c / 10;   P(o in c) = P(c) / |Outcomes naechste Stufe in c|
    5er:   P(k) = Inputs aus k / 5;    Pool(k) = gold_pool(k), bei StatTrak nur is_glove = false
           P(o in k) = P(k) / |Pool(k)|

A1: Gleichverteilung im Gold-Pool ueber alle `(model, finish)`, keine Zwischenstufe.
A2: 5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab (kein Renormieren).
PLAN.md 1.1: `gold_pool` ist eine Liste `(model, finish, is_glove)`, leer bei
Map-Collections. Ein Messer-/Handschuh-Finish kann in mehreren Kisten vorkommen.
PLAN.md 2.5 (Gate): `P(o)` wird als Bruch verglichen.

Alle Wahrscheinlichkeiten sind `fractions.Fraction` (CLAUDE.md), nie `float`; die Summe
ueber alle Outcomes ist exakt 1. `n` kommt ausschliesslich aus `len(input_collections)`
und steht nirgends im Code — auch nicht als 10 oder 5.

Abgrenzung: dieses Modul prueft die Contract-Regeln aus PLAN.md 2.4 NICHT (n = 10 / n = 5,
Rarity, StatTrak-Gleichheit, Souvenir, phase_variant). Das ist Schritt 5 (`rules.py`);
`probability.py` setzt bereits gueltige Inputs voraus. Einzige Ausnahme ist die in 2.1
ausdruecklich genannte A2 (5er-Collection ohne Gold-Pool). Deshalb liefert ein Aufruf mit
drei Inputs hier Drittel, statt einen Fehler zu werfen.

Festgelegte oeffentliche API von `src/tradeup/probability.py`:

    collection_shares(input_collections: Sequence[str]) -> dict[str, Fraction]
        Anteil je Collection: `Inputs aus c / len(input_collections)`. Summe exakt 1.
        Leere Sequenz -> ValueError (pessimistisch: nie raten).

    outcome_probabilities(
        input_collections: Sequence[str],
        outcomes_by_collection: Mapping[str, Sequence[Hashable]],
    ) -> dict[Hashable, Fraction]
        10er-Pfad. `input_collections` hat einen Eintrag je Input (Collection-ID),
        `outcomes_by_collection[c]` die Outcomes der naechsten Rarity-Stufe in c (IDs,
        Reihenfolge egal). Ergebnis: Outcome -> Fraction, nur Outcomes mit P > 0; ein
        Outcome, das in mehreren Input-Collections vorkommt, bekommt die Summe seiner
        Anteile. Fehlender oder leerer Eintrag zu einer Input-Collection -> ValueError,
        Duplikate in einer Outcome-Liste -> ValueError. Eintraege zu Collections, die
        nicht unter den Inputs sind, werden ignoriert.

    gold_probabilities(
        input_collections: Sequence[str],
        gold_pool_by_collection: Mapping[str, Sequence[GoldItem]],
        is_stattrak: bool,
    ) -> dict[GoldItem, Fraction]
        5er-Pfad. `GoldItem` ist das Tupel `(model, finish, is_glove)`. Bei
        `is_stattrak=True` bleiben nur Eintraege mit `is_glove == False` im Pool.
        Fehlender Eintrag, leerer Pool oder nach dem StatTrak-Filter leerer Pool ->
        ValueError (A2, pessimistisch). Duplikate in einem Pool -> ValueError; dasselbe
        Finish in zwei Kisten ist erlaubt, seine Anteile werden addiert.

`is_stattrak` wird sowohl positionell als auch als Schluesselwort uebergeben.
Zahlenliterale stehen in dieser Datei nur als *Eingaben* (Anzahl Inputs, Poolgroessen);
jeder Sollwert ist ein `Fraction`-Ausdruck derselben Formel aus 2.1.
"""
from fractions import Fraction

import pytest

from tradeup import probability

# Gold-Pool-Eintraege: (model, finish, is_glove) — PLAN.md 1.1
KARAMBIT_FADE = ("Karambit", "Fade", False)
KARAMBIT_SLAUGHTER = ("Karambit", "Slaughter", False)
BAYONET_FADE = ("Bayonet", "Fade", False)
FLIP_MARBLE = ("Flip Knife", "Marble Fade", False)
SPORT_VICE = ("Sport Gloves", "Vice", True)
DRIVER_KING = ("Driver Gloves", "King Snake", True)


def _total(probs):
    """Summe der Wahrscheinlichkeiten als Fraction (sum startet bei Fraction(0))."""
    return sum(probs.values(), Fraction(0))


def _assert_exactly_one(probs):
    total = _total(probs)
    assert total == Fraction(1)
    assert total.numerator == total.denominator


def _assert_all_fractions(probs):
    for value in probs.values():
        assert type(value) is Fraction
        assert not isinstance(value, float)


# --- collection_shares: P(c) = Inputs aus c / n ----------------------------------------------

def test_step04_collection_shares_single_collection_is_one():
    shares = probability.collection_shares(["A"] * 10)
    assert shares == {"A": Fraction(1)}
    _assert_exactly_one(shares)


def test_step04_collection_shares_seven_three():
    shares = probability.collection_shares(["A"] * 7 + ["B"] * 3)
    assert shares == {"A": Fraction(7, 10), "B": Fraction(3, 10)}
    _assert_exactly_one(shares)


def test_step04_collection_shares_five_inputs():
    shares = probability.collection_shares(["X"] * 3 + ["Y"] * 2)
    assert shares == {"X": Fraction(3, 5), "Y": Fraction(2, 5)}
    _assert_exactly_one(shares)


def test_step04_collection_shares_ignores_order():
    interleaved = ["A", "B", "A", "B", "A", "A", "B", "A", "A", "A"]
    assert probability.collection_shares(interleaved) == probability.collection_shares(
        ["A"] * 7 + ["B"] * 3
    )


def test_step04_collection_shares_are_fractions():
    _assert_all_fractions(probability.collection_shares(["A"] * 9 + ["B"]))


def test_step04_collection_shares_empty_raises():
    with pytest.raises(ValueError):
        probability.collection_shares([])


# --- 10er: Single-Collection ------------------------------------------------------------------

def test_step04_ten_single_collection_three_outcomes_are_thirds():
    probs = probability.outcome_probabilities(["A"] * 10, {"A": ["a1", "a2", "a3"]})
    assert probs == {"a1": Fraction(1, 3), "a2": Fraction(1, 3), "a3": Fraction(1, 3)}
    _assert_exactly_one(probs)
    _assert_all_fractions(probs)


def test_step04_ten_single_collection_one_outcome_is_certain():
    probs = probability.outcome_probabilities(["A"] * 10, {"A": ["only"]})
    assert probs == {"only": Fraction(1)}
    _assert_exactly_one(probs)


def test_step04_ten_single_collection_seven_outcomes_sum_to_one():
    outcomes = [f"a{i}" for i in range(7)]
    probs = probability.outcome_probabilities(["A"] * 10, {"A": outcomes})
    assert set(probs) == set(outcomes)
    assert all(value == Fraction(1, 7) for value in probs.values())
    _assert_exactly_one(probs)


# --- 10er: Mischcontracts ---------------------------------------------------------------------

def test_step04_ten_mixed_seven_three_exact_fractions():
    """7 aus A (2 Outcomes) -> je 7/20; 3 aus B (5 Outcomes) -> je 3/50."""
    probs = probability.outcome_probabilities(
        ["A"] * 7 + ["B"] * 3,
        {"A": ["a1", "a2"], "B": ["b1", "b2", "b3", "b4", "b5"]},
    )
    assert probs["a1"] == Fraction(7, 20)
    assert probs["a2"] == Fraction(7, 20)
    for key in ("b1", "b2", "b3", "b4", "b5"):
        assert probs[key] == Fraction(3, 50)
    _assert_exactly_one(probs)
    _assert_all_fractions(probs)


def test_step04_ten_mixed_nine_one_recomputed_as_fraction():
    outcomes_a = ["a1", "a2", "a3"]
    outcomes_b = ["b1", "b2", "b3", "b4"]
    probs = probability.outcome_probabilities(
        ["A"] * 9 + ["B"], {"A": outcomes_a, "B": outcomes_b}
    )
    for key in outcomes_a:
        assert probs[key] == Fraction(9, 10) / len(outcomes_a)
    for key in outcomes_b:
        assert probs[key] == Fraction(1, 10) / len(outcomes_b)
    assert probs["a1"] == Fraction(3, 10)
    assert probs["b1"] == Fraction(1, 40)
    _assert_exactly_one(probs)


def test_step04_ten_mixed_eight_two_recomputed_as_fraction():
    outcomes_a = ["a1", "a2", "a3", "a4", "a5"]
    outcomes_b = ["b1", "b2"]
    probs = probability.outcome_probabilities(
        ["A"] * 8 + ["B"] * 2, {"A": outcomes_a, "B": outcomes_b}
    )
    for key in outcomes_a:
        assert probs[key] == Fraction(8, 10) / len(outcomes_a)
    for key in outcomes_b:
        assert probs[key] == Fraction(2, 10) / len(outcomes_b)
    assert probs["a1"] == Fraction(4, 25)
    assert probs["b1"] == Fraction(1, 10)
    _assert_exactly_one(probs)


def test_step04_ten_three_collections_sum_to_one():
    probs = probability.outcome_probabilities(
        ["A"] * 5 + ["B"] * 3 + ["C"] * 2,
        {"A": ["a1", "a2"], "B": ["b1"], "C": ["c1", "c2", "c3"]},
    )
    assert probs["a1"] == Fraction(1, 4)
    assert probs["b1"] == Fraction(3, 10)
    assert probs["c1"] == Fraction(1, 15)
    _assert_exactly_one(probs)


# --- 10er: Outcome in mehreren Input-Collections ----------------------------------------------

def test_step04_ten_shared_outcome_probabilities_are_added():
    """Gleiche Outcome-ID in zwei Input-Collections -> ein Key, Summe der Anteile."""
    probs = probability.outcome_probabilities(
        ["A"] * 5 + ["B"] * 5,
        {"A": ["shared", "a2"], "B": ["shared", "b2", "b3"]},
    )
    assert probs["shared"] == Fraction(1, 2) / 2 + Fraction(1, 2) / 3
    assert probs["shared"] == Fraction(5, 12)
    assert probs["a2"] == Fraction(1, 4)
    assert probs["b2"] == Fraction(1, 6)
    assert set(probs) == {"shared", "a2", "b2", "b3"}
    _assert_exactly_one(probs)


# --- 10er: Keys, Sequenztypen, n aus der Laenge ------------------------------------------------

def test_step04_ten_keys_are_exactly_the_reachable_outcomes():
    probs = probability.outcome_probabilities(
        ["A"] * 10, {"A": ["a1", "a2"], "B": ["b1"], "C": ["c1", "c2"]}
    )
    assert set(probs) == {"a1", "a2"}
    _assert_exactly_one(probs)


def test_step04_ten_no_zero_probability_keys():
    probs = probability.outcome_probabilities(
        ["A"] * 6 + ["B"] * 4, {"A": ["a1"], "B": ["b1"], "Z": ["z1"]}
    )
    assert all(value > 0 for value in probs.values())
    assert "z1" not in probs


def test_step04_ten_accepts_tuples_as_sequences():
    from_lists = probability.outcome_probabilities(
        ["A"] * 7 + ["B"] * 3, {"A": ["a1", "a2"], "B": ["b1"]}
    )
    from_tuples = probability.outcome_probabilities(
        tuple(["A"] * 7 + ["B"] * 3), {"A": ("a1", "a2"), "B": ("b1",)}
    )
    assert from_lists == from_tuples


def test_step04_ten_n_comes_from_the_length_not_from_a_constant():
    """Drei Inputs -> Drittel. n-Validierung (10 oder 5) ist Schritt 5 (rules.py)."""
    probs = probability.outcome_probabilities(["A"] * 2 + ["B"], {"A": ["a1"], "B": ["b1"]})
    assert probs == {"a1": Fraction(2, 3), "b1": Fraction(1, 3)}
    _assert_exactly_one(probs)


def test_step04_ten_outcome_ids_may_be_any_hashable():
    key_a = ("skin", 1)
    key_b = ("skin", 2)
    probs = probability.outcome_probabilities(["A"] * 10, {"A": [key_a, key_b]})
    assert probs == {key_a: Fraction(1, 2), key_b: Fraction(1, 2)}


# --- 10er: Fehlerfaelle -----------------------------------------------------------------------

def test_step04_ten_empty_inputs_raises():
    with pytest.raises(ValueError):
        probability.outcome_probabilities([], {"A": ["a1"]})


def test_step04_ten_missing_collection_entry_raises():
    with pytest.raises(ValueError):
        probability.outcome_probabilities(["A"] * 7 + ["B"] * 3, {"A": ["a1", "a2"]})


def test_step04_ten_empty_outcome_list_raises():
    with pytest.raises(ValueError):
        probability.outcome_probabilities(["A"] * 7 + ["B"] * 3, {"A": ["a1"], "B": []})


def test_step04_ten_empty_mapping_raises():
    with pytest.raises(ValueError):
        probability.outcome_probabilities(["A"] * 10, {})


def test_step04_ten_duplicate_outcomes_in_one_collection_raise():
    with pytest.raises(ValueError):
        probability.outcome_probabilities(["A"] * 10, {"A": ["a1", "a2", "a1"]})


# --- 5er: Gold-Pool, Single-Collection ---------------------------------------------------------

def _mixed_pool():
    """4 Messer-Finishes + 2 Handschuhe."""
    return [
        KARAMBIT_FADE,
        KARAMBIT_SLAUGHTER,
        BAYONET_FADE,
        FLIP_MARBLE,
        SPORT_VICE,
        DRIVER_KING,
    ]


def test_step04_five_single_collection_non_stattrak_uses_full_pool():
    pool = _mixed_pool()
    probs = probability.gold_probabilities(["K"] * 5, {"K": pool}, is_stattrak=False)
    assert set(probs) == set(pool)
    assert all(value == Fraction(1, 6) for value in probs.values())
    _assert_exactly_one(probs)
    _assert_all_fractions(probs)


def test_step04_five_single_collection_stattrak_drops_gloves():
    pool = _mixed_pool()
    probs = probability.gold_probabilities(["K"] * 5, {"K": pool}, is_stattrak=True)
    assert set(probs) == {KARAMBIT_FADE, KARAMBIT_SLAUGHTER, BAYONET_FADE, FLIP_MARBLE}
    assert all(value == Fraction(1, 4) for value in probs.values())
    assert SPORT_VICE not in probs
    assert DRIVER_KING not in probs
    _assert_exactly_one(probs)
    _assert_all_fractions(probs)


def test_step04_five_stattrak_flag_works_positionally():
    pool = _mixed_pool()
    assert probability.gold_probabilities(["K"] * 5, {"K": pool}, True) == (
        probability.gold_probabilities(["K"] * 5, {"K": pool}, is_stattrak=True)
    )


def test_step04_five_glove_only_pool_non_stattrak_is_uniform():
    pool = [SPORT_VICE, DRIVER_KING]
    probs = probability.gold_probabilities(["K"] * 5, {"K": pool}, is_stattrak=False)
    assert probs == {SPORT_VICE: Fraction(1, 2), DRIVER_KING: Fraction(1, 2)}
    _assert_exactly_one(probs)


# --- 5er: Mischcontracts -----------------------------------------------------------------------

def test_step04_five_mixed_three_two_exact_fractions():
    """3 aus X (Pool 3) -> je 1/5; 2 aus Y (Pool 5) -> je 2/25."""
    pool_x = [KARAMBIT_FADE, BAYONET_FADE, SPORT_VICE]
    pool_y = [
        ("Talon Knife", "Crimson Web", False),
        ("Skeleton Knife", "Fade", False),
        ("Nomad Knife", "Blue Steel", False),
        ("Survival Knife", "Night Stripe", False),
        ("Hand Wraps", "Cobalt Skulls", True),
    ]
    probs = probability.gold_probabilities(
        ["X"] * 3 + ["Y"] * 2, {"X": pool_x, "Y": pool_y}, is_stattrak=False
    )
    for item in pool_x:
        assert probs[item] == Fraction(3, 5) / len(pool_x)
        assert probs[item] == Fraction(1, 5)
    for item in pool_y:
        assert probs[item] == Fraction(2, 5) / len(pool_y)
        assert probs[item] == Fraction(2, 25)
    assert set(probs) == set(pool_x) | set(pool_y)
    _assert_exactly_one(probs)
    _assert_all_fractions(probs)


def test_step04_five_mixed_stattrak_filters_each_pool_before_dividing():
    pool_x = [KARAMBIT_FADE, BAYONET_FADE, SPORT_VICE]
    pool_y = [FLIP_MARBLE, KARAMBIT_SLAUGHTER]
    probs = probability.gold_probabilities(
        ["X"] * 3 + ["Y"] * 2, {"X": pool_x, "Y": pool_y}, is_stattrak=True
    )
    assert probs[KARAMBIT_FADE] == Fraction(3, 5) / 2
    assert probs[BAYONET_FADE] == Fraction(3, 10)
    assert probs[FLIP_MARBLE] == Fraction(2, 5) / 2
    assert probs[KARAMBIT_SLAUGHTER] == Fraction(1, 5)
    assert SPORT_VICE not in probs
    _assert_exactly_one(probs)


def test_step04_five_same_finish_in_two_crates_is_added():
    """Ein Finish kann in mehreren Kisten liegen (PLAN.md 1.1) -> ein Key, Summe."""
    pool_x = [KARAMBIT_FADE, BAYONET_FADE]
    pool_y = [KARAMBIT_FADE, FLIP_MARBLE, SPORT_VICE]
    probs = probability.gold_probabilities(
        ["X"] * 4 + ["Y"], {"X": pool_x, "Y": pool_y}, is_stattrak=False
    )
    assert probs[KARAMBIT_FADE] == Fraction(4, 5) / 2 + Fraction(1, 5) / 3
    assert probs[KARAMBIT_FADE] == Fraction(7, 15)
    assert set(probs) == {KARAMBIT_FADE, BAYONET_FADE, FLIP_MARBLE, SPORT_VICE}
    _assert_exactly_one(probs)


def test_step04_five_ignores_pools_of_collections_that_are_not_inputs():
    probs = probability.gold_probabilities(
        ["K"] * 5,
        {"K": [KARAMBIT_FADE, BAYONET_FADE], "OTHER": [FLIP_MARBLE]},
        is_stattrak=False,
    )
    assert set(probs) == {KARAMBIT_FADE, BAYONET_FADE}
    _assert_exactly_one(probs)


def test_step04_five_n_comes_from_the_length_not_from_a_constant():
    """Drei Inputs -> Drittel-Anteile; n-Validierung ist Schritt 5 (rules.py)."""
    probs = probability.gold_probabilities(
        ["X"] * 2 + ["Y"],
        {"X": [KARAMBIT_FADE], "Y": [BAYONET_FADE]},
        is_stattrak=False,
    )
    assert probs == {KARAMBIT_FADE: Fraction(2, 3), BAYONET_FADE: Fraction(1, 3)}
    _assert_exactly_one(probs)


# --- 5er: Fehlerfaelle, A2 ---------------------------------------------------------------------

def test_step04_five_collection_without_gold_pool_entry_raises():
    """A2: 5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab, kein Renormieren."""
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["X"] * 3 + ["MAP"] * 2, {"X": [KARAMBIT_FADE]}, is_stattrak=False
        )


def test_step04_five_empty_gold_pool_raises():
    """Map-Collection: `gold_pool` ist leer (PLAN.md 1.1) -> A2."""
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["X"] * 3 + ["MAP"] * 2,
            {"X": [KARAMBIT_FADE], "MAP": []},
            is_stattrak=False,
        )


def test_step04_five_pool_empty_after_stattrak_filter_raises():
    """Pool nur aus Handschuhen -> bei StatTrak bleibt nichts uebrig."""
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["K"] * 5, {"K": [SPORT_VICE, DRIVER_KING]}, is_stattrak=True
        )


def test_step04_five_pool_empty_after_stattrak_filter_in_one_of_two_crates_raises():
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["X"] * 3 + ["Y"] * 2,
            {"X": [KARAMBIT_FADE], "Y": [SPORT_VICE]},
            is_stattrak=True,
        )


def test_step04_five_empty_inputs_raises():
    with pytest.raises(ValueError):
        probability.gold_probabilities([], {"K": [KARAMBIT_FADE]}, is_stattrak=False)


def test_step04_five_empty_mapping_raises():
    with pytest.raises(ValueError):
        probability.gold_probabilities(["K"] * 5, {}, is_stattrak=False)


def test_step04_five_duplicate_pool_entries_raise():
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["K"] * 5,
            {"K": [KARAMBIT_FADE, BAYONET_FADE, KARAMBIT_FADE]},
            is_stattrak=False,
        )


def test_step04_five_duplicate_gloves_raise_even_when_filtered_out():
    """Fehlerhafte Stammdaten bleiben ein Fehler, auch wenn StatTrak sie entfernen wuerde."""
    with pytest.raises(ValueError):
        probability.gold_probabilities(
            ["K"] * 5,
            {"K": [KARAMBIT_FADE, SPORT_VICE, SPORT_VICE]},
            is_stattrak=True,
        )


# --- Typen: keine floats, Summe exakt 1 --------------------------------------------------------

def test_step04_no_probability_is_a_float():
    ten = probability.outcome_probabilities(
        ["A"] * 7 + ["B"] * 3, {"A": ["a1", "a2"], "B": ["b1", "b2", "b3"]}
    )
    five = probability.gold_probabilities(
        ["X"] * 3 + ["Y"] * 2,
        {"X": [KARAMBIT_FADE, SPORT_VICE], "Y": [BAYONET_FADE, FLIP_MARBLE, DRIVER_KING]},
        is_stattrak=False,
    )
    _assert_all_fractions(ten)
    _assert_all_fractions(five)


@pytest.mark.parametrize("count_a", [1, 2, 3, 4, 5, 6, 7, 8, 9])
def test_step04_ten_sum_is_exactly_one_for_every_split(count_a):
    probs = probability.outcome_probabilities(
        ["A"] * count_a + ["B"] * (10 - count_a),
        {"A": ["a1", "a2", "a3"], "B": ["b1", "b2", "b3", "b4", "b5", "b6", "b7"]},
    )
    _assert_exactly_one(probs)


@pytest.mark.parametrize("count_x", [1, 2, 3, 4])
@pytest.mark.parametrize("stattrak", [False, True])
def test_step04_five_sum_is_exactly_one_for_every_split(count_x, stattrak):
    probs = probability.gold_probabilities(
        ["X"] * count_x + ["Y"] * (5 - count_x),
        {
            "X": [KARAMBIT_FADE, KARAMBIT_SLAUGHTER, SPORT_VICE],
            "Y": [BAYONET_FADE, FLIP_MARBLE, DRIVER_KING, ("Ursus Knife", "Fade", False)],
        },
        is_stattrak=stattrak,
    )
    _assert_exactly_one(probs)


def test_step04_ten_result_is_a_plain_dict():
    probs = probability.outcome_probabilities(["A"] * 10, {"A": ["a1", "a2"]})
    assert type(probs) is dict


def test_step04_five_result_is_a_plain_dict():
    probs = probability.gold_probabilities(["K"] * 5, {"K": [KARAMBIT_FADE]}, is_stattrak=False)
    assert type(probs) is dict
