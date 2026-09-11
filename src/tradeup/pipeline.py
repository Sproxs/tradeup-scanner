"""Schritt 13a - Pipeline: Universum bauen, Budget halten, Listings sichern.

Spezifikation: docs/PLAN.md Nutzerfluss (Schritte 2-4), 3.4, 3.1, 3.2, 3.3, 1.3, 2.3 und
Aenderungsprotokoll v7.1 #20-#23. Dieses Modul verbindet die statischen Daten (Schritt 7)
mit den Clients (Schritte 9/9b/10/10b) zum in-memory `search.Universe` (Schritt 12/12b),
haelt dabei das Anfragebudget je Scan ein und schreibt jedes gesehene Listing in die DB.

Plan-Wortlaut, der hier umgesetzt wird
======================================

Nutzerfluss, Schritte 2-4:

    2. Suche:     Rueckwaertssuche (3.3) ueber die Datenbank, gefiltert auf C_total <= C_max
    3. Rechner:   pro Kandidat P(o), outFloat_o, sell(o), EV, ROI, HitRate
    4. Filter:    ROI > 0 UND HitRate >= HR_min UND Beschaffbarkeit UND Output-Liquiditaet

3.4 "Anfragebudget und Universum":

    "Steam: `steam_rate_limit_per_min` (Default 20). ... Bei `scan_interval_min = 30` stehen
    je Scan 600 Steam-Anfragen ... zur Verfuegung. Daraus folgt die Groesse des beobachteten
    Universums:
      - `priceoverview` stuendlich fuer alle Outcomes im Universum -> `U_out <= 300` Outcomes
      - `itemordershistogram` je Vorstufen-Skin alle 10 min -> `U_in <= 200` Input-Skins
      - Rest fuer Listing-Seiten und `pricehistory`-Nachladen ...
    `U_out` wird nach Volumen x Preis (Liquiditaet) gewaehlt und woechentlich neu bestimmt.
    Was nicht im Universum ist, wird nicht gescannt - das steht sichtbar in der App."

3.1: "sell(o) = net(P25)"; "Fallback ohne pricehistory: sell(o) = net(hoechste Buy Order)";
`V_tag` (0.1 Bed. 3 A) aus `pricehistory` zum Orderpreis.

3.2 Weg A: "`p = p_uniform(skin, Float-Budget) x p_pessimism`"; Weg B1: "C_in = Summe
Kaeuferpreis der n guenstigsten aufgeloesten Listings mit norm <= Float-Budget".

3.3: "avgNorm_max = (upper(w) - epsilon - min_o) / (max_o - min_o)".

1.3: "Kein Listing ohne `float` gilt als Input-Kandidat fuer B1/B2."; "`float` als Text der
Originalquelle, Umwandlung in float64 erst in der Engine."; Tabelle `listings`.

2.3 in Version 7.1: Outcomes ohne Float-Range (Vanilla-Messer) haben genau einen Marktpreis;
ihr Market-Hash-Name traegt kein Wear-Suffix.

v7.1 #23: Query-Actions als Primaerweg. "Jede Query-Action zaehlt als eine Steam-Anfrage
(3.4)." v7.1 #21: der Cache liegt persistent in der DB, "damit das Anfragebudget je Scan
(3.4) ueber Scans hinweg gilt".

Umfang und Ausschluesse
=======================

Das Modul stellt selbst keine Netzanfrage: es ruft ausschliesslich die injizierten Clients
(Entscheidung 17) und rechnet nichts, was `search`, `valuation`, `floatcalc` oder `wear`
schon rechnen. Jede Zahl kommt aus params.yaml (`universe_max_outcomes`,
`universe_max_inputs`, `target_wears`, `rarity_order`, `rarity_max_standard_input`,
`phase_variant_none`, `fx_r_initial` ueber `procurement.default_r`); die einzigen Zahlen im
Code sind die strukturellen 0 und 1 (leere Menge, `start` der ersten Listing-Seite,
Obergrenze von `norm`). Geld ist Cent als `int`, `V_tag` und `r` sind `Fraction`, Floats
bleiben Originaltext als `str` (CLAUDE.md).

Signaturen
==========

    Clients(steam, listings, budget); .conn = DB-Verbindung der Clients (Umsetzung H)
    BuildResult(universe, outcomes_in_universe, inputs_in_universe, skipped,
        budget_exhausted, requests_used, requests_limit=None)
    ScanResult(build, result)
    UniverseTooLarge(ValueError)
    REASON_NO_PRICE / REASON_NO_LISTINGS / REASON_NO_ORDERBOOK / REASON_NO_HISTORY /
        REASON_BUDGET: str
    build_universe(schema, collection_ids, clients, request, now, r=None) -> BuildResult
    run_scan(schema, collection_ids, request, clients, now) -> ScanResult
    gold_market_hash_name(item, wear_stage) -> str
    _params() -> dict: einziger Zugriff des Moduls auf params.yaml.

Entscheidungen des Teamleiters (verbindlich fuer Schritt 13a)
============================================================

1.  `build_universe` baut das Universum ausschliesslich aus den angegebenen Collections;
    eine automatische Auswahl nach "Volumen x Preis" (3.4) ist in 13a NICHT enthalten und
    bleibt offen (siehe "Offen" unten). `universe_max_outcomes` / `universe_max_inputs` aus
    params.yaml werden VOR der ersten Anfrage geprueft: zu gross -> `UniverseTooLarge`. Nur
    non-StatTrak- und non-Souvenir-Namen (der Scan handelt nur mit normalen Items).
2.  Anfragereihenfolge je Scan:
    (a) je Outcome-Skin (naechste Rarity-Stufe, `phase_variant == none`) und je Ziel-Wear:
        `steam.price_info(...)`;
    (b) je Input-Skin (Vorstufe) und Ziel-Wear: `float_max` = groesstes Float-Budget der
        Outcomes o mit `sell(o) > 0`, dann `listings.query_listings(name, start=0,
        float_max=float_max)`; jedes Listing der Antwort geht per `to_db_listing` in die DB
        (auch das unbrauchbare), jedes brauchbare zusaetzlich per `to_search_listing` ins
        Universum;
    (c) je Input-Skin und Ziel-Wear: `orderhistogram` -> `order_price_cent`, `pricehistory`
        -> `v_per_day(points, now, order_price)`; fehlt eines von beiden, gibt es kein
        `BuyOrderInfo` (nie schaetzen, CLAUDE.md).
3.  Ein `RequestBudget` je Scan, von `SteamClient` und `ListingsClient` geteilt.
    `BudgetExhausted` wird nur hier abgefangen: zurueck kommt das bis dahin gebaute
    Universum mit `budget_exhausted=True` und gefuelltem `skipped`.
4.  `BuildResult(universe, outcomes_in_universe, inputs_in_universe, skipped,
    budget_exhausted, requests_used)`.
5.  Gold: `gold_outcomes` aus `schema.to_search_gold_outcomes`; `gold_prices` nur bei
    `request.include_gold`. `gold_market_hash_name(item, wear)` liefert den Steam-Namen mit
    Stern-Praefix: Vanilla (`wear=None`) ohne Finish und ohne Wear-Suffix, sonst
    "<Modell> | <Finish> (<Wear>)" - auch fuer Handschuhe.
6.  `run_scan(schema, collection_ids, request, clients, now) -> ScanResult(build, result)`.
7.  `Clients(steam, listings, budget)`; gebaut wird sie erst in Schritt 13b (CLI).
8.  `outcomes_in_universe` / `inputs_in_universe` sind aufsteigend sortierte Skin-Ids: "Was
    nicht im Universum ist, wird nicht gescannt" (3.4) ist eine Aussage ueber Skins.
    `skipped` dagegen fuehrt Market-Hash-Namen, weil ein Skin je Wear-Stufe getrennt
    ausfallen kann.
9.  `skipped` ist eine Folge von `(market_hash_name, reason)` mit genau fuenf Gruenden:
    `REASON_NO_PRICE` (Outcome ohne P25 und ohne Buy Order -> `sell = 0`),
    `REASON_NO_LISTINGS` (Input ohne ein einziges verwertbares Listing -> Weg B1 nicht
    beschaffbar; Teamleiter-Entscheidung zur offenen Frage des Gate-Tests),
    `REASON_NO_ORDERBOOK` (Input ohne Orderbuch -> Weg A nicht bewertbar),
    `REASON_NO_HISTORY` (Input mit Orderbuch, aber ohne Historie -> kein `V_tag`),
    `REASON_BUDGET` (nach 3.4 gar nicht mehr angefragt). Reihenfolge = Anfragereihenfolge,
    jedes Paar `(name, reason)` steht hoechstens einmal darin.
10. Faellt das Orderbuch eines Input-Skins aus, wird seine `pricehistory` NICHT angefragt:
    ohne Orderpreis gaebe es kein `V_tag` und damit kein `BuyOrderInfo`; die Anfrage waere
    verschwendetes Budget (3.4).
11. `requests_used` ist das in diesem Scan verbrauchte Budget (Differenz von
    `budget.remaining` vor und nach dem Lauf), nicht die Zahl der Transportaufrufe:
    Cache-Treffer kosten kein Budget (v7.1 #21), Gruppen-/Property-Anfragen des
    `ListingsClient` zaehlen mit (3.4).
12. Je `(Input-Skin, Ziel-Wear)` entsteht hoechstens ein `BuyOrderInfo`; bei mehreren
    Ziel-Wears kann derselbe Skin mehrere haben, und `search` waehlt nach 3.2 den
    guenstigsten Weg. `BuyOrderInfo` traegt keine Wear-Stufe.
13. `csfloat_listings` bleibt leer: es gibt keinen CSFloat-Client (v7.1 #22 hat den
    Inspect-Weg gestrichen). Weg B2 wird damit nie beschafft - pessimistisch korrekt.
14. Ohne `r` kommt der Wechselkurs aus `procurement.default_r()` (A6, `fx_r_initial`).
15. Ziel-Wears kommen aus `request.target_wears`, sonst aus `params["target_wears"]`.
16. Eine unbekannte Collection-Id ist ein `ValueError` (nie raten); `collection_ids = ()`
    ergibt ein leeres Universum ohne eine einzige Anfrage.
17. `build_universe` stellt nie eine Netzanfrage selbst: das Modul importiert weder
    `urllib` noch `http` noch `socket`; alles laeuft ueber die injizierten Clients.

Umsetzung, wo die Entscheidungen offen bleiben (pessimistisch bzw. deterministisch)
==================================================================================

A. Reihenfolge innerhalb jeder Phase: Skins aufsteigend nach `skin_id` (Entscheidung 8), je
   Skin die Ziel-Wears in der Reihenfolge aus `request.target_wears` bzw. params
   (Entscheidung 15). Damit ist `requests_used` reproduzierbar.
B. Vorstufe/Outcome je Collection: jede besetzte Rarity bis `rarity_max_standard_input` ist
   Vorstufe, wenn die naechste Stufe derselben Collection besetzt ist (2.4/3.3). Skins mit
   `phase_variant != none` sind weder Input noch Outcome (2.4, wie `search.outcomes_of`) und
   kosten deshalb keine Anfrage. `universe.skins` traegt trotzdem alle Skins der
   Collections: die Suche filtert selbst, und ein fehlender Skin waere ein stiller Verlust.
C. Float-Budget der Listings-Anfrage (3.3): Outcomes mit `avgNorm_max <= 0` fallen weg
   ("wenn <= 0: weiter"), Werte ueber der strukturellen Obergrenze 1 (`norm in [0, 1]`)
   werden darauf gekappt. Gibt es kein einziges Budget - kein Outcome mit `sell(o) > 0` -,
   entfaellt die Listings-Anfrage ganz (3.4: kein Budget fuer unbewertbare Kandidaten).
D. `REASON_NO_LISTINGS` heisst "kein verwertbares Listing" im Sinne von 1.3 ("Kein Listing
   ohne `float` gilt als Input-Kandidat fuer B1/B2") und deckt damit drei Faelle: den Ausfall
   der Antwort (Transport, fehlende Gruppen-ID, Parse-Fehler), die leere Seite und die volle
   Seite, auf der kein einziges Listing einen Float traegt (1.3/A8: unaufgeloeste Listings
   sind der Regelfall). In allen dreien ist Weg B1 nicht beschaffbar; woran es lag, steht bei
   einem Ausfall in `ListingsClient.unavailable`. Die gesehenen Listings gehen trotzdem
   vollstaendig in die DB (1.3) - nur ins Universum kommt keines.
E. Dieselbe Listing-Id kann in mehreren Ziel-Wears zurueckkommen (der serverseitige Filter
   ist nur eine Obergrenze, steam_listings-Befund F). Das Universum fuehrt sie einmal
   (Schluessel `listing_id`), die DB ohnehin (Upsert auf `(marketplace, listing_id)`).
F. Ein Skin, der zugleich Outcome und Vorstufe ist, wird in (a) und (c) angefragt; die
   zweite Anfrage ist ein Cache-Treffer und kostet kein Budget (Entscheidung 11).
G. Gold-Preise (Entscheidung 5) laufen direkt nach (a) - sie sind Outcome-Preise. Ein Item
   ohne Float-Range wird genau einmal ohne Wear-Suffix angefragt (2.3 v7.1), sonst je
   Ziel-Wear. Die angefragten Gold-Items zaehlen in `universe_max_outcomes` mit, weil 3.4
   die Anfragen je Scan begrenzt und nicht die Stammdaten.
H. `Clients.conn` reicht die oeffentliche Verbindung des `ListingsClient`
   (`ListingsClient.conn`) durch - kein Zugriff auf Privates: 13a schreibt jedes gesehene
   Listing selbst (1.3), und je Scan soll es genau eine Verbindung geben - dieselbe, in der
   der Cache (v7.1 #21) liegt.
I. Bei `BudgetExhausted` bekommt jeder noch nicht fertig bearbeitete Name `REASON_BUDGET` -
   auch ein Input, dessen Listings schon vorliegen, dessen Orderbuch aber fehlt: er wurde
   nicht vollstaendig gescannt (3.4).

Gold-Eingabestufe (Schritt 13c)
===============================

Der 5er-Pfad (2.1, A1) braucht Inputs der Rarity `rarity_gold_input` (Covert). Sie haben
keine naechste Rarity-Stufe und fallen deshalb aus Umsetzung B heraus. Bei
`request.include_gold` plant `_plan` sie als eigene Stufe - je Collection mit nicht leerem
`gold_pool` (A2), Skins mit `phase_variant == none`; "Outcome" dieser Stufe ist der Gold-Pool
selbst, keine Rarity-Stufe. Ohne `include_gold` entsteht die Stufe nicht.

18. Reihenfolge: die Gold-Preise laufen weiter direkt nach den Outcome-Preisen (Umsetzung G),
    die Listings und Orderbuecher der Covert-Inputs erst nach den Standard-Phasen (b) und
    (c). Damit bleiben `requests_used` und die Anfragereihenfolge reproduzierbar.
19. Grenzen (3.4): Covert-Inputs zaehlen in `universe_max_inputs`, die Gold-Pool-Items in
    `universe_max_outcomes`; beide Pruefungen bleiben vor der ersten Anfrage.
20. Float-Budget eines Covert-Inputs (3.3): Maximum ueber die Pool-Items mit
    `search.sell_for_gold(o) > 0`. Ein Item MIT Float-Range liefert
    `avg_norm_max(target_upper(w), min_o, max_o)`, ein Item OHNE Range (Vanilla, 2.3 v7.1)
    die strukturelle Obergrenze 1: ohne Wear-Grenze ist jeder Input-Float zulaessig. Der
    Wert wird auf 1 gekappt, dann gilt `out_float(..., min_i, max_i)`. Gibt es kein
    bewertbares Pool-Item, entfaellt die Anfrage (Umsetzung C). Je (Covert-Skin, Ziel-Wear)
    entsteht damit genau eine Listings-Anfrage - unabhaengig von der Groesse des Pools.
21. `inputs_in_universe` fuehrt bei `include_gold` auch die Covert-Inputs: sie werden
    gescannt, und "Was nicht im Universum ist, wird nicht gescannt" (3.4) ist eine Aussage
    ueber das, was angefragt wird. Die Gold-Pool-Items stehen NICHT in
    `outcomes_in_universe`: das Feld fuehrt Skin-Ids (Entscheidung 8), und Gold-Items sind
    keine Skins. Sichtbar sind sie ueber `universe.gold_prices` und
    `universe.collections[...].gold_pool`.
22. `skipped` fuehrt die Gold-Stufe mit denselben Gruenden wie die Standard-Stufe; ein
    Pool-Item ohne Preis steht unter `gold_market_hash_name(item, wear)` darin.

Nenner des Anfragebudgets (Schritt 14d1)
=======================================

`BuildResult.requests_limit` traegt das `limit` des `RequestBudget`, mit dem dieser Scan
gelaufen ist (3.4: `steam_rate_limit_per_min x scan_interval_min`). Es ist der Nenner zu
`requests_used` und wird nicht aus params.yaml nachgerechnet: sonst liefen Anzeige und
Wirklichkeit auseinander, sobald jemand die Parameter zwischen Scan und Anzeige aendert. Der
Nenner ist das volle Limit und nicht `budget.remaining` - was ein frueherer Scan schon
ausgegeben hat (v7.1 #21: der Cache traegt das Budget ueber Scans hinweg), zaehlt nicht in
diesen Lauf.

Offen (Bericht an den Teamleiter)
=================================

* Die automatische Universumsauswahl nach "Volumen x Preis" (3.4, `U_out` woechentlich neu)
  fehlt bewusst: 13a nimmt die Collections der Vorgabe. Bis dahin entscheidet der Aufrufer,
  was im Universum liegt - und damit auch, was nicht gescannt wird.
* Bekannte Luecke beider Eingabestufen: ein Input-Skin, fuer den es gar kein Float-Budget
  gibt (kein Outcome bzw. kein Pool-Item mit Preis), bekommt keinen `skipped`-Eintrag - es
  lief keine Anfrage, die haette ausfallen koennen. Gemeldet, nicht still entschieden.

Beruehrte Annahmen aus Anhang A: A6 (`r` als Platzhalter, hier nur als Default uebernommen),
A7 (`pricehistory` faellt aus -> `sell` faellt auf die Buy Order bzw. auf 0), A8
(Steam-Float gleich In-Game-Float, weiterhin offen - der Originaltext wird nur
durchgereicht).
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from tradeup import (
    db,
    floatcalc,
    params,
    probability,
    procurement,
    rules,
    search,
    steam_client,
    steam_listings,
    wear,
)
from tradeup import schema as schema_pkg
from tradeup.schema.model import FINISH_VANILLA

REASON_NO_PRICE = "kein Preis (weder P25 noch Buy Order) - sell = 0 (3.1)"
"""Outcome ohne jede Preisquelle; nach 3.1 bleibt `sell(o) = 0`, geschaetzt wird nichts."""

REASON_NO_LISTINGS = "kein verwertbares Listing (1.3)"
"""Input-Skin ohne ein einziges verwertbares Listing (mit Float) - Weg B1 nicht beschaffbar."""

REASON_NO_ORDERBOOK = "kein Orderbuch - Weg A nicht bewertbar (3.2)"
"""Input-Skin ohne hoechste Buy Order; ohne Orderpreis gibt es kein `BuyOrderInfo`."""

REASON_NO_HISTORY = "keine Historie - kein V_tag (0.1 Bed. 3 A)"
"""Input-Skin mit Orderbuch, aber ohne `pricehistory`: `V_tag` waere geraten."""

REASON_BUDGET = "Anfragebudget je Scan aufgebraucht (3.4)"
"""Nach 3.4 gar nicht mehr angefragt - sichtbar, damit niemand die Luecke fuer Daten haelt."""

_STAR_PREFIX = "★ "
"""Steam-Praefix der Messer und Handschuhe im Market-Hash-Name (Text, keine Stellschraube)."""

_FINISH_SEPARATOR = " | "
"""Trennzeichen zwischen Modell und Finish im Market-Hash-Name (Steam-Schreibweise)."""


def _params() -> dict[str, Any]:
    """Parameter bei jedem Aufruf frisch holen; nie beim Import einfrieren (CLAUDE.md)."""
    return params.load()


class UniverseTooLarge(ValueError):
    """Das gewuenschte Universum sprengt `universe_max_outcomes`/`universe_max_inputs` (3.4)."""


@dataclass(frozen=True)
class Clients:
    """Die injizierten Clients eines Scans und ihr gemeinsames Budget (Entscheidungen 3, 7)."""

    steam: steam_client.SteamClient
    listings: steam_listings.ListingsClient
    budget: steam_client.RequestBudget

    @property
    def conn(self) -> Any:
        """DB-Verbindung der Clients (Umsetzung H): dorthin gehen die gesehenen Listings."""
        return self.listings.conn


@dataclass(frozen=True)
class BuildResult:
    """Ergebnis von `build_universe` (Entscheidung 4); `skipped` ist die Anzeige aus 3.4."""

    universe: search.Universe
    outcomes_in_universe: tuple[str, ...]
    inputs_in_universe: tuple[str, ...]
    skipped: tuple[tuple[str, str], ...]
    budget_exhausted: bool
    requests_used: int
    requests_limit: int | None = None
    """3.4: der Nenner des Anfragebudgets - das `limit` des Budgets, das dieser Scan benutzt hat.

    `None` heisst "unbekannt", und ein Ergebnis, dessen Budget niemand kennt, zeigt den
    Geviertstrich statt einer geratenen 600 - dieselbe Regel wie ueberall (CLAUDE.md: nie
    schaetzen). Dass die von Hand gebauten `BuildResult` der Schritte 13b/14a/14b/14c damit
    unveraendert weiterlaufen, ist die Folge dieser Regel, nicht ihr Zweck.
    """


@dataclass(frozen=True)
class ScanResult:
    """Ein Scan: das gebaute Universum und das Suchergebnis dazu (Entscheidung 6)."""

    build: BuildResult
    result: search.SearchResult


def gold_market_hash_name(item: probability.GoldItem, wear_stage: str | None) -> str:
    """Market-Hash-Name eines Gold-Items (Entscheidung 5); Vanilla ohne Finish und Wear.

    Ein Item ohne Finish (`FINISH_VANILLA`, Vanilla-Messer aus 1.1) traegt nur das Modell.
    Sonst steht das Finish dahinter; das Wear-Suffix haengt `steam_client` an - mit
    `wear_stage=None` entfaellt es (2.3 v7.1).
    """
    model, finish, _is_glove = item
    base = f"{_STAR_PREFIX}{model}"
    if finish != FINISH_VANILLA:
        base = f"{base}{_FINISH_SEPARATOR}{finish}"
    return steam_client.market_hash_name(base, wear_stage, False, False)


def _skin_market_hash_name(skin: search.Skin, wear_stage: str) -> str:
    """Market-Hash-Name eines Skins (Entscheidung 1): weder StatTrak noch Souvenir."""
    return steam_client.market_hash_name(skin.name, wear_stage, False, False)


def _target_wears(request: search.SearchRequest, p: dict[str, Any]) -> tuple[str, ...]:
    """Ziel-Wears der Anfrage, sonst `target_wears` aus params.yaml (Entscheidung 15)."""
    if request.target_wears is not None:
        return tuple(str(stage) for stage in request.target_wears)
    return tuple(str(stage) for stage in p["target_wears"])


@dataclass(frozen=True)
class _Plan:
    """Was gescannt werden soll (Entscheidung 1/8, Umsetzung B) - noch ohne jede Anfrage."""

    skins: dict[str, search.Skin]
    collections: dict[str, rules.CollectionInfo]
    outcomes: tuple[search.Skin, ...]
    inputs: tuple[search.Skin, ...]
    outcomes_by_input: dict[str, tuple[search.Skin, ...]]
    gold_finishes: tuple[schema_pkg.GoldFinish, ...]
    gold_inputs: tuple[search.Skin, ...]
    gold_pool_by_input: dict[str, tuple[schema_pkg.GoldFinish, ...]]


def _tradeable(
    skin_ids: Iterable[str], all_skins: dict[str, search.Skin], phase_none: str
) -> tuple[search.Skin, ...]:
    """Skins ohne Phasen-Variante, nach `skin_id` sortiert (2.4, Umsetzung A/B)."""
    return tuple(
        sorted(
            (
                all_skins[skin_id]
                for skin_id in skin_ids
                if all_skins[skin_id].phase_variant == phase_none
            ),
            key=lambda skin: skin.skin_id,
        )
    )


def _plan(
    schema: schema_pkg.Schema,
    collection_ids: Sequence[str],
    p: dict[str, Any],
    include_gold: bool,
) -> _Plan:
    """Vorstufen, Outcomes und die Gold-Eingabestufe bestimmen (Umsetzung B, Festlegung 18)."""
    all_skins = schema_pkg.to_search_skins(schema)
    phase_none = str(p["phase_variant_none"])
    order = [str(entry) for entry in p["rarity_order"]]
    max_input = order.index(str(p["rarity_max_standard_input"]))
    gold_rarity = str(p["rarity_gold_input"])
    skins: dict[str, search.Skin] = {}
    collections: dict[str, rules.CollectionInfo] = {}
    outcome_ids: set[str] = set()
    input_ids: set[str] = set()
    outcomes_by_input: dict[str, tuple[search.Skin, ...]] = {}
    gold_finishes: list[schema_pkg.GoldFinish] = []
    gold_input_ids: set[str] = set()
    gold_pool_by_input: dict[str, tuple[schema_pkg.GoldFinish, ...]] = {}
    for collection_id in collection_ids:
        if collection_id not in schema.collections:
            raise ValueError(f"Unbekannte Collection: {collection_id!r}")
        collection = schema.collections[collection_id]
        collections[collection_id] = collection.to_collection_info()
        gold_finishes.extend(collection.gold_pool)
        for skin_id in collection.skin_ids:
            skins[skin_id] = all_skins[skin_id]
        by_rarity = collection.outcomes_by_rarity()
        if include_gold and collection.gold_pool:
            for skin in _tradeable(by_rarity.get(gold_rarity, ()), all_skins, phase_none):
                gold_input_ids.add(skin.skin_id)
                gold_pool_by_input[skin.skin_id] = collection.gold_pool
        for rarity, skin_ids in by_rarity.items():
            if order.index(str(rarity)) > max_input:
                continue
            higher = search.next_rarity(str(rarity))
            if higher is None:
                continue
            outcomes = _tradeable(by_rarity.get(higher, ()), all_skins, phase_none)
            inputs = _tradeable(skin_ids, all_skins, phase_none)
            if not outcomes or not inputs:
                continue
            outcome_ids.update(skin.skin_id for skin in outcomes)
            for skin in inputs:
                input_ids.add(skin.skin_id)
                outcomes_by_input[skin.skin_id] = outcomes
    return _Plan(
        skins=skins,
        collections=collections,
        outcomes=tuple(skins[skin_id] for skin_id in sorted(outcome_ids)),
        inputs=tuple(skins[skin_id] for skin_id in sorted(input_ids)),
        outcomes_by_input=outcomes_by_input,
        gold_finishes=tuple(gold_finishes),
        gold_inputs=tuple(skins[skin_id] for skin_id in sorted(gold_input_ids)),
        gold_pool_by_input=gold_pool_by_input,
    )


def _check_limits(plan: _Plan, gold_count: int, p: dict[str, Any]) -> None:
    """3.4: `U_out` und `U_in` gelten vor der ersten Anfrage (Entscheidung 1, Festlegung 19).

    Die Covert-Inputs der Gold-Stufe stehen nur bei `include_gold` in `plan.gold_inputs` und
    zaehlen dann in `universe_max_inputs` mit; `gold_count` sind die Pool-Items (Umsetzung G).
    """
    max_outcomes = int(p["universe_max_outcomes"])
    if len(plan.outcomes) + gold_count > max_outcomes:
        raise UniverseTooLarge(
            f"Outcomes im Universum: {len(plan.outcomes) + gold_count} > {max_outcomes} (3.4)"
        )
    max_inputs = int(p["universe_max_inputs"])
    inputs = len(plan.inputs) + len(plan.gold_inputs)
    if inputs > max_inputs:
        raise UniverseTooLarge(f"Input-Skins im Universum: {inputs} > {max_inputs} (3.4)")


class _State:
    """Zwischenstand eines Scans: Preise, Listings, Orders und die Ausfaelle aus 3.4."""

    def __init__(self) -> None:
        self.prices: dict[tuple[str, str], search.PriceInfo] = {}
        self.gold_prices: dict[tuple[probability.GoldItem, str | None], search.PriceInfo] = {}
        self.listings: dict[str, search.SteamListing] = {}
        self.buy_orders: list[search.BuyOrderInfo] = []
        self.skipped: list[tuple[str, str]] = []
        self.done: set[str] = set()

    def skip(self, name: str, reason: str) -> None:
        """Ausfall vermerken; jedes Paar steht hoechstens einmal darin (Entscheidung 9)."""
        if (name, reason) not in self.skipped:
            self.skipped.append((name, reason))


def _has_price(info: search.PriceInfo) -> bool:
    """3.1: eine Preisquelle reicht - P25 oder die hoechste Buy Order (Entscheidung 9)."""
    return info.p25_cent is not None or info.highest_buy_order_cent is not None


def _fetch_outcome_prices(
    plan: _Plan, wears: Sequence[str], clients: Clients, state: _State
) -> None:
    """Phase (a): `price_info` je Outcome-Skin und Ziel-Wear (Entscheidung 2)."""
    for skin in plan.outcomes:
        for stage in wears:
            name = _skin_market_hash_name(skin, stage)
            info = clients.steam.price_info(name)
            state.prices[(skin.skin_id, stage)] = info
            if not _has_price(info):
                state.skip(name, REASON_NO_PRICE)
            state.done.add(name)


def _gold_has_range(finish: schema_pkg.GoldFinish) -> bool:
    """2.3 v7.1: nur ein Finish mit Float-Range hat `outFloat_o` und damit Wear-Stufen."""
    return finish.min_float is not None and finish.max_float is not None


def _gold_stages(finish: schema_pkg.GoldFinish, wears: Sequence[str]) -> tuple[str | None, ...]:
    """2.3 v7.1: ein Item ohne Float-Range hat genau einen Preis, ohne Wear-Stufe."""
    return tuple(wears) if _gold_has_range(finish) else (None,)


def _fetch_gold_prices(
    plan: _Plan, wears: Sequence[str], clients: Clients, state: _State
) -> None:
    """Phase (a) fuer den Gold-Pool (Entscheidung 5, Umsetzung G)."""
    for finish in plan.gold_finishes:
        for stage in _gold_stages(finish, wears):
            name = gold_market_hash_name(finish.item, stage)
            info = clients.steam.price_info(name)
            state.gold_prices[(finish.item, stage)] = info
            if not _has_price(info):
                state.skip(name, REASON_NO_PRICE)
            state.done.add(name)


def _float_max(
    universe: search.Universe, skin: search.Skin, outcomes: Sequence[search.Skin], stage: str
) -> float | None:
    """Float-Budget der Listings-Anfrage (3.3, Umsetzung C); ohne Ziel-Outcome `None`."""
    budgets = []
    for outcome in outcomes:
        if search.sell_for(universe, outcome.skin_id, stage) <= 0:
            continue
        avg_norm_max = floatcalc.avg_norm_max(
            wear.target_upper(stage), outcome.min_float, outcome.max_float
        )
        if avg_norm_max <= 0:
            continue
        budgets.append(min(avg_norm_max, 1))
    if not budgets:
        return None
    return floatcalc.out_float(max(budgets), skin.min_float, skin.max_float)


def _gold_float_max(
    universe: search.Universe,
    skin: search.Skin,
    pool: Sequence[schema_pkg.GoldFinish],
    stage: str,
) -> float | None:
    """Float-Budget eines Covert-Inputs (3.3, Festlegung 20); ohne Pool-Preis `None`.

    Ein Pool-Item ohne Float-Range (Vanilla, 2.3 v7.1) setzt keine Wear-Grenze: sein Budget
    ist die strukturelle Obergrenze von `norm`. Ein Item mit Range folgt der Formel aus 3.3.
    """
    budgets: list[float] = []
    for finish in pool:
        has_range = _gold_has_range(finish)
        if search.sell_for_gold(universe, finish.item, stage if has_range else None) <= 0:
            continue
        if not has_range:
            budgets.append(1.0)
            continue
        avg_norm_max = floatcalc.avg_norm_max(
            wear.target_upper(stage), finish.min_float, finish.max_float
        )
        if avg_norm_max <= 0:
            continue
        budgets.append(min(avg_norm_max, 1.0))
    if not budgets:
        return None
    return floatcalc.out_float(max(budgets), skin.min_float, skin.max_float)


def _request_listing_page(
    skin: search.Skin,
    stage: str,
    float_max: float | None,
    clients: Clients,
    state: _State,
    seen_at: str,
) -> None:
    """Eine Listing-Seite je (Input-Skin, Ziel-Wear) holen und sichern (Entscheidung 2, 1.3).

    Ohne Float-Budget entfaellt die Anfrage (Umsetzung C). Jedes gesehene Listing geht in die
    DB, jedes verwertbare zusaetzlich ins Universum; sonst `REASON_NO_LISTINGS` (Umsetzung D).
    """
    if float_max is None:
        return
    name = _skin_market_hash_name(skin, stage)
    page = clients.listings.query_listings(name, 0, float_max)
    if page is None:
        state.skip(name, REASON_NO_LISTINGS)
        return
    usable_seen = False
    for listing in page.listings:
        db.upsert_listing(
            clients.conn,
            steam_listings.to_db_listing(listing, skin.skin_id, seen_at),
        )
        if steam_listings.usable(listing):
            usable_seen = True
            state.listings[listing.listing_id] = steam_listings.to_search_listing(
                listing, skin.skin_id
            )
    if not usable_seen:
        state.skip(name, REASON_NO_LISTINGS)


def _fetch_listings(
    plan: _Plan,
    wears: Sequence[str],
    clients: Clients,
    state: _State,
    universe: search.Universe,
    seen_at: str,
) -> None:
    """Phase (b): eine Listing-Seite je Input-Skin und Ziel-Wear (Entscheidung 2, 1.3)."""
    for skin in plan.inputs:
        outcomes = plan.outcomes_by_input[skin.skin_id]
        for stage in wears:
            _request_listing_page(
                skin,
                stage,
                _float_max(universe, skin, outcomes, stage),
                clients,
                state,
                seen_at,
            )


def _fetch_gold_listings(
    plan: _Plan,
    wears: Sequence[str],
    clients: Clients,
    state: _State,
    universe: search.Universe,
    seen_at: str,
) -> None:
    """Phase (b) der Gold-Stufe: eine Seite je Covert-Input und Ziel-Wear (Festlegung 18/20)."""
    for skin in plan.gold_inputs:
        pool = plan.gold_pool_by_input[skin.skin_id]
        for stage in wears:
            _request_listing_page(
                skin,
                stage,
                _gold_float_max(universe, skin, pool, stage),
                clients,
                state,
                seen_at,
            )


def _fetch_buy_orders(
    skins: Sequence[search.Skin],
    wears: Sequence[str],
    clients: Clients,
    state: _State,
    now: datetime,
) -> None:
    """Phase (c): Orderbuch und Historie je Input-Skin und Ziel-Wear (Entscheidung 2, 10).

    Dieselbe Phase traegt die Standard-Inputs und die Covert-Inputs der Gold-Stufe; die
    Reihenfolge der beiden Aufrufe steht in `build_universe` (Festlegung 18).
    """
    for skin in skins:
        for stage in wears:
            name = _skin_market_hash_name(skin, stage)
            book = clients.steam.orderhistogram(name)
            order_price = None if book is None else book.highest_buy_order_cent
            if order_price is None:
                state.skip(name, REASON_NO_ORDERBOOK)
                state.done.add(name)
                continue
            points = clients.steam.pricehistory(name)
            if points is None:
                state.skip(name, REASON_NO_HISTORY)
                state.done.add(name)
                continue
            state.buy_orders.append(
                search.BuyOrderInfo(
                    skin_id=skin.skin_id,
                    order_price_cent=order_price,
                    v_per_day=steam_client.v_per_day(points, now, order_price),
                )
            )
            state.done.add(name)


def _all_names(plan: _Plan, wears: Sequence[str], include_gold: bool) -> tuple[str, ...]:
    """Alle Namen des Scans in Anfragereihenfolge (Entscheidung 2, Umsetzung A/G)."""
    names = [_skin_market_hash_name(skin, stage) for skin in plan.outcomes for stage in wears]
    if include_gold:
        names.extend(
            gold_market_hash_name(finish.item, stage)
            for finish in plan.gold_finishes
            for stage in _gold_stages(finish, wears)
        )
    names.extend(_skin_market_hash_name(skin, stage) for skin in plan.inputs for stage in wears)
    if include_gold:
        names.extend(
            _skin_market_hash_name(skin, stage) for skin in plan.gold_inputs for stage in wears
        )
    return tuple(names)


def _mark_budget(names: Sequence[str], state: _State) -> None:
    """3.4: was nicht mehr angefragt wurde, steht sichtbar im Ergebnis (Umsetzung I)."""
    for name in names:
        if name not in state.done:
            state.skip(name, REASON_BUDGET)


def build_universe(
    schema: schema_pkg.Schema,
    collection_ids: Sequence[str],
    clients: Clients,
    request: search.SearchRequest,
    now: datetime,
    r: Any = None,
) -> BuildResult:
    """Universum der gewaehlten Collections bauen (3.4) und dabei das Budget halten.

    Die Anfragereihenfolge ist Entscheidung 2: erst die Outcome-Preise (mit den Gold-Preisen,
    Umsetzung G), dann je Input-Skin eine Listing-Seite, dann Orderbuch und Historie. Die
    Gold-Eingabestufe (Covert, Festlegung 18) folgt danach in derselben Ordnung. Ist das
    Budget leer, endet der Scan mit dem bis dahin gebauten Universum (Entscheidung 3);
    geschaetzt wird nichts (CLAUDE.md).
    """
    p = _params()
    plan = _plan(schema, collection_ids, p, request.include_gold)
    wears = _target_wears(request, p)
    gold_count = len(plan.gold_finishes) if request.include_gold else 0
    _check_limits(plan, gold_count, p)
    state = _State()
    universe = search.Universe(
        skins=plan.skins,
        collections=plan.collections,
        prices=state.prices,
        steam_listings=(),
        csfloat_listings=(),
        buy_orders=(),
        r=procurement.default_r() if r is None else r,
        gold_outcomes=schema_pkg.to_search_gold_outcomes(schema),
        gold_prices=state.gold_prices,
    )
    before = clients.budget.remaining
    seen_at = now.isoformat()
    exhausted = False
    try:
        _fetch_outcome_prices(plan, wears, clients, state)
        if request.include_gold:
            _fetch_gold_prices(plan, wears, clients, state)
        _fetch_listings(plan, wears, clients, state, universe, seen_at)
        _fetch_buy_orders(plan.inputs, wears, clients, state, now)
        _fetch_gold_listings(plan, wears, clients, state, universe, seen_at)
        _fetch_buy_orders(plan.gold_inputs, wears, clients, state, now)
    except steam_client.BudgetExhausted:
        exhausted = True
        _mark_budget(_all_names(plan, wears, request.include_gold), state)
    return BuildResult(
        universe=replace(
            universe,
            prices=dict(state.prices),
            gold_prices=dict(state.gold_prices),
            steam_listings=tuple(state.listings.values()),
            buy_orders=tuple(state.buy_orders),
        ),
        outcomes_in_universe=tuple(skin.skin_id for skin in plan.outcomes),
        inputs_in_universe=tuple(
            sorted({skin.skin_id for skin in plan.inputs + plan.gold_inputs})
        ),
        skipped=tuple(state.skipped),
        budget_exhausted=exhausted,
        requests_used=before - clients.budget.remaining,
        requests_limit=clients.budget.limit,
    )


def run_scan(
    schema: schema_pkg.Schema,
    collection_ids: Sequence[str],
    request: search.SearchRequest,
    clients: Clients,
    now: datetime,
) -> ScanResult:
    """Nutzerfluss 2-4: Universum bauen (3.4), dann die Kandidatensuche (3.3) darauf."""
    build = build_universe(schema, collection_ids, clients, request, now)
    return ScanResult(build=build, result=search.search(build.universe, request))
