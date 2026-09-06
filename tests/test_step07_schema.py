"""Schritt 7 - Gate-Test statische Daten (PLAN.md 1.1, dazu 2.1 A1/A2, 2.4, Protokoll #10).

Gate laut docs/TASKS.md Zeile 14: "Import schlaegt bei fehlender Float-Range fehl
(Fixture `skins_snapshot.json` liegt vor)".

Plan-Wortlaut, der hier geprueft wird
=====================================

1.1 "Statische Daten (versioniert, mit Quellen-Hash)":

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

    Quellen: ByMykel/CSGO-API; Gegenprobe CSFloat-Schema-Endpoint.
    Gate: Float-Ranges von 20 zufaelligen Skins gegen aufgeloeste Listings geprueft;
    Gold-Pools von 5 Kisten gegen In-Game-Kisteninhalt geprueft.

2.1 A1: "Gleichverteilung im Gold-Pool ueber alle `(model, finish)`, keine Zwischenstufe."
2.1 A2: "5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab." Fuer dieses Modul
zaehlt daher nur, ob `gold_pool` leer ist oder nicht.
2.4: "kein `phase_variant != none` in Inputs oder Outcome-Pool" - das Filtern ist Sache von
`rules`/`search`; das Schema traegt nur das Flag.
Aenderungsprotokoll #10: "'Skin in mehreren Kisten' praezisiert: ein Skin hat genau eine
Collection."

Datenquelle
===========

`tests/fixtures/skins_snapshot.json`, Snapshot von ByMykel/CSGO-API (`skins.json`),
2126 Eintraege, sha256 `7aeb9582c5f3308be78c78d2fd3681e3c469c67c0aeeeb7a9e54adb5c3be32d7`.
Kein Netzwerk (CLAUDE.md); `tests/conftest.py` sperrt Sockets autouse, `load()` liest nur die
uebergebene Datei. Die Gegenprobe gegen den CSFloat-Schema-Endpoint und das Plan-Gate
("20 zufaellige Skins gegen aufgeloeste Listings", "Gold-Pools von 5 Kisten in-game") sind
Nutzeraufgaben und hier ausdruecklich NICHT abgedeckt - sie brauchen Netzwerk bzw. das Spiel.

Struktur eines Quelleintrags (nur die hier benutzten Felder):

    id, name, weapon{name}, category{name}, pattern{name}|null,
    min_float|null, max_float|null, rarity{name}, stattrak, souvenir,
    phase (nur bei Doppler-Varianten), collections[{id,name}] (0 oder 1),
    crates[{id,name}] (0..18)

Festlegungen des Teamleiters (verbindlich fuer diesen Schritt)
==============================================================

1. Gold-Items sind keine Skins. Eintraege mit `category.name in {Knives, Gloves}` werden zu
   Gold-Pool-Finishes `(model=weapon.name, finish=pattern.name oder "Vanilla" bei
   `pattern: null`, is_glove=category == Gloves)`, dedupliziert je `(model, finish,
   is_glove)`; die Doppler-Phasen fallen damit auf ein Finish zusammen (A1: Gleichverteilung
   ueber `(model, finish)`). Ihre Float-Range ist optional. Die Zuordnung zu Collections
   laeuft ueber die Kisten: ein Finish gehoert in den `gold_pool` jeder Collection, deren
   Skins mindestens eine gemeinsame Kiste (`crates[].id`) mit dem Finish haben.
2. Waffen-Skin ohne Float-Range -> `SchemaError` (das Gate). Ebenso ohne `id`, `name`,
   `weapon`, `rarity`.
3. Waffen-Skin ohne Collection oder mit Rarity ausserhalb `rarity_order` (Extraordinary,
   Contraband) -> kein Fehler, sondern `Schema.excluded[skin_id] = Grund`: er kann nie
   Kandidat sein. Mehr als eine Collection -> `SchemaError` (1.1: genau eine).
4. `phase_variant`: `phase in {Ruby, Sapphire, Black Pearl, Emerald}` -> `gem`; sonst
   `pattern.name == "Gamma Doppler"` -> `gamma_doppler`; `pattern.name == "Doppler"` ->
   `doppler`; sonst `phase_variant_none` aus params.yaml. Skins mit `phase_variant != none`
   bleiben im Schema (Flag); der Ausschluss aus dem Scan ist Sache von `rules`/`search`.
5. Rarity-Mapping Quellstring -> params-ID als Domaenentabelle im Modul
   (`RARITY_BY_SOURCE_NAME`); die Ziel-IDs muessen in `rarity_order` liegen.
6. `Collection.kind`: `case` genau dann, wenn `gold_pool` nicht leer ist, sonst `other`.
   Nicht "referenziert eine Kiste": Map-Collections referenzieren Souvenir-Pakete, die in
   der Quelle ebenfalls `crates` sind, haben aber keinen Gold-Pool - die Dust-2-Collection
   ist deshalb `other` (`test_step07_dust2_map_collection_has_no_gold_pool`). `map` bleibt
   aus der Quelle nicht ableitbar; fuer A2 zaehlt ohnehin nur, ob `gold_pool` leer ist, und
   `kind == case` ist damit genau die Aussage "5er-Pfad moeglich".
7. Floats bleiben Originaltext: JSON mit `parse_float=str` laden, ganzzahlige Werte (`0`) als
   `str(int)`. Kein `float` im Schema (CLAUDE.md).
8. Quellen-Hash: `Schema.source_sha256` = SHA-256 der Datei-Bytes, dazu `source_path` und
   `skin_count` (Anzahl Eintraege der Quelle, nicht Anzahl Skins).
9. Kein Netzwerk, keine CSFloat-Gegenprobe in diesem Schritt.

Festlegungen des Workers (Begruendung im jeweiligen Test; Widerspruch bitte vor der
Implementierung)
===============================================================================

W1. Vanilla-Messer bleiben im Gold-Pool (Entscheidung des Teamleiters). Sie sind reale
    Kisten-Outcomes - die Quelle listet sie bei den Kisten -, und A1 verlangt
    Gleichverteilung ueber ALLE `(model, finish)`. Sie auszuschliessen hiesse, die
    Wahrscheinlichkeit der uebrigen Outcomes optimistisch zu erhoehen, und das verbietet
    CLAUDE.md ("pessimistisch bei Unsicherheit"). Ihre Float-Range bleibt `None`
    (`float_unknown`, es wird nichts geschaetzt), ihr Erloes wird spaeter pessimistisch 0,
    bis im Plan ein Preisweg ohne Wear steht. Zahlen: die Arms-Deal-Collection hat damit
    65 Finishes (5 Modelle x 12 Finishes + 5 Vanilla), die Chroma-Collection 30 (5 x 6),
    weil dort kein Vanilla-Eintrag haengt; 26 Collections enthalten Vanilla-Finishes.
    Den In-Game-Inhalt belegt endgueltig erst das Plan-Gate ("Gold-Pools von 5 Kisten
    in-game").
W2. `Schema.gold_finishes: Mapping[GoldItem, GoldFinish]` ist eine Ergaenzung zur
    vorgeschlagenen API: sie traegt Float-Range, Quelleintraege und `phase_variant` je
    Finish, die im `gold_pool` einer Collection sonst nicht haengen, und macht die
    Vollstaendigkeitsrechnung (`test_step07_every_source_entry_is_accounted_for`)
    formulierbar.
W3. `GoldFinish.phase_variant` folgt dem Finish-Namen, nicht den Phasen der Quelleintraege:
    "Doppler" -> `doppler`, "Gamma Doppler" -> `gamma_doppler`, sonst `none`. Ein
    zusammengefasstes Finish hat sonst keinen eindeutigen Wert (Karambit Doppler hat
    7 Quelleintraege: Phase 1-4, Ruby, Sapphire, Black Pearl). `gem` kommt bei Finishes
    damit nicht vor.
W4. Reihenfolge in `M4A4 | Howl`: der Eintrag verletzt beide Ausschlussgruende gleichzeitig
    (keine Collection UND Contraband). Geprueft wird zuerst die Collection (1.1 nennt sie
    als Strukturmerkmal), der Grund ist deshalb `REASON_NO_COLLECTION`. Der
    Contraband-Grund wird am Mini-Snapshot geprueft.
W5. Nicht-`bool` in `stattrak`/`souvenir` -> `SchemaError` (wie `probability._glove_flag`:
    kein Interpretieren von Stammdaten). Fehlendes Feld -> `False`, das ist der
    konservative Fall (kein StatTrak-/Souvenir-Pool).
W6. Unbekannte `collection_id` bzw. Rarity ausserhalb `rarity_order` -> `SchemaError` in
    `skins_in`/`outcome_count`. Ein Tippfehler darf nicht als leeres Ergebnis durchgehen.
    Eine bekannte, aber unbesetzte Rarity-Stufe liefert `()` bzw. `0`.
W7. Doppelte `id` in der Quelle -> `SchemaError` (das Schema ist ein Index nach `skin_id`).

API, die dieser Test voraussetzt
================================

    schema.load(path: str | Path) -> Schema
    schema.SchemaError(ValueError)
    schema.RARITY_BY_SOURCE_NAME: Mapping[str, str]
    schema.PHASE_DOPPLER / PHASE_GAMMA_DOPPLER / PHASE_GEM: str
    schema.REASON_NO_COLLECTION / REASON_RARITY_NOT_TRADEABLE: str
    schema.KIND_CASE / KIND_OTHER: str
    Skin(skin_id, name, weapon, collection, rarity, min_float: str, max_float: str,
         has_stattrak: bool, has_souvenir: bool, phase_variant: str)
    GoldFinish(model, finish, is_glove, min_float: str | None, max_float: str | None,
               phase_variant: str, source_ids: tuple[str, ...]) mit .item -> GoldItem
    Collection(collection_id, name, kind, rarities, gold_pool, skin_ids) mit
        outcomes_by_rarity() -> dict[str, tuple[str, ...]], outcome_count(rarity) -> int,
        gold_items() -> tuple[GoldItem, ...], to_collection_info() -> rules.CollectionInfo
    Schema(skins, collections, gold_finishes, excluded, source_path, source_sha256,
           skin_count) mit skins_in(collection_id, rarity) -> tuple[Skin, ...]
    schema.to_search_skins(schema) -> dict[str, search.Skin]

Sollwerte aus der Fixture (ausgezaehlt, nicht geraten; siehe die jeweiligen Tests)
=================================================================================

    2126 Quelleintraege = 1455 Skins + 1 excluded (M4A4 | Howl) + 670 Gold-Quelleintraege
    522 Gold-Finishes, davon 20 ohne Float-Range (Vanilla) und 94 mit `is_glove = True`
    94 Collections: 43 `case`, 51 `other` - `kind` ist `case` genau dann, wenn der
        `gold_pool` nicht leer ist, also fuer dieselben 43 Collections
    522 Finishes stehen in mindestens einem `gold_pool` (alle), davon 20 Vanilla in
        26 Collections
    Harlequin (`collection-set-timed-drops-exuberant`): consumer 7, industrial 5, milspec 4,
        restricted 2, classified 1, covert 0 - ausgezaehlt in
        `test_step07_harlequin_outcome_count_per_rarity` (der Vorschlag "industrial == 4"
        stimmt nicht: MP5-SD Picnic, MP7 Coral Paisley, SSG 08 Calligrafaux, Tec-9 Banana
        Leaf, XM1014 XoooM sind 5)
    AK-47 | Safari Mesh ist `industrial` (nicht `consumer`), `min_float` "0.06",
        `max_float` "0.8", `has_souvenir` True
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import FrozenInstanceError
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import params, probability, rules, schema, search

FIXTURE = Path(__file__).parent / "fixtures" / "skins_snapshot.json"

FIXTURE_SHA256 = "7aeb9582c5f3308be78c78d2fd3681e3c469c67c0aeeeb7a9e54adb5c3be32d7"
FIXTURE_ENTRIES = 2126

# Ids aus der Fixture (per Namen nachgeschlagen, siehe Docstring).
DUST2 = "collection-set-dust-2"
HARLEQUIN = "collection-set-timed-drops-exuberant"
ACHROMA = "collection-set-timed-drops-achroma"
CHROMA = "collection-set-community-6"
ARMS_DEAL = "collection-set-weapons-i"
GLOVE_CASE = "collection-set-community-15"
TRAIN_2021 = "collection-set-train-2021"

AK_SAFARI_MESH = "skin-430436880a99"
FAMAS_BYPRODUCT = "skin-f9f850e1e389"
DUALS_SILVER_POUR = "skin-6e77ad6f522c"
MP7_CORAL_PAISLEY = "skin-33edc6632c92"
M4A4_HOWL = "skin-8aacf99e7f2f"
GLOCK_GAMMA_DOPPLER_EMERALD = "skin-a841a452bb30"
GLOCK_GAMMA_DOPPLER_PHASES = (
    "skin-45d3638f698c",
    "skin-2479da1a5f04",
    "skin-0fc89d8cca2d",
    "skin-b1ff8720cf58",
)


# --------------------------------------------------------------------------------------
# Mini-Snapshots: ByMykel-Format, von Hand gebaut, in tmp_path geschrieben.
# --------------------------------------------------------------------------------------

def _entry(
    skin_id,
    *,
    name="AK-47 | Testfarbe",
    weapon="AK-47",
    category="Rifles",
    pattern="Testfarbe",
    min_float=0.06,
    max_float=0.8,
    rarity="Consumer Grade",
    stattrak=False,
    souvenir=False,
    phase=None,
    collections=(("collection-set-test", "The Test Collection"),),
    crates=(),
    drop=(),
):
    """Ein Quelleintrag im ByMykel-Format; `drop` entfernt Felder ganz."""
    entry = {
        "id": skin_id,
        "name": name,
        "weapon": {"id": "weapon_test", "weapon_id": 7, "name": weapon},
        "category": {"id": "cat_test", "name": category},
        "pattern": None if pattern is None else {"id": "pat_test", "name": pattern},
        "min_float": min_float,
        "max_float": max_float,
        "rarity": {"id": "rarity_test", "name": rarity},
        "stattrak": stattrak,
        "souvenir": souvenir,
        "collections": [{"id": cid, "name": cname} for cid, cname in collections],
        "crates": [{"id": kid, "name": kname} for kid, kname in crates],
    }
    if phase is not None:
        entry["phase"] = phase
    for field in drop:
        del entry[field]
    return entry


def _write(tmp_path, entries, filename="mini.json"):
    path = tmp_path / filename
    path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    return path


def _write_raw(tmp_path, text, filename="raw.json"):
    path = tmp_path / filename
    path.write_text(text, encoding="utf-8")
    return path


def _one_good_skin():
    return [_entry("skin-ok")]


@pytest.fixture(scope="module")
def snap():
    """Die reale Fixture wird einmal je Modul geladen (Laufzeit, nicht Logik)."""
    return schema.load(FIXTURE)


# --------------------------------------------------------------------------------------
# GATE (docs/TASKS.md Zeile 14): fehlende Float-Range eines Waffen-Skins ist ein Fehler.
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_float": None},
        {"max_float": None},
        {"min_float": None, "max_float": None},
        {"drop": ("min_float",)},
        {"drop": ("max_float",)},
    ],
    ids=["min_null", "max_null", "both_null", "min_missing", "max_missing"],
)
def test_step07_gate_weapon_skin_without_float_range_raises(tmp_path, kwargs):
    """GATE: Waffen-Skin ohne `min_float`/`max_float` -> SchemaError, Meldung nennt die Id."""
    path = _write(tmp_path, [_entry("skin-broken", **kwargs)])
    with pytest.raises(schema.SchemaError) as excinfo:
        schema.load(path)
    assert "skin-broken" in str(excinfo.value)


def test_step07_gate_same_snapshot_with_float_range_loads(tmp_path):
    """Gegenprobe zum Gate: derselbe Mini-Snapshot mit Range laedt und liefert den Skin."""
    path = _write(tmp_path, [_entry("skin-broken")])
    sch = schema.load(path)
    assert set(sch.skins) == {"skin-broken"}
    assert sch.skins["skin-broken"].min_float == "0.06"
    assert sch.skins["skin-broken"].max_float == "0.8"
    assert sch.excluded == {}


@pytest.mark.parametrize("field", ["id", "name", "weapon", "rarity"])
def test_step07_missing_mandatory_field_raises(tmp_path, field):
    """Weitere Pflichtfelder aus 1.1: fehlt eines, wird nicht geraten, sondern abgebrochen."""
    path = _write(tmp_path, [_entry("skin-x", drop=(field,))])
    with pytest.raises(schema.SchemaError):
        schema.load(path)


def test_step07_duplicate_skin_id_raises(tmp_path):
    """W7: `skin_id` ist der Schluessel des Schemas, Dubletten sind ein Datenfehler."""
    path = _write(tmp_path, [_entry("skin-dup"), _entry("skin-dup", name="AK-47 | Zwei")])
    with pytest.raises(schema.SchemaError) as excinfo:
        schema.load(path)
    assert "skin-dup" in str(excinfo.value)


def test_step07_top_level_must_be_a_list(tmp_path):
    """Ein Objekt statt einer Liste ist nicht der ByMykel-Snapshot -> Fehler statt Raten."""
    path = _write_raw(tmp_path, '{"skins": []}')
    with pytest.raises(schema.SchemaError):
        schema.load(path)


# --------------------------------------------------------------------------------------
# 1.1: genau eine Collection; Ausschluss statt Fehler, wenn ein Skin nie Kandidat sein kann.
# --------------------------------------------------------------------------------------

def test_step07_two_collections_raise(tmp_path):
    """1.1 / Protokoll #10: "genau eine Collection" - zwei sind ein Datenfehler."""
    path = _write(
        tmp_path,
        [_entry("skin-two", collections=(("col-a", "A"), ("col-b", "B")))],
    )
    with pytest.raises(schema.SchemaError) as excinfo:
        schema.load(path)
    assert "skin-two" in str(excinfo.value)


