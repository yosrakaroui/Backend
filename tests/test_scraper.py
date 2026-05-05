"""Unit tests for the scraper that don't hit the network."""
from app.scraper.runner import _extract, _split_selector, _to_float, scrape_product


def test_split_selector():
    assert _split_selector("h1.title") == ("h1.title", None)
    assert _split_selector("meta[property='og:image']@content") == (
        "meta[property='og:image']", "content",
    )


def test_to_float():
    assert _to_float("2339") == 2339.0
    assert _to_float("2339,00") == 2339.00
    assert _to_float("2 339,00 DT") == 2339.00
    assert _to_float("2,339.50") == 2339.50  # mixed: comma is thousands
    assert _to_float(None) is None
    assert _to_float("") is None
    assert _to_float("DT") is None


def test_extract_text_and_attr():
    from bs4 import BeautifulSoup
    html = """
    <html><body>
      <h1 class="page-title"><span class="base">Hello</span></h1>
      <span data-price-amount="2339" data-price-type="finalPrice"></span>
      <meta property="og:image" content="https://x/y.jpg">
    </body></html>
    """
    soup = BeautifulSoup(html, "html.parser")
    assert _extract(soup, "h1.page-title span.base") == "Hello"
    assert _extract(soup, "span[data-price-type='finalPrice']@data-price-amount") == "2339"
    assert _extract(soup, "meta[property='og:image']@content") == "https://x/y.jpg"
    assert _extract(soup, "h1.missing") is None


def test_scrape_product_computes_discount(monkeypatch):
    html = """
    <h1 class="page-title"><span class="base">Asus Laptop</span></h1>
    <span data-price-type='finalPrice' data-price-amount='2339'></span>
    <span data-price-type='oldPrice' data-price-amount='2429'></span>
    <meta property='og:image' content='https://example.com/img.jpg'>
    """
    monkeypatch.setattr("app.scraper.runner.fetch_html", lambda url, session=None: html)
    config = {
        "title": "h1.page-title span.base",
        "final_price": "span[data-price-type='finalPrice']@data-price-amount",
        "old_price": "span[data-price-type='oldPrice']@data-price-amount",
        "image": "meta[property='og:image']@content",
    }
    out = scrape_product("https://example.com/asus", config)
    assert out["title"] == "Asus Laptop"
    assert out["price"] == 2339.0
    assert out["old_price"] == 2429.0
    assert out["discount_percentage"] == 3.71
    assert out["image"] == "https://example.com/img.jpg"
    assert out["product_url"] == "https://example.com/asus"


def test_scrape_product_no_discount_when_missing_old(monkeypatch):
    html = "<h1 class='page-title'><span class='base'>X</span></h1>"
    monkeypatch.setattr("app.scraper.runner.fetch_html", lambda url, session=None: html)
    out = scrape_product("https://example.com/x", {"title": "h1.page-title span.base"})
    assert out["title"] == "X"
    assert out["discount_percentage"] is None
