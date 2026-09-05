"""Schritt 1 — Gate-Test Gebührenformel (PLAN.md „Definitionen", Steam-Gebühr).

Referenzwerte von Hand nach der Formel:
  fee_steam = max(1, floor(0.05 * X)),  fee_game = max(1, floor(0.10 * X))
  buyer = X + fee_steam + fee_game
  net(P) = größtes X mit buyer(X) <= P, sonst 0
Alle Werte in Cent.
"""
import pytest

from tradeup import fees, params


@pytest.mark.parametrize(
    "net_cent, buyer_cent",
    [
        (1, 3),        # Mindestgebühren dominieren
        (2, 4),
        (17, 19),      # Beispiel aus PLAN.md 3.2 (0,19 S Käuferpreis → 0,17 S Erlös)
        (19, 21),
        (20, 23),      # 5 % von 20 = 1.0 → floor 1; 10 % = 2
        (100, 115),
        (999, 1147),   # floor(49.95)=49, floor(99.9)=99
        (1000, 1150),
        (50000, 57500),
    ],
)
def test_buyer_price_from_net(net_cent, buyer_cent):
    assert fees.buyer_price_from_net(net_cent) == buyer_cent


@pytest.mark.parametrize(
    "buyer_cent, net_cent",
    [
        (1, 0),        # kein X >= 1 möglich
        (2, 0),
        (3, 1),
        (4, 2),
        (5, 3),
        (10, 8),
        (19, 17),
        (20, 18),
        (21, 19),
        (22, 19),      # X=20 kostet 23 → zu teuer, bleibt 19
        (23, 20),
        (100, 88),
        (115, 100),
        (116, 101),
        (1149, 999),
        (1150, 1000),
        (1151, 1001),
        (2300, 2000),
        (57500, 50000),
        (99999, 86957),
    ],
)
def test_net_from_buyer_price(buyer_cent, net_cent):
    assert fees.net_from_buyer_price(buyer_cent) == net_cent


def test_roundtrip_net_buyer_net():
    for x in [1, 3, 17, 50, 99, 100, 101, 999, 1000, 12345, 180000]:
        assert fees.net_from_buyer_price(fees.buyer_price_from_net(x)) == x


def test_net_is_monotonic_in_buyer_price():
    prev = -1
    for p in range(1, 3000):
        cur = fees.net_from_buyer_price(p)
        assert cur >= prev, f"net nicht monoton bei P={p}"
        prev = cur


def test_no_simplified_formula():
    """P/1.15 wäre bei kleinen Beträgen falsch: net(19) muss 17 sein, nicht 16."""
    assert fees.net_from_buyer_price(19) == 17
    assert fees.net_from_buyer_price(3) == 1


def test_uses_params_not_constants(monkeypatch):
    """Gebührensätze müssen aus params.yaml kommen. Mit 0 % Gebühr und 0 Mindestgebühr
    muss buyer == net gelten."""
    p = dict(params.load())
    p.update({"fee_steam": 0.0, "fee_game": 0.0, "fee_min_cent": 0})
    monkeypatch.setattr(fees, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    assert fees.buyer_price_from_net(100) == 100


def test_returns_int():
    assert isinstance(fees.buyer_price_from_net(100), int)
    assert isinstance(fees.net_from_buyer_price(115), int)
