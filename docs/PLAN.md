# CS2 Trade-up Scanner — Projektplan v7

**Ziel:** Eine Anwendung, die zu einem vom Nutzer vorgegebenen Höchstpreis Trade-up-Contracts
findet, die **bei Wiederholung im Durchschnitt Gewinn abwerfen** (EV nach Gebühren > Kosten)
und deren **Einzel-Gewinnchance über einer vom Nutzer gesetzten Schwelle** liegt (Default 50 %).
Gefundene Contracts werden mit allen für die Ausführung nötigen Daten angezeigt. Das
Handeln selbst bleibt beim Nutzer.

**Stand:** 06.09.2026, Version 7.1 (Review-Korrekturen eingearbeitet, siehe Änderungsprotokoll)

**Grundhaltung:** Wo eine Größe unsicher ist, rechnet die App **pessimistisch**. Ein
verworfener guter Contract kostet nichts; ein angezeigter schlechter kostet Geld.

Regel für dieses Dokument: Jede Zahl ist entweder (a) eine verifizierte Spielmechanik,
(b) ein gesetzter Parameter mit Default und Änderungsregel, oder (c) eine markierte
Annahme mit Verifikationsschritt und pessimistischem Platzhalter.

---

## Änderungsprotokoll v7 → v7.1

| # | Änderung |
|---|---|
| 26 | 3.1/1.3 (Live-Befund 2026-12-12, Freigabe des Nutzers 12.12.2026, umgesetzt in TASKS 19a–19c): (a) Jede echte Steam-Anfrage traegt zusaetzlich `Accept: */*`; ohne ihn beantwortet Steam `QueryPriceHistory` mit HTTP 429 (Ergaenzung zu #23). (b) Die Listing-Seite legt ihr SSR-JSON inzwischen in `<script type="application/json" id="valve-ssr-data">` ab, `renderContext` ist dort ein Objekt; die Form aus #22 (`window.SSR.renderContext=JSON.parse(…)`) wird weiter gelesen. Traegt die Seite den neuen Block, gilt nur er. (c) Ohne Login waehlt Steam die Waehrung nach dem Land der IP; per Parameter oder `qp` laesst sich EUR nicht erzwingen. Antworten in fremder Waehrung bleiben unbrauchbar (nie umrechnen, #21), werden aber dem Nutzer gemeldet. |
| 25 | Nutzerfluss 1/5: Die Weboberflaeche bekommt einen Einstiegspunkt (`cli serve`). Adresse und Port stehen als `web_host`/`web_port` in `params.yaml` — **Konfiguration, keine Mechanik**, wie `steam_country`/`steam_language`; im Code steht keine Zahl. Der Befehl baut den Scan aus derselben Stelle wie `cli scan`, laedt den letzten Scan beim Start und legt nach jedem fertigen Lauf einen neuen ab (v7.1 #24 bleibt unberuehrt). Eine Datenbank im Arbeitsspeicher (`--db :memory:`) wird abgelehnt: sie stirbt mit ihrer Verbindung, damit gaebe es weder Cache ueber Laeufe hinweg noch einen letzten Scan — ein Server, der vom Ueberdauern lebt, darf nicht in einem Modus laufen, der richtig aussieht und alles vergisst. Teamleiter-Entscheidung 11.09.2026. |
| 24 | Nutzerfluss 5/3.1: Das **Alter der Preisdaten** je Kandidat ist das Alter des `pricehistory`-Eintrags im `api_cache` fuer das Ziel-Outcome. Es wird angezeigt (Geviertstrich, wenn kein Eintrag vorliegt — nie eine 0) **und** bewertet, zweistufig: `price_age_notice_min` (Default 1440 = `price_cache_ttl_min.pricehistory`; der Preis waere bei einem Scan jetzt neu geholt worden) und `price_age_warn_min` (Default 10080 = 7 Tage, die Handelssperre aus `b2_trade_protection_days`/`t_days_default.hold`; der Preis ist aelter als die Haltefrist, die er bewerten soll). Unterhalb der ersten Schwelle erscheint nichts, dazwischen ein Hinweis, ab der zweiten eine Warnung. Die Stufe aendert nur die Anzeige: `sell(o)` und der EV bleiben unberuehrt — ein alter Preis wird nicht abgewertet, sondern kenntlich gemacht (nie schaetzen). Ohne Cache-Eintrag gibt es keine Stufe und keine Warnung, nur den Geviertstrich. Nutzerentscheidung 10.09.2026. |
| 23 | 3.1/1.3/3.4: Steam-Beta-Market **Query-Actions** als Primärweg: `GET https://steamcommunity.com/market/actions?q=<Aktion>&qp=<JSON-Array der Argumente>` bzw. `/market/orderbook?q=Load&qp=[appid, market_hash_name]`, Header `x-valve-request-type: queryAction`, Antwort `{"data": …}`; ohne Login, ohne `item_nameid`. Aktionen: `QueryListingsForItem` (qp = `[{appid, strItemName, filters, accessoryFilters, propertyFilters, start}]`; `propertyFilters` = `AssetPropertyFilter {property_id, float_min, float_max, int_min, int_max}`, Wear-Property-ID aus dem `AssetPropertySchema`; serverseitiger Float-Bereichsfilter für Weg B1; `strItemName` akzeptiert nur die Gruppen-ID `G…`, die je Market-Hash-Name über `QueryDescription` (qp = `[appid, market_hash_name]` → `market_bucket_group_id`) ermittelt und persistent in `market_groups` gehalten wird; die Wear-/Paintseed-Property-IDs werden einmalig aus dem `AssetPropertySchema` der Listing-Seite gelesen und in `asset_properties` persistiert), `QueryPriceHistory` (qp = `[appid, market_hash_name]` → `prices[{time, price_median (float-Text), purchases}]`, kein Session-Cookie), `orderbook/Load` (qp = `[appid, market_hash_name]` → `amtMaxBuyOrder`, `amtMinSellOrder`, `cBuyOrders`, `cSellOrders`, `rgCompact*`). Die Alt-Endpunkte (`priceoverview`, `pricehistory` mit Cookie, `itemordershistogram` mit `item_nameid`, Listing-Seite als HTML) bleiben Fallback; #20 gilt nur für den Alt-Endpunkt. Jede Query-Action zählt als eine Steam-Anfrage (3.4), Cache-TTL je Aktion nach `price_cache_ttl_min` (`listings`, `pricehistory`, `orderhistogram`). Facetten-Filter (`filters`) sind ungeklärt und werden nicht verwendet. Fixtures `tests/fixtures/steam_actions_*.json`. Nutzerentscheidung 07.09.2026. |
| 22 | 1.3: Float-Auflösung über die Steam-Market-Listing-Seite (Beta) statt CSFloat-Inspect-Endpoint: Die Seite `market/listings/730/<market_hash_name>` (leitet auf die Gruppen-URL `G…` weiter, `?start=&count=`) liefert ohne Login in `window.SSR.renderContext` (JSON) je Listing `listingid`, `assetid`, Preis und Gebühr in Cent (`unPrice`, `unFee`), `description.market_hash_name` sowie `asset_properties` mit Paintseed und Wear (`float_value`, Originaltext). Die CSFloat-Inspect-API lehnt Bots ab (429, 06.09.2026, Fixture `inspect_error_bots_not_allowed.json`); ein GC-Client ist nicht vorgesehen. Regeln: `float_value` wird als Originaltext übernommen (nie gerundet); Listing ohne `float_value` bleibt `float_unknown`; ein Parse-Fehler macht die gesamte Seite unbrauchbar (kein Listing der Seite ist Kandidat). Property-IDs werden aus dem in der Seite gelieferten `AssetPropertySchema` bestimmt, nicht hart kodiert. Offen: Filter je Wear-Stufe; bis dahin werden Seiten in Preisreihenfolge gelesen, Anfragebudget nach 3.4 („Listing-Seiten"), Cache-TTL `price_cache_ttl_min.listings`. Nutzerentscheidung 07.09.2026. |
| 20 | 3.1/1.2: `item_nameid` (für `itemordershistogram`) wird nie aus dem Seiten-HTML geparst (Steam-Beta-Listing-Seite enthält `Market_LoadOrderSpread` nicht mehr), sondern je Market-Hash-Name persistent in der DB gehalten (Tabelle `item_nameids`, einmalig ermittelt/nachgetragen). Ohne bekannte `item_nameid` ist ein Skin für `itemordershistogram` nicht abfragbar und fällt pessimistisch aus dem Universum, bis die ID nachgetragen ist. Nutzerentscheidung 06.09.2026. |
| 21 | 3.1/1.2: Cache der Endpunkt-Antworten mit den TTLs aus `price_cache_ttl_min` liegt persistent in der DB (Tabelle `api_cache`), damit das Anfragebudget je Scan (3.4) über Scans hinweg gilt. Das 30-Tage-Fenster für `pricehistory`/`V_tag` steht als `pricehistory_window_days` in params.yaml; `appid` und Währungs-ID des Steam-Markts als `steam_appid`/`steam_currency_id`. Steam-Wallet des Nutzers läuft in EUR: „S" ist das EUR-Wallet, `r` misst CSFloat-EUR gegen Wallet-EUR (A6). |
| 19 | 2.3: Outcomes ohne Float-Range (Vanilla-Messer) erhalten `sell(o)` ohne Wear-Stufe aus dem einen Marktpreis des Items; `outFloat_o` entfällt (`float_unknown`). Grundlage: Nutzer-Verifikation 06.09.2026. |

## Änderungsprotokoll v6 → v7

| # | Änderung |
|---|---|
| 1 | Gebührenformel korrigiert: Steam schlägt die Gebühr auf den Verkäufererlös **auf**. Netto = `P / 1.15` (≈ 0.870 P), nicht `0.85 P`. Stückweise Formel mit Mindestgebühren in „Definitionen". |
| 2 | Drei Beschaffungswege statt zwei: A (Buy Orders), B1 (Steam-Listings direkt, Float aufgelöst), B2 (CSFloat). Konsistent in 0.1, 3.2, 3.3. |
| 3 | Listing-Tiefe für Weg A misst Durchsatz (Verkäufe/Tag), nicht offene Listings. |
| 4 | Vorfilter in 3.3 prüft gegen Untergrenze von `C_in`, nicht gegen `C_max`. |
| 5 | `C_in` (ohne Churn) und `C_total` (mit Churn) getrennt. ROI und HitRate laufen gegen `C_total`. |
| 6 | Anfragebudget je Scan und daraus abgeleitete Universumsgröße (3.4). Cache-TTL für `itemordershistogram` gesetzt. |
| 7 | `p` wird pessimistisch geschätzt: Gleichverteilung × Faktor 0.5, bis gemessen. A4 wird als erste Annahme gemessen. |
| 8 | `pricehistory` korrekt beschrieben: Stundenmediane mit Volumen, nicht Einzelverkäufe. P25 ist volumengewichtet über Mediane. |
| 9 | Steam-Preisobergrenze und Wallet-Limit als Regeln (Outcomes über Cap: `sell = 0`). Annahmen A9, A10. |
| 10 | „Skin in mehreren Kisten" präzisiert: ein Skin hat genau eine Collection. |
| 11 | Bankroll-Regel aus dem App-Plan in „Betriebsregeln" (Anhang C) verschoben; App warnt nur bei `C_max > position_size × Bankroll`, wenn Bankroll eingetragen ist. |
| 12 | Rangfolge der Stopp-Regeln: die erste, die greift. |
| 13 | Alle Beträge in S. |
| 14 | Testkäufe für `p` in Phase 4 als benannte Ausnahme mit Budget. |
| 15 | `max_repeats`-Konstante als Parameter `repeat_divisor`. |
| 16 | Exklusive Zuordnung von Listings zu Kandidaten in der Anzeige. |
| 17 | Zeitschätzung angepasst. |
| 18 | HitRate zählt Break-even nicht als Treffer (`>`). |

Ältere Protokolle (v2→v6) sind in den Vorversionen dokumentiert. Kurzfassung der dort
verifizierten Mechanik: 5er-Covert→Gold seit 22.10.2025; Souvenir-Inputs seit 22.05.2026,
Output immer normal; normalisierte Float-Formel und 10-%-Regel seit 02.10.2024.

---

## Nutzerfluss (was die App am Ende tut)

```
1. Eingabe:   C_max   Höchstpreis je Contract (S, Gesamtkosten inkl. Churn)
              HR_min  Mindest-Gewinnchance, Default 0.50
              optional: Ziel-Wear, Rarity-Stufe, nur 10er / nur 5er, StatTrak ja/nein,
                        Bankroll (nur für Warnung, siehe Anhang C)
2. Suche:     Rückwärtssuche (3.3) über die Datenbank, gefiltert auf C_total ≤ C_max
3. Rechner:   pro Kandidat P(o), outFloat_o, sell(o), EV, ROI, HitRate
4. Filter:    ROI > 0  UND  HitRate ≥ HR_min  UND  Beschaffbarkeit  UND  Output-Liquidität
5. Anzeige:   sortiert nach EV absteigend, je Kandidat:
              - die n konkreten Inputs: Skin, exakter Float, norm_i, Preis, Listing-Link, Weg
              - Status: exakt (alle Floats bekannt) oder geplant (Float-Budget je offenem Slot)
              - Outcome-Tabelle: Skin, exakter outFloat_o, Wear, P(o), sell(o), Gewinn/Verlust
              - C_in, churn_cost, C_total, EV, ROI, HitRate, T_beschaffung, max_repeats,
                Alter der Preisdaten
              - Markierung, wenn ein Input-Listing auch in einem anderen angezeigten
                Kandidaten steckt (siehe 3.5)
```

**Warum zwei Kriterien:** HitRate sagt, wie oft ein einzelner Contract im Plus endet. EV sagt,
ob Wiederholung Geld bringt. Beides ist unabhängig (60 % Chance auf 11 S und 40 % auf 5 S bei
10 S Kosten: HitRate 60 %, EV 8,60 S, Verlust bei Wiederholung). Da der Zweck die
Wiederholung ist, entscheidet `ROI > 0`; `HR_min` ist der Varianzfilter. Der Nutzer kann
ihn senken, aber die App zeigt nie Contracts mit `ROI ≤ 0`.

---

## Definitionen und Notation

| Symbol | Bedeutung | Einheit |
|---|---|---|
| `n` | Anzahl Inputs: 10 (Standard) oder 5 (Covert → Gold) | — |
| `float_i`, `min_i`, `max_i` | Roh-Float und Float-Range des Input-Skins i | — |
| `norm_i` | `(float_i − min_i) / (max_i − min_i)` | [0,1] |
| `avgNorm` | `Σ norm_i / n` | [0,1] |
| `outFloat_o` | `min_o + avgNorm × (max_o − min_o)` für Outcome o | — |
| `P(o)` | Wahrscheinlichkeit von Outcome o | — |
| `P` | Käuferpreis eines Items auf dem Steam Market (das, was in Listings und `pricehistory` steht) | S |
| `net(P)` | Verkäufer-Nettoerlös bei Käuferpreis P, siehe unten | S |
| `r` | Wechselkurs Steam-Guthaben → Euro, `r ∈ (0,1)`; nur für Weg B2 und Reporting | E/S |
| `sell(o)` | Realisierbarer Nettoerlös von o in S, siehe 3.1 | S |
| `L(o)` | Liquiditätsabschlag für o, `L ∈ [0,1]`, siehe 3.1 | — |
| `C_in` | Kaufpreis der n Inputs (ohne Churn) | S |
| `churn_cost` | Reject-Verluste bei Weg A (3.2); 0 bei B1/B2 | S |
| `C_total` | `C_in + churn_cost` | S |
| `EV` | `Σ_o P(o) × sell(o) × (1 − L(o))` | S |
| `ROI` | `EV / C_total − 1` | — |
| `HitRate` | `Σ_o P(o) × [sell(o) × (1 − L(o)) > C_total]` — Break-even ist kein Treffer | — |
| `p` | Trefferquote bei Weg A: Anteil zufällig erhaltener Items mit `norm ≤ Float-Budget`. Funktion von (Skin, Float-Budget), nicht Skin-Konstante | — |

**Steam-Gebühr (verifizierte Mechanik):** Der Verkäufer nennt seinen Erlös `X`; der Käufer
zahlt `X + fee_steam(X) + fee_game(X)` mit `fee_steam = max(0.01, floor(0.05·X))` und
`fee_game = max(0.01, floor(0.10·X))`. Umgekehrt aus dem Käuferpreis P:

```
net(P) = größtes X mit X + fee_steam(X) + fee_game(X) ≤ P
```

Näherung für P ≥ 1,00 S: `net(P) ≈ P / 1.15`. Für P < 1,00 S muss die exakte
stückweise Rechnung verwendet werden (Mindestgebühren dominieren). Die Engine implementiert
nur die exakte Variante; die Näherung dient dem Verständnis.

**Wear-Stufen:** FN `[0, 0.07)`, MW `[0.07, 0.15)`, FT `[0.15, 0.38)`, WW `[0.38, 0.45)`,
BS `[0.45, 1.0]`. Obergrenze exklusiv (Annahme A5). Die Engine rechnet in float64 und zieht
beim Targeting `ε = 1e−4` von jeder Wear-Obergrenze ab.

**Grundsatz Float vs. Wear:**

| Wo | Was wird verwendet |
|---|---|
| Simulation: `norm_i`, `avgNorm`, `outFloat_o` | **exakter Float** jedes konkreten Inputs, volle Genauigkeit |
| Preis-Lookup: `sell(o)`, `P` | Wear-Stufe, abgeleitet aus dem exakten `outFloat_o` |
| Anzeige | beides |

Ein Input ohne aufgelösten Float wird nie mit einem Schätzwert gerechnet; er bekommt Status
`float_unknown` und wird nur über ein Float-Budget geplant (1.3, 5.1).

---

## Phase 0 — Rahmen festlegen

### 0.1 Erfolgskriterium

Ein Kandidat ist ein **Treffer**, wenn alle Bedingungen gelten:

0. `C_total ≤ C_max`
1. `ROI ≥ ROI_min` (Default +10 %; harte Untergrenze 0, nicht unterschreitbar)
2. `HitRate ≥ HR_min` (Nutzereingabe, Default 50 %)
3. **Beschaffbarkeit** je Weg:
   - **A (Buy Orders):** `T_beschaffung = ceil(10/p) / V_tag ≤ T_max` mit `V_tag` = Verkäufe pro Tag zu Käuferpreis ≤ Orderpreis aus `pricehistory` (30-Tage-Mittel), `T_max` Default 5 Tage.
   - **B1 (Steam-Listings):** Es existieren zum Scanzeitpunkt n Listings mit aufgelöstem Float, `norm ≤ Float-Budget`, deren Summe `≤ C_in`.
   - **B2 (CSFloat):** wie B1, Preise `/ r`.
4. **Output-Liquidität:** Jedes Outcome mit `P(o) ≥ 5 %` hat in `pricehistory` in den letzten 30 Tagen Volumen ≥ `N_sales_min` (Default 10) in der resultierenden Wear. Sonst `sell(o) = 0`.
5. **Steam-Verkäuflichkeit:** `sell(o) = 0` für jedes Outcome, dessen P25-Käuferpreis über `steam_max_price` liegt (Annahme A9).

**Wiederholbarkeit:** `max_repeats = min(Beschaffbare Inputs / n, V_30d(Output) / repeat_divisor)`
mit `repeat_divisor` Default 3. Obergrenze, keine Zusage; wird angezeigt.

### 0.2 Varianz (zur Einordnung, keine App-Logik)

Beispiel: Einsatz 100 S, 20 % → 400 S, 80 % → 40 S. EV 112 S, ROI +12 %. `0.8¹⁰ ≈ 10,7 %`
für zehn Fehlschläge in Folge ab einem gegebenen Zeitpunkt; über 50 Contracts liegt die
Wahrscheinlichkeit, so eine Strähne mindestens einmal zu sehen, bei rund 60 %. Deshalb
`HR_min` als Varianzfilter und die Betriebsregeln in Anhang C.

### 0.3 Cashflow

```
T_slot = T_beschaffung + T_hold + T_verkauf
Default (bis gemessen): 5 d + 7 d + 4 d = 16 d
```
`T_hold` = 7 Tage Market-Sperre auf dem Output, pessimistisch angenommen (A3). Alle drei
Werte werden aus dem Trade-Log gemessen und quartalsweise ersetzt.

---

## Phase 1 — Datenschicht

### 1.1 Statische Daten (versioniert, mit Quellen-Hash)

**Pro Skin (Pflichtfelder):** `skin_id`, Name, Waffe, **genau eine** Collection, Rarity,
`min_float`, `max_float`, `has_stattrak`, `has_souvenir`,
`phase_variant ∈ {none, doppler, gamma_doppler, gem}` → wenn ≠ none: aus dem Scan ausgeschlossen.

Ein Skin gehört im Schema genau einer Collection. Was in mehreren Kisten vorkommt, sind
**Messer- und Handschuh-Finishes** im Gold-Pool; diese werden pro Kiste im `gold_pool`
referenziert, nicht als Skin-Attribut.

**Pro Collection:** Typ ∈ {case, map, other}; besetzte Rarity-Stufen; `gold_pool` als Liste
`(model, finish, is_glove)` (leer bei Map-Collections); Anzahl Outcomes je Rarity-Stufe
(abgeleitet).

**Quellen:** ByMykel/CSGO-API; Gegenprobe CSFloat-Schema-Endpoint.
**Gate:** Float-Ranges von 20 zufälligen Skins gegen aufgelöste Listings geprüft; Gold-Pools
von 5 Kisten gegen In-Game-Kisteninhalt geprüft.

### 1.2 Trade-Log (SQLite, ab Tag 1)

```
purchases: id, asset_id, skin_id, float, price, currency ∈ {S,E}, marketplace,
           way ∈ {A,B1,B2}, bought_at, purpose ∈ {input, reject, p_test},
           contract_id (nullable), hold_until
sales:     id, asset_id, buyer_price, net, currency, marketplace, sold_at, listed_at,
           purpose ∈ {output, reject}
contracts: id, executed_at, n, input_asset_ids[], is_stattrak, avgNorm_predicted,
           outcome_asset_id, outcome_skin_id, outFloat_predicted, outFloat_actual,
           C_in, churn_cost, revenue, roi_realised
fx_rates:  measured_at, r, method
item_nameids: market_hash_name, item_nameid, recorded_at, source      # v7.1 #20
api_cache:    endpoint, key, fetched_at, body                          # v7.1 #21
market_groups: market_hash_name, group_id, bucket_id, recorded_at      # v7.1 #23
asset_properties: name, property_id, recorded_at                        # v7.1 #23
```
Beträge in Cent als Integer. `roi_realised = revenue / (C_in + churn_cost) − 1`.

### 1.3 Float-Auflösung je Listing

Steam-Listings zeigen keinen Float, nur den Inspect-Link. Auflösung über CSFloat-Inspect-
Endpoint oder eigenen Game-Coordinator-Client:

```
listings: listing_id, marketplace, skin_id, price, inspect_link, float (Text, nullable),
          paintseed, resolved_at, seen_at, gone_at
```

- Kein Listing ohne `float` gilt als Input-Kandidat für B1/B2.
- Reihenfolge: Preisfilter (`price ≤ C_max / n`) → Float-Auflösung → Simulation.
- `float` als Text der Originalquelle, Umwandlung in float64 erst in der Engine.
- CSFloat-Listings liefern den Float direkt.
- Rate Limit Inspect: `inspect_rate_limit_per_sec` (Default 1), Teil des Anfragebudgets (3.4).
- **v7.1 #22:** Steam-Listings werden über das SSR-JSON der Listing-Seite aufgelöst (Beta-Market),
  nicht über den CSFloat-Inspect-Endpoint (lehnt Bots ab). Details im Änderungsprotokoll.

**Gate:** 50 Steam-Listings aufgelöst; 10 Stichproben gegen In-Game-Wert identisch (A8).

---

## Phase 2 — Engine (offline)

### 2.1 Wahrscheinlichkeiten

```
10er:  P(c) = Inputs aus c / 10;   P(o in c) = P(c) / |Outcomes nächste Stufe in c|
5er:   P(k) = Inputs aus k / 5;    Pool(k) = gold_pool(k), bei StatTrak nur is_glove = false
       P(o in k) = P(k) / |Pool(k)|
```
A1: Gleichverteilung im Gold-Pool über alle `(model, finish)`, keine Zwischenstufe. Bis
verifiziert: 5er-Pfad nur im Paper-Trading.
A2: 5er-Input aus Collection ohne Gold-Pool → Engine lehnt ab.
Souvenir-Input = normales Item derselben Collection/Rarity; Preis-Lookup mit `is_souvenir`.

### 2.2 Float

Formel wie in „Definitionen". Unit-Test AK-47 Safari Mesh (0.06–0.80, 0.069999 → norm 0.0135).
Filler-Suche sortiert nach `norm_i` aufsteigend, sekundär nach Preis.

### 2.3 Output-Wear und Preis je Outcome

`outFloat_o` je Outcome → Wear → `sell(o)` für diese Wear. Preis nur pro Wear (Datenquelle
kennt keinen Float), was Low-Float-Outputs unterschätzt. Gewollt.

**Outcomes ohne Float-Range (Vanilla-Messer im Gold-Pool):** Diese Items haben keinen
Float und genau einen Marktpreis. `sell(o)` wird ohne Wear-Stufe aus `pricehistory` bzw.
`priceoverview` des Items bestimmt (Market-Hash-Name ohne Wear-Suffix, z. B. `★ Bayonet`);
`outFloat_o` entfällt und wird als `float_unknown` angezeigt. Liquiditätsregel,
`steam_max_price` und der Gold-Abschlag `L(o)` gelten unverändert. Verifiziert vom Nutzer
am 06.09.2026 (kein Float, ein Preis).

### 2.4 Regeln (Fehler bei Verstoß)

n = 10 gleiche Rarity ≤ Classified | n = 5 alle Covert | StatTrak-Status identisch |
Souvenir nur non-StatTrak | kein `phase_variant ≠ none` in Inputs oder Outcome-Pool |
5er: jede Input-Collection mit `gold_pool` (A2) | `min_i ≤ float_i ≤ max_i`

### 2.5 Gate zu Phase 3

Drei reale Contracts (eigene oder dokumentierte mit Asset-IDs), Input-Floats aus Inspect-Links,
`outFloat` auf 1e−5 identisch, `P(o)` als Bruch verglichen, mindestens ein Mischcontract.

---

## Phase 3 — Preise, Beschaffung, Kandidatensuche

### 3.1 Währungsraum und Preisquelle

Alles in S. Outputs und Rejects werden auf Steam verkauft. `r` nur für Weg B2 und Reporting.

| Endpunkt | Liefert | Login | Cache-TTL |
|---|---|---|---|
| `priceoverview` | Median 24 h, niedrigstes Listing, Volumen | nein | 60 min |
| `pricehistory` | **Stundenmediane mit Stückzahl** (letzter Monat), davor Tagesmediane | Session-Cookie | 24 h |
| `itemordershistogram` | Buy-/Sell-Orders mit Tiefe | nein | 10 min |

`pricehistory` liefert keine Einzelverkäufe. Alle „Perzentile" sind **volumengewichtet über
Stundenmediane**. `pricehistory` nur über ein separates, nicht handelndes Konto abrufen.

**Realisierbarer Erlös:**
```
P25 = volumengewichtetes 25. Perzentil der Stundenmediane von o in Wear w, 30 d
sell(o) = net(P25)                      # exakte Gebührenformel
sell(o) = 0, wenn Volumen_30d < N_sales_min oder P25 > steam_max_price
Fallback ohne pricehistory: sell(o) = net(höchste Buy Order)
```

**Liquiditätsabschlag `L(o)`:** Volumen/30 d ≥ 100 → 0.00; 30–99 → 0.05; 10–29 → 0.15;
< 10 → `sell = 0`. Gold-Outputs zusätzlich +0.10, bis ≥ 10 verkaufte Gold-Outputs im Log.

**Wechselkurs `r`:** Median über 20 liquide Referenz-Items von
`CSFloat-Median-Sale / Steam-Median-Käuferpreis`, wöchentlich. Außerhalb `[0.6, 0.95]`:
Messung prüfen. Bis zur ersten Messung pessimistisch `r = 0.70`.

### 3.2 Drei Beschaffungswege

`C_total = min` über die verfügbaren Wege; alle werden gerechnet, der gewählte Weg wird
angezeigt.

**Weg A — Steam Buy Orders (Float unbekannt, Status „geplant")**
```
p          = p_uniform(skin, Float-Budget) × p_pessimism        (p_pessimism Default 0.5, A4)
Käufe      = ceil(10 / p)
Rejects    = Käufe − 10
Verlust_je_Reject = P_order − net(P_order)                       # Rückverkauf zum Orderpreis
churn_cost = Rejects × Verlust_je_Reject
C_in       = 10 × P_order
T_beschaffung = Käufe / V_tag
```
Bei `P_order = 0.19`: `net = 0.17`, Verlust 2 ct je Reject. Mit `p = 0.125` (0.25 × 0.5):
80 Käufe, 70 Rejects, `churn_cost = 1,40 S` auf `C_in = 1,90 S`. Weg A ist damit fast
immer teurer als B1 — das ist die pessimistische Absicht. Rejects dürfen als Inputs für
andere Contracts mit höherem Float-Budget weiterverwendet werden; dann wird ihr Verlust
dem neuen Contract nicht erneut angerechnet.

`p_uniform` = Anteil von `[min, max]`, der `norm ≤ Budget` erfüllt = Budget selbst (bei
Gleichverteilung des Roh-Floats). `p_pessimism` bleibt 0.5, bis A4 mit ≥ 100 Käufen gemessen
ist; dann wird die gemessene Verteilung direkt verwendet.

**Weg B1 — Steam-Listings direkt (Float aufgelöst, Status „exakt")**
```
C_in = Σ Käuferpreis der n günstigsten aufgelösten Listings mit norm ≤ Float-Budget
churn_cost = 0
T_beschaffung = 0 (sofort kaufbar)
```
Primärer Weg. Ausführungsrisiko: Listings verschwinden zwischen Anzeige und Kauf (5.1).

**Weg B2 — CSFloat-Listings (Float bekannt, Euro)**
```
C_in = [Σ CSFloat-Preis + Käufergebühren] / r
churn_cost = 0
T_beschaffung = 0 + ggf. 7 d Trade Protection (A3, pessimistisch: 7 d)
```

### 3.3 Kandidatensuche — Algorithmus

```
Eingabe: C_max, HR_min
für jede Ziel-Wear w in [FN, MW]:
  für jedes Outcome o mit sell(o) > 0:
    avgNorm_max = (upper(w) − ε − min_o) / (max_o − min_o);  wenn ≤ 0: weiter
    für jede Collection c, die o enthält:
      C_lower = n × günstigster Käuferpreis der Vorstufe in c        # Untergrenze von C_in
      # Vorfilter HitRate (Single-Collection, Gleichverteilung):
      #   Anteil der Outcomes o' in c mit sell(o') × (1 − L) > C_lower muss ≥ HR_min sein,
      #   sonst weiter. (Prüft gegen C_lower, nicht gegen C_max.)
      wenn C_lower > C_max: weiter
      für jeden Weg in [B1, B2, A]:
        Inputs = n günstigste zulässige Items (B1/B2: aufgelöst, norm ≤ avgNorm_max;
                 A: Float-Budget je Slot = avgNorm_max)
        wenn < n: weiter
        C_total berechnen; wenn > C_max: weiter
        Kandidat rechnen (2.1–2.3), Treffer-Test (0.1)
    # 9/1 und 8/2: Filler aus c' mit norm minimal; Outcomes von c' mit echten Preisen
```
Freigabe-Reihenfolge: Single-Collection → 9/1 → 8/2; mehr erst nach Phase 4.

**Gate:** Über 7 Tage ≥ 5 Treffer, Beschaffbarkeit für jeden manuell bestätigt.

### 3.4 Anfragebudget und Universum

Steam: `steam_rate_limit_per_min` (Default 20). Inspect: `inspect_rate_limit_per_sec` (1).
Bei `scan_interval_min = 30` stehen je Scan **600 Steam-Anfragen** und **1.800 Inspect-Anfragen**
zur Verfügung. Daraus folgt die Größe des beobachteten Universums:

- `priceoverview` stündlich für alle Outcomes im Universum → `U_out ≤ 300` Outcomes
  (150 Anfragen je 30-min-Scan im Mittel)
- `itemordershistogram` je Vorstufen-Skin alle 10 min → `U_in ≤ 200` Input-Skins
- Rest für Listing-Seiten und `pricehistory`-Nachladen
- Inspect: neue Listings innerhalb des Preisfilters, FIFO, Überhang in den nächsten Scan

`U_out` wird nach Volumen × Preis (Liquidität) gewählt und wöchentlich neu bestimmt. Was nicht
im Universum ist, wird nicht gescannt — das steht sichtbar in der App.

### 3.5 Exklusive Zuordnung

Ein Listing darf in der Anzeige nur **einem** Kandidaten zugeordnet werden. Die Suche
vergibt Listings in EV-Reihenfolge; ein Kandidat, dem dadurch ein Input fehlt, wird mit
dem nächstgünstigeren Listing neu gerechnet oder fällt heraus. Bei Weg A (Buy Orders)
gibt es keine Exklusivität, aber die Anzeige addiert den Durchsatzbedarf aller
angezeigten A-Kandidaten auf demselben Skin.

---

## Phase 4 — Paper-Trading (4 Wochen, ≥ 20 Kandidaten)

Nach 7 und 14 Tagen je Kandidat: `inputs_fillable`, `output_price_drift`, `ttl_hours`.

**Benannte Ausnahme:** Zur Messung von `p` (A4) werden reale Käufe mit `purpose = p_test`
getätigt, Budget `p_test_budget` (Default 20 S), Rückverkauf eingerechnet. Das ist die einzige
Geldbewegung in Phase 4.

**Gate:** ≥ 20 Kandidaten nachkontrolliert **und** ≥ 5 davon nach 7 Tagen noch Treffer **und**
A4 gemessen (≥ 100 Käufe über ≥ 3 Skins). Sonst kein Übergang zu Phase 5.

---

## Phase 5 — Ausführung

Zustandsautomat je Contract:
```
PLANNED → BUYING(k/n) → READY → EXECUTED → LISTED → SOLD
               ↓
           ABORTED (Rückverkauf der k gekauften Inputs, Verlust ins Log)
```
Nach jedem Kauf: reale Floats einsetzen, Restbudget
`= (n × avgNorm_max − Σ norm_gekauft) / (n − k)`; Neuberechnung von `C_total` und ROI.
**Abbruch**, wenn ROI der Restbeschaffung (sunk cost ignoriert) < 0 oder Restbudget < kleinstes
verfügbares `norm`.

Risiken im Automat: verschwindende Listings (B1/B2), Trade Protection (B2, A3),
7-Tage-Sperre auf Steam-Käufen (Rejects).

## Phase 6 — Betrieb

Cron 30 min; SQLite mit täglichem Backup; Alerts nur bei Treffern; eigener Server erst bei
`ttl_hours`-Median < 1 h. Positionsgröße nach Anhang C.

---

## Roadmap

| Phase | Gate | Aufwand |
|---|---|---|
| 0 | Nutzerfluss und Parameter in `params.yaml` | 1 Abend |
| 1 | Float-Ranges/Gold-Pools verifiziert; Trade-Log; Float-Auflösung läuft (A8) | 2 Wochenenden |
| 2 | 3 reale Contracts auf 1e−5 nachgerechnet | 1 Wochenende |
| 3 | ≥ 5 Treffer in 7 Tagen; Anfragebudget hält | 2 Wochenenden |
| 4 | ≥ 20 Kandidaten nachkontrolliert, ≥ 5 halten, A4 gemessen | 4 Wochen nebenher |
| 5 | Zustandsautomat mit ABORT getestet; erster Contract | 1 Wochenende |
| 6 | 30 echte Contracts, `ROI_realisiert ≥ ROI_min` | laufend |

---

## Anhang A — Annahmenregister

Solange eine Annahme offen ist, gilt im Code die **pessimistische** Variante (Spalte „Platzhalter").

| # | Annahme | Platzhalter bis Verifikation | Verifikation | Bis |
|---|---|---|---|---|
| A1 | Gold-Pool gleichverteilt über `(model, finish)` | 5er nur Paper-Trading | ≥ 200 dokumentierte 5er-Contracts | Ende Ph. 4 |
| A2 | 5er-Input ohne Gold-Pool: abgelehnt oder renormiert? | ablehnen | 1 Testcontract oder Quelle | Ende Ph. 4 |
| A3 | Trade-protected / market-gesperrte Items sofort in Contracts nutzbar; Output ohne Hold | 7 d Hold auf Output, +7 d für B2 | je 1 Test mit Consumer-Items | Ende Ph. 2 |
| A4 | Float-Verteilung bei Buy-Order-Käufen. **Erwartet: nach oben verzerrt** (Low-Floats gehen auf CSFloat) | `p_pessimism = 0.5` | ≥ 100 Käufe, ≥ 3 Skins, Phase 4 | Ende Ph. 4 |
| A5 | Wear-Grenzen exklusiv oben | ε-Abstand | Listing exakt an Grenze prüfen | Ende Ph. 2 |
| A6 | `r` in 0.75–0.85 | `r = 0.70` | Messung nach 3.1 | Ph. 3 |
| A7 | `pricehistory` stabil abrufbar, Rate Limit hält | Fallback Buy Order | 24-h-Test | Ph. 3 |
| A8 | Inspect-Auflösung liefert exakten Float | Listing ohne Float unbrauchbar | 10 Stichproben | Ph. 1 |
| A9 | Steam-Market-Maximalpreis je Transaktion | `steam_max_price = 1800 S` | Steam-Support-Seite / Test | Ph. 1 |
| A10 | Steam-Wallet-Obergrenze | Bankroll ≤ 1800 S annehmen | Steam-Support-Seite | Ph. 1 |

## Anhang B — Parameterdatei (`params.yaml`)

```yaml
roi_min: 0.10                 # harte Untergrenze 0
hitrate_min_default: 0.50     # Nutzereingabe
c_max_default: 2000           # Cent, Nutzereingabe
n_sales_min: 10
t_max_days_way_a: 5
repeat_divisor: 3
epsilon_wear: 0.0001
fee_steam: 0.05               # exakte stückweise Formel, siehe Definitionen
fee_game: 0.10
fee_min_cent: 1
steam_max_price: 180000       # Cent, A9, pessimistisch
fx_r_initial: 0.70            # A6, pessimistisch
p_pessimism: 0.5              # A4
p_test_budget: 2000           # Cent, Phase 4
liquidity_discount: {ge100: 0.00, ge30: 0.05, ge10: 0.15}
gold_extra_discount: 0.10
scan_interval_min: 30
steam_rate_limit_per_min: 20
inspect_rate_limit_per_sec: 1
universe_max_outcomes: 300
universe_max_inputs: 200
price_cache_ttl_min: {priceoverview: 60, pricehistory: 1440, orderhistogram: 10, listings: 10}
t_days_default: {procure: 5, hold: 7, sell: 4}

# Wear-Grenzen (A5), Obergrenze exklusiv
wear_bounds: {FN: [0.00, 0.07], MW: [0.07, 0.15], FT: [0.15, 0.38], WW: [0.38, 0.45], BS: [0.45, 1.00]}

# Spielmechanik (verifiziert, 2.4/2.1). Keine Stellschrauben.
n_inputs_standard: 10
n_inputs_gold: 5
rarity_order: [consumer, industrial, milspec, restricted, classified, covert]
rarity_max_standard_input: classified
rarity_gold_input: covert
phase_variant_none: none

sell_price_percentile: 0.25   # 3.1, "P25"
b2_trade_protection_days: 7   # 3.2, A3
target_wears: [FN, MW]        # 3.3
position_size: 0.025          # Anhang C, nur fuer die Warnung

# Steam-Market-API (3.1/3.4, v7.1 #21/#23)
steam_appid: 730
steam_currency_id: 3          # EUR
pricehistory_window_days: 30
price_age_notice_min: 1440    # v7.1 #24, = price_cache_ttl_min.pricehistory
price_age_warn_min: 10080     # v7.1 #24, = 7 d Handelssperre
steam_country: DE
steam_language: german
web_host: 127.0.0.1          # v7.1 #25, Weboberflaeche; Konfiguration, keine Mechanik
web_port: 8765               # v7.1 #25, Weboberflaeche; Konfiguration, keine Mechanik
```

Der Block oben ist die vollstaendige Liste; `params.yaml` fuehrt zusaetzlich `verified:` mit dem
Stand der Annahmen aus Anhang A.

Jede Änderung ist ein Commit mit Begründung. Einweg-Parameter werden im CI geprüft.

## Anhang C — Betriebsregeln (nicht Teil der App-Logik)

Diese Regeln gelten für den Nutzer, nicht für die Suche. Die App kennt sie nur, wenn eine
Bankroll eingetragen ist, und warnt dann.

| Regel | Wert | Änderungsregel |
|---|---|---|
| Positionsgröße je Contract | ≤ 2,5 % der Bankroll | Erhöhung auf max. 3 % erst nach 30 Contracts mit `ROI_realisiert ≥ ROI_min` |
| Testbudget (Netto-Verlust, dann Stopp) | 300 S | Nur nach oben, nur nach ≥ 30 Contracts mit `ROI_realisiert > 0` |
| Drawdown-Stopp | −25 % der Startbankroll | Nie |
| Rangfolge der Stopps | **die erste, die greift** | — |
| Mindestanzahl Contracts vor Bewertung | 30 | Nie |
| Minimale realisierte Hit-Rate über die ersten 30 | 20 % | Nur nach unten, wenn `ROI_realisiert ≥ ROI_min` |
| Minimaler realisierter ROI über die ersten 30 | +5 % | Nur nach unten mit Paper-Trading-Beleg |

Warnung in der App: `C_max > position_size × Bankroll` → Hinweis, keine Sperre.
