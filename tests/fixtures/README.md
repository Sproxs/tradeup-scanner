# Fixtures

Alle Netzwerkdaten für Tests liegen hier. Tests dürfen nie live abrufen (conftest.py).

| Datei | Für Schritt | Wer liefert | Format |
|---|---|---|---|
| `contracts_real.json` | 3 | Nutzer | siehe `contracts_real.example.json` |
| `skins_snapshot.json` | 7 | Nutzer (ByMykel/CSGO-API Download) | Original-JSON |
| `steam_priceoverview_*.json` | 9 | Nutzer | Original-Antwort |
| `steam_pricehistory_*.json` | 9 | Nutzer | Original-Antwort |
| `steam_orderhistogram_*.json` | 9 | Nutzer | Original-Antwort |
| `inspect_*.json` | 10 | Nutzer | Original-Antwort |

Floats **immer als String** ablegen, nie als JSON-Zahl (Rundungsverlust).
