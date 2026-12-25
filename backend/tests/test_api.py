from app.config import settings
from tests.conftest import sign_up

SAMPLE = settings.sample_csv.read_bytes()
MAPPING = {"date": "Date", "product": "Product", "region": "Region", "quantity": "Quantity", "revenue": "Revenue"}


def upload(client, headers, data=SAMPLE, name="sales.csv"):
    return client.post("/api/uploads", headers=headers, files={"file": (name, data, "text/csv")})


def code(response):
    return response.json()["error"]["code"]


def test_sample_button_creates_a_readable_analysis(client):
    h = sign_up(client)
    r = client.post("/api/sample", headers=h, json={})
    assert r.status_code == 201
    a = r.json()
    assert a["direction"] == "decrease" and a["totals"]["total_change"] == -60658
    assert [d["name"] for d in a["drivers"]] == ["Rice", "Cooking Oil", "Tea"]
    assert a["narrative"].startswith("Revenue fell by \u20b960,658")
    assert client.get(f"/api/analyses/{a['id']}", headers=h).json()["narrative"] == a["narrative"]


def test_sample_works_without_a_body(client):
    assert client.post("/api/sample", headers=sign_up(client)).status_code == 201


def test_upload_confirm_columns_then_analyse(client):
    h = sign_up(client)
    u = upload(client, h)
    assert u.status_code == 201
    body = u.json()
    assert body["row_count"] == 1656 and body["detected"]["revenue"] == "Revenue" and len(body["preview"]) == 5
    r = client.post("/api/analyses", headers=h, json={"upload_id": body["upload_id"], "mapping": MAPPING, "currency": "USD"})
    assert r.status_code == 201 and r.json()["currency"] == "USD" and "$60,658" in r.json()["narrative"]
    again = client.post("/api/analyses", headers=h, json={"upload_id": body["upload_id"], "mapping": MAPPING})
    assert again.status_code == 404 and code(again) == "upload_not_found"  # the original was deleted


def test_failed_analysis_keeps_the_upload_so_the_user_can_fix_it(client):
    h = sign_up(client)
    uid = upload(client, h).json()["upload_id"]
    custom = {"preset": "custom", "current_start": "2030-01-01", "current_end": "2030-01-31",
              "previous_start": "2029-12-01", "previous_end": "2029-12-31"}
    r = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": MAPPING, "period": custom})
    assert r.status_code == 422 and code(r) == "no_data"
    ok = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": MAPPING})
    assert ok.status_code == 201


def test_bad_uploads_get_friendly_errors(client, monkeypatch):
    h = sign_up(client)
    assert code(upload(client, h, name="sales.txt")) == "wrong_file_type"
    assert upload(client, h, data=b"").json()["error"]["code"] == "empty_file"
    assert code(upload(client, h, data=b"\x00\x01\x02\x03")) == "not_csv"
    assert code(upload(client, h, data=b"Date,Item\n")) == "no_rows"
    missing = client.post("/api/uploads", headers=h)
    assert missing.status_code == 422 and "Choose a CSV file" in missing.json()["error"]["message"]
    monkeypatch.setattr(settings, "max_upload_bytes", 100)
    big = upload(client, h)
    assert big.status_code == 413 and code(big) == "file_too_large"


def test_bad_mapping_and_garbage_data_do_not_crash(client):
    h = sign_up(client)
    uid = upload(client, h).json()["upload_id"]
    r = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": {**MAPPING, "revenue": "Nope"}})
    assert r.status_code == 422 and code(r) == "unknown_column"
    r = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": {**MAPPING, "revenue": "Date"}})
    assert r.status_code == 422 and code(r) == "duplicate_mapping"
    junk = b"Date,Product,Quantity,Revenue\nxx,yy,zz,ww\nqq,rr,ss,tt\n"
    uid = upload(client, h, data=junk).json()["upload_id"]
    mapping = {"date": "Date", "product": "Product", "quantity": "Quantity", "revenue": "Revenue"}
    r = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": mapping})
    assert r.status_code == 422 and code(r) == "no_valid_rows"


