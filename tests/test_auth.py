from .conftest import auth


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_register_then_login(client):
    r = client.post("/api/auth/register", json={"username": "bob", "password": "pw1234"})
    assert r.status_code == 201
    assert "access_token" in r.get_json()

    r = client.post("/api/auth/login", json={"username": "bob", "password": "pw1234"})
    assert r.status_code == 200
    assert "access_token" in r.get_json()


def test_register_rejects_duplicate(client):
    client.post("/api/auth/register", json={"username": "dup", "password": "pw1234"})
    r = client.post("/api/auth/register", json={"username": "dup", "password": "pw1234"})
    assert r.status_code == 409


def test_login_wrong_password(client):
    client.post("/api/auth/register", json={"username": "carol", "password": "pw1234"})
    r = client.post("/api/auth/login", json={"username": "carol", "password": "nope"})
    assert r.status_code == 401


def test_me_requires_jwt(client):
    r = client.get("/api/me")
    assert r.status_code == 401


def test_me_returns_user(client, user_token):
    r = client.get("/api/me", headers=auth(user_token))
    assert r.status_code == 200
    body = r.get_json()
    assert body["username"] == "alice"
    assert body["is_admin"] is False


def test_admin_only_blocks_normal_user(client, user_token):
    r = client.post("/api/categories", json={"name": "x"}, headers=auth(user_token))
    assert r.status_code == 403


def test_admin_can_create_category(client, admin_token):
    r = client.post("/api/categories", json={"name": "electronics"}, headers=auth(admin_token))
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["name"] == "electronics"
