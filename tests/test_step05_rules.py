"""Schritt 5 — Gate-Test Contract-Regeln (PLAN.md 2.4).

Plan-Wortlaut (2.4, „Regeln (Fehler bei Verstoss)"):

    n = 10 gleiche Rarity <= Classified | n = 5 alle Covert | StatTrak-Status identisch |
    Souvenir nur non-StatTrak | kein `phase_variant != none` in Inputs oder Outcome-Pool |
    5er: jede Input-Collection mit `gold_pool` (A2) | `min_i <= float_i <= max_i`

Ergaenzend: PLAN.md 1.1 (Pflichtfelder je Skin, `phase_variant in {none, doppler,
gamma_doppler, gem}`, `gold_pool` je Collection als Liste `(model, finish, is_glove)`, leer
bei Map-Collections), PLAN.md 2.1 (Souvenir-Input = normales Item derselben
Collection/Rarity), Anhang A: A2 (5er-Input aus Collection ohne Gold-Pool -> ablehnen).

Alle Zahlen und Rarity-Namen kommen aus params.yaml (CLAUDE.md): `n_inputs_standard`,
`n_inputs_gold`, `rarity_order` (aufsteigend), `rarity_max_standard_input`,
`rarity_gold_input`, `phase_variant_none`. In dieser Datei steht kein 10, kein 5 und kein
"classified" als Sollwert; jede Menge von Inputs wird aus `params.load()` abgeleitet.
Floats sind ueberall Originaltext als `str` (CLAUDE.md).

Festgelegte oeffentliche API von `src/tradeup/rules.py`:

    @dataclass(frozen=True) InputItem(skin_id: str, collection: str, rarity: str,
        float_text: str, min_float: str, max_float: str, is_stattrak: bool,
        is_souvenir: bool, phase_variant: str)
    @dataclass(frozen=True) OutcomeItem(skin_id: str, collection: str, rarity: str,
        phase_variant: str)
    @dataclass(frozen=True) CollectionInfo(collection_id: str,
        gold_pool: tuple[GoldItem, ...])
        `GoldItem` ist das Tupel `(model, finish, is_glove)` aus `probability.py`;
        leerer Pool = kein Gold-Pool (Map-Collection, PLAN.md 1.1).

    class RuleViolation(ValueError)
        `RuleViolation(rule, message="")`; Attribut `rule: str` traegt den Kurzcode der
        verletzten Regel, `str(exc)` enthaelt den Kurzcode.

    validate_contract(inputs, outcome_pool, collections) -> str
        Prueft alle Regeln aus 2.4 und gibt bei Erfolg den Contract-Typ zurueck:
        "standard" (n == n_inputs_standard) oder "gold" (n == n_inputs_gold).
        Jede andere Anzahl -> RuleViolation("n_invalid"). Bei Verstoss wird geworfen,
        nichts korrigiert und nichts geraten.

    `_params()` -> dict: einziger Zugriff des Moduls auf params.yaml (monkeypatchbar,
        analog `wear._params`).

Kurzcodes (Attribut `.rule`):

    n_invalid, rarity_unknown, rarity_uniform, rarity_max, rarity_gold,
    stattrak_uniform, souvenir_stattrak, phase_variant_input, phase_variant_outcome,
    outcome_pool_gold, gold_pool_missing, float_range

Entscheidungen, die 2.4 offen laesst (pessimistisch, CLAUDE.md):

1. `outcome_pool` beim 5er: Der Outcome-Pool eines 5ers ist laut 2.1 der `gold_pool` der
   Input-Collections; seine Eintraege `(model, finish, is_glove)` haben laut 1.1 gar kein
   Feld `phase_variant`. Ein zusaetzlich uebergebener `outcome_pool` waere also eine
   zweite, nicht abgeglichene Datenquelle. Er wird deshalb nicht stillschweigend ignoriert
   (das koennte einen `phase_variant`-Verstoss verdecken), sondern muss leer sein:
   nicht leer -> RuleViolation("outcome_pool_gold").
2. `collections` wird nur im 5er-Pfad gebraucht (2.4: „5er: jede Input-Collection mit
   gold_pool"). Im 10er-Pfad darf das Mapping leer sein; Eintraege zu Collections
   ausserhalb der Inputs werden in beiden Pfaden ignoriert.
3. `float_range`: Die Pruefung `min_i <= float_i <= max_i` laeuft ueber
   `floatcalc.norm()`; jeder `ValueError` von dort (Float ausserhalb der Range, entartete
   Range `max <= min`) wird als RuleViolation("float_range") gemeldet. Ein `TypeError`
   (Float nicht als `str` uebergeben) bleibt ein `TypeError` und wird nicht in eine
   Regelverletzung umgedeutet — er heisst, dass die Quelle ihren Originaltext verloren hat.
4. Groesse, Collection und Rarity des `outcome_pool` sind nicht Teil von 2.4 und werden
   hier nicht geprueft (das ist Sache von `probability.py` / Schritt 12). Ein leerer
   `outcome_pool` ist im 10er-Pfad zulaessig.
5. Gemischte `is_souvenir`-Flags sind zulaessig: 2.1 sagt, ein Souvenir-Input ist ein
   normales Item derselben Collection/Rarity; 2.4 fordert Gleichheit nur fuer StatTrak.

Pruefreihenfolge (Implementierungs-Vorschlag, nicht testverbindlich): n -> rarity_unknown
-> pfadabhaengige Rarity -> StatTrak -> Souvenir -> phase_variant Inputs -> Outcome-Pool
-> Gold-Pool (A2) -> Float-Range. Jeder Verstoss-Test unten enthaelt genau einen Verstoss;
bei mehreren Verstoessen sagt der Test nur, dass ueberhaupt geworfen wird.
"""
import dataclasses

