"""Schritt 7 — Laden der statischen Daten. Spezifikation: docs/PLAN.md 1.1.

Quelle: ByMykel/CSGO-API (`skins.json`), Snapshot als Datei; kein Netzwerk (CLAUDE.md,
`tests/conftest.py`). `load()` liest genau die uebergebene Datei und nichts sonst. Die
Gegenprobe gegen den CSFloat-Schema-Endpoint und das Plan-Gate ("20 zufaellige Skins gegen
aufgeloeste Listings", "Gold-Pools von 5 Kisten in-game") sind Nutzeraufgaben und hier
ausdruecklich nicht abgedeckt.

Benutzte Felder eines Quelleintrags:

    id, name, weapon{name}, category{name}, pattern{name}|null, min_float|null,
    max_float|null, rarity{name}, stattrak, souvenir, phase (nur bei Doppler-Varianten),
    collections[{id,name}] (0 oder 1), crates[{id,name}] (0..18)

Festlegungen (Teamleiter, verbindlich; Zaehlwerte in tests/test_step07_schema.py):

1. Gold-Items sind keine Skins. `category.name in {Knives, Gloves}` -> Finish
   `(model=weapon.name, finish=pattern.name oder "Vanilla", is_glove=category == Gloves)`,
   dedupliziert; die Doppler-Phasen fallen damit auf ein Finish zusammen (2.1 A1). Ihre
   Float-Range ist optional. Ein Finish liegt im `gold_pool` jeder Collection, deren Skins
   mindestens eine gemeinsame Kiste (`crates[].id`) mit dem Finish haben — auch die
   Vanilla-Messer, die reale Kisten-Outcomes sind und deren Ausschluss die
   Wahrscheinlichkeit der uebrigen Outcomes optimistisch erhoehen wuerde (A1).
2. Waffen-Skin ohne Float-Range -> `SchemaError` (das Gate aus docs/TASKS.md). Ebenso ohne
   `id`, `name`, `weapon`, `rarity` — und ohne `category`, denn ohne sie ist nicht
   entscheidbar, ob der Eintrag ein Gold-Eintrag ist (nie raten).
3. Waffen-Skin ohne Collection oder mit Rarity ausserhalb `rarity_order` -> kein Fehler,
   sondern `Schema.excluded[skin_id] = Grund`; er kann nie Kandidat sein. Mehr als eine
   Collection -> `SchemaError` (1.1: genau eine). Ausgeschlossene Eintraege zaehlen zu
   keiner Collection: sie sind weder Input noch Outcome, und ihre Kisten duerfen keinen
   Gold-Pool begruenden (pessimistisch).
4. `phase_variant`: `phase in GEM_PHASES` -> `gem`; sonst `pattern.name == "Gamma Doppler"`
   -> `gamma_doppler`; `pattern.name == "Doppler"` -> `doppler`; sonst `phase_variant_none`
   aus params.yaml. Das Flag bleibt am Skin; der Ausschluss aus dem Scan ist Sache von
   `rules`/`search` (2.4).
5. Rarity-Mapping ueber `RARITY_BY_SOURCE_NAME` (`model.py`), Ziele liegen in
   `rarity_order`.
6. `Collection.kind` ist `case` genau dann, wenn `gold_pool` nicht leer ist, sonst `other`;
   `map` ist aus der Quelle nicht ableitbar (Souvenir-Pakete sind dort ebenfalls `crates`).
7. Floats bleiben Originaltext: `json.loads(..., parse_float=str)`, ganzzahlige Werte (`0`)
   als `str(int)`. Kein `float` im Schema (CLAUDE.md).
8. Quellen-Hash: SHA-256 der Datei-Bytes, dazu `source_path` und `skin_count` (Anzahl
   Quelleintraege).

Weitere Entscheidungen, pessimistisch und ohne Raten (CLAUDE.md):

- Pruefreihenfolge je Waffen-Skin: Pflichtfelder -> Collection -> Rarity -> Float-Range.
  Der Contraband-Eintrag `M4A4 | Howl` hat keine Collection und faellt deshalb mit
  `REASON_NO_COLLECTION` heraus (1.1 nennt die Collection als Strukturmerkmal).
- Doppelte `id` in der Quelle -> `SchemaError` (das Schema ist ein Index nach `skin_id`).
- Fallen zwei Quelleintraege auf dasselbe Finish, nennen aber verschiedene Float-Ranges,
  -> `SchemaError`. Es wird weder die engere noch die erste genommen; im Snapshot kommt der
  Fall nicht vor. Ebenso ist eine halbe Range (nur `min_float` oder nur `max_float`) ein
  Fehler.
- `stattrak`/`souvenir`: fehlendes Feld -> `False` (konservativ: kein zusaetzlicher Pool),
  Nicht-`bool` -> `SchemaError` (wie `probability._glove_flag`: Stammdaten werden nicht
  interpretiert).
- Nennen zwei Skins derselben Collection verschiedene Namen, gilt der Name des ersten
  Eintrags; der Name ist Anzeige, kein Schluessel.

Die einzigen Zahlen im Modul sind Tupel-/Listenindizes und die Struktur-Bedingung "genau
eine Collection" aus 1.1.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tradeup import params, search
from tradeup.probability import GoldItem
from tradeup.schema.model import (
    CATEGORY_GLOVES,
    FINISH_DOPPLER,
    FINISH_GAMMA_DOPPLER,
    FINISH_VANILLA,
    GEM_PHASES,
    GOLD_CATEGORIES,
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

_ONE_COLLECTION = 1
"""PLAN.md 1.1: "genau eine Collection" — Strukturbedingung, keine Stellschraube."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren (wie `wear`)."""
    return params.load()


