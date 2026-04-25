"""Cache e normalização do asset scraper (Fase 1, Mixkit)."""
import pytest

from app.models.scraped_asset import ScrapedAsset
from app.repositories.scraped_assets_repository import ScrapedAssetsRepository
from app.services.asset_scraper_query import normalize_asset_scraper_query
from app.services.asset_scraper_service import SOURCE_MIXKIT, run_scrape
from app.services.mixkit_public_scraper import MixkitScrapeResult
from app.services.stock_video_platform_settings_service import merge_stock_video_providers_patch
from app.video.infrastructure.scraper_broll_provider import get_mixkit_scraped_public_url_if_enabled


def test_normalize_asset_scraper_query_basic():
    assert normalize_asset_scraper_query("  Nature  WATER ") == "nature water"
    assert normalize_asset_scraper_query("Oceano’s test") == "oceano s test"


def test_scraped_assets_upsert_dedupe(db_session):
    r = ScrapedAssetsRepository(db_session)
    a = r.upsert(
        source_id=SOURCE_MIXKIT,
        query_normalized="nature",
        public_url="https://assets.mixkit.co/videos/1/1-720.mp4",
        source_page_url="https://mixkit.co/free-stock-video/x-1/",
    )
    b = r.upsert(
        source_id=SOURCE_MIXKIT,
        query_normalized="nature",
        public_url="https://assets.mixkit.co/videos/2/2-720.mp4",
        source_page_url="https://mixkit.co/free-stock-video/x-2/",
    )
    assert a.id == b.id
    assert b.public_url.endswith("2-720.mp4")
    count = db_session.query(ScrapedAsset).filter(ScrapedAsset.source_id == SOURCE_MIXKIT).count()
    assert count == 1


def test_get_mixkit_scraped_public_url_respects_flag(db_session):
    assert get_mixkit_scraped_public_url_if_enabled(db_session, "nature") is None

    merge_stock_video_providers_patch(
        db_session,
        {
            "broll_mode": "both",
            "mixkit_enabled": True,
            "scraper_broll_enabled": True,
        },
    )
    assert get_mixkit_scraped_public_url_if_enabled(db_session, "nature") is None

    ScrapedAssetsRepository(db_session).upsert(
        source_id=SOURCE_MIXKIT,
        query_normalized="nature",
        public_url="https://example.com/v.mp4",
    )
    assert get_mixkit_scraped_public_url_if_enabled(db_session, "  Nature  ") == "https://example.com/v.mp4"

    merge_stock_video_providers_patch(db_session, {"broll_mode": "api"})
    assert get_mixkit_scraped_public_url_if_enabled(db_session, "nature") is None


def test_admin_scrape_mocked(client, db_session, auth_headers_admin, monkeypatch):
    merge_stock_video_providers_patch(
        db_session,
        {
            "scraper_broll_enabled": True,
            "mixkit_enabled": True,
        },
    )
    fake = MixkitScrapeResult(
        public_url="https://assets.mixkit.co/videos/1/1-720.mp4",
        item_page_url="https://mixkit.co/free-stock-video/foo-1/",
        listing_url="https://mixkit.co/free-stock-video/nature/",
    )
    monkeypatch.setattr(
        "app.services.asset_scraper_service.scrape_mixkit_first_mp4",
        lambda q, **kwargs: fake,
    )
    r1 = client.post(
        "/api/admin/asset-scraper/scrape",
        json={"source": "mixkit", "query": "nature test"},
        headers=auth_headers_admin,
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["cached"] is False
    assert d1["public_url"] == fake.public_url

    r2 = client.post(
        "/api/admin/asset-scraper/scrape",
        json={"source": "mixkit", "query": "nature test"},
        headers=auth_headers_admin,
    )
    assert r2.status_code == 200
    assert r2.json()["cached"] is True


def test_run_scrape_rejects_bad_source(db_session):
    with pytest.raises(ValueError, match="não suportado"):
        run_scrape(db_session, source_id="dronestock", query_raw="x")


def test_mixkit_listing_parses_relative_href_to_item_url():
    """A listagem expõe `href="/free-stock-video/...-id/"`; o parser antigo só via URL absoluta https."""
    from app.services.mixkit_public_scraper import _all_item_urls_from_listing, _pick_item_url_from_listing

    rel = '<a href="/free-stock-video/waterfall-in-forest-2213/">t</a>'
    assert _all_item_urls_from_listing(rel) == [
        "https://mixkit.co/free-stock-video/waterfall-in-forest-2213/",
    ]
    legacy = '<a href="https://mixkit.co/free-stock-video/legacy-slug-99/">old</a>'
    assert _all_item_urls_from_listing(legacy) == ["https://mixkit.co/free-stock-video/legacy-slug-99/"]

    grid = (
        '<a href="/free-stock-video/aaa-1/"></a>'
        '<a href="/free-stock-video/bbb-2/"></a>'
        '<a href="/free-stock-video/ccc-3/"></a>'
    )
    urls = _all_item_urls_from_listing(grid)
    assert len(urls) == 3
    u0 = _pick_item_url_from_listing(grid, normalized_query="same", listing_pick_offset=0)
    u1 = _pick_item_url_from_listing(grid, normalized_query="same", listing_pick_offset=1)
    assert u0 in urls and u1 in urls
    assert u0 != u1


def test_pikwizard_listing_parses_jsonld_and_item_has_mp4_preview():
    from app.services.pikwizard_public_scraper import (
        _all_item_urls_from_listing,
        _mp4_url_from_item_page,
        _pick_item_url_from_listing,
    )

    listing_html = """
    <html>
      <head></head>
      <body>
        <script type="application/ld+json">
          {"@context":"https://schema.org","@type":"ItemList","itemListElement":[
            {"@type":"ListItem","position":1,"url":"https://pikwizard.com/video/a/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/"},
            {"@type":"ListItem","position":2,"url":"https://pikwizard.com/video/b/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/"}
          ]}
        </script>
      </body>
    </html>
    """
    urls = _all_item_urls_from_listing(listing_html)
    assert urls == [
        "https://pikwizard.com/video/a/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/",
        "https://pikwizard.com/video/b/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/",
    ]
    u0 = _pick_item_url_from_listing(listing_html, normalized_query="dna helix", listing_pick_offset=0)
    u1 = _pick_item_url_from_listing(listing_html, normalized_query="dna helix", listing_pick_offset=1)
    assert u0 in urls and u1 in urls
    assert u0 != u1

    item_html = r"""
      <script>
        self.__next_f.push([1,"...\"url_video_preview\":\"https://player.vimeo.com/progressive_redirect/playback/1162706361/rendition/240p/file.mp4?loc=external\u0026oauth2_token_id=1\u0026signature=abc\"..."])
      </script>
    """
    mp4 = _mp4_url_from_item_page(item_html)
    assert mp4 is not None
    assert mp4.startswith("https://player.vimeo.com/progressive_redirect/")
    assert ".mp4" in mp4
