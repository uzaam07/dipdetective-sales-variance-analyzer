import csv
import io

from app.config import settings
from app.engine import analyze, clean, detect_columns, parse_csv
from app.exporting import to_csv, to_pdf
from tests.conftest import sign_up

EVIL = '<img src=x onerror="alert(1)"><script>alert(2)</script>'


def evil_file():
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["Date", "Product", "Region", "Quantity", "Revenue"])
    for day, rev in (("2026-09-10", 1000), ("2026-10-10", 700)):
        w.writerow([day, EVIL, "North\u202e", 10, rev])
        w.writerow([day, '=HYPERLINK("http://evil")', "North", 5, 500])
    return out.getvalue().encode()


def test_hostile_text_stays_text_everywhere():
    df, _ = parse_csv(evil_file())
    tidy, _, _ = clean(df, detect_columns(df))
    assert "\u202e" not in "".join(tidy["region"])  # the invisible text-direction trick is removed
    result = analyze(tidy, "month")
    names = [r["name"] for r in result["tables"]["product"]]
    assert EVIL in names  # kept as plain text. The page shows text as text, never as markup
    text = to_csv("=evil.csv", result).decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert ["DipDetective analysis", "'=evil.csv"] == rows[0]
    assert any(r[1] == "'=HYPERLINK(\"http://evil\")" for r in rows if len(r) > 1)  # spreadsheet formula defused
    assert to_pdf(EVIL, result).startswith(b"%PDF")  # markup in names cannot break or inject into the PDF


def test_control_characters_and_long_names_are_cleaned():
    raw = "Date,Product,Quantity,Revenue\n2026-01-05,\"Ri\x07ce\x08\",1,10\n2026-01-06,\"" + "x" * 500 + "\",1,10\n"
    df, _ = parse_csv(raw.encode())
    tidy, _, _ = clean(df, detect_columns(df))
    assert "Rice" in set(tidy["product"]) and max(len(p) for p in tidy["product"]) <= 120


def test_upload_names_and_mapping_are_checked(client):
    h = sign_up(client)
    raw = settings.sample_csv.read_bytes()
    r = client.post("/api/uploads", headers=h, files={"file": ("../../etc/<b>x</b>.csv", raw, "text/csv")})
    assert r.status_code == 201 and "/" not in r.json()["filename"] and "<" not in r.json()["filename"]
    good = {"date": "Date", "product": "Product", "quantity": "Quantity", "revenue": "Revenue"}
    uid = r.json()["upload_id"]
    for bad in ({"date": "Da\x00te"}, {"date": "x" * 201}, {"revenue": ""}):
        r2 = client.post("/api/analyses", headers=h, json={"upload_id": uid, "mapping": {**good, **bad}})
        assert r2.status_code == 422, bad
    for bad_id in ("../../etc/passwd", "x" * 33, "A" * 32, "1; DROP TABLE users"):
        r3 = client.post("/api/analyses", headers=h, json={"upload_id": bad_id, "mapping": good})
        assert r3.status_code == 422 and "DROP" not in r3.text and "passwd" not in r3.text


def test_emails_with_control_characters_are_refused(client):
    for email in ("a\x00@b.co", "a b@c.co", "a@b.co\u202e"):
        r = client.post("/api/auth/register", json={"email": email, "password": "Silver-Lemon-77"})
        assert r.status_code == 422, repr(email)
    long_password = client.post("/api/auth/login", json={"email": "a@b.co", "password": "x" * 5000})
    assert long_password.status_code == 422


def test_sql_injection_attempts_are_just_text(client):
    for email in ("' OR '1'='1@x.co", "admin'--@x.co"):
        r = client.post("/api/auth/login", json={"email": email, "password": "Silver-Lemon-77"})
        assert r.status_code in (401, 422)
    h = sign_up(client)
    assert client.get("/api/analyses/1%20OR%201=1", headers=h).status_code == 422
