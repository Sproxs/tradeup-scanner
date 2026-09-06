"""Schritte 12/12b - Kandidatensuche. Spezifikation: docs/PLAN.md 3.3, 3.5, 3.2, 3.1,
2.1-2.4, 2.3 in Version 7.1, 0.1, Anhang A (A1, A2) und Nutzerfluss.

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

2.1 "Wahrscheinlichkeiten" (5er): `P(k) = Inputs aus k / 5`, `Pool(k) = gold_pool(k)`,
`P(o in k) = P(k) / |Pool(k)|`. A1: "Gleichverteilung im Gold-Pool ueber alle
(model, finish), keine Zwischenstufe. Bis verifiziert: 5er-Pfad nur im Paper-Trading."
A2: "5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab."

2.3 "Output-Wear und Preis je Outcome": `outFloat_o` je Outcome -> Wear -> `sell(o)` fuer
diese Wear. Nutzerfluss: "sortiert nach EV absteigend", je Kandidat die n konkreten Inputs,
Status "exakt"/"geplant", Outcome-Tabelle, `C_in`, `churn_cost`, `C_total`, EV, ROI,
HitRate, `T_beschaffung` und die Markierung geteilter Listings.

2.3 in Version 7.1, "Outcomes ohne Float-Range (Vanilla-Messer im Gold-Pool)": "Diese Items
haben keinen Float und genau einen Marktpreis. `sell(o)` wird ohne Wear-Stufe aus
`pricehistory` bzw. `priceoverview` des Items bestimmt (Market-Hash-Name ohne Wear-Suffix);
`outFloat_o` entfaellt und wird als `float_unknown` angezeigt. Liquiditaetsregel,
`steam_max_price` und der Gold-Abschlag `L(o)` gelten unveraendert."

Umfang und Ausschluesse
=======================

Single-Collection-Contracts, non-StatTrak, non-Souvenir (3.3 Freigabe-Reihenfolge:
"Single-Collection -> 9/1 -> 8/2"), in zwei Ausbaustufen:

* Schritt 12: der 10er mit `n_inputs_standard` Inputs auf der Vorstufe bis
  `rarity_max_standard_input`, Outcome-Pool = naechste Rarity-Stufe derselben Collection.
* Schritt 12b: der 5er-Gold-Pfad mit `n_inputs_gold` Inputs der Rarity `rarity_gold_input`,
  Outcome-Pool = `gold_pool` der Collection (2.1). Jeder solche Kandidat traegt
  `paper_trading_only = True` (A1); `SearchRequest.include_gold` schaltet ihn ab. Der
  Vanilla-Preisweg nach 2.3 v7.1 laeuft ueber `sell_for_gold(universe, item, None)`: ein
  Preis ohne Wear-Stufe, `out_float` und `wear` bleiben `None` (= `float_unknown`).

NICHT Teil dieses Moduls: 9/1- und 8/2-Contracts, StatTrak- und Souvenir-Inputs (und damit
der Handschuh-Filter aus 2.1), `phase_variant` von Gold-Finishes (Plan-Luecke 1.1/2.4). Das
Modul rechnet ausschliesslich auf einem in-memory `Universe`, das der Aufrufer liefert: kein
Netzwerk, kein DB-Zugriff (CLAUDE.md); die Beschaffung der Daten ist Sache der Schritte
7/9/10.

Gerechnet wird ueber die bestehenden Module: Wear ueber `wear`, Float ueber `floatcalc`,
`P(o)` ueber `probability.outcome_probabilities` (10er) bzw.
`probability.gold_probabilities` (5er), die Regeln aus 2.4 ueber `rules.validate_contract`,
Preise/EV/ROI/HitRate ueber `valuation`, die drei Wege ueber `procurement`. Jede Zahl kommt
aus params.yaml (`n_inputs_standard`, `n_inputs_gold`, `target_wears`, `rarity_order`,
`rarity_max_standard_input`, `rarity_gold_input`, `phase_variant_none`); Vergleiche gegen 0
und 1 sind strukturelle Grenzen (leere Menge, kein Budget, `avgNorm <= 1`), keine Parameter.

Geld ist Cent als `int`, Wahrscheinlichkeiten/ROI/HitRate/Abschlaege sind `Fraction`, Floats
sind Originaltext als `str` und werden nur von `floatcalc` in float64 gewandelt (CLAUDE.md).

Signaturen
==========

    Skin(skin_id, name, collection, rarity, min_float, max_float, phase_variant)
    PriceInfo(p25_cent, volume_30d, highest_buy_order_cent)   je `(skin_id, wear)`
    GoldOutcome(item, min_float, max_float, phase_variant)    ein Finish des `gold_pool`
    SteamListing(listing_id, skin_id, price_cent, float_text)
    CsfloatListing(listing_id, skin_id, price_eur_cent_incl_fees, float_text)
    BuyOrderInfo(skin_id, order_price_cent, v_per_day)
    Universe(skins, collections, prices, steam_listings, csfloat_listings, buy_orders, r,
        gold_outcomes={}, gold_prices={})
    SearchRequest(c_max_cent, hitrate_min, target_wears=None, include_gold=True)
    CandidateInput(listing_id, marketplace, skin_id, float_text, norm, price_cent)
    CandidateOutcome(skin_id, out_float, wear, prob, sell_cent, discount,
        effective_sell_cent, gold_item=None)
    Candidate(collection, target_wear, target_skin_id, way, status, inputs, outcomes,
        avg_norm, avg_norm_max, float_budget_per_slot, valuation, t_days,
        shared_listing_ids, contract_type=CONTRACT_STANDARD, paper_trading_only=False)
    SearchResult(candidates, way_a_throughput_by_skin)

    search(universe, request) -> SearchResult
    sell_for(universe, skin_id, wear_stage) -> int
    sell_for_gold(universe, item, wear_stage: str | None) -> int
    gold_pool_of(universe, collection) -> tuple[GoldItem, ...]
    outcomes_of(universe, collection, rarity) -> list[Skin]
    next_rarity(rarity) -> str | None
    c_lower(universe, collection, prev_rarity, n) -> int | None
    prefilter_hitrate(universe, collection, prev_rarity, target_wear, c_lower_cent,
        hitrate_min, avg_norm_max=None) -> bool
    assign_exclusive(candidates) -> tuple[Candidate, ...]
    MARKET_STEAM, MARKET_CSFLOAT, STATUS_EXACT, STATUS_PLANNED, WEAR_ANY,
    CONTRACT_STANDARD, CONTRACT_GOLD (die beiden letzten aus `rules`)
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

Festlegungen des 5er-Gold-Pfads (Schritt 12b, Test-Docstring `test_step12b_search_gold.py`)
===========================================================================================

17. Ein Outcome ohne Float-Range ist wearunabhaengig (2.3 v7.1): `sell(o)` kommt aus
    `gold_prices[(o, None)]`, `out_float` und `wear` sind `None` (= `float_unknown`). Es gibt
    keinen Ersatzwert und keine geratene Wear-Stufe (CLAUDE.md: nie schaetzen).
18. Ein wearunabhaengiges Ziel wird genau einmal je Collection aufgezaehlt, nicht je
    Ziel-Wear: `target_wear = WEAR_ANY`, `avg_norm_max = 1.0`. Die 1.0 ist kein Parameter,
    sondern die strukturelle Obergrenze von `norm` ("Definitionen": `norm in [0, 1]`): ohne
    Float-Range gibt es kein Float-Budget, jedes Input-Float ist zulaessig. Wuerde das Ziel
    je Ziel-Wear aufgezaehlt, entstuenden identische Kandidaten, die sich nach 3.5
    gegenseitig die Listings wegnehmen.
19. `WEAR_ANY` steht nicht in `wear.ORDER`; `_sort_key` (Festlegung 10) ordnet es hinter
    allen echten Wear-Stufen ein, damit die Reihenfolge deterministisch bleibt.
20. Der optionale Ziel-Wear-Filter (`SearchRequest.target_wears`) kann ein wearunabhaengiges
    Ziel nicht treffen: es hat keine Wear-Stufe. Es bleibt deshalb auch bei eingeschraenktem
    `target_wears` in der Suche.
21. Ein Item im `gold_pool`, zu dem `gold_outcomes` nichts weiss, bleibt in der
    Wahrscheinlichkeit (2.1: `P(k) / |Pool(k)|` zaehlt den ganzen Pool), bekommt aber
    `sell = 0`, `out_float = None`, `wear = None`. Pessimistisch: unbekannte Stammdaten
    erhoehen nie den EV, verkleinern aber die Chance je Contract. Ziel ist ein solches Item
    nie.
22. `L(o)` kommt fuer jedes Gold-Outcome aus `valuation.liquidity_discount(volume, True)`;
    der Gold-Zuschlag gilt fuer jedes Item des Gold-Pools, auch fuer Vanilla-Messer (3.1:
    "Gold-Outputs zusaetzlich +0.10"). Ohne Preiseintrag ist das Volumen 0 -> `L = 1`,
    `sell = 0`.
23. Der Vorfilter aus 3.3 laeuft im 5er ueber den `gold_pool` statt ueber die naechste
    Rarity-Stufe und bewertet jedes Pool-Item im schlechtesten zulaessigen Fall
    `min(avgNorm_max, 1)`. Bei einem wearlosen Ziel ist das `avgNorm = 1.0`, also der
    schaerfste Fall fuer die Pool-Items mit Range - konsistent mit der pessimistischen
    Wear-Regel und der Absicht des Plans ("Prueft gegen C_lower, nicht gegen C_max").
24. `gold_pool_of` gibt fuer eine unbekannte Collection `()` zurueck (wie `outcomes_of`);
    abgelehnt wird ein 5er ohne Pool in `rules.validate_contract` ueber `gold_pool_missing`
    (A2). `Candidate.target_skin_id` und `CandidateOutcome.skin_id` eines Gold-Outcomes sind
    "<model> | <finish>"; das Item selbst steht in `CandidateOutcome.gold_item`.
25. Die exklusive Zuordnung aus 3.5 laeuft gemeinsam ueber 10er- und 5er-Kandidaten: ein
    Listing kann nur einmal vergeben werden, unabhaengig vom Contract-Typ.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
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

CONTRACT_STANDARD = rules.CONTRACT_STANDARD
"""Contract-Typ des 10ers (`n_inputs_standard` Inputs); Weitergabe aus `rules` (2.4)."""

CONTRACT_GOLD = rules.CONTRACT_GOLD
"""Contract-Typ des 5ers (`n_inputs_gold` Inputs); Weitergabe aus `rules` (2.4)."""

WEAR_ANY = "any"
"""Ziel-Wear eines wearunabhaengigen Ziels (Festlegung 18); keine Stufe aus `wear.ORDER`."""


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
class GoldOutcome:
    """Ein Finish des `gold_pool` nach PLAN.md 1.1; Float-Range als Originaltext der Quelle.

    `min_float`/`max_float` sind `None`, wenn die Quelle keine Range nennt (Vanilla-Messer):
    dann ist das Item wearunabhaengig und hat genau einen Marktpreis (2.3 v7.1,
    Festlegung 17). Gegenstueck zu `schema.GoldFinish`; Adapter:
    `schema.to_search_gold_outcomes`.
    """

    item: probability.GoldItem
    min_float: str | None
    max_float: str | None
    phase_variant: str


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
    """Das beobachtete Universum (3.4), vollstaendig vom Aufrufer geliefert.

    `gold_outcomes` sind die Stammdaten der Gold-Finishes je `(model, finish, is_glove)`,
    `gold_prices` die Preise je `(item, wear)`; fuer ein Item ohne Float-Range ist der
    Wear-Schluessel `None` (genau ein Preis, 2.3 v7.1). Die Pool-Zugehoerigkeit kommt aus
    `collections[c].gold_pool` (1.1/2.1). Beide Felder sind leer vorbelegt: ein Universum
    ohne Gold-Daten liefert dasselbe Ergebnis wie vor Schritt 12b.
    """

    skins: Mapping[str, Skin]
    collections: Mapping[str, rules.CollectionInfo]
    prices: Mapping[tuple[str, str], PriceInfo]
    steam_listings: tuple[SteamListing, ...]
    csfloat_listings: tuple[CsfloatListing, ...]
    buy_orders: tuple[BuyOrderInfo, ...]
    r: Fraction
    gold_outcomes: Mapping[probability.GoldItem, GoldOutcome] = field(default_factory=dict)
    gold_prices: Mapping[tuple[probability.GoldItem, str | None], PriceInfo] = field(
        default_factory=dict
    )


@dataclass(frozen=True)
class SearchRequest:
    """Eingabe des Nutzerflusses: `C_max`, `HR_min`, Ziel-Wears und der 5er-Schalter.

    `include_gold = False` laesst den 5er-Gold-Pfad ganz aus (Nutzerfluss "nur 10er /
    nur 5er"); der 10er bleibt davon unberuehrt.
    """

    c_max_cent: int
    hitrate_min: Fraction
    target_wears: tuple[str, ...] | None = None
    include_gold: bool = True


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
    """Eine Zeile der Outcome-Tabelle (2.3, Nutzerfluss).

    `out_float` und `wear` sind `None`, wenn das Outcome keine Float-Range hat oder seine
    Stammdaten fehlen (2.3 v7.1 `float_unknown`, Festlegungen 17/21); beide sind dann
    zusammen `None`, nie einzeln. `gold_item` traegt bei einem 5er-Outcome den Pool-Eintrag
    `(model, finish, is_glove)`, im 10er ist es `None`.
    """

    skin_id: str
    out_float: float | None
    wear: str | None
    prob: Fraction
    sell_cent: int
    discount: Fraction
    effective_sell_cent: int
    gold_item: probability.GoldItem | None = None


@dataclass(frozen=True, kw_only=True)
class Candidate:
    """Ein gerechneter Trade-up-Kandidat (Anzeige nach Nutzerfluss).

    `kw_only`, weil `target_skin_id` und `shared_listing_ids` Vorbelegungen haben, die
    Feldreihenfolge aber der Anzeige folgt. `target_skin_id` ist das Outcome, fuer das die
    Ziel-Wear angesteuert wurde; `search` setzt es immer. `contract_type` ist
    `CONTRACT_STANDARD` (10er) oder `CONTRACT_GOLD` (5er); `paper_trading_only` ist bei
    jedem 5er `True` (A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading").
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
    contract_type: str = CONTRACT_STANDARD
    paper_trading_only: bool = False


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
    """Ein Schleifenpunkt aus 3.3: Ziel-Wear w, Collection c, Vorstufe und Ziel-Outcome o.

    `n` ist die Zahl der Inputs dieses Contract-Typs (`n_inputs_standard` bzw.
    `n_inputs_gold`). Im 5er ist `pool` leer und der Outcome-Pool steht in `gold_pool`
    (2.1); `gold_target` ist der Pool-Eintrag, auf den gezielt wird.
    """

    collection: str
    prev_rarity: str
    target_wear: str
    target_skin_id: str
    avg_norm_max: float
    input_skins: tuple[Skin, ...]
    pool: tuple[Skin, ...]
    n: int
    contract_type: str = CONTRACT_STANDARD
    gold_pool: tuple[probability.GoldItem, ...] = ()
    gold_target: probability.GoldItem | None = None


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


def gold_pool_of(universe: Universe, collection: str) -> tuple[probability.GoldItem, ...]:
    """`Pool(k) = gold_pool(k)` aus `collections[k]` (1.1/2.1); unbekannt -> `()` (Festl. 24).

    Ein leerer Pool heisst "keine Kiste" (Map-Collection); der 5er wird dann gar nicht erst
    aufgebaut und in `rules.validate_contract` ueber `gold_pool_missing` abgelehnt (A2).
    """
    info = universe.collections.get(collection)
    return () if info is None else tuple(info.gold_pool)


def _gold_skin_id(item: probability.GoldItem) -> str:
    """Anzeige-Id eines Gold-Outcomes: "<model> | <finish>" (Festlegung 24)."""
    return f"{item[0]} | {item[1]}"


def sell_for_gold(
    universe: Universe, item: probability.GoldItem, wear_stage: str | None
) -> int:
    """`sell(o)` eines Gold-Outcomes in Cent nach 3.1; `wear_stage = None` fuer Items ohne
    Float-Range (2.3 v7.1: genau ein Preis ohne Wear-Suffix, Festlegung 17).

    `net(P25)`, sonst `net(hoechste Buy Order)`, sonst 0. Die Nullregeln aus 3.1 / 0.1
    (Volumen unter `n_sales_min`, Preis ueber `steam_max_price`) gelten unveraendert.
    """
    info = universe.gold_prices.get((item, wear_stage))
    if info is None:
        return 0
    if info.p25_cent is not None:
        return valuation.sell_from_p25(info.p25_cent, info.volume_30d)
    return valuation.sell_from_buy_order(info.highest_buy_order_cent, info.volume_30d)


def _gold_volume(
    universe: Universe, item: probability.GoldItem, wear_stage: str | None
) -> int:
    """Volumen/30 d zu `(item, wear)`; ohne Preiseintrag 0 (Festlegung 22)."""
    info = universe.gold_prices.get((item, wear_stage))
    return 0 if info is None else info.volume_30d


def _effective_sell_for_gold(
    universe: Universe, item: probability.GoldItem, wear_stage: str | None
) -> tuple[int, Fraction, int]:
    """`(sell, L, effective_sell)` eines Gold-Outcomes; `L` immer mit Gold-Zuschlag (3.1)."""
    sell_cent = sell_for_gold(universe, item, wear_stage)
    discount = valuation.liquidity_discount(_gold_volume(universe, item, wear_stage), True)
    return sell_cent, discount, valuation.effective_sell(sell_cent, discount)


def _gold_out_float(
    universe: Universe, item: probability.GoldItem, avg_norm: float
) -> tuple[float | None, str | None]:
    """`outFloat_o` und Wear-Stufe eines Gold-Outcomes (2.3).

    Ohne Float-Range oder ohne Stammdaten ist beides `None` (`float_unknown`, 2.3 v7.1;
    Festlegungen 17/21): es wird nichts geschaetzt.
    """
    outcome = universe.gold_outcomes.get(item)
    if outcome is None or outcome.min_float is None or outcome.max_float is None:
        return None, None
    value = floatcalc.out_float(avg_norm, outcome.min_float, outcome.max_float)
    return value, wear.wear_from_float(value)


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


def _gold_prefilter_hitrate(
    universe: Universe,
    collection: str,
    c_lower_cent: int,
    hitrate_min: Fraction,
    avg_norm_max: float,
) -> bool:
    """Vorfilter aus 3.3 fuer den 5er (Festlegung 23): Anteil des `gold_pool` ueber C_lower.

    Der Pool ist gleichverteilt (A1), also zaehlt der Anteil der Pool-Items. Jedes Item mit
    Float-Range wird im schlechtesten zulaessigen Fall `min(avgNorm_max, 1)` bewertet, ein
    Item ohne Range wearlos; ein Item ohne Stammdaten oder ohne Preis zaehlt nie als Treffer.
    """
    pool = gold_pool_of(universe, collection)
    if not pool:
        return False
    worst_avg_norm = min(avg_norm_max, 1.0)
    hits = 0
    for item in pool:
        _, stage = _gold_out_float(universe, item, worst_avg_norm)
        _, _, effective = _effective_sell_for_gold(universe, item, stage)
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
                gold_item=None,
            )
        )
    return tuple(rows)


