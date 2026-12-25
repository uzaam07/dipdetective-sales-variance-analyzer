from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import User
from tests.conftest import sign_up


def error_of(response):
    body = response.json()
    assert list(body) == ["error"] and set(body["error"]) == {"code", "message"}
    return body["error"]


def test_register_then_me(client):
    r = client.post("/api/auth/register", json={"email": " Owner@Example.com ", "password": "Coral-Mango-42"})
    assert r.status_code == 201
    data = r.json()
    assert data["user"]["email"] == "owner@example.com" and data["token_type"] == "bearer"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "owner@example.com"


def test_password_is_hashed_never_stored_plain(client):
    sign_up(client)
    with SessionLocal() as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$2") and "Coral-Mango-42" not in user.password_hash


def test_register_rejects_bad_input_with_plain_messages(client):
    weak = client.post("/api/auth/register", json={"email": "a@b.co", "password": "short1"})
    assert weak.status_code == 422 and "at least 8 characters" in error_of(weak)["message"]
    no_digit = client.post("/api/auth/register", json={"email": "a@b.co", "password": "onlyletters"})
    assert no_digit.status_code == 422
    bad_email = client.post("/api/auth/register", json={"email": "nope", "password": "Coral-Mango-42"})
    assert bad_email.status_code == 422 and "valid email" in error_of(bad_email)["message"]
    missing = client.post("/api/auth/register", json={"email": "a@b.co"})
    assert missing.status_code == 422 and "password" in error_of(missing)["message"]


def test_duplicate_email_is_a_conflict(client):
    sign_up(client)
    r = client.post("/api/auth/register", json={"email": "OWNER@example.com", "password": "Coral-Mango-42"})
    assert r.status_code == 409 and error_of(r)["code"] == "email_taken"


def test_login_does_not_reveal_which_field_was_wrong(client):
    sign_up(client)
    good = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Coral-Mango-42"})
    assert good.status_code == 200 and good.json()["access_token"]
    wrong_pw = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Coral-Mango-43"})
    wrong_user = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "Coral-Mango-42"})
    assert wrong_pw.status_code == wrong_user.status_code == 401
    assert error_of(wrong_pw) == error_of(wrong_user)


def test_protected_routes_need_a_valid_token(client):
    none = client.get("/api/analyses")
    assert none.status_code == 401 and error_of(none)["code"] == "not_authenticated"
    junk = client.get("/api/analyses", headers={"Authorization": "Bearer not-a-token"})
    assert junk.status_code == 401 and error_of(junk)["code"] == "token_invalid"
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"iss": "dipdetective", "sub": "1", "jti": "a", "ver": 0, "iat": now - timedelta(hours=2), "exp": now - timedelta(minutes=1)},
        settings.secret_key, algorithm="HS256",
    )
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and error_of(r)["code"] == "token_expired"


def test_login_and_register_are_rate_limited(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_max", 3)
    for _ in range(3):
        assert client.post("/api/auth/login", json={"email": "a@b.co", "password": "x"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": "a@b.co", "password": "x"})
    assert r.status_code == 429 and error_of(r)["code"] == "rate_limited"


def test_unknown_routes_use_the_same_error_shape(client):
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and error_of(r)["code"] == "not_found"
    assert client.get("/api/health").json() == {"status": "ok"}


def test_cors_allows_only_the_configured_frontend(client):
    ok = client.options("/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options("/api/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers
