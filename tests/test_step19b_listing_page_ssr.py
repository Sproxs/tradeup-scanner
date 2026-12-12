"""Gate Schritt 19b: die Listing-Seite im Format von 2026-12 (`valve-ssr-data`).

Live-Befund vom 2026-12-12: Steam liefert die Listing-Seite nicht mehr mit
`window.SSR.renderContext=JSON.parse(...)`, sondern legt alles SSR-JSON in einem einzigen
`<script type="application/json" id="valve-ssr-data">`-Block ab; `renderContext` ist dort ein
Objekt, `queryData` darin unveraendert ein JSON-Text. Ohne Anpassung war jede Seite
unbrauchbar - und damit auch der Primaerweg `QueryListingsForItem`, der die Property-Ids aus
der Seite braucht (v7.1 #23).

Fixture `steam_listing_page_ak47_safari_mesh_ft_ssr_usd.html`: real, unveraendert, aufgezeichnet
aus einer Cloud-Umgebung mit US-IP - deshalb `eCurrency` 1 (USD). Die Erwartungswerte unten
wurden unabhaengig vom Modul gelesen (Regex auf den Block, `json.loads`), nicht ueber den Parser.

Die alte Form (Fixture `steam_listing_page_ak47_safari_mesh.html`) bleibt lesbar; das halten die
Gate-Tests aus Schritt 10/10b fest, die unveraendert gruen bleiben.
"""
import json
from pathlib import Path

import pytest

from tradeup import params, steam_listings

FIXTURES = Path(__file__).parent / "fixtures"
NEW_PAGE = (FIXTURES / "steam_listing_page_ak47_safari_mesh_ft_ssr_usd.html").read_text("utf-8")
OLD_PAGE = (FIXTURES / "steam_listing_page_ak47_safari_mesh.html").read_text("utf-8")
SSR_MARKER = 'id="valve-ssr-data"'

FIXTURE_CURRENCY = 1          # USD, so in der Fixture (US-IP)
FIRST_LISTING_ID = "7960799844503931872"
FIRST_ASSET_ID = "54687967335"
FIRST_FLOAT_TEXT = "0.2482709288597107"
FIRST_PAINTSEED = 157
FIRST_SELLER_CENT = 6
FIRST_FEE_CENT = 2
TOTAL_COUNT = 32435
LISTINGS_ON_PAGE = 20
WEAR_PROPERTY_ID = 2
SEED_PROPERTY_ID = 1


def _patch_params(monkeypatch, **overrides):
    """params.yaml fuer einen Test veraendern (Muster aus test_step10_steam_listings.py)."""
    p = dict(params.load())
    p.update(overrides)
    monkeypatch.setattr(steam_listings, "_params", lambda: p, raising=False)
    monkeypatch.setattr(params, "load", lambda *a, **k: p)
    return p


def _ssr_block(html):
    begin = html.index(">", html.index(SSR_MARKER)) + 1
    end = html.index("</script>", begin)
    return begin, end


def test_step19b_fixture_has_the_new_form_and_not_the_old():
    assert SSR_MARKER in NEW_PAGE
    assert "window.SSR.renderContext=JSON.parse(" not in NEW_PAGE
    assert SSR_MARKER not in OLD_PAGE


def test_step19b_render_context_is_read_from_the_ssr_block():
    context = steam_listings.extract_render_context(NEW_PAGE)
    assert isinstance(context["queryData"], str)


def test_step19b_property_ids_come_from_the_new_page():
    ids = steam_listings.property_ids(steam_listings.extract_query_data(NEW_PAGE))
    assert ids == steam_listings.PropertyIds(wear=WEAR_PROPERTY_ID, paintseed=SEED_PROPERTY_ID)


def test_step19b_foreign_currency_still_makes_the_page_unusable():
    """Der Schutz aus #22/Festlegung 7 bleibt: die USD-Seite ist mit EUR-Parametern unbrauchbar."""
    assert int(params.load()["steam_currency_id"]) != FIXTURE_CURRENCY
    with pytest.raises(steam_listings.ListingPageError, match="Waehrung"):
        steam_listings.parse_listing_page(NEW_PAGE)


def test_step19b_page_parses_completely_in_its_own_currency(monkeypatch):
    _patch_params(monkeypatch, steam_currency_id=FIXTURE_CURRENCY)
    page = steam_listings.parse_listing_page(NEW_PAGE)
    assert page.total_count == TOTAL_COUNT
    assert len(page.listings) == LISTINGS_ON_PAGE
    first = page.listings[0]
    assert first.listing_id == FIRST_LISTING_ID
    assert first.asset_id == FIRST_ASSET_ID
    assert first.float_text == FIRST_FLOAT_TEXT          # Originaltext, nie gerundet
    assert isinstance(first.float_text, str)
    assert first.paintseed == FIRST_PAINTSEED
    assert first.seller_price_cent == FIRST_SELLER_CENT
    assert first.fee_cent == FIRST_FEE_CENT
    assert first.buyer_price_cent == FIRST_SELLER_CENT + FIRST_FEE_CENT
    assert first.currency_id == FIXTURE_CURRENCY
    assert all(listing.float_text is not None for listing in page.listings)


def test_step19b_broken_ssr_block_makes_the_page_unusable():
    begin, end = _ssr_block(NEW_PAGE)
    broken = NEW_PAGE[:begin] + NEW_PAGE[begin:end][: (end - begin) // 2] + NEW_PAGE[end:]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(broken)


def test_step19b_ssr_block_without_render_context_makes_the_page_unusable():
    begin, end = _ssr_block(NEW_PAGE)
    ssr = json.loads(NEW_PAGE[begin:end])
    del ssr["renderContext"]
    changed = NEW_PAGE[:begin] + json.dumps(ssr) + NEW_PAGE[end:]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(changed)


def test_step19b_render_context_that_is_no_object_makes_the_page_unusable():
    begin, end = _ssr_block(NEW_PAGE)
    ssr = json.loads(NEW_PAGE[begin:end])
    ssr["renderContext"] = ["kein", "Objekt"]
    changed = NEW_PAGE[:begin] + json.dumps(ssr) + NEW_PAGE[end:]
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(changed)


def test_step19b_broken_new_block_does_not_fall_back_to_the_old_form():
    """Traegt die Seite den neuen Block, gilt nur er: kein stilles Ausweichen (pessimistisch)."""
    begin, end = _ssr_block(NEW_PAGE)
    old_begin = OLD_PAGE.index("window.SSR.renderContext=JSON.parse(")
    old_end = OLD_PAGE.index("</script>", old_begin)
    old_script = "<script>" + OLD_PAGE[old_begin:old_end] + "</script>"
    mixed = NEW_PAGE[:begin] + "{" + NEW_PAGE[end:] + old_script
    with pytest.raises(steam_listings.ListingPageError):
        steam_listings.extract_render_context(mixed)


def test_step19b_floats_stay_original_text_in_the_new_form():
    """Auch der neue Block wird mit `parse_float=str` gelesen (Entscheidung 5)."""
    data = steam_listings.extract_query_data(NEW_PAGE)
    search = next(q for q in data["queries"] if q["queryKey"][0] == "market_item_search")
    first = search["state"]["data"]["pages"][0]["listings"][0]
    wear = next(
        prop for prop in first["asset"]["asset_properties"]
        if prop["propertyid"] == WEAR_PROPERTY_ID
    )
    assert wear["float_value"] == FIRST_FLOAT_TEXT
