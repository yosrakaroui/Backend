"""Integration tests for the scrape endpoint with discovery + promo filtering."""
from .conftest import auth


HTML_PRODUCT_ON_SALE = """
<h1 class='page-title'><span class='base'>Laptop</span></h1>
<span data-price-type='finalPrice' data-price-amount='800'></span>
<span data-price-type='oldPrice' data-price-amount='1000'></span>
<meta property='og:image' content='https://x/img.jpg'>
"""

HTML_PRODUCT_NO_DISCOUNT = """
<h1 class='page-title'><span class='base'>Mouse</span></h1>
<span data-price-type='finalPrice' data-price-amount='50'></span>
<meta property='og:image' content='https://x/m.jpg'>
"""

LISTING_HTML = """
<a class='product-item-link' href='https://shop.tn/laptop.html'>laptop</a>
<a class='product-item-link' href='https://shop.tn/mouse.html'>mouse</a>
"""


def _seed_website(app, *, discovery_config=None, selector_config=None):
    from app.extensions import db
    from app.models.website import Website
    selector_config = selector_config or {
        "title": "h1.page-title span.base",
        "final_price": "span[data-price-type='finalPrice']@data-price-amount",
        "old_price": "span[data-price-type='oldPrice']@data-price-amount",
        "image": "meta[property='og:image']@content",
    }
    with app.app_context():
        site = Website(
            name="Shop",
            url="https://shop.tn",
            selector_config=selector_config,
            discovery_config=discovery_config,
        )
        db.session.add(site)
        db.session.commit()
        return site.id


def _patch_fetches(monkeypatch, listing=None, products=None):
    products = products or {}

    def fake_fetch_html(url, session=None):
        if url in products:
            return products[url]
        raise AssertionError(f"unexpected fetch: {url}")

    def fake_discovery_fetch(url, session):
        if url == "listing":
            return listing
        raise AssertionError(f"unexpected discovery fetch: {url}")

    monkeypatch.setattr("app.scraper.runner.fetch_html", fake_fetch_html)
    monkeypatch.setattr("app.scraper.discovery._fetch", fake_discovery_fetch)
    monkeypatch.setattr("app.scraper.runner.time.sleep", lambda *_args, **_kw: None)


def test_scrape_discovers_and_inserts_only_promos(client, app, admin_token, monkeypatch):
    site_id = _seed_website(app, discovery_config={
        "type": "page",
        "url": "listing",
        "product_link_selector": "a.product-item-link",
    })
    _patch_fetches(
        monkeypatch,
        listing=LISTING_HTML,
        products={
            "https://shop.tn/laptop.html": HTML_PRODUCT_ON_SALE,
            "https://shop.tn/mouse.html": HTML_PRODUCT_NO_DISCOUNT,
        },
    )

    r = client.post(f"/api/admin/scrape/{site_id}?limit=10", headers=auth(admin_token))
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert body["discovered"] == 2
    assert body["scraped"] == 2
    assert body["inserted"] == 1     # only the laptop is on promo
    assert body["skipped_no_promo"] == 1
    assert body["errors"] == []

    promos = client.get("/api/promos", headers=auth(admin_token)).get_json()
    assert len(promos) == 1
    assert promos[0]["title"] == "Laptop"
    assert promos[0]["discount_percentage"] == 20.0


def test_second_scrape_only_picks_new_urls(client, app, admin_token, monkeypatch):
    """Calling scrape again with the same listing should not re-add tracked URLs."""
    site_id = _seed_website(app, discovery_config={
        "type": "page",
        "url": "listing",
        "product_link_selector": "a.product-item-link",
    })
    _patch_fetches(
        monkeypatch,
        listing=LISTING_HTML,
        products={
            "https://shop.tn/laptop.html": HTML_PRODUCT_ON_SALE,
            "https://shop.tn/mouse.html": HTML_PRODUCT_NO_DISCOUNT,
        },
    )

    r1 = client.post(f"/api/admin/scrape/{site_id}", headers=auth(admin_token))
    assert r1.get_json()["discovered"] == 2

    r2 = client.post(f"/api/admin/scrape/{site_id}", headers=auth(admin_token))
    body = r2.get_json()
    assert body["discovered"] == 0  # no new URLs to discover
    assert body["scraped"] == 2     # but tracked products are re-scraped to refresh prices


def test_limit_caps_discovery(client, app, admin_token, monkeypatch):
    listing = "".join(f'<a class="p" href="https://shop.tn/p{i}.html">x</a>' for i in range(15))
    site_id = _seed_website(app, discovery_config={
        "type": "page",
        "url": "listing",
        "product_link_selector": "a.p",
    })
    products = {f"https://shop.tn/p{i}.html": HTML_PRODUCT_ON_SALE for i in range(15)}
    _patch_fetches(monkeypatch, listing=listing, products=products)

    r = client.post(f"/api/admin/scrape/{site_id}?limit=3", headers=auth(admin_token))
    body = r.get_json()
    assert body["discovered"] == 3
    assert body["inserted"] == 3
