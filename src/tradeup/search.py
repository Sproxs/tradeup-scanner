"""Schritt 12 - Kandidatensuche. Spezifikation: docs/PLAN.md 3.3, 3.5, 3.2, 3.1, 2.1-2.4,
0.1 und Nutzerfluss.

Plan-Wortlaut, der hier umgesetzt wird
======================================

3.3 "Kandidatensuche - Algorithmus":

    Eingabe: C_max, HR_min
    fuer jede Ziel-Wear w in [FN, MW]:
      fuer jedes Outcome o mit sell(o) > 0:
        avgNorm_max = (upper(w) - eps - min_o) / (max_o - min_o);  wenn <= 0: weiter
        fuer jede Collection c, die o enthaelt:
          C_lower = n x guenstigster Kaeuferpreis der Vorstufe in c   # Untergrenze von C_in
          # Vorfilter HitRate (Single-Collection, Gleichverteilung):
          #   Anteil der Outcomes o' in c mit sell(o') x (1 - L) > C_lower muss >= HR_min
          #   sein, sonst weiter. (Prueft gegen C_lower, nicht gegen C_max.)
          wenn C_lower > C_max: weiter
          fuer jeden Weg in [B1, B2, A]:
            Inputs = n guenstigste zulaessige Items (B1/B2: aufgeloest, norm <= avgNorm_max;
                     A: Float-Budget je Slot = avgNorm_max)
            wenn < n: weiter
            C_total berechnen; wenn > C_max: weiter
            Kandidat rechnen (2.1-2.3), Treffer-Test (0.1)

3.5 "Exklusive Zuordnung": "Ein Listing darf in der Anzeige nur einem Kandidaten zugeordnet
werden. Die Suche vergibt Listings in EV-Reihenfolge; ein Kandidat, dem dadurch ein Input
fehlt, wird mit dem naechstguenstigeren Listing neu gerechnet oder faellt heraus. Bei Weg A
(Buy Orders) gibt es keine Exklusivitaet, aber die Anzeige addiert den Durchsatzbedarf aller
angezeigten A-Kandidaten auf demselben Skin."

2.3 "Output-Wear und Preis je Outcome": `outFloat_o` je Outcome -> Wear -> `sell(o)` fuer
diese Wear. Nutzerfluss: "sortiert nach EV absteigend", je Kandidat die n konkreten Inputs,
Status "exakt"/"geplant", Outcome-Tabelle, `C_in`, `churn_cost`, `C_total`, EV, ROI,
HitRate, `T_beschaffung` und die Markierung geteilter Listings.

Umfang und Ausschluesse
=======================

Nur Single-Collection-Contracts mit `n_inputs_standard` Inputs, non-StatTrak, non-Souvenir
(3.3 Freigabe-Reihenfolge: "Single-Collection -> 9/1 -> 8/2"). NICHT Teil dieses Moduls:
9/1- und 8/2-Contracts, der 5er-Gold-Pfad (A1: bis zur Verifikation nur Paper-Trading),
StatTrak- und Souvenir-Inputs. Das Modul rechnet ausschliesslich auf einem in-memory
`Universe`, das der Aufrufer liefert: kein Netzwerk, kein DB-Zugriff (CLAUDE.md); die
Beschaffung der Daten ist Sache der Schritte 7/9/10.

Gerechnet wird ueber die bestehenden Module: Wear ueber `wear`, Float ueber `floatcalc`,
`P(o)` ueber `probability.outcome_probabilities`, die Regeln aus 2.4 ueber
`rules.validate_contract`, Preise/EV/ROI/HitRate ueber `valuation`, die drei Wege ueber
`procurement`. Jede Zahl kommt aus params.yaml (`n_inputs_standard`, `target_wears`,
`rarity_order`, `rarity_max_standard_input`, `phase_variant_none`); Vergleiche gegen 0 und 1
sind strukturelle Grenzen (leere Menge, kein Budget, `avgNorm <= 1`), keine Parameter.

Geld ist Cent als `int`, Wahrscheinlichkeiten/ROI/HitRate/Abschlaege sind `Fraction`, Floats
sind Originaltext als `str` und werden nur von `floatcalc` in float64 gewandelt (CLAUDE.md).

Signaturen
==========

    Skin(skin_id, name, collection, rarity, min_float, max_float, phase_variant)
    PriceInfo(p25_cent, volume_30d, highest_buy_order_cent)   je `(skin_id, wear)`
    SteamListing(listing_id, skin_id, price_cent, float_text)
    CsfloatListing(listing_id, skin_id, price_eur_cent_incl_fees, float_text)
    BuyOrderInfo(skin_id, order_price_cent, v_per_day)
    Universe(skins, collections, prices, steam_listings, csfloat_listings, buy_orders, r)
    SearchRequest(c_max_cent, hitrate_min, target_wears=None)
    CandidateInput(listing_id, marketplace, skin_id, float_text, norm, price_cent)
    CandidateOutcome(skin_id, out_float, wear, prob, sell_cent, discount,
        effective_sell_cent)
    Candidate(collection, target_wear, target_skin_id, way, status, inputs, outcomes,
        avg_norm, avg_norm_max, float_budget_per_slot, valuation, t_days,
        shared_listing_ids)
    SearchResult(candidates, way_a_throughput_by_skin)

    search(universe, request) -> SearchResult
    sell_for(universe, skin_id, wear_stage) -> int
    outcomes_of(universe, collection, rarity) -> list[Skin]
    next_rarity(rarity) -> str | None
    c_lower(universe, collection, prev_rarity, n) -> int | None
    prefilter_hitrate(universe, collection, prev_rarity, target_wear, c_lower_cent,
        hitrate_min, avg_norm_max=None) -> bool
    assign_exclusive(candidates) -> tuple[Candidate, ...]
    MARKET_STEAM, MARKET_CSFLOAT, STATUS_EXACT, STATUS_PLANNED
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (analog `rules._params`);
        `rules.validate_contract` wird ueber das Modulobjekt aufgerufen, damit die
        Verdrahtung pruefbar bleibt.

Festlegungen, die der Plan offen laesst (pessimistisch bzw. deterministisch, CLAUDE.md)
=======================================================================================

1. "fuer jedes Outcome o mit sell(o) > 0" wird als `sell(o in Ziel-Wear w) > 0` gelesen: die
   Schleife steht innerhalb von "fuer jede Ziel-Wear w". Ein Outcome ohne Preis in w ist
   kein Ziel-Outcome, kann aber als o' in der Outcome-Tabelle stehen.
2. "n guenstigste zulaessige Items" (3.3/3.2) heisst Preis aufsteigend, bei Preisgleichstand
   `norm` aufsteigend, dann Listing-ID. `floatcalc.sort_fillers` (PLAN.md 2.2) sortiert
   primaer nach `norm` und gilt fuer die Filler-Suche der 9/1-/8/2-Faelle; fuer B1/B2 fordert
   3.2 ausdruecklich die *guenstigsten* Listings, deshalb steht hier der Preis vorn.
3. `sell_for`: `p25_cent` vorhanden -> `valuation.sell_from_p25`, sonst
   `valuation.sell_from_buy_order` (3.1 "Fallback ohne pricehistory"); kein Eintrag oder
   beides fehlt -> 0 (fehlender Preis -> `sell = 0`, nie schaetzen).
4. `L(o)` kommt aus `valuation.liquidity_discount(volume_30d, is_gold=False)`; im 10er gibt
   es keine Gold-Outputs. Ohne Preiseintrag ist das Volumen 0 -> `L = 1` und `sell = 0`.
5. `C_lower` ist die Untergrenze von `C_in` und damit eine reine Preisfrage: es zaehlt jeder
   bekannte Kaeuferpreis der Vorstufe in c - Steam-Listings auch ohne aufgeloesten Float,
   Buy-Order-Preise und CSFloat-Preise als `ceil(Preis / r)`. Nicht mit: Skins mit
   `phase_variant != none`, die nach 2.4 nie Input sein koennen. Kein Preis -> `None`, dann
   gibt es keine Untergrenze und die Collection wird uebersprungen.
6. Vorfilter (3.3): Anteil der Outcomes o' in c (Gleichverteilung, `phase_variant = none`)
   mit `effective_sell(o') > C_lower`, bewertet im schlechtesten zulaessigen Fall
   `wear_from_float(out_float(min(avgNorm_max, 1), min_o', max_o'))`. Ohne `avg_norm_max`
   (Aufruf ohne Ziel-Outcome) wird `min(target_upper(w), 1)` verwendet - das Budget eines
   Outcomes mit voller Range [0, 1]. Der Filter kann Kandidaten verwerfen, die mit den
   tatsaechlichen (niedrigeren) Floats Treffer waeren; das ist die pessimistische Absicht
   des Plans ("Prueft gegen C_lower, nicht gegen C_max").
7. Status "geplant" (Weg A): es gibt keine konkreten Floats, deshalb rechnet die Engine mit
   `avgNorm = min(avgNorm_max, 1)`, dem schlechtesten Fall im Float-Budget.
8. Weg A nimmt alle n Slots vom selben Vorstufen-Skin; bei mehreren Buy Orders gewinnt die
   mit dem guenstigsten `C_total` (`procurement.choose_cheapest`). `CandidateInput.
   price_cent` ist dort der Orderpreis, `listing_id`, `float_text` und `norm` sind `None`.
9. Bei Weg B2 bleibt `CandidateInput.price_cent` der CSFloat-Endpreis in Euro-Cent
   (Waehrung der Quelle, wie `procurement.WayB.prices_cent`); umgerechnet wird nur die Summe
   (`C_in` in Steam-Cent).
10. Reihenfolge des Ergebnisses: EV absteigend, bei Gleichstand `C_total` aufsteigend, dann
    Collection, Ziel-Wear (Reihenfolge aus `wear.ORDER`), Weg (`procurement.WAY_ORDER`).
    `Candidate.outcomes` ist nach `skin_id` sortiert, `Candidate.inputs` nach
    Auswahlreihenfolge (Festlegung 2).
11. Ablauf: erst alle Kandidaten je (w, o, c) rechnen und dem Treffer-Test (0.1) unterziehen,
    dann nach EV sortieren, dann 3.5 anwenden. Wer Listings verliert, wird mit den
    verbliebenen Listings neu gerechnet (auch der Weg wird neu bestimmt) und erneut dem
    Treffer-Test unterzogen; das macht `search`. `assign_exclusive` selbst rechnet nicht neu
    (es kennt das Universum nicht): es vergibt in EV-Reihenfolge und verwirft Kandidaten mit
    bereits vergebenem Listing.
12. `shared_listing_ids` sind die Listings, die dieser Kandidat in seiner ersten Rechnung
    verwendet haette und die an einen EV-staerkeren Kandidaten gegangen sind.
13. Ein Listing, dessen Float ausserhalb der Float-Range seines Skins liegt
    (`floatcalc.norm` -> ValueError, 2.4 letzte Regel), wird wie ein Listing ohne
    aufgeloesten Float behandelt: nie Input, still uebergangen. Fuer `C_lower` zaehlt sein
    Preis trotzdem (Festlegung 5). Ein `TypeError` (Float nicht als `str`) bleibt ein
    Fehler: dann hat die Quelle ihren Originaltext verloren.
14. Ziel-Wear ist eine Obergrenze, kein Ziel: faellt `outFloat_o` besser aus als die
    Ziel-Wear, bleibt der Kandidat bestehen und wird mit dem tatsaechlichen `outFloat_o`
    bewertet.
15. Bei Weg A ist der Float der Inputs unbekannt; die Regel `min_i <= float_i <= max_i`
    (2.4) ist fuer geplante Inputs nicht pruefbar. Fuer den Regel-Check wird deshalb
    `InputItem.float_text = min_float` gesetzt (Platzhalter, der die Range-Regel nicht
    verletzen kann); geprueft wird der echte Float erst nach dem Kauf in Phase 5. Die
    `CandidateInput`s des Kandidaten tragen weiterhin `float_text = None`, damit die Anzeige
    keinen Float behauptet, den niemand kennt.
16. Als Vorstufe kommen nur Rarity-Stufen bis `rarity_max_standard_input` in Frage (2.4);
    die oberste Stufe der Leiter hat kein Outcome (`next_rarity` -> `None`).
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any

from tradeup import floatcalc, params, probability, procurement, rules, valuation, wear

MARKET_STEAM = "steam"
"""Marktplatz eines Inputs aus Weg B1 oder A (Steam-Listing bzw. Steam Buy Order)."""

MARKET_CSFLOAT = "csfloat"
"""Marktplatz eines Inputs aus Weg B2 (CSFloat-Listing, Preis in Euro-Cent)."""

STATUS_EXACT = "exakt"
"""Nutzerfluss: alle Floats der Inputs sind bekannt (B1/B2)."""

STATUS_PLANNED = "geplant"
"""Nutzerfluss: Float-Budget je offenem Slot statt bekannter Floats (Weg A)."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren."""
    return params.load()


