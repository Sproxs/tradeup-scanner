# TASKS — Umsetzungsschritte

Reihenfolge ist verbindlich. Ein Schritt ist fertig, wenn sein Gate-Test grün ist und ein
Commit existiert. Status: `[ ]` offen, `[x]` fertig.

| # | Modul | Plan-Abschnitt | Gate-Test | Status |
|---|---|---|---|---|
| 1 | `fees.py` | Definitionen → Steam-Gebühr | `tests/test_step01_fees.py` (vorhanden) | [x] |
| 2 | `wear.py` | Definitionen → Wear-Stufen | Grenzwerte 0.07, 0.069999, 0.0699, ε | [x] |
| 3 | `floatcalc.py` | 2.2 | Safari Mesh ✓; 3 reale Contracts auf 1e−5 ✓ (`contracts_real.json`, Asset-IDs noch TODO) | [x] |
| 4 | `probability.py` | 2.1 | `Fraction`, Summe exakt 1, 10er und 5er, StatTrak-Pool | [x] |
| 5 | `rules.py` | 2.4 | ein Testfall je Regel | [x] |
| 6 | `valuation.py` | Definitionen, 3.1 (sell, L, EV, ROI, HitRate) | 60/40-Beispiel aus Nutzerfluss | [x] |
| 7 | `schema/` | 1.1 | Import schlägt bei fehlender Float-Range fehl ✓ (Plan-Gate „20 Float-Ranges gegen Listings, 5 Gold-Pools in-game" ist Nutzeraufgabe, offen) | [x] |
| 8 | `db.py` | 1.2, 1.3 | Roundtrip aller Tabellen | [x] |
| 9 | `steam_client.py` | 3.1, 3.4 (v7.1 #20, #21) | Budget je Scan ✓, `item_nameid` nur aus DB ✓, priceoverview/pricehistory gegen reale Fixtures ✓; orderhistogram gegen reale Fixture ✓ (item_nameid 2384364 fuer AK-47 \| Safari Mesh (FT)) | [x] |
| 10 | `steam_listings.py` (statt `inspect_client.py`) | 1.3 (v7.1 #22) | Reale Listing-Seite: 20 Listings mit Float-Originaltext, Preis/Gebühr in Cent, listingid/assetid; Listing ohne `float_value` bleibt unbrauchbar; Parse-Fehler → Seite unbrauchbar; Property-IDs aus `AssetPropertySchema`; Budget/Cache wie Schritt 9 ✓ (Filter je Wear und A8 offen) | [x] |
| 9b | `steam_client.py` (Query-Actions) | 3.1, 3.4 (v7.1 #23) | Query-Action-Helfer (URL, Header, Budget, Cache); `QueryPriceHistory` und `orderbook/Load` gegen reale Fixtures `steam_actions_*`; Alt-Endpunkte als Fallback; `price_info` ohne Cookie und ohne `item_nameid` ✓ | [x] |
| 10b | `steam_listings.py` (Query-Action + Float-Filter) | 1.3 (v7.1 #23) | `QueryListingsForItem` gegen reale Fixtures: 20 Listings ohne Filter, 163 FN-Listings mit `float_max 0.07`; Float-Filter aus `avgNorm_max` × Range; HTML-Seite bleibt Fallback ✓ (Gruppen-ID via QueryDescription, Property-IDs aus Seite, beides in DB) | [x] |
| 11 | `procurement.py` | 3.2 | Beispiel A: p=0.125 → 80 Käufe, churn 140 ct | [x] |
| 12 | `search.py` | 3.3, 3.5 | synthetisches Mini-Universum mit bekanntem Ergebnis ✓ (Umfang: Single-Collection-10er, non-StatTrak; 9/1, 8/2, 5er-Gold offen) | [x] |
| 12b | `search.py` (5er-Gold-Pfad) | 2.1, 2.3 (v7.1), 3.3 | Mini-Universum mit 5er-Contract: Vanilla-Outcome mit `sell` ohne Wear, `outFloat` = `float_unknown`, Summe P exakt 1, Gold-Abschlag L; nur Paper-Trading (A1) ✓ (StatTrak-Handschuhfilter und phase_variant im Gold-Pool offen) | [x] |
| 13a | `pipeline.py` | Nutzerfluss 2–4, 3.4 | Universum aus Schema (Collections nach Vorgabe) + Preise/Listings/Orders über die Clients, Budget je Scan, Listings in DB; End-to-End gegen Fixtures (Safari Mesh real, Rest synthetisch im Originalformat) ✓ (automatische Universumsauswahl nach Volumen × Preis offen) | [x] |
| 13b | CLI `scan` | Nutzerfluss 1, 5 | Argumente (C_max, HR_min, Collections, Optionen), Ausgabe je Kandidat, `nameid add/list`; End-to-End gegen Fixtures ✓ (Rarity-/StatTrak-Filter aus Nutzerfluss 1 fehlen noch in `SearchRequest`) | [x] |
| 13c | `pipeline.py` (5er-Inputs) | 2.1, 3.3, v7.1 #23 | Covert-Skins als Input-Stufe fuer den Gold-Pfad: `_plan` holt Listings/Buy-Orders auch fuer `rarity_gold_input`, wenn `include_gold`; End-to-End-Gold-Kandidat gegen Fixtures ✓ (`--gold` liefert jetzt Kandidaten; A1 bleibt: nur Paper-Trading) | [x] |
| 14a | `viewmodel.py` | Nutzerfluss 5 | Gemeinsames Anzeigemodell aus `cli.py` herausgezogen; `cli --json` baut darauf; Geld `int`, Brueche exakt; Gate: Werte des 13a-Szenarios ✓ | [x] |
| 14b | `webapp.py` (Geruest) | Nutzerfluss 5, `design/` | Routing als reine Funktion (ohne Socket testbar), Auslieferung von `_ds/styles.css`, Bildschirm Uebersicht nach Entwurf ✓ | [x] |
| 14c1 | `web/` (Umbau) | — | Verhaltensneutraler Umbau: HTML-Bausteine, Seitenteile und Routing getrennt (Befund des 14b-Reviewers). `webapp.py` bleibt die oeffentliche Fassade, `tests/test_step14b_webapp.py` bleibt unveraendert gruen ✓ (Bytegleichheit in 9 Zustaenden nachgewiesen) | [x] |
| 14c2 | `web/` (Liste, Detail) | Nutzerfluss 5 | Kandidatenliste mit Sortierung ueber die exakten Felder (`ev_exact`, `roi` als Fraction, `c_total_cent`), Gleichstand stabil nach `index`; Detail mit Inputs, Outcome-Tabelle, Beschaffung, Rechenweg, Warnungen ✓; die zwei Befunde des 14c1-Reviewers erledigt ✓ | [x] |
| 14c3 | `viewmodel.py`, `web/detail.py` | Nutzerfluss 5, 3.1 (v7.1 #24) | Alter der Preisdaten zweistufig bewertet: Hinweis ab `price_age_notice_min` (1440), Warnung ab `price_age_warn_min` (10080); unterhalb der ersten Schwelle nichts; ohne Cache-Eintrag keine Stufe und keine Warnung, nur der Geviertstrich ✓; die Stufe kommt aus `viewmodel.build`, `web/` liest keine Parameter und vergleicht keine Zahl ✓; `sell(o)`, EV, ROI, HitRate und die Sortierung unveraendert ✓ (unabhaengig nachgemessen) | [x] |
| 14c4 | `viewmodel.py`, `web/html.py`, `web/candidates.py`, `web/detail.py`, `web/overview.py` | `design/` | Die Anzeigefehler aus den Augenscheinen: (1) der aktive Schalter traegt jetzt `--color-accent` als Fuellung und `var(--color-bg)` als Schrift, aufgeloest gegen das Stylesheet nachgewiesen ✓ (Sortierschalter und Seitenleiste, eine gemeinsame `chip_attrs`); (2) die Warnungszeilen benutzen das Raster `22px minmax(0,1fr)` ✓; (3) `viewmodel.age_text` zerlegt exakt in d/h/min und rundet nie - „3870 min" ist „2 d 16 h 30 min", das Vorzeichen bleibt sichtbar, unter einer Stunde ist jeder Text zeichengleich zu vorher ✓ (Rueckrechnung fuer jede Minute -5000..5000 geprueft); (4) und (5) Formulierungen nachgezogen ✓. Keine Zahl der Rechnung bewegt sich (unabhaengig gegen HEAD verglichen) ✓ | [x] |
| 14c5 | `cli.py`, `viewmodel.py` | Nutzerfluss 5 (v7.1 #24) | Die Textausgabe von `cli scan` nennt die Stufe des Preisalters ✓ - eigene Zeile unmittelbar hinter `Preisdaten:`, eigenes Etikett `Preisalter:`, damit kein Etikett im Block doppelt vorkommt (ein Gold-Kandidat mit altem Preis trug sonst zweimal `Hinweis:`). Der Wortlaut wohnt jetzt einmal in `viewmodel.PRICE_AGE_MESSAGES`, Web und Kommandozeile lesen von dort ✓. Ohne Stufe ist die Ausgabe byteweise die von vorher (Golden-Vergleich gegen den Stand aus 969006a) ✓; `json_payload` feld- und wertgleich ✓ | [x] |
| 14d1 | `pipeline.py`, `viewmodel.py`, `web/` | Nutzerfluss 5, 3.4 (v7.1 #24) | Das Anfragebudget hat seinen Nenner: `RequestBudget.limit` reicht bis ins Anzeigemodell durch, die Statuszeile zeigt „11 / 41", die Kachel „Budget" den Wortlaut des Entwurfs ✓. Der Nenner kommt aus dem Budget **des Scans**, nicht aus den aktuellen Parametern - sonst liefen Anzeige und Wirklichkeit auseinander, wenn jemand zwischen Scan und Anzeige an `params.yaml` dreht ✓ (unabhaengig nachgemessen). Unbekannter Nenner: Geviertstrich und `null`, nie eine geratene 600 ✓. Die Stufe des Preisalters steht jetzt auch auf Uebersicht (§1 und §2) und Liste, ohne die Rechnung oder die Reihenfolge zu bewegen ✓. Die drei Kleinigkeiten erledigt ✓ | [x] |
| 14d2 | `runner.py` (neu), `webapp.py` | Nutzerfluss 1, 3.4 | Halter und Routen ✓. Der Zustandsautomat liegt hinter einem Schloss, das beim Ruf des Starters **nicht** gehalten wird - ein Start aus dem Starter oder aus der Arbeit heraus wird abgelehnt statt zu verklemmen ✓ (unabhaengig nachgemessen, auch fuer werfenden Starter und `BaseException`). Abgelehnter Start 409, ohne Halter 503, `POST /scan` 303 auf `/` ✓. Keine `GET`-Route loest etwas aus (8 Methoden × 13 Pfade × 7 Query-Formen gegen werfende Arbeit, werfenden Starter und werfende Fortschrittsquelle) ✓. Ohne Halter sind alle Bildschirme bitweise die von vorher ✓. `runner.py` laedt transitiv nur sich selbst ✓ | [x] |
| 14d3 | `web/overview.py`, `viewmodel.py`, `runner.py`, `webapp.py`, `web/layout.py` | Nutzerfluss 1, 3.4 | Anzeige des Laufs ✓. Start-Formular statt abgeschaltetem Knopf, Zustand als `data-scan`, Fortschritt **des laufenden** Scans gegen den Nenner aus 14d1 (unbekannt = Geviertstrich) ✓. Das vorige Ergebnis bleibt waehrend des Laufs stehen und ueberlebt einen gescheiterten Lauf ✓ (am gerenderten HTML nachgemessen). Fehler zeigt Klasse und Meldung, escaped, ohne Stapelverlauf ✓. Die leere Seite bleibt zahlenfrei ✓. **H1 erledigt:** eine werfende Fortschrittsquelle wirft keine Route mehr um - sie ergibt den Geviertstrich, und der Fehlschlag geht nach stderr statt verschluckt zu werden; `BaseException` bleibt ungefangen ✓. **H2** nicht behoben, sondern eingegrenzt und begruendet: beide sauberen Wege sind durch einen committeten Test bzw. eine Vorgabe versperrt; die Quelle wird hoechstens einmal je Anfrage und nur waehrend eines Laufs gefragt | [x] |
| 14d4 | `scanstore.py` (neu), `db.py` | 1.2, Nutzerfluss 5 | **Speicher und Format** ✓. Die `ScanView` geht exakt hinein und exakt heraus - JSON mit Typmarke je Wert, `int` als Dezimaltext (eine JSON-Zahl waere fuer einen fremden Leser eine Einladung zu float64), `Fraction` als `p/q`, `bool` **vor** `int` geprueft, `tuple` mit eigener Marke, `datetime` mit Offset und Mikrosekunden, naiv bleibt naiv ✓ (unabhaengig gegen `type(a) is type(b)` nachgemessen, ueber Datei und frische Verbindung). Feld- und Klassenliste kommen aus `dataclasses.fields` und `vars(viewmodel)`; ein unbekannter Typ wirft mit Pfad, ein `float` rutscht nirgends durch ✓. Fremde Version, kaputter Rumpf und leere Datenbank ergeben „kein Scan", nie ein halbes Modell ✓. `CHECK (id = 1)` haelt auch gegen direktes `INSERT` ✓. | [x] |
| 14d5 | `cli.py` (`serve`), `runner.py`, `params.yaml` | Nutzerfluss 1, 5 (v7.1 #25) | **Einstiegspunkt** ✓. `cli serve` baut den Scan an derselben Stelle wie `cli scan` (`ScanJob`/`build_job`/`ScanWork`; `SearchRequest`, `Clients` und `RequestBudget` stehen je genau einmal im Quelltext) ✓, laedt den letzten Scan beim Start ueber `ScanRunner.restore` und speichert nach jedem fertigen Lauf ✓. Jeder Lauf bekommt ein frisches Budget und seine eigene Verbindung; die Anfrageseite braucht **keine** Datenbank ✓ (mit sabotiertem `db.connect` nachgemessen). `--db :memory:` wird abgelehnt (Exit 2, mit Begruendung): eine Datenbank, die mit ihrer Verbindung stirbt, haette weder Cache noch letzten Scan ✓. Rundlauf mit einem von `viewmodel.build` wirklich gebauten Modell ✓. `cli scan` ist verhaltensneutral geblieben (26 von 29 Argumentkombinationen byteweise gleich, die drei Abweichungen sind das `metavar` der Unterbefehle) ✓ | [x] |
| 14e | `search.py`, `webapp.py` | 0.1, 3.3 | Verworfene Kandidaten mit Begruendung; StatTrak-Option und ROI_min als Eingabe; Collections aus dem Schema. **Mitzufuehren aus 14c2:** ein Anzeigename fuer `marketplace` und fuer die Collection (heute steht der rohe Wert, kein geratener Name); ROI_min als Eingabe (`web/candidates.py` vertagt `roiMin` hierher); der Listing-Link aus Nutzerfluss 5 (das Modell traegt keine URL, erst `search.SteamListing`/`viewmodel.InputView` muessten eine tragen); `tests/test_step14c_webapp.py:1228` pinnt `hitrate_exact_text` nicht eindeutig, weil der Bruch im Szenario zufaellig auch als `P(o)` vorkommt; `candidates.in_order` wirft bei unbekanntem Sortierschluessel, erreicht wird der Zweig ueber `route` nie und kein Test deckt ihn | [ ] |
| 14f | `webapp.py` (Verlauf, Params) | 3.1, Anhang A/B | 30-Tage-Preisverlauf des Ziel-Outcomes; Params-Bildschirm schreibt `params.yaml` nur mit Pflicht-Begruendung und protokolliert Datum, alten und neuen Wert | [ ] |
| 15 | `pyproject.toml` | — | `line-length = 100` ist gesetzt, aber `E501` steht in keinem `select`, also erzwingt ruff die Laenge nicht. Drei Zeilen liegen darueber (`db.py:289`, `fees.py:1`, `wear.py:1`). Entweder die Regel aktivieren und die drei Zeilen umbrechen oder die Einstellung entfernen - eine Vorgabe, die nichts prueft, ist schlimmer als keine | [ ] |
| 16 | `scanstore.py` | — | Vier Befunde des 14d4-Reviewers: (1) die Leseseite ist nachsichtiger als ihr Kommentar behauptet - `int("1_0")` ergibt 10, `int(" +7 ")` ergibt 7, `Fraction("0.5")` und `datetime.fromisoformat("2026-09-11")` werden angenommen; ein handveraenderter Rumpf sollte pessimistisch als „kein Scan" gelten; (2) ein kuenftiges Feld mit `field(init=False)` wuerde gespeichert, aber beim Laden scheitern - `save` erkennt es nicht; (3) `VIEW_CLASSES`/`FIELD_SAMPLES` im Gate-Test sind von Hand aufgezaehlt, obwohl der Code die Klassen aus `vars(viewmodel)` zieht - eine sechste Dataclass waere speicherbar, aber von der Vollstaendigkeitspruefung nicht erfasst; (4) `ValueError` und `TypeError` fuer dieselbe Art Zeilenschaden | [ ] |
| 17 | `web/overview.py` | — | Drei Befunde des 14d3-Reviewers zur Weboberflaeche: (1) `web/overview.py:547` (`_empty_page`) baut den Rumpf der leeren Seite selbst nach, statt `layout.note_page` zu benutzen - heute bitgleich, aber eine kuenftige Aenderung an `note_page` ginge an der Uebersicht still vorbei; (2) `web/overview.py:251` (`_progress_text`) greift ungeschuetzt auf `progress.used`/`.limit` zu - eine Quelle, die nicht wirft, sondern etwas Fremdes liefert, ergaebe weiter eine gefallene Seite; (3) H2 aus 14d2 bleibt offen (Liste und Detail fragen den Fortschritt mit) - der Weg dorthin waere, Liste und Detail den Zustand ebenfalls zeigen zu lassen. | [ ] |
| 18 | `web/`, `webapp.py`, `runner.py`, `cli.py` | — | **Befund aus dem 14d5-Augenschein:** die Oberflaeche mischt zwei Schreibweisen. Der Reiter sagt „Übersicht", der Hinweis darunter „Die Uebersicht ... geschaetzt wird nichts"; der Zurueck-Knopf im Detail heisst „← Zurueck", die Zustandswoerter dagegen „Scan läuft". Die ASCII-Umschrift ist Hausstil fuer Kommentare, Docstrings und Ausnahmemeldungen (Entwicklertext) und soll das bleiben - aber Text, den der Nutzer auf der Seite oder auf der Konsole liest, gehoert in richtiges Deutsch. Betroffen sind u. a. `layout.EMPTY_NOTE`, `detail.py` („← Zurueck"), die Meldungen in `webapp.py` (409/503/404/405) und `cli.MEMORY_DB_REFUSED`. Der Schritt besteht darin, die Grenze zu ziehen (was ist sichtbarer Text?) und sie einmal sauber zu durchlaufen | [ ] |
| 19a | `steam_client.py` (Transporte) | 3.1, 3.4 (v7.1 #23) | **Live-Befund 2026-12-12:** ohne `Accept`-Header beantwortet Steam `QueryPriceHistory` mit HTTP 429, mit `Accept: */*` mit 200 (abwechselnd gegengeprueft, keine Drosselung); `urllib` setzt keinen. Beide echten Transporte schicken jetzt `Accept: */*` (`ACCEPT_HEADER`/`ACCEPT_VALUE`); Query-Action-Header, User-Agent und Cookie-Regel unveraendert ✓ (`tests/test_step19a_accept_header.py`) | [x] |
| 19b | `steam_listings.py` (Seitenformat) | 1.3 (v7.1 #22, #23) | **Live-Befund 2026-12-12:** Steam hat die Listing-Seite umgebaut - kein `window.SSR.renderContext=JSON.parse(` mehr, sondern ein `<script type="application/json" id="valve-ssr-data">`-Block mit `renderContext` als Objekt. Ohne Anpassung war jede Seite unbrauchbar und damit auch `QueryListingsForItem` (Property-Ids kommen aus der Seite). `extract_render_context` liest beide Formen; traegt die Seite den neuen Block, gilt nur er (kein stilles Ausweichen). Reale Fixture `steam_listing_page_ak47_safari_mesh_ft_ssr_usd.html` (USD, US-IP): Property-Ids, 20 Listings mit Float-Originaltext, der Waehrungsschutz greift ✓; alte Fixture und Gates aus 10/10b unveraendert gruen ✓ (`tests/test_step19b_listing_page_ssr.py`) | [x] |

## Aufgabenprompt Schritt 1 (zum Einfügen in Claude Code)

```
Lies CLAUDE.md und docs/PLAN.md, Abschnitt „Definitionen und Notation", Unterpunkt
„Steam-Gebühr". Implementiere src/tradeup/fees.py so, dass tests/test_step01_fees.py grün
wird. Die Werte für Gebührensätze und Mindestgebühr kommen aus params.yaml über
tradeup.params.load(). Ändere die Tests nicht. Wenn du eine Abweichung zwischen Test und
Plan findest, melde sie, bevor du implementierst.
```

## Aufgabenprompt-Vorlage für alle weiteren Schritte

```
Lies CLAUDE.md und docs/PLAN.md, Abschnitt <X>. Schreibe zuerst NUR die Tests für Schritt <N>
(tests/test_stepNN_<modul>.py) nach dem Gate in docs/TASKS.md. Keine Implementierung.
Zeige mir die Tests.
```
→ Tests reviewen →
```
Implementiere src/tradeup/<modul>.py, bis die Tests grün sind. Ändere keine Tests.
```

## Bewusste Abstriche

Kein geplanter Schritt, sondern Entscheidungen, die so bleiben, bis sie im Gebrauch stoeren.

- **Textausgabe der Kommandozeile, Stufe des Preisalters (14c5):** die Zeile lautet
  `Preisalter: Hinweis: …` und traegt damit zwei Doppelpunkte, weil der gemeinsame Satz
  selbst mit „Hinweis:" beginnt; ausserdem stehen `Preisdaten:` und `Preisalter:`
  untereinander und sehen einander aehnlich. Der Satz wohnt an einem Ort und wird von der
  Weboberflaeche mitbenutzt (`viewmodel.PRICE_AGE_MESSAGES`); ihn zu kuerzen beruehrt die
  Zusicherungen aus 14c3 und 14c4. Das Etikett ist eindeutig, der Satz ist vollstaendig -
  das war der Zweck.

## Was der Nutzer beisteuern muss (Fixtures)

- `tests/fixtures/contracts_real.json`: 3 reale Contracts mit Asset-IDs, Input-Floats aus
  Inspect-Links (als String), Output-Float (Schritt 3). Format siehe Datei-Stub.
- `tests/fixtures/skins_snapshot.json`: Snapshot von ByMykel/CSGO-API (Schritt 7).
- `tests/fixtures/steam_*.json`: aufgezeichnete Antworten von priceoverview,
  pricehistory, itemordershistogram (Schritt 9).
- ~~`tests/fixtures/inspect_*.json`~~ entfällt (v7.1 #22): Schritt 10 nutzt `tests/fixtures/steam_listing_page_*.html`; offen bleibt A8 (10 In-Game-Stichproben gegen `float_value`).
- Ergebnisse der In-Game-Verifikationen A3, A5, A8, A9, A10 als Kommentar in params.yaml.
