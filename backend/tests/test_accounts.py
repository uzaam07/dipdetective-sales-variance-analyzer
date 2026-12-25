from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from app.auth.hashing import hash_password, needs_rehash
from app.config import settings
from app.database import SessionLocal
from app.models import AuditLog, User, utcnow
from tests.conftest import PASSWORD, sign_in, sign_up


def code(r):
    return r.json()["error"]["code"]


def test_account_locks_after_repeated_wrong_passwords_then_recovers(client):
    sign_up(client)
    for _ in range(settings.login_max_failures):
        assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Wrong-Pass-1"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    assert blocked.status_code == 429 and code(blocked) == "account_locked"  # even the right password waits
    with SessionLocal() as db:
        user = db.scalar(select(User))
        user.locked_until = utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(User)).failed_logins == 0
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"register", "login_failed", "lockout", "login_blocked", "login_ok"} <= actions


def test_changing_password_ends_every_older_sign_in(client):
    old = sign_up(client)
    other_device = sign_in(client, "owner@example.com")
    r = client.post("/api/auth/password", headers=old, json={"current_password": PASSWORD, "new_password": "Silver-Lemon-77"})
    assert r.status_code == 200
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200  # this device stays signed in
    for stale in (old, other_device):
        gone = client.get("/api/auth/me", headers=stale)
        assert gone.status_code == 401 and code(gone) == "token_revoked"
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Silver-Lemon-77"}).status_code == 200


def test_password_change_needs_the_current_password_and_a_good_new_one(client):
    h = sign_up(client)
    wrong = client.post("/api/auth/password", headers=h, json={"current_password": "Nope-Nope-12", "new_password": "Silver-Lemon-77"})
    assert wrong.status_code == 400 and code(wrong) == "wrong_password"
    weak = client.post("/api/auth/password", headers=h, json={"current_password": PASSWORD, "new_password": "short1"})
    assert weak.status_code == 422
    same = client.post("/api/auth/password", headers=h, json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 422
    assert client.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "Silver-Lemon-77"}).status_code == 401


def test_sign_out_everywhere(client):
    a = sign_up(client)
    b = sign_in(client, "owner@example.com")
    assert client.post("/api/auth/logout-all", headers=a).status_code == 200
    assert client.get("/api/auth/me", headers=a).status_code == 401
    assert client.get("/api/auth/me", headers=b).status_code == 401
    assert client.get("/api/auth/me", headers=sign_in(client, "owner@example.com")).status_code == 200


def test_old_weak_hashes_are_upgraded_at_login(client, monkeypatch):
    sign_up(client)
    monkeypatch.setattr(settings, "bcrypt_rounds", 4)
    weak = hash_password(PASSWORD)
    monkeypatch.setattr(settings, "bcrypt_rounds", 6)
    assert needs_rehash(weak) and not needs_rehash(hash_password(PASSWORD))
    with SessionLocal() as db:
        db.scalar(select(User)).password_hash = weak
        db.commit()
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 200
    with SessionLocal() as db:
        assert not needs_rehash(db.scalar(select(User)).password_hash)


def test_tokens_cannot_be_forged_or_downgraded(client):
    sign_up(client)
    now = datetime.now(timezone.utc)
    claims = {"iss": "dipdetective", "sub": "1", "jti": "z", "ver": 0, "iat": now, "exp": now + timedelta(hours=1)}
    forged = jwt.encode(claims, "some-other-secret-key-that-is-long-enough", algorithm="HS256")
    none_alg = jwt.encode(claims, None, algorithm="none")
    wrong_issuer = jwt.encode({**claims, "iss": "someone-else"}, settings.secret_key, algorithm="HS256")
    no_version = jwt.encode({k: v for k, v in claims.items() if k != "ver"}, settings.secret_key, algorithm="HS256")
    for bad in (forged, none_alg, wrong_issuer, no_version, "a.b.c", "x" * 5000):
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad}"})
        assert r.status_code == 401 and code(r) == "token_invalid", bad[:20]


def test_old_signing_keys_work_only_while_listed(client, monkeypatch):
    now = datetime.now(timezone.utc)
    sign_up(client)
    old_key = "an-older-signing-key-that-is-long-enough-1"
    token = jwt.encode({"iss": "dipdetective", "sub": "1", "jti": "k", "ver": 0, "iat": now, "exp": now + timedelta(hours=1)}, old_key, algorithm="HS256")
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=h).status_code == 401
    monkeypatch.setattr(settings, "secret_key_previous", [old_key])
    assert client.get("/api/auth/me", headers=h).status_code == 200