# --------------------------------------------------------------------------------------
# Datenmodell des Universums
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Skin:
    """Statische Skin-Daten nach PLAN.md 1.1; Float-Range als Originaltext der Quelle."""

    skin_id: str
    name: str
    collection: str
    rarity: str
    min_float: str
    max_float: str
    phase_variant: str


@dataclass(frozen=True)
class PriceInfo:
    """Preisdaten zu `(skin_id, wear)` nach PLAN.md 3.1; `p25_cent = None` = keine History."""

    p25_cent: int | None
    volume_30d: int
    highest_buy_order_cent: int | None


@dataclass(frozen=True)
class SteamListing:
    """Steam-Listing (1.3). `float_text is None` = Float nicht aufgeloest -> nie ein Input."""

    listing_id: str
    skin_id: str
    price_cent: int
    float_text: str | None


@dataclass(frozen=True)
class CsfloatListing:
    """CSFloat-Listing (3.2 Weg B2); Preis in Euro-Cent inklusive Kaeufergebuehren."""

    listing_id: str
    skin_id: str
    price_eur_cent_incl_fees: int
    float_text: str


@dataclass(frozen=True)
class BuyOrderInfo:
    """Steam Buy Order eines Vorstufen-Skins (3.2 Weg A); `v_per_day` = Verkaeufe je Tag."""

    skin_id: str
    order_price_cent: int
    v_per_day: Fraction


@dataclass(frozen=True)
class Universe:
    """Das beobachtete Universum (3.4), vollstaendig vom Aufrufer geliefert."""

    skins: Mapping[str, Skin]
    collections: Mapping[str, rules.CollectionInfo]
    prices: Mapping[tuple[str, str], PriceInfo]
    steam_listings: tuple[SteamListing, ...]
    csfloat_listings: tuple[CsfloatListing, ...]
    buy_orders: tuple[BuyOrderInfo, ...]
    r: Fraction


@dataclass(frozen=True)
class SearchRequest:
    """Eingabe des Nutzerflusses: `C_max`, `HR_min` und optional die Ziel-Wear-Stufen."""

    c_max_cent: int
    hitrate_min: Fraction
    target_wears: tuple[str, ...] | None = None


@dataclass(frozen=True)
class CandidateInput:
    """Ein Input-Slot eines Kandidaten; bei Weg A ohne Listing und ohne Float."""

    listing_id: str | None
    marketplace: str
    skin_id: str
    float_text: str | None
    norm: float | None
    price_cent: int


@dataclass(frozen=True)
class CandidateOutcome:
    """Eine Zeile der Outcome-Tabelle (2.3, Nutzerfluss)."""

    skin_id: str
    out_float: float
    wear: str
    prob: Fraction
    sell_cent: int
    discount: Fraction
    effective_sell_cent: int


