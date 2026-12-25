"""Engine tests. The numbers in MINI were worked out by hand (see comments)."""

import numpy as np
import pandas as pd
import pytest

from app.engine import EngineError, analyze, clean, decompose, detect_columns, parse_csv, rank
from app.engine.ingest import to_dates, to_number
from app.engine.narrate import money, signed_money, signed_pct
from app.engine.periods import resolve_periods

COLS = ["date", "product", "region", "quantity", "revenue"]
CUSTOM = {
    "current_start": "2026-02-01", "current_end": "2026-02-28",
    "previous_start": "2026-01-01", "previous_end": "2026-01-31",
}


def frame(rows):
    df = pd.DataFrame(rows, columns=COLS)
    df["date"] = pd.to_datetime(df["date"])
    return df


# Hand calculation
#   January: Rice 100 units, Rs 5,000 (Rs 50 each); Oil 50 units, Rs 5,000 (Rs 100 each)
#   February: Rice 80 units, Rs 4,000 (Rs 50 each); Oil 50 units, Rs 4,000 (Rs 80 each)
#   Total 10,000 -> 8,000, change -2,000 (-20.0%). Average January price = 10,000 / 150.
#   Rice: volume = -20 * 66.667 = -1,333.33, price = 0, mix = +333.33 (sum -1,000)
#   Oil:  volume = 0, price = -20 * 50 = -1,000, mix = 0 (sum -1,000)
MINI = frame([
    ("2026-01-05", "Rice", "North", 60, 3000), ("2026-01-05", "Rice", "South", 40, 2000),
    ("2026-01-05", "Oil", "North", 50, 5000),
    ("2026-02-05", "Rice", "North", 30, 1500), ("2026-02-05", "Rice", "South", 50, 2500),
    ("2026-02-05", "Oil", "North", 50, 4000),
])


def by_name(rows):
    return {r["name"]: r for r in rows}


# ------------------------------------------------------------ contribution
def test_totals_and_contribution_shares():
    r = analyze(MINI, "custom", CUSTOM)
    t = r["totals"]
    assert (t["revenue_previous"], t["revenue_current"], t["total_change"]) == (10000, 8000, -2000)
    assert t["pct_change"] == -20.0
    prod = by_name(r["tables"]["product"])
    assert prod["Rice"]["change"] == -1000 and prod["Oil"]["change"] == -1000
    assert prod["Rice"]["share"] == 0.5
    region = by_name(r["tables"]["region"])
    assert region["North"]["change"] == -2500 and region["North"]["share"] == 1.25
    assert region["South"]["change"] == 500 and region["South"]["share"] == -0.25
    for table in ("product", "region", "time"):
        assert sum(x["change"] for x in r["tables"][table]) == -2000


def test_pvm_matches_hand_calculation():
    prev = MINI[MINI["date"] < "2026-02-01"]
    cur = MINI[MINI["date"] >= "2026-02-01"]
    t = decompose.pvm(prev, cur).set_index("name")
    assert t.loc["Rice", "volume"] == pytest.approx(-4000 / 3)
    assert t.loc["Rice", "price"] == pytest.approx(0, abs=1e-9)
    assert t.loc["Rice", "mix"] == pytest.approx(1000 / 3)
    assert t.loc["Oil", "volume"] == pytest.approx(0, abs=1e-9)
    assert t.loc["Oil", "price"] == pytest.approx(-1000)
    assert t.loc["Oil", "mix"] == pytest.approx(0, abs=1e-9)


def test_pvm_effects_always_sum_to_change():
    rng = np.random.default_rng(7)
    rows = []
    for i in range(40):
        for period, day in (("2026-01-10", 0), ("2026-02-10", 1)):
            if rng.random() < 0.2:  # product missing in this period
                continue
            qty = int(rng.integers(1, 100))
            price = float(rng.integers(5, 200))
            rows.append((period, f"P{i}", "North", qty, qty * price))
            if rng.random() < 0.15:  # a refund row
                rows.append((period, f"P{i}", "North", -1, -price))
    df = frame(rows)
    prev = df[df["date"] < "2026-02-01"]
    cur = df[df["date"] >= "2026-02-01"]
    t = decompose.pvm(prev, cur)
    assert len(t) > 20
    gap = (t["volume"] + t["price"] + t["mix"] - t["change"]).abs()
    assert gap.max() < 1e-6
    assert set(t["status"]) >= {"normal"}