def test_history_list_reopen_delete(client):
    h = sign_up(client)
    first = client.post("/api/sample", headers=h, json={}).json()["id"]
    second = client.post("/api/sample", headers=h, json={"currency": "EUR"}).json()["id"]
    items = client.get("/api/analyses", headers=h).json()["items"]
    assert [i["id"] for i in items] == [second, first]
    assert client.delete(f"/api/analyses/{first}", headers=h).json() == {"deleted": True}
    assert client.get(f"/api/analyses/{first}", headers=h).status_code == 404
    assert [i["id"] for i in client.get("/api/analyses", headers=h).json()["items"]] == [second]


def test_users_cannot_see_each_others_data(client):
    alice, bob = sign_up(client, "alice@example.com"), sign_up(client, "bob@example.com")
    aid = client.post("/api/sample", headers=alice, json={}).json()["id"]
    uid = upload(client, alice).json()["upload_id"]
    assert client.get(f"/api/analyses/{aid}", headers=bob).status_code == 404
    assert client.delete(f"/api/analyses/{aid}", headers=bob).status_code == 404
    assert client.get(f"/api/analyses/{aid}/export", headers=bob).status_code == 404
    assert client.get("/api/analyses", headers=bob).json()["items"] == []
    stolen = client.post("/api/analyses", headers=bob, json={"upload_id": uid, "mapping": MAPPING})
    assert stolen.status_code == 404
    assert client.get(f"/api/analyses/{aid}", headers=alice).status_code == 200


def test_export_csv_and_pdf(client):
    h = sign_up(client)
    aid = client.post("/api/sample", headers=h, json={}).json()["id"]
    csv_r = client.get(f"/api/analyses/{aid}/export?format=csv", headers=h)
    assert csv_r.status_code == 200 and csv_r.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv_r.headers["content-disposition"] and "Revenue fell by" in csv_r.content.decode("utf-8-sig")
    pdf_r = client.get(f"/api/analyses/{aid}/export?format=pdf", headers=h)
    assert pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF")
    assert client.get(f"/api/analyses/{aid}/export?format=xls", headers=h).status_code == 422


def test_saved_analysis_can_be_revalidated_with_an_etag(client):
    h = sign_up(client)
    aid = client.post("/api/sample", headers=h, json={}).json()["id"]
    r = client.get(f"/api/analyses/{aid}", headers=h)
    etag = r.headers["etag"]
    assert r.headers["cache-control"].startswith("private") and "must-revalidate" in r.headers["cache-control"]
    same = client.get(f"/api/analyses/{aid}", headers={**h, "If-None-Match": etag})
    assert same.status_code == 304 and same.content == b""
    other = client.get(f"/api/analyses/{aid}", headers={**h, "If-None-Match": '"nope"'})
    assert other.status_code == 200


def test_preferences_default_save_partially_and_survive_sign_out(client):
    from tests.conftest import PASSWORD

    h = sign_up(client)
    assert client.get("/api/preferences", headers=h).json() == {"theme": "system", "currency": "INR", "period": "month"}
    r = client.put("/api/preferences", headers=h, json={"theme": "dark", "currency": "USD"})
    assert r.json() == {"theme": "dark", "currency": "USD", "period": "month"}
    assert client.put("/api/preferences", headers=h, json={"period": "week"}).json()["theme"] == "dark"  # partial update
    client.post("/api/auth/logout", headers=h)
    again = client.post("/api/auth/login", json={"email": "owner@example.com", "password": PASSWORD}).json()
    h2 = {"Authorization": f"Bearer {again['access_token']}"}
    assert client.get("/api/preferences", headers=h2).json() == {"theme": "dark", "currency": "USD", "period": "week"}
    bad = client.put("/api/preferences", headers=h2, json={"theme": "neon"})
    assert bad.status_code == 422 and "allowed options" in bad.json()["error"]["message"]
    other = sign_up(client, "other@example.com")
    assert client.get("/api/preferences", headers=other).json()["theme"] == "system"  # not shared between users
    assert client.get("/api/preferences").status_code == 401
