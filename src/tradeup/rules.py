"""Schritt 5 — Contract-Regeln. Spezifikation: docs/PLAN.md 2.4 (Wortlaut):

    n = 10 gleiche Rarity <= Classified | n = 5 alle Covert | StatTrak-Status identisch |
    Souvenir nur non-StatTrak | kein `phase_variant != none` in Inputs oder Outcome-Pool |
    5er: jede Input-Collection mit `gold_pool` (A2) | `min_i <= float_i <= max_i`

Ergaenzend PLAN.md 1.1 (`phase_variant in {none, doppler, gamma_doppler, gem}`; `gold_pool`
je Collection als Liste `(model, finish, is_glove)`, leer bei Map-Collections), PLAN.md 2.1
(Souvenir-Input = normales Item derselben Collection/Rarity) und Anhang A: A2 (5er-Input aus
einer Collection ohne Gold-Pool wird abgelehnt, nicht renormiert).

Alle Zahlen und Rarity-Namen kommen aus params.yaml (CLAUDE.md): `n_inputs_standard`,
`n_inputs_gold`, `rarity_order` (aufsteigend), `rarity_max_standard_input`,
`rarity_gold_input`, `phase_variant_none`. Hier steht kein 10, kein 5 und kein
"classified"; Rarity-Vergleiche laufen ausschliesslich ueber den Index in `rarity_order`,
eine Rarity ausserhalb der Leiter ist nicht vergleichbar und damit ein Fehler (nie raten).
Floats sind Originaltext als `str` und werden nur von `floatcalc.norm` gewandelt.

Signaturen:

    InputItem(skin_id, collection, rarity, float_text, min_float, max_float,
        is_stattrak, is_souvenir, phase_variant)
        Frozen Dataclass; ein Input-Item eines Contracts.

    OutcomeItem(skin_id, collection, rarity, phase_variant)
        Frozen Dataclass; ein Eintrag des Outcome-Pools (10er).

    CollectionInfo(collection_id, gold_pool)
        Frozen Dataclass; `gold_pool` ist ein Tupel von `GoldItem` aus `probability.py`,
        leerer Pool = kein Gold-Pool (Map-Collection, PLAN.md 1.1).

    class RuleViolation(ValueError)
        `RuleViolation(rule, message="")`; Attribut `rule` traegt den Kurzcode der
        verletzten Regel, `str(exc)` enthaelt den Kurzcode.

    validate_contract(inputs, outcome_pool, collections) -> str
        Prueft alle Regeln aus 2.4 und gibt den Contract-Typ zurueck: "standard"
        (n == n_inputs_standard) oder "gold" (n == n_inputs_gold). Bei Verstoss wird
        geworfen, nichts korrigiert und nichts geraten.

    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (analog `wear._params`).

Kurzcodes (Attribut `.rule`): n_invalid, rarity_unknown, rarity_uniform, rarity_max,
rarity_gold, stattrak_uniform, souvenir_stattrak, phase_variant_input,
phase_variant_outcome, outcome_pool_gold, gold_pool_missing, float_range.

Entscheidungen, die 2.4 offen laesst (pessimistisch, CLAUDE.md):

1. Der Outcome-Pool eines 5ers ist laut 2.1 der `gold_pool` der Input-Collections; seine
   Eintraege haben laut 1.1 kein Feld `phase_variant`. Ein zusaetzlich uebergebener
   `outcome_pool` waere eine zweite, nicht abgeglichene Datenquelle und wird nicht
   stillschweigend ignoriert, sondern abgelehnt: nicht leer -> "outcome_pool_gold".
2. `collections` wird nur im 5er-Pfad gebraucht (2.4); im 10er-Pfad darf das Mapping leer
   sein. Eintraege zu Collections ausserhalb der Inputs werden in beiden Pfaden ignoriert.
3. `min_i <= float_i <= max_i` laeuft ueber `floatcalc.norm`; jeder ValueError von dort
   (Float ausserhalb der Range, entartete Range `max <= min`) wird "float_range". Ein
   TypeError (Float nicht als `str`) bleibt TypeError: er heisst, dass die Quelle ihren
   Originaltext verloren hat, und ist keine Regelverletzung.
4. Groesse, Collection und Rarity des `outcome_pool` sind nicht Teil von 2.4 und werden
   hier nicht geprueft (Sache von `probability.py` / Schritt 12); ein leerer `outcome_pool`
   ist im 10er-Pfad zulaessig.
5. Gemischte `is_souvenir`-Flags sind zulaessig: 2.1 sagt, ein Souvenir-Input ist ein
   normales Item derselben Collection/Rarity; 2.4 fordert Gleichheit nur fuer StatTrak.

Pruefreihenfolge: n -> rarity_unknown -> pfadabhaengige Rarity -> StatTrak -> Souvenir ->
`phase_variant` der Inputs -> Outcome-Pool -> Gold-Pool (A2) -> Float-Range.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from tradeup import floatcalc, params
from tradeup.probability import GoldItem

CONTRACT_STANDARD = "standard"
"""Contract-Typ mit `n_inputs_standard` Inputs (10er)."""

CONTRACT_GOLD = "gold"
"""Contract-Typ mit `n_inputs_gold` Inputs (5er)."""


@dataclass(frozen=True)
class InputItem:
    """Ein Input-Item eines Contracts. Floats sind Originaltext der Quelle als `str`."""

    skin_id: str
    collection: str
    rarity: str
    float_text: str
    min_float: str
    max_float: str
    is_stattrak: bool
    is_souvenir: bool
    phase_variant: str


@dataclass(frozen=True)
class OutcomeItem:
    """Ein Eintrag des Outcome-Pools eines 10ers (PLAN.md 2.1)."""

    skin_id: str
    collection: str
    rarity: str
    phase_variant: str


@dataclass(frozen=True)
class CollectionInfo:
    """Collection mit ihrem `gold_pool` (PLAN.md 1.1); leerer Pool = kein Gold-Pool."""

    collection_id: str
    gold_pool: tuple[GoldItem, ...]


class RuleViolation(ValueError):
    """Verstoss gegen eine Regel aus PLAN.md 2.4; `rule` traegt den Kurzcode."""

    def __init__(self, rule: str, message: str = "") -> None:
        self.rule = rule
        super().__init__(f"{rule}: {message}" if message else rule)


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


def _rarity_index(rarity: str, order: Sequence[str]) -> int:
    """Position auf der Rarity-Leiter. Nicht enthalten -> nicht vergleichbar -> Fehler."""
    if rarity not in order:
        raise RuleViolation(
            "rarity_unknown", f"Rarity steht nicht in rarity_order: {rarity!r}"
        )
    return list(order).index(rarity)


def _contract_type(count: int, n_standard: int, n_gold: int) -> str:
    """Contract-Typ aus der Anzahl Inputs; jede andere Anzahl -> n_invalid."""
    if count == n_standard:
        return CONTRACT_STANDARD
    if count == n_gold:
        return CONTRACT_GOLD
    raise RuleViolation(
        "n_invalid", f"n={count}, erlaubt sind nur {n_standard} oder {n_gold}"
    )


def _check_rarity(
    indices: Sequence[int],
    contract_type: str,
    order: Sequence[str],
    rarity_max_standard: str,
    rarity_gold: str,
) -> None:
    """10er: gleiche Rarity und hoechstens `rarity_max_standard_input`. 5er: alle Gold."""
    if contract_type == CONTRACT_STANDARD:
        if len(set(indices)) > 1:
            raise RuleViolation(
                "rarity_uniform", f"Inputs haben verschiedene Rarity-Stufen: {sorted(set(indices))}"
            )
        limit = _rarity_index(rarity_max_standard, order)
        if any(index > limit for index in indices):
            raise RuleViolation(
                "rarity_max", f"Rarity liegt ueber {rarity_max_standard!r}"
            )
        return
    gold_index = _rarity_index(rarity_gold, order)
    if any(index != gold_index for index in indices):
        raise RuleViolation("rarity_gold", f"nicht alle Inputs sind {rarity_gold!r}")


def _check_stattrak_and_souvenir(inputs: Sequence[InputItem]) -> None:
    """StatTrak-Status identisch; Souvenir nur non-StatTrak (PLAN.md 2.4)."""
    if len({item.is_stattrak for item in inputs}) > 1:
        raise RuleViolation("stattrak_uniform", "StatTrak-Status der Inputs ist nicht identisch")
    for item in inputs:
        if item.is_souvenir and item.is_stattrak:
            raise RuleViolation(
                "souvenir_stattrak", f"Souvenir-Input ist StatTrak: {item.skin_id!r}"
            )


def _check_phase_variants(
    inputs: Sequence[InputItem],
    outcome_pool: Sequence[OutcomeItem],
    contract_type: str,
    phase_none: str,
) -> None:
    """Kein `phase_variant != none` in Inputs oder Outcome-Pool; 5er: kein eigener Pool."""
    for item in inputs:
        if item.phase_variant != phase_none:
            raise RuleViolation(
                "phase_variant_input",
                f"Input {item.skin_id!r} hat phase_variant={item.phase_variant!r}",
            )
    if contract_type == CONTRACT_GOLD:
        if outcome_pool:
            raise RuleViolation(
                "outcome_pool_gold",
                "der Outcome-Pool eines 5ers ist der gold_pool (2.1); er wird nicht uebergeben",
            )
        return
    for outcome in outcome_pool:
        if outcome.phase_variant != phase_none:
            raise RuleViolation(
                "phase_variant_outcome",
                f"Outcome {outcome.skin_id!r} hat phase_variant={outcome.phase_variant!r}",
            )


def _check_gold_pools(
    inputs: Sequence[InputItem], collections: Mapping[str, CollectionInfo]
) -> None:
    """A2: jede Input-Collection eines 5ers braucht einen nicht leeren `gold_pool`."""
    for item in inputs:
        info = collections.get(item.collection)
        if info is None or not info.gold_pool:
            raise RuleViolation(
                "gold_pool_missing", f"Collection ohne gold_pool: {item.collection!r}"
            )


def _check_float_ranges(inputs: Sequence[InputItem]) -> None:
    """`min_i <= float_i <= max_i` ueber `floatcalc.norm`; TypeError bleibt TypeError."""
    for item in inputs:
        try:
            floatcalc.norm(item.float_text, item.min_float, item.max_float)
        except ValueError as exc:
            raise RuleViolation("float_range", f"Input {item.skin_id!r}: {exc}") from exc


def validate_contract(
    inputs: Sequence[InputItem],
    outcome_pool: Sequence[OutcomeItem],
    collections: Mapping[str, CollectionInfo],
) -> str:
    """Prueft alle Regeln aus PLAN.md 2.4 und gibt den Contract-Typ zurueck.

    Rueckgabe "standard" (n == `n_inputs_standard`) oder "gold" (n == `n_inputs_gold`).
    Jeder Verstoss ist eine `RuleViolation` mit Kurzcode; es wird nichts korrigiert und
    nichts geraten (CLAUDE.md).
    """
    p = _params()
    contract_type = _contract_type(
        len(inputs), int(p["n_inputs_standard"]), int(p["n_inputs_gold"])
    )
    order = list(p["rarity_order"])
    indices = [_rarity_index(item.rarity, order) for item in inputs]
    _check_rarity(
        indices,
        contract_type,
        order,
        str(p["rarity_max_standard_input"]),
        str(p["rarity_gold_input"]),
    )
    _check_stattrak_and_souvenir(inputs)
    _check_phase_variants(inputs, outcome_pool, contract_type, str(p["phase_variant_none"]))
    if contract_type == CONTRACT_GOLD:
        _check_gold_pools(inputs, collections)
    _check_float_ranges(inputs)
    return contract_type