@dataclass(frozen=True, kw_only=True)
class Candidate:
    """Ein gerechneter Trade-up-Kandidat (Anzeige nach Nutzerfluss).

    `kw_only`, weil `target_skin_id` und `shared_listing_ids` Vorbelegungen haben, die
    Feldreihenfolge aber der Anzeige folgt. `target_skin_id` ist das Outcome, fuer das die
    Ziel-Wear angesteuert wurde; `search` setzt es immer.
    """

    collection: str
    target_wear: str
    target_skin_id: str = ""
    way: str
    status: str
    inputs: tuple[CandidateInput, ...]
    outcomes: tuple[CandidateOutcome, ...]
    avg_norm: float
    avg_norm_max: float
    float_budget_per_slot: float | None
    valuation: valuation.Valuation
    t_days: Fraction
    shared_listing_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SearchResult:
    """Ergebnis der Suche: Kandidaten nach EV absteigend und der A-Durchsatz je Skin (3.5)."""

    candidates: tuple[Candidate, ...]
    way_a_throughput_by_skin: Mapping[str, Fraction]


# --------------------------------------------------------------------------------------
# Interne Hilfsstrukturen
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Filler:
    """Ein zulaessiges Listing (B1/B2) mit aufgeloestem Float und `norm <= Float-Budget`."""

    listing_id: str
    marketplace: str
    skin_id: str
    float_text: str
    norm: float
    price_cent: int


@dataclass(frozen=True)
class _Target:
    """Ein Schleifenpunkt aus 3.3: Ziel-Wear w, Collection c, Vorstufe und Ziel-Outcome o."""

    collection: str
    prev_rarity: str
    target_wear: str
    target_skin_id: str
    avg_norm_max: float
    input_skins: tuple[Skin, ...]
    pool: tuple[Skin, ...]


@dataclass(frozen=True)
class _Built:
    """Ein gerechneter Treffer mit dem Schleifenpunkt, aus dem er neu gerechnet werden kann."""

    candidate: Candidate
    target: _Target
    purchases: int | None


# --------------------------------------------------------------------------------------
# Leiter, Pool, Preise
# --------------------------------------------------------------------------------------


def next_rarity(rarity: str) -> str | None:
    """Naechsthoehere Stufe auf `rarity_order`; oberste Stufe -> `None` (Festlegung 16).

    Eine Rarity ausserhalb der Leiter ist nicht vergleichbar und damit ein Fehler; geraten
    wird nichts (CLAUDE.md).
    """
    order = [str(entry) for entry in _params()["rarity_order"]]
    if rarity not in order:
        raise ValueError(f"Rarity steht nicht in rarity_order: {rarity!r}")
    index = order.index(rarity) + 1
    return order[index] if index < len(order) else None


