"""Schritt 12 - Gate-Test Kandidatensuche (PLAN.md 3.3, 3.5, 0.1, 2.3, 3.2, Nutzerfluss).

Gate laut docs/TASKS.md Zeile 12: "synthetisches Mini-Universum mit bekanntem Ergebnis".
Das Universum steht in `_base_universe()`, das Ergebnis ist unten von Hand vorgerechnet.

Plan-Wortlaut, der hier geprueft wird
=====================================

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

2.3 "Output-Wear und Preis je Outcome": "`outFloat_o` je Outcome -> Wear -> `sell(o)` fuer
diese Wear. Preis nur pro Wear (Datenquelle kennt keinen Float), was Low-Float-Outputs
unterschaetzt. Gewollt."

0.1 "Erfolgskriterium": Treffer nur bei `C_total <= C_max`, `ROI >= ROI_min` (harte
Untergrenze 0), `HitRate >= HR_min`, Beschaffbarkeit je Weg, Output-Liquiditaet
(`sell(o) = 0` unter `N_sales_min`) und `sell(o) = 0` ueber `steam_max_price`.

Nutzerfluss: "Anzeige: sortiert nach EV absteigend, je Kandidat: die n konkreten Inputs:
Skin, exakter Float, norm_i, Preis, Listing-Link, Weg - Status: exakt (alle Floats bekannt)
oder geplant (Float-Budget je offenem Slot) - Outcome-Tabelle: Skin, exakter outFloat_o,
Wear, P(o), sell(o), Gewinn/Verlust - C_in, churn_cost, C_total, EV, ROI, HitRate,
T_beschaffung ... - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
Kandidaten steckt (siehe 3.5)".

Umfang dieses Schritts (Teamleiter-Entscheidung, verbindlich)
============================================================

Nur Single-Collection-Contracts mit `n_inputs_standard` Inputs, non-StatTrak,
non-Souvenir. Offen und NICHT Teil von Schritt 12: 9/1 und 8/2 (3.3 Freigabe-Reihenfolge:
"Single-Collection -> 9/1 -> 8/2") sowie der 5er-Gold-Pfad (A1: bis zur Verifikation nur
Paper-Trading). Die Schritte 7, 9 und 10 (schema, Steam-Client, Inspect-Client) sind
uebersprungen: `search.py` rechnet auf einem in-memory "Universum", das der Aufrufer
liefert - kein Netzwerk, kein DB-Zugriff (CLAUDE.md: Tests machen keine Netzwerkanfragen).

Alle drei Wege B1/B2/A werden gerechnet (3.2), der guenstigste beschaffbare gewinnt
(`procurement.choose_cheapest`). Jeder Kandidat laeuft durch `rules.validate_contract`
(2.4); eine `RuleViolation` verwirft den Kandidaten.

Zahlen und Typen
================

Sollwerte, die aus params.yaml stammen (n, HR_min, C_max-Default, Wear-Grenzen, eps,
Abschlaege, Rarity-Leiter, Ziel-Wears), werden aus `params.load()` abgeleitet und stehen
hier nicht als Literal. Die Daten des Mini-Universums (Preise, Floats, Listing-Preise,
Volumina) sind Testdaten und stehen als Literal. Die Ergebnisse der Handrechnung
(4349, 1044, 26088, 1045, 287, ...) stehen als Literal, weil genau sie geprueft werden;
`test_step12_reference_values_of_the_hand_calculation` haengt sie an `fees` und
`valuation` und schlaegt fehl, sobald eine Gebuehren- oder Abschlagsregel sich aendert.

Geld ist Cent als `int`, Wahrscheinlichkeiten/ROI/HitRate/Abschlaege sind `Fraction`,
Floats der Skins sind Originaltext als `str` und werden erst in der Engine zu float64
(CLAUDE.md).

Datenmodell des Universums (frozen Dataclasses in `search.py`)
==============================================================

    Skin(skin_id, name, collection, rarity, min_float: str, max_float: str,
         phase_variant: str)
    PriceInfo(p25_cent: int | None, volume_30d: int, highest_buy_order_cent: int | None)
        je `(skin_id, wear)`; Outcome-Preise nach 3.1.
    SteamListing(listing_id: str, skin_id: str, price_cent: int, float_text: str | None)
        `float_text is None` = Float nicht aufgeloest (1.3) -> nie ein B1-Input.
    CsfloatListing(listing_id: str, skin_id: str, price_eur_cent_incl_fees: int,
        float_text: str)
    BuyOrderInfo(skin_id: str, order_price_cent: int, v_per_day: Fraction)  # Weg A
    Universe(skins, collections, prices, steam_listings, csfloat_listings, buy_orders, r)
    SearchRequest(c_max_cent: int, hitrate_min: Fraction,
        target_wears: tuple[str, ...] | None = None)   # None -> params["target_wears"]
    CandidateInput(listing_id: str | None, marketplace: str, skin_id: str,
        float_text: str | None, norm: float | None, price_cent: int)
    CandidateOutcome(skin_id, out_float: float, wear: str, prob: Fraction, sell_cent: int,
        discount: Fraction, effective_sell_cent: int)
    Candidate(collection, target_wear, target_skin_id, way, status, inputs, outcomes,
        avg_norm, avg_norm_max, float_budget_per_slot, valuation, t_days,
        shared_listing_ids)
    SearchResult(candidates: tuple[Candidate, ...],
        way_a_throughput_by_skin: Mapping[str, Fraction])

    search(universe, request) -> SearchResult
    sell_for(universe, skin_id, wear) -> int
    outcomes_of(universe, collection, rarity) -> list[Skin]
    next_rarity(rarity) -> str | None
    c_lower(universe, collection, prev_rarity, n) -> int | None
    prefilter_hitrate(universe, collection, prev_rarity, target_wear, c_lower,
        hitrate_min) -> bool
    assign_exclusive(candidates) -> tuple[Candidate, ...]
    MARKET_STEAM = "steam", MARKET_CSFLOAT = "csfloat"
    STATUS_EXACT = "exakt", STATUS_PLANNED = "geplant"
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml (monkeypatchbar,
        analog `rules._params`); `rules.validate_contract` wird ueber das Modulobjekt
        `search.rules` aufgerufen, damit die Verdrahtung pruefbar bleibt.

Festlegungen, die der Plan offen laesst (pessimistisch bzw. deterministisch, CLAUDE.md)
=======================================================================================

1. "fuer jedes Outcome o mit sell(o) > 0" wird als `sell(o in Ziel-Wear w) > 0` gelesen:
   die Schleife steht innerhalb von "fuer jede Ziel-Wear w". Ein Outcome ohne Preis in w
   ist kein Ziel-Outcome, kann aber als o' in der Outcome-Tabelle stehen.
2. Reihenfolge "n guenstigste zulaessige Items": Preis aufsteigend, bei Preisgleichstand
   norm aufsteigend, dann Listing-ID - damit ist die Auswahl deterministisch.
3. `sell_for`: `p25_cent` vorhanden -> `valuation.sell_from_p25`, sonst
   `valuation.sell_from_buy_order` (3.1 "Fallback ohne pricehistory"); kein Eintrag oder
   beides fehlt -> 0 (CLAUDE.md: fehlender Preis -> sell = 0, nie schaetzen).
4. `L(o)` kommt aus `valuation.liquidity_discount(volume_30d, is_gold=False)`; Gold gibt es
   im 10er nicht. Ohne Preiseintrag ist das Volumen 0 -> `L = 1` und `sell = 0`.
5. `C_lower` (3.3) ist die Untergrenze von `C_in` und damit eine reine Preisfrage: es zaehlt
   jeder bekannte Kaeuferpreis der Vorstufe in c - Steam-Listings auch ohne aufgeloesten
   Float, Buy-Order-Preise und CSFloat-Preise als `ceil(Preis / r)`. Nicht mit: Skins mit
   `phase_variant != none`, die nach 2.4 nie Input sein koennen. Kein Preis -> `None`, dann
   gibt es keine Untergrenze und die Collection wird uebersprungen (nie schaetzen).
6. Vorfilter (3.3): Anteil der Outcomes o' in c (Gleichverteilung, `phase_variant = none`)
   mit `effective_sell(o') > C_lower`. Die Wear von o' ist der schlechteste zulaessige Fall
   `wear_from_float(out_float(min(avgNorm_max, 1), min_o', max_o'))`; `avgNorm` kann nie
   ueber 1 liegen, weil jedes `norm_i` in [0,1] liegt. Der Filter kann damit Kandidaten
   verwerfen, die mit den tatsaechlichen (niedrigeren) Floats Treffer waeren - das ist die
   pessimistische Absicht des Plans ("Prueft gegen C_lower, nicht gegen C_max").
7. Status "geplant" (Weg A): es gibt keine konkreten Floats, deshalb rechnet die Engine mit
   `avgNorm = min(avgNorm_max, 1)`, dem schlechtesten Fall im Float-Budget. `outFloat_o`
   liegt damit gerade noch in der Ziel-Wear (dafuer gibt es `epsilon_wear`).
8. Weg A nimmt alle n Slots vom selben Vorstufen-Skin; bei mehreren Buy-Orders gewinnt die
   mit dem guenstigsten `C_total`. `CandidateInput.price_cent` ist dort der Orderpreis.
9. Bei Weg B2 bleibt `CandidateInput.price_cent` der CSFloat-Endpreis in Euro-Cent
   (Waehrung der Quelle, wie `procurement.WayB.prices_cent`); umgerechnet wird nur die
   Summe (`C_in` in Steam-Cent).
10. Reihenfolge des Ergebnisses: EV absteigend (`valuation.ev_exact`), bei Gleichstand
    `C_total` aufsteigend, dann Collection, Ziel-Wear, Weg. `Candidate.outcomes` ist nach
    `skin_id` sortiert, `Candidate.inputs` nach Auswahlreihenfolge (Punkt 2).
11. Ablauf: erst alle Kandidaten je (w, o, c) rechnen und dem Treffer-Test (0.1)
    unterziehen, dann nach EV sortieren, dann 3.5 anwenden. Wer Listings verliert, wird mit
    den verbliebenen Listings neu gerechnet und erneut dem Treffer-Test unterzogen.
    `assign_exclusive(candidates)` selbst rechnet nicht neu (es kennt das Universum nicht):
    es vergibt in EV-Reihenfolge und verwirft Kandidaten mit bereits vergebenem Listing;
    das Neurechnen macht `search`.
12. `shared_listing_ids` ist die Markierung aus dem Nutzerfluss: die Listings, die dieser
    Kandidat in seiner ersten Rechnung verwendet haette und die an einen anderen
    angezeigten Kandidaten gegangen sind. In den `inputs` zweier angezeigter Kandidaten
    taucht dasselbe Listing nie auf (3.5).
13. Ein Listing, dessen Float ausserhalb der Float-Range seines Skins liegt
    (`floatcalc.norm` -> ValueError, PLAN.md 2.4 letzte Regel), wird wie ein Listing ohne
    aufgeloesten Float behandelt: nie ein Input, still uebergangen statt Abbruch der Suche.
    Fuer `C_lower` zaehlt sein Preis trotzdem - das ist nach Festlegung 5 eine reine
    Preisfrage und vom Float unabhaengig.
14. `Candidate.target_skin_id` ist das Outcome o, fuer das die Ziel-Wear angesteuert wurde
    (3.3 "fuer jedes Outcome o"). Zwei Ziel-Outcomes koennen zu Kandidaten mit identischen
    Inputs fuehren; das aufzuloesen ist Sache von 3.5 (Festlegung 11), nicht einer eigenen
    Dublettenpruefung.

Handrechnung zum Basis-Universum `_base_universe()`
===================================================

Collection C1. Vorstufe `restricted` (= `rarity_order` eine Stufe unter
`rarity_max_standard_input`), naechste Stufe `classified`.

    Skins Vorstufe:  in1  [0.00, 1.00]        in2  [0.00, 1.00]
                     in_phase [0.00, 1.00], phase_variant = doppler  -> nie Input (2.4)
    Skins Outcome:   out1 [0.00, 1.00]        out2 [0.00, 0.50]
                     out_phase [0.00, 1.00], phase_variant = doppler -> nicht im Pool (2.4)

    Preise (P25, Volumen/30 d):
      (out1, FN) 5000 ct, 120  -> sell = net(5000) = 4349 ct, L = 0.00 (Volumen >= 100)
      (out1, MW) 1200 ct, 120  -> sell = net(1200) = 1044 ct, L = 0.00
      (out2, FN) 3000 ct,   9  -> Volumen < n_sales_min -> sell = 0, L = 1 (< 10)
      (out2, MW) 3000 ct,   9  -> sell = 0
      (out_phase, FN) 9000 ct, 120 -> zaehlt nirgends, der Skin ist nicht im Pool

    Steam-Listings der Vorstufe:
      s00..s09  in1, Float "0.05", Preise 100..109 ct     (norm 0.05)
      t00..t09  in2, Float "0.12", Preise  50.. 59 ct     (norm 0.12)
      u01       in1, ohne Float,   Preis   40 ct          -> nie B1-Input (1.3)
      v01       in_phase, "0.01",  Preis   10 ct          -> nie Input (2.4)
    CSFloat-Listings: f00..f09 in1, "0.05", 80..89 EUR-ct
    Buy Order:        in1, 90 ct, V_tag = 200/Tag
    r = fx_r_initial = 0.70

    C_lower = 10 x 40 = 400 ct  (guenstigster bekannter Preis der Vorstufe: u01;
                                 v01 zaehlt nicht, phase_variant != none)

    Ziel-Wears aus params: [FN, MW].  eps = 0.0001 -> upper(FN) - eps = 0.0699,
                                                      upper(MW) - eps = 0.1499

    Ziel-Outcomes (sell in der Ziel-Wear > 0): (FN, out1) und (MW, out1).

    (FN, out1): avgNorm_max = (0.0699 - 0.00) / 1.00 = 0.0699
      Vorfilter: out1 bei outFloat 0.0699 -> FN -> 4349 > 400 ok;
                 out2 bei outFloat 0.0699 x 0.50 = 0.03495 -> FN -> 0 > 400 nein
                 Anteil 1/2 >= HR_min 1/2  -> weiter
      B1: zulaessig sind nur s00..s09 (norm 0.05 <= 0.0699); t (0.12) zu hoch, u01 ohne
          Float, v01 phase -> C_in = 100+...+109 = 1045 ct, churn 0, T = 0
      B2: f00..f09 -> ceil((80+...+89) / 0.7) = ceil(845 / 0.7) = 1208 ct
      A : Budget 0.0699 -> p = 0.0699 x 0.5 = 0.03495 -> Kaeufe = ceil(10/p) = 287,
          Rejects 277, Verlust je Reject = 90 - net(90) = 90 - 79 = 11 ct,
          churn = 3047 ct, C_in = 900 ct, C_total = 3947 ct, T = 287/200 = 1.435 d <= 5 d
      guenstigster Weg: B1 (1045 < 1208 < 3947)
      avgNorm = 0.05 -> outFloat(out1) = 0.05 -> FN,  outFloat(out2) = 0.025 -> FN
      P(out1) = P(out2) = 1/2 (Pool ohne out_phase)
      EV   = 1/2 x 4349 + 1/2 x 0 = 4349/2 = 2174.5 ct   -> ev_cent = 2174
      ROI  = (4349/2) / 1045 - 1 = 2259/2090 = +1.0808...
      HitRate = 1/2 (4349 > 1045; out2 mit sell 0 zaehlt in P(o), aber nicht als Treffer)
      Treffer: C_total 1045 <= C_max 2000, ROI > roi_min 0.10, HitRate 1/2 >= 1/2  -> ja

    (MW, out1): avgNorm_max = 0.1499
      B1: zulaessig s00..s09 und t00..t09 -> 10 guenstigste = t00..t09 = 50+...+59 = 545 ct
      avgNorm = 0.12 -> outFloat(out1) = 0.12 -> MW -> 1044 ct; out2 -> 0.06 -> FN -> 0
      EV = 522 ct, C_total 545 ct -> ROI = -0.042 < 0  -> kein Treffer, faellt heraus

    Ergebnis: genau ein Kandidat, Weg B1, Status "exakt", way_a_throughput leer.
"""
from __future__ import annotations

