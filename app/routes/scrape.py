from datetime import datetime

from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models.promo import Promo
from ..models.website import Website, WebsiteProduct
from ..scraper.discovery import discover_products
from ..scraper.runner import scrape_website
from ..utils.decorators import admin_required

bp = Blueprint("scrape", __name__)

DEFAULT_LIMIT = 10
MAX_LIMIT = 50


@bp.post("/<int:website_id>")
@admin_required
def scrape(website_id):
    site = db.session.get(Website, website_id)
    if not site:
        return jsonify(error="website not found"), 404
    if not site.is_active:
        return jsonify(error="website is not active"), 400

    limit = request.args.get("limit", default=DEFAULT_LIMIT, type=int)
    if limit < 1 or limit > MAX_LIMIT:
        return jsonify(error=f"limit must be between 1 and {MAX_LIMIT}"), 400

    discovered = []
    discovery_error = None
    if site.discovery_config:
        already_tracked = {p.product_url for p in site.products}
        try:
            new_urls = discover_products(site, limit=limit, exclude_urls=already_tracked)
        except Exception as e:  # noqa: BLE001
            new_urls = []
            discovery_error = str(e)
        for url in new_urls:
            wp = WebsiteProduct(website_id=site.id, product_url=url, is_active=True)
            db.session.add(wp)
            discovered.append(url)
        if discovered:
            db.session.commit()

    results, errors = scrape_website(site)

    inserted = 0
    updated = 0
    skipped_no_promo = 0
    for r in results:
        url = r.get("product_url")
        if not url:
            continue
        final_price = r.get("price")
        old_price = r.get("old_price")
        on_promo = (
            final_price is not None
            and old_price is not None
            and old_price > final_price
        )

        existing = Promo.query.filter_by(website_id=site.id, product_url=url).first()

        if not on_promo:
            # If a previously-promo'd product is no longer discounted, drop the row
            # so /api/promos only ever shows real promos.
            if existing:
                db.session.delete(existing)
            else:
                skipped_no_promo += 1
            continue

        if existing:
            existing.title = r.get("title") or existing.title
            existing.price = final_price
            existing.old_price = old_price
            existing.discount_percentage = r.get("discount_percentage")
            existing.image_url = r.get("image") or existing.image_url
            existing.currency = r.get("currency") or existing.currency
            if r.get("category_id") is not None:
                existing.category_id = r.get("category_id")
            existing.scraped_at = datetime.utcnow()
            updated += 1
        else:
            db.session.add(Promo(
                website_id=site.id,
                product_url=url,
                category_id=r.get("category_id"),
                title=r.get("title"),
                price=final_price,
                old_price=old_price,
                discount_percentage=r.get("discount_percentage"),
                image_url=r.get("image"),
                currency=r.get("currency"),
            ))
            inserted += 1

    site.last_scraped_at = datetime.utcnow()
    db.session.commit()

    return jsonify(
        discovered=len(discovered),
        scraped=len(results),
        inserted=inserted,
        updated=updated,
        skipped_no_promo=skipped_no_promo,
        errors=errors,
        discovery_error=discovery_error,
    )