def outcomes_of(universe: Universe, collection: str, rarity: str) -> list[Skin]:
    """Alle Skins einer Collection auf einer Rarity-Stufe, nach `skin_id` sortiert.

    Skins mit `phase_variant != none` bleiben draussen: sie duerfen nach 2.4 weder Input noch
    Teil des Outcome-Pools sein.
    """
    phase_none = str(_params()["phase_variant_none"])
    return sorted(
        (
            skin
            for skin in universe.skins.values()
            if skin.collection == collection
            and skin.rarity == rarity
            and skin.phase_variant == phase_none
        ),
        key=lambda skin: skin.skin_id,
    )


def sell_for(universe: Universe, skin_id: str, wear_stage: str) -> int:
    """`sell(o)` in Cent nach 3.1: `net(P25)`, sonst `net(hoechste Buy Order)`, sonst 0."""
    info = universe.prices.get((skin_id, wear_stage))
    if info is None:
        return 0
    if info.p25_cent is not None:
        return valuation.sell_from_p25(info.p25_cent, info.volume_30d)
    return valuation.sell_from_buy_order(info.highest_buy_order_cent, info.volume_30d)


def _volume(universe: Universe, skin_id: str, wear_stage: str) -> int:
    """Volumen/30 d zu `(skin_id, wear)`; ohne Preiseintrag 0 (Festlegung 4)."""
    info = universe.prices.get((skin_id, wear_stage))
    return 0 if info is None else info.volume_30d


def _effective_sell_for(
    universe: Universe, skin_id: str, wear_stage: str
) -> tuple[int, Fraction, int]:
    """`(sell, L, effective_sell)` zu `(skin_id, wear)` nach 3.1 - im 10er nie Gold."""
    sell_cent = sell_for(universe, skin_id, wear_stage)
    discount = valuation.liquidity_discount(_volume(universe, skin_id, wear_stage), False)
    return sell_cent, discount, valuation.effective_sell(sell_cent, discount)


def _resolved_norm(float_text: str | None, skin: Skin) -> float | None:
    """`norm_i` eines Listings; ohne Float oder ausserhalb der Range `None` (Festlegung 13)."""
    if float_text is None:
        return None
    try:
        return floatcalc.norm(float_text, skin.min_float, skin.max_float)
    except ValueError:
        return None


def c_lower(
    universe: Universe, collection: str, prev_rarity: str, n: int
) -> int | None:
    """`C_lower = n x guenstigster Kaeuferpreis der Vorstufe in c` (3.3, Festlegung 5).

    Es zaehlt jeder bekannte Preis der Vorstufe: Steam-Listings (auch ohne aufgeloesten
    Float), Buy Orders und CSFloat-Listings als `ceil(Preis / r)`. Kein Preis -> `None`.
    """
    skin_ids = {skin.skin_id for skin in outcomes_of(universe, collection, prev_rarity)}
    prices = [
        listing.price_cent
        for listing in universe.steam_listings
        if listing.skin_id in skin_ids
    ]
    prices += [
        order.order_price_cent for order in universe.buy_orders if order.skin_id in skin_ids
    ]
    prices += [
        math.ceil(Fraction(listing.price_eur_cent_incl_fees) / universe.r)
        for listing in universe.csfloat_listings
        if listing.skin_id in skin_ids
    ]
    if not prices:
        return None
    return n * min(prices)


def prefilter_hitrate(
    universe: Universe,
    collection: str,
    prev_rarity: str,
    target_wear: str,
    c_lower_cent: int,
    hitrate_min: Fraction,
    avg_norm_max: float | None = None,
) -> bool:
    """Vorfilter aus 3.3 (Festlegung 6): Anteil der Outcomes o' mit `eff. sell > C_lower`.

    Bewertet wird jedes o' im schlechtesten zulaessigen Fall, also bei `min(avgNorm_max, 1)`.
    Ohne `avg_norm_max` (Aufruf ohne Ziel-Outcome) gilt das Budget eines Outcomes mit voller
    Range: `min(target_upper(w), 1)`.
    """
    stage = next_rarity(prev_rarity)
    if stage is None:
        return False
    pool = outcomes_of(universe, collection, stage)
    if not pool:
        return False
    budget = wear.target_upper(target_wear) if avg_norm_max is None else avg_norm_max
    worst_avg_norm = min(budget, 1.0)
    hits = 0
    for outcome in pool:
        out_float = floatcalc.out_float(worst_avg_norm, outcome.min_float, outcome.max_float)
        stage_of_outcome = wear.wear_from_float(out_float)
        _, _, effective = _effective_sell_for(universe, outcome.skin_id, stage_of_outcome)
        if effective > c_lower_cent:
            hits += 1
    return Fraction(hits, len(pool)) >= hitrate_min


# --------------------------------------------------------------------------------------
# Wege B1/B2/A und der Kandidat
# --------------------------------------------------------------------------------------


