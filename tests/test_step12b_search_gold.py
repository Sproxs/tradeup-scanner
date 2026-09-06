"""Schritt 12b - Gate-Test 5er-Gold-Pfad der Kandidatensuche.

Spezifikation: docs/PLAN.md 2.1 (5er), 2.3 in Version 7.1 (Absatz "Outcomes ohne
Float-Range"), 3.1 (Gold-Abschlag), 3.3, 3.5, 2.4, Anhang A (A1, A2),
Aenderungsprotokoll v7 -> v7.1 Nr. 19.

Gate laut docs/TASKS.md Zeile 20: "Mini-Universum mit 5er-Contract: Vanilla-Outcome mit
`sell` ohne Wear, `outFloat` = `float_unknown`, Summe P exakt 1, Gold-Abschlag L; nur
Paper-Trading (A1)". Das Universum steht in `_gold_universe()`, das Ergebnis ist unten von
Hand vorgerechnet.

Plan-Wortlaut, der hier geprueft wird
=====================================

2.1 "Wahrscheinlichkeiten":

    5er:   P(k) = Inputs aus k / 5;    Pool(k) = gold_pool(k), bei StatTrak nur
           is_glove = false
           P(o in k) = P(k) / |Pool(k)|

    "A1: Gleichverteilung im Gold-Pool ueber alle (model, finish), keine Zwischenstufe. Bis
    verifiziert: 5er-Pfad nur im Paper-Trading."
    "A2: 5er-Input aus Collection ohne Gold-Pool -> Engine lehnt ab."

2.3 "Outcomes ohne Float-Range (Vanilla-Messer im Gold-Pool)": "Diese Items haben keinen
Float und genau einen Marktpreis. `sell(o)` wird ohne Wear-Stufe aus `pricehistory` bzw.
`priceoverview` des Items bestimmt (Market-Hash-Name ohne Wear-Suffix, z. B. `Bayonet`);
`outFloat_o` entfaellt und wird als `float_unknown` angezeigt. Liquiditaetsregel,
`steam_max_price` und der Gold-Abschlag `L(o)` gelten unveraendert."

3.1 "Liquiditaetsabschlag L(o)": "Volumen/30 d >= 100 -> 0.00; 30-99 -> 0.05; 10-29 -> 0.15;
< 10 -> sell = 0. Gold-Outputs zusaetzlich +0.10, bis >= 10 verkaufte Gold-Outputs im Log."

2.4 "Regeln": "n = 10 gleiche Rarity <= Classified | n = 5 alle Covert | ... | 5er: jede
Input-Collection mit `gold_pool` (A2)".

3.3 "Kandidatensuche - Algorithmus" (Vorfilter, C_lower, Wege, Treffer-Test) wie im 10er,
nur mit `n = n_inputs_gold`.

Umfang und Ausschluesse (Teamleiter-Entscheidung, verbindlich)
==============================================================

Erweiterung von `src/tradeup/search.py` um den 5er-Gold-Pfad, rueckwaertskompatibel: alle
neuen Felder haben Defaults, `search()` liefert fuer ein Universum ohne Gold-Daten dasselbe
Ergebnis wie in Schritt 12 (Regression: `tests/test_step12_search.py` bleibt unveraendert
gruen, zusaetzlich `test_step12b_standard_candidate_is_unchanged_by_the_gold_path`).

NICHT Teil dieses Schritts: StatTrak-5er (und damit der Handschuh-Filter aus 2.1),
`phase_variant` von Gold-Finishes (Plan-Luecke 1.1/2.4, bekannt), 9/1 und 8/2.
A1 gilt: jeder Gold-Kandidat traegt `paper_trading_only = True`.

Datenmodell-Erweiterung (Teamleiter-Entscheidung 1)
===================================================

    GoldOutcome(item: probability.GoldItem, min_float: str | None, max_float: str | None,
        phase_variant: str)
        Ein Finish des Gold-Pools mit oder ohne Float-Range; Vanilla: beide `None`.
    Universe.gold_outcomes: Mapping[GoldItem, GoldOutcome] = {}
    Universe.gold_prices: Mapping[tuple[GoldItem, str | None], PriceInfo] = {}
        Schluessel `(item, wear)`; fuer Outcomes ohne Range ist der Wear-Schluessel `None`
        (genau ein Preis, 2.3 v7.1). Die Pool-Zugehoerigkeit kommt weiter aus
        `Universe.collections[c].gold_pool` (rules.CollectionInfo).
    SearchRequest.include_gold: bool = True
    CandidateOutcome.out_float: float | None, .wear: str | None
        `None` = `float_unknown` (2.3 v7.1), nur bei Outcomes ohne Float-Range.
    CandidateOutcome.gold_item: GoldItem | None = None
        `skin_id` eines Gold-Outcomes ist "<model> | <finish>".
    Candidate.contract_type: str = rules.CONTRACT_STANDARD   ("standard" | "gold")
    Candidate.paper_trading_only: bool = False               (True bei jedem 5er, A1)
    WEAR_ANY = "any"    Ziel-Wear eines wearunabhaengigen Ziels (Festlegung 2)
    sell_for_gold(universe, item, wear: str | None) -> int
    gold_pool_of(universe, collection) -> tuple[GoldItem, ...]
    schema.to_search_gold_outcomes(schema) -> dict[GoldItem, GoldOutcome]
        Adapter neben `schema.to_search_skins` (Schritt 7); Platzierung siehe Festlegung 7.

Algorithmus 5er (Teamleiter-Entscheidung 2)
===========================================

Je Collection c mit nicht leerem `gold_pool` und `request.include_gold`: Vorstufe =
`rarity_gold_input`, `n = n_inputs_gold`, Pool = `gold_pool_of(universe, c)`. Ziel ist jedes
Pool-Item o mit `sell(o) > 0`; mit Float-Range wie im 10er je Ziel-Wear (`avgNorm_max` aus
`target_upper(w)`), ohne Float-Range wearunabhaengig mit `avg_norm_max = 1.0` und
`target_wear = WEAR_ANY`. `C_lower`, Vorfilter, `C_max`, die drei Wege und der Treffer-Test
laufen wie im 10er, nur mit `n = 5`. `P(o)` kommt aus
`probability.gold_probabilities([c] * n, {c: pool}, is_stattrak=False)`.
`rules.validate_contract` bekommt 5 `InputItem` der Rarity `rarity_gold_input`,
`outcome_pool = ()` (2.1: der Outcome-Pool eines 5ers ist der `gold_pool`) und
`universe.collections`. Die exklusive Zuordnung aus 3.5 laeuft gemeinsam ueber 10er- und
5er-Kandidaten.

Festlegungen, die der Plan offen laesst (pessimistisch bzw. deterministisch, CLAUDE.md)
=======================================================================================

1. Ein Outcome ohne Float-Range ist wearunabhaengig: `sell(o)` kommt aus
   `gold_prices[(o, None)]`, `out_float` und `wear` sind `None` (= `float_unknown`, 2.3
   v7.1). Es gibt keinen Ersatzwert und keine geratene Wear-Stufe.
2. Ein wearunabhaengiges Ziel wird genau einmal je Collection aufgezaehlt, nicht je
   Ziel-Wear: `target_wear = WEAR_ANY = "any"`, `avg_norm_max = 1.0` (jedes Input-Float ist
   zulaessig, weil kein Float-Budget existiert). Wuerde es je Ziel-Wear aufgezaehlt,
   entstuenden zwei identische Kandidaten, die sich nach 3.5 gegenseitig die Listings
   wegnehmen.
3. `WEAR_ANY` steht nicht in `wear.ORDER`; die Sortierung aus 3.5/Festlegung 10 (Schritt 12)
   muss es trotzdem einordnen. Getestet wird nur, dass die Suche mit einem
   wearunabhaengigen Kandidaten nicht abbricht und nach EV absteigend sortiert.
4. Der optionale Ziel-Wear-Filter des Nutzerflusses ("optional: Ziel-Wear") kann ein
   wearunabhaengiges Ziel nicht treffen: es hat keine Wear-Stufe. Es bleibt deshalb auch bei
   eingeschraenktem `target_wears` in der Suche.
5. Ein Item im `gold_pool`, zu dem `gold_outcomes` nichts weiss, bleibt in der
   Wahrscheinlichkeit (2.1: `P(k) / |Pool(k)|` zaehlt den ganzen Pool), bekommt aber
   `sell = 0`, `out_float = None`, `wear = None`. Pessimistisch: unbekannte Stammdaten
   erhoehen nie den EV, verkleinern aber die Chance je Contract.
6. `L(o)` kommt fuer jedes Gold-Outcome aus `valuation.liquidity_discount(volume, True)`;
   der Gold-Zuschlag `gold_extra_discount` gilt fuer jedes Item des Gold-Pools, auch fuer
   Vanilla-Messer (3.1: "Gold-Outputs zusaetzlich +0.10"). Ohne Preiseintrag ist das
   Volumen 0 -> `L = 1` und `sell = 0`.
7. Der Adapter `to_search_gold_outcomes` liegt neben `to_search_skins` in
   `src/tradeup/schema/loader.py` (gleiche Richtung der Abhaengigkeit: schema kennt search,
   search kennt schema nicht). Offene Frage an den Leiter, siehe Bericht.
8. `gold_pool_of` gibt fuer eine unbekannte Collection `()` zurueck - wie `outcomes_of` fuer
   eine unbekannte Collection `[]` liefert; abgelehnt wird der 5er dann in
   `rules.validate_contract` ueber `gold_pool_missing` (A2).

Zahlen und Typen
================

Sollwerte aus params.yaml (n, Gold-Zuschlag, Liquiditaetsschwellen, HR_min, Wear-Grenzen,
eps, Rarity-Leiter, Ziel-Wears) werden aus `params.load()` abgeleitet und stehen nicht als
Literal. Die Daten der Mini-Universen (Preise, Floats, Listing-Preise, Volumina) sind
Testdaten und stehen als Literal. Die Ergebnisse der Handrechnung (52175, 46957, 26088,
23479, 10436, 8870, 78261, 70434, 10010, ...) stehen als Literal, weil genau sie geprueft
werden; `test_step12b_reference_values_of_the_hand_calculation` haengt sie an `fees` und
`valuation` und schlaegt fehl, sobald eine Gebuehren- oder Abschlagsregel sich aendert.

Geld ist Cent als `int`, Wahrscheinlichkeiten/ROI/HitRate/Abschlaege sind `Fraction`,
Floats sind Originaltext als `str` und werden erst in der Engine zu float64 (CLAUDE.md).

Handrechnung 1 - Gate-Universum `_gold_universe()`
==================================================

Collection K1, Vorstufe `covert` (= `rarity_gold_input`), n = 5 (= `n_inputs_gold`).

    Covert-Skins (Inputs):  cv1 .. cv6, Range [0.00, 1.00]
    gold_pool von K1 (3 Eintraege, A1 gleichverteilt):
        V = ("Karambit", "Vanilla", False)      ohne Float-Range   -> "Karambit | Vanilla"
        F = ("Karambit", "Fade", False)         [0.00, 0.50]       -> "Karambit | Fade"
        G = ("Sport Gloves", "Vice", True)      [0.06, 0.80]       -> "Sport Gloves | Vice"

    gold_prices (P25, Volumen/30 d):
        (V, None) 60000 ct, 120   -> sell = net(60000) = 52175, L = 0.00 + 0.10 = 0.10
                                     -> effektiv floor(52175 x 0.9) = 46957
        (F, FT)   30000 ct, 120   -> sell = net(30000) = 26088, L = 0.10 -> 23479
        (F, BS)   30000 ct, 120   -> dito (nur fuer den Vorfilter bei avgNorm 1.0 gebraucht)
        (G, WW)   12000 ct,  30   -> sell = net(12000) = 10436, L = 0.05 + 0.10 = 0.15
                                     -> effektiv floor(10436 x 0.85) = 8870
        (G, BS)   12000 ct,  30   -> dito
    Kein FN- oder MW-Preis fuer F und G: nach 3.3 ist nur ein Outcome mit `sell(o) > 0` in
    der Ziel-Wear ein Ziel, also ist V das einzige Ziel dieses Universums.

    Steam-Listings der Vorstufe:
        g00..g05  cv1..cv6, Float "0.50", Preise 2000..2005   (norm 0.50)
        gx        cv1,      ohne Float,   Preis  500          -> nie ein Input (1.3)
    Keine CSFloat-Listings, keine Buy Orders.

    C_lower = 5 x 500 = 2500        (gx zaehlt fuer die Preisuntergrenze, Schritt 12/5)
    Ziel V: wearunabhaengig, target_wear = WEAR_ANY, avgNorm_max = 1.0
    Vorfilter bei avgNorm 1.0: V 46957 > 2500 ok; F -> outFloat 0.50 -> BS -> 23479 ok;
                               G -> outFloat 0.80 -> BS -> 8870 ok    -> 3/3 >= HR_min
    B1: 5 guenstigste zulaessige Listings = g00..g04 -> C_in = 2000+2001+2002+2003+2004
        = 10010 ct, churn 0, T = 0; B2 und A fehlen mangels Daten.
    avgNorm = 0.50
        V: kein Float, kein Wear     -> sell 52175, L 1/10  -> 46957
        F: outFloat 0.25 -> FT       -> sell 26088, L 1/10  -> 23479
        G: outFloat 0.43 -> WW       -> sell 10436, L 3/20  -> 8870
    P(V) = P(F) = P(G) = 1/3, Summe exakt 1
    EV      = (46957 + 23479 + 8870) / 3 = 79306/3 = 26435.33 ct -> ev_cent 26435
    C_total = 10010 ct
    ROI     = 79306/3 / 10010 - 1 = 49276/30030 = +1.641...
    HitRate = 2/3 (46957 und 23479 liegen ueber 10010, 8870 nicht)
    Treffer bei C_max = 20000 ct und HR_min 1/2: ja, genau ein Kandidat, Weg B1,
    contract_type "gold", paper_trading_only True.

Handrechnung 2 - `_gold_universe(listing_float="0.90")` (Ziel Vanilla, hohe Floats)
==================================================================================

Wie oben, nur haben die Listings Float "0.90". Weil V kein Float-Budget hat (avgNorm_max
1.0), bleiben sie zulaessig: C_in 10010, avgNorm 0.90.
    F: outFloat 0.45 -> BS -> 26088, L 1/10 -> 23479
    G: outFloat 0.726 -> BS -> 10436, L 3/20 -> 8870
EV, ROI und HitRate sind identisch zu Handrechnung 1.

Handrechnung 3 - `_gold_fade_universe()` (Ziel mit Float-Range)
===============================================================

Collection K2, Covert-Skins cw1..cw6 [0.00, 1.00].

    gold_pool: V ohne Range | F [0.00, 0.08] | G [0.14, 0.90]
    gold_prices: (F, FN) 90000 ct, 120 -> net = 78261, L 1/10 -> 70434
                 (G, BS) 30000 ct, 120 -> net = 26088, L 1/10 -> 23479
                 (V, None) nur, wenn `vanilla_price` gesetzt ist
    Listings: h00..h04  cw1..cw5, Float "0.80", Preise 3000..3004   (norm 0.80)
              h90, h91  cw6,      Float "0.99", Preise 1000, 1001   (norm 0.99)
              h10..h14  cw1..cw5, Float "0.80", Preise 4000..4004   (nur mit `spares`)

    C_lower = 5 x 1000 = 5000
    Ziel F in FN: avgNorm_max = (0.0699 - 0.00) / 0.08 = 0.87375
        -> h90/h91 (norm 0.99) sind unzulaessig, obwohl sie die guenstigsten sind
        -> B1 = h00..h04, C_in = 15010 ct, avgNorm = 0.80
    Vorfilter bei 0.87375: F -> 0.0699 -> FN -> 70434 > 5000 ok;
                           G -> 0.80405 -> BS -> 23479 ok; V ohne Preis 0 -> 2/3 >= 1/2
    Outcomes: V sell 0 (kein Preis -> Volumen 0 -> L = 1), F 0.064 -> FN -> 70434,
              G 0.748 -> BS -> 23479;  P je 1/3
    EV      = (0 + 70434 + 23479) / 3 = 93913/3 = 31304.33 -> ev_cent 31304
    C_total = 15010, ROI = 93913/45030 - 1 = 48883/45030, HitRate 2/3

Handrechnung 4 - `_gold_fade_universe(vanilla_price=60000, spares=True)` (3.5)
==============================================================================

Jetzt ist V bepreist (60000 ct, 120) und damit ein zweites Ziel (wearunabhaengig,
avgNorm_max 1.0, jedes Listing zulaessig).

    Kandidat F (Ziel F/FN): h00..h04, C_in 15010, avgNorm 0.80
        -> V 46957, F 70434, G 23479 -> EV = 140870/3 = 46956.67, HitRate 1
    Kandidat V (Ziel V/WEAR_ANY): 5 guenstigste = h90, h91, h00, h01, h02,
        C_in = 1000+1001+3000+3001+3002 = 11004, avgNorm = (0.99+0.99+0.80x3)/5 = 0.876
        -> F outFloat 0.07008 -> MW -> kein MW-Preis -> sell 0
        -> G outFloat 0.80576 -> BS -> 23479;  V 46957
        -> EV = 70436/3 = 23478.67, HitRate 2/3
    F hat das hoehere EV und bekommt h00..h04; V rechnet neu ohne h00..h04:
        mit `spares`: h90, h91, h10, h11, h12 -> C_in = 1000+1001+4000+4001+4002 = 14004,
                      avgNorm 0.876, EV 70436/3, C_total 14004,
                      ROI = 70436/42012 - 1 = 28424/42012 = 7106/10503,
                      HitRate 2/3 -> Treffer, shared_listing_ids = {h00, h01, h02}
        ohne `spares`: nur h90, h91 uebrig -> weniger als 5 -> V faellt heraus

Handrechnung 5 - `_gold_way_a_universe()` (Weg A, 3.2)
======================================================

Collection K3, Covert-Skin cy1 [0.00, 1.00], Gold-Pool und Preise wie in Handrechnung 1
(nur die BS-Preise, weil avgNorm 1.0 jedes Finish in BS schiebt).

    Steam-Listings: 3 x cy1, Float "0.50", 2500 ct   -> weniger als 5 -> B1 faellt weg
    Buy Order:      cy1, 2000 ct, V_tag = 200
    C_lower = 5 x 2000 = 10000
    Ziel V (wearunabhaengig): Float-Budget je Slot = avgNorm_max = 1.0
        p        = p_uniform(1.0) x p_pessimism = 1 x 0.5 = 0.5
        Kaeufe   = ceil(5 / 0.5) = 10;  Rejects = 5
        Verlust je Reject = 2000 - net(2000) = 2000 - 1739 = 261 ct
        churn    = 5 x 261 = 1305 ct;  C_in = 5 x 2000 = 10000 ct;  C_total = 11305 ct
        T        = 10 / 200 = 1/20 Tag <= t_max_days_way_a
    avgNorm = min(1.0, 1.0) = 1.0 -> F 0.50 -> BS 23479, G 0.80 -> BS 8870, V 46957
    EV = 79306/3 = 26435.33, HitRate 2/3, Status "geplant",
    way_a_throughput_by_skin = {"cy1": 10}

Handrechnung 6 - `_gold_universe(extra_pool_item=True)` (Festlegung 5)
======================================================================

Der Pool bekommt einen vierten Eintrag U = ("Butterfly Knife", "Slaughter", False), zu dem
`gold_outcomes` nichts weiss und zu dem es keinen Preis gibt.

    P je 1/4, Summe exakt 1;  U: out_float None, wear None, sell 0, L = 1
    Vorfilter bei 1.0: V, F, G ueber C_lower 2500, U nicht -> 3/4 >= 1/2
    EV = (46957 + 23479 + 8870 + 0) / 4 = 79306/4 = 19826.5 -> ev_cent 19826
    C_total 10010, HitRate 2/4 = 1/2 >= HR_min, ROI = 79306/40040 - 1 = 39266/40040

Handrechnung 7 - `_standard_universe()` (10er-Regression, Schritt 12)
=====================================================================

Collection C1: in1/in2 auf `rarity_max_standard_input` - 1, out1 [0.00, 1.00] und
out2 [0.00, 0.50] eine Stufe darueber; Listings s00..s09 auf in1, Float "0.05",
Preise 100..109; (out1, FN) 5000 ct/120 -> 4349, (out2, FN) 3000 ct/9 -> 0.
C_lower = 10 x 100 = 1000, Vorfilter 1/2, B1 C_in = 1045, avgNorm 0.05,
EV = 4349/2, ROI = 2259/2090, HitRate 1/2 - die Werte aus Schritt 12.
"""
from __future__ import annotations