def test_step07_skin_without_collection_is_excluded(tmp_path):
    """Ohne Collection kein Contract-Kontext -> `excluded`, nicht `skins`, kein Abbruch."""
    path = _write(tmp_path, [_entry("skin-nocol", collections=()), _entry("skin-ok")])
    sch = schema.load(path)
    assert sch.excluded == {"skin-nocol": schema.REASON_NO_COLLECTION}
    assert set(sch.skins) == {"skin-ok"}


def test_step07_rarity_outside_rarity_order_is_excluded(tmp_path):
    """Contraband/Extraordinary stehen nicht in `rarity_order` -> nie Input, nie Outcome."""
    path = _write(tmp_path, [_entry("skin-howl", rarity="Contraband"), _entry("skin-ok")])
    sch = schema.load(path)
    assert sch.excluded == {"skin-howl": schema.REASON_RARITY_NOT_TRADEABLE}
    assert "skin-howl" not in sch.skins


def test_step07_rarity_mapping_targets_are_in_rarity_order(tmp_path):
    """Festlegung 5: die Domaenentabelle bildet genau auf `rarity_order` ab (keine Zahlen)."""
    order = list(params.load()["rarity_order"])
    assert set(schema.RARITY_BY_SOURCE_NAME.values()) == set(order)
    assert len(schema.RARITY_BY_SOURCE_NAME) == len(order)
    entries = [
        _entry(f"skin-{target}", rarity=source)
        for source, target in schema.RARITY_BY_SOURCE_NAME.items()
    ]
    sch = schema.load(_write(tmp_path, entries))
    assert {s.rarity for s in sch.skins.values()} == set(order)