@dataclass
class _FinishAccumulator:
    """Sammelstelle je `(model, finish, is_glove)` waehrend des Lesens (nur intern)."""

    source_ids: list[str] = field(default_factory=list)
    crate_ids: set[str] = field(default_factory=set)
    float_range: tuple[str, str] | None = None


@dataclass
class _CollectionAccumulator:
    """Sammelstelle je Collection waehrend des Lesens (nur intern)."""

    name: str
    skin_ids: list[str] = field(default_factory=list)
    crate_ids: set[str] = field(default_factory=set)


def _mapping(value: Any, what: str, skin_id: str) -> Mapping[str, Any]:
    """Ein Objekt der Quelle. Fehlend oder falscher Typ -> SchemaError mit Skin-Id."""
    if not isinstance(value, Mapping):
        raise SchemaError(f"{what} fehlt oder ist kein Objekt bei Eintrag {skin_id!r}")
    return value


def _text(entry: Mapping[str, Any], key: str, what: str, skin_id: str) -> str:
    """Pflichtfeld als nicht leerer Text; alles andere ist ein Datenfehler."""
    value = entry.get(key)
    if not isinstance(value, str) or not value:
        raise SchemaError(f"{what} fehlt oder ist kein Text bei Eintrag {skin_id!r}")
    return value


def _nested_name(entry: Mapping[str, Any], key: str, skin_id: str) -> str:
    """`<key>.name` eines Quelleintrags (weapon, category, rarity)."""
    return _text(_mapping(entry.get(key), key, skin_id), "name", f"{key}.name", skin_id)


def _float_text(entry: Mapping[str, Any], key: str, skin_id: str) -> str | None:
    """Float-Feld als Originaltext (Festlegung 7); fehlend oder `null` -> `None`.

    `parse_float=str` liefert den Text der Quelle; ganzzahlige Werte kommen als `int` an und
    werden als `str(int)` uebernommen ("0"), nie gerundet und nie ergaenzt.
    """
    value = entry.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    raise SchemaError(f"{key} ist kein Float-Text bei Eintrag {skin_id!r}: {value!r}")


def _flag(entry: Mapping[str, Any], key: str, skin_id: str) -> bool:
    """`stattrak`/`souvenir`: fehlend -> False, Nicht-`bool` -> SchemaError (W5)."""
    if key not in entry:
        return False
    value = entry[key]
    if not isinstance(value, bool):
        raise SchemaError(f"{key} ist kein bool bei Eintrag {skin_id!r}: {value!r}")
    return value


def _pattern_name(entry: Mapping[str, Any], skin_id: str) -> str | None:
    """`pattern.name` oder `None` bei `pattern: null` (Vanilla-Messer)."""
    pattern = entry.get("pattern")
    if pattern is None:
        return None
    return _text(_mapping(pattern, "pattern", skin_id), "name", "pattern.name", skin_id)