import pytest

from tradeup import params, rules

# --- Sollwerte ausschliesslich aus params.yaml ------------------------------------------------

_P = params.load()
N_STANDARD = int(_P["n_inputs_standard"])
N_GOLD = int(_P["n_inputs_gold"])
RARITY_ORDER = list(_P["rarity_order"])
RARITY_MAX_STANDARD = str(_P["rarity_max_standard_input"])
RARITY_GOLD = str(_P["rarity_gold_input"])
PHASE_NONE = str(_P["phase_variant_none"])
RARITY_BELOW_MAX = RARITY_ORDER[RARITY_ORDER.index(RARITY_MAX_STANDARD) - 1]

# phase_variant-Werte != none aus PLAN.md 1.1
PHASE_DOPPLER = "doppler"
PHASE_GAMMA = "gamma_doppler"
PHASE_GEM = "gem"

# Gold-Pool-Eintraege `(model, finish, is_glove)` — PLAN.md 1.1
KARAMBIT_FADE = ("Karambit", "Fade", False)
BAYONET_FADE = ("Bayonet", "Fade", False)
SPORT_VICE = ("Sport Gloves", "Vice", True)


def _input(
    *,
    skin_id="s1",
    collection="A",
    rarity=RARITY_MAX_STANDARD,
    float_text="0.10",
    min_float="0.00",
    max_float="1.00",
    is_stattrak=False,
    is_souvenir=False,
    phase_variant=PHASE_NONE,
):
    """Ein gueltiger Input; jeder Test veraendert genau das Feld seiner Regel."""
    return rules.InputItem(
        skin_id=skin_id,
        collection=collection,
        rarity=rarity,
        float_text=float_text,
        min_float=min_float,
        max_float=max_float,
        is_stattrak=is_stattrak,
        is_souvenir=is_souvenir,
        phase_variant=phase_variant,
    )


def _inputs(count, **kwargs):
    return [_input(**kwargs) for _ in range(count)]


def _outcome(skin_id="o1", collection="A", rarity=RARITY_GOLD, phase_variant=PHASE_NONE):
    return rules.OutcomeItem(
        skin_id=skin_id, collection=collection, rarity=rarity, phase_variant=phase_variant
    )


def _collections(pools):
    """`{collection_id: [GoldItem, ...]}` -> `{collection_id: CollectionInfo}`."""
    return {
        cid: rules.CollectionInfo(collection_id=cid, gold_pool=tuple(pool))
        for cid, pool in pools.items()
    }


def _standard_outcomes():
    return [_outcome(skin_id="o1"), _outcome(skin_id="o2")]