# ------------------------------------------------------------ edge cases
def test_new_and_discontinued_products():
    df = frame([
        ("2026-01-05", "Rice", "North", 100, 5000), ("2026-01-06", "Gone", "North", 10, 1000),
        ("2026-02-05", "Rice", "North", 100, 5000), ("2026-02-06", "Fresh", "North", 20, 3000),
    ])
    r = analyze(df, "custom", CUSTOM)
    prod = by_name(r["tables"]["product"])
    assert prod["Fresh"]["status"] == "new" and prod["Fresh"]["volume"] == 3000
    assert prod["Gone"]["status"] == "discontinued" and prod["Gone"]["volume"] == -1000
    assert r["totals"]["total_change"] == 2000
    assert "because it had no sales before" in r["narrative"]
    assert "because it had no sales this period" in r["narrative"]


def test_refunds_lower_the_total_and_effects_still_add_up():
    df = frame([
        ("2026-01-05", "Rice", "North", 100, 5000),
        ("2026-02-05", "Rice", "North", 100, 5000), ("2026-02-06", "Rice", "North", -10, -500),
    ])
    r = analyze(df, "custom", CUSTOM)
    row = r["tables"]["product"][0]
    assert r["totals"]["total_change"] == -500
    assert row["volume"] + row["price"] + row["mix"] == pytest.approx(row["change"], abs=0.02)


def test_total_change_near_zero_says_no_meaningful_change():
    df = frame([
        ("2026-01-05", "A", "North", 100, 5000), ("2026-01-05", "B", "North", 100, 5000),
        ("2026-02-05", "A", "North", 100, 6000), ("2026-02-05", "B", "North", 100, 4010),
    ])
    r = analyze(df, "custom", CUSTOM)
    assert r["direction"] == "flat"
    assert "no meaningful change" in r["narrative"]
    assert r["concentration"]["label"] == "not_applicable"
    assert all(x["share"] is None for x in r["tables"]["product"])
    assert {d["name"] for d in r["drivers"]} == {"A", "B"}
    assert "cancelled each other out" in r["narrative"]


def test_growth_is_explained_by_the_same_engine():
    df = frame([("2026-01-05", "Rice", "North", 100, 5000), ("2026-02-05", "Rice", "North", 120, 6000)])
    r = analyze(df, "custom", CUSTOM)
    assert r["direction"] == "increase"
    assert r["narrative"].startswith("Revenue rose by \u20b91,000 (+20.0%) compared with the earlier period.")
    assert "The rise is" in r["narrative"]


def test_period_with_no_data_gives_a_clear_error():
    df = frame([("2026-02-05", "Rice", "North", 100, 5000)])
    with pytest.raises(EngineError) as e:
        analyze(df, "custom", CUSTOM)
    assert e.value.code == "no_data"
    assert "earlier period" in e.value.message


def test_no_region_column_still_works():
    df = MINI.assign(region="All locations")
    r = analyze(df, "custom", CUSTOM)
    assert r["tables"]["region"] == [] and r["meta"]["has_region"] is False
    assert r["region_note"] is None


def test_every_number_in_json_is_finite():
    import json
    r = analyze(MINI, "custom", CUSTOM)
    json.dumps(r, allow_nan=False)  # raises on NaN or inf


# ------------------------------------------------------------ ranking
def test_concentration_thresholds():
    def label(change):
        return rank.concentration(pd.DataFrame({"change": [change]}), -100.0, False)["label"]
    assert label(-70.0) == "concentrated"
    assert label(-69.9) == "moderate"
    assert label(-40.0) == "moderate"
    assert label(-39.9) == "broad"


def test_negligible_segments_are_skipped():
    t = pd.DataFrame({"name": ["a", "b", "c"], "change": [-90.0, -9.0, -1.0]})
    ranked = rank.rank_table(t)
    drivers = rank.pick_drivers(ranked, -100.0, False)
    assert list(drivers["name"]) == ["a", "b"]  # c is 1% of the change


# ------------------------------------------------------------ periods
def test_period_presets():
    month = resolve_periods(pd.Timestamp("2026-10-31"), "month")
    assert (str(month["current"].start.date()), str(month["previous"].end.date())) == ("2026-10-01", "2026-09-30")
    partial = resolve_periods(pd.Timestamp("2026-10-15"), "month")
    assert str(partial["previous"].start.date()) == "2026-09-01" and str(partial["previous"].end.date()) == "2026-09-15"
    short = resolve_periods(pd.Timestamp("2026-03-31"), "month")
    assert str(short["previous"].end.date()) == "2026-02-28"
    week = resolve_periods(pd.Timestamp("2026-10-14"), "week")  # a Wednesday
    assert str(week["current"].start.date()) == "2026-10-12"
    assert (str(week["previous"].start.date()), str(week["previous"].end.date())) == ("2026-10-05", "2026-10-07")
    year = resolve_periods(pd.Timestamp("2026-10-15"), "year")
    assert (str(year["previous"].start.date()), str(year["previous"].end.date())) == ("2025-10-01", "2025-10-15")


