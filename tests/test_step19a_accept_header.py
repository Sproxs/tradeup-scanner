"""Gate Schritt 19a: beide echten Transporte schicken `Accept: */*`.

Live-Befund vom 2026-12-12 (Scan der Vertigo-Collection aus einer Cloud-Umgebung): Steam
beantwortet `QueryPriceHistory` ohne `Accept`-Header mit HTTP 429, mit `Accept: */*` mit 200.
Vier Anfragen im Abstand von acht Sekunden, abwechselnd ohne und mit Header, ergaben
429/200/429/200 - keine Drosselung, sondern ein fehlender Header. `urllib` setzt von sich aus
keinen `Accept`-Header.

Kein Netzwerk: `urlopen` ist gefaelscht, es faellt kein Socket an (CLAUDE.md).
"""
import urllib.request

import pytest

from tradeup import steam_client

URL = "https://steamcommunity.com/market/actions?q=QueryPriceHistory&qp=%5B730%2C%22x%22%5D"
BODY = '{"data":{}}'


class _Response:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return BODY.encode("utf-8")


@pytest.fixture
def seen(monkeypatch):
    captured = {}

    def _fake_urlopen(request, *args, **kwargs):
        captured["url"] = request.full_url
        captured["headers"] = {key.lower(): value for key, value in request.header_items()}
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    return captured


def test_step19a_accept_header_is_protocol_text():
    assert steam_client.ACCEPT_HEADER == "Accept"
    assert steam_client.ACCEPT_VALUE == "*/*"


def test_step19a_query_transport_sends_accept(seen):
    assert steam_client.urllib_query_transport()(URL) == BODY
    assert seen["url"] == URL
    assert seen["headers"]["accept"] == steam_client.ACCEPT_VALUE
    # Was 9b festhaelt, bleibt: Query-Action-Header, User-Agent, kein Cookie (#23).
    assert seen["headers"][steam_client.QUERY_ACTION_HEADER] == steam_client.QUERY_ACTION_VALUE
    assert "user-agent" in seen["headers"]
    assert "cookie" not in seen["headers"]


def test_step19a_plain_transport_sends_accept_without_cookie(seen):
    assert steam_client.urllib_transport()(URL) == BODY
    assert seen["headers"]["accept"] == steam_client.ACCEPT_VALUE
    assert "user-agent" in seen["headers"]
    assert "cookie" not in seen["headers"]
    assert steam_client.QUERY_ACTION_HEADER not in seen["headers"]


def test_step19a_plain_transport_sends_accept_with_cookie(seen):
    steam_client.urllib_transport("geheim")(URL)
    assert seen["headers"]["accept"] == steam_client.ACCEPT_VALUE
    assert seen["headers"]["cookie"] == "steamLoginSecure=geheim"
