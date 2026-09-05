"""Schritt 4 — Wahrscheinlichkeiten. Spezifikation: docs/PLAN.md 2.1 (Wortlaut):

    10er:  P(c) = Inputs aus c / 10;   P(o in c) = P(c) / |Outcomes naechste Stufe in c|
    5er:   P(k) = Inputs aus k / 5;    Pool(k) = gold_pool(k), bei StatTrak nur is_glove = false
           P(o in k) = P(k) / |Pool(k)|

`n` (10 bzw. 5) kommt ausschliesslich aus `len(input_collections)` und steht nirgends im
Code; die Pruefung auf n = 10 / n = 5 ist Sache von PLAN.md 2.4. Alle Wahrscheinlichkeiten
sind `fractions.Fraction` (CLAUDE.md), nie `float`; die Summe ueber alle Outcomes ist exakt 1.

A1 (Anhang A): Gleichverteilung im Gold-Pool ueber alle `(model, finish)`, keine
Zwischenstufe — deshalb `P(k) / |Pool(k)|` ohne Gewichte.
A2 (Anhang A): 5er-Input aus einer Collection ohne Gold-Pool wird abgelehnt, nicht
renormiert; fehlender, leerer oder nach dem StatTrak-Filter leerer Pool ist ein ValueError.
PLAN.md 1.1: `gold_pool` ist eine Liste `(model, finish, is_glove)`, leer bei
Map-Collections; dasselbe Messer-/Handschuh-Finish kann in mehreren Kisten liegen und
bekommt dann die Summe seiner Anteile.

Signaturen:

    collection_shares(input_collections: Sequence[str]) -> dict[str, Fraction]
        `P(c) = Inputs aus c / len(input_collections)`. Summe exakt 1; leere Sequenz ->
        ValueError (pessimistisch: nie raten).

    outcome_probabilities(
        input_collections: Sequence[str],
        outcomes_by_collection: Mapping[str, Sequence[Hashable]],
    ) -> dict[Hashable, Fraction]
        10er-Pfad. Fehlender oder leerer Eintrag zu einer Input-Collection sowie Duplikate
        in einer Outcome-Liste -> ValueError. Eintraege zu Collections ausserhalb der Inputs
        werden ignoriert.

    gold_probabilities(
        input_collections: Sequence[str],
        gold_pool_by_collection: Mapping[str, Sequence[GoldItem]],
        is_stattrak: bool,
    ) -> dict[GoldItem, Fraction]
        5er-Pfad. Bei `is_stattrak=True` bleiben nur Eintraege mit `is_glove == False`.

Abgrenzung: dieses Modul prueft die Contract-Regeln aus PLAN.md 2.4 nicht (n, Rarity,
StatTrak-Gleichheit, Souvenir, `phase_variant`). Das ist Schritt 5 (`rules.py`); hier werden
bereits gueltige Inputs vorausgesetzt. Einzige Ausnahme ist die in 2.1 ausdruecklich
genannte A2.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Mapping, Sequence
from fractions import Fraction

GoldItem = tuple[str, str, bool]
"""Gold-Pool-Eintrag `(model, finish, is_glove)` gemaess PLAN.md 1.1."""


def collection_shares(input_collections: Sequence[str]) -> dict[str, Fraction]:
    """`P(c) = Inputs aus c / n` je Input-Collection; n ist die Laenge der Eingabe.

    Leere Eingabe -> ValueError: ohne Inputs gibt es keinen Anteil, und geraten wird nicht.
    """
    total = len(input_collections)
    if not total:
        raise ValueError("Keine Inputs: P(c) ist ohne Input-Collections nicht definiert")
    return {
        collection: Fraction(count, total)
        for collection, count in Counter(input_collections).items()
    }


def _entry(
    mapping: Mapping[str, Sequence[Hashable]], collection: str, what: str
) -> Sequence[Hashable]:
    """Eintrag zu einer Input-Collection holen. Fehlend oder leer -> ValueError (A2)."""
    if collection not in mapping:
        raise ValueError(f"{what} fehlt fuer Input-Collection {collection!r}")
    entries = mapping[collection]
    if not len(entries):
        raise ValueError(f"{what} ist leer fuer Input-Collection {collection!r}")
    return entries


def _reject_duplicates(entries: Sequence[Hashable], collection: str, what: str) -> None:
    """Doppelte Eintraege sind fehlerhafte Stammdaten und damit ein Fehler, keine Korrektur."""
    if len(set(entries)) != len(entries):
        raise ValueError(f"{what} von {collection!r} enthaelt Duplikate: {entries!r}")


def _glove_flag(item: GoldItem, collection: str) -> bool:
    """`is_glove` eines Gold-Pool-Eintrags `(model, finish, is_glove)` (PLAN.md 1.1).

    Nicht-`bool` -> TypeError: der StatTrak-Filter darf nichts interpretieren, was kein
    ausdrueckliches `true`/`false` der Stammdaten ist (pessimistisch).
    """
    flag = item[2]  # Tupel-Index aus PLAN.md 1.1: (model, finish, is_glove)
    if not isinstance(flag, bool):
        raise TypeError(
            f"is_glove muss bool sein, Gold-Pool von {collection!r} enthaelt {item!r}"
        )
    return flag


def outcome_probabilities(
    input_collections: Sequence[str],
    outcomes_by_collection: Mapping[str, Sequence[Hashable]],
) -> dict[Hashable, Fraction]:
    """10er-Pfad: `P(o in c) = P(c) / |Outcomes naechste Stufe in c|` (PLAN.md 2.1).

    Ein Outcome, das in mehreren Input-Collections vorkommt, bekommt die Summe seiner
    Anteile. Ergebnis enthaelt nur erreichbare Outcomes; alle Werte sind > 0.
    """
    probabilities: dict[Hashable, Fraction] = {}
    for collection, share in collection_shares(input_collections).items():
        outcomes = _entry(outcomes_by_collection, collection, "Outcome-Liste")
        _reject_duplicates(outcomes, collection, "Outcome-Liste")
        per_outcome = share / len(outcomes)
        for outcome in outcomes:
            probabilities[outcome] = probabilities.get(outcome, Fraction(0)) + per_outcome
    return probabilities


def gold_probabilities(
    input_collections: Sequence[str],
    gold_pool_by_collection: Mapping[str, Sequence[GoldItem]],
    is_stattrak: bool,
) -> dict[GoldItem, Fraction]:
    """5er-Pfad: `P(o in k) = P(k) / |Pool(k)|`, bei StatTrak nur `is_glove = false` (2.1).

    Der Pool wird je Collection gefiltert und erst danach geteilt. Duplikate werden vor dem
    Filter geprueft: fehlerhafte Stammdaten bleiben ein Fehler, auch wenn der StatTrak-Filter
    sie entfernen wuerde. Fehlender, leerer oder nach dem Filter leerer Pool -> ValueError
    (A2: ablehnen, nicht renormieren). Dasselbe Finish in zwei Kisten wird addiert (1.1).
    """
    probabilities: dict[GoldItem, Fraction] = {}
    for collection, share in collection_shares(input_collections).items():
        pool = _entry(gold_pool_by_collection, collection, "Gold-Pool")
        _reject_duplicates(pool, collection, "Gold-Pool")
        gloves = [_glove_flag(item, collection) for item in pool]
        usable = [
            item
            for item, is_glove in zip(pool, gloves, strict=True)
            if not (is_stattrak and is_glove)
        ]
        if not usable:
            raise ValueError(
                f"Gold-Pool von {collection!r} ist nach dem StatTrak-Filter leer"
            )
        per_item = share / len(usable)
        for item in usable:
            probabilities[item] = probabilities.get(item, Fraction(0)) + per_item
    return probabilities