def _cheapest_fillers(fillers: Iterable[_Filler], n: int) -> list[_Filler]:
    """Die n guenstigsten zulaessigen Listings (Festlegung 2: Preis, norm, Listing-ID)."""
    ordered = sorted(
        fillers, key=lambda filler: (filler.price_cent, filler.norm, filler.listing_id)
    )
    return ordered[:n]


def _steam_fillers(
    universe: Universe, target: _Target, excluded: frozenset[str], n: int
) -> list[_Filler]:
    """Zulaessige Steam-Listings der Vorstufe (B1): Float aufgeloest, `norm <= Budget`."""
    by_id = {skin.skin_id: skin for skin in target.input_skins}
    fillers = []
    for listing in universe.steam_listings:
        skin = by_id.get(listing.skin_id)
        if skin is None or listing.listing_id in excluded:
            continue
        norm = _resolved_norm(listing.float_text, skin)
        if norm is None or norm > target.avg_norm_max:
            continue
        fillers.append(
            _Filler(
                listing_id=listing.listing_id,
                marketplace=MARKET_STEAM,
                skin_id=listing.skin_id,
                float_text=str(listing.float_text),
                norm=norm,
                price_cent=listing.price_cent,
            )
        )
    return _cheapest_fillers(fillers, n)


def _csfloat_fillers(
    universe: Universe, target: _Target, excluded: frozenset[str], n: int
) -> list[_Filler]:
    """Zulaessige CSFloat-Listings der Vorstufe (B2); Preise bleiben in Euro-Cent (Festl. 9)."""
    by_id = {skin.skin_id: skin for skin in target.input_skins}
    fillers = []
    for listing in universe.csfloat_listings:
        skin = by_id.get(listing.skin_id)
        if skin is None or listing.listing_id in excluded:
            continue
        norm = _resolved_norm(listing.float_text, skin)
        if norm is None or norm > target.avg_norm_max:
            continue
        fillers.append(
            _Filler(
                listing_id=listing.listing_id,
                marketplace=MARKET_CSFLOAT,
                skin_id=listing.skin_id,
                float_text=listing.float_text,
                norm=norm,
                price_cent=listing.price_eur_cent_incl_fees,
            )
        )
    return _cheapest_fillers(fillers, n)


def _way_a_options(
    universe: Universe, target: _Target, n: int
) -> list[tuple[procurement.WayA, BuyOrderInfo]]:
    """Weg A je Buy Order eines Vorstufen-Skins (3.2, Festlegung 8)."""
    skin_ids = {skin.skin_id for skin in target.input_skins}
    budget = Fraction(target.avg_norm_max)
    options = []
    for order in universe.buy_orders:
        if order.skin_id not in skin_ids:
            continue
        way = procurement.way_a(order.order_price_cent, budget, n, order.v_per_day)
        if way is not None:
            options.append((way, order))
    return options


def _outcome_rows(
    universe: Universe, target: _Target, avg_norm: float
) -> tuple[CandidateOutcome, ...]:
    """Outcome-Tabelle nach 2.1-2.3: `outFloat_o` -> Wear -> `sell(o)`, `L(o)`, `P(o)`."""
    n = len(target.pool)
    probabilities = probability.outcome_probabilities(
        [target.collection] * n, {target.collection: [skin.skin_id for skin in target.pool]}
    )
    rows = []
    for outcome in target.pool:
        out_float = floatcalc.out_float(avg_norm, outcome.min_float, outcome.max_float)
        stage = wear.wear_from_float(out_float)
        sell_cent, discount, effective = _effective_sell_for(universe, outcome.skin_id, stage)
        rows.append(
            CandidateOutcome(
                skin_id=outcome.skin_id,
                out_float=out_float,
                wear=stage,
                prob=probabilities[outcome.skin_id],
                sell_cent=sell_cent,
                discount=discount,
                effective_sell_cent=effective,
            )
        )
    return tuple(rows)


def _rule_inputs(
    universe: Universe, target: _Target, inputs: Sequence[CandidateInput]
) -> list[rules.InputItem]:
    """Inputs fuer `rules.validate_contract` (2.4); Weg A mit Platzhalter (Festlegung 15)."""
    items = []
    by_id = {skin.skin_id: skin for skin in target.input_skins}
    for slot in inputs:
        skin = by_id[slot.skin_id]
        items.append(
            rules.InputItem(
                skin_id=skin.skin_id,
                collection=skin.collection,
                rarity=skin.rarity,
                float_text=skin.min_float if slot.float_text is None else slot.float_text,
                min_float=skin.min_float,
                max_float=skin.max_float,
                is_stattrak=False,
                is_souvenir=False,
                phase_variant=skin.phase_variant,
            )
        )
    return items


