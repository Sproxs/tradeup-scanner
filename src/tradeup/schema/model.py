"""Schritt 7 — Datenmodell der statischen Daten. Spezifikation: docs/PLAN.md 1.1 (Wortlaut):

    Pro Skin (Pflichtfelder): `skin_id`, Name, Waffe, genau eine Collection, Rarity,
    `min_float`, `max_float`, `has_stattrak`, `has_souvenir`,
    `phase_variant in {none, doppler, gamma_doppler, gem}` -> wenn != none: aus dem Scan
    ausgeschlossen.

    Ein Skin gehoert im Schema genau einer Collection. Was in mehreren Kisten vorkommt, sind
    Messer- und Handschuh-Finishes im Gold-Pool; diese werden pro Kiste im `gold_pool`
    referenziert, nicht als Skin-Attribut.

    Pro Collection: Typ in {case, map, other}; besetzte Rarity-Stufen; `gold_pool` als Liste
    `(model, finish, is_glove)` (leer bei Map-Collections); Anzahl Outcomes je Rarity-Stufe
    (abgeleitet).

Hier stehen die Dataclasses und die Domaenentabellen; das Lesen der Quelle ist Sache von
`loader.py`. Alle Dataclasses sind `frozen` (CLAUDE.md: Stammdaten werden nicht veraendert),
Floats sind Originaltext der Quelle als `str` und werden hier nie gewandelt oder gerundet.
Die einzigen Zahlen dieses Moduls sind Tupel-Indizes; die Rarity-Leiter kommt aus
`params.yaml` (`rarity_order`), `none` aus `phase_variant_none`.

Festlegungen des Teamleiters, die dieses Modul traegt:

1. Gold-Items sind keine Skins, sondern Finishes `(model, finish, is_glove)`; die
   Doppler-Phasen fallen auf ein Finish zusammen (2.1 A1: Gleichverteilung ueber alle
   `(model, finish)`, keine Zwischenstufe).
6. `Collection.kind` ist `case` genau dann, wenn `gold_pool` nicht leer ist, sonst `other`
   (nicht: "referenziert eine Kiste" — Map-Collections referenzieren Souvenir-Pakete, die
   in der Quelle ebenfalls `crates` sind). `map` ist aus der Quelle nicht ableitbar; fuer
   A2 zaehlt ohnehin nur, ob `gold_pool` leer ist.

Vanilla-Messer (`pattern: null`) bleiben Finishes ohne Float-Range und stehen im
`gold_pool` ihrer Kisten: sie sind reale Kisten-Outcomes, und A1 verlangt Gleichverteilung
ueber ALLE `(model, finish)`. Sie auszuschliessen wuerde die Wahrscheinlichkeit der uebrigen
Outcomes optimistisch erhoehen. Ihre Range bleibt `None` (`float_unknown`, nichts wird
geschaetzt); ihr Erloes kommt nach PLAN.md 2.3 (v7.1) ohne Wear-Stufe aus dem einen
Marktpreis des Items — umgesetzt erst mit dem 5er-Pfad (TASKS.md Schritt 12b).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from tradeup import params, rules
from tradeup.probability import GoldItem


class SchemaError(ValueError):
    """Fehler in den statischen Daten. Es wird nichts geraten und nichts korrigiert."""


RARITY_BY_SOURCE_NAME: Mapping[str, str] = {
    "Consumer Grade": "consumer",
    "Industrial Grade": "industrial",
    "Mil-Spec Grade": "milspec",
    "Restricted": "restricted",
    "Classified": "classified",
    "Covert": "covert",
}
"""Domaenentabelle Quellstring (ByMykel) -> Rarity-Id aus `rarity_order` (Festlegung 5).

Was hier fehlt (Extraordinary, Contraband), ist auf der Leiter von PLAN.md 2.4 nicht
vergleichbar und kann nie Input oder Outcome sein.
"""

PHASE_DOPPLER = "doppler"
"""`phase_variant` fuer `pattern.name == "Doppler"` (PLAN.md 1.1)."""

PHASE_GAMMA_DOPPLER = "gamma_doppler"
"""`phase_variant` fuer `pattern.name == "Gamma Doppler"` (PLAN.md 1.1)."""

PHASE_GEM = "gem"
"""`phase_variant` fuer die Gem-Phasen (PLAN.md 1.1); siehe `GEM_PHASES`."""

GEM_PHASES: frozenset[str] = frozenset({"Ruby", "Sapphire", "Black Pearl", "Emerald"})
"""Quellwerte des Feldes `phase`, die auf `gem` abbilden (Domaenentabelle)."""

CATEGORY_KNIVES = "Knives"
"""Quellwert `category.name` der Messer — Gold-Eintrag, kein Skin (Festlegung 1)."""

CATEGORY_GLOVES = "Gloves"
"""Quellwert `category.name` der Handschuhe — Gold-Eintrag mit `is_glove = True`."""

GOLD_CATEGORIES: frozenset[str] = frozenset({CATEGORY_KNIVES, CATEGORY_GLOVES})
"""Kategorien, deren Eintraege zu Gold-Pool-Finishes werden statt zu Skins."""

FINISH_VANILLA = "Vanilla"
"""Finish-Name fuer `pattern: null` (Messer ohne Bemalung)."""

FINISH_DOPPLER = "Doppler"
"""Quellwert `pattern.name`, der auf `PHASE_DOPPLER` abbildet (Domaenentabelle)."""

FINISH_GAMMA_DOPPLER = "Gamma Doppler"
"""Quellwert `pattern.name`, der auf `PHASE_GAMMA_DOPPLER` abbildet (Domaenentabelle)."""

REASON_NO_COLLECTION = "no_collection"
"""Ausschlussgrund: kein Contract-Kontext, weil die Quelle keine Collection nennt (1.1)."""

REASON_RARITY_NOT_TRADEABLE = "rarity_not_tradeable"
"""Ausschlussgrund: Rarity ausserhalb `rarity_order` (Extraordinary, Contraband)."""

KIND_CASE = "case"
"""Collection-Typ mit nicht leerem `gold_pool` (PLAN.md 1.1 "Typ in {case, map, other}")."""

KIND_OTHER = "other"
"""Collection-Typ ohne `gold_pool`; A2: der 5er-Pfad lehnt solche Inputs ab."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren (wie `wear`)."""
    return params.load()