import dataclasses
from fractions import Fraction

import pytest

from tradeup import fees, floatcalc, params, procurement, rules, search, valuation, wear

_P = params.load()
_N = int(_P["n_inputs_standard"])
_C_MAX = int(_P["c_max_default"])
_HR_MIN = Fraction(str(_P["hitrate_min_default"]))
_PHASE_NONE = str(_P["phase_variant_none"])
_PHASE_DOPPLER = "doppler"  # PLAN.md 1.1: phase_variant in {none, doppler, ...}
_ORDER = [str(r) for r in _P["rarity_order"]]
_NEXT_RARITY = str(_P["rarity_max_standard_input"])
_PREV_RARITY = _ORDER[_ORDER.index(_NEXT_RARITY) - 1]
_FN, _MW = wear.ORDER[0], wear.ORDER[1]

# Volumina des Universums, aus den Schwellen von params abgeleitet: sicher ueber der
# hoechsten Liquiditaetsschwelle (L = 0) bzw. sicher unter `n_sales_min` (sell = 0).
_VOL_LIQUID = max(int(key[2:]) for key in _P["liquidity_discount"]) + 20
_VOL_ILLIQUID = int(_P["n_sales_min"]) - 1

_C1 = "C1"

# Handrechnung (siehe Docstring); an fees/valuation geknuepft im Referenz-Test.
_SELL_OUT1_FN = 4349
_SELL_OUT1_MW = 1044
_C_IN_B1 = 1045
_EV_BASE = Fraction(4349, 2)
_ROI_BASE = Fraction(2259, 2090)