def _ids(entry: Mapping[str, Any], key: str, skin_id: str) -> tuple[str, ...]:
    """Ids einer Liste von Objekten (`collections`, `crates`); fehlend -> leer."""
    values = entry.get(key)
    if values is None:
        return ()
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)):
        raise SchemaError(f"{key} ist keine Liste bei Eintrag {skin_id!r}")
    return tuple(
        _text(_mapping(value, key, skin_id), "id", f"{key}[].id", skin_id) for value in values
    )


def _collection_name(entry: Mapping[str, Any], skin_id: str) -> str:
    """Name der einen Collection eines Skins (Anzeige, kein Schluessel)."""
    collections = entry.get("collections") or []
    first = _mapping(collections[0], "collections[]", skin_id)
    return _text(first, "name", "collections[].name", skin_id)


def _phase_variant(entry: Mapping[str, Any], skin_id: str, phase_none: str) -> str:
    """Festlegung 4: `gem` vor `gamma_doppler` vor `doppler`, sonst `phase_variant_none`."""
    phase = entry.get("phase")
    if isinstance(phase, str) and phase in GEM_PHASES:
        return PHASE_GEM
    return _finish_phase_variant(_pattern_name(entry, skin_id), phase_none)


def _finish_phase_variant(pattern_name: str | None, phase_none: str) -> str:
    """W3: `phase_variant` eines Finishes folgt dem Finish-Namen, nicht den Quellphasen.

    Ein zusammengefasstes Finish (Karambit Doppler: sieben Quelleintraege) haette sonst
    keinen eindeutigen Wert; `gem` kommt bei Finishes daher nicht vor.
    """
    if pattern_name == FINISH_GAMMA_DOPPLER:
        return PHASE_GAMMA_DOPPLER
    if pattern_name == FINISH_DOPPLER:
        return PHASE_DOPPLER
    return phase_none


def _entry_float_range(entry: Mapping[str, Any], skin_id: str) -> tuple[str | None, str | None]:
    """Float-Range eines Eintrags als Originaltext; fehlend oder `null` -> `None`."""
    return _float_text(entry, "min_float", skin_id), _float_text(entry, "max_float", skin_id)


def _missing_float_fields(minimum: str | None, maximum: str | None) -> tuple[str, ...]:
    """Welche der beiden Float-Felder fehlen — fuer die Fehlermeldung mit Skin-Id."""
    return tuple(
        name
        for name, value in (("min_float", minimum), ("max_float", maximum))
        if value is None
    )


def _add_gold_entry(
    finishes: dict[GoldItem, _FinishAccumulator],
    entry: Mapping[str, Any],
    skin_id: str,
    model: str,
    category: str,
) -> None:
    """Festlegung 1: Quelleintrag zu seinem Finish `(model, finish, is_glove)` legen."""
    pattern_name = _pattern_name(entry, skin_id)
    item: GoldItem = (
        model,
        pattern_name if pattern_name is not None else FINISH_VANILLA,
        category == CATEGORY_GLOVES,
    )
    accumulator = finishes.setdefault(item, _FinishAccumulator())
    accumulator.source_ids.append(skin_id)
    accumulator.crate_ids.update(_ids(entry, "crates", skin_id))
    minimum, maximum = _entry_float_range(entry, skin_id)
    missing = _missing_float_fields(minimum, maximum)
    if len(missing) == len(("min_float", "max_float")):
        return
    if missing:
        raise SchemaError(f"{missing[0]} fehlt bei Gold-Eintrag {skin_id!r}")
    float_range = (minimum, maximum)
    if accumulator.float_range is None:
        accumulator.float_range = float_range
    elif accumulator.float_range != float_range:
        raise SchemaError(
            f"Finish {item!r} hat verschiedene Float-Ranges: "
            f"{accumulator.float_range!r} und {float_range!r} (Eintrag {skin_id!r})"
        )


