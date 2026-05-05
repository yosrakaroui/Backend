from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models.category import Category
from ..utils.decorators import current_user

bp = Blueprint("users", __name__)


@bp.get("")
@jwt_required()
def me():
    user = current_user()
    if not user:
        return jsonify(error="not found"), 404
    return jsonify(user.to_dict())


@bp.get("/favorites")
@jwt_required()
def get_favorites():
    user = current_user()
    if not user:
        return jsonify(error="not found"), 404
    return jsonify([c.to_dict() for c in user.favorite_categories])


@bp.put("/favorites")
@jwt_required()
def set_favorites():
    user = current_user()
    if not user:
        return jsonify(error="not found"), 404

    data = request.get_json(silent=True) or {}
    ids = data.get("category_ids")
    if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
        return jsonify(error="category_ids must be a list of integers"), 400

    cats = Category.query.filter(Category.id.in_(ids)).all() if ids else []
    found_ids = {c.id for c in cats}
    missing = [i for i in ids if i not in found_ids]
    if missing:
        return jsonify(error=f"unknown category ids: {missing}"), 400

    user.favorite_categories = cats
    db.session.commit()
    return jsonify([c.to_dict() for c in user.favorite_categories])