# --------------------------------------------------------------------------------------
# Bausteine des Universums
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


def _csfloat(listing_id, skin_id, price_eur_cent_incl_fees, float_text):
    return search.CsfloatListing(
        listing_id=listing_id,
        skin_id=skin_id,
        price_eur_cent_incl_fees=price_eur_cent_incl_fees,
        float_text=float_text,
    )


def _order(skin_id, order_price_cent, v_per_day):
    return search.BuyOrderInfo(
        skin_id=skin_id, order_price_cent=order_price_cent, v_per_day=v_per_day
    )


def _universe(skins, prices, steam_listings=(), csfloat_listings=(), buy_orders=(), r=None):
    collections = {
        skin.collection: rules.CollectionInfo(collection_id=skin.collection, gold_pool=())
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
    )


def _request(c_max_cent=_C_MAX, hitrate_min=_HR_MIN, target_wears=None):
    return search.SearchRequest(
        c_max_cent=c_max_cent, hitrate_min=hitrate_min, target_wears=target_wears
    )


def _base_universe():
    """Mini-Universum der Handrechnung im Docstring."""
    skins = [
        _skin("in1", _C1, _PREV_RARITY, "0.00", "1.00"),
        _skin("in2", _C1, _PREV_RARITY, "0.00", "1.00"),
        _skin("in_phase", _C1, _PREV_RARITY, "0.00", "1.00", _PHASE_DOPPLER),
        _skin("out1", _C1, _NEXT_RARITY, "0.00", "1.00"),
        _skin("out2", _C1, _NEXT_RARITY, "0.00", "0.50"),
        _skin("out_phase", _C1, _NEXT_RARITY, "0.00", "1.00", _PHASE_DOPPLER),
    ]
    prices = {
        ("out1", _FN): _price(5000, _VOL_LIQUID),
        ("out1", _MW): _price(1200, _VOL_LIQUID),
        ("out2", _FN): _price(3000, _VOL_ILLIQUID),
        ("out2", _MW): _price(3000, _VOL_ILLIQUID),
        ("out_phase", _FN): _price(9000, _VOL_LIQUID),
    }
    steam = [_steam(f"s{i:02d}", "in1", 100 + i, "0.05") for i in range(10)]
    steam += [_steam(f"t{i:02d}", "in2", 50 + i, "0.12") for i in range(10)]
    steam += [_steam("u01", "in1", 40, None), _steam("v01", "in_phase", 10, "0.01")]
    csfloat = [_csfloat(f"f{i:02d}", "in1", 80 + i, "0.05") for i in range(10)]
    return _universe(skins, prices, steam, csfloat, [_order("in1", 90, Fraction(200))])


