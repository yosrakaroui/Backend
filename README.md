# Promo aggregator — Flask backend

Small JSON API for a Tunisian-stores promo aggregator. Mobile app authenticates
with JWT, picks favorite categories, and fetches matched promos. Admins manage
source websites and trigger scrapes.

## Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # then edit the secrets
python run.py              # http://localhost:5000
```

The SQLite file is created automatically at `backend/instance/app.db` on first
boot.

## Make the first user an admin

There's no admin self-promote endpoint. Register a user, then run:

```bash
flask --app run shell
>>> from app.extensions import db
>>> from app.models.user import User
>>> u = User.query.filter_by(username="yosra").first()
>>> u.is_admin = True
>>> db.session.commit()
```

## Tests

```bash
pytest -q
```

## End-to-end smoke test

```bash
# 1. register
curl -s -X POST localhost:5000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"pw1234"}'

# 2. login
TOKEN=$(curl -s -X POST localhost:5000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"pw1234"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# 3. (admin) create a category
curl -s -X POST localhost:5000/api/categories \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"electronics"}'

# 4. (admin) add Mytek as a website with selector_config (per-product) +
#    discovery_config (where to find products). No manual product URLs needed.
curl -s -X POST localhost:5000/api/websites \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{
    "name": "Mytek",
    "url":  "https://www.mytek.tn",
    "selector_config": {
      "title":       "h1.page-title span.base",
      "final_price": ".product-info-price span[data-price-type=\"finalPrice\"]@data-price-amount",
      "old_price":   ".product-info-price span[data-price-type=\"oldPrice\"]@data-price-amount",
      "image":       "meta[property=\"og:image\"]@content",
      "currency":    "meta[itemprop=\"priceCurrency\"]@content"
    },
    "discovery_config": {
      "type": "sitemap",
      "url":  "https://www.mytek.tn/media/sitemap/sitemap_products.xml",
      "product_url_regex": "\\.html$"
    }
  }'

# 5. (admin) trigger scrape — discovers up to 10 NEW URLs, scrapes them, saves only promos.
curl -s -X POST "localhost:5000/api/admin/scrape/1?limit=10" \
  -H "Authorization: Bearer $TOKEN"

# 6. call again to fetch the next 10 (already-tracked URLs are skipped)
curl -s -X POST "localhost:5000/api/admin/scrape/1?limit=10" \
  -H "Authorization: Bearer $TOKEN"

# 7. set user favorites and list matched promos
curl -s -X PUT localhost:5000/api/me/favorites \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"category_ids":[1]}'

curl -s "localhost:5000/api/promos?match_favorites=true" \
  -H "Authorization: Bearer $TOKEN"
```

## API reference

### Auth (public)
- `POST /api/auth/register {username, password}` → `{access_token, user}`
- `POST /api/auth/login {username, password}` → `{access_token, user}`

### Me (JWT required)
- `GET /api/me`
- `GET /api/me/favorites`
- `PUT /api/me/favorites {category_ids: [int]}`

### Categories
- `GET /api/categories` (auth)
- `POST /api/categories {name}` (admin)
- `DELETE /api/categories/<id>` (admin)

### Websites (admin only)
- `GET /api/websites`
- `POST /api/websites {name, url, selector_config, discovery_config, is_active}`
- `GET /api/websites/<id>` (includes tracked products)
- `PUT /api/websites/<id>`
- `DELETE /api/websites/<id>`
- `POST /api/websites/<id>/products {product_url, category_id}`
- `DELETE /api/websites/<id>/products/<pid>`

### Promos (auth)
- `GET /api/promos?category_id=&website_id=&match_favorites=true`
- `GET /api/promos/<id>`
- `DELETE /api/promos/<id>` (admin)

### Scrape (admin)
- `POST /api/admin/scrape/<website_id>?limit=10` → `{discovered, scraped, inserted, updated, skipped_no_promo, errors, discovery_error}`

  When the website has a `discovery_config`, each call:
  1. Discovers up to `limit` (default 10, max 50) **new** product URLs not already tracked.
  2. Inserts them as `WebsiteProduct` rows.
  3. Re-scrapes every active tracked product (refreshes prices on existing ones).
  4. Saves a `Promo` row **only when there's an actual discount** (`old_price > final_price`).
  5. Removes Promo rows for products whose discount has ended.

  Re-call to fetch the next batch of products.

## How the scraper works

A Website has two configs:

- `selector_config` — how to extract fields from a single product page.
- `discovery_config` — how to find product URLs to scrape.

Both are JSON objects. In `selector_config`, values are CSS selectors;
append `@attr` to read an attribute instead of element text.

### discovery_config

Two types are supported:

```json
// 1) page — extract product links from any URL
{
  "type": "page",
  "url": "https://www.mytek.tn/promotions",
  "product_link_selector": "a.product-item-link"
}

// 2) sitemap — read sitemap.xml (sitemap-index recursion is handled),
//    optionally filtered by a regex against URLs
{
  "type": "sitemap",
  "url": "https://www.mytek.tn/media/sitemap/sitemap_products.xml",
  "product_url_regex": "\\.html$"
}
```

If `discovery_config` is null, you can still add tracked products manually via
`POST /api/websites/<id>/products`.

Validated configs:

**Mytek.tn (Magento)** — selectors are scoped under `.product-info-price` because the page also contains related-product price blocks that would otherwise match first.

```json
{
  "title":       "h1.page-title span.base",
  "final_price": ".product-info-price span[data-price-type='finalPrice']@data-price-amount",
  "old_price":   ".product-info-price span[data-price-type='oldPrice']@data-price-amount",
  "image":       "meta[property='og:image']@content",
  "currency":    "meta[itemprop='priceCurrency']@content"
}
```

**Fatales.tn (PrestaShop)**

```json
{
  "title":       "h1[itemprop='name']",
  "final_price": "span[itemprop='price']@content",
  "image":       "meta[property='og:image']@content"
}
```

`discount_percentage` is computed automatically when both `final_price` and
`old_price` are extracted.

## What's intentionally out of scope (v1)

- No auto-discovery of product URLs — admin pastes URLs to track.
- No background scheduler — scraping is admin-triggered.
- No JS-rendered sites — works on any server-rendered storefront. To add a
  Cloudflare-protected or React-rendered site later, plug in Playwright behind
  a `Website.scraper_type` enum.
- No password reset, no refresh tokens, no rate limiting.
