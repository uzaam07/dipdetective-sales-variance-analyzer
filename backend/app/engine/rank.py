"""Rank segments, pick the real drivers, and say how concentrated the change is."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

NEGLIGIBLE = 0.02  # a segment below 2% of the total change is not a driver
TOP_N = 3
NEAR_ZERO = 0.005  # total change under 0.5% of revenue counts as "no meaningful change"


def is_near_zero(total_change: float, rev_prev: float, rev_cur: float) -> bool:
    base = max(abs(rev_prev), abs(rev_cur))
    return base == 0 or abs(total_change) < NEAR_ZERO * base


def add_shares(table: pd.DataFrame, total_change: float, near_zero: bool) -> pd.DataFrame:
    t = table.copy()
    t["share"] = np.nan if near_zero else t["change"] / total_change
    return t


def rank_table(table: pd.DataFrame, tie: str = "name") -> pd.DataFrame:
    """Biggest absolute change first. Ties go to the smaller name so output is stable."""
    t = table.assign(_abs=table["change"].abs())
    t = t.sort_values(["_abs", tie], ascending=[False, True]).drop(columns="_abs").reset_index(drop=True)
    t["rank"] = t.index + 1
    return t


def pick_drivers(ranked: pd.DataFrame, total_change: float, near_zero: bool, n: int = TOP_N) -> pd.DataFrame:
    """First n segments that are not negligible. When the total is flat, 'negligible'
    is measured against the gross movement instead, so offsetting moves still show."""
    ref = float(ranked["change"].abs().sum()) if near_zero else abs(total_change)
    if ref == 0:
        return ranked.iloc[0:0]
    return ranked[ranked["change"].abs() >= NEGLIGIBLE * ref].head(n)


def concentration(drivers: pd.DataFrame, total_change: float, near_zero: bool) -> dict:
    if near_zero:
        return {"label": "not_applicable", "explained_pct": None, "top_n": int(len(drivers))}
    explained = round(float(drivers["change"].sum()) / total_change, 9)
    if explained >= 0.70:
        label = "concentrated"
    elif explained < 0.40:
        label = "broad"
    else:
        label = "moderate"
    pct = math.floor(max(0.0, explained) * 1000) / 10  # floor, so 69.99 never shows as 70
    return {"label": label, "explained_pct": pct, "top_n": int(len(drivers))}


def leader(ranked: pd.DataFrame, total_change: float):
    """Biggest segment moving the same way as the total, or None."""
    same = ranked[np.sign(ranked["change"]) == np.sign(total_change)]
    return same.iloc[0] if len(same) else None
