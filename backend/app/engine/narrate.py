"""Template-first narrative. Every number comes from the computed result; this
module only chooses words."""

from __future__ import annotations

import math

SYMBOLS = {"INR": "\u20b9", "USD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}
MINUS = "\u2212"
ORDINALS = ["First", "Second", "Third"]


def _group(n: int, currency: str) -> str:
    s = str(n)
    if currency != "INR" or len(s) <= 3:
        return f"{n:,}" if currency != "INR" else s
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def money(x: float, currency: str = "INR") -> str:
    """Absolute amount, whole units, Indian grouping for INR."""
    n = math.floor(abs(x) + 0.5)
    return f"{SYMBOLS.get(currency, '')}{_group(n, currency)}"


def signed_money(x: float, currency: str = "INR") -> str:
    if math.floor(abs(x) + 0.5) == 0:
        return money(0, currency)
    return ("+" if x > 0 else MINUS) + money(x, currency)


def signed_pct(p: float) -> str:
    if round(p, 1) == 0:
        return "0.0%"
    return f"{'+' if p > 0 else MINUS}{abs(p):.1f}%"


def _verb(change: float) -> str:
    return "fell" if change < 0 else "rose"


def _reason(d: dict) -> str:
    status, e = d["status"], d["effects"]
    if status == "new":
        return ", because it had no sales before"
    if status == "discontinued":
        return ", because it had no sales this period"
    if status == "other":
        return ", because of returns or adjustments"
    dom = d["dominant"]
    if dom == "volume":
        return f", mostly because {'fewer' if e['volume'] < 0 else 'more'} units were sold"
    if dom == "price":
        return f", mostly because the average price {'dropped' if e['price'] < 0 else 'rose'}"
    return f", mostly because buyers shifted toward {'cheaper' if e['mix'] < 0 else 'pricier'} items"


def _causes(n: int) -> str:
    return {1: "the biggest cause", 2: "the two biggest causes"}.get(n, "the three biggest causes")


def _concentration_sentence(conc: dict, n: int, noun: str) -> str:
    pct = conc["explained_pct"]
    tail = "more than all of it (other products moved the other way)" if pct > 100 else f"{int(pct)}% of it"
    who, verb = _causes(n), ("explains" if n == 1 else "explain")
    if conc["label"] == "concentrated":
        return f"The {noun} is concentrated: {who} {verb} {tail}."
    if conc["label"] == "moderate":
        return f"The {noun} is moderately concentrated: {who} {verb} {tail}."
    return f"The {noun} is broad: even {who} {verb} only {tail}, so many products moved a little."


def _driver_sentence(i: int, d: dict, noun: str, cur: str, total_change: float) -> str:
    where = f" (most of it in {d['top_region']['name']})" if d.get("top_region") else ""
    offset = f", which offset part of the {noun}" if d["change"] * total_change < 0 else ""
    return f"{ORDINALS[i]}, {d['name']} {_verb(d['change'])} {money(d['change'], cur)}{where}{_reason(d)}{offset}."


def _steps(drivers: list[dict]) -> list[str]:
    out = []
    for d in drivers:
        name, status, dom = d["name"], d["status"], d["dominant"]
        place = f" in {d['top_region']['name']}" if d.get("top_region") else ""
        down = d["change"] < 0
        if status == "new":
            s = f"Check that {name} is priced and recorded the way you intended."
        elif status == "discontinued":
            s = f"Check whether {name} is still stocked and being billed."
        elif status == "other":
            s = f"Review the returns and refunds recorded for {name}."
        elif dom == "volume":
            s = f"Check stock availability for {name}{place}." if down else f"Find out what brought more buyers to {name}{place}, so you can repeat it."
        elif dom == "price":
            s = f"Check your pricing and discounts on {name}." if down else f"Check that the higher price of {name} is not slowing sales."
        else:
            s = f"Check promotions or stock changes that may be steering buyers away from {name}." if down else f"Find out why buyers moved toward {name}."
        if s not in out:
            out.append(s)
    return out[:3]


def narrate(ctx: dict) -> tuple[str, list[str]]:
    """Return (narrative, next_steps). Paragraphs are separated by a blank line."""
    cur, t, prev = ctx["currency"], ctx["totals"], ctx["previous_phrase"]
    change, pct, drivers = t["total_change"], t["pct_change"], ctx["drivers"]
    if t["revenue_previous"] == 0 and t["revenue_current"] == 0:
        return "There was no revenue in either period, so there is nothing to explain.", []

    pct_txt = f" ({signed_pct(pct)})" if pct is not None else ""
    noun = "drop" if change < 0 else "rise"
    if ctx["near_zero"]:
        if math.floor(abs(change) + 0.5) == 0:
            first = [f"Revenue was the same as {prev}."]
        else:
            first = [f"There was no meaningful change in revenue: it was {money(change, cur)} {'lower' if change < 0 else 'higher'}{pct_txt} than {prev}."]
        if drivers:
            moves = [f"{d['name']} {_verb(d['change'])} {money(d['change'], cur)}" for d in drivers]
            listed = moves[0] if len(moves) == 1 else ", ".join(moves[:-1]) + " and " + moves[-1]
            first.append(f"Underneath, bigger movements cancelled each other out: {listed}.")
        steps = [f"Look at why {drivers[0]['name']} and {drivers[-1]['name']} moved in opposite directions."] if len(drivers) > 1 else []
        paras = [" ".join(first)]
    else:
        first = [f"Revenue {_verb(change)} by {money(change, cur)}{pct_txt} compared with {prev}."]
        if drivers:
            first.append(_concentration_sentence(ctx["concentration"], len(drivers), noun))
            first += [_driver_sentence(i, d, noun, cur, change) for i, d in enumerate(drivers)]
        steps = _steps(drivers)
        paras = [" ".join(first)]
        extra = []
        rn, tn = ctx.get("region_note"), ctx.get("time_note")
        if rn:
            share = "more than the whole " + noun if rn["share"] > 1 else f"{int(rn['share'] * 100)}% of the {noun}"
            extra.append(f"By location, {rn['name']} {_verb(rn['change'])} {money(rn['change'], cur)}, which is {share}.")
        if tn:
            word = "weakest" if change < 0 else "strongest"
            extra.append(f"The {word} stretch was {tn['label']}, {'down' if tn['change'] < 0 else 'up'} {money(tn['change'], cur)}.")
        if extra:
            paras.append(" ".join(extra))
    if steps:
        paras.append(" ".join(steps))
    return "\n\n".join(paras), steps