def _gold_inputs(count=None, **kwargs):
    kwargs.setdefault("rarity", RARITY_GOLD)
    return _inputs(N_GOLD if count is None else count, **kwargs)


def _gold_collections(*collection_ids):
    return _collections({cid: [KARAMBIT_FADE, BAYONET_FADE] for cid in collection_ids})


def _violation(inputs, outcome_pool=(), collections=None):
    """Ruft validate_contract auf und gibt den Kurzcode der geworfenen Regel zurueck."""
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(inputs, outcome_pool, collections or {})
    return excinfo.value.rule


# --- params.yaml liefert die Spielmechanik ------------------------------------------------

def test_step05_params_provide_game_mechanics():
    for key in (
        "n_inputs_standard",
        "n_inputs_gold",
        "rarity_order",
        "rarity_max_standard_input",
        "rarity_gold_input",
        "phase_variant_none",
    ):
        assert key in _P, f"params.yaml: {key} fehlt"
    assert N_STANDARD > N_GOLD > 0
    assert RARITY_MAX_STANDARD in RARITY_ORDER
    assert RARITY_GOLD in RARITY_ORDER
    assert RARITY_ORDER.index(RARITY_GOLD) > RARITY_ORDER.index(RARITY_MAX_STANDARD)
    assert RARITY_ORDER.index(RARITY_MAX_STANDARD) >= 1
    assert len(set(RARITY_ORDER)) == len(RARITY_ORDER)


def test_step05_module_reads_params_through_one_helper():
    """`rules._params()` ist der einzige Zugriff auf params.yaml (analog `wear._params`)."""
    assert rules._params() == params.load()


# --- Gueltige Contracts -------------------------------------------------------------------

def test_step05_valid_standard_contract_returns_standard():
    result = rules.validate_contract(
        _inputs(N_STANDARD), _standard_outcomes(), {}
    )
    assert result == "standard"
    assert type(result) is str


def test_step05_valid_standard_contract_below_max_rarity():
    inputs = _inputs(N_STANDARD, rarity=RARITY_BELOW_MAX)
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_valid_standard_contract_lowest_rarity():
    inputs = _inputs(N_STANDARD, rarity=RARITY_ORDER[0])
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_valid_standard_contract_all_stattrak():
    inputs = _inputs(N_STANDARD, is_stattrak=True)
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_valid_souvenir_standard_contract_non_stattrak():
    """PLAN.md 2.1: Souvenir-Input = normales Item derselben Collection/Rarity."""
    inputs = _inputs(N_STANDARD, is_souvenir=True, is_stattrak=False)
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_mixed_souvenir_and_normal_inputs_are_allowed():
    """2.4 fordert Gleichheit nur fuer StatTrak, nicht fuer Souvenir."""
    half = N_STANDARD // 2
    inputs = _inputs(half, is_souvenir=True) + _inputs(N_STANDARD - half, is_souvenir=False)
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_valid_mixed_collection_contract_seven_three():
    count_b = 3
    inputs = _inputs(N_STANDARD - count_b, collection="A") + _inputs(count_b, collection="B")
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_valid_gold_contract_returns_gold():
    result = rules.validate_contract(_gold_inputs(), (), _gold_collections("A"))
    assert result == "gold"
    assert type(result) is str


def test_step05_valid_gold_contract_mixed_collections():
    count_y = 2
    inputs = _gold_inputs(N_GOLD - count_y, collection="X") + _gold_inputs(
        count_y, collection="Y"
    )
    collections = _collections({"X": [KARAMBIT_FADE], "Y": [BAYONET_FADE, SPORT_VICE]})
    assert rules.validate_contract(inputs, (), collections) == "gold"


def test_step05_valid_gold_contract_all_stattrak():
    inputs = _gold_inputs(is_stattrak=True)
    assert rules.validate_contract(inputs, (), _gold_collections("A")) == "gold"


def test_step05_standard_path_needs_no_collections():
    """2.4 verlangt `gold_pool` nur im 5er-Pfad."""
    assert rules.validate_contract(_inputs(N_STANDARD), _standard_outcomes(), {}) == "standard"


def test_step05_collections_outside_the_inputs_are_ignored():
    collections = _collections({"A": [KARAMBIT_FADE], "UNUSED": []})
    assert rules.validate_contract(_gold_inputs(), (), collections) == "gold"


