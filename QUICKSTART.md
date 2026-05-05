# Quick Start — From zero to live promos from Mytek and Fatales

This walks you through installing the backend on a fresh machine and scraping
real promos from both Mytek.tn and Fatales.tn. Copy-paste each block.

> Prereqs: Python 3.11+, `curl`, internet access. Linux/macOS shell.

---

## 1. Install & run

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # edit the secrets later if you want
python run.py              # listens on http://localhost:5000
```

In a second terminal, sanity check:

```bash
curl -s localhost:5000/api/health
# → {"status":"ok"}
```

The SQLite DB is auto-created at `backend/instance/app.db` on first boot.

---

## 2. Register a user and grab the JWT

```bash
TOKEN=$(curl -s -X POST localhost:5000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"pw1234"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
echo "$TOKEN" | head -c 40 ; echo "..."
```

## 3. Promote that user to admin

There's no self-promotion endpoint — do it once via the Flask shell:

```bash
python -c "
from app import create_app
from app.extensions import db
from app.models.user import User
app = create_app()
with app.app_context():
    u = User.query.filter_by(username='alice').first()
    u.is_admin = True
    db.session.commit()
print('alice is admin')
"
```

## 4. Create a category

```bash
curl -s -X POST localhost:5000/api/categories \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"electronics"}'
# → {"id":1,"name":"electronics"}
```

---

## 5. Add Mytek (Magento)

`selector_config` says how to read a single product page.
`discovery_config` says where to find product URLs to scrape.

```bash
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
# → {"id":1, ...}
```

### Scrape it (10 products at a time)

```bash
curl -s -X POST "localhost:5000/api/admin/scrape/1?limit=10" \
  -H "Authorization: Bearer $TOKEN"
# → {"discovered":10,"scraped":10,"inserted":N,"updated":0,
#    "skipped_no_promo":(10-N),"errors":[],"discovery_error":null}
```

`inserted` is the number of products on actual promo (price < old price).
Call again to fetch the next 10:

```bash
curl -s -X POST "localhost:5000/api/admin/scrape/1?limit=10" \
  -H "Authorization: Bearer $TOKEN"
```

---

## 6. Add Fatales (PrestaShop)

For Fatales we discover products from the **homepage promo grid** instead of
the sitemap, because Fatales' sitemap is in alphabetical/historical order
(first products are old Lancôme bottles that aren't currently discounted),
while the homepage prominently features the products on active promo.

```bash
curl -s -X POST localhost:5000/api/websites \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{
    "name": "Fatales",
    "url":  "https://www.fatales.tn",
    "selector_config": {
      "title":       "h1[itemprop=\"name\"]",
      "final_price": "span[itemprop=\"price\"]@content",
      "old_price":   "span.regular-price",
      "image":       "meta[property=\"og:image\"]@content"
    },
    "discovery_config": {
      "type": "page",
      "url":  "https://www.fatales.tn/",
      "product_link_selector": "a.product_img_link"
    }
  }'
# → {"id":2, ...}
```

> If you'd rather walk the full catalog (3000+ products), swap to:
> `"discovery_config":{"type":"sitemap","url":"https://www.fatales.tn/1_index_sitemap.xml","product_url_regex":"\\.html$"}`
> The first batches won't be on promo, but you'll eventually walk through
> the entire catalog and find them.

### Scrape it

```bash
curl -s -X POST "localhost:5000/api/admin/scrape/2?limit=10" \
  -H "Authorization: Bearer $TOKEN"
```

---

## 7. See your promos

All promos from both sites:

```bash
curl -s localhost:5000/api/promos -H "Authorization: Bearer $TOKEN" \
  | python -m json.tool
```

Filtered by site:

```bash
curl -s "localhost:5000/api/promos?website_id=1" -H "Authorization: Bearer $TOKEN"
curl -s "localhost:5000/api/promos?website_id=2" -H "Authorization: Bearer $TOKEN"
```

Pretty-print summary:

```bash
curl -s localhost:5000/api/promos -H "Authorization: Bearer $TOKEN" | python -c "
import sys, json
for p in json.load(sys.stdin):
    site = p['website']['name']
    print(f\"  -{p['discount_percentage']:5.1f}%  {p['price']:>9.2f} {p['currency'] or '':3}  was {p['old_price']:>9.2f}  [{site}]  {p['title'][:50]}\")
"
```

---

## 8. (Optional) Match against user favorites

```bash
# tag the existing promos with a category — or just set favorites + filter:
curl -s -X PUT localhost:5000/api/me/favorites \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"category_ids":[1]}'

curl -s "localhost:5000/api/promos?match_favorites=true" \
  -H "Authorization: Bearer $TOKEN"
```

(Discovered products don't get a category by default. To attach one,
either edit the `WebsiteProduct.category_id` directly or POST products
manually with a category — see the main `README.md`.)

---

## How it works in 6 lines

1. `discovery_config` → finds product URLs (sitemap or any HTML listing page).
2. Each scrape call discovers up to `?limit=` (default 10) **new** URLs.
3. Already-tracked URLs are skipped — re-call to get the next batch.
4. Every tracked product is re-scraped on each call (price refresh).
5. A `Promo` row is saved **only when `old_price > final_price`**.
6. If a product comes off promo, its `Promo` row is removed automatically.

---

## Reset everything

```bash
# stop the server (Ctrl+C in its terminal)
rm backend/instance/app.db
# restart — fresh DB
```

---

## Troubleshooting

| symptom | cause | fix |
|---|---|---|
| `Bad Authorization header` | `$TOKEN` is empty | the previous register/login failed — re-run step 2 |
| `inserted: 0` after scrape | first 10 sitemap items aren't on promo | call again with `?limit=10` to fetch more, or use a category sitemap |
| `discovery_error: ...` | sitemap URL changed or 404 | open the URL in a browser to confirm; update with `PUT /api/websites/<id>` |
| scrape takes 30s+ | 1s polite delay × 10 products | normal — the cap is `limit=50` |
| `address already in use` | a previous Flask is still running | `pkill -f run.py` then restart |

---

## What's next

- Add Tunisianet, Wiki, MTS, etc. — same `selector_config` + `discovery_config` shape.
- Connect the mobile app: `/api/auth/login` → JWT → `/api/promos?match_favorites=true`.
- For background scraping (no manual trigger), add APScheduler — see `README.md` "out of scope".