# --------------------------------------------------------------------------------------
# 1.1: phase_variant.
# --------------------------------------------------------------------------------------

def test_step07_phase_variant_values_are_the_four_of_plan_1_1(tmp_path):
    """1.1: `phase_variant in {none, doppler, gamma_doppler, gem}`; `none` aus params.yaml."""
    none = params.load()["phase_variant_none"]
    assert {none, schema.PHASE_DOPPLER, schema.PHASE_GAMMA_DOPPLER, schema.PHASE_GEM} == {
        "none",
        "doppler",
        "gamma_doppler",
        "gem",
    }
    entries = [
        _entry("skin-plain"),
        _entry("skin-doppler", pattern="Doppler", phase="Phase 2"),
        _entry("skin-gamma", pattern="Gamma Doppler", phase="Phase 1"),
        _entry("skin-ruby", pattern="Doppler", phase="Ruby"),
        _entry("skin-emerald", pattern="Gamma Doppler", phase="Emerald"),
    ]
    sch = schema.load(_write(tmp_path, entries))
    assert sch.skins["skin-plain"].phase_variant == none
    assert sch.skins["skin-doppler"].phase_variant == schema.PHASE_DOPPLER
    assert sch.skins["skin-gamma"].phase_variant == schema.PHASE_GAMMA_DOPPLER
    assert sch.skins["skin-ruby"].phase_variant == schema.PHASE_GEM
    assert sch.skins["skin-emerald"].phase_variant == schema.PHASE_GEM