def test_custom_period_checks():
    with pytest.raises(EngineError):
        resolve_periods(pd.Timestamp("2026-10-15"), "custom", {**CUSTOM, "previous_end": "2026-02-10"})  # overlap
    with pytest.raises(EngineError):
        resolve_periods(pd.Timestamp("2026-10-15"), "custom", {**CUSTOM, "current_end": "2026-01-01"})  # end before start
    with pytest.raises(EngineError):
        resolve_periods(pd.Timestamp("2026-10-15"), "custom", {"current_start": "2026-02-01"})  # missing dates
    with pytest.raises(EngineError):
        resolve_periods(pd.Timestamp("2026-10-15"), "fortnight")


# ------------------------------------------------------------ cleaning
def test_numbers_with_currency_symbols_and_separators():
    s = pd.Series(["\u20b91,23,456.50", "Rs. 2,000", "(500)", "$1,000", "abc", "", "\u22125", "1e3", "inf", " 12 "])
    got = to_number(s).tolist()
    assert got[:4] == [123456.5, 2000.0, -500.0, 1000.0]
    assert np.isnan(got[4]) and np.isnan(got[5])
    assert got[6] == -5.0 and got[7] == 1000.0
    assert np.isnan(got[8])
    assert got[9] == 12.0


def test_mixed_date_formats_and_garbage():
    s = pd.Series(["2026-01-05", "05/01/2026", "5 Jan 2026", "2026-01-05 10:30:00", "garbage", "", "12", "0000-00-00", "2026-13-45"])
    got = to_dates(s)
    assert [str(d.date()) for d in got[:4]] == ["2026-01-05"] * 4
    assert got[4:].isna().all()


def test_clean_skips_bad_rows_warns_and_keeps_duplicates():
    raw = pd.DataFrame({
        "Date": ["2026-01-05", "06/01/2026", "7 Jan 2026", "not a date", "", "2026-01-05"],
        "Item": ["Rice", "Rice", "Oil", "Oil", "Tea", "Rice"],
        "Qty": ["10", "5", "2", "1", "1", "10"],
        "Amount": ["\u20b91,23,456.50", "Rs. 2,000", "(500)", "$1,000", "abc", "\u20b91,23,456.50"],
    })
    mapping = detect_columns(raw)
    assert mapping == {"date": "Date", "product": "Item", "region": None, "quantity": "Qty", "revenue": "Amount", "price": None}
    df, warns, stats = clean(raw, mapping)
    assert len(df) == 4 and stats["rows_skipped"] == 2
    assert df["revenue"].tolist() == [123456.5, 2000.0, -500.0, 123456.5]
    assert [str(d.date()) for d in df["date"]] == ["2026-01-05", "2026-01-06", "2026-01-07", "2026-01-05"]
    assert set(df["region"]) == {"All locations"}
    text = " ".join(warns)
    assert "Skipped 2 of 6 rows" in text and "exact copies" in text and "negative revenue" in text
    assert stats["duplicates"] == 1  # warned about, not dropped


def test_clean_rejects_bad_mapping_with_plain_messages():
    raw = pd.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"], "d": ["4"]})
    with pytest.raises(EngineError) as e:
        clean(raw, {"date": "a", "product": "b"})
    assert e.value.code == "missing_columns" and "quantity" in e.value.message
    with pytest.raises(EngineError) as e:
        clean(raw, {"date": "a", "product": "a", "quantity": "c", "revenue": "d"})
    assert e.value.code == "duplicate_mapping"
    with pytest.raises(EngineError) as e:
        clean(raw, {"date": "a", "product": "b", "quantity": "c", "revenue": "zzz"})
    assert e.value.code == "unknown_column"
    with pytest.raises(EngineError) as e:
        clean(raw, {"date": "a", "product": "b", "quantity": "c", "revenue": "d"})  # no row has a real date
    assert e.value.code == "no_valid_rows"


def test_price_column_fills_missing_revenue():
    raw = pd.DataFrame({"Date": ["2026-01-05"], "Item": ["Rice"], "Qty": ["4"], "Amount": [""], "Price": ["25"]})
    df, _, _ = clean(raw, {"date": "Date", "product": "Item", "quantity": "Qty", "revenue": "Amount", "price": "Price"})
    assert df["revenue"].tolist() == [100.0]


def test_detect_columns_by_header_words():
    raw = pd.DataFrame(columns=["Order Date", "Item Name", "Branch", "Units Sold", "Sales Amount", "Unit Price"])
    assert detect_columns(raw) == {
        "date": "Order Date", "product": "Item Name", "region": "Branch",
        "quantity": "Units Sold", "revenue": "Sales Amount", "price": "Unit Price",
    }