def test_step05_empty_outcome_pool_is_allowed_in_standard_path():
    assert rules.validate_contract(_inputs(N_STANDARD), (), {}) == "standard"


def test_step05_accepts_tuples_as_sequences():
    inputs = tuple(_inputs(N_STANDARD))
    assert rules.validate_contract(inputs, tuple(_standard_outcomes()), {}) == "standard"


# --- Regel: n = 10 oder n = 5 -------------------------------------------------------------

@pytest.mark.parametrize(
    "count",
    [
        0,
        1,
        N_GOLD - 1,
        N_GOLD + 1,
        N_STANDARD - 1,
        N_STANDARD + 1,
        2 * N_STANDARD,
    ],
)
def test_step05_invalid_input_count_raises_n_invalid(count):
    assert _violation(_inputs(count)) == "n_invalid"


def test_step05_n_invalid_is_a_value_error():
    with pytest.raises(ValueError):
        rules.validate_contract(_inputs(N_STANDARD - 1), (), {})


# --- Regel: 10er, gleiche Rarity ----------------------------------------------------------

def test_step05_standard_mixed_rarity_raises_rarity_uniform():
    inputs = _inputs(N_STANDARD - 1, rarity=RARITY_MAX_STANDARD) + _inputs(
        1, rarity=RARITY_BELOW_MAX
    )
    assert _violation(inputs, _standard_outcomes()) == "rarity_uniform"


def test_step05_standard_mixed_rarity_raises_regardless_of_order():
    inputs = _inputs(1, rarity=RARITY_ORDER[0]) + _inputs(
        N_STANDARD - 1, rarity=RARITY_BELOW_MAX
    )
    assert _violation(inputs, _standard_outcomes()) == "rarity_uniform"


# --- Regel: 10er, Rarity <= Classified ----------------------------------------------------

def test_step05_standard_rarity_above_max_raises_rarity_max():
    """Alle Inputs Covert, aber n = 10 -> oberhalb `rarity_max_standard_input`."""
    inputs = _inputs(N_STANDARD, rarity=RARITY_GOLD)
    assert _violation(inputs, _standard_outcomes()) == "rarity_max"


# --- Regel: 5er, alle Covert --------------------------------------------------------------

def test_step05_gold_with_one_non_covert_input_raises_rarity_gold():
    inputs = _gold_inputs(N_GOLD - 1) + _inputs(1, rarity=RARITY_MAX_STANDARD)
    assert _violation(inputs, (), _gold_collections("A")) == "rarity_gold"


def test_step05_gold_all_non_covert_raises_rarity_gold():
    inputs = _inputs(N_GOLD, rarity=RARITY_MAX_STANDARD)
    assert _violation(inputs, (), _gold_collections("A")) == "rarity_gold"


# --- Regel: Rarity muss auf der Leiter stehen ---------------------------------------------

def test_step05_unknown_rarity_raises_rarity_unknown():
    """Rarity ausserhalb `rarity_order`: nicht vergleichbar -> Fehler, keine Annahme."""
    inputs = _inputs(N_STANDARD, rarity="mythical")
    assert _violation(inputs, _standard_outcomes()) == "rarity_unknown"


def test_step05_empty_rarity_raises_rarity_unknown():
    inputs = _inputs(N_STANDARD, rarity="")
    assert _violation(inputs, _standard_outcomes()) == "rarity_unknown"


# --- Regel: StatTrak-Status identisch -----------------------------------------------------

def test_step05_mixed_stattrak_raises_stattrak_uniform():
    inputs = _inputs(N_STANDARD - 1, is_stattrak=False) + _inputs(1, is_stattrak=True)
    assert _violation(inputs, _standard_outcomes()) == "stattrak_uniform"


def test_step05_mixed_stattrak_in_gold_contract_raises_stattrak_uniform():
    inputs = _gold_inputs(N_GOLD - 1, is_stattrak=True) + _gold_inputs(1, is_stattrak=False)
    assert _violation(inputs, (), _gold_collections("A")) == "stattrak_uniform"


# --- Regel: Souvenir nur non-StatTrak -----------------------------------------------------

