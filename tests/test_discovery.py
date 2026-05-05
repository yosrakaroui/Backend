"""Unit tests for discovery (no network)."""
from app.scraper import discovery


class _FakeWebsite:
    def __init__(self, dc):
        self.discovery_config = dc


def test_discover_page(monkeypatch):
    html = """
    <html><body>
      <a class="product-item-link" href="https://shop.tn/a.html">A</a>
      <a class="product-item-link" href="/b.html">B</a>
      <a class="other" href="/ignored">no</a>
      <a class="product-item-link" href="https://shop.tn/a.html">A again</a>
    </body></html>
    """
    monkeypatch.setattr(discovery, "_fetch", lambda url, session: html)
    site = _FakeWebsite({
        "type": "page",
        "url": "https://shop.tn/promotions",
        "product_link_selector": "a.product-item-link",
    })
    urls = discovery.discover_products(site, limit=10, exclude_urls=set())
    assert urls == ["https://shop.tn/a.html", "https://shop.tn/b.html"]


def test_discover_page_respects_limit_and_excludes(monkeypatch):
    html = "".join(f'<a class="p" href="/x{i}.html">x</a>' for i in range(20))
    monkeypatch.setattr(discovery, "_fetch", lambda url, session: html)
    site = _FakeWebsite({
        "type": "page",
        "url": "https://shop.tn",
        "product_link_selector": "a.p",
    })
    urls = discovery.discover_products(
        site, limit=5, exclude_urls={"https://shop.tn/x0.html", "https://shop.tn/x1.html"},
    )
    assert urls == [f"https://shop.tn/x{i}.html" for i in range(2, 7)]


def test_discover_sitemap_with_index(monkeypatch):
    pages = {
        "https://shop.tn/sitemap.xml": (
            '<?xml version="1.0"?>'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<sitemap><loc>https://shop.tn/products.xml</loc></sitemap>'
            '<sitemap><loc>https://shop.tn/categories.xml</loc></sitemap>'
            '</sitemapindex>'
        ),
        "https://shop.tn/products.xml": (
            '<?xml version="1.0"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://shop.tn/p1.html</loc></url>'
            '<url><loc>https://shop.tn/p2.html</loc></url>'
            '</urlset>'
        ),
        "https://shop.tn/categories.xml": (
            '<?xml version="1.0"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://shop.tn/c1</loc></url>'
            '</urlset>'
        ),
    }
    monkeypatch.setattr(discovery, "_fetch", lambda url, session: pages[url])
    site = _FakeWebsite({
        "type": "sitemap",
        "url": "https://shop.tn/sitemap.xml",
        "product_url_regex": r"\.html$",
    })
    urls = discovery.discover_products(site, limit=10, exclude_urls=set())
    assert urls == ["https://shop.tn/p1.html", "https://shop.tn/p2.html"]


def test_unknown_type_raises(monkeypatch):
    site = _FakeWebsite({"type": "carrier-pigeon"})
    try:
        discovery.discover_products(site, limit=5, exclude_urls=set())
    except ValueError as e:
        assert "carrier-pigeon" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_no_config_returns_empty():
    assert discovery.discover_products(_FakeWebsite(None), limit=5, exclude_urls=set()) == []
    assert discovery.discover_products(_FakeWebsite({}), limit=5, exclude_urls=set()) == []
