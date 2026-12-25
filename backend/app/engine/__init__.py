"""ingest -> decompose -> rank -> narrate. `analyze` returns one JSON-safe dict."""

from __future__ import annotations

import math

import pandas as pd

from . import decompose, rank
from .errors import EngineError
from .ingest import clean, detect_columns, parse_csv
from .narrate import narrate
from .periods import range_label, resolve_periods, short_range

__all__ = ["analyze", "clean", "detect_columns", "parse_csv", "EngineError"]

TABLE_LIMIT = 25
CURRENCIES = ("INR", "USD", "EUR", "GBP")


def _num(x, places: int = 2):
    if x is None:
        return None
    x = float(x)
    return round(x, places) if math.isfinite(x) else None


def _date(ts: pd.Timestamp) -> str:
    return ts.date().isoformat()


def _period_json(p) -> dict:
    return {"start": _date(p.start), "end": _date(p.end), "label": range_label(p.start, p.end), "days": p.days}


def _dominant(row) -> str:
    if row.status != "normal":
        return row.status
    effects = {"volume": row.volume, "price": row.price, "mix": row.mix}
    return max(effects, key=lambda k: (abs(effects[k]), k == "volume"))


def _time_label(slot: int, gran: str, c_period) -> str:
    step = 7 if gran == "week" else 1
    start = c_period.start + pd.Timedelta(days=int(slot) * step)
    if start <= c_period.end:
        end = min(start + pd.Timedelta(days=step - 1), c_period.end)
        if gran == "day":
            return f"{start:%a} {start.day} {start:%b}"
        return f"Week {int(slot) + 1} ({short_range(start, end)})"
    return f"{'Week' if gran == 'week' else 'Day'} {int(slot) + 1} (earlier period only)"


def _row(r, kind: str) -> dict:
    row = {
        "rank": int(r.rank),
        "name": str(r.name),
        "previous": _num(r.previous),
        "current": _num(r.current),
        "change": _num(r.change),
        "share": _num(r.share, 4),
    }
    if kind == "product":
        row.update(volume=_num(r.volume), price=_num(r.price), mix=_num(r.mix),
                   status=r.status, dominant=_dominant(r))
    return row


def _table_rows(ranked: pd.DataFrame, kind: str) -> list[dict]:
    rows = [_row(r, kind) for r in ranked.head(TABLE_LIMIT).itertuples()]
    rest = ranked.iloc[TABLE_LIMIT:]
    if len(rest):
        other = {
            "rank": None,
            "name": f"All other ({len(rest)})",
            "previous": _num(rest["previous"].sum()),
            "current": _num(rest["current"].sum()),
            "change": _num(rest["change"].sum()),
            "share": _num(rest["share"].sum(), 4) if rest["share"].notna().any() else None,
        }
        if kind == "product":
            other.update(volume=_num(rest["volume"].sum()), price=_num(rest["price"].sum()),
                         mix=_num(rest["mix"].sum()), status="", dominant="")
        rows.append(other)
    return rows


def _top_region(pairs: pd.DataFrame, product, change: float):
    """The region that carries most of one product's change, if there is one."""
    cells = pairs[pairs["product"] == product]
    if len(cells) < 2 or change == 0:
        return None
    same = cells[(cells["change"] * change) > 0]
    if same.empty:
        return None
    best = same.loc[same["change"].abs().idxmax()]
    ratio = float(best["change"]) / change
    if ratio < 0.6:
        return None
    return {"name": str(best["region"]), "change": _num(best["change"]), "share_of_driver": _num(ratio, 4)}