# ------------------------------------------------------------ reading files
def test_parse_csv_bad_inputs():
    for raw, code in ((b"", "empty_file"), (b"   \n", "empty_file"), (b"a,b\x00c", "not_csv"),
                      (b"Date,Item,Qty,Amount\n", "no_rows"), (b"a,b\n1,2\n", "too_few_columns")):
        with pytest.raises(EngineError) as e:
            parse_csv(raw)
        assert e.value.code == code


def test_parse_csv_variants():
    df, _ = parse_csv("Date;Item;Qty;Amount\n2026-01-05;Rice;1;\u20b9100\n".encode("utf-8-sig"))
    assert list(df.columns) == ["Date", "Item", "Qty", "Amount"] and df.iloc[0]["Amount"] == "\u20b9100"
    df, notes = parse_csv(b"a,b,c,d\n1,2,3\n\n,,,\n4,5,6,7\n")
    assert len(df) == 2 and len(notes) == 1  # blank rows ignored, short row padded and reported
    df, _ = parse_csv(b"a,a,,d\n1,2,3,4\n")
    assert list(df.columns) == ["a", "a (2)", "column_3", "d"]


def test_huge_files_are_refused_politely():
    from app.engine import ingest

    old = ingest.MAX_ROWS
    ingest.MAX_ROWS = 2
    try:
        with pytest.raises(EngineError) as e:
            parse_csv(b"a,b,c,d\n1,2,3,4\n1,2,3,4\n1,2,3,4\n")
    finally:
        ingest.MAX_ROWS = old
    assert e.value.code == "too_big"
    with pytest.raises(EngineError):
        parse_csv(("," * 101 + "\n1\n").encode())


# ------------------------------------------------------------ words
def test_money_uses_indian_grouping():
    assert money(999) == "\u20b9999"
    assert money(1000) == "\u20b91,000"
    assert money(100000) == "\u20b91,00,000"
    assert money(12345678) == "\u20b91,23,45,678"
    assert money(1234567, "USD") == "$1,234,567"
    assert signed_money(-42300) == "\u2212\u20b942,300"
    assert signed_pct(-12.4) == "\u221212.4%" and signed_pct(0.04) == "0.0%"


def test_narrative_names_drivers_in_plain_english():
    r = analyze(MINI, "custom", CUSTOM)
    text = r["narrative"]
    assert text.startswith("Revenue fell by \u20b92,000 (\u221220.0%) compared with the earlier period.")
    assert "The drop is concentrated: the two biggest causes explain 100% of it." in text
    assert "Oil fell \u20b91,000, mostly because the average price dropped" in text
    assert "Rice fell \u20b91,000" in text
    assert "Check your pricing and discounts on Oil." in text


# ------------------------------------------------------------ regressions found in the November 2026 review
def test_timestamp_with_utc_offset_keeps_the_written_day():
    # 00:30 in India is still the 6th. Converting to UTC would have filed it under the 5th.
    s = pd.Series(["2026-10-06T00:30:00+05:30", "2026-10-05T23:59:00+05:30", "2026-10-05T10:00Z", "2026-10-05 10:00:00 -0500"])
    assert [str(d.date()) for d in to_dates(s)] == ["2026-10-06", "2026-10-05", "2026-10-05", "2026-10-05"]
    # a day-first date that ends in four digits must not be mistaken for an offset
    assert str(to_dates(pd.Series(["10-05-2026"]))[0].date()) == "2026-05-10"


def test_absurdly_large_amounts_are_skipped_not_crashed_on():
    raw = pd.DataFrame({
        "Date": ["2026-09-10", "2026-10-10", "2026-10-10"],
        "Product": ["A", "A", "B"],
        "Qty": ["1", "1", "1"],
        "Revenue": ["100", "50", "1e300"],
    })
    df, warns, stats = clean(raw, detect_columns(raw))
    assert len(df) == 2 and stats["rows_skipped"] == 1
    analyze(df)  # used to raise "cannot convert float NaN to integer", a 500 for the user
    with pytest.raises(EngineError):  # every row too large: a clear message, not a crash
        clean(raw.assign(Revenue=["1e308"] * 3), detect_columns(raw))


def test_utf16_export_from_excel_is_read():
    text = "Date\tProduct\tQuantity\tRevenue\n2026-09-10\tA\t1\t100\n2026-10-10\tA\t1\t50\n"
    df, _ = parse_csv(text.encode("utf-16"))  # Excel's "Unicode Text": UTF-16, tab-separated
    assert list(df.columns) == ["Date", "Product", "Quantity", "Revenue"] and len(df) == 2
    with pytest.raises(EngineError):  # a UTF-16 marker followed by half a character is still refused politely
        parse_csv(b"\xff\xfeD\x00a")