import math
from fractions import Fraction
from pathlib import Path

import pytest

from tradeup import (
    fees,
    floatcalc,
    params,
    probability,
    procurement,
    rules,
    schema,
    search,
    valuation,
    wear,
)

_P = params.load()
_N_GOLD = int(_P["n_inputs_gold"])
_N_STANDARD = int(_P["n_inputs_standard"])
_HR_MIN = Fraction(str(_P["hitrate_min_default"]))
_PHASE_NONE = str(_P["phase_variant_none"])
_ORDER = [str(r) for r in _P["rarity_order"]]
_COVERT = str(_P["rarity_gold_input"])
_STD_OUT_RARITY = str(_P["rarity_max_standard_input"])
_STD_IN_RARITY = _ORDER[_ORDER.index(_STD_OUT_RARITY) - 1]
_FN, _MW = wear.ORDER[0], wear.ORDER[1]
_FT, _WW, _BS = wear.ORDER[2], wear.ORDER[3], wear.ORDER[4]

# Volumina aus den Schwellen von params abgeleitet, nicht geraten.
_THRESHOLDS = sorted((int(key[2:]) for key in _P["liquidity_discount"]), reverse=True)
_VOL_LIQUID = _THRESHOLDS[0] + 20            # oberste Schwelle -> Basisabschlag 0.00
_VOL_MEDIUM = _THRESHOLDS[1]                 # mittlere Schwelle -> Basisabschlag 0.05
_VOL_ILLIQUID = int(_P["n_sales_min"]) - 1   # unter n_sales_min -> sell = 0

