"""Schritt 0 — Repo-Grundregeln."""
import socket

import pytest

from tradeup import params


def test_params_load_has_required_keys():
    p = params.load()
    for key in [
        "roi_min", "hitrate_min_default", "c_max_default", "n_sales_min",
        "fee_steam", "fee_game", "fee_min_cent", "epsilon_wear", "wear_bounds",
        "steam_max_price", "fx_r_initial", "p_pessimism",
    ]:
        assert key in p, f"params.yaml: {key} fehlt"


def test_params_pessimistic_placeholders():
    p = params.load()
    assert p["fx_r_initial"] <= 0.75
    assert p["p_pessimism"] <= 0.5
    assert p["roi_min"] >= 0


def test_network_is_blocked():
    with pytest.raises(RuntimeError):
        socket.create_connection(("example.com", 80), timeout=1)
