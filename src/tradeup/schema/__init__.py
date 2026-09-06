"""Schritt 7 — Statische Daten (PLAN.md 1.1, versioniert, mit Quellen-Hash).

Das Paket haelt die Stammdaten aus einem ByMykel-Snapshot: Skins mit genau einer Collection,
Collections mit besetzten Rarity-Stufen und `gold_pool`, sowie die Messer-/Handschuh-
Finishes `(model, finish, is_glove)`, die 2.1 fuer den 5er-Pfad braucht. Kein Netzwerk
(CLAUDE.md); `load()` liest genau die uebergebene Datei.

    model.py   Dataclasses, Domaenentabellen, Konstanten
    loader.py  `load()` und die Adapter `to_search_skins()` / `to_search_gold_outcomes()`

Oeffentliche API:

    load(path) -> Schema
    to_search_skins(schema) -> dict[str, search.Skin]
    to_search_gold_outcomes(schema) -> dict[GoldItem, search.GoldOutcome]
    SchemaError(ValueError)
    Skin, GoldFinish, Collection, Schema
    RARITY_BY_SOURCE_NAME
    PHASE_DOPPLER, PHASE_GAMMA_DOPPLER, PHASE_GEM
    REASON_NO_COLLECTION, REASON_RARITY_NOT_TRADEABLE
    KIND_CASE, KIND_OTHER

Die Festlegungen (Gold-Finishes statt Gold-Skins, Vanilla im Pool, `kind = case` genau bei
nicht leerem `gold_pool`, Pruefreihenfolge, Fehlerfaelle) stehen in den Modul-Docstrings von
`model.py` und `loader.py`; die Zaehlwerte der Fixture in `tests/test_step07_schema.py`.
"""
from tradeup.schema.loader import load, to_search_gold_outcomes, to_search_skins
from tradeup.schema.model import (
    KIND_CASE,
    KIND_OTHER,
    PHASE_DOPPLER,
    PHASE_GAMMA_DOPPLER,
    PHASE_GEM,
    RARITY_BY_SOURCE_NAME,
    REASON_NO_COLLECTION,
    REASON_RARITY_NOT_TRADEABLE,
    Collection,
    GoldFinish,
    Schema,
    SchemaError,
    Skin,
)

__all__ = [
    "KIND_CASE",
    "KIND_OTHER",
    "PHASE_DOPPLER",
    "PHASE_GAMMA_DOPPLER",
    "PHASE_GEM",
    "RARITY_BY_SOURCE_NAME",
    "REASON_NO_COLLECTION",
    "REASON_RARITY_NOT_TRADEABLE",
    "Collection",
    "GoldFinish",
    "Schema",
    "SchemaError",
    "Skin",
    "load",
    "to_search_gold_outcomes",
    "to_search_skins",
]