def _rule_pool(target: _Target) -> list[rules.OutcomeItem]:
    """Outcome-Pool fuer `rules.validate_contract` (2.4)."""
    return [
        rules.OutcomeItem(
            skin_id=skin.skin_id,
            collection=skin.collection,
            rarity=skin.rarity,
            phase_variant=skin.phase_variant,
        )
        for skin in target.pool
    ]


def _build_candidate(
    universe: Universe, request: SearchRequest, target: _Target, excluded: frozenset[str], n: int
) -> tuple[Candidate, int | None] | None:
    """Ein Schleifenpunkt aus 3.3 zu Ende gerechnet: Wege, Inputs, Bewertung, Treffer-Test.

    `excluded` sind bereits vergebene Listing-IDs (3.5). Rueckgabe ist der Treffer und die
    Zahl der Kaeufe bei Weg A (fuer den Durchsatz je Skin), sonst `None`.
    """
    steam = _steam_fillers(universe, target, excluded, n)
    csfloat = _csfloat_fillers(universe, target, excluded, n)
    a_options = _way_a_options(universe, target, n)
    b1 = procurement.way_b1([filler.price_cent for filler in steam], n)
    b2 = procurement.way_b2([filler.price_cent for filler in csfloat], n, universe.r)
    best_a = procurement.choose_cheapest([way for way, _ in a_options])
    chosen = procurement.choose_cheapest([b1, b2, best_a])
    if chosen is None or chosen.c_total_cent > request.c_max_cent:
        return None

    way = procurement.way_name(chosen)
    purchases: int | None = None
    if way == "A":
        order = next(order for candidate, order in a_options if candidate is chosen)
        skin = next(skin for skin in target.input_skins if skin.skin_id == order.skin_id)
        inputs = tuple(
            CandidateInput(
                listing_id=None,
                marketplace=MARKET_STEAM,
                skin_id=skin.skin_id,
                float_text=None,
                norm=None,
                price_cent=order.order_price_cent,
            )
            for _ in range(n)
        )
        avg_norm = min(target.avg_norm_max, 1.0)
        float_budget_per_slot: float | None = target.avg_norm_max
        status = STATUS_PLANNED
        purchases = chosen.purchases
    else:
        fillers = steam if way == "B1" else csfloat
        inputs = tuple(
            CandidateInput(
                listing_id=filler.listing_id,
                marketplace=filler.marketplace,
                skin_id=filler.skin_id,
                float_text=filler.float_text,
                norm=filler.norm,
                price_cent=filler.price_cent,
            )
            for filler in fillers
        )
        avg_norm = floatcalc.avg_norm([filler.norm for filler in fillers])
        float_budget_per_slot = None
        status = STATUS_EXACT

    try:
        rules.validate_contract(
            _rule_inputs(universe, target, inputs), _rule_pool(target), universe.collections
        )
    except rules.RuleViolation:
        return None

    outcomes = _outcome_rows(universe, target, avg_norm)
    result = valuation.evaluate(
        [
            valuation.Outcome(prob=row.prob, sell_cent=row.sell_cent, discount=row.discount)
            for row in outcomes
        ],
        chosen.c_in_cent,
        chosen.churn_cost_cent,
    )
    if not valuation.is_hit(result, request.c_max_cent, request.hitrate_min):
        return None
    candidate = Candidate(
        collection=target.collection,
        target_wear=target.target_wear,
        target_skin_id=target.target_skin_id,
        way=way,
        status=status,
        inputs=inputs,
        outcomes=outcomes,
        avg_norm=avg_norm,
        avg_norm_max=target.avg_norm_max,
        float_budget_per_slot=float_budget_per_slot,
        valuation=result,
        t_days=chosen.t_days,
        shared_listing_ids=frozenset(),
    )
    return candidate, purchases


# --------------------------------------------------------------------------------------
# 3.5 Exklusive Zuordnung und Reihenfolge
# --------------------------------------------------------------------------------------


def _listing_ids(candidate: Candidate) -> frozenset[str]:
    """Die Listing-IDs, die dieser Kandidat belegt; Weg A belegt keine (3.5)."""
    return frozenset(
        slot.listing_id for slot in candidate.inputs if slot.listing_id is not None
    )


def _sort_key(candidate: Candidate) -> tuple[Any, ...]:
    """Festlegung 10: EV absteigend, dann `C_total`, Collection, Ziel-Wear, Weg."""
    order = list(wear.ORDER)
    return (
        -candidate.valuation.ev_exact,
        candidate.valuation.c_total_cent,
        candidate.collection,
        order.index(candidate.target_wear),
        procurement.WAY_ORDER.index(candidate.way),
    )