def _gold_outcome_rows(
    universe: Universe, target: _Target, avg_norm: float
) -> tuple[CandidateOutcome, ...]:
    """Outcome-Tabelle eines 5ers nach 2.1/2.3 (v7.1) mit `P(o) = P(k) / |Pool(k)|`.

    Der Pool ist der `gold_pool` der Input-Collection; alle Inputs stammen aus derselben
    Collection (Single-Collection). Items ohne Float-Range oder ohne Stammdaten bekommen
    `out_float = wear = None` und ihren wearlosen Preis (Festlegungen 17/21); `L(o)` traegt
    immer den Gold-Zuschlag (3.1). Sortiert nach `skin_id` (Festlegung 10).
    """
    probabilities = probability.gold_probabilities(
        [target.collection] * target.n, {target.collection: list(target.gold_pool)}, False
    )
    rows = []
    for item in target.gold_pool:
        out_float, stage = _gold_out_float(universe, item, avg_norm)
        sell_cent, discount, effective = _effective_sell_for_gold(universe, item, stage)
        rows.append(
            CandidateOutcome(
                skin_id=_gold_skin_id(item),
                out_float=out_float,
                wear=stage,
                prob=probabilities[item],
                sell_cent=sell_cent,
                discount=discount,
                effective_sell_cent=effective,
                gold_item=item,
            )
        )
    return tuple(sorted(rows, key=lambda row: row.skin_id))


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
    """Outcome-Pool fuer `rules.validate_contract` (2.4).

    Beim 5er bleibt er leer: der Outcome-Pool ist laut 2.1 der `gold_pool` der
    Input-Collection und wird nicht zusaetzlich uebergeben (`rules` lehnt das sonst mit
    `outcome_pool_gold` ab).
    """
    if target.contract_type == CONTRACT_GOLD:
        return []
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
    universe: Universe, request: SearchRequest, target: _Target, excluded: frozenset[str]
) -> tuple[Candidate, int | None] | None:
    """Ein Schleifenpunkt aus 3.3 zu Ende gerechnet: Wege, Inputs, Bewertung, Treffer-Test.

    `excluded` sind bereits vergebene Listing-IDs (3.5). `n = target.n` ist die Zahl der
    Inputs des Contract-Typs (10er oder 5er); die drei Wege, der Regel-Check aus 2.4 und der
    Treffer-Test aus 0.1 laufen in beiden Faellen gleich. Rueckgabe ist der Treffer und die
    Zahl der Kaeufe bei Weg A (fuer den Durchsatz je Skin), sonst `None`.
    """
    n = target.n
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

    if target.contract_type == CONTRACT_GOLD:
        outcomes = _gold_outcome_rows(universe, target, avg_norm)
    else:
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
        contract_type=target.contract_type,
        paper_trading_only=target.contract_type == CONTRACT_GOLD,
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
    """Festlegung 10: EV absteigend, dann `C_total`, Collection, Ziel-Wear, Weg.

    `WEAR_ANY` steht nicht in `wear.ORDER` und wird hinter alle echten Wear-Stufen sortiert
    (Festlegung 19), damit die Reihenfolge auch mit wearunabhaengigen Zielen deterministisch
    bleibt.
    """
    order = list(wear.ORDER)
    wear_rank = (
        order.index(candidate.target_wear) if candidate.target_wear in order else len(order)
    )
    return (
        -candidate.valuation.ev_exact,
        candidate.valuation.c_total_cent,
        candidate.collection,
        wear_rank,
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


def _target_wears(request: SearchRequest) -> tuple[str, ...]:
    """Ziel-Wear-Stufen der Suche: `target_wears` aus params, sonst die Wahl des Nutzers."""
    p = _params()
    return (
        tuple(str(w) for w in p["target_wears"])
        if request.target_wears is None
        else tuple(request.target_wears)
    )


def _standard_targets(
    universe: Universe, request: SearchRequest, wears: Sequence[str]
) -> list[_Target]:
    """Schleifenpunkte des 10ers aus 3.3, die C_lower, Vorfilter und `C_max` ueberstehen."""
    p = _params()
    n = int(p["n_inputs_standard"])
    order = [str(entry) for entry in p["rarity_order"]]
    limit = order.index(str(p["rarity_max_standard_input"]))
    stages = order[: limit + 1]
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
                            n=n,
                            contract_type=CONTRACT_STANDARD,
                        )
                    )
    return targets


