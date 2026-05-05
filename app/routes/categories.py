from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models.category import Category
from ..utils.decorators import admin_required

bp = Blueprint("categories", __name__)


@bp.get("")
@jwt_required()
def list_categories():
    cats = Category.query.order_by(Category.name).all()
    return jsonify([c.to_dict() for c in cats])


@bp.post("")
@admin_required
def create_category():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify(error="name is required"), 400
    if Category.query.filter_by(name=name).first():
        return jsonify(error="category already exists"), 409
    cat = Category(name=name)
    db.session.add(cat)
    db.session.commit()
    return jsonify(cat.to_dict()), 201


@bp.delete("/<int:cat_id>")
@admin_required
def delete_category(cat_id):
    cat = db.session.get(Category, cat_id)
    if not cat:
        return jsonify(error="not found"), 404
    db.session.delete(cat)
    db.session.commit()
    return jsonify(deleted=cat_id)
