"""Collect, check and merge. A failed source keeps its last good values and says so."""
import json
import math
import re
import statistics
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote, urlencode

from . import index
from .boards import Boards
from .feeds import Feeds, Unavailable
from .periods import last_closed, last_closed_month, month_index
from .regions import Regions
from .series import Series
from .story import Story

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "site" / "data.js"
PREFIX = "window.VOICE_DATA = "
MURF = re.compile(r"\bmurf\b", re.I)
THIS_YEAR = {"openalex", "openalex_share", "openalex_ratio", "epoch_silent"}  # may show the year in progress
MEASURED = {"points", "labels", "provisional", "so_far", "entries", "history", "as_of", "context", "checked", "changed"}


def load(path=OUTPUT):
    if not Path(path).exists():
        return {"series": {}, "boards": {}}  # first run
    return json.loads(Path(path).read_text(encoding="utf-8").removeprefix(PREFIX).rstrip(";\n"))


def definitions(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def check_series(item, points, old, today):
    clean, previous = {}, None
    for period, value in sorted(points.items()):
        if item["step"] and item["source"] not in THIS_YEAR and period > last_closed(item["step"], today):
            continue
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"bad value at {period}")
        if item["step"] and previous and not item.get("gaps"):
            if month_index(period) - month_index(previous) != item["step"]:
                raise ValueError(f"gap before {period}")
        clean[period] = round(value, 4)
        previous = period
    if len(clean) < 3:
        raise ValueError("fewer than three readings")
    if not clean.keys() >= old.keys():
        raise ValueError("earlier readings disappeared")
    shared = [p for p in old if old[p]]
    if len(shared) > 3 and all(clean[p] >= 5 * old[p] or clean[p] <= old[p] / 5 for p in shared):
        raise ValueError("every reading moved at least fivefold, possibly a unit change")
    return clean


def check_board(board, result):
    entries, names = [], set()
    for entry in result["entries"]:
        value = entry["value"]
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"bad value for {entry['name']}")
        if board["unit"] == "%" and value > 100:
            raise ValueError(f"percentage above 100 for {entry['name']}")
        key = (entry["maker"], entry["name"])
        if key in names:
            raise ValueError(f"duplicate entry {entry['name']}")
        names.add(key)
        clean = {k: round(v, 4) if isinstance(v, float) else v for k, v in entry.items() if v not in ("", None)}
        if MURF.search(f"{entry['maker']} {entry['name']}"):
            clean["murf"] = True
        entries.append(clean)
    if len(entries) < 3:
        raise ValueError("fewer than three entries")
    entries.sort(key=lambda e: (e["value"] if board["better"] == "lower" else -e["value"], e["name"]))
    for entry in entries:  # equal values share a rank
        entry["rank"] = 1 + sum((o["value"] < entry["value"]) if board["better"] == "lower"
                                else (o["value"] > entry["value"]) for o in entries)
    return entries


def check_reports(reports):
    """Hand-collected figures. Every single number needs its own date and source link."""
    for row in reports["series"]:
        if len(row["points"]) < 2 or [p["date"] for p in row["points"]] != sorted(p["date"] for p in row["points"]):
            raise ValueError(f"{row['id']}: needs two or more dated points in order")
        for point in row["points"]:
            if not point["url"].startswith("https://") or not math.isfinite(point["value"]):
                raise ValueError(f"{row['id']}: a point lacks a source link or value")
    for fact in reports["facts"]:
        if not fact["url"].startswith("https://") or not fact["date"]:
            raise ValueError(f"{fact['text'][:40]}: missing source link or date")
    tokens = reports["tokens"]
    if not tokens["url"].startswith("https://") or not tokens["date"] or not all(math.isfinite(r["price"]) and math.isfinite(r["share"]) for r in tokens["rows"]):
        raise ValueError("tokens: missing source link, date or value")
    for row in reports["hours"]["rows"]:
        if not row["url"].startswith("https://") or not row["date"] or not math.isfinite(row["hours"]):
            raise ValueError(f"{row['name']}: missing source link, date or hours")
    return reports


def check_regions(plan):
    """Regional facts and rules need a date, a link and a region that exists."""
    known = {r["id"] for r in plan["regions"]}
    for row in plan["facts"] + plan["rules"]:
        if not row["url"].startswith("https://") or not row["date"] or not row["regions"] or set(row["regions"]) - known:
            raise ValueError(f"{row['text'][:40]}: missing link, date or region")
    return plan


def check_platforms(platforms):
    """Every platform shown on a chart is in the directory, and every link-only row says why."""
    charted = {b["platform"] for b in definitions("boards.json")}
    named = {p["name"] for p in platforms}
    if charted - named:
        raise ValueError(f"platforms.json lacks {', '.join(sorted(charted - named))}")
    for row in platforms:
        if not row["url"].startswith("https://") or (row["name"] not in charted and not (row.get("why") and row.get("murf"))):
            raise ValueError(f"{row['name']}: needs a link, and a reason if it has no charts")
    return platforms


