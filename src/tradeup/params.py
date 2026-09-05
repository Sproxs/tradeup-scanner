"""Einziger Zugang zu params.yaml. Keine Zahl darf anderswo herkommen (CLAUDE.md)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_ROOT = Path(__file__).resolve().parents[2]
PARAMS_PATH = _ROOT / "params.yaml"


@lru_cache(maxsize=1)
def load(path: Path | None = None) -> dict[str, Any]:
    """Lädt params.yaml. Wird einmal gelesen und gecacht."""
    p = Path(path) if path else PARAMS_PATH
    with p.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"params.yaml ist kein Mapping: {p}")
    return data