def _skin_from_entry(
    entry: Mapping[str, Any],
    skin_id: str,
    name: str,
    weapon: str,
    rarity_source: str,
    phase_none: str,
) -> Skin | str:
    """Waffen-Skin bauen oder den Ausschlussgrund liefern (Festlegung 2/3).

    Reihenfolge: Collection -> Rarity -> Float-Range. Zwei Collections sind ein Datenfehler
    (1.1), keine Collection und eine nicht handelbare Rarity sind Ausschlussgruende.
    """
    collection_ids = _ids(entry, "collections", skin_id)
    if len(collection_ids) > _ONE_COLLECTION:
        raise SchemaError(
            f"Eintrag {skin_id!r} nennt {len(collection_ids)} Collections, erlaubt ist genau eine"
        )
    if not collection_ids:
        return REASON_NO_COLLECTION
    if rarity_source not in RARITY_BY_SOURCE_NAME:
        return REASON_RARITY_NOT_TRADEABLE
    minimum, maximum = _entry_float_range(entry, skin_id)
    missing = _missing_float_fields(minimum, maximum)
    if missing:
        raise SchemaError(
            f"{' und '.join(missing)} fehlt bei Waffen-Skin {skin_id!r}"
        )
    return Skin(
        skin_id=skin_id,
        name=name,
        weapon=weapon,
        collection=collection_ids[0],
        rarity=RARITY_BY_SOURCE_NAME[rarity_source],
        min_float=minimum,
        max_float=maximum,
        has_stattrak=_flag(entry, "stattrak", skin_id),
        has_souvenir=_flag(entry, "souvenir", skin_id),
        phase_variant=_phase_variant(entry, skin_id, phase_none),
    )