_GOLD_EXTRA = Fraction(str(_P["gold_extra_discount"]))
_L_GOLD_LIQUID = Fraction(1, 10)   # 0.00 + gold_extra_discount
_L_GOLD_MEDIUM = Fraction(3, 20)   # 0.05 + gold_extra_discount
_L_NONE = Fraction(1)              # kein Preiseintrag -> Volumen 0 -> voller Abschlag

# Gold-Pool-Eintraege (model, finish, is_glove) nach PLAN.md 1.1.
_V = ("Karambit", "Vanilla", False)
_F = ("Karambit", "Fade", False)
_G = ("Sport Gloves", "Vice", True)
_U = ("Butterfly Knife", "Slaughter", False)

_K1, _K2, _K3, _C1 = "K1", "K2", "K3", "C1"
_C_MAX = 20000
_C_MAX_BIG = 30000

# Handrechnung (siehe Docstring); im Referenz-Test an fees/valuation geknuepft.
_SELL_V = 52175        # net(60000)
_SELL_F = 26088        # net(30000)
_SELL_G = 10436        # net(12000)
_SELL_F_FN = 78261     # net(90000)
_EFF_V = 46957         # floor(52175 x 9/10)
_EFF_F = 23479         # floor(26088 x 9/10)
_EFF_G = 8870          # floor(10436 x 17/20)
_EFF_F_FN = 70434      # floor(78261 x 9/10)
_C_IN_GATE = 10010
_EV_GATE = Fraction(_EFF_V + _EFF_F + _EFF_G, 3)            # 79306/3
_EV_FADE = Fraction(_EFF_F_FN + _EFF_F, 3)                  # 93913/3
_EV_FADE_WITH_V = Fraction(_EFF_V + _EFF_F_FN + _EFF_F, 3)  # 140870/3
_EV_VANILLA_MIX = Fraction(_EFF_V + _EFF_F, 3)              # 70436/3
_SELL_STD_FN = 4349    # net(5000), Schritt 12
_C_IN_STD = 1045       # 100 + ... + 109


