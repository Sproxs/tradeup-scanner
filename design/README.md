# design/ — Entwurf für Schritt 14 (UI)

Quelle: Claude-Design-Projekt „Funktionales Projektdesign"
(`436d2ded-d783-4513-a9f1-8aef00ac8edb`, Eigentümer Théo), importiert am 09.09.2026.

| Datei | Was es ist |
|---|---|
| `Tradeup Scanner.dc.html` | Das Artboard: klickbarer Prototyp aller vier Bildschirme. Enthält Markup und im `<script data-dc-script>`-Block das Datenmodell mit Beispieldaten. |
| `_ds/styles.css` | Design-System „Modernist": Farb-, Typo- und Abstands-Tokens sowie die Komponentenklassen (`.btn`, `.input`, `.card`, `.tag`, `.table`, `.nav`, `.dialog`). Die App lädt diese Datei unverändert. |

Nicht übernommen: `support.js` und `_ds/…/_ds_bundle.js`. Das ist die Canvas-Laufzeit
(React-basierter Renderer für `<x-dc>`-Templates). Die App rendert serverseitig und braucht
sie nicht.

## Bildschirme

1. **Übersicht** — Statuszeile (Anfragen je Scan, Budget, letzter Scan, Universum), bester
   Kandidat, Kandidatentabelle, „§3 Von Filter 4 verworfen", „§4 Nicht gescannt (3.4)";
   Seitenleiste mit C_max, Scan-Knopf, Bankroll-Warnung (Anhang C), HR_min, ROI_min,
   Ziel-Wear, Collections, Gold- und StatTrak-Schalter.
2. **Kandidaten** — Liste mit Sortierung nach EV, ROI oder Kosten.
3. **Detail** — Inputs (Float, norm bzw. Budget, Preis, Quelle), Outcome-Tabelle
   (outFloat, P(o) als Bruch, sell, Abschlag, Gewinn/Verlust), Beschaffung je Weg mit
   Zeitleiste, Rechenweg für Gebühr und EV, 30-Tage-Preisverlauf.
4. **Params** — Werte aus `params.yaml` mit Begründung, Änderungszähler, Verifikationsstatus
   Anhang A.

## Abweichung zwischen Entwurf und Umsetzung

Der Prototyp rechnet mit `float` und erfundenen Beispieldaten. Die App rechnet nach
CLAUDE.md mit `Fraction` und Cent als `int`; die Anzeige formatiert erst am Schluss. Wo der
Entwurf und die Regeln auseinandergehen, gewinnen die Regeln.
