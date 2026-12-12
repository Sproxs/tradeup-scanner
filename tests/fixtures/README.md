# Fixtures

Alle Netzwerkdaten für Tests liegen hier. Tests dürfen nie live abrufen (conftest.py).

| Datei | Für Schritt | Wer liefert | Format |
|---|---|---|---|
| `contracts_real.json` | 3 | Nutzer | siehe `contracts_real.example.json` |
| `skins_snapshot.json` | 7 | Nutzer (ByMykel/CSGO-API Download) | Original-JSON |
| `steam_priceoverview_*.json` | 9 | Nutzer | Original-Antwort |
| `steam_pricehistory_*.json` | 9 | Nutzer | Original-Antwort |
| `steam_orderhistogram_*.json` | 9 | Nutzer | Original-Antwort |
| `*.synthetic.json` | 9 | Platzhalter dieses Repos | Format der Original-Antwort, erfundene Werte |
| `inspect_*.json` | 10 | Nutzer | Original-Antwort |

Floats **immer als String** ablegen, nie als JSON-Zahl (Rundungsverlust).


## Vorhandene Fixtures

- `contracts_real.json`: 3 Contracts des Nutzers vom 2026-09-01 (a: 9/1-Misch Boreal/Harlequin, b: Single Harlequin, c: 4 Collections). Float-Ranges aus ByMykel/CSGO-API (2026-09-06). Asset-IDs noch TODO.
- `skins_snapshot.json`: ByMykel/CSGO-API `public/api/en/skins.json`, abgerufen 2026-09-06, sha256 `7aeb9582c5f3308be78c78d2fd3681e3c469c67c0aeeeb7a9e54adb5c3be32d7`, 2126 Einträge.
- `steam_priceoverview_ak47_safari_mesh_ft.json`, `steam_pricehistory_ak47_safari_mesh_ft.json`: Nutzer, 2026-09-06, EUR (`currency=3`), AK-47 | Safari Mesh (Field-Tested); pricehistory eingeloggt abgerufen, 5378 Punkte bis 2026-09-06 16:00 UTC.

## Synthetische Platzhalter (Schritt 9)

Diese drei Dateien sind **nicht** aufgezeichnet, sondern nachgebaut. Sie tragen `.synthetic`
im Namen und werden ersetzt, sobald der Nutzer die echte Antwort liefert; die Tests haengen
nur an den Werten, nicht an der Herkunft.

- `steam_priceoverview_notfound.synthetic.json`: Antwort auf einen unbekannten
  Market-Hash-Name, exakt `{"success":false}`.
- `steam_pricehistory_illiquid.synthetic.json`: 40 Tagespunkte (Jul 29 - Sep 06 2026, je
  01:00 UTC) mit Volumen "0"/"1", Summe im 30-Tage-Fenster vor 2026-09-06T17:00Z = 5, also
  unter `n_sales_min`. Format wie `steam_pricehistory_ak47_safari_mesh_ft.json`.
- `steam_orderhistogram_ak47_safari_mesh_ft.synthetic.json`: `itemordershistogram` im
  Steam-Format (`highest_buy_order`/`lowest_sell_order` als Cent-String,
  `buy_order_graph`/`sell_order_graph` als [Preis, kumulierte Menge, Text]). Die reale
  Struktur ist noch nicht verifiziert - sobald `steam_orderhistogram_ak47_safari_mesh_ft.json`
  (ohne `.synthetic`) vorliegt, laufen die uebersprungenen Tests dagegen.