def _way_a_universe(v_per_day=Fraction(200)):
    """Collection C5: zu wenige Listings fuer B1, kein CSFloat, aber eine Buy Order."""
    skins = [
        _skin("p5", "C5", _PREV_RARITY, "0.00", "1.00"),
        _skin("o5", "C5", _NEXT_RARITY, "0.00", "1.00"),
    ]
    prices = {("o5", _FN): _price(30000, _VOL_LIQUID)}
    steam = [_steam(f"w{i:02d}", "p5", 100, "0.05") for i in range(3)]
    return _universe(skins, prices, steam, (), [_order("p5", 19, v_per_day)])


def _prefilter_universe():
    """Collection C3: alle Outcomes verkaufen unter C_lower (3.3 Vorfilter)."""
    skins = [
        _skin("p3", "C3", _PREV_RARITY, "0.00", "1.00"),
        _skin("o3", "C3", _NEXT_RARITY, "0.00", "1.00"),
    ]
    prices = {("o3", _FN): _price(1200, _VOL_LIQUID)}
    steam = [_steam(f"x{i:02d}", "p3", 150 + i, "0.05") for i in range(10)]
    return _universe(skins, prices, steam)


def _pessimistic_wear_universe():
    """Collection C4: der Vorfilter urteilt ueber die schlechteste zulaessige Wear.

    oB liegt bei `avgNorm_max` des Ziel-Outcomes oA (0.0699) in MW und verkauft dort unter
    C_lower; mit den tatsaechlichen Floats (norm 0.001) laege oB in FN und weit darueber.
    """
    skins = [
        _skin("p4", "C4", _PREV_RARITY, "0.00", "1.00"),
        _skin("oA", "C4", _NEXT_RARITY, "0.00", "1.00"),
        _skin("oB", "C4", _NEXT_RARITY, "0.065", "0.50"),
        _skin("oC", "C4", _NEXT_RARITY, "0.00", "1.00"),
    ]
    prices = {
        ("oA", _FN): _price(5000, _VOL_LIQUID),
        ("oB", _FN): _price(5000, _VOL_LIQUID),
        ("oB", _MW): _price(900, _VOL_LIQUID),
        ("oC", _FN): _price(3000, _VOL_ILLIQUID),
    }
    steam = [_steam(f"y{i:02d}", "p4", 100, "0.001") for i in range(10)]
    return _universe(skins, prices, steam)


def _mw_only_universe():
    """Collection C12: oM [0.10, 0.20] ist in FN unerreichbar (avgNorm_max <= 0)."""
    skins = [
        _skin("p12", "C12", _PREV_RARITY, "0.00", "1.00"),
        _skin("oM", "C12", _NEXT_RARITY, "0.10", "0.20"),
    ]
    prices = {
        ("oM", _FN): _price(5000, _VOL_LIQUID),
        ("oM", _MW): _price(5000, _VOL_LIQUID),
    }
    steam = [_steam(f"z{i:02d}", "p12", 100, "0.40") for i in range(10)]
    return _universe(skins, prices, steam)


def _exclusive_universe(with_spares=True):
    """Collection C9: zwei Treffer-Kandidaten auf denselben guenstigsten Listings (3.5).

        oX [0.00, 1.00]: FN 5000 -> 4349, FT 1200 -> 1044 (kein MW-Preis)
        oY [0.00, 0.05]: FN 5000 -> 4349
        Listings (Skin q): a00..a09 "0.05" 100..109 | b00,b01 "0.90" 50,51
                           c00..c09 "0.05" 120..129 (nur mit `with_spares`)

    Kandidat X (Ziel FN/oX, Budget 0.0699): a00..a09 -> C_in 1045, avgNorm 0.05
        -> oX 0.05 FN 4349, oY 0.0025 FN 4349 -> EV 4349, ROI +3.16, HitRate 1
    Kandidat Y (Ziel FN/oY, Budget 0.0699/0.05 = 1.398, also jedes Listing zulaessig):
        b00,b01,a00..a07 -> C_in 50+51+100+...+107 = 929, avgNorm = 2.2/10 = 0.22
        -> oX 0.22 FT 1044, oY 0.011 FN 4349 -> EV 5393/2 = 2696.5, HitRate 1
    X hat das hoehere EV und bekommt a00..a09; Y rechnet neu:
        mit Ersatz: b00,b01,c00..c07 -> C_in 50+51+120+...+127 = 1089, EV 2696.5,
                    ROI +1.47, HitRate 1/2 -> Treffer, shared_listing_ids = a00..a07
        ohne Ersatz: nur b00,b01 uebrig -> weniger als n -> Y faellt heraus
    """
    skins = [
        _skin("q", "C9", _PREV_RARITY, "0.00", "1.00"),
        _skin("oX", "C9", _NEXT_RARITY, "0.00", "1.00"),
        _skin("oY", "C9", _NEXT_RARITY, "0.00", "0.05"),
    ]
    prices = {
        ("oX", _FN): _price(5000, _VOL_LIQUID),
        ("oX", wear.ORDER[2]): _price(1200, _VOL_LIQUID),
        ("oY", _FN): _price(5000, _VOL_LIQUID),
    }
    steam = [_steam(f"a{i:02d}", "q", 100 + i, "0.05") for i in range(10)]
    steam += [_steam(f"b{i:02d}", "q", 50 + i, "0.90") for i in range(2)]
    if with_spares:
        steam += [_steam(f"c{i:02d}", "q", 120 + i, "0.05") for i in range(10)]
    return _universe(skins, prices, steam)


