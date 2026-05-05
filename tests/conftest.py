import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.config import Config
from app.extensions import db


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "test-jwt-secret-key-long-enough-for-hs256"
    SECRET_KEY = "test-secret-key-long-enough-for-hs256"


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _register(client, username="alice", password="secret"):
    return client.post("/api/auth/register", json={"username": username, "password": password})


@pytest.fixture()
def user_token(client):
    r = _register(client)
    assert r.status_code == 201, r.get_json()
    return r.get_json()["access_token"]


@pytest.fixture()
def admin_token(client, app):
    r = _register(client, "admin", "secretpw")
    token = r.get_json()["access_token"]
    with app.app_context():
        from app.models.user import User
        u = User.query.filter_by(username="admin").first()
        u.is_admin = True
        db.session.commit()
    return token


def auth(token):
    return {"Authorization": f"Bearer {token}"}