def analyze(df: pd.DataFrame, preset: str = "month", custom: dict | None = None, currency: str = "INR") -> dict:
    """`df` is the output of ingest.clean()."""
    if currency not in CURRENCIES:
        raise EngineError("bad_currency", "Choose one of: " + ", ".join(CURRENCIES) + ".")
    periods = resolve_periods(df["date"].max(), preset, custom)
    c_p, p_p = periods["current"], periods["previous"]
    cur, prev = decompose.period_slice(df, c_p), decompose.period_slice(df, p_p)
    for name, part, p in (("the current period", cur, c_p), ("the earlier period", prev, p_p)):
        if part.empty:
            raise EngineError(
                "no_data",
                f"There are no sales in {name} ({range_label(p.start, p.end)}). "
                f"Your file covers {range_label(df['date'].min(), df['date'].max())}. "
                "Pick other dates, or check the date column.",
            )

    rev0, q0 = decompose.totals(prev)
    rev1, q1 = decompose.totals(cur)
    change = rev1 - rev0
    pct = change / rev0 * 100 if rev0 > 0 else None
    near = rank.is_near_zero(change, rev0, rev1)
    gran = "week" if max(c_p.days, p_p.days) > 14 else "day"
    both = pd.concat([prev, cur])
    has_region = both["region"].nunique() > 1

    # product is the main dimension: it is where price, volume and mix make sense
    products = rank.rank_table(rank.add_shares(decompose.pvm(prev, cur), change, near))
    drivers_df = rank.pick_drivers(products, change, near)
    conc = rank.concentration(drivers_df, change, near)

    pairs = decompose.product_region(prev, cur) if has_region else None
    drivers = []
    for r in drivers_df.itertuples():
        drivers.append({
            **_row(r, "product"),
            "dimension": "product",
            "effects": {"volume": _num(r.volume), "price": _num(r.price), "mix": _num(r.mix)},
            "top_region": _top_region(pairs, r.name, float(r.change)) if has_region else None,
        })

    regions = rank.rank_table(rank.add_shares(decompose.by_dimension(prev, cur, "region"), change, near)) if has_region else None
    times = rank.rank_table(
        rank.add_shares(decompose.by_time(prev, cur, p_p, c_p, gran), change, near), tie="slot"
    )
    times["name"] = [_time_label(s, gran, c_p) for s in times["slot"]]

    region_note = time_note = None
    if not near:
        lead = rank.leader(regions, change) if has_region and len(regions) > 1 else None
        if lead is not None and lead["share"] >= 0.25:
            region_note = {"name": str(lead["name"]), "change": _num(lead["change"]), "share": _num(lead["share"], 4)}
        lead = rank.leader(times, change) if len(times) > 1 else None
        if lead is not None and lead["share"] >= 0.20:
            time_note = {"label": str(lead["name"]), "change": _num(lead["change"]), "share": _num(lead["share"], 4)}

    notes = []
    if periods["preset"] != "custom":
        notes.append(f"\u2018This month\u2019, \u2018this week\u2019 and \u2018same period last year\u2019 count from your latest sale, {range_label(df['date'].max(), df['date'].max())}.")
    if c_p.days != p_p.days:
        notes.append(f"The periods have different lengths ({c_p.days} days and {p_p.days} days), so the extra days of the longer period have nothing to compare with.")

    totals = {
        "revenue_previous": _num(rev0), "revenue_current": _num(rev1), "total_change": _num(change),
        "pct_change": _num(pct, 1), "quantity_previous": _num(q0), "quantity_current": _num(q1),
    }
    narrative, steps = narrate({
        "currency": currency, "previous_phrase": periods["previous_phrase"], "near_zero": near,
        "totals": {**totals, "total_change": change, "pct_change": pct},
        "drivers": drivers, "concentration": conc, "region_note": region_note, "time_note": time_note,
    })

    movers = products[products["change"] != 0].head(5)
    steps_wf = [{"label": "Previous period", "value": _num(rev0), "kind": "total"}]
    steps_wf += [{"label": str(r.name), "value": _num(r.change), "kind": "step"} for r in movers.itertuples()]
    remainder = change - float(movers["change"].sum())
    if abs(remainder) >= 0.005:
        steps_wf.append({"label": "All other products", "value": _num(remainder), "kind": "step"})
    steps_wf.append({"label": "Current period", "value": _num(rev1), "kind": "total"})

    return {
        "currency": currency,
        "direction": "flat" if near else ("decrease" if change < 0 else "increase"),
        "periods": {
            "preset": periods["preset"],
            "current": _period_json(c_p),
            "previous": _period_json(p_p),
            "previous_phrase": periods["previous_phrase"],
        },
        "totals": totals,
        "concentration": conc,
        "drivers": drivers,
        "region_note": region_note,
        "time_note": time_note,
        "narrative": narrative,
        "next_steps": steps,
        "waterfall": steps_wf,
        "notes": notes,
        "tables": {
            "product": _table_rows(products, "product"),
            "region": _table_rows(regions, "region") if has_region else [],
            "time": _table_rows(times.sort_values("slot").reset_index(drop=True), "time"),  # date order for reading
        },
        "meta": {
            "granularity": gran,
            "has_region": has_region,
            "rows_in_periods": int(len(both)),
            "latest_sale": _date(df["date"].max()),
            "first_sale": _date(df["date"].min()),
        },
    }
