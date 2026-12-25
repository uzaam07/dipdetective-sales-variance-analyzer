"""Read, detect and clean a sales CSV. Bad input becomes an EngineError with a
plain-language message, never a stack trace."""

from __future__ import annotations

import csv
import io
import re
import warnings

import numpy as np
import pandas as pd

from .errors import EngineError

ROLES = ("date", "product", "region", "quantity", "revenue", "price")
REQUIRED = ("date", "product", "quantity", "revenue")

_SYNONYMS = {
    "date": {"date", "order date", "sale date", "sales date", "invoice date", "bill date",
             "transaction date", "day", "timestamp", "time"},
    "product": {"product", "product name", "item", "item name", "sku", "goods", "article",
                "description", "item description"},
    "region": {"region", "location", "city", "store", "branch", "area", "zone", "outlet",
               "state", "shop"},
    "quantity": {"quantity", "qty", "units", "units sold", "unit sold", "quantity sold",
                 "pieces", "count", "nos"},
    "revenue": {"revenue", "sales", "amount", "total", "total sales", "sales amount",
                "net sales", "turnover", "value", "total amount", "income", "line total"},
    "price": {"price", "unit price", "rate", "selling price", "mrp", "price per unit"},
}
_TOKENS = {
    "date": {"date", "day", "timestamp"},
    "product": {"product", "item", "sku", "goods", "article"},
    "region": {"region", "location", "city", "store", "branch", "area", "zone", "outlet", "state"},
    "quantity": {"quantity", "qty", "units", "pieces"},
    "revenue": {"revenue", "sales", "amount", "turnover", "income", "value"},
    "price": {"price", "rate", "mrp"},
}

# Control characters and the invisible direction marks used to make text lie about what it says.
_UNSAFE = r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]"
TEXT_LIMIT = 120


def safe_text(series: pd.Series, limit: int = TEXT_LIMIT) -> pd.Series:
    s = series.astype(str).str.replace(r"\s+", " ", regex=True).str.replace(_UNSAFE, "", regex=True)
    return s.str.strip().str.slice(0, limit)


_CURRENCY = r"(?i)(\u20b9|\brs\.?|\binr\b|\busd\b|\beur\b|\bgbp\b|[$\u20ac\u00a3])"
MIN_YEAR, MAX_YEAR = 1990, 2100
MAX_ROWS, MAX_COLUMNS = 500_000, 100
MAX_AMOUNT = 1e12  # a bigger figure is a typo or an attack: sums of such values could overflow to infinity
# A clock time followed by a UTC offset, like 10:00:00+05:30 or 10:00Z.
_UTC_OFFSET = re.compile(r"(:\d{2}(?:\.\d+)?)\s*(?:Z|[+-]\d{2}(?::?\d{2})?)$", re.IGNORECASE)