def _price_universe():
    """Kleines Universum nur fuer `sell_for` (3.1)."""
    skins = [
        _skin("k1", "CP", _NEXT_RARITY, "0.00", "1.00"),
        _skin("k2", "CP", _NEXT_RARITY, "0.00", "1.00"),
        _skin("k3", "CP", _NEXT_RARITY, "0.00", "1.00"),
        _skin("k4", "CP", _NEXT_RARITY, "0.00", "1.00"),
    ]
    prices = {
        ("k1", _FN): _price(5000, _VOL_LIQUID),
        ("k2", _FN): _price(None, _VOL_LIQUID, 1200),
        ("k3", _FN): _price(5000, _VOL_ILLIQUID),
        ("k4", _FN): _price(int(_P["steam_max_price"]) + 1, _VOL_LIQUID),
    }
    return _universe(skins, prices)


def _patch_params(monkeypatch, patched):
    monkeypatch.setattr(search, "_params", lambda: patched, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: patched)


def _only(result):
    assert len(result.candidates) == 1, [c.target_wear for c in result.candidates]
    return result.candidates[0]


# --------------------------------------------------------------------------------------
# Referenzwerte und Helfer
# --------------------------------------------------------------------------------------


def test_step12_reference_values_of_the_hand_calculation():
    """Haengt die Literale der Handrechnung an fees/valuation statt an eigene Konstanten."""
    assert fees.net_from_buyer_price(5000) == _SELL_OUT1_FN
    assert fees.net_from_buyer_price(1200) == _SELL_OUT1_MW
    assert fees.net_from_buyer_price(30000) == 26088
    assert fees.net_from_buyer_price(90) == 79
    assert fees.net_from_buyer_price(19) == 17
    assert valuation.liquidity_discount(_VOL_LIQUID, False) == Fraction(0)
    assert valuation.liquidity_discount(_VOL_ILLIQUID, False) == Fraction(1)
    assert valuation.sell_from_p25(3000, _VOL_ILLIQUID) == 0
    assert wear.target_upper(_FN) == 0.0699
    assert wear.target_upper(_MW) == 0.1499
    assert [str(w) for w in _P["target_wears"]] == [_FN, _MW]  # 3.3: "w in [FN, MW]"


def test_step12_next_rarity_walks_the_ladder_and_stops_at_the_top():
    """14: covert hat keine naechste Stufe; classified -> covert bleibt zulaessig."""
    assert search.next_rarity(_PREV_RARITY) == _NEXT_RARITY
    assert search.next_rarity(_NEXT_RARITY) == _ORDER[-1]
    assert search.next_rarity(_ORDER[-1]) is None


def test_step12_next_rarity_rejects_an_unknown_rarity():
    """Eine Rarity ausserhalb von `rarity_order` ist nicht vergleichbar (nie raten)."""
    with pytest.raises(ValueError):
        search.next_rarity("nicht_auf_der_leiter")


def test_step12_outcomes_of_skips_phase_variants():
    """2.4: kein `phase_variant != none` im Outcome-Pool; Reihenfolge nach skin_id."""
    u = _base_universe()
    assert [s.skin_id for s in search.outcomes_of(u, _C1, _NEXT_RARITY)] == ["out1", "out2"]
    prev = search.outcomes_of(u, _C1, _PREV_RARITY)
    assert [s.skin_id for s in prev] == ["in1", "in2"]


def test_step12_sell_for_uses_p25_then_buy_order_then_zero():
    """3.1: `sell = net(P25)`, Fallback `net(hoechste Buy Order)`, sonst 0."""
    u = _price_universe()
    assert search.sell_for(u, "k1", _FN) == _SELL_OUT1_FN
    assert search.sell_for(u, "k2", _FN) == _SELL_OUT1_MW
    assert search.sell_for(u, "k1", _MW) == 0


def test_step12_sell_for_is_zero_below_volume_and_above_steam_max_price():
    """0.1 Bed. 4 und 5: zu wenig Volumen oder P25 ueber `steam_max_price` -> sell = 0."""
    u = _price_universe()
    assert search.sell_for(u, "k3", _FN) == 0
    assert search.sell_for(u, "k4", _FN) == 0


def test_step12_c_lower_counts_every_known_price_of_the_previous_stage():
    """3.3: `C_lower = n x guenstigster Kaeuferpreis`; u01 ohne Float zaehlt, v01 nicht."""
    u = _base_universe()
    assert search.c_lower(u, _C1, _PREV_RARITY, _N) == _N * 40


def test_step12_c_lower_is_none_without_any_price():
    """Ohne bekannten Preis gibt es keine Untergrenze - und keinen Kandidaten."""
    u = _universe([_skin("lonely", "CX", _PREV_RARITY, "0.00", "1.00")], {})
    assert search.c_lower(u, "CX", _PREV_RARITY, _N) is None


def test_step12_prefilter_passes_when_the_share_reaches_hitrate_min():
    """3.3: Anteil der Outcomes mit `effective_sell > C_lower` bei Gleichverteilung."""
    u = _base_universe()
    assert search.prefilter_hitrate(u, _C1, _PREV_RARITY, _FN, _N * 40, _HR_MIN) is True
    assert search.prefilter_hitrate(u, _C1, _PREV_RARITY, _FN, _N * 40, Fraction(3, 4)) is False


