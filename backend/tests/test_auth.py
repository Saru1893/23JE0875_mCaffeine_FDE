"""Authentication tests."""


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_login_ok(client, auth):
    r = client.post("/auth/login", json={"username": "creator1", "password": "TestPass123!"})
    assert r.status_code == 200
    assert r.json()["user"]["roles"] == ["CREATOR"]
    assert "access_token" in r.json()


def test_login_by_email(client):
    r = client.post("/auth/login", json={"username": "a1@pep.test", "password": "TestPass123!"})
    assert r.status_code == 200


def test_login_bad_password(client):
    r = client.post("/auth/login", json={"username": "creator1", "password": "wrong"})
    assert r.status_code == 401


def test_login_unknown_user(client):
    r = client.post("/auth/login", json={"username": "nobody", "password": "x"})
    assert r.status_code == 401


def test_missing_token(client):
    r = client.get("/purchase-orders")
    assert r.status_code == 401


def test_invalid_token(client):
    r = client.get("/purchase-orders", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


def test_me(client, auth):
    r = client.get("/auth/me", headers=auth["lead1"])
    assert r.status_code == 200
    assert set(r.json()["roles"]) == {"CREATOR", "APPROVER"}
