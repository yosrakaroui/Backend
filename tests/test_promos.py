from datetime import datetime

from .conftest import auth


def _seed(app, *, with_user_favorites=True):
    from app.extensions import db
    from app.models.category import Category
    from app.models.promo import Promo
    from app.models.user import User
    from app.models.website import Website

    with app.app_context():
        elec = Category(name="electronics")
        beauty = Category(name="beauty")
        db.session.add_all([elec, beauty])
        db.session.commit()

        site = Website(name="Demo", url="https://example.com", selector_config={})
        db.session.add(site)
        db.session.commit()

        db.session.add_all([
            Promo(website_id=site.id, category_id=elec.id, title="Laptop",
                  product_url="https://example.com/laptop", price=1000.0, old_price=1200.0,
                  discount_percentage=16.67, scraped_at=datetime.utcnow()),
            Promo(website_id=site.id, category_id=beauty.id, title="Cream",
                  product_url="https://example.com/cream", price=20.0, old_price=25.0,
                  discount_percentage=20.0, scraped_at=datetime.utcnow()),
        ])

        if with_user_favorites:
            user = User.query.filter_by(username="alice").first()
            if user:
                user.favorite_categories = [elec]
        db.session.commit()
        return elec.id, beauty.id


def test_list_promos_requires_jwt(client):
    r = client.get("/api/promos")
    assert r.status_code == 401


def test_list_all_promos(client, app, user_token):
    _seed(app)
    r = client.get("/api/promos", headers=auth(user_token))
    assert r.status_code == 200
    assert len(r.get_json()) == 2


def test_filter_by_category(client, app, user_token):
    elec_id, _ = _seed(app)
    r = client.get(f"/api/promos?category_id={elec_id}", headers=auth(user_token))
    assert r.status_code == 200
    items = r.get_json()
    assert len(items) == 1
    assert items[0]["title"] == "Laptop"


def test_match_favorites(client, app, user_token):
    _seed(app)
    r = client.get("/api/promos?match_favorites=true", headers=auth(user_token))
    assert r.status_code == 200
    items = r.get_json()
    assert len(items) == 1
    assert items[0]["category"]["name"] == "electronics"


def test_match_favorites_with_no_favorites_returns_empty(client, app, user_token):
    _seed(app, with_user_favorites=False)
    r = client.get("/api/promos?match_favorites=true", headers=auth(user_token))
    assert r.status_code == 200
    assert r.get_json() == []


def test_set_favorites(client, app, user_token):
    elec_id, beauty_id = _seed(app, with_user_favorites=False)
    r = client.put("/api/me/favorites", json={"category_ids": [elec_id, beauty_id]},
                   headers=auth(user_token))
    assert r.status_code == 200
    names = sorted(c["name"] for c in r.get_json())
    assert names == ["beauty", "electronics"]


def test_set_favorites_rejects_unknown_id(client, app, user_token):
    _seed(app, with_user_favorites=False)
    r = client.put("/api/me/favorites", json={"category_ids": [9999]}, headers=auth(user_token))
    assert r.status_code == 400