def test_step12_prefilter_judges_the_worst_allowed_wear():
    """3.3 pessimistisch: o' wird bei `avgNorm_max` bewertet, nicht bei den echten Floats.

    C4: mit Ziel oA (avgNorm_max 0.0699) landet oB in MW und faellt durch; mit Ziel oB
    (avgNorm_max 0.011264) bleibt oB in FN und der Filter laesst durch. Uebrig bleibt genau
    ein Kandidat - der ueber oA angesteuerte wird verworfen, obwohl er mit denselben
    Listings ein Treffer waere.
    """
    u = _pessimistic_wear_universe()
    c_low = search.c_lower(u, "C4", _PREV_RARITY, _N)
    assert c_low == _N * 100
    budget_a = floatcalc.avg_norm_max(wear.target_upper(_FN), "0.00", "1.00")
    budget_b = floatcalc.avg_norm_max(wear.target_upper(_FN), "0.065", "0.50")
    assert search.prefilter_hitrate(u, "C4", _PREV_RARITY, _FN, c_low, _HR_MIN) is False
    assert budget_b < budget_a  # oB ist die engere, aber zulaessige Zielvorgabe
    candidate = _only(search.search(u, _request()))
    assert candidate.avg_norm_max == budget_b
    assert candidate.valuation.hitrate == Fraction(2, 3)


# --------------------------------------------------------------------------------------
# Gate: das Mini-Universum mit bekanntem Ergebnis
# --------------------------------------------------------------------------------------


def test_step12_single_hit_candidate_matches_the_hand_calculation():
    """1: genau ein Treffer (B1, "exakt") mit den vorgerechneten Werten."""
    result = search.search(_base_universe(), _request())
    c = _only(result)
    assert (c.collection, c.target_wear, c.way, c.status) == (
        _C1,
        _FN,
        "B1",
        search.STATUS_EXACT,
    )
    assert c.target_skin_id == "out1"
    assert [i.listing_id for i in c.inputs] == [f"s{i:02d}" for i in range(10)]
    assert [i.price_cent for i in c.inputs] == list(range(100, 110))
    assert all(i.marketplace == search.MARKET_STEAM for i in c.inputs)
    assert all(i.skin_id == "in1" and i.float_text == "0.05" for i in c.inputs)
    assert all(i.norm == pytest.approx(0.05) for i in c.inputs)
    assert len(c.inputs) == _N
    assert c.valuation.c_in_cent == _C_IN_B1
    assert c.valuation.churn_cost_cent == 0
    assert c.valuation.c_total_cent == _C_IN_B1
    assert c.valuation.ev_exact == _EV_BASE
    assert c.valuation.ev_cent == 2174
    assert c.valuation.roi == _ROI_BASE
    assert c.valuation.hitrate == Fraction(1, 2)
    assert c.avg_norm == pytest.approx(0.05)
    assert c.avg_norm_max == floatcalc.avg_norm_max(wear.target_upper(_FN), "0.00", "1.00")
    assert c.float_budget_per_slot is None
    assert c.t_days == Fraction(0)
    assert c.shared_listing_ids == frozenset()
    assert dict(result.way_a_throughput_by_skin) == {}


def test_step12_outcome_table_matches_the_hand_calculation():
    """2.3 und Nutzerfluss: outFloat_o -> Wear -> sell(o), P(o) ohne phase_variant."""
    c = _only(search.search(_base_universe(), _request()))
    assert [o.skin_id for o in c.outcomes] == ["out1", "out2"]
    out1, out2 = c.outcomes
    assert out1.prob == Fraction(1, 2) and out2.prob == Fraction(1, 2)
    assert out1.out_float == pytest.approx(0.05) and out1.wear == _FN
    assert out1.sell_cent == _SELL_OUT1_FN and out1.discount == Fraction(0)
    assert out1.effective_sell_cent == _SELL_OUT1_FN
    assert out2.out_float == pytest.approx(0.025) and out2.wear == _FN
    assert out2.sell_cent == 0 and out2.discount == Fraction(1)
    assert out2.effective_sell_cent == 0


def test_step12_outcome_with_sell_zero_counts_in_probability_but_not_in_hitrate():
    """11: sell = 0 unter `n_sales_min`; das Outcome bleibt in P(o), nicht in der HitRate."""
    c = _only(search.search(_base_universe(), _request()))
    assert sum(o.prob for o in c.outcomes) == Fraction(1)
    assert c.valuation.hitrate == Fraction(1, 2)
    assert c.valuation.ev_exact == _EV_BASE


def test_step12_c_total_above_c_max_drops_the_candidate():
    """2: kleines C_max -> B1 1045, B2 1208 und A 3947 liegen alle darueber."""
    result = search.search(_base_universe(), _request(c_max_cent=_C_IN_B1 - 1))
    assert result.candidates == ()


def test_step12_hitrate_below_hr_min_drops_the_candidate():
    """0.1 Bed. 2: HitRate 1/2 reicht bei HR_min = 3/4 nicht (Vorfilter und Treffer-Test)."""
    result = search.search(_base_universe(), _request(hitrate_min=Fraction(3, 4)))
    assert result.candidates == ()


def test_step12_prefilter_skips_a_collection_that_sells_below_c_lower():
    """3: alle Outcomes verkaufen unter C_lower - kein Kandidat, obwohl Listings da sind."""
    u = _prefilter_universe()
    c_low = search.c_lower(u, "C3", _PREV_RARITY, _N)
    assert c_low == _N * 150
    assert search.prefilter_hitrate(u, "C3", _PREV_RARITY, _FN, c_low, _HR_MIN) is False
    assert len(u.steam_listings) == 10
    assert search.search(u, _request()).candidates == ()


def test_step12_no_candidate_when_avg_norm_max_is_not_positive():
    """4: oM [0.10, 0.20] kann nie FN werden -> `avgNorm_max <= 0` -> weiter."""
    u = _mw_only_universe()
    assert floatcalc.avg_norm_max(wear.target_upper(_FN), "0.10", "0.20") <= 0
    assert search.sell_for(u, "oM", _FN) > 0  # der FN-Zweig wird betreten, nicht uebersprungen
    assert search.search(u, _request(target_wears=(_FN,))).candidates == ()
    assert len(search.search(u, _request(target_wears=(_MW,))).candidates) == 1


