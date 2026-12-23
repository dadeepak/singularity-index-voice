"""The monthly summary an agent can read in one request."""
import json
import os
from datetime import timedelta

from .build import ROOT

WINDOW = 35


def base_url():
    owner, _, name = os.environ.get("GITHUB_REPOSITORY", "dadeepak/singularity-index-voice").partition("/")
    return os.environ.get("SITE_URL", f"https://{owner}.github.io/{name}/")


def amount(value, unit):
    text = f"{value:,.0f}" if value >= 1000 else f"{value:.4g}"
    return f"${text}" if unit.startswith("$") else f"{text}%" if unit.startswith("%") else f"{text} {unit}"


def board_changes(boards, today):
    """Compare the newest standing with the last one recorded before the window."""
    start, changes = str(today - timedelta(days=WINDOW)), []
    for key, board in boards.items():
        history = board["history"]
        before = next((h for h in reversed(history) if h["date"] < start), history[0])
        now, unit = history[-1], board["unit"]
        if before is now:
            continue
        lines = []
        if now["leader"] != before["leader"]:
            lines.append(f"New leader: {now['leader']} ({amount(now['leader_value'], unit)}), was {before['leader']} ({amount(before['leader_value'], unit)}).")
        elif now["leader_value"] != before["leader_value"]:
            lines.append(f"{now['leader']} still leads, now {amount(now['leader_value'], unit)}, was {amount(before['leader_value'], unit)}.")
        murf = []
        if "murf" in now and "murf" not in before:
            murf.append(f"Added: {now['murf']}, {now['murf_rank']} of {now['n']}.")
        elif "murf" in before and "murf" not in now:
            murf.append("No longer listed.")
        elif "murf" in now and (now["murf_rank"], now["n"]) != (before["murf_rank"], before["n"]):
            murf.append(f"Now {now['murf_rank']} of {now['n']}, was {before['murf_rank']} of {before['n']}.")
        if lines or murf:
            changes.append({"id": key, "title": board["title"], "platform": board["platform"], "changes": lines, "murf": murf})
    return changes


def trends(series, count=8):
    """Largest twelve-month moves, monthly and quarterly charts only."""
    rows = []
    for key, item in series.items():
        points = item["points"]
        end = max(points)
        year_ago = f"{int(end[:4]) - 1}{end[4:]}"
        if item["step"] not in (1, 3) or not points.get(year_ago):
            continue
        rows.append({"id": key, "title": item["title"], "platform": item["platform"], "period": end,
                     "value": points[end], "ratio": round(points[end] / points[year_ago], 2), "unit": item["unit"]})
    return sorted(rows, key=lambda r: -max(r["ratio"], 1 / r["ratio"] if r["ratio"] else 99))[:count]


def tied(board, entry):
    return sum(e["rank"] == entry["rank"] for e in board["entries"]) - 1


def leader(board):
    first = board["entries"][0]
    others = tied(board, first)
    return first["name"] + (f" and {others} other{'s' if others > 1 else ''}, tied" if others else "")


def digest(data, today):
    boards = data["boards"]
    murf = {k: next((e for e in b["entries"] if e.get("murf")), None) for k, b in boards.items()}
    moved, story = board_changes(boards, today), data.get("story", {})
    return {
        "checked": data["checked"], "window_days": WINDOW,
        "findings": [{"id": c["id"], "title": c["title"], "facts": c["text"], "advice": c["so"]} for c in story.get("chapters", [])],
        "regions": {k: b["text"] for k, b in story.get("briefs", {}).items()},
        "benchmark_changes": [{k: v for k, v in r.items() if k != "murf"} for r in moved if r["changes"]],
        "murf_changes": [{"id": r["id"], "title": r["title"], "platform": r["platform"], "changes": r["murf"]} for r in moved if r["murf"]],
        "murf": [{"id": k, "title": boards[k]["title"], "platform": boards[k]["platform"], "model": e["name"], "rank": e["rank"], "joint": tied(boards[k], e) > 0,
                  "of": len(boards[k]["entries"]), "value": amount(e["value"], boards[k]["unit"])} for k, e in murf.items() if e],
        "murf_not_listed": [f"{boards[k]['platform']}: {boards[k]['title']}" for k, e in murf.items() if not e],
        "leaders": [{"id": k, "title": b["title"], "platform": b["platform"], "leader": leader(b),
                     "value": amount(b["entries"][0]["value"], b["unit"]), "as_of": b["as_of"]} for k, b in boards.items()],
        "trends": trends(data["series"]),
        "stale": data["failed"],
    }


def markdown(d):
    base = base_url()
    link = lambda row: f"[{row['title']}]({base}#{row['id']})"
    out = ["# Voice Singularity Index digest", "", f"Checked {d['checked']}. Benchmark changes cover the last {d['window_days']} days. Advice is this site's own reading.", "", "## Findings", ""]
    out += [f"- [{f['title'].rstrip('.')}]({base}#story-{f['id']}). {' '.join(f['facts'])} Advice: {' '.join(f['advice'])}" for f in d["findings"]]
    out += ["", "## Regions", ""]
    out += [f"- [{k.upper() if k != 'world' else 'Worldwide'}]({base}#region-{k}): {' '.join(t)}" for k, t in d["regions"].items()]
    out += ["", "## Benchmark changes", ""]
    out += [f"- {link(r)}, {r['platform']}: {' '.join(r['changes'])}" for r in d["benchmark_changes"]] or ["None recorded."]
    out += ["", "## Leaders now", ""]
    out += [f"- {link(r)}, {r['platform']}: {r['leader']}, {r['value']} (as of {r['as_of']})" for r in d["leaders"]]
    out += ["", "## Largest moves in twelve months", ""]
    out += [f"- {link(r)}, {r['platform']}: {amount(r['value'], r['unit'])} in {r['period']}, {r['ratio']} times a year earlier" for r in d["trends"]] or ["None."]
    out += ["", "## Stale sources", ""]
    out += [f"- {k}: {v}" for k, v in d["stale"].items()] or ["None."]
    out += ["", "## Murf, which powers this site", ""]
    out += [f"- Changed: {link(r)}, {r['platform']}. {' '.join(r['changes'])}" for r in d["murf_changes"]]
    out += [f"- {link(r)}, {r['platform']}: {r['model']}, {'joint ' if r['joint'] else ''}{r['rank']} of {r['of']}, {r['value']}" for r in d["murf"]] or ["Not listed anywhere."]
    out += ["", f"Not listed in {len(d['murf_not_listed'])}: {'; '.join(d['murf_not_listed'])}."] if d["murf_not_listed"] else []
    return "\n".join(out) + "\n"


def write(data, today, folder=ROOT / "site"):
    d = digest(data, today)
    (folder / "digest.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (folder / "digest.md").write_text(markdown(d), encoding="utf-8")
