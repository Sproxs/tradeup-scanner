"""Blockiert jede Netzwerkverbindung in Tests (CLAUDE.md)."""
import socket

import pytest


class _NetworkBlocked(RuntimeError):
    pass


def _blocked(*args, **kwargs):
    raise _NetworkBlocked("Netzwerk ist in Tests gesperrt. Fixture verwenden (tests/fixtures/).")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    yield