def test_step12_listing_without_float_is_never_an_input():
    """5 und 1.3: u01 ist mit 40 ct das guenstigste Listing, hat aber keinen Float."""
    c = _only(search.search(_base_universe(), _request()))
    assert "u01" not in {i.listing_id for i in c.inputs}
    assert c.valuation.c_in_cent == _C_IN_B1


def test_step12_listing_with_float_outside_the_skin_range_is_never_an_input():
    """13 und 2.4: "1.50" liegt ausserhalb von [0.00, 1.00] - unbrauchbar wie ohne Float.

    Der Preis zaehlt trotzdem fuer `C_lower` (Festlegung 5); das Ergebnis bleibt der eine
    Kandidat der Handrechnung, und die Suche bricht nicht ab.
    """
    base = _base_universe()
    assert search.c_lower(base, _C1, _PREV_RARITY, _N) == _N * 40
    broken = _steam("w99", "in1", 5, "1.50")
    u = dataclasses.replace(base, steam_listings=base.steam_listings + (broken,))
    assert search.c_lower(u, _C1, _PREV_RARITY, _N) == _N * 5
    c = _only(search.search(u, _request()))
    assert "w99" not in {i.listing_id for i in c.inputs}
    assert [i.listing_id for i in c.inputs] == [f"s{i:02d}" for i in range(10)]
    assert c.valuation.c_in_cent == _C_IN_B1


def test_step12_listing_above_the_float_budget_is_never_an_input():
    """5: t00..t09 sind billiger, aber norm 0.12 > avgNorm_max 0.0699."""
    c = _only(search.search(_base_universe(), _request()))
    assert {i.listing_id for i in c.inputs}.isdisjoint({f"t{i:02d}" for i in range(10)})


def test_step12_phase_variant_skin_is_never_an_input_and_never_an_outcome():
    """10 und 2.4: v01 (10 ct) bleibt aussen vor, out_phase zaehlt nicht in P(o)."""
    c = _only(search.search(_base_universe(), _request()))
    assert "v01" not in {i.listing_id for i in c.inputs}
    assert "out_phase" not in {o.skin_id for o in c.outcomes}
    assert len(c.outcomes) == 2


def test_step12_every_candidate_passes_validate_contract(monkeypatch):
    """2.4: jeder Kandidat laeuft durch `rules.validate_contract`; RuleViolation verwirft."""
    seen = []

    def _stub(inputs, outcome_pool, collections):
        seen.append((tuple(inputs), tuple(outcome_pool)))
        raise rules.RuleViolation("phase_variant_input", "Testabbruch")

    monkeypatch.setattr(search.rules, "validate_contract", _stub)
    assert search.search(_base_universe(), _request()).candidates == ()
    assert seen, "validate_contract wurde nie aufgerufen"
    inputs, pool = seen[0]
    assert len(inputs) == _N
    assert all(isinstance(i, rules.InputItem) for i in inputs)
    assert all(not i.is_stattrak and not i.is_souvenir for i in inputs)
    assert {o.skin_id for o in pool} == {"out1", "out2"}


# --------------------------------------------------------------------------------------
# Beschaffungswege (3.2)
# --------------------------------------------------------------------------------------


def test_step12_way_a_candidate_is_planned_with_a_float_budget_per_slot():
    """6: weniger als n Listings -> B1 None; Weg A ist beschaffbar -> Status "geplant"."""
    u = _way_a_universe()
    result = search.search(u, _request())
    c = _only(result)
    assert (c.way, c.status) == ("A", search.STATUS_PLANNED)
    assert len(c.inputs) == _N
    assert all(i.listing_id is None for i in c.inputs)
    assert all(i.float_text is None and i.norm is None for i in c.inputs)
    assert all(i.skin_id == "p5" and i.price_cent == 19 for i in c.inputs)
    assert c.float_budget_per_slot == c.avg_norm_max
    assert c.avg_norm == c.avg_norm_max
    assert c.valuation.c_in_cent == 190
    assert c.valuation.churn_cost_cent == 277 * 2
    assert c.valuation.c_total_cent == 744
    assert c.t_days == Fraction(287, 200)
    assert c.outcomes[0].wear == _FN
    assert c.outcomes[0].out_float == c.avg_norm_max
    assert c.valuation.ev_exact == Fraction(26088)
    assert c.valuation.hitrate == Fraction(1)


def test_step12_way_a_throughput_is_summed_per_skin():
    """3.5: die Anzeige addiert den Durchsatzbedarf aller angezeigten A-Kandidaten."""
    result = search.search(_way_a_universe(), _request())
    throughput = dict(result.way_a_throughput_by_skin)
    assert throughput == {"p5": Fraction(287)}
    assert all(isinstance(v, Fraction) for v in throughput.values())


def test_step12_way_a_beyond_t_max_leaves_no_candidate():
    """7: `T_beschaffung = 287/1 > t_max_days_way_a` -> Weg A faellt weg, B1/B2 fehlen."""
    u = _way_a_universe(v_per_day=Fraction(1))
    assert Fraction(287) > Fraction(int(_P["t_max_days_way_a"]))
    assert search.search(u, _request()).candidates == ()


def test_step12_way_b2_wins_when_cheaper_and_carries_the_trade_protection():
    """8: CSFloat-Preise / r (aufgerundet); `t_days = b2_trade_protection_days`."""
    base = _base_universe()
    cheap = tuple(_csfloat(f"f{i:02d}", "in1", 60 + i, "0.05") for i in range(10))
    u = dataclasses.replace(base, csfloat_listings=cheap)
    c = _only(search.search(u, _request()))
    assert c.way == "B2"
    assert c.status == search.STATUS_EXACT
    assert [i.listing_id for i in c.inputs] == [f"f{i:02d}" for i in range(10)]
    assert all(i.marketplace == search.MARKET_CSFLOAT for i in c.inputs)
    assert [i.price_cent for i in c.inputs] == list(range(60, 70))
    assert c.valuation.c_in_cent == 922  # ceil(645 / 0.70)
    assert c.valuation.c_total_cent == 922
    assert c.t_days == Fraction(int(_P["b2_trade_protection_days"]))
    assert c.valuation.ev_exact == _EV_BASE