# --------------------------------------------------------------------------------------
# Bausteine der Universen
# --------------------------------------------------------------------------------------


def _skin(skin_id, collection, rarity, min_float, max_float, phase_variant=_PHASE_NONE):
    return search.Skin(
        skin_id=skin_id,
        name=f"Skin {skin_id}",
        collection=collection,
        rarity=rarity,
        min_float=min_float,
        max_float=max_float,
        phase_variant=phase_variant,
    )


def _price(p25_cent, volume_30d, highest_buy_order_cent=None):
    return search.PriceInfo(
        p25_cent=p25_cent,
        volume_30d=volume_30d,
        highest_buy_order_cent=highest_buy_order_cent,
    )


def _steam(listing_id, skin_id, price_cent, float_text):
    return search.SteamListing(
        listing_id=listing_id, skin_id=skin_id, price_cent=price_cent, float_text=float_text
    )


def _order_info(skin_id, order_price_cent, v_per_day):
    return search.BuyOrderInfo(
        skin_id=skin_id, order_price_cent=order_price_cent, v_per_day=v_per_day
    )


def _gold_outcome(item, min_float=None, max_float=None):
    return search.GoldOutcome(
        item=item, min_float=min_float, max_float=max_float, phase_variant=_PHASE_NONE
    )


def _gold_skin_id(item):
    """Anzeige-Id eines Gold-Outcomes: "<model> | <finish>" (Teamleiter-Entscheidung 1)."""
    return f"{item[0]} | {item[1]}"


def _universe(
    skins,
    prices,
    steam_listings=(),
    gold_pools=None,
    gold_outcomes=(),
    gold_prices=None,
    buy_orders=(),
    csfloat_listings=(),
    r=None,
):
    pools = dict(gold_pools or {})
    collections = {
        skin.collection: rules.CollectionInfo(
            collection_id=skin.collection, gold_pool=tuple(pools.get(skin.collection, ()))
        )
        for skin in skins
    }
    return search.Universe(
        skins={skin.skin_id: skin for skin in skins},
        collections=collections,
        prices=dict(prices),
        steam_listings=tuple(steam_listings),
        csfloat_listings=tuple(csfloat_listings),
        buy_orders=tuple(buy_orders),
        r=procurement.default_r() if r is None else r,
        gold_outcomes={o.item: o for o in gold_outcomes},
        gold_prices=dict(gold_prices or {}),
    )


def _request(c_max_cent=_C_MAX, hitrate_min=_HR_MIN, target_wears=None, include_gold=True):
    return search.SearchRequest(
        c_max_cent=c_max_cent,
        hitrate_min=hitrate_min,
        target_wears=target_wears,
        include_gold=include_gold,
    )


def _only(result):
    assert len(result.candidates) == 1, [
        (c.contract_type, c.target_skin_id, c.target_wear) for c in result.candidates
    ]
    return result.candidates[0]


def _row(candidate, item):
    rows = [o for o in candidate.outcomes if o.gold_item == item]
    assert len(rows) == 1, [o.skin_id for o in candidate.outcomes]
    return rows[0]


def _patch_params(monkeypatch, patched):
    monkeypatch.setattr(search, "_params", lambda: patched, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: patched)


# --------------------------------------------------------------------------------------
# Die Universen der Handrechnungen
# --------------------------------------------------------------------------------------


def _gold_universe(listing_float="0.50", listing_count=6, extra_pool_item=False, with_pool=True):
    """Handrechnung 1/2/6: Ziel ist das Vanilla-Messer (Outcome ohne Float-Range)."""
    skins = [_skin(f"cv{i}", _K1, _COVERT, "0.00", "1.00") for i in range(1, 7)]
    pool = [_V, _F, _G] + ([_U] if extra_pool_item else [])
    outcomes = [
        _gold_outcome(_V),
        _gold_outcome(_F, "0.00", "0.50"),
        _gold_outcome(_G, "0.06", "0.80"),
    ]
    gold_prices = {
        (_V, None): _price(60000, _VOL_LIQUID),
        (_F, _FT): _price(30000, _VOL_LIQUID),
        (_F, _BS): _price(30000, _VOL_LIQUID),
        (_G, _WW): _price(12000, _VOL_MEDIUM),
        (_G, _BS): _price(12000, _VOL_MEDIUM),
    }
    steam = [
        _steam(f"g{i:02d}", f"cv{i + 1}", 2000 + i, listing_float) for i in range(listing_count)
    ]
    steam.append(_steam("gx", "cv1", 500, None))
    return _universe(
        skins,
        {},
        steam,
        gold_pools={_K1: tuple(pool)} if with_pool else {},
        gold_outcomes=outcomes,
        gold_prices=gold_prices,
    )


def _gold_fade_universe(vanilla_price=None, vanilla_volume=_VOL_LIQUID, spares=False):
    """Handrechnung 3/4: Ziel ist ein Gold-Outcome mit Float-Range (Fade in FN)."""
    skins = [_skin(f"cw{i}", _K2, _COVERT, "0.00", "1.00") for i in range(1, 7)]
    outcomes = [
        _gold_outcome(_V),
        _gold_outcome(_F, "0.00", "0.08"),
        _gold_outcome(_G, "0.14", "0.90"),
    ]
    gold_prices = {
        (_F, _FN): _price(90000, _VOL_LIQUID),
        (_G, _BS): _price(30000, _VOL_LIQUID),
    }
    if vanilla_price is not None:
        gold_prices[(_V, None)] = _price(vanilla_price, vanilla_volume)
    steam = [_steam(f"h{i:02d}", f"cw{i + 1}", 3000 + i, "0.80") for i in range(5)]
    steam += [_steam("h90", "cw6", 1000, "0.99"), _steam("h91", "cw6", 1001, "0.99")]
    if spares:
        steam += [_steam(f"h1{i}", f"cw{i + 1}", 4000 + i, "0.80") for i in range(5)]
    return _universe(
        skins,
        {},
        steam,
        gold_pools={_K2: (_V, _F, _G)},
        gold_outcomes=outcomes,
        gold_prices=gold_prices,
    )