def test_step05_souvenir_stattrak_input_raises_souvenir_stattrak():
    """Alle Inputs StatTrak *und* Souvenir: StatTrak ist einheitlich, Souvenir verboten."""
    inputs = _inputs(N_STANDARD, is_souvenir=True, is_stattrak=True)
    assert _violation(inputs, _standard_outcomes()) == "souvenir_stattrak"


# --- Regel: kein phase_variant != none ----------------------------------------------------

@pytest.mark.parametrize("phase", [PHASE_DOPPLER, PHASE_GAMMA, PHASE_GEM])
def test_step05_phase_variant_input_raises_phase_variant_input(phase):
    inputs = _inputs(N_STANDARD - 1) + _inputs(1, phase_variant=phase)
    assert _violation(inputs, _standard_outcomes()) == "phase_variant_input"


def test_step05_phase_variant_in_gold_input_raises_phase_variant_input():
    inputs = _gold_inputs(N_GOLD - 1) + _gold_inputs(1, phase_variant=PHASE_DOPPLER)
    assert _violation(inputs, (), _gold_collections("A")) == "phase_variant_input"


@pytest.mark.parametrize("phase", [PHASE_DOPPLER, PHASE_GAMMA, PHASE_GEM])
def test_step05_phase_variant_outcome_raises_phase_variant_outcome(phase):
    outcomes = [_outcome(skin_id="o1"), _outcome(skin_id="o2", phase_variant=phase)]
    assert _violation(_inputs(N_STANDARD), outcomes) == "phase_variant_outcome"


# --- Entscheidung: 5er hat keinen eigenen Outcome-Pool ------------------------------------

def test_step05_gold_with_non_empty_outcome_pool_raises_outcome_pool_gold():
    """Der Outcome-Pool eines 5ers ist der `gold_pool` (2.1); ein zweiter Pool wird
    nicht stillschweigend ignoriert, sondern abgelehnt (pessimistisch)."""
    violation = _violation(_gold_inputs(), _standard_outcomes(), _gold_collections("A"))
    assert violation == "outcome_pool_gold"


# --- Regel: 5er, jede Input-Collection mit gold_pool (A2) ---------------------------------

def test_step05_gold_with_empty_gold_pool_raises_gold_pool_missing():
    """Map-Collection: `gold_pool` ist leer (PLAN.md 1.1) -> A2, ablehnen."""
    collections = _collections({"A": [KARAMBIT_FADE], "MAP": []})
    inputs = _gold_inputs(N_GOLD - 1, collection="A") + _gold_inputs(1, collection="MAP")
    assert _violation(inputs, (), collections) == "gold_pool_missing"


def test_step05_gold_with_collection_not_in_mapping_raises_gold_pool_missing():
    collections = _collections({"A": [KARAMBIT_FADE]})
    inputs = _gold_inputs(N_GOLD - 1, collection="A") + _gold_inputs(1, collection="B")
    assert _violation(inputs, (), collections) == "gold_pool_missing"


def test_step05_gold_with_empty_collections_mapping_raises_gold_pool_missing():
    assert _violation(_gold_inputs(), (), {}) == "gold_pool_missing"


def test_step05_standard_contract_with_empty_gold_pool_is_valid():
    """A2 gilt nur fuer den 5er; ein 10er aus einer Map-Collection ist zulaessig."""
    collections = _collections({"A": []})
    inputs = _inputs(N_STANDARD, collection="A")
    assert rules.validate_contract(inputs, _standard_outcomes(), collections) == "standard"


# --- Regel: min_i <= float_i <= max_i -----------------------------------------------------

def test_step05_float_above_max_raises_float_range():
    inputs = _inputs(N_STANDARD - 1) + _inputs(1, float_text="0.90", max_float="0.80")
    assert _violation(inputs, _standard_outcomes()) == "float_range"


def test_step05_float_below_min_raises_float_range():
    inputs = _inputs(N_STANDARD - 1) + _inputs(1, float_text="0.01", min_float="0.06")
    assert _violation(inputs, _standard_outcomes()) == "float_range"


def test_step05_float_range_checked_in_gold_contract():
    inputs = _gold_inputs(N_GOLD - 1) + _gold_inputs(
        1, float_text="0.90", min_float="0.00", max_float="0.80"
    )
    assert _violation(inputs, (), _gold_collections("A")) == "float_range"


