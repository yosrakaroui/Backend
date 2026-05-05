from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models.promo import Promo
from ..utils.decorators import admin_required, current_user

bp = Blueprint("promos", __name__)


@bp.get("")
@jwt_required()
def list_promos():
    q = Promo.query
    category_id = request.args.get("category_id", type=int)
    website_id = request.args.get("website_id", type=int)
    match_favorites = request.args.get("match_favorites", "").lower() in ("1", "true", "yes")

    if category_id is not None:
        q = q.filter(Promo.category_id == category_id)
    if website_id is not None:
        q = q.filter(Promo.website_id == website_id)
    if match_favorites:
        user = current_user()
        if not user:
            return jsonify(error="not found"), 404
        fav_ids = [c.id for c in user.favorite_categories]
        if not fav_ids:
            return jsonify([])
        q = q.filter(Promo.category_id.in_(fav_ids))

    q = q.order_by(Promo.scraped_at.desc())
    return jsonify([p.to_dict() for p in q.all()])


@bp.get("/<int:promo_id>")
@jwt_required()
def get_promo(promo_id):
    p = db.session.get(Promo, promo_id)
    if not p:
        return jsonify(error="not found"), 404
    return jsonify(p.to_dict())


@bp.delete("/<int:promo_id>")
@admin_required
def delete_promo(promo_id):
    p = db.session.get(Promo, promo_id)
    if not p:
        return jsonify(error="not found"), 404
    db.session.delete(p)
    db.session.commit()
    return jsonify(deleted=promo_id)