- `steam_orderhistogram_ak47_safari_mesh_ft.json`: real, 2026-09-07, `itemordershistogram?country=DE&language=german&currency=3&item_nameid=2384364&two_factor=0`. Die `item_nameid` 2384364 stammt aus dem Quelltext der alten Market-Seite (`Market_LoadOrderSpread( 2384364 )`); die Beta-Seite enthaelt sie nicht mehr (PLAN v7.1 #20: ID wird in der DB gepflegt, nie aus HTML geparst). Ersetzt die synthetische Fixture fuer den Realdaten-Test; die synthetische bleibt fuer den Rechen-Test.
- `steam_priceoverview_bayonet_vanilla.json`: real, 2026-09-07, `priceoverview` fuer `★ Bayonet` ohne Wear-Suffix (Vanilla, PLAN 2.3 v7.1), EUR.
- `inspect_error_bots_not_allowed.json`: real, 2026-09-06 22:39 UTC, HTTP 429 von `https://api.csgofloat.com/?url=<inspect>` (`api.csfloat.com` loest per DNS nicht auf). Body: {"error":"Bots are temporarily not allowed on CSGOFloat Inspect API due to new rate limits imposed by Valve","code":16,"status":400}. Referenz-Item des Nutzers fuer A8: AK-47 | Safari Mesh, Paintseed 590, In-Game-Float 0,339348495, Inspect-Link `steam://run/730//+csgo_econ_action_preview%208393660B362844829B84A3CBAB81B387BB157D357680C34D87EB97F38781DAC3FE`. Eine erfolgreiche Inspect-Antwort liegt NICHT vor; Schritt 10 ist blockiert, bis der Aufloesungsweg entschieden ist (PLAN 1.3: CSFloat-Endpoint oder eigener Game-Coordinator-Client).
- `steam_listing_page_ak47_safari_mesh.html`: real, 2026-09-07 00:49 UTC, `GET https://steamcommunity.com/market/listings/730/G180720483004` (Gruppen-URL der Beta-Market-Seite fuer AK-47 | Safari Mesh, ohne Login, Windows-Chrome-UA). Enthaelt `window.SSR.renderContext` mit 20 Listings (erstes: listingid 550156101507232724, assetid 17398311439, unPrice 6 + unFee 2 ct, Well-Worn, paintseed 786, float_value 0.38139933347702026), total_count 33936, AssetPropertySchema, Preisverlaeufe je Wear und ein Orderbuch (FN). Grundlage PLAN v7.1 #22.
- `steam_listing_page_ak47_safari_mesh_ft_ssr_usd.html`: real, unveraendert, 2026-12-12 00:49 UTC, `GET https://steamcommunity.com/market/listings/730/AK-47%20%7C%20Safari%20Mesh%20%28Field-Tested%29?start=0` (leitet auf `G180720483004` um; ohne Login, UA `tradeup-scanner`, aus einer Cloud-Umgebung mit **US-IP**, deshalb `eCurrency` 1 = USD). Neues Seitenformat: alles SSR-JSON in `<script type="application/json" id="valve-ssr-data">`, `renderContext` als Objekt darin; der alte Marker `window.SSR.renderContext=JSON.parse(` fehlt. 20 Listings (erstes: listingid 7960799844503931872, assetid 54687967335, unPrice 6 + unFee 2, paintseed 157, float_value 0.2482709288597107), total_count 32435, AssetPropertySchema (wear 2, paintseed 1). Grundlage Schritt 19b.

## Steam Query-Actions (Beta-Market, 2026-09-07 01:29 UTC, ohne Login, EUR)

Mechanismus aus dem JS-Bundle der Beta-Seite: `GET https://steamcommunity.com<pfad>?q=<Aktion>&qp=<JSON-Array der Argumente>`
mit Header `x-valve-request-type: queryAction`; Antwort `{"data": ...}`. Kein Login, keine `item_nameid`.
- `steam_actions_listings_ak47_safari_mesh_plain.json`: `/market/actions`, `QueryListingsForItem`, `qp=[{"appid":730,"strItemName":"G180720483004","filters":{},"accessoryFilters":{},"propertyFilters":{},"start":0}]` -> 20 Listings, total_count 34020, Struktur wie `window.SSR.renderContext` (listingid, unPrice/unFee, asset_properties mit float_value).
- `steam_actions_listings_ak47_safari_mesh_float_le_007.json`: dito mit `"propertyFilters":{"2":{"property_id":2,"float_min":0,"float_max":0.07}}` (AssetPropertyFilter: property_id, float_min, float_max, int_min, int_max) -> 163 Listings (alle Factory New, nach Preis aufsteigend, guenstigstes 1078 ct). Serverseitiger Wear-Bereichsfilter.
- `steam_actions_listings_ak47_safari_mesh_exterior_empty.json`: dito mit `"filters":{"Exterior":["tag_WearCategory0"]}` -> total_count 0 (Facetten-Wert so nicht gueltig; Facettenfilter ungeklaert).
- `steam_actions_pricehistory_ak47_safari_mesh_ft.json`: `/market/actions`, `QueryPriceHistory`, `qp=[730,"AK-47 | Safari Mesh (Field-Tested)"]` -> `{"ecurrency":3,"prices":[{"time":<unix>,"price_median":"2.9167721271514893","purchases":30},...]}`, 5378 Punkte (gleiche Reihe wie der Cookie-Endpunkt, Median als float-Text mit voller Genauigkeit).
- `steam_actions_orderbook_ak47_safari_mesh_ft.json`: `/market/orderbook`, `Load`, `qp=[730,"AK-47 | Safari Mesh (Field-Tested)"]` -> `{"success":true,"data":{"amtMaxBuyOrder","amtMinSellOrder","eCurrency","cBuyOrders","cSellOrders","rgCompactBuyOrders","rgCompactSellOrders"}}` (Cent-Integer).
- `steam_actions_description_ak47_safari_mesh_fn.json`: `/market/actions`, `QueryDescription`, `qp=[730,"AK-47 | Safari Mesh (Factory New)"]` -> Beschreibung mit `market_bucket_group_id` "G180720483004" (Gruppen-ID fuer QueryListingsForItem), `market_bucket_id` "18072048300438CD99B3EA03" (je Wear), `market_name_inside_group` "Factory New". 2026-09-07 02:05 UTC.
- `steam_actions_listings_ak47_safari_mesh_fn_by_name.json` und `..._fn_by_bucket.json`: Beleg, dass `strItemName` weder den Market-Hash-Namen noch die Bucket-ID akzeptiert (total_count 0); nur die Gruppen-ID `G...` liefert Listings. Wear-Auswahl daher ueber den Float-Bereichsfilter (property_id der Wear-Property).

## Synthetische Fixtures fuer Schritt 13a (Pipeline, End-to-End)

Nachgebaut, nicht aufgezeichnet (`.synthetic` im Namen), Format der Original-Antworten.
Szenario: The Dust 2 Collection, Ziel-Wear nur FN, `include_gold=False`. Zeitachse: fuenf
Stundenpunkte 2026-09-06 21:00 bis 2026-09-07 01:00 UTC, Scanzeit 2026-09-07 02:00 UTC.
Die Preise der Outcomes sind erfunden und bewusst hoch gewaehlt, damit gegen die realen
FN-Listings (rund 11 S je Stueck) ueberhaupt ein Kandidat mit ROI > 0 entsteht; sie sind
keine Marktaussage. Handrechnung im Docstring von `tests/test_step13a_pipeline.py`.

- `skins_snapshot_dust2_mini.synthetic.json`: Auszug aus `skins_snapshot.json` (Werte
  unveraendert, nur die vom Loader benutzten Felder): die drei Mil-Spec-Skins der Dust-2-
  Collection (M4A1-S | VariCamo, SG 553 | Damascus Steel, PP-Bizon | Brass - vollstaendige
  Stufe, deshalb bleibt P(o) = 1/3 echt) und zwei ihrer fuenf Industrial-Skins
  (AK-47 | Safari Mesh, Tec-9 | VariCamo). Die Kuerzung der Input-Stufe aendert keine
  Wahrscheinlichkeit; sie haelt nur die Zahl der Anfragen klein.
- `steam_actions_pricehistory_m4a1s_varicamo_fn.synthetic.json`: `QueryPriceHistory`,
  5 x `price_median` "250.0" mit je 24 Kaeufen (Volumen 120 -> L = 0.00, P25 = 25000 ct).
- `steam_actions_pricehistory_sg553_damascus_fn.synthetic.json`: dito mit "200.0"
  (P25 = 20000 ct).
- `steam_actions_pricehistory_ak47_safari_mesh_fn.synthetic.json`: dito mit "6.0" und je 30
  Kaeufen (150 Verkaeufe / 30 d = V_tag 5, alle unter dem Orderpreis 700 ct).
- `steam_actions_orderbook_m4a1s_varicamo_fn.synthetic.json`,
  `..._sg553_damascus_fn.synthetic.json`, `..._ak47_safari_mesh_fn.synthetic.json`:
  `orderbook/Load` im Format der realen Fixture (`amtMaxBuyOrder` 20000 / 16000 / 700,
  `rgCompact*` als flache Paare je Preisstufe).
- `steam_actions_listings_tec9_varicamo_fn_empty.synthetic.json`: `QueryListingsForItem`
  ohne Treffer (`total_count` 0) - Input-Skin ohne Listings.

Fuer PP-Bizon | Brass und fuer das Orderbuch des Tec-9 gibt es absichtlich keine Datei: der
Fake-Transport des Tests wirft dort einen Transportfehler und erzeugt damit die Faelle
"Outcome ohne Preis" (sell = 0) und "Input ohne Orderbuch" (kein Weg A). Die Gruppen-ID des
Tec-9 (`G000000000001`) ist erfunden; eine echte `QueryDescription`-Antwort dafuer liegt
nicht vor.

## Synthetische Fixtures fuer Schritt 13c (Gold-Eingabestufe der Pipeline)

Szenario: eine Mini-Collection mit Gold-Pool, Ziel-Wear nur FN, `include_gold=True`.
Zeitachse und Scanzeit wie in Schritt 13a. Alle Preise sind erfunden und bewusst so
gewaehlt, dass ein 5er-Kandidat mit ROI > 0 entsteht; sie sind keine Marktaussage.
Handrechnung im Docstring von `tests/test_step13c_pipeline_gold.py`.

- `skins_snapshot_gold_mix_mini.synthetic.json`: wie
  `skins_snapshot_gold_mini.synthetic.json` (Schritt 13b), zusaetzlich mit einer besetzten
  Classified-Stufe (P250 | Testlack, 0 - 1). Damit hat die Collection eine Standard-Stufe
  (classified -> covert) UND eine Gold-Stufe (covert -> Gold-Pool); nur so ist die
  Reihenfolge "Standard-Stufe vor Gold-Stufe" pruefbar.
- `steam_actions_listings_awp_testmuster_fn.synthetic.json`: `QueryListingsForItem` mit
  sechs FN-Listings des Covert-Inputs, Float als Originaltext; Kaeuferpreise
  `unPrice + unFee` = 1000, 1010, 1020, 1030, 1040 und 5000 Cent.
- `steam_actions_pricehistory_awp_testmuster_fn.synthetic.json`: 5 x `price_median` "9.0"
  mit je 24 Kaeufen (Volumen 120; alle unter dem Orderpreis 990 ct -> V_tag = 4/Tag).
- `steam_actions_orderbook_awp_testmuster_fn.synthetic.json`: `amtMaxBuyOrder` 990.
- `steam_actions_pricehistory_karambit_vanilla.synthetic.json`: 5 x "300.0" mit je 24
  Kaeufen - der eine, wearlose Preis des Vanilla-Messers (PLAN.md 2.3 in Version 7.1).
- `steam_actions_orderbook_karambit_vanilla.synthetic.json`: `amtMaxBuyOrder` 28000.
- `steam_actions_pricehistory_bayonet_testfade_fn.synthetic.json`: 5 x "400.0" mit je 24
  Kaeufen; nur fuer die Tests des Float-Budgets mit Range-Ziel.
- `steam_actions_orderbook_bayonet_testfade_fn.synthetic.json`: `amtMaxBuyOrder` 38000.

Im Gate-Szenario werden die beiden Bayonet-Dateien absichtlich NICHT ausgeliefert: der
Fake-Transport wirft dort einen Transportfehler und erzeugt damit den Fall "Gold-Pool-Item
ohne Preis" (sell = 0, `REASON_NO_PRICE`). Die Gruppen-IDs `G000000000002` (AWP) und
`G000000000003` (P250) sind erfunden; echte `QueryDescription`-Antworten liegen nicht vor.