def test_step05_degenerate_float_range_raises_float_range():
    """`max <= min` ist keine brauchbare Range (floatcalc) -> Verstoss, kein Raten."""
    inputs = _inputs(N_STANDARD - 1) + _inputs(
        1, float_text="0.50", min_float="0.80", max_float="0.80"
    )
    assert _violation(inputs, _standard_outcomes()) == "float_range"


def test_step05_float_exactly_at_min_is_valid():
    """`min_i <= float_i` ist inklusiv."""
    inputs = _inputs(N_STANDARD, float_text="0.06", min_float="0.06", max_float="0.80")
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_float_exactly_at_max_is_valid():
    """`float_i <= max_i` ist inklusiv."""
    inputs = _inputs(N_STANDARD, float_text="0.80", min_float="0.06", max_float="0.80")
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_float_must_stay_source_text():
    """Ein bereits gewandelter Float (kein `str`) ist ein TypeError, keine Regelverletzung."""
    inputs = _inputs(N_STANDARD - 1) + [_input(float_text="0.10")]
    inputs[-1] = dataclasses.replace(inputs[-1], float_text=0.10)
    with pytest.raises(TypeError):
        rules.validate_contract(inputs, _standard_outcomes(), {})


def test_step05_full_precision_float_text_is_not_rounded():
    """Originaltext der Quelle bleibt unveraendert (CLAUDE.md)."""
    text = "0.0699999988079071"
    item = _input(float_text=text, min_float="0.06", max_float="0.80")
    assert item.float_text == text
    assert rules.validate_contract([item] * N_STANDARD, _standard_outcomes(), {}) == "standard"


# --- Mehrere Verstoesse: es wird geworfen, nicht geraten -----------------------------------

def test_step05_multiple_violations_raise_one_of_the_documented_rules():
    documented = {
        "n_invalid",
        "rarity_unknown",
        "rarity_uniform",
        "rarity_max",
        "rarity_gold",
        "stattrak_uniform",
        "souvenir_stattrak",
        "phase_variant_input",
        "phase_variant_outcome",
        "outcome_pool_gold",
        "gold_pool_missing",
        "float_range",
    }
    inputs = _inputs(N_STANDARD - 1, rarity=RARITY_GOLD, is_stattrak=True) + _inputs(
        1, rarity=RARITY_BELOW_MAX, phase_variant=PHASE_DOPPLER, float_text="1.10"
    )
    outcomes = [_outcome(phase_variant=PHASE_GEM)]
    assert _violation(inputs, outcomes) in documented


# --- RuleViolation ------------------------------------------------------------------------

def test_step05_rule_violation_is_a_value_error_with_rule_code():
    exc = rules.RuleViolation("float_range")
    assert isinstance(exc, ValueError)
    assert exc.rule == "float_range"
    assert "float_range" in str(exc)


def test_step05_rule_violation_carries_a_message():
    exc = rules.RuleViolation("n_invalid", "Kontext")
    assert exc.rule == "n_invalid"
    assert "Kontext" in str(exc)


# --- Dataclasses: frozen, Feldreihenfolge -------------------------------------------------

def test_step05_input_item_is_frozen_dataclass():
    item = _input()
    assert dataclasses.is_dataclass(item)
    with pytest.raises(dataclasses.FrozenInstanceError):
        item.float_text = "0.20"


def test_step05_outcome_item_is_frozen_dataclass():
    outcome = _outcome()
    assert dataclasses.is_dataclass(outcome)
    with pytest.raises(dataclasses.FrozenInstanceError):
        outcome.phase_variant = PHASE_DOPPLER


def test_step05_collection_info_is_frozen_dataclass():
    info = rules.CollectionInfo(collection_id="A", gold_pool=(KARAMBIT_FADE,))
    assert dataclasses.is_dataclass(info)
    with pytest.raises(dataclasses.FrozenInstanceError):
        info.gold_pool = ()


def test_step05_input_item_field_order():
    positional = rules.InputItem(
        "s1", "A", RARITY_MAX_STANDARD, "0.10", "0.00", "1.00", False, False, PHASE_NONE
    )
    assert positional == _input()