def _read_entries(path: Path) -> tuple[list[Any], str]:
    """Datei-Bytes -> (Eintraege, SHA-256). Top-Level muss eine Liste sein (kein Raten)."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    entries = json.loads(raw.decode("utf-8"), parse_float=str)
    if not isinstance(entries, list):
        raise SchemaError(f"{path}: Top-Level ist keine Liste von Skins, sondern {type(entries)}")
    return entries, digest


def _build_finishes(
    accumulators: Mapping[GoldItem, _FinishAccumulator], phase_none: str
) -> dict[GoldItem, GoldFinish]:
    """Gold-Finishes aus den Sammelstellen; `source_ids` sortiert, Range ggf. `None`."""
    finishes: dict[GoldItem, GoldFinish] = {}
    for item, accumulator in accumulators.items():
        model, finish, is_glove = item
        float_range = accumulator.float_range
        finishes[item] = GoldFinish(
            model=model,
            finish=finish,
            is_glove=is_glove,
            min_float=None if float_range is None else float_range[0],
            max_float=None if float_range is None else float_range[1],
            phase_variant=_finish_phase_variant(finish, phase_none),
            source_ids=tuple(sorted(accumulator.source_ids)),
        )
    return finishes


def _gold_pool(
    crate_ids: set[str],
    finishes: Mapping[GoldItem, GoldFinish],
    accumulators: Mapping[GoldItem, _FinishAccumulator],
) -> tuple[GoldFinish, ...]:
    """Festlegung 1: alle Finishes mit gemeinsamer Kiste, sortiert nach `(model, finish)`."""
    items = [item for item in finishes if accumulators[item].crate_ids & crate_ids]
    return tuple(finishes[item] for item in sorted(items))


def _build_collection(
    collection_id: str,
    accumulator: _CollectionAccumulator,
    skins: Mapping[str, Skin],
    finishes: Mapping[GoldItem, GoldFinish],
    finish_accumulators: Mapping[GoldItem, _FinishAccumulator],
    order: Sequence[str],
) -> Collection:
    """Eine Collection nach 1.1: besetzte Rarity-Stufen, Outcomes je Stufe, `gold_pool`."""
    by_rarity: dict[str, list[str]] = {}
    for skin_id in sorted(accumulator.skin_ids):
        by_rarity.setdefault(skins[skin_id].rarity, []).append(skin_id)
    outcomes = tuple(
        (rarity, tuple(by_rarity[rarity])) for rarity in order if rarity in by_rarity
    )
    pool = _gold_pool(accumulator.crate_ids, finishes, finish_accumulators)
    return Collection(
        collection_id=collection_id,
        name=accumulator.name,
        kind=KIND_CASE if pool else KIND_OTHER,
        rarities=tuple(rarity for rarity, _ids in outcomes),
        gold_pool=pool,
        skin_ids=tuple(sorted(accumulator.skin_ids)),
        outcomes=outcomes,
    )


def load(path: str | Path) -> Schema:
    """Statische Daten aus einem ByMykel-Snapshot lesen (PLAN.md 1.1).

    Liest ausschliesslich die uebergebene Datei (kein Netzwerk) und haelt ihren SHA-256 als
    Version fest. Jeder Quelleintrag wird genau einem von drei Ergebnissen zugeordnet:
    Skin, Ausschluss mit Grund oder Quelleintrag eines Gold-Finishes. Fehlerhafte
    Stammdaten sind ein `SchemaError`; es wird nichts geschaetzt und nichts korrigiert.
    """
    source = Path(path)
    entries, digest = _read_entries(source)
    phase_none = str(_params()["phase_variant_none"])
    order = list(_params()["rarity_order"])

    skins: dict[str, Skin] = {}
    excluded: dict[str, str] = {}
    finish_accumulators: dict[GoldItem, _FinishAccumulator] = {}
    collection_accumulators: dict[str, _CollectionAccumulator] = {}
    seen: set[str] = set()

    for index, entry in enumerate(entries):
        entry = _mapping(entry, "Eintrag", f"#{index}")
        skin_id = _text(entry, "id", "id", f"#{index}")
        if skin_id in seen:
            raise SchemaError(f"Doppelte id in der Quelle: {skin_id!r}")
        seen.add(skin_id)
        name = _text(entry, "name", "name", skin_id)
        weapon = _nested_name(entry, "weapon", skin_id)
        category = _nested_name(entry, "category", skin_id)
        rarity_source = _nested_name(entry, "rarity", skin_id)
        if category in GOLD_CATEGORIES:
            _add_gold_entry(finish_accumulators, entry, skin_id, weapon, category)
            continue
        result = _skin_from_entry(entry, skin_id, name, weapon, rarity_source, phase_none)
        if isinstance(result, str):
            excluded[skin_id] = result
            continue
        skins[skin_id] = result
        accumulator = collection_accumulators.setdefault(
            result.collection, _CollectionAccumulator(name=_collection_name(entry, skin_id))
        )
        accumulator.skin_ids.append(skin_id)
        accumulator.crate_ids.update(_ids(entry, "crates", skin_id))

    finishes = _build_finishes(finish_accumulators, phase_none)
    collections = {
        collection_id: _build_collection(
            collection_id, accumulator, skins, finishes, finish_accumulators, order
        )
        for collection_id, accumulator in collection_accumulators.items()
    }
    return Schema(
        skins=skins,
        collections=collections,
        gold_finishes=finishes,
        excluded=excluded,
        source_path=str(source),
        source_sha256=digest,
        skin_count=len(entries),
    )


def to_search_skins(schema: Schema) -> dict[str, search.Skin]:
    """Adapter zu `search.Skin` (Schritt 12): gleiche Ids, gleicher Float-Originaltext."""
    return {
        skin_id: search.Skin(
            skin_id=skin.skin_id,
            name=skin.name,
            collection=skin.collection,
            rarity=skin.rarity,
            min_float=skin.min_float,
            max_float=skin.max_float,
            phase_variant=skin.phase_variant,
        )
        for skin_id, skin in schema.skins.items()
    }


def to_search_gold_outcomes(schema: Schema) -> dict[GoldItem, search.GoldOutcome]:
    """Adapter zu `search.GoldOutcome` (Schritt 12b): jedes Gold-Finish aus 1.1.

    Schluessel ist der Pool-Eintrag `(model, finish, is_glove)` aus 2.1, also genau der
    Schluessel von `Schema.gold_finishes` und der Eintraege in `Collection.gold_pool`.
    `min_float`/`max_float` bleiben Originaltext bzw. `None`: ein Finish ohne Float-Range
    (Vanilla-Messer) behaelt sein `float_unknown` (2.3 in Version 7.1), es wird nichts
    geschaetzt und nichts gerundet (CLAUDE.md).
    """
    return {
        item: search.GoldOutcome(
            item=finish.item,
            min_float=finish.min_float,
            max_float=finish.max_float,
            phase_variant=finish.phase_variant,
        )
        for item, finish in schema.gold_finishes.items()
    }
