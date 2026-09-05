# CS2 Trade-up Scanner

Spezifikation: `docs/PLAN.md`. Umsetzungsschritte: `docs/TASKS.md`. Arbeitsregeln für
Claude Code: `CLAUDE.md`.

## Setup
```
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```
Erwartung nach dem Setup: `test_step00_*` grün, `test_step01_*` schlägt fehl
(Modul `fees.py` ist absichtlich leer — das ist Aufgabe 1 für Claude Code).