# ---------------------------------------------------------------- reading
def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _delimiter(text: str) -> str:
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    counts = {d: first.count(d) for d in ",;\t|"}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def parse_csv(raw: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Bytes -> DataFrame of strings, plus warnings."""
    if not raw or not raw.strip():
        raise EngineError("empty_file", "The file is empty. Upload a CSV with a header row and at least one row of sales.", 400)
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):  # Excel's "Unicode Text" export is UTF-16 with a marker at the start
        try:
            raw = raw.decode("utf-16").encode("utf-8")
        except UnicodeError:
            raise EngineError("not_csv", "This does not look like a text CSV file. Export your sales as CSV and try again.", 400) from None
    if b"\x00" in raw[:8192]:
        raise EngineError("not_csv", "This does not look like a text CSV file. Export your sales as CSV and try again.", 400)
    text = _decode(raw)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=_delimiter(text)))
    except csv.Error:
        raise EngineError("bad_csv", "The file could not be read as CSV. Check that it is a plain comma-separated file.", 400) from None
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise EngineError("no_rows", "The file has no sales rows. It needs a header row and at least one row below it.", 400)

    header, seen = [], {}
    for i, name in enumerate(rows[0]):
        name = safe_text(pd.Series([name]), 100).iloc[0] or f"column_{i + 1}"
        seen[name] = seen.get(name, 0) + 1
        header.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    if len(rows) - 1 > MAX_ROWS or len(header) > MAX_COLUMNS:
        raise EngineError("too_big", f"The file has more than {MAX_ROWS:,} rows or {MAX_COLUMNS} columns. Split it into smaller files.", 400)
    if len(header) < 4:
        raise EngineError("too_few_columns", "The file needs at least four columns: date, product, quantity and revenue. Check that it is comma-separated.", 400)

    width, ragged, body = len(header), 0, []
    for r in rows[1:]:
        if len(r) != width:
            ragged += 1
            r = (r + [""] * width)[:width]
        body.append(r)
    notes = []
    if ragged:
        notes.append(f"{ragged} rows had a different number of fields than the header, so they were padded or trimmed. Check them if the numbers look off.")
    return pd.DataFrame(body, columns=header), notes


# ---------------------------------------------------------------- parsing values
def to_number(series: pd.Series) -> pd.Series:
    """'₹1,23,456.50', 'Rs. 2,000', '(500)', '$1,000' -> floats. Junk -> NaN."""
    s = series.astype(str).str.strip().str.replace("\u2212", "-", regex=False)
    negative = s.str.startswith("(") & s.str.endswith(")")
    s = s.str.replace(_CURRENCY, "", regex=True).str.replace(r"[,\s()]", "", regex=True)
    x = pd.to_numeric(s, errors="coerce").astype(float)
    x = x.where(np.isfinite(x) & (x.abs() <= MAX_AMOUNT))
    return x.where(~negative, -x.abs())


def to_dates(series: pd.Series) -> pd.Series:
    """Mixed formats -> midnight timestamps. ISO first, then day-first (India). Junk -> NaT."""
    s = series.astype(str).str.strip().str.replace(_UTC_OFFSET, r"\1", regex=True)  # keep the date as written
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = pd.to_datetime(s, format="ISO8601", errors="coerce", utc=True)
        todo = out.isna() & s.str.contains(r"\D", regex=True) & (s.str.len() >= 6)
        if todo.any():
            other = pd.to_datetime(s[todo], format="mixed", dayfirst=True, errors="coerce", utc=True)
            out = out.where(~todo, other)
    out = out.dt.tz_localize(None).dt.normalize()
    return out.where((out.dt.year >= MIN_YEAR) & (out.dt.year <= MAX_YEAR))


def _text(series: pd.Series, fallback: str) -> pd.Series:
    s = safe_text(series)
    return s.mask(s == "", fallback)


# ---------------------------------------------------------------- detection
def _norm(name: str) -> str:
    s = re.sub(r"\(.*?\)", " ", str(name).lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def detect_columns(df: pd.DataFrame) -> dict:
    """Guess which column plays which role. The user can override every guess."""
    cols = list(df.columns)
    norm = {c: _norm(c) for c in cols}
    found: dict = {r: None for r in ROLES}
    used: set = set()
    for role in ROLES:
        for c in cols:
            if c not in used and norm[c] in _SYNONYMS[role]:
                found[role] = c
                used.add(c)
                break
    for role in ("date", "quantity", "price", "revenue", "product", "region"):
        if found[role]:
            continue
        for c in cols:
            if c not in used and set(norm[c].split()) & _TOKENS[role]:
                found[role] = c
                used.add(c)
                break
    if not found["date"]:
        for c in cols:
            if c in used:
                continue
            sample = df[c].astype(str).str.strip()
            sample = sample[sample != ""].head(200)
            if len(sample) and to_dates(sample).notna().mean() >= 0.8:
                found["date"] = c
                break
    return found


# ---------------------------------------------------------------- cleaning
def clean(df: pd.DataFrame, mapping: dict) -> tuple[pd.DataFrame, list[str], dict]:
    """Return tidy rows (date, product, region, quantity, revenue), warnings and counts."""
    mapping = {k: v for k, v in (mapping or {}).items() if k in ROLES and v}
    missing = [r for r in REQUIRED if r not in mapping]
    if missing:
        raise EngineError("missing_columns", f"Choose a column for: {', '.join(missing)}.")
    for col in mapping.values():
        if col not in df.columns:
            raise EngineError("unknown_column", f"The column \u2018{col}\u2019 is not in the file. Upload the file again.")
    if len(set(mapping.values())) != len(mapping):
        raise EngineError("duplicate_mapping", "Each column can only be used for one purpose. Check your choices.")

    w = pd.DataFrame({
        "date": to_dates(df[mapping["date"]]),
        "product": _text(df[mapping["product"]], "Unknown product"),
        "quantity": to_number(df[mapping["quantity"]]),
        "revenue": to_number(df[mapping["revenue"]]),
    })
    w["region"] = _text(df[mapping["region"]], "Unknown location") if "region" in mapping else "All locations"
    if "price" in mapping:
        price = to_number(df[mapping["price"]])
        fill = w["revenue"].isna() & price.notna() & w["quantity"].notna()
        w.loc[fill, "revenue"] = price[fill] * w.loc[fill, "quantity"]
        w["revenue"] = w["revenue"].where(w["revenue"].abs() <= MAX_AMOUNT)  # price x quantity can overflow the cap

    bad_date, bad_qty, bad_rev = w["date"].isna(), w["quantity"].isna(), w["revenue"].isna()
    bad = bad_date | bad_qty | bad_rev
    total, skipped = len(w), int(bad.sum())
    if skipped == total:
        raise EngineError(
            "no_valid_rows",
            "None of the rows could be read. Check that the date, quantity and revenue columns are the right ones.",
        )
    warns = []
    if skipped:
        causes = [f"{int(m.sum())} with {what}" for m, what in (
            (bad_date, "an unreadable date"), (bad_qty, "a missing or out-of-range quantity"), (bad_rev, "a missing or out-of-range revenue"),
        ) if m.any()]
        warns.append(f"Skipped {skipped} of {total} rows: {', '.join(causes)}. A row can have more than one problem.")
    w = w.loc[~bad, ["date", "product", "region", "quantity", "revenue"]].reset_index(drop=True)

    dups = int(w.duplicated().sum())
    if dups:
        warns.append(f"{dups} rows are exact copies of other rows. They are counted as separate sales. If they are mistakes, remove them and upload again.")
    negatives = int((w["revenue"] < 0).sum())
    if negatives:
        warns.append(f"{negatives} rows have negative revenue (returns or refunds). They lower the totals.")
    stats = {"rows_total": total, "rows_used": len(w), "rows_skipped": skipped,
             "duplicates": dups, "negative_rows": negatives}
    return w, warns, stats