def assign_exclusive(candidates: Sequence[Candidate]) -> tuple[Candidate, ...]:
    """3.5: Listings in EV-Reihenfolge vergeben; wer ein vergebenes braucht, faellt heraus.

    Diese Funktion rechnet nicht neu (sie kennt das Universum nicht, Festlegung 11); das
    Neurechnen mit den naechstguenstigeren Listings macht `search`.
    """
    assigned: set[str] = set()
    kept = []
    for candidate in sorted(candidates, key=_sort_key):
        used = _listing_ids(candidate)
        if used & assigned:
            continue
        assigned |= used
        kept.append(candidate)
    return tuple(kept)


# --------------------------------------------------------------------------------------
# Suche (3.3)
# --------------------------------------------------------------------------------------


def _targets(universe: Universe, request: SearchRequest, n: int) -> list[_Target]:
    """Alle Schleifenpunkte aus 3.3, die C_lower, Vorfilter und `C_max` ueberstehen."""
    p = _params()
    order = [str(entry) for entry in p["rarity_order"]]
    limit = order.index(str(p["rarity_max_standard_input"]))
    stages = order[: limit + 1]
    wears = (
        tuple(str(w) for w in p["target_wears"])
        if request.target_wears is None
        else tuple(request.target_wears)
    )
    collections = sorted({skin.collection for skin in universe.skins.values()})
    targets = []
    for target_wear in wears:
        for collection in collections:
            for prev_rarity in stages:
                stage = next_rarity(prev_rarity)
                if stage is None:
                    continue
                pool = tuple(outcomes_of(universe, collection, stage))
                input_skins = tuple(outcomes_of(universe, collection, prev_rarity))
                if not pool or not input_skins:
                    continue
                low = c_lower(universe, collection, prev_rarity, n)
                if low is None:
                    continue
                for outcome in pool:
                    if sell_for(universe, outcome.skin_id, target_wear) <= 0:
                        continue
                    budget = floatcalc.avg_norm_max(
                        wear.target_upper(target_wear), outcome.min_float, outcome.max_float
                    )
                    if budget <= 0:
                        continue
                    if not prefilter_hitrate(
                        universe,
                        collection,
                        prev_rarity,
                        target_wear,
                        low,
                        request.hitrate_min,
                        avg_norm_max=budget,
                    ):
                        continue
                    if low > request.c_max_cent:
                        continue
                    targets.append(
                        _Target(
                            collection=collection,
                            prev_rarity=prev_rarity,
                            target_wear=target_wear,
                            target_skin_id=outcome.skin_id,
                            avg_norm_max=budget,
                            input_skins=input_skins,
                            pool=pool,
                        )
                    )
    return targets


def search(universe: Universe, request: SearchRequest) -> SearchResult:
    """Kandidatensuche nach 3.3 mit exklusiver Zuordnung nach 3.5.

    Erst wird jeder Schleifenpunkt aus 3.3 gerechnet und dem Treffer-Test aus 0.1
    unterzogen, dann werden die Listings in EV-Reihenfolge vergeben; wer ein Listing
    verliert, wird ohne die vergebenen Listings neu gerechnet (neuer Weg, neuer Treffer-Test)
    oder faellt heraus (Festlegung 11).
    """
    n = int(_params()["n_inputs_standard"])
    built = []
    for target in _targets(universe, request, n):
        result = _build_candidate(universe, request, target, frozenset(), n)
        if result is not None:
            candidate, purchases = result
            built.append(_Built(candidate=candidate, target=target, purchases=purchases))

    pending = sorted(built, key=lambda item: _sort_key(item.candidate))
    assigned: set[str] = set()
    kept: list[_Built] = []
    while pending:
        item = pending.pop(0)
        used = _listing_ids(item.candidate)
        conflict = used & assigned
        if not conflict:
            assigned |= used
            kept.append(item)
            continue
        again = _build_candidate(universe, request, item.target, frozenset(assigned), n)
        if again is None:
            continue
        candidate, purchases = again
        candidate = replace(
            candidate,
            shared_listing_ids=item.candidate.shared_listing_ids | frozenset(conflict),
        )
        pending.append(_Built(candidate=candidate, target=item.target, purchases=purchases))
        pending.sort(key=lambda entry: _sort_key(entry.candidate))

    candidates = assign_exclusive([item.candidate for item in kept])
    throughput: dict[str, Fraction] = {}
    for candidate in candidates:
        for item in kept:
            if item.candidate is candidate and item.purchases is not None:
                skin_id = candidate.inputs[0].skin_id
                throughput[skin_id] = throughput.get(skin_id, Fraction(0)) + Fraction(
                    item.purchases
                )
    return SearchResult(candidates=candidates, way_a_throughput_by_skin=throughput)