def _gold_way_a_universe(v_per_day=Fraction(200)):
    """Handrechnung 5: zu wenige Listings fuer B1, aber eine Buy Order auf dem Covert-Skin."""
    skins = [_skin("cy1", _K3, _COVERT, "0.00", "1.00")]
    outcomes = [
        _gold_outcome(_V),
        _gold_outcome(_F, "0.00", "0.50"),
        _gold_outcome(_G, "0.06", "0.80"),
    ]
    gold_prices = {
        (_V, None): _price(60000, _VOL_LIQUID),
        (_F, _BS): _price(30000, _VOL_LIQUID),
        (_G, _BS): _price(12000, _VOL_MEDIUM),
    }
    steam = [_steam(f"k{i:02d}", "cy1", 2500, "0.50") for i in range(3)]
    return _universe(
        skins,
        {},
        steam,
        gold_pools={_K3: (_V, _F, _G)},
        gold_outcomes=outcomes,
        gold_prices=gold_prices,
        buy_orders=[_order_info("cy1", 2000, v_per_day)],
    )


def _standard_universe():
    """Handrechnung 7: der 10er aus Schritt 12, ohne jede Gold-Angabe."""
    skins = [
        _skin("in1", _C1, _STD_IN_RARITY, "0.00", "1.00"),
        _skin("in2", _C1, _STD_IN_RARITY, "0.00", "1.00"),
        _skin("out1", _C1, _STD_OUT_RARITY, "0.00", "1.00"),
        _skin("out2", _C1, _STD_OUT_RARITY, "0.00", "0.50"),
    ]
    prices = {
        ("out1", _FN): _price(5000, _VOL_LIQUID),
        ("out2", _FN): _price(3000, _VOL_ILLIQUID),
    }
    steam = [_steam(f"s{i:02d}", "in1", 100 + i, "0.05") for i in range(10)]
    return _universe(skins, prices, steam)


def _merged_universe():
    """10er-Collection C1 und Gold-Collection K1 in einem Universum (3.5 laeuft gemeinsam)."""
    std, gold = _standard_universe(), _gold_universe()
    return search.Universe(
        skins={**std.skins, **gold.skins},
        collections={**std.collections, **gold.collections},
        prices={**std.prices, **gold.prices},
        steam_listings=std.steam_listings + gold.steam_listings,
        csfloat_listings=(),
        buy_orders=(),
        r=std.r,
        gold_outcomes=gold.gold_outcomes,
        gold_prices=gold.gold_prices,
    )


def _gold_price_universe():
    """Kleines Universum nur fuer `sell_for_gold` (3.1, 2.3 v7.1)."""
    gold_prices = {
        (_V, None): _price(60000, _VOL_LIQUID),
        (_F, _FN): _price(None, _VOL_LIQUID, 30000),
        (_G, _FN): _price(60000, _VOL_ILLIQUID),
        (_U, None): _price(int(_P["steam_max_price"]) + 1, _VOL_LIQUID),
    }
    return _universe(
        [_skin("cv1", _K1, _COVERT, "0.00", "1.00")],
        {},
        gold_pools={_K1: (_V, _F, _G, _U)},
        gold_outcomes=[_gold_outcome(_V), _gold_outcome(_F, "0.00", "0.08")],
        gold_prices=gold_prices,
    )


# --------------------------------------------------------------------------------------
# Referenzwerte
# --------------------------------------------------------------------------------------


def test_step12b_reference_values_of_the_hand_calculation():
    """Haengt die Literale der Handrechnung an fees/valuation statt an eigene Konstanten."""
    assert _N_GOLD == 5, "die Handrechnung ist auf n_inputs_gold = 5 geschrieben"
    assert fees.net_from_buyer_price(60000) == _SELL_V
    assert fees.net_from_buyer_price(30000) == _SELL_F
    assert fees.net_from_buyer_price(12000) == _SELL_G
    assert fees.net_from_buyer_price(90000) == _SELL_F_FN
    assert fees.net_from_buyer_price(5000) == _SELL_STD_FN
    assert fees.net_from_buyer_price(2000) == 1739
    assert valuation.liquidity_discount(_VOL_LIQUID, True) == _L_GOLD_LIQUID
    assert valuation.liquidity_discount(_VOL_MEDIUM, True) == _L_GOLD_MEDIUM
    assert valuation.liquidity_discount(0, True) == _L_NONE
    assert valuation.liquidity_discount(_VOL_ILLIQUID, True) == _L_NONE
    for volume in (_VOL_LIQUID, _VOL_MEDIUM):
        # 3.1: "Gold-Outputs zusaetzlich +0.10"
        base = valuation.liquidity_discount(volume, False)
        assert valuation.liquidity_discount(volume, True) == base + _GOLD_EXTRA
    assert valuation.effective_sell(_SELL_V, _L_GOLD_LIQUID) == _EFF_V
    assert valuation.effective_sell(_SELL_F, _L_GOLD_LIQUID) == _EFF_F
    assert valuation.effective_sell(_SELL_G, _L_GOLD_MEDIUM) == _EFF_G
    assert valuation.effective_sell(_SELL_F_FN, _L_GOLD_LIQUID) == _EFF_F_FN
    assert valuation.sell_from_p25(60000, _VOL_ILLIQUID) == 0
    assert wear.target_upper(_FN) == 0.0699
    assert _COVERT == _ORDER[-1], "5er-Inputs sind die oberste Rarity-Stufe (2.4)"


# --------------------------------------------------------------------------------------
# API-Helfer
# --------------------------------------------------------------------------------------


def test_step12b_gold_pool_of_returns_the_pool_of_the_collection():
    """1.1/2.1: `Pool(k) = gold_pool(k)`; ohne Pool und unbekannt -> () (Festlegung 8)."""
    u = _gold_universe()
    assert search.gold_pool_of(u, _K1) == (_V, _F, _G)
    assert search.gold_pool_of(_standard_universe(), _C1) == ()
    assert search.gold_pool_of(u, "gibt-es-nicht") == ()
    assert search.gold_pool_of(_gold_universe(extra_pool_item=True), _K1) == (_V, _F, _G, _U)


def test_step12b_sell_for_gold_uses_p25_then_buy_order_then_zero():
    """2.3 v7.1 und 3.1: ein Preis ohne Wear fuer Outcomes ohne Range, sonst je Wear."""
    u = _gold_price_universe()
    assert search.sell_for_gold(u, _V, None) == _SELL_V
    assert search.sell_for_gold(u, _F, _FN) == _SELL_F
    assert search.sell_for_gold(u, _V, _FN) == 0      # kein Wear-Preis fuer ein Vanilla
    assert search.sell_for_gold(u, _F, None) == 0     # kein wearloser Preis fuer ein Finish
    assert search.sell_for_gold(u, _U, _FN) == 0      # kein Eintrag -> nie schaetzen


def test_step12b_sell_for_gold_is_zero_below_volume_and_above_steam_max_price():
    """0.1 Bed. 4 und 5 gelten unveraendert (2.3 v7.1: "Liquiditaetsregel ... unveraendert")."""
    u = _gold_price_universe()
    assert search.sell_for_gold(u, _G, _FN) == 0
    assert search.sell_for_gold(u, _U, None) == 0