def test_step05_outcome_item_field_order():
    positional = rules.OutcomeItem("o1", "A", RARITY_GOLD, PHASE_NONE)
    assert positional == _outcome()


def test_step05_collection_info_field_order():
    positional = rules.CollectionInfo("A", (KARAMBIT_FADE,))
    assert positional == rules.CollectionInfo(collection_id="A", gold_pool=(KARAMBIT_FADE,))


# --- Alle Zahlen und Rarity-Namen kommen aus params.yaml ----------------------------------

def _patch_params(monkeypatch, patched):
    monkeypatch.setattr(rules, "_params", lambda: patched, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: patched)


def test_step05_input_count_comes_from_params(monkeypatch):
    """`n_inputs_standard` auf 4 gesetzt: dann sind 4 Inputs gueltig, 10 nicht mehr."""
    patched = dict(_P)
    patched["n_inputs_standard"] = 4
    _patch_params(monkeypatch, patched)
    inputs = _inputs(patched["n_inputs_standard"])
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(_inputs(N_STANDARD), _standard_outcomes(), {})
    assert excinfo.value.rule == "n_invalid"


def test_step05_gold_input_count_comes_from_params(monkeypatch):
    patched = dict(_P)
    patched["n_inputs_gold"] = 3
    _patch_params(monkeypatch, patched)
    inputs = _gold_inputs(patched["n_inputs_gold"])
    assert rules.validate_contract(inputs, (), _gold_collections("A")) == "gold"
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(_gold_inputs(N_GOLD), (), _gold_collections("A"))
    assert excinfo.value.rule == "n_invalid"


def test_step05_rarity_ladder_comes_from_params(monkeypatch):
    """Leiter umgestellt: Covert liegt jetzt unter Classified -> 10er aus Covert gueltig."""
    patched = dict(_P)
    reordered = [r for r in RARITY_ORDER if r not in (RARITY_GOLD, RARITY_MAX_STANDARD)]
    reordered += [RARITY_GOLD, RARITY_MAX_STANDARD]
    patched["rarity_order"] = reordered
    _patch_params(monkeypatch, patched)
    inputs = _inputs(N_STANDARD, rarity=RARITY_GOLD)
    assert rules.validate_contract(inputs, _standard_outcomes(), {}) == "standard"


def test_step05_max_standard_rarity_comes_from_params(monkeypatch):
    """Obergrenze auf die unterste Stufe gesetzt: alles darueber ist dann rarity_max."""
    patched = dict(_P)
    patched["rarity_max_standard_input"] = RARITY_ORDER[0]
    _patch_params(monkeypatch, patched)
    inputs = _inputs(N_STANDARD, rarity=RARITY_BELOW_MAX)
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(inputs, _standard_outcomes(), {})
    assert excinfo.value.rule == "rarity_max"
    lowest = _inputs(N_STANDARD, rarity=RARITY_ORDER[0])
    assert rules.validate_contract(lowest, _standard_outcomes(), {}) == "standard"


def test_step05_gold_rarity_comes_from_params(monkeypatch):
    """`rarity_gold_input` auf die unterste Stufe gesetzt: 5er aus Covert wird ungueltig."""
    patched = dict(_P)
    patched["rarity_gold_input"] = RARITY_ORDER[0]
    _patch_params(monkeypatch, patched)
    valid = _inputs(N_GOLD, rarity=RARITY_ORDER[0])
    assert rules.validate_contract(valid, (), _gold_collections("A")) == "gold"
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(_gold_inputs(), (), _gold_collections("A"))
    assert excinfo.value.rule == "rarity_gold"


def test_step05_phase_variant_none_comes_from_params(monkeypatch):
    """`phase_variant_none` umbenannt: dann ist der alte Wert ein Verstoss."""
    patched = dict(_P)
    patched["phase_variant_none"] = "plain"
    _patch_params(monkeypatch, patched)
    inputs = _inputs(N_STANDARD, phase_variant="plain")
    assert rules.validate_contract(inputs, [_outcome(phase_variant="plain")], {}) == "standard"
    with pytest.raises(rules.RuleViolation) as excinfo:
        rules.validate_contract(_inputs(N_STANDARD), _standard_outcomes(), {})
    assert excinfo.value.rule == "phase_variant_input"
