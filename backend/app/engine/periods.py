"""Work out which two periods to compare. 'This month' means the month of the
latest sale in the file, so old files still work."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .errors import EngineError

PRESETS = ("month", "week", "year", "custom")

PHRASES = {
    "month": "last month",
    "week": "last week",
    "year": "the same period last year",
    "custom": "the earlier period",
}


@dataclass(frozen=True)
class Period:
    start: pd.Timestamp
    end: pd.Timestamp

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


def range_label(s: pd.Timestamp, e: pd.Timestamp) -> str:
    if s == e:
        return f"{s.day} {s:%b} {s.year}"
    if s.year == e.year:
        return f"{s.day} {s:%b} \u2013 {e.day} {e:%b} {e.year}"
    return f"{s.day} {s:%b} {s.year} \u2013 {e.day} {e:%b} {e.year}"


def short_range(s: pd.Timestamp, e: pd.Timestamp) -> str:
    if s == e:
        return f"{s.day} {s:%b}"
    if (s.year, s.month) == (e.year, e.month):
        return f"{s.day}\u2013{e.day} {e:%b}"
    return f"{s.day} {s:%b} \u2013 {e.day} {e:%b}"


def _ts(value, name: str) -> pd.Timestamp:
    if value is None:
        raise EngineError("bad_period", "Enter all four dates for a custom comparison.")
    try:
        return pd.Timestamp(value).normalize()
    except (ValueError, TypeError):
        raise EngineError("bad_period", f"The {name} date is not a valid date.") from None


def resolve_periods(anchor: pd.Timestamp, preset: str, custom: dict | None = None) -> dict:
    anchor = pd.Timestamp(anchor).normalize()
    one_day = pd.Timedelta(days=1)
    if preset == "month":
        cs, ce = anchor.replace(day=1), anchor
        prev_full_end = cs - one_day
        ps = prev_full_end.replace(day=1)
        pe = min(ps + pd.Timedelta(days=anchor.day - 1), prev_full_end)
    elif preset == "week":
        cs, ce = anchor - pd.Timedelta(days=anchor.weekday()), anchor
        ps = cs - pd.Timedelta(days=7)
        pe = ps + pd.Timedelta(days=anchor.weekday())
    elif preset == "year":
        cs, ce = anchor.replace(day=1), anchor
        ps, pe = cs - pd.DateOffset(years=1), ce - pd.DateOffset(years=1)
    elif preset == "custom":
        c = custom or {}
        cs = _ts(c.get("current_start"), "current start")
        ce = _ts(c.get("current_end"), "current end")
        ps = _ts(c.get("previous_start"), "previous start")
        pe = _ts(c.get("previous_end"), "previous end")
        if cs > ce or ps > pe:
            raise EngineError("bad_period", "Each period must start on or before the day it ends.")
        if not (ce < ps or pe < cs):
            raise EngineError("bad_period", "The two periods overlap. Pick dates that do not overlap.")
    else:
        raise EngineError("bad_period", "Choose how to compare: month, week, year or custom dates.")
    return {
        "preset": preset,
        "current": Period(cs, ce),
        "previous": Period(ps, pe),
        "previous_phrase": PHRASES[preset],
    }
