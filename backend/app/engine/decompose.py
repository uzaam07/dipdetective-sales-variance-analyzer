"""All the arithmetic. Pandas only, no LLM, no guessing."""

from __future__ import annotations

import pandas as pd

from .errors import EngineError
from .periods import Period

TOLERANCE = 1e-6


def period_slice(df: pd.DataFrame, period: Period) -> pd.DataFrame:
    return df[(df["date"] >= period.start) & (df["date"] <= period.end)]


def totals(df: pd.DataFrame) -> tuple[float, float]:
    """(revenue, quantity)"""
    return float(df["revenue"].sum()), float(df["quantity"].sum())


def _compare(prev: pd.Series, cur: pd.Series, index_name: str) -> pd.DataFrame:
    t = pd.concat([prev.rename("previous"), cur.rename("current")], axis=1).fillna(0.0)
    t["change"] = t["current"] - t["previous"]
    t.index.name = index_name
    return t.reset_index()


def by_dimension(prev: pd.DataFrame, cur: pd.DataFrame, column: str) -> pd.DataFrame:
    """Revenue change per segment of one dimension (product or region)."""
    return _compare(prev.groupby(column)["revenue"].sum(), cur.groupby(column)["revenue"].sum(), "name")


def by_time(prev: pd.DataFrame, cur: pd.DataFrame, p_period: Period, c_period: Period, granularity: str) -> pd.DataFrame:
    """Revenue change per slot. Slot k is the k-th week (or day) after each period starts."""
    step = 7 if granularity == "week" else 1

    def slots(df: pd.DataFrame, period: Period) -> pd.Series:
        return (df["date"] - period.start).dt.days // step

    t = _compare(
        prev.groupby(slots(prev, p_period))["revenue"].sum(),
        cur.groupby(slots(cur, c_period))["revenue"].sum(),
        "slot",
    )
    return t.sort_values("slot").reset_index(drop=True)


def product_region(prev: pd.DataFrame, cur: pd.DataFrame) -> pd.DataFrame:
    """Revenue change per (product, region) cell."""
    a = prev.groupby(["product", "region"])["revenue"].sum().rename("previous")
    b = cur.groupby(["product", "region"])["revenue"].sum().rename("current")
    t = pd.concat([a, b], axis=1).fillna(0.0)
    t["change"] = t["current"] - t["previous"]
    return t.reset_index()


def pvm(prev: pd.DataFrame, cur: pd.DataFrame) -> pd.DataFrame:
    """Price-volume-mix per product.

    price = revenue / quantity inside each period.
      raw volume = (q1 - q0) * p0
      price      = (p1 - p0) * q1
      volume     = (q1 - q0) * P0   where P0 is the overall average price before
      mix        = raw volume - volume = (q1 - q0) * (p0 - P0)
    volume + price + mix = (q1 - q0) * p0 + (p1 - p0) * q1 = r1 - r0, exactly.

    A product with no units in one of the periods has no price there, so the
    whole change goes in `volume` and its status says why.
    """
    g0 = prev.groupby("product")[["quantity", "revenue"]].sum()
    g1 = cur.groupby("product")[["quantity", "revenue"]].sum()
    t = g0.join(g1, how="outer", lsuffix="_prev", rsuffix="_cur").fillna(0.0)

    q0_all = float(t["quantity_prev"].sum())
    p_avg = float(t["revenue_prev"].sum()) / q0_all if q0_all > 0 else None  # shortcut: assumes one unit of measure across products

    rows = []
    for name, q0, r0, q1, r1 in zip(
        t.index, t["quantity_prev"], t["revenue_prev"], t["quantity_cur"], t["revenue_cur"]
    ):
        q0, r0, q1, r1 = float(q0), float(r0), float(q1), float(r1)
        change = r1 - r0
        if q0 > 0 and q1 > 0:
            p0, p1 = r0 / q0, r1 / q1
            raw_volume = (q1 - q0) * p0
            price = (p1 - p0) * q1
            volume = raw_volume if p_avg is None else (q1 - q0) * p_avg
            mix = raw_volume - volume
            status = "normal"
        else:
            volume, price, mix = change, 0.0, 0.0
            if q0 <= 0 < q1:
                status = "new"
            elif q1 <= 0 < q0:
                status = "discontinued"
            else:
                status = "other"
        if abs(volume + price + mix - change) > TOLERANCE * max(1.0, abs(change)):
            raise EngineError("internal_check", "The price, volume and mix effects did not add up to the change. This is a bug.", 500)
        rows.append((name, r0, r1, change, q0, q1, volume, price, mix, status))
    return pd.DataFrame(rows, columns=[
        "name", "previous", "current", "change", "qty_previous", "qty_current",
        "volume", "price", "mix", "status",
    ])