# --------------------------------------------------------------------------------------
# 1.1: Gold-Pool (Messer- und Handschuh-Finishes), Festlegung 1 und W1/W3.
# --------------------------------------------------------------------------------------

def _gold_mini():
    """Eine Kiste (`crate-1`) mit Waffen-Skins, Doppler-Messer, Vanilla-Messer, Handschuh."""
    crate = (("crate-1", "Test Case"),)
    return [
        _entry("skin-in", rarity="Classified", crates=crate),
        _entry("skin-out", rarity="Covert", crates=crate),
        _entry(
            "knife-doppler-p1", name="Bayonet | Doppler", weapon="Bayonet", category="Knives",
            pattern="Doppler", phase="Phase 1", rarity="Covert", min_float=0, max_float=0.08,
            collections=(), crates=crate,
        ),
        _entry(
            "knife-doppler-p2", name="Bayonet | Doppler", weapon="Bayonet", category="Knives",
            pattern="Doppler", phase="Phase 2", rarity="Covert", min_float=0, max_float=0.08,
            collections=(), crates=crate,
        ),
        _entry(
            "knife-doppler-ruby", name="Bayonet | Doppler", weapon="Bayonet",
            category="Knives", pattern="Doppler", phase="Ruby", rarity="Covert",
            min_float=0, max_float=0.08, collections=(), crates=crate,
        ),
        _entry(
            "knife-vanilla", name="Bayonet", weapon="Bayonet", category="Knives",
            pattern=None, rarity="Covert", min_float=None, max_float=None,
            collections=(), crates=crate,
        ),
        _entry(
            "glove-spruce", name="Hand Wraps | Spruce DDPAT", weapon="Hand Wraps",
            category="Gloves", pattern="Spruce DDPAT", rarity="Extraordinary",
            min_float=0.06, max_float=0.8, collections=(), crates=crate,
        ),
    ]


