"""Runs the bundled sample through the engine and the exporters, without the web layer."""

import io

from app.config import BASE_DIR
from app.engine import analyze, clean, detect_columns, parse_csv
from app.exporting import safe_cell, to_csv, to_pdf


def sample_result():
    df, _ = parse_csv((BASE_DIR / "sample_data" / "sales_sample.csv").read_bytes())
    tidy, _, _ = clean(df, detect_columns(df))
    return analyze(tidy, "month")


def test_sample_tells_the_intended_story():
    r = sample_result()
    assert r["direction"] == "decrease" and r["totals"]["total_change"] == -60658
    assert [d["name"] for d in r["drivers"]] == ["Rice", "Cooking Oil", "Tea"]
    assert r["drivers"][0]["top_region"]["name"] == "Coimbatore"
    assert r["drivers"][0]["dominant"] == "volume" and r["drivers"][1]["dominant"] == "price"
    assert r["concentration"]["label"] == "concentrated"
    assert r["region_note"]["name"] == "Coimbatore"


def test_sample_copies_match():
    top = BASE_DIR.parent / "sample_data" / "sales_sample.csv"
    assert top.read_bytes() == (BASE_DIR / "sample_data" / "sales_sample.csv").read_bytes()


def test_waterfall_adds_up():
    wf = sample_result()["waterfall"]
    start, end = wf[0]["value"], wf[-1]["value"]
    assert round(start + sum(s["value"] for s in wf[1:-1]), 2) == round(end, 2)


def test_formula_injection_is_blocked_in_csv():
    assert safe_cell("=SUM(A1)") == "'=SUM(A1)"
    assert safe_cell("-5kg") == "'-5kg" and safe_cell("@home") == "'@home" and safe_cell("+1") == "'+1"
    assert safe_cell("Rice") == "Rice" and safe_cell(-500.0) == -500.0
    r = sample_result()
    r["tables"]["product"][0]["name"] = "=HYPERLINK(\"http://x\")"
    text = to_csv("-evil.csv", r).decode("utf-8-sig")
    assert "'-evil.csv" in text and "'=HYPERLINK" in text


def test_csv_has_narrative_and_driver_table():
    import csv

    rows = list(csv.reader(io.StringIO(to_csv("sales.csv", sample_result()).decode("utf-8-sig"))))
    assert rows[0] == ["DipDetective analysis", "sales.csv"]
    assert any(r and r[0] == "Narrative" and r[1].startswith("Revenue fell by") for r in rows)
    header = next(i for i, r in enumerate(rows) if r and r[0] == "Rank")
    assert rows[header + 1][1] == "Rice" and float(rows[header + 1][4]) == -36580.0


def test_pdf_is_a_real_pdf():
    pdf = to_pdf("sales.csv & more <b>", sample_result())
    assert pdf.startswith(b"%PDF") and pdf.rstrip().endswith(b"%%EOF")