def standing(board):
    """One line of history: who leads and where Murf's best entry sits."""
    entries = board["entries"]
    murf = next((e for e in entries if e.get("murf")), None)
    return {"date": board["checked"], "n": len(entries), "leader": entries[0]["name"],
            "leader_value": entries[0]["value"],
            **({"murf": murf["name"], "murf_rank": murf["rank"], "murf_value": murf["value"]} if murf else {})}


def tau_frontier(boards):
    points, labels, best = {}, {}, 0
    for run in sorted(boards.tau_runs(), key=lambda r: (r["date"], -r["score"])):
        if run["score"] > best:
            best = run["score"]
            points[run["date"]], labels[run["date"]] = best, run["name"]
    return points, labels


def origin(item):
    """The name and public page behind a series, for its source link."""
    source, ref = item["source"], item["ref"]
    if source in ("topic", "innovation"):
        return "GitHub Innovation Graph", "https://innovationgraph.github.com/economies/" + ref.split("/")[0].lower()
    if source == "livekit":
        return "LiveKit Agents repository", "https://github.com/livekit/agents/tree/main/livekit-plugins"
    if source == "pipecat":
        return "Pipecat repository", "https://github.com/pipecat-ai/pipecat/tree/main/src/pipecat/services"
    if source in ("commits", "contributors"):
        return ("LiveKit Agents" if "livekit" in ref else "Pipecat") + " repository", f"https://github.com/{ref}/commits"
    if source == "hub":
        kind, tag = ref.split("/")
        return "Hugging Face Hub", f"https://huggingface.co/{kind}?{'pipeline_tag' if kind == 'models' else 'task_categories'}={tag}&sort=created"
    if source in ("openalex_share", "openalex_ratio"):
        source, ref = "openalex", ref.split(" / ")[0]
    return {
        "pypi": ("PyPI downloads", f"https://pypistats.org/packages/{ref}"),
        "pypi_share": ("PyPI downloads", "https://clickpy.clickhouse.com/"),
        "npm_share": ("npm downloads", "https://github.com/npm/registry/blob/main/docs/download-counts.md"),
        "epoch": ("Epoch AI", "https://epoch.ai/data/ai-models"),
        "epoch_silent": ("Epoch AI", "https://epoch.ai/data/ai-models"),
        "epoch_chips": ("Epoch AI", "https://epoch.ai/data/machine-learning-hardware"),
        "published": ("Published papers", ref),
        "asr_frontier": ("Open ASR Leaderboard", "https://huggingface.co/spaces/hf-audio/open_asr_leaderboard"),
        "stt_price": ("LiteLLM price table", "https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json"),
        "languages": ("Mozilla Common Voice", "https://github.com/common-voice/cv-dataset"),
        "toolkit_people": ("LiveKit Agents and Pipecat repositories", "https://github.com/livekit/agents/commits"),
        "hackernews_share": ("Hacker News", "https://hn.algolia.com/?" + urlencode({"query": "voice agent", "type": "story"})),
        "wikipedia_share": ("Wikimedia pageviews", "https://pageviews.wmcloud.org/?project=en.wikipedia.org&pages=" + ref.replace(" ", "|")),
        "incidents": ("AI Incident Database", "https://incidentdatabase.ai/"),
        "bls": ("US Bureau of Labor Statistics", f"https://data.bls.gov/timeseries/{ref}"),
        "npm": ("npm downloads", f"https://www.npmjs.com/package/{ref}"),
        "openalex": ("OpenAlex", "https://openalex.org/works?filter=" + quote(f"title_and_abstract.search:{ref}", safe=":")),
        "wikipedia": ("Wikimedia pageviews", f"https://pageviews.wmcloud.org/?project=en.wikipedia.org&pages={ref}"),
        "hackernews": ("Hacker News", "https://hn.algolia.com/?" + urlencode({"query": ref, "type": "story"})),
        "tau": ("τ-bench", "https://taubench.com/"),
    }[source]


def merge_definitions(data):
    """Copy each definition into its row. The browser then needs a single data file."""
    for kind, name in (("series", "registry.json"), ("boards", "boards.json")):
        rows = {}
        for item in definitions(name):
            if item["id"] in data[kind]:
                fields = {k: v for k, v in item.items() if k not in ("source", "ref", "start", "entries")}
                measured = {k: v for k, v in data[kind][item["id"]].items() if k in MEASURED}
                if kind == "series":
                    fields["platform"], fields["url"] = origin(item)
                    if item["source"] == "published":
                        fields["links"] = [{"date": e["date"], "url": e["url"]} for e in item["entries"]]
                rows[item["id"]] = {**fields, **measured}
        data[kind] = rows
    return data