def test_step12b_wear_any_is_no_wear_stage():
    """Festlegung 2: `WEAR_ANY` markiert ein wearunabhaengiges Ziel und ist keine Wear."""
    assert search.WEAR_ANY not in wear.ORDER
    assert search.CONTRACT_GOLD == rules.CONTRACT_GOLD
    assert search.CONTRACT_STANDARD == rules.CONTRACT_STANDARD


# --------------------------------------------------------------------------------------
# GATE (docs/TASKS.md Zeile 20)
# --------------------------------------------------------------------------------------


def test_step12b_single_gold_candidate_matches_the_hand_calculation():
    """Handrechnung 1: genau ein 5er-Kandidat (B1) mit den vorgerechneten Werten."""
    result = search.search(_gold_universe(), _request())
    c = _only(result)
    assert c.contract_type == rules.CONTRACT_GOLD
    assert c.collection == _K1
    assert c.target_wear == search.WEAR_ANY
    assert c.target_skin_id == _gold_skin_id(_V)
    assert (c.way, c.status) == ("B1", search.STATUS_EXACT)
    assert len(c.inputs) == _N_GOLD
    assert [i.listing_id for i in c.inputs] == [f"g{i:02d}" for i in range(5)]
    assert [i.price_cent for i in c.inputs] == [2000, 2001, 2002, 2003, 2004]
    assert all(i.marketplace == search.MARKET_STEAM for i in c.inputs)
    assert all(i.float_text == "0.50" for i in c.inputs)
    assert c.avg_norm == pytest.approx(0.50)
    assert c.avg_norm_max == 1.0
    assert c.float_budget_per_slot is None
    assert c.valuation.c_in_cent == _C_IN_GATE
    assert c.valuation.churn_cost_cent == 0
    assert c.valuation.c_total_cent == _C_IN_GATE
    assert c.valuation.ev_exact == _EV_GATE
    assert c.valuation.ev_cent == 26435
    assert c.valuation.roi == _EV_GATE / _C_IN_GATE - 1
    assert c.valuation.hitrate == Fraction(2, 3)
    assert c.t_days == Fraction(0)
    assert c.shared_listing_ids == frozenset()
    assert dict(result.way_a_throughput_by_skin) == {}


def test_step12b_gold_outcome_table_matches_the_hand_calculation():
    """2.1/2.3 v7.1: Summe P exakt 1, Vanilla ohne Wear, Gold-Abschlag auf jeder Zeile."""
    c = _only(search.search(_gold_universe(), _request()))
    assert [o.skin_id for o in c.outcomes] == [
        _gold_skin_id(_F),
        _gold_skin_id(_V),
        _gold_skin_id(_G),
    ]
    assert sum((o.prob for o in c.outcomes), Fraction(0)) == Fraction(1)
    assert all(o.prob == Fraction(1, 3) for o in c.outcomes)
    assert all(o.gold_item is not None for o in c.outcomes)

    vanilla = _row(c, _V)
    assert vanilla.out_float is None and vanilla.wear is None   # float_unknown (2.3 v7.1)
    assert vanilla.sell_cent == _SELL_V
    assert vanilla.discount == _L_GOLD_LIQUID
    assert vanilla.effective_sell_cent == _EFF_V

    fade = _row(c, _F)
    assert fade.out_float == pytest.approx(0.25) and fade.wear == _FT
    assert (fade.sell_cent, fade.discount, fade.effective_sell_cent) == (
        _SELL_F,
        _L_GOLD_LIQUID,
        _EFF_F,
    )

    gloves = _row(c, _G)
    assert gloves.out_float == pytest.approx(0.43) and gloves.wear == _WW
    assert (gloves.sell_cent, gloves.discount, gloves.effective_sell_cent) == (
        _SELL_G,
        _L_GOLD_MEDIUM,
        _EFF_G,
    )
    assert gloves.discount > _L_GOLD_LIQUID  # 3.1: Basisabschlag plus Gold-Zuschlag


def test_step12b_gold_candidate_is_paper_trading_only():
    """A1: "Bis verifiziert: 5er-Pfad nur im Paper-Trading"."""
    c = _only(search.search(_gold_universe(), _request()))
    assert c.paper_trading_only is True
    assert str(_P["verified"]["A1"]) == "", "A1 ist verifiziert - Festlegung neu pruefen"


def test_step12b_listing_without_float_is_never_a_gold_input():
    """1.3: gx ist mit 500 ct das guenstigste Listing, hat aber keinen aufgeloesten Float."""
    c = _only(search.search(_gold_universe(), _request()))
    assert "gx" not in {i.listing_id for i in c.inputs}
    assert c.valuation.c_in_cent == _C_IN_GATE


# --------------------------------------------------------------------------------------
# Outcomes ohne Float-Range (2.3 v7.1)
# --------------------------------------------------------------------------------------


def test_step12b_vanilla_without_price_keeps_its_probability_and_sells_for_zero():
    """Handrechnung 3: kein Preis -> sell 0, aber P(o) bleibt 1/3 (nie renormieren)."""
    c = _only(search.search(_gold_fade_universe(), _request()))
    vanilla = _row(c, _V)
    assert vanilla.prob == Fraction(1, 3)
    assert vanilla.sell_cent == 0
    assert vanilla.out_float is None and vanilla.wear is None
    assert vanilla.discount == _L_NONE
    assert vanilla.effective_sell_cent == 0
    assert sum((o.prob for o in c.outcomes), Fraction(0)) == Fraction(1)
    assert c.valuation.ev_exact == _EV_FADE
    assert _EV_FADE < _EV_FADE_WITH_V  # der fehlende Preis senkt den EV um eff(V)/3


def test_step12b_vanilla_below_n_sales_min_sells_for_zero():
    """3.1/2.3 v7.1: die Liquiditaetsregel gilt auch fuer ein Outcome ohne Wear."""
    u = _gold_fade_universe(vanilla_price=60000, vanilla_volume=_VOL_ILLIQUID)
    c = _only(search.search(u, _request()))
    vanilla = _row(c, _V)
    assert vanilla.sell_cent == 0
    assert vanilla.discount == _L_NONE
    assert c.valuation.ev_exact == _EV_FADE


def test_step12b_vanilla_target_allows_every_input_float():
    """Handrechnung 2: ohne Float-Range gibt es kein Float-Budget - `avgNorm_max = 1.0`."""
    c = _only(search.search(_gold_universe(listing_float="0.90"), _request()))
    assert c.target_wear == search.WEAR_ANY
    assert c.avg_norm_max == 1.0
    assert c.avg_norm == pytest.approx(0.90)
    assert [i.listing_id for i in c.inputs] == [f"g{i:02d}" for i in range(5)]
    assert c.valuation.c_in_cent == _C_IN_GATE
    assert c.valuation.ev_exact == _EV_GATE
    assert _row(c, _F).wear == _BS and _row(c, _G).wear == _BS


def test_step12b_wear_independent_target_survives_a_target_wear_filter():
    """Festlegung 4: ein Outcome ohne Wear-Stufe wird von einem Wear-Filter nicht getroffen."""
    c = _only(search.search(_gold_universe(), _request(target_wears=(_MW,))))
    assert c.target_wear == search.WEAR_ANY
    assert c.valuation.ev_exact == _EV_GATE