def test_step07_gold_entries_are_finishes_not_skins(tmp_path):
    """Festlegung 1: Messer/Handschuhe sind weder `skins` noch `excluded`, sondern Finishes."""
    sch = schema.load(_write(tmp_path, _gold_mini()))
    assert set(sch.skins) == {"skin-in", "skin-out"}
    assert sch.excluded == {}
    assert set(sch.gold_finishes) == {
        ("Bayonet", "Doppler", False),
        ("Bayonet", "Vanilla", False),
        ("Hand Wraps", "Spruce DDPAT", True),
    }


def test_step07_doppler_phases_collapse_into_one_finish(tmp_path):
    """A1: Gleichverteilung ueber `(model, finish)` - drei Quelleintraege, ein Finish (W3)."""
    sch = schema.load(_write(tmp_path, _gold_mini()))
    finish = sch.gold_finishes[("Bayonet", "Doppler", False)]
    assert finish.item == ("Bayonet", "Doppler", False)
    assert set(finish.source_ids) == {
        "knife-doppler-p1",
        "knife-doppler-p2",
        "knife-doppler-ruby",
    }
    assert finish.phase_variant == schema.PHASE_DOPPLER
    assert (finish.min_float, finish.max_float) == ("0", "0.08")


def test_step07_vanilla_knife_is_a_finish_without_float_range(tmp_path):
    """Vanilla: `pattern: null` -> Finish "Vanilla" ohne Range; kein Skin, kein Fehler (W1)."""
    sch = schema.load(_write(tmp_path, _gold_mini()))
    vanilla = sch.gold_finishes[("Bayonet", "Vanilla", False)]
    assert (vanilla.min_float, vanilla.max_float) == (None, None)
    assert vanilla.source_ids == ("knife-vanilla",)
    assert "knife-vanilla" not in sch.skins
    assert "knife-vanilla" not in sch.excluded


def test_step07_glove_finish_is_marked_is_glove(tmp_path):
    """`is_glove` steuert den StatTrak-Filter in 2.1 und kommt aus `category.name`."""
    sch = schema.load(_write(tmp_path, _gold_mini()))
    glove = sch.gold_finishes[("Hand Wraps", "Spruce DDPAT", True)]
    assert glove.is_glove is True
    assert sch.gold_finishes[("Bayonet", "Doppler", False)].is_glove is False


def test_step07_gold_pool_comes_from_the_shared_crate(tmp_path):
    """Festlegung 1: gemeinsame Kiste verbindet Finish und Collection - auch fuer Vanilla.

    W1: das Vanilla-Messer haengt an derselben `crate-1` und ist ein reales Outcome; die
    Zuordnungsregel kennt keine Ausnahme fuer fehlende Float-Ranges (A1).
    """
    sch = schema.load(_write(tmp_path, _gold_mini()))
    col = sch.collections["collection-set-test"]
    assert col.kind == schema.KIND_CASE
    assert col.gold_items() == (
        ("Bayonet", "Doppler", False),
        ("Bayonet", "Vanilla", False),
        ("Hand Wraps", "Spruce DDPAT", True),
    )
    assert all(isinstance(f, schema.GoldFinish) for f in col.gold_pool)


def test_step07_collection_without_crate_is_other_and_has_no_gold_pool(tmp_path):
    """Festlegung 6 / A2: keine Kiste -> `other`, leerer Pool; der 5er-Pfad lehnt spaeter ab."""
    entries = _gold_mini() + [
        _entry("skin-drop", collections=(("col-drops", "The Drops Collection"),))
    ]
    sch = schema.load(_write(tmp_path, entries))
    col = sch.collections["col-drops"]
    assert col.kind == schema.KIND_OTHER
    assert col.gold_pool == ()
    assert col.gold_items() == ()


