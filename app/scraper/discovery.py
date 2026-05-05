"""Find product URLs to scrape.

Two discovery types are supported, configured per Website via `discovery_config`:

1. type=page — fetch a URL, extract product links matching a CSS selector.

   {"type": "page",
    "url": "https://www.mytek.tn/promotions",
    "product_link_selector": "a.product-item-link"}

2. type=sitemap — fetch sitemap.xml (handles sitemap-index recursion),
   filter URLs by an optional regex.

   {"type": "sitemap",
    "url": "https://www.mytek.tn/media/sitemap/sitemap.xml",
    "product_url_regex": ".+\\.html$"}

`discover_products(website, limit, exclude_urls)` returns up to `limit` URLs
not already in `exclude_urls`.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Iterable
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
REQUEST_TIMEOUT = 20
SITEMAP_RECURSION_CAP = 10  # max number of sub-sitemaps to fetch
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def _fetch(url: str, session: requests.Session) -> str:
    resp = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.text


def _discover_page(config: dict, session: requests.Session) -> Iterable[str]:
    url = config.get("url")
    selector = config.get("product_link_selector")
    if not url or not selector:
        raise ValueError("page discovery requires 'url' and 'product_link_selector'")

    html = _fetch(url, session)
    soup = BeautifulSoup(html, "html.parser")
    seen: set[str] = set()
    for el in soup.select(selector):
        href = el.get("href")
        if not href:
            continue
        absolute = urljoin(url, href)
        if absolute in seen:
            continue
        seen.add(absolute)
        yield absolute


def _discover_sitemap(config: dict, session: requests.Session) -> Iterable[str]:
    root_url = config.get("url")
    if not root_url:
        raise ValueError("sitemap discovery requires 'url'")
    pattern = config.get("product_url_regex")
    regex = re.compile(pattern) if pattern else None

    fetched = 0
    queue: list[str] = [root_url]
    seen_sitemaps: set[str] = set()

    while queue and fetched < SITEMAP_RECURSION_CAP:
        sm_url = queue.pop(0)
        if sm_url in seen_sitemaps:
            continue
        seen_sitemaps.add(sm_url)
        fetched += 1

        try:
            xml = _fetch(sm_url, session)
            root = ET.fromstring(xml)
        except (ET.ParseError, requests.RequestException):
            continue

        tag = root.tag
        if tag.endswith("sitemapindex"):
            for sm in root.findall(f"{SITEMAP_NS}sitemap/{SITEMAP_NS}loc"):
                if sm.text:
                    queue.append(sm.text.strip())
        elif tag.endswith("urlset"):
            for loc in root.findall(f"{SITEMAP_NS}url/{SITEMAP_NS}loc"):
                if not loc.text:
                    continue
                url = loc.text.strip()
                if regex and not regex.search(url):
                    continue
                yield url


def discover_products(website, *, limit: int, exclude_urls: set[str]) -> list[str]:
    """Return up to `limit` candidate product URLs not already in `exclude_urls`."""
    config = website.discovery_config or {}
    if not isinstance(config, dict) or not config:
        return []

    dtype = config.get("type")
    session = requests.Session()
    if dtype == "page":
        gen = _discover_page(config, session)
    elif dtype == "sitemap":
        gen = _discover_sitemap(config, session)
    else:
        raise ValueError(f"unknown discovery type: {dtype!r}")

    out: list[str] = []
    for url in gen:
        if url in exclude_urls:
            continue
        if url in out:
            continue
        out.append(url)
        if len(out) >= limit:
            break
    return out