def _gold_stages(
    outcome: GoldOutcome | None, wears: Sequence[str]
) -> list[tuple[str, str | None, float]]:
    """Die Ziel-Zeilen `(target_wear, Preis-Wear, avgNorm_max)` eines Pool-Items (3.3).

    Mit Float-Range wie im 10er je Ziel-Wear (`avgNorm_max` aus `target_upper(w)`); ohne
    Range genau eine wearunabhaengige Zeile mit `WEAR_ANY`, Preis-Wear `None` und
    `avg_norm_max = 1.0` - der strukturellen Obergrenze von `norm`, weil ohne Range kein
    Float-Budget existiert (Festlegung 18). Ohne Stammdaten gibt es keine Ziel-Zeile
    (Festlegung 21).
    """
    if outcome is None:
        return []
    if outcome.min_float is None or outcome.max_float is None:
        return [(WEAR_ANY, None, 1.0)]
    return [
        (
            str(target_wear),
            str(target_wear),
            floatcalc.avg_norm_max(
                wear.target_upper(str(target_wear)), outcome.min_float, outcome.max_float
            ),
        )
        for target_wear in wears
    ]


def _gold_targets(
    universe: Universe, request: SearchRequest, wears: Sequence[str]
) -> list[_Target]:
    """Schleifenpunkte des 5ers aus 3.3 mit `n = n_inputs_gold` (2.1, A1/A2).

    Je Collection mit nicht leerem `gold_pool`: Vorstufe `rarity_gold_input`, Pool
    `gold_pool_of`. Ziel ist jedes Pool-Item mit bekannten Stammdaten und `sell(o) > 0` in
    der Ziel-Wear; `C_lower`, Vorfilter und die `C_max`-Pruefung laufen wie im 10er.
    """
    p = _params()
    n = int(p["n_inputs_gold"])
    prev_rarity = str(p["rarity_gold_input"])
    targets = []
    for collection in sorted({skin.collection for skin in universe.skins.values()}):
        pool = gold_pool_of(universe, collection)
        input_skins = tuple(outcomes_of(universe, collection, prev_rarity))
        if not pool or not input_skins:
            continue
        low = c_lower(universe, collection, prev_rarity, n)
        if low is None or low > request.c_max_cent:
            continue
        for item in pool:
            for target_wear, price_wear, budget in _gold_stages(
                universe.gold_outcomes.get(item), wears
            ):
                if budget <= 0:
                    continue
                if sell_for_gold(universe, item, price_wear) <= 0:
                    continue
                if not _gold_prefilter_hitrate(
                    universe, collection, low, request.hitrate_min, budget
                ):
                    continue
                targets.append(
                    _Target(
                        collection=collection,
                        prev_rarity=prev_rarity,
                        target_wear=target_wear,
                        target_skin_id=_gold_skin_id(item),
                        avg_norm_max=budget,
                        input_skins=input_skins,
                        pool=(),
                        n=n,
                        contract_type=CONTRACT_GOLD,
                        gold_pool=pool,
                        gold_target=item,
                    )
                )
    return targets


