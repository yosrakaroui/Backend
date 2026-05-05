"""Synchronous web scraper.

A selector_config is a JSON object whose values are CSS selectors. Append
"@attr" to read an attribute instead of element text:

    "title":       "h1.page-title span.base"
    "final_price": "span[data-price-type='finalPrice']@data-price-amount"

scrape_product(url, config) -> dict with the keys present in config plus
computed `discount_percentage` when both `final_price` and `old_price` exist.
"""
from __future__ import annotations

import re
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
REQUEST_TIMEOUT = 15
INTER_REQUEST_SLEEP = 1.0


def _split_selector(spec: str) -> tuple[str, Optional[str]]:
    if "@" in spec:
        sel, _, attr = spec.rpartition("@")
        return sel.strip(), attr.strip()
    return spec.strip(), None


def _extract(soup: BeautifulSoup, spec: str) -> Optional[str]:
    selector, attr = _split_selector(spec)
    el = soup.select_one(selector)
    if el is None:
        return None
    if attr:
        val = el.get(attr)
        return val.strip() if isinstance(val, str) else None
    return el.get_text(strip=True) or None


def _to_float(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    # Keep digits, dot, comma, minus. Magento uses "2339" or "2339.00";
    # PrestaShop's `content` attr gives "10". Display strings like "2 339,00 DT"
    # are also tolerated.
    cleaned = re.sub(r"[^\d.,\-]", "", s)
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        # mixed: assume comma is thousands separator
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        # comma is decimal sep in fr-style
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def fetch_html(url: str, session: Optional[requests.Session] = None) -> str:
    s = session or requests.Session()
    resp = s.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.text


def scrape_product(url: str, selector_config: dict, session: Optional[requests.Session] = None) -> dict:
    html = fetch_html(url, session=session)
    soup = BeautifulSoup(html, "html.parser")

    out: dict = {"product_url": url}
    for key, spec in selector_config.items():
        out[key] = _extract(soup, spec)

    final_price = _to_float(out.get("final_price"))
    old_price = _to_float(out.get("old_price"))
    out["price"] = final_price
    out["old_price"] = old_price

    if final_price is not None and old_price is not None and old_price > 0 and old_price > final_price:
        out["discount_percentage"] = round((old_price - final_price) / old_price * 100, 2)
    elif out.get("discount_pct"):
        out["discount_percentage"] = _to_float(out.get("discount_pct"))
    else:
        out["discount_percentage"] = None

    return out


def scrape_website(website, *, sleep: float = INTER_REQUEST_SLEEP) -> tuple[list[dict], list[dict]]:
    """Scrape every active tracked product on the website.

    Returns (results, errors). Each result is a dict ready to upsert into Promo.
    """
    config = website.selector_config or {}
    if not isinstance(config, dict) or not config:
        return [], [{"error": "selector_config is empty or not an object"}]

    results: list[dict] = []
    errors: list[dict] = []
    session = requests.Session()

    products = [p for p in website.products if p.is_active]
    for i, product in enumerate(products):
        if i > 0 and sleep > 0:
            time.sleep(sleep)
        try:
            data = scrape_product(product.product_url, config, session=session)
            data["category_id"] = product.category_id
            results.append(data)
        except Exception as e:  # noqa: BLE001 — we want to keep going
            errors.append({"product_url": product.product_url, "error": str(e)})

    return results, errors