def _rarity_index(rarity: str) -> int:
    """Position auf der Rarity-Leiter. Nicht enthalten -> SchemaError (W6: nie raten)."""
    order = list(_params()["rarity_order"])
    if rarity not in order:
        raise SchemaError(f"Rarity steht nicht in rarity_order: {rarity!r}")
    return order.index(rarity)


@dataclass(frozen=True)
class Skin:
    """Ein Waffen-Skin nach PLAN.md 1.1; Float-Range als Originaltext der Quelle."""

    skin_id: str
    name: str
    weapon: str
    collection: str
    rarity: str
    min_float: str
    max_float: str
    has_stattrak: bool
    has_souvenir: bool
    phase_variant: str


@dataclass(frozen=True)
class GoldFinish:
    """Ein Messer-/Handschuh-Finish `(model, finish, is_glove)` des Gold-Pools (1.1).

    `min_float`/`max_float` sind `None`, wenn die Quelle fuer keinen der Quelleintraege eine
    Range nennt (Vanilla-Messer): `float_unknown`, es wird nichts geschaetzt. `source_ids`
    sind die zusammengefallenen Quelleintraege (z. B. die sieben Doppler-Phasen eines
    Karambit), sortiert.
    """

    model: str
    finish: str
    is_glove: bool
    min_float: str | None
    max_float: str | None
    phase_variant: str
    source_ids: tuple[str, ...]

    @property
    def item(self) -> GoldItem:
        """Der Gold-Pool-Eintrag `(model, finish, is_glove)` aus PLAN.md 1.1 / 2.1."""
        return (self.model, self.finish, self.is_glove)


@dataclass(frozen=True)
class Collection:
    """Eine Collection nach PLAN.md 1.1: Typ, besetzte Rarity-Stufen, `gold_pool`, Outcomes.

    `outcomes` traegt die Skin-Ids je besetzter Rarity-Stufe (aufsteigend nach
    `rarity_order`); `rarities` und `skin_ids` sind daraus abgeleitet und werden beim Bau
    mitgegeben, damit die Dataclass die Felder aus 1.1 unveraendert zeigt.
    """

    collection_id: str
    name: str
    kind: str
    rarities: tuple[str, ...]
    gold_pool: tuple[GoldFinish, ...]
    skin_ids: tuple[str, ...]
    outcomes: tuple[tuple[str, tuple[str, ...]], ...] = field(default=())

    def outcomes_by_rarity(self) -> dict[str, tuple[str, ...]]:
        """Skin-Ids je besetzter Rarity-Stufe (1.1 "Anzahl Outcomes je Rarity-Stufe")."""
        return dict(self.outcomes)

    def outcome_count(self, rarity: str) -> int:
        """Anzahl Outcomes einer Rarity-Stufe; besetzt oder nicht, aber bekannt (W6)."""
        _rarity_index(rarity)
        return len(self.outcomes_by_rarity().get(rarity, ()))

    def gold_items(self) -> tuple[GoldItem, ...]:
        """`gold_pool` als Liste `(model, finish, is_glove)` fuer 2.1 (PLAN.md 1.1)."""
        return tuple(finish.item for finish in self.gold_pool)

    def to_collection_info(self) -> rules.CollectionInfo:
        """Adapter zu `rules.CollectionInfo` (Schritt 5) bzw. `probability` (Schritt 4)."""
        return rules.CollectionInfo(collection_id=self.collection_id, gold_pool=self.gold_items())


@dataclass(frozen=True)
class Schema:
    """Die statischen Daten einer Quelldatei, versioniert ueber `source_sha256` (1.1).

    `skins` ist der Index nach `skin_id`, `collections` der Index nach `collection_id`,
    `gold_finishes` der Index nach `(model, finish, is_glove)`. `excluded` nennt je
    ausgeschlossenem Quelleintrag den Grund (`REASON_*`); `skin_count` ist die Anzahl der
    Quelleintraege, nicht die Anzahl der Skins.
    """

    skins: Mapping[str, Skin]
    collections: Mapping[str, Collection]
    gold_finishes: Mapping[GoldItem, GoldFinish]
    excluded: Mapping[str, str]
    source_path: str
    source_sha256: str
    skin_count: int

    def skins_in(self, collection_id: str, rarity: str) -> tuple[Skin, ...]:
        """Outcomes einer Rarity-Stufe in einer Collection (Zugriff fuer PLAN.md 3.3).

        Unbekannte Collection oder Rarity ausserhalb `rarity_order` -> SchemaError (W6):
        ein Tippfehler darf nicht als leeres Ergebnis durchgehen. Bekannte, aber unbesetzte
        Stufe -> `()`.
        """
        if collection_id not in self.collections:
            raise SchemaError(f"Unbekannte Collection: {collection_id!r}")
        _rarity_index(rarity)
        ids = self.collections[collection_id].outcomes_by_rarity().get(rarity, ())
        return tuple(self.skins[skin_id] for skin_id in ids)
