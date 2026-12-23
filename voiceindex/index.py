"""One line for voice AI. The method follows singularity-index.org, by Will DePue, with two additions.

1. Smooth each measure twice, then scale it from its own low (0) to its own high (100). Measures where less is better are turned over.
2. Each month, average the changes inside every factor, then average the factors. Only measures with a reading in both months count.
3. Add the changes up, smooth once, and scale the total from its low (0) to its high (100).

Added here: factors count equally, so that a factor with many measures cannot drown the others, and the whole sum is
repeated with one factor left out at a time, to show how much the result rests on any of them.
"""
import math
import statistics

from .periods import month_index, months

RECENT = 24  # months in "the last two years"
TWICE, ONCE = .5 ** (1 / 3), .5 ** (1 / 1.5)  # half-lives of three months and of a month and a half


def monthly(points, until=None, log=False):
    """One value for each month from the first reading to the last. Between two readings the line is straight.

    With `until`, the last reading stands until then: a record holds as long as nobody beats it."""
    points = {k[:7]: math.log10(v) if log else v for k, v in sorted(points.items())}  # the last reading of a month counts
    keys = sorted(points)
    out = {}
    for a, b in zip(keys, keys[1:]):
        first, last = month_index(a), month_index(b)
        for i in range(first, last):
            out[i] = points[a] + (points[b] - points[a]) * (i - first) / (last - first)
    for i in range(month_index(keys[-1]), max(until or 0, month_index(keys[-1])) + 1):
        out[i] = points[keys[-1]]
    return out


def smooth(values, keep):
    out, level = {}, None
    for i in sorted(values):
        level = values[i] if level is None else keep * level + (1 - keep) * values[i]
        out[i] = level
    return out


def scale(values, falls=False):
    low, high = min(values.values()), max(values.values())
    if high == low:
        return {i: 0 for i in values}
    return {i: 100 * ((high - v) if falls else (v - low)) / (high - low) for i, v in values.items()}


def add_up(changes, first, last):
    """changes: one {month: change} for each part. The total starts at zero, one month before the first change."""
    total, out = 0, {first: 0}
    for i in range(first + 1, last + 1):
        now = [c[i] for c in changes if i in c]
        total += statistics.fmean(now) if now else 0
        out[i] = total
    return out


def steps(values):
    return {i: values[i] - values[i - 1] for i in values if i - 1 in values}


def together(parts):
    """The mean change of several parts, for the months in which at least one has a change."""
    return {i: statistics.fmean(p[i] for p in parts if i in p) for i in set().union(*parts)}


def name(i):
    return f"{i // 12}-{i % 12 + 1:02}"


def line(factors, first, last):
    return scale(smooth(add_up(factors, first, last), ONCE))


def build(plan, series, last):
    """The index, every factor and every measure. `series` holds the collected rows by id."""
    first, last = month_index(plan["start"]), month_index(last)
    factors, waiting = [], []
    for factor in plan["factors"]:
        measures = []
        for row in factor["measures"]:
            item = series.get(row["id"])
            if not item:
                waiting.append({"id": row["id"], "why": "no data yet"})
                continue
            values = {i: v for i, v in monthly(item["points"], last if row.get("holds") else None, row.get("log")).items() if first <= i <= last}
            if len(values) < plan["least"]:
                waiting.append({"id": row["id"], "why": f"less than {plan['least']} months of history"})
                continue
            scaled = scale(smooth(smooth(values, TWICE), TWICE), row.get("falls", False))
            measures.append({**row, "scaled": scaled, "changes": steps(scaled), "from": name(min(values)), "to": name(max(values))})
        if measures:
            factors.append({**{k: factor[k] for k in ("id", "name", "asks")}, "measures": measures, "changes": together([m["changes"] for m in measures])})
    index = line([f["changes"] for f in factors], first, last)
    without = {f["id"]: line([g["changes"] for g in factors if g is not f], first, last) for f in factors}
    early = [m["changes"] for f in factors for m in f["measures"] if month_index(m["from"]) <= month_index("2010-12")]
    recent = range(last - RECENT + 1, last + 1)
    active = {i: sum(i in f["changes"] for f in factors) for i in recent}
    lift = {f["id"]: sum(f["changes"][i] / active[i] for i in recent if i in f["changes"]) for f in factors}
    points = (index[last] - index[last - RECENT]) / (sum(lift.values()) or 1)
    keys = [name(i) for i in range(first, last + 1)]
    rounded = lambda values: [round(values[i], 1) if i in values else None for i in range(first, last + 1)]
    return {
        "months": [keys[0], keys[-1]],
        "value": rounded(index),
        "low": rounded({i: min(w[i] for w in [index, *without.values()]) for i in index}),
        "high": rounded({i: max(w[i] for w in [index, *without.values()]) for i in index}),
        "long": rounded(line([together(early)], first, last)), "long_n": len(early),
        "count": [sum(i in m["changes"] for f in factors for m in f["measures"]) for i in range(first, last + 1)],
        "factors": [{"id": f["id"], "name": f["name"], "asks": f["asks"], "lift": round(points * lift[f["id"]], 1),
                     "value": rounded(line([f["changes"]], min(f["changes"]) - 1, max(f["changes"]))),
                     "measures": [{"id": m["id"], "falls": m.get("falls", False), "from": m["from"], "to": m["to"]} for m in f["measures"]]} for f in factors],
        "waiting": waiting,
    }
