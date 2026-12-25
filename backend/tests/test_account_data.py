import json

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Analysis, AuditLog, Preference, Upload, User
from tests.conftest import PASSWORD, make_admin, sign_in, sign_up


def code(r):
    return r.json()["error"]["code"]


def count(model, **where):
    with SessionLocal() as db:
        q = select(func.count()).select_from(model)
        for key, value in where.items():
            q = q.where(getattr(model, key) == value)
        return db.scalar(q)


def user_id(email):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def start(client, email):
    h = sign_up(client, email)
    assert client.post("/api/sample", headers=h, json={}).status_code == 201
    assert client.put("/api/preferences", headers=h, json={"theme": "dark"}).status_code == 200
    return h


def test_export_holds_this_persons_data_and_nothing_else(client):
    mine = start(client, "owner@example.com")
    start(client, "other@example.com")
    r = client.get("/api/auth/export", headers=mine)
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    data = r.json()
    assert data["account"]["email"] == "owner@example.com"
    assert data["settings"]["theme"] == "dark"
    assert len(data["analyses"]) == 1 and data["analyses"][0]["result"]["totals"]
    assert {row["action"] for row in data["sign_in_record"]} >= {"register"}
    text = r.text
    assert "other@example.com" not in text and "password" not in text.lower() and "token" not in text.lower()


def test_export_needs_a_signed_in_person(client):
    assert client.get("/api/auth/export").status_code == 401


def test_deleting_an_account_needs_the_right_password(client):
    h = start(client, "owner@example.com")
    wrong = client.post("/api/auth/delete-account", headers=h, json={"password": "Not-The-Password-1"})
    assert wrong.status_code == 400 and code(wrong) == "wrong_password"
    assert client.get("/api/auth/me", headers=h).status_code == 200  # still there
    assert client.post("/api/auth/delete-account", json={"password": PASSWORD}).status_code == 401  # and signed out callers cannot ask


def test_deleting_an_account_removes_everything_and_only_that(client):
    h = start(client, "owner@example.com")
    other = start(client, "other@example.com")
    uid, other_id = user_id("owner@example.com"), user_id("other@example.com")
    with SessionLocal() as db:  # a file waiting to be analysed
        db.add(Upload(user_id=uid, filename="waiting.csv", data=b"a,b\n1,2\n"))
        db.commit()

    r = client.post("/api/auth/delete-account", headers=h, json={"password": PASSWORD})
    assert r.status_code == 200 and r.json() == {"deleted": True}

    assert count(User, email="owner@example.com") == 0
    assert count(Analysis, user_id=uid) == 0 and count(Upload, user_id=uid) == 0 and count(Preference, user_id=uid) == 0
    assert count(Analysis, user_id=other_id) == 1 and count(Preference, user_id=other_id) == 1  # nobody else is touched

    with SessionLocal() as db:  # the sign-in record stays, but no longer says whose it was. Looked at first: later requests add rows.
        assert not db.scalars(select(AuditLog).where(AuditLog.target == "owner@example.com")).all()
        assert not db.scalars(select(AuditLog).where(AuditLog.actor_id == uid)).all()
        assert "account_deleted" in set(db.scalars(select(AuditLog.action)))

    assert client.get("/api/auth/me", headers=h).status_code == 401  # the old token is dead
    assert client.get("/api/auth/me", headers=other).status_code == 200
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 401

    assert client.post("/api/auth/register", json={"email": "owner@example.com", "password": PASSWORD}).status_code == 201  # the email is free again


def test_an_admin_account_is_not_deleted_from_the_website(client):
    h = sign_up(client, "boss@example.com")
    make_admin("boss@example.com")
    r = client.post("/api/auth/delete-account", headers=h, json={"password": PASSWORD})
    assert r.status_code == 409 and code(r) == "not_allowed"
    assert count(User, email="boss@example.com") == 1


def test_guessing_the_password_on_the_delete_form_is_limited(client):
    h = sign_up(client)
    for _ in range(5):
        assert client.post("/api/auth/delete-account", headers=h, json={"password": "Wrong-Guess-1"}).status_code == 400
    blocked = client.post("/api/auth/delete-account", headers=h, json={"password": PASSWORD})
    assert blocked.status_code == 429  # even the right password waits
    assert json.loads(client.get("/api/auth/me", headers=h).text)["email"] == "owner@example.com"