def test_step12b_pool_item_without_outcome_data_counts_in_probability():
    """Handrechnung 6/Festlegung 5: unbekanntes Pool-Item zaehlt in P(o), sell = 0."""
    c = _only(search.search(_gold_universe(extra_pool_item=True), _request()))
    assert len(c.outcomes) == 4
    assert sum((o.prob for o in c.outcomes), Fraction(0)) == Fraction(1)
    assert all(o.prob == Fraction(1, 4) for o in c.outcomes)
    unknown = _row(c, _U)
    assert unknown.skin_id == _gold_skin_id(_U)
    assert unknown.out_float is None and unknown.wear is None
    assert unknown.sell_cent == 0 and unknown.effective_sell_cent == 0
    assert c.valuation.ev_exact == Fraction(_EFF_V + _EFF_F + _EFF_G, 4)
    assert c.valuation.hitrate == Fraction(1, 2)


# --------------------------------------------------------------------------------------
# Ziel mit Float-Range (3.3)
# --------------------------------------------------------------------------------------


def test_step12b_fade_target_fn_limits_the_inputs_to_low_floats():
    """Handrechnung 3: `avgNorm_max` aus der Range des Ziels; teurere Inputs sind noetig."""
    c = _only(search.search(_gold_fade_universe(), _request()))
    assert c.contract_type == rules.CONTRACT_GOLD
    assert c.target_skin_id == _gold_skin_id(_F)
    assert c.target_wear == _FN
    assert c.avg_norm_max == floatcalc.avg_norm_max(wear.target_upper(_FN), "0.00", "0.08")
    assert [i.listing_id for i in c.inputs] == [f"h{i:02d}" for i in range(5)]
    assert {"h90", "h91"}.isdisjoint({i.listing_id for i in c.inputs})
    assert c.valuation.c_in_cent == 15010
    assert c.avg_norm == pytest.approx(0.80)
    fade = _row(c, _F)
    assert fade.out_float == pytest.approx(0.064) and fade.wear == _FN
    assert fade.effective_sell_cent == _EFF_F_FN
    assert _row(c, _G).wear == _BS
    assert c.valuation.ev_exact == _EV_FADE
    assert c.valuation.hitrate == Fraction(2, 3)


# --------------------------------------------------------------------------------------
# 3.5 gemeinsam mit dem 10er, `include_gold`
# --------------------------------------------------------------------------------------


def test_step12b_two_gold_candidates_share_listings_and_the_stronger_wins():
    """Handrechnung 4: der EV-staerkere bekommt die Listings, der zweite rechnet neu."""
    result = search.search(
        _gold_fade_universe(vanilla_price=60000, spares=True), _request(c_max_cent=_C_MAX_BIG)
    )
    assert len(result.candidates) == 2
    strong, weak = result.candidates
    assert strong.valuation.ev_exact == _EV_FADE_WITH_V
    assert weak.valuation.ev_exact == _EV_VANILLA_MIX
    assert strong.valuation.ev_exact > weak.valuation.ev_exact
    assert strong.target_skin_id == _gold_skin_id(_F) and strong.target_wear == _FN
    assert weak.target_wear == search.WEAR_ANY
    assert [i.listing_id for i in strong.inputs] == [f"h{i:02d}" for i in range(5)]
    assert [i.listing_id for i in weak.inputs] == ["h90", "h91", "h10", "h11", "h12"]
    assert weak.valuation.c_in_cent == 14004
    assert weak.shared_listing_ids == frozenset({"h00", "h01", "h02"})
    assert weak.valuation.hitrate == Fraction(2, 3)
    used = [i.listing_id for c in result.candidates for i in c.inputs]
    assert len(used) == len(set(used))
    assert all(c.paper_trading_only for c in result.candidates)


def test_step12b_two_gold_candidates_without_spare_listings_drop_the_weaker():
    """3.5: bleiben weniger als n Listings uebrig, faellt der schwaechere Kandidat heraus."""
    result = search.search(
        _gold_fade_universe(vanilla_price=60000), _request(c_max_cent=_C_MAX_BIG)
    )
    c = _only(result)
    assert c.target_skin_id == _gold_skin_id(_F)
    assert [i.listing_id for i in c.inputs] == [f"h{i:02d}" for i in range(5)]


def test_step12b_include_gold_false_drops_every_gold_candidate():
    """Nutzerfluss: "optional: ... nur 10er / nur 5er"; der 10er bleibt unberuehrt."""
    u = _merged_universe()
    both = search.search(u, _request())
    assert {c.contract_type for c in both.candidates} == {
        rules.CONTRACT_GOLD,
        rules.CONTRACT_STANDARD,
    }
    assert [c.valuation.ev_exact for c in both.candidates] == [
        _EV_GATE,
        Fraction(_SELL_STD_FN, 2),
    ]
    only_standard = search.search(u, _request(include_gold=False))
    c = _only(only_standard)
    assert c.contract_type == rules.CONTRACT_STANDARD
    assert c.paper_trading_only is False


def test_step12b_standard_candidate_is_unchanged_by_the_gold_path():
    """Regression zu Schritt 12: dasselbe Ergebnis wie vor der Erweiterung."""
    c = _only(search.search(_standard_universe(), _request()))
    assert c.contract_type == rules.CONTRACT_STANDARD
    assert c.paper_trading_only is False
    assert c.target_wear == _FN and c.target_skin_id == "out1"
    assert len(c.inputs) == _N_STANDARD
    assert c.valuation.c_in_cent == _C_IN_STD
    assert c.valuation.ev_exact == Fraction(_SELL_STD_FN, 2)
    assert c.valuation.roi == Fraction(2259, 2090)
    assert c.valuation.hitrate == Fraction(1, 2)
    assert all(o.gold_item is None for o in c.outcomes)
    assert all(o.out_float is not None and o.wear is not None for o in c.outcomes)


# --------------------------------------------------------------------------------------
# Regeln (2.4, A2), Wege, Parameter
# --------------------------------------------------------------------------------------


def test_step12b_collection_without_gold_pool_has_no_gold_candidate():
    """A2/2.4: "5er: jede Input-Collection mit gold_pool" - sonst kein Kandidat."""
    u = _gold_universe(with_pool=False)
    assert search.gold_pool_of(u, _K1) == ()
    assert search.search(u, _request()).candidates == ()


def test_step12b_fewer_than_n_inputs_leaves_no_gold_candidate():
    """3.3: "wenn < n: weiter" - vier Listings reichen fuer einen 5er nicht."""
    u = _gold_universe(listing_count=_N_GOLD - 1)
    assert len([lst for lst in u.steam_listings if lst.float_text]) == _N_GOLD - 1
    assert search.search(u, _request()).candidates == ()


def test_step12b_validate_contract_is_called_with_five_covert_inputs_and_no_pool(monkeypatch):
    """2.4/2.1: 5 Covert-Inputs, leerer Outcome-Pool, Collections mit `gold_pool`."""
    seen = []

    def _stub(inputs, outcome_pool, collections):
        seen.append((tuple(inputs), tuple(outcome_pool), collections))
        raise rules.RuleViolation("gold_pool_missing", "Testabbruch")

    monkeypatch.setattr(search.rules, "validate_contract", _stub)
    assert search.search(_gold_universe(), _request()).candidates == ()
    assert seen, "validate_contract wurde nie aufgerufen"
    inputs, pool, collections = seen[0]
    assert len(inputs) == _N_GOLD
    assert all(isinstance(i, rules.InputItem) for i in inputs)
    assert all(i.rarity == _COVERT for i in inputs)
    assert all(not i.is_stattrak and not i.is_souvenir for i in inputs)
    assert all(i.phase_variant == _PHASE_NONE for i in inputs)
    assert pool == ()
    assert collections[_K1].gold_pool == (_V, _F, _G)


