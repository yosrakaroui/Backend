from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models.website import Website, WebsiteProduct
from ..utils.decorators import admin_required

bp = Blueprint("websites", __name__)


@bp.get("")
@admin_required
def list_websites():
    sites = Website.query.order_by(Website.id).all()
    return jsonify([s.to_dict() for s in sites])


@bp.post("")
@admin_required
def create_website():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    if not name or not url:
        return jsonify(error="name and url are required"), 400
    if Website.query.filter_by(url=url).first():
        return jsonify(error="website already exists"), 409
    selector_config = data.get("selector_config")
    if selector_config is not None and not isinstance(selector_config, dict):
        return jsonify(error="selector_config must be a JSON object"), 400
    discovery_config = data.get("discovery_config")
    if discovery_config is not None and not isinstance(discovery_config, dict):
        return jsonify(error="discovery_config must be a JSON object"), 400
    site = Website(
        name=name,
        url=url,
        selector_config=selector_config,
        discovery_config=discovery_config,
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(site)
    db.session.commit()
    return jsonify(site.to_dict()), 201


@bp.get("/<int:site_id>")
@admin_required
def get_website(site_id):
    site = db.session.get(Website, site_id)
    if not site:
        return jsonify(error="not found"), 404
    payload = site.to_dict()
    payload["products"] = [p.to_dict() for p in site.products]
    return jsonify(payload)


@bp.put("/<int:site_id>")
@admin_required
def update_website(site_id):
    site = db.session.get(Website, site_id)
    if not site:
        return jsonify(error="not found"), 404
    data = request.get_json(silent=True) or {}
    if "selector_config" in data:
        if data["selector_config"] is not None and not isinstance(data["selector_config"], dict):
            return jsonify(error="selector_config must be a JSON object"), 400
        site.selector_config = data["selector_config"]
    if "discovery_config" in data:
        if data["discovery_config"] is not None and not isinstance(data["discovery_config"], dict):
            return jsonify(error="discovery_config must be a JSON object"), 400
        site.discovery_config = data["discovery_config"]
    for field in ("name", "url"):
        if field in data:
            setattr(site, field, data[field])
    if "is_active" in data:
        site.is_active = bool(data["is_active"])
    db.session.commit()
    return jsonify(site.to_dict())


@bp.delete("/<int:site_id>")
@admin_required
def delete_website(site_id):
    site = db.session.get(Website, site_id)
    if not site:
        return jsonify(error="not found"), 404
    db.session.delete(site)
    db.session.commit()
    return jsonify(deleted=site_id)


@bp.post("/<int:site_id>/products")
@admin_required
def add_product(site_id):
    site = db.session.get(Website, site_id)
    if not site:
        return jsonify(error="website not found"), 404
    data = request.get_json(silent=True) or {}
    product_url = (data.get("product_url") or "").strip()
    if not product_url:
        return jsonify(error="product_url is required"), 400
    existing = WebsiteProduct.query.filter_by(website_id=site_id, product_url=product_url).first()
    if existing:
        return jsonify(error="product_url already tracked", id=existing.id), 409

    wp = WebsiteProduct(
        website_id=site_id,
        product_url=product_url,
        category_id=data.get("category_id"),
        is_active=bool(data.get("is_active", True)),
    )
    db.session.add(wp)
    db.session.commit()
    return jsonify(wp.to_dict()), 201


@bp.delete("/<int:site_id>/products/<int:product_id>")
@admin_required
def delete_product(site_id, product_id):
    wp = WebsiteProduct.query.filter_by(id=product_id, website_id=site_id).first()
    if not wp:
        return jsonify(error="not found"), 404
    db.session.delete(wp)
    db.session.commit()
    return jsonify(deleted=product_id)