def test_step07_finish_from_another_crate_stays_out_of_the_pool(tmp_path):
    """Gegenprobe: ohne gemeinsame Kiste keine Zuordnung - kein Finish "wandert" mit."""
    entries = _gold_mini() + [
        _entry(
            "knife-other", name="Karambit | Fade", weapon="Karambit", category="Knives",
            pattern="Fade", rarity="Covert", min_float=0, max_float=0.08,
            collections=(), crates=(("crate-2", "Other Case"),),
        )
    ]
    sch = schema.load(_write(tmp_path, entries))
    assert ("Karambit", "Fade", False) in sch.gold_finishes
    assert ("Karambit", "Fade", False) not in sch.collections["collection-set-test"].gold_items()


# --------------------------------------------------------------------------------------
# 1.1: Flags und Float-Text.
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("field", ["stattrak", "souvenir"])
def test_step07_non_bool_flag_raises(tmp_path, field):
    """W5: `"true"` ist kein `true` - Stammdaten werden nicht interpretiert."""
    entry = _entry("skin-flag")
    entry[field] = "true"
    with pytest.raises(schema.SchemaError):
        schema.load(_write(tmp_path, [entry]))


def test_step07_missing_flag_is_false(tmp_path):
    """W5: fehlendes Flag -> `False`, der konservative Fall (kein zusaetzlicher Pool)."""
    sch = schema.load(_write(tmp_path, [_entry("skin-noflag", drop=("souvenir",))]))
    skin = sch.skins["skin-noflag"]
    assert skin.has_souvenir is False
    assert skin.has_stattrak is False


def test_step07_float_text_is_kept_verbatim(tmp_path):
    """Festlegung 7 / CLAUDE.md: Originaltext, nie runden, nie kuerzen; `0` -> "0"."""
    raw = (
        '[{"id": "skin-text", "name": "AK-47 | Text", "weapon": {"name": "AK-47"},'
        ' "category": {"name": "Rifles"}, "pattern": {"name": "Text"},'
        ' "min_float": 0, "max_float": 0.0700,'
        ' "rarity": {"name": "Consumer Grade"}, "stattrak": false, "souvenir": false,'
        ' "collections": [{"id": "col-t", "name": "T"}], "crates": []}]'
    )
    sch = schema.load(_write_raw(tmp_path, raw))
    skin = sch.skins["skin-text"]
    assert skin.min_float == "0"
    assert skin.max_float == "0.0700"
    assert isinstance(skin.min_float, str) and isinstance(skin.max_float, str)


def test_step07_source_hash_and_path_describe_the_file(tmp_path):
    """Festlegung 8 / 1.1 "versioniert, mit Quellen-Hash"."""
    path = _write(tmp_path, _one_good_skin())
    sch = schema.load(path)
    assert sch.source_sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert Path(sch.source_path) == path
    assert sch.skin_count == 1


# --------------------------------------------------------------------------------------
# Reale Fixture: Zaehlwerte, Einzelwerte, Gold-Pools.
# --------------------------------------------------------------------------------------

def test_step07_snapshot_loads_with_expected_hash_and_counts(snap):
    """Der Snapshot laedt ohne Fehler; Hash und Eintragszahl pinnen die Datei fest."""
    assert snap.source_sha256 == FIXTURE_SHA256
    assert snap.skin_count == FIXTURE_ENTRIES
    assert len(snap.skins) == 1455
    assert len(snap.collections) == 94
    assert len(snap.gold_finishes) == 522


def test_step07_every_source_entry_is_accounted_for(snap):
    """Vollstaendigkeit: jeder Quelleintrag ist Skin, ausgeschlossen oder Gold-Quelle."""
    gold_sources = {sid for f in snap.gold_finishes.values() for sid in f.source_ids}
    assert len(gold_sources) == 670
    assert len(snap.skins) + len(snap.excluded) + len(gold_sources) == FIXTURE_ENTRIES
    assert set(snap.skins) & set(snap.excluded) == set()
    assert set(snap.skins) & gold_sources == set()


def test_step07_howl_is_the_only_excluded_entry(snap):
    """W4: M4A4 | Howl ist der einzige Nicht-Gold-Eintrag ohne Collection (und Contraband)."""
    assert snap.excluded == {M4A4_HOWL: schema.REASON_NO_COLLECTION}


def test_step07_ak47_safari_mesh(snap):
    """2.2-Referenzskin: Collection, Rarity und Float-Range im Originaltext der Quelle."""
    skin = snap.skins[AK_SAFARI_MESH]
    assert skin.name == "AK-47 | Safari Mesh"
    assert skin.weapon == "AK-47"
    assert skin.collection == DUST2
    assert skin.rarity == "industrial"
    assert skin.min_float == "0.06"
    assert skin.max_float == "0.8"
    assert skin.has_stattrak is False
    assert skin.has_souvenir is True
    assert skin.phase_variant == params.load()["phase_variant_none"]


def test_step07_float_texts_are_not_normalised(snap):
    """CLAUDE.md: "0.55" und "0.678431" exakt so, wie sie in der Quelle stehen; `0` -> "0"."""
    assert snap.skins[FAMAS_BYPRODUCT].max_float == "0.55"
    assert snap.skins[FAMAS_BYPRODUCT].min_float == "0"
    assert snap.skins[DUALS_SILVER_POUR].max_float == "0.678431"
    assert snap.skins[DUALS_SILVER_POUR].collection == ACHROMA


def test_step07_mp7_coral_paisley_is_industrial(snap):
    """Rarity-Mapping am Einzelfall: "Industrial Grade" -> `industrial`."""
    assert snap.skins[MP7_CORAL_PAISLEY].rarity == "industrial"
    assert snap.skins[MP7_CORAL_PAISLEY].collection == HARLEQUIN