def test_step12b_way_a_gold_candidate_is_planned_with_five_purchases():
    """Handrechnung 5: Weg A mit `n = 5`; `p = p_uniform(1.0) x p_pessimism`."""
    result = search.search(_gold_way_a_universe(), _request(c_max_cent=_C_MAX_BIG))
    c = _only(result)
    assert (c.way, c.status) == ("A", search.STATUS_PLANNED)
    assert c.contract_type == rules.CONTRACT_GOLD and c.paper_trading_only is True
    assert len(c.inputs) == _N_GOLD
    assert all(i.listing_id is None and i.float_text is None for i in c.inputs)
    assert all(i.skin_id == "cy1" and i.price_cent == 2000 for i in c.inputs)
    assert c.float_budget_per_slot == 1.0
    assert c.avg_norm == 1.0
    p = procurement.p_way_a(Fraction(1))
    assert p == Fraction(str(_P["p_pessimism"]))
    purchases = math.ceil(Fraction(_N_GOLD) / p)
    assert purchases == 10
    assert c.valuation.c_in_cent == _N_GOLD * 2000
    assert c.valuation.churn_cost_cent == (purchases - _N_GOLD) * (2000 - 1739)
    assert c.valuation.c_total_cent == 11305
    assert c.t_days == Fraction(purchases, 200)
    assert c.valuation.ev_exact == _EV_GATE
    assert c.valuation.hitrate == Fraction(2, 3)
    assert dict(result.way_a_throughput_by_skin) == {"cy1": Fraction(purchases)}


def test_step12b_input_count_comes_from_n_inputs_gold(monkeypatch):
    """CLAUDE.md: `n` kommt aus `n_inputs_gold`, nie als 5 aus dem Code."""
    patched = dict(params.load())
    patched["n_inputs_gold"] = 3
    _patch_params(monkeypatch, patched)
    c = _only(search.search(_gold_universe(), _request()))
    assert c.contract_type == rules.CONTRACT_GOLD
    assert len(c.inputs) == 3
    assert [i.listing_id for i in c.inputs] == ["g00", "g01", "g02"]
    assert c.valuation.c_in_cent == 2000 + 2001 + 2002


# --------------------------------------------------------------------------------------
# Rueckwaertskompatibilitaet und Typen
# --------------------------------------------------------------------------------------


def test_step12b_universe_and_request_defaults_stay_backwards_compatible():
    """Entscheidung 1: alle neuen Felder haben Defaults; Schritt-12-Aufrufe bleiben gueltig."""
    u = search.Universe(
        skins={},
        collections={},
        prices={},
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=procurement.default_r(),
    )
    assert dict(u.gold_outcomes) == {}
    assert dict(u.gold_prices) == {}
    request = search.SearchRequest(c_max_cent=_C_MAX, hitrate_min=_HR_MIN)
    assert request.include_gold is True
    assert search.search(u, request).candidates == ()


def test_step12b_candidate_defaults_stay_backwards_compatible():
    """Ein Kandidat ohne die neuen Felder ist ein 10er und kein Paper-Trading-Kandidat."""
    candidate = search.Candidate(
        collection=_C1,
        target_wear=_FN,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=(),
        outcomes=(),
        avg_norm=0.05,
        avg_norm_max=1.0,
        float_budget_per_slot=None,
        valuation=valuation.Valuation(
            c_in_cent=1000,
            churn_cost_cent=0,
            c_total_cent=1000,
            ev_exact=Fraction(2000),
            ev_cent=2000,
            roi=Fraction(1),
            hitrate=Fraction(1),
        ),
        t_days=Fraction(0),
    )
    assert candidate.contract_type == rules.CONTRACT_STANDARD
    assert candidate.paper_trading_only is False
    outcome = search.CandidateOutcome(
        skin_id="out1",
        out_float=0.05,
        wear=_FN,
        prob=Fraction(1),
        sell_cent=100,
        discount=Fraction(0),
        effective_sell_cent=100,
    )
    assert outcome.gold_item is None


def test_step12b_types_are_int_fraction_and_float_or_none():
    """CLAUDE.md: Geld int, P/L/ROI Fraction, `out_float` float oder None."""
    u = _gold_universe()
    assert all(
        isinstance(info.p25_cent, int) and isinstance(info.volume_30d, int)
        for info in u.gold_prices.values()
    )
    assert all(key[1] is None or isinstance(key[1], str) for key in u.gold_prices)
    c = _only(search.search(u, _request()))
    money = [
        c.valuation.c_in_cent,
        c.valuation.c_total_cent,
        c.valuation.ev_cent,
        *[i.price_cent for i in c.inputs],
        *[o.sell_cent for o in c.outcomes],
        *[o.effective_sell_cent for o in c.outcomes],
    ]
    assert all(isinstance(v, int) and not isinstance(v, bool) for v in money)
    exact = [
        c.valuation.ev_exact,
        c.valuation.roi,
        c.valuation.hitrate,
        c.t_days,
        *[o.prob for o in c.outcomes],
        *[o.discount for o in c.outcomes],
    ]
    assert all(isinstance(v, Fraction) for v in exact)
    for outcome in c.outcomes:
        assert outcome.out_float is None or isinstance(outcome.out_float, float)
        assert outcome.wear is None or outcome.wear in wear.ORDER
        assert (outcome.out_float is None) == (outcome.wear is None)
        assert isinstance(outcome.gold_item, tuple) and len(outcome.gold_item) == 3
        assert isinstance(outcome.gold_item[2], bool)
    assert isinstance(c.paper_trading_only, bool)
    assert isinstance(c.contract_type, str)


def test_step12b_probabilities_come_from_gold_probabilities():
    """2.1: `P(o in k) = P(k) / |Pool(k)|` ueber `probability.gold_probabilities`."""
    u = _gold_universe()
    pool = search.gold_pool_of(u, _K1)
    expected = probability.gold_probabilities([_K1] * _N_GOLD, {_K1: pool}, False)
    c = _only(search.search(u, _request()))
    assert {o.gold_item: o.prob for o in c.outcomes} == expected
    assert sum(expected.values()) == Fraction(1)


# --------------------------------------------------------------------------------------
# Adapter zu den Stammdaten (Schritt 7, Festlegung 7)
# --------------------------------------------------------------------------------------

FIXTURE = Path(__file__).parent / "fixtures" / "skins_snapshot.json"


def test_step12b_adapter_maps_every_gold_finish_of_the_fixture():
    """1.1/2.3 v7.1: 522 Finishes, davon 20 ohne Float-Range (Vanilla-Messer)."""
    sch = schema.load(FIXTURE)
    outcomes = schema.to_search_gold_outcomes(sch)
    assert len(outcomes) == len(sch.gold_finishes) == 522
    assert all(isinstance(o, search.GoldOutcome) for o in outcomes.values())
    assert all(item == outcome.item for item, outcome in outcomes.items())
    without_range = {
        item for item, o in outcomes.items() if o.min_float is None or o.max_float is None
    }
    assert len(without_range) == 20
    assert all(
        outcomes[item].min_float is None and outcomes[item].max_float is None
        for item in without_range
    )
    assert all(finish == "Vanilla" for _, finish, _ in without_range)
    with_range = next(item for item in outcomes if item not in without_range)
    assert isinstance(outcomes[with_range].min_float, str)
    assert outcomes[with_range].phase_variant == sch.gold_finishes[with_range].phase_variant
