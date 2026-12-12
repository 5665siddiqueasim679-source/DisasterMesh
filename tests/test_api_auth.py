import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DISASTERMESH_DEMO", "1")
    import importlib, server.api as api
    monkeypatch.setattr(api, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(api, "DEMO", True)
    monkeypatch.setattr(api, "_coordinator", None)
    return TestClient(api.app)


def signup(c, email="a@b.com", name="Ali Khan", pw="secret123"):
    return c.post("/api/auth/signup", json={"name": name, "email": email, "password": pw})


def auth(r):
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_protected_routes_need_login(client):
    assert client.get("/api/incidents").status_code == 401
    assert client.post("/api/incidents", json={"description": "x"}).status_code == 401
    assert client.get("/api/incidents", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_signup_validation_and_duplicates(client):
    assert client.post("/api/auth/signup", json={"name": "Al", "email": "bad", "password": "secret123"}).status_code == 422
    assert signup(client, pw="short1").status_code == 422
    assert signup(client, pw="onlyletters").status_code == 422
    r = signup(client)
    assert r.status_code == 201 and r.json()["user"]["role"] == "admin"
    assert signup(client, email="A@B.com").status_code == 409  # case-insensitive
    assert signup(client, email="c@d.com").json()["user"]["role"] == "operator"


def test_login_me_logout(client):
    signup(client)
    assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "wrong1234"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "no@one.com", "password": "secret123"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "A@b.com", "password": "secret123"})
    assert r.status_code == 200
    h = auth(r)
    assert client.get("/api/auth/me", headers=h).json()["user"]["email"] == "a@b.com"
    client.post("/api/auth/logout", headers=h)
    assert client.get("/api/auth/me", headers=h).status_code == 401


def test_incident_flow_with_approval_uses_account_name(client):
    h = auth(signup(client))
    r = client.post("/api/incidents", headers=h, json={"description": "Flooding near canal", "location": "Sahiwal",
        "latitude": 30.66, "longitude": 73.11, "affected_population": 150, "available_resources": {"water": 100}})
    assert r.status_code == 200, r.text
    inc = r.json()["report"]
    pending = [a for a in inc["actions"] if a["status"] == "pending_approval"]
    assert pending and inc["detection"]["category"] == "flood"
    ok = client.post(f"/api/actions/{pending[0]['action_id']}/approve", headers=h)
    assert ok.json()["status"] == "approved" and ok.json()["reviewed_by"] == "Ali Khan"
    assert client.post(f"/api/actions/{pending[0]['action_id']}/reject", headers=h).status_code == 409
    assert client.post(f"/api/actions/{pending[0]['action_id']}/approve").status_code == 401
    listed = client.get("/api/incidents", headers=h).json()
    assert len(listed) == 1 and listed[0]["created_by"] == "Ali Khan"


def test_invite_code_required_when_set(client, monkeypatch):
    monkeypatch.setenv("DISASTERMESH_INVITE_CODE", "letmein")
    assert client.get("/api/health").json()["invite_required"] is True
    body = {"name": "Ali Khan", "email": "a@b.com", "password": "secret123"}
    assert client.post("/api/auth/signup", json=body).status_code == 403
    assert client.post("/api/auth/signup", json={**body, "invite_code": "wrong"}).status_code == 403
    assert client.post("/api/auth/signup", json={**body, "invite_code": "letmein"}).status_code == 201


def test_login_throttle(client):
    signup(client)
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "bad12345"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@b.com", "password": "secret123"}).status_code == 429
