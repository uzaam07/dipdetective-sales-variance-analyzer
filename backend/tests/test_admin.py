import re

from fastapi.routing import APIRoute
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import AuditLog, User
from tests.conftest import PASSWORD, make_admin, sign_in, sign_up

ADMIN_PATHS = ["/api/admin/overview", "/api/admin/users", "/api/admin/audit"]


def test_admin_routes_refuse_the_signed_out_and_ordinary_users(client):
    h = sign_up(client)
    for path in ADMIN_PATHS:
        assert client.get(path).status_code == 401
        r = client.get(path, headers=h)
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    assert client.post("/api/admin/users/1/deactivate", headers=h).status_code == 403
    assert client.post("/api/admin/users/1/activate", headers=h).status_code == 403


def test_no_web_route_can_create_an_admin(client):
    r = client.post("/api/auth/register", json={"email": "root@example.com", "password": PASSWORD, "is_admin": True})
    assert r.status_code == 201 and r.json()["user"]["is_admin"] is False
    with SessionLocal() as db:
        assert db.scalar(select(User)).is_admin is False
    assert client.put("/api/preferences", headers=sign_in(client, "root@example.com"), json={"is_admin": True}).status_code == 422


def test_admin_sees_the_numbers_but_never_password_hashes(client):
    sign_up(client, "boss@example.com")
    sign_up(client, "worker@example.com")
    make_admin("boss@example.com")
    h = sign_in(client, "boss@example.com")
    assert client.get("/api/auth/me", headers=h).json()["is_admin"] is True
    assert client.get("/api/admin/overview", headers=h).json()["users"] == 2
    users = client.get("/api/admin/users", headers=h)
    assert {u["email"] for u in users.json()["items"]} == {"boss@example.com", "worker@example.com"}
    assert "password" not in users.text and "$2" not in users.text
    assert client.get("/api/admin/audit", headers=h).json()["items"]


def test_deactivating_a_user_signs_them_out_and_blocks_sign_in(client):
    sign_up(client, "boss@example.com")
    worker = sign_up(client, "worker@example.com")
    make_admin("boss@example.com")
    boss = sign_in(client, "boss@example.com")
    with SessionLocal() as db:
        worker_id = db.scalar(select(User.id).where(User.email == "worker@example.com"))
    assert client.post(f"/api/admin/users/{worker_id}/deactivate", headers=boss).status_code == 200
    assert client.get("/api/auth/me", headers=worker).status_code == 401
    assert client.post("/api/auth/login", json={"email": "worker@example.com", "password": PASSWORD}).status_code == 401
    assert client.post(f"/api/admin/users/{worker_id}/activate", headers=boss).status_code == 200
    assert client.post("/api/auth/login", json={"email": "worker@example.com", "password": PASSWORD}).status_code == 200
    with SessionLocal() as db:
        assert {"admin_deactivate", "admin_activate"} <= set(db.scalars(select(AuditLog.action)))


def test_admins_cannot_lock_themselves_or_each_other_out(client):
    sign_up(client, "boss@example.com")
    sign_up(client, "second@example.com")
    make_admin("boss@example.com")
    make_admin("second@example.com")
    boss = sign_in(client, "boss@example.com")
    with SessionLocal() as db:
        ids = dict(db.execute(select(User.email, User.id)).all())
    assert client.post(f"/api/admin/users/{ids['boss@example.com']}/deactivate", headers=boss).status_code == 409
    assert client.post(f"/api/admin/users/{ids['second@example.com']}/deactivate", headers=boss).status_code == 409
    assert client.post("/api/admin/users/9999/deactivate", headers=boss).status_code == 404


def test_every_api_route_demands_sign_in_except_the_public_ones(client):
    public = {("POST", "/api/auth/register"), ("POST", "/api/auth/login"), ("GET", "/api/health")}
    checked = 0
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in public:
                continue
            r = client.request(method, re.sub(r"\{[^}]+\}", "1", route.path))
            assert r.status_code == 401, (method, route.path, r.status_code)
            checked += 1
    assert checked >= 18


def test_the_demo_account_is_never_an_admin(client):
    from app.main import seed_demo_user

    seed_demo_user()
    with SessionLocal() as db:
        assert db.scalar(select(User.is_admin).where(User.email == "demo@dipdetective.app")) is False