def test_step07_harlequin_outcome_count_per_rarity(snap):
    """1.1 "Anzahl Outcomes je Rarity-Stufe (abgeleitet)", aus der Fixture ausgezaehlt.

    industrial sind 5: MP5-SD | Picnic, MP7 | Coral Paisley, SSG 08 | Calligrafaux,
    Tec-9 | Banana Leaf, XM1014 | XoooM.
    """
    col = snap.collections[HARLEQUIN]
    counts = {r: len(ids) for r, ids in col.outcomes_by_rarity().items()}
    assert counts == {
        "consumer": 7,
        "industrial": 5,
        "milspec": 4,
        "restricted": 2,
        "classified": 1,
    }
    assert col.outcome_count("industrial") == 5
    assert col.outcome_count("covert") == 0
    assert col.rarities == ("consumer", "industrial", "milspec", "restricted", "classified")
    assert col.kind == schema.KIND_OTHER
    assert col.gold_pool == ()
    names = {snap.skins[i].name for i in col.outcomes_by_rarity()["industrial"]}
    assert "MP7 | Coral Paisley" in names and "XM1014 | XoooM" in names


def test_step07_skins_in_returns_the_outcomes_of_one_rarity(snap):
    """`skins_in` ist der Zugriff, den 3.3 braucht (Outcomes der naechsten Stufe in c)."""
    skins = snap.skins_in(DUST2, "industrial")
    expected = set(snap.collections[DUST2].outcomes_by_rarity()["industrial"])
    assert {s.skin_id for s in skins} == expected
    assert AK_SAFARI_MESH in expected
    assert all(isinstance(s, schema.Skin) for s in skins)
    assert snap.skins_in(DUST2, "covert") == ()


@pytest.mark.parametrize(
    "collection_id, rarity",
    [("collection-does-not-exist", "covert"), (DUST2, "gold")],
    ids=["unknown_collection", "unknown_rarity"],
)
def test_step07_unknown_lookup_raises(snap, collection_id, rarity):
    """W6: ein Tippfehler darf nicht als leeres Ergebnis durchgehen."""
    with pytest.raises(schema.SchemaError):
        snap.skins_in(collection_id, rarity)


def test_step07_dust2_map_collection_has_no_gold_pool(snap):
    """A2/1.1: Map-Collections haben keinen Gold-Pool; ihre "Kisten" sind Souvenir-Pakete.

    Festlegung 6: `kind` ist deshalb `other` - `case` heisst "hat einen Gold-Pool", nicht
    "referenziert eine Kiste". `map` ist aus der Quelle nicht ableitbar.
    """
    col = snap.collections[DUST2]
    assert col.gold_pool == ()
    assert col.gold_items() == ()
    assert col.kind == schema.KIND_OTHER
    assert col.rarities == ("consumer", "industrial", "milspec", "restricted", "classified")


def test_step07_chroma_gold_pool_is_five_models_times_six_finishes(snap):
    """Gold-Pool einer Kiste (1.1): 5 Messer x 6 Finishes, jedes Finish genau einmal."""
    col = snap.collections[CHROMA]
    items = col.gold_items()
    assert col.kind == schema.KIND_CASE
    assert len(items) == 30
    assert items.count(("Karambit", "Doppler", False)) == 1
    assert len(set(items)) == len(items)
    assert {m for m, _f, _g in items} == {
        "Bayonet",
        "Flip Knife",
        "Gut Knife",
        "Karambit",
        "M9 Bayonet",
    }
    assert not any(is_glove for _m, _f, is_glove in items)


def test_step07_karambit_doppler_has_seven_source_entries(snap):
    """A1/W3: Phase 1-4, Ruby, Sapphire, Black Pearl sind ein Finish mit 7 Quelleintraegen."""
    finish = snap.gold_finishes[("Karambit", "Doppler", False)]
    assert len(finish.source_ids) == 7
    assert len(set(finish.source_ids)) == 7
    assert finish.phase_variant == schema.PHASE_DOPPLER
    assert (finish.min_float, finish.max_float) == ("0", "0.08")


def test_step07_arms_deal_gold_pool_is_five_models_times_twelve(snap):
    """W1: 5 Modelle x 12 Finishes plus die 5 Vanilla-Messer derselben Kiste = 65."""
    items = snap.collections[ARMS_DEAL].gold_items()
    assert len(items) == 65
    assert len(set(items)) == len(items)
    assert sum(1 for _m, finish, _g in items if finish == "Vanilla") == 5
    assert ("Bayonet", "Vanilla", False) in items
    assert len({m for m, _f, _g in items}) == 5


def test_step07_vanilla_finishes_are_in_the_pools_of_their_crates(snap):
    """W1: genau 20 Finishes ohne Float-Range; sie stehen im Pool ihrer Kisten (A1)."""
    vanilla = [f for f in snap.gold_finishes.values() if f.min_float is None]
    assert len(vanilla) == 20
    assert all(f.max_float is None for f in vanilla)
    assert all(f.finish == "Vanilla" for f in vanilla)
    in_pools = {f.item for c in snap.collections.values() for f in c.gold_pool}
    assert {f.item for f in vanilla} <= in_pools
    assert len(in_pools) == 522
    with_vanilla = [
        c for c in snap.collections.values()
        if any(f.finish == "Vanilla" for f in c.gold_pool)
    ]
    assert len(with_vanilla) == 26