def _targets(universe: Universe, request: SearchRequest) -> list[_Target]:
    """Alle Schleifenpunkte aus 3.3: erst die 10er-Ziele, dann die 5er-Ziele (12b).

    Der 5er-Pfad entfaellt ganz, wenn `request.include_gold` nicht gesetzt ist.
    """
    wears = _target_wears(request)
    targets = _standard_targets(universe, request, wears)
    if request.include_gold:
        targets += _gold_targets(universe, request, wears)
    return targets


def search(universe: Universe, request: SearchRequest) -> SearchResult:
    """Kandidatensuche nach 3.3 mit exklusiver Zuordnung nach 3.5.

    Erst wird jeder Schleifenpunkt aus 3.3 gerechnet und dem Treffer-Test aus 0.1
    unterzogen, dann werden die Listings in EV-Reihenfolge vergeben; wer ein Listing
    verliert, wird ohne die vergebenen Listings neu gerechnet (neuer Weg, neuer Treffer-Test)
    oder faellt heraus (Festlegung 11). 10er- und 5er-Kandidaten stehen dabei in derselben
    Reihenfolge und teilen sich denselben Listing-Vorrat (Festlegung 25).
    """
    built = []
    for target in _targets(universe, request):
        result = _build_candidate(universe, request, target, frozenset())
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
        again = _build_candidate(universe, request, item.target, frozenset(assigned))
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