# --------------------------------------------------------------------------------------
# 3.5 Exklusive Zuordnung
# --------------------------------------------------------------------------------------


def _fake_candidate(listing_ids, ev_cent):
    val = valuation.Valuation(
        c_in_cent=1000,
        churn_cost_cent=0,
        c_total_cent=1000,
        ev_exact=Fraction(ev_cent),
        ev_cent=ev_cent,
        roi=Fraction(1),
        hitrate=Fraction(1),
    )
    inputs = tuple(
        search.CandidateInput(
            listing_id=lid,
            marketplace=search.MARKET_STEAM,
            skin_id="q",
            float_text="0.05",
            norm=0.05,
            price_cent=100,
        )
        for lid in listing_ids
    )
    return search.Candidate(
        collection=_C1,
        target_wear=_FN,
        way="B1",
        status=search.STATUS_EXACT,
        inputs=inputs,
        outcomes=(),
        avg_norm=0.05,
        avg_norm_max=wear.target_upper(_FN),
        float_budget_per_slot=None,
        valuation=val,
        t_days=Fraction(0),
    )


def test_step12_assign_exclusive_gives_the_listings_to_the_higher_ev_candidate():
    """3.5: Vergabe in EV-Reihenfolge; der Verlierer faellt hier heraus (search rechnet neu)."""
    strong = _fake_candidate(["l1", "l2"], 900)
    weak = _fake_candidate(["l2", "l3"], 100)
    assert search.assign_exclusive([weak, strong]) == (strong,)
    other = _fake_candidate(["l4", "l5"], 500)
    kept = search.assign_exclusive([other, strong])
    assert [c.valuation.ev_cent for c in kept] == [900, 500]


def test_step12_exclusive_assignment_recomputes_the_weaker_candidate():
    """9: der EV-hoehere bekommt die Listings, der zweite wird teurer neu gerechnet."""
    result = search.search(_exclusive_universe(with_spares=True), _request())
    assert len(result.candidates) == 2
    strong, weak = result.candidates
    assert strong.valuation.ev_exact > weak.valuation.ev_exact
    assert [i.listing_id for i in strong.inputs] == [f"a{i:02d}" for i in range(10)]
    assert strong.valuation.c_in_cent == 1045
    assert [i.listing_id for i in weak.inputs] == ["b00", "b01"] + [
        f"c{i:02d}" for i in range(8)
    ]
    assert weak.valuation.c_in_cent == 1089
    assert weak.valuation.ev_exact == Fraction(5393, 2)
    assert weak.valuation.hitrate == Fraction(1, 2)
    assert weak.shared_listing_ids == frozenset(f"a{i:02d}" for i in range(8))
    used = [i.listing_id for c in result.candidates for i in c.inputs]
    assert len(used) == len(set(used))


def test_step12_exclusive_assignment_drops_the_candidate_without_enough_listings():
    """9: bleiben weniger als n Listings uebrig, faellt der zweite Kandidat heraus."""
    result = search.search(_exclusive_universe(with_spares=False), _request())
    c = _only(result)
    assert [i.listing_id for i in c.inputs] == [f"a{i:02d}" for i in range(10)]


def test_step12_candidates_are_sorted_by_ev_descending():
    """Nutzerfluss: "sortiert nach EV absteigend"."""
    result = search.search(_exclusive_universe(with_spares=True), _request())
    evs = [c.valuation.ev_exact for c in result.candidates]
    assert evs == sorted(evs, reverse=True)
    assert evs == [Fraction(4349), Fraction(5393, 2)]


# --------------------------------------------------------------------------------------
# Parameter, leeres Universum, Typen
# --------------------------------------------------------------------------------------


def test_step12_target_wears_come_from_params(monkeypatch):
    """12: `target_wears` steht in params.yaml, nicht im Code."""
    u = _mw_only_universe()
    assert len(search.search(u, _request()).candidates) == 1
    patched = dict(params.load())
    patched["target_wears"] = [_FN]
    _patch_params(monkeypatch, patched)
    assert search.search(u, _request()).candidates == ()


def test_step12_request_target_wears_override_params():
    """Die Ziel-Wear ist laut Nutzerfluss eine optionale Eingabe."""
    u = _mw_only_universe()
    assert search.search(u, _request(target_wears=(_FN,))).candidates == ()
    assert len(search.search(u, _request(target_wears=(_MW,))).candidates) == 1


def test_step12_input_count_comes_from_params(monkeypatch):
    """13/CLAUDE.md: `n` kommt aus `n_inputs_standard`, nie als 10 aus dem Code."""
    patched = dict(params.load())
    patched["n_inputs_standard"] = 3
    _patch_params(monkeypatch, patched)
    result = search.search(_base_universe(), _request())
    assert result.candidates
    assert all(len(c.inputs) == 3 for c in result.candidates)
    best = result.candidates[0]
    assert [i.listing_id for i in best.inputs] == ["s00", "s01", "s02"]
    assert best.valuation.c_in_cent == 303


def test_step12_empty_universe_yields_an_empty_result():
    """13: leeres Universum -> keine Kandidaten, kein Durchsatzbedarf."""
    result = search.search(_universe([], {}), _request())
    assert result.candidates == ()
    assert dict(result.way_a_throughput_by_skin) == {}


def test_step12_types_are_int_fraction_and_float():
    """CLAUDE.md: Geld int, Wahrscheinlichkeiten/ROI Fraction, Floats float64."""
    c = _only(search.search(_base_universe(), _request()))
    money = [
        c.valuation.c_in_cent,
        c.valuation.churn_cost_cent,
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
    floats = [c.avg_norm, c.avg_norm_max, *[o.out_float for o in c.outcomes]]
    floats += [i.norm for i in c.inputs]
    assert all(isinstance(v, float) for v in floats)
    assert all(isinstance(i.float_text, str) for i in c.inputs)
    assert isinstance(c.shared_listing_ids, frozenset)


def test_step12_params_access_is_centralised():
    """Wie in den uebrigen Modulen: genau ein Zugang zu params.yaml."""
    assert search._params() == params.load()