def test_step07_glove_case_pool_contains_only_gloves(snap):
    """2.1: bei StatTrak bleibt nur `is_glove = false` - Handschuhkisten muessen sauber sein."""
    items = snap.collections[GLOVE_CASE].gold_items()
    assert len(items) == 24
    assert all(is_glove for _m, _f, is_glove in items)
    gloves = [f for f in snap.gold_finishes.values() if f.is_glove]
    assert len(gloves) == 94


def test_step07_collection_kinds_and_pools_are_counted(snap):
    """Festlegung 6: `case` genau bei nicht leerem Gold-Pool - 43 `case`, 51 `other` (A2)."""
    kinds = [c.kind for c in snap.collections.values()]
    assert kinds.count(schema.KIND_CASE) == 43
    assert kinds.count(schema.KIND_OTHER) == 51
    assert set(kinds) == {schema.KIND_CASE, schema.KIND_OTHER}
    assert sum(1 for c in snap.collections.values() if c.gold_pool) == 43
    assert all(
        (c.kind == schema.KIND_CASE) == bool(c.gold_pool)
        for c in snap.collections.values()
    )


def test_step07_glock18_gamma_doppler_stays_in_the_schema_with_its_flag(snap):
    """1.1: `phase_variant != none` ist ein Flag am Skin; der Ausschluss ist Sache von 2.4.

    Die einzigen Waffen-Skins (keine Messer) mit Phase in der Fixture: 5 Glock-18 |
    Gamma Doppler in der 2021-Train-Collection, davon einer Emerald -> `gem`.
    """
    emerald = snap.skins[GLOCK_GAMMA_DOPPLER_EMERALD]
    assert emerald.phase_variant == schema.PHASE_GEM
    assert emerald.collection == TRAIN_2021
    assert emerald.rarity == "covert"
    for skin_id in GLOCK_GAMMA_DOPPLER_PHASES:
        assert snap.skins[skin_id].phase_variant == schema.PHASE_GAMMA_DOPPLER
    none = params.load()["phase_variant_none"]
    flagged = {s.skin_id for s in snap.skins.values() if s.phase_variant != none}
    assert flagged == set(GLOCK_GAMMA_DOPPLER_PHASES) | {GLOCK_GAMMA_DOPPLER_EMERALD}


def test_step07_every_skin_rarity_is_in_rarity_order(snap):
    """Festlegung 3/5: was im Schema steht, ist auf der Rarity-Leiter vergleichbar (2.4)."""
    order = set(params.load()["rarity_order"])
    assert {s.rarity for s in snap.skins.values()} <= order
    for col in snap.collections.values():
        assert set(col.rarities) <= order
        assert list(col.rarities) == sorted(
            col.rarities, key=list(params.load()["rarity_order"]).index
        )


# --------------------------------------------------------------------------------------
# Typen (CLAUDE.md) und Verdrahtung mit den Modulen der Schritte 4, 5 und 12.
# --------------------------------------------------------------------------------------

def test_step07_no_floats_and_frozen_dataclasses(snap):
    """CLAUDE.md: Floats als `str`, Flags als `bool`, Dataclasses unveraenderlich."""
    for skin in snap.skins.values():
        assert type(skin.min_float) is str and type(skin.max_float) is str
        assert type(skin.has_stattrak) is bool and type(skin.has_souvenir) is bool
        assert type(skin.skin_id) is str and type(skin.rarity) is str
    for finish in snap.gold_finishes.values():
        assert finish.min_float is None or type(finish.min_float) is str
        assert finish.max_float is None or type(finish.max_float) is str
        assert type(finish.is_glove) is bool
    skin = snap.skins[AK_SAFARI_MESH]
    with pytest.raises(FrozenInstanceError):
        skin.rarity = "covert"
    with pytest.raises(FrozenInstanceError):
        snap.collections[CHROMA].kind = schema.KIND_OTHER
    with pytest.raises(FrozenInstanceError):
        snap.gold_finishes[("Karambit", "Doppler", False)].finish = "Fade"


def test_step07_to_collection_info_feeds_rules_and_probability(snap):
    """Verdrahtung: `gold_pool` als `(model, finish, is_glove)` fuer 2.1 und 2.4 (A1)."""
    info = snap.collections[CHROMA].to_collection_info()
    assert isinstance(info, rules.CollectionInfo)
    assert info.collection_id == CHROMA
    assert info.gold_pool == snap.collections[CHROMA].gold_items()
    probabilities = probability.gold_probabilities(
        [CHROMA] * params.load()["n_inputs_gold"],
        {CHROMA: info.gold_pool},
        is_stattrak=False,
    )
    assert len(probabilities) == 30
    assert sum(probabilities.values()) == Fraction(1)
    assert probabilities[("Karambit", "Doppler", False)] == Fraction(1, 30)


def test_step07_to_search_skins_adapter(snap):
    """Adapter fuer Schritt 12: `search.Skin` je Skin, gleiche Ids, gleicher Float-Text."""
    universe = schema.to_search_skins(snap)
    assert set(universe) == set(snap.skins)
    ak = universe[AK_SAFARI_MESH]
    assert isinstance(ak, search.Skin)
    assert ak.collection == DUST2
    assert ak.rarity == "industrial"
    assert (ak.min_float, ak.max_float) == ("0.06", "0.8")
    assert ak.phase_variant == params.load()["phase_variant_none"]