def refresh(today, only=None, output=OUTPUT):
    previous = load(output)
    registry, board_rows = definitions("registry.json"), definitions("boards.json")
    feeds = Feeds(today, ROOT)
    series, boards = Series(feeds, registry), Boards(feeds)
    data = {"checked": str(today), "series": {}, "boards": {}, "failed": {},
            "reports": check_reports(definitions("reports.json")),
            "platforms": check_platforms(definitions("platforms.json"))}

    def keep(kind, item, error):
        saved = previous[kind].get(item["id"])
        data["failed"][item["id"]] = str(error)[:120]
        print(f"::warning::{item['id']}: {error}. {'Saved values kept' if saved else 'Nothing to show yet'}.", file=sys.stderr)
        if saved:
            data[kind][item["id"]] = saved

    for item in registry:
        saved = previous["series"].get(item["id"], {})
        if only and item["source"] not in only:
            if saved:
                data["series"][item["id"]] = saved
            continue
        try:
            labels = {}
            if item["source"] == "tau":
                points, labels = tau_frontier(boards)
            else:
                points = series.collect(item, saved.get("points", {}))
                labels = item.pop("labels", {})
            points = check_series(item, points, saved.get("points", {}), today)
        except (Unavailable, ValueError, KeyError, IndexError, TypeError) as error:
            keep("series", item, error if isinstance(error, (Unavailable, ValueError)) else type(error).__name__)
            continue
        row = {"checked": str(today), "points": points,
               "changed": saved["changed"] if saved.get("points") == points else str(today)}
        if labels:
            row["labels"] = labels
        if item["source"] in THIS_YEAR and f"{today.year}-12" in points:  # a count is still filling up, a share is a fair reading so far
            row["provisional" if item["source"] == "openalex" else "so_far"] = f"{today.year}-12"
        data["series"][item["id"]] = row

    for board in board_rows:
        saved = previous["boards"].get(board["id"], {})
        if only and board["source"] not in only:
            if saved:
                data["boards"][board["id"]] = saved
            continue
        try:
            result = board if board["source"] == "manual" else boards.collect(board)
            entries = check_board(board, result)
        except (Unavailable, ValueError, KeyError, IndexError, TypeError) as error:
            keep("boards", board, error if isinstance(error, (Unavailable, ValueError)) else type(error).__name__)
            continue
        row = {"checked": str(today), "as_of": result["as_of"], "entries": entries,
               "changed": saved["changed"] if saved.get("entries") == entries else str(today)}
        if result.get("context"):
            row["context"] = result["context"]
        history = [h for h in saved.get("history", []) if h["date"] != str(today)]
        now = standing(row)
        if not history or {k: v for k, v in history[-1].items() if k != "date"} != {k: v for k, v in now.items() if k != "date"}:
            history.append(now)
        row["history"] = history
        data["boards"][board["id"]] = row

    plan = check_regions(definitions("regions.json"))
    measured = {k: v for k, v in previous.get("regions", {}).items() if k in ("checked", "month", "rows", "served")}
    if not only or "regions" in only:
        try:
            measured = {"checked": str(today), **Regions(feeds, series, plan).collect(measured)}
        except (Unavailable, ValueError, KeyError, IndexError, TypeError) as error:
            data["failed"]["regions"] = str(error)[:120]
            print(f"::warning::regions: {error}. Saved values kept.", file=sys.stderr)
    data["regions"] = {**plan, **measured}

    if not data["series"] and not data["boards"]:
        raise SystemExit("No source answered and there is no saved snapshot. Nothing written.")
    merge_definitions(data)
    data["index"] = index.build(definitions("index.json"), data["series"], last_closed_month(today))
    data["story"] = tell(data, previous.get("story"))
    write(data, output)
    return data


def tell(data, saved=None):
    """The story needs every source it quotes. If one is missing, keep the last story and say so."""
    try:
        return Story(data).tell()
    except (KeyError, IndexError, StopIteration, ValueError, ZeroDivisionError, statistics.StatisticsError) as error:
        data["failed"]["story"] = type(error).__name__
        print(f"::warning::story: {type(error).__name__} {error}. Saved story kept.", file=sys.stderr)
        if not saved:
            raise
        return saved


def write(data, output=OUTPUT):
    temporary = Path(output).with_suffix(".tmp")
    temporary.write_text(PREFIX + json.dumps(data, ensure_ascii=False, allow_nan=False,
                                             separators=(",", ":")).replace("},", "},\n") + ";\n", encoding="utf-8")
    temporary.replace(output)
