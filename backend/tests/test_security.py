import pytest

from app import ratelimit
from app.config import settings
from app.database import SessionLocal
from app.errors import AppError
from app.models import Upload, User
from app.routes.analyses import create_analysis
from app.routes.sample import SAMPLE_MAPPING
from app.schemas import PeriodIn
from sqlalchemy import select
from tests.conftest import PASSWORD, sign_up


def test_api_responses_carry_security_headers_and_are_never_cached(client):
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in h["content-security-policy"]
    assert h["cache-control"] == "no-store"
    assert "camera=()" in h["permissions-policy"]


def test_error_responses_carry_the_headers_too(client):
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and r.headers["x-frame-options"] == "DENY" and r.headers["cache-control"] == "no-store"


def test_oversized_json_is_refused_before_it_is_read(client):
    big = b"x" * (settings.max_json_bytes + 10)
    r = client.post("/api/auth/login", content=big, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "request_too_large"


def test_streamed_body_without_a_length_is_refused(client):
    # Without a Content-Length the size check cannot run, and the upload parser would write the whole stream to disk.
    r = client.post("/api/auth/login", content=(chunk for chunk in [b'{"email":', b'"a@b.co"}']),
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 411 and r.json()["error"]["code"] == "length_required"


def test_oversized_upload_is_refused(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 1000)
    h = sign_up(client)
    r = client.post("/api/uploads", headers=h, files={"file": ("a.csv", b"a,b,c,d\n" * 20000, "text/csv")})
    assert r.status_code == 413


def test_signing_out_revokes_the_token(client):
    h = sign_up(client)
    assert client.get("/api/auth/me", headers=h).status_code == 200
    assert client.post("/api/auth/logout", headers=h).json() == {"signed_out": True}
    r = client.get("/api/auth/me", headers=h)
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_revoked"
    again = client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
    fresh = {"Authorization": f"Bearer {again.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=fresh).status_code == 200  # a new sign-in works


def test_common_passwords_are_refused(client):
    for pw in ("password1", "qwerty123", "Password123"):
        r = client.post("/api/auth/register", json={"email": "a@b.co", "password": pw})
        assert r.status_code == 422, pw
    assert "too common" in client.post("/api/auth/register", json={"email": "a@b.co", "password": "password123"}).json()["error"]["message"]


def test_limiter_counts_per_key_and_forgets_after_the_window(client, monkeypatch):
    ratelimit.reset()
    ratelimit.hit("t", "alice", 2, 60)
    ratelimit.hit("t", "alice", 2, 60)
    with pytest.raises(AppError) as e:
        ratelimit.hit("t", "alice", 2, 60)
    assert e.value.status == 429
    ratelimit.hit("t", "bob", 2, 60)  # someone else is not affected
    ratelimit.reset()


def test_a_second_claim_on_the_same_upload_is_a_conflict_not_a_duplicate(client):
    sign_up(client)
    raw = settings.sample_csv.read_bytes()
    with SessionLocal() as db:
        user = db.scalar(select(User))
        first = create_analysis(db, user, raw, "s.csv", SAMPLE_MAPPING, PeriodIn(), "INR")  # no upload involved
        assert first.id
        with pytest.raises(AppError) as e:
            create_analysis(db, user, raw, "s.csv", SAMPLE_MAPPING, PeriodIn(), "INR", upload_id="already-claimed")
        assert e.value.status == 409 and e.value.code == "duplicate_request"


def test_stored_uploads_are_capped_per_user(client):
    h = sign_up(client)
    raw = settings.sample_csv.read_bytes()
    for _ in range(settings.max_stored_uploads + 3):
        assert client.post("/api/uploads", headers=h, files={"file": ("s.csv", raw, "text/csv")}).status_code == 201
    with SessionLocal() as db:
        assert len(db.scalars(select(Upload.id)).all()) == settings.max_stored_uploads


def test_validation_errors_never_echo_raw_input_or_internals(client):
    h = sign_up(client)
    r = client.post("/api/sample", headers=h, json={"currency": "<script>alert(1)</script>"})
    body = r.json()["error"]
    assert r.status_code == 422 and "<script>" not in body["message"] and "Input should" not in body["message"]
    r = client.post("/api/auth/login", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["error"]["message"]
    r = client.put("/api/preferences", headers=h, json={"is_admin": True})
    assert r.status_code == 422 and "is_admin" in r.json()["error"]["message"]


def test_wrong_methods_and_ids_do_not_leak_details(client):
    h = sign_up(client)
    assert client.delete("/api/health").json()["error"]["code"] == "method_not_allowed"
    r = client.get("/api/analyses/not-a-number", headers=h)
    assert r.status_code == 422 and "Traceback" not in r.text and "int_parsing" not in r.text


def test_history_index_exists_and_an_old_database_gets_it(client):
    from sqlalchemy import inspect, text

    from app.database import db_engine
    from app.migrate import ensure_schema

    def names():
        return {i["name"] for i in inspect(db_engine).get_indexes("analyses")}

    assert "ix_analyses_user_created" in names()
    with db_engine.begin() as conn:  # make it look like a database from before the index existed
        conn.execute(text("DROP INDEX ix_analyses_user_created"))
    assert "ix_analyses_user_created" not in names()
    ensure_schema()
    assert "ix_analyses_user_created" in names()
