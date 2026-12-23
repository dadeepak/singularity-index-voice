"""Write the story, the regions, the answers and every ranking as plain HTML.

Search engines and AI crawlers mostly read pages without running scripts. The scripts then add charts, sound and tabs to
this same text, so readers and crawlers see one version.
"""
import json
import re
from html import escape

from .build import ROOT

SITE = "https://dadeepak.github.io/singularity-index-voice/"  # the address search engines should use, for every copy
REPO = "https://github.com/dadeepak/singularity-index-voice"
MONTHS = "January February March April May June July August September October November December".split()
TITLE = "Voice Singularity Index: is voice AI accelerating?"
ABOUT = ("One line for all of voice AI. It merges public data on research, chips, training, TTS and STT APIs, voice agents, price and accuracy, "
         "with benchmarks, regions and advice for leaders.")


def day(value):
    parts = value.split("-")
    return " ".join(([str(int(parts[2]))] if len(parts) > 2 else []) + [MONTHS[int(parts[1]) - 1], parts[0]])


def amount(value, unit):
    if value >= 1e12:
        power = len(f"{value:.0f}") - 1
        number = f"{value / 10 ** power:.1f} × 10" + str(power).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
    else:
        number = f"{value / 1e6:.4g} million" if value >= 1e6 else f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.3g}"
    return f"${number}{unit[1:]}" if unit.startswith("$") else f"{number}{unit}" if unit.startswith("%") else f"{number} {unit}".strip()


def tag(name, text, **attributes):
    extra = "".join(f' {k.rstrip("_").replace("_", "-")}="{escape(str(v))}"' for k, v in attributes.items())
    return f"<{name}{extra}>{text}</{name}>"


def link(text, url):
    return tag("a", escape(text), href=url)


def items(texts):
    return tag("ul", "".join(tag("li", escape(t)) for t in texts), class_="moves")


def chapter(story, name):
    return next(c for c in story["chapters"] if c["id"] == name)


def telling(c, heading="h3"):
    """One finding: headline, facts, what we make of it, sources. The charts are added by the scripts."""
    body = tag(heading, escape(c["title"])) + "".join(tag("p", escape(t)) for t in c["text"])
    advice = tag("p", tag("b", "Our reading:") + " " + escape(c["so"][0]), class_="so") if len(c["so"]) == 1 else ""
    return body + advice + tag("p", "Sources: " + ", ".join(link(n, u) for n, u in {n: dict(reversed(c["sources"]))[n] for n, _ in c["sources"]}.items()) + ".", class_="sources")


def findings(story):
    return "\n".join(f'<article class="finding" id="story-{name}" data-chapter="{name}"><div class="tell">{telling(chapter(story, name))}</div><div class="charts"></div></article>' for name in ("price", "able", "wait", "errors", "tokens"))


def measures(data):
    """Every measure in the index: two years ago, now, and who publishes it."""
    out = []
    for f in data["index"]["factors"]:
        for i, m in enumerate(f["measures"]):
            s = data["series"][m["id"]]
            end, last = data["index"]["months"][1], max(s["points"])
            first = max((p for p in s["points"] if p[:7] <= f"{int(end[:4]) - 2}{end[4:]}"), default=min(s["points"]))
            year = lambda period: day(period[:7]) if s["step"] in (0, 1) else period[:4]
            lead = tag("th", escape(f["name"]) + tag("small", f"{f['lift']:+.1f} points in two years"), scope="rowgroup", rowspan=len(f["measures"])) if i == 0 else ""
            out.append(tag("tr", lead + tag("td", link(s["title"], "#" + m["id"])) + tag("td", escape(amount(s["points"][first], s["unit"])) + tag("small", year(first))) + tag("td", escape(amount(s["points"][last], s["unit"])) + tag("small", year(last))) + tag("td", link(s["platform"], s["url"])), **({"class_": "first"} if i == 0 else {})))
    return "".join(out)


def rules(data):
    return "".join(tag("tr", tag("th", escape(r["place"]), scope="row") + tag("td", escape(r["status"])) + tag("td", escape(r["text"])) + tag("td", link(r["source"], r["url"]))) for r in data["regions"]["rules"])


def scoreboards(data):
    """Who is first where. Rankings we may not copy are linked to in the same table."""
    out = []
    for p in (p for p in data["platforms"] if p.get("open")):
        cells = "".join(tag("td", link("See its ranking", p["open"][k]) if k in p["open"] else "") for k in ("tts", "stt", "sts", "agents"))
        out.append(tag("tr", tag("th", link(p["name"], p["url"]), scope="row") + cells, class_="open"))
    for row in data["story"]["scoreboards"]:
        cells = "".join(tag("td", (link(c["name"], "#" + c["board"]) + tag("small", escape(c["what"]))) if c else "") for c in row["cells"])
        vendor = any(b.get("vendor") for b in data["boards"].values() if b["platform"] == row["platform"])
        out.append(tag("tr", tag("th", escape(row["platform"]) + (tag("small", "sells speech itself") if vendor else ""), scope="row") + cells))
    return "".join(out)


def region_table(data):
    rows = []
    for region in data["regions"]["regions"]:
        b = data["story"]["briefs"][region["id"]]
        grew = "".join(tag("td", f"{b['growth'][s]:.1f}×", style=f"--heat:{min(b['growth'][s], 10) / 10:.2f}", class_="heat") for s in ("agents", "tts", "stt"))
        share = f"{100 * b['share']:.0f}%" if b["share"] >= .01 else f"{100 * b['share']:.1f}%"
        rows.append(tag("tr", tag("th", tag("a", escape(region["name"]), href=f"#region-{region['id']}"), scope="row") + tag("td", share) + grew + tag("td", f"{b['lean']:.1f}×") + tag("td", f"{b['papers']:,}"), data_region=region["id"]))
    head = "".join(tag("th", t, scope="col") for t in ("Region", "Share of voice downloads", "Agent toolkits", "Text to speech", "Speech to text", "Lean towards voice", "Speech papers"))
    return f'<div class="scroll"><table id="region-table"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def regions(data):
    plan, out = data["regions"], []
    for region in plan["regions"]:
        key, brief = region["id"], data["story"]["briefs"][region["id"]]
        body = tag("h3", escape(f"{region['name']}: {region['said'].removeprefix('the ')}" if key not in ("world", "row") else region["name"])) + tag("p", escape(region["covers"]), class_="quiet")
        body += tag("div", "".join(tag("p", escape(t)) for t in brief["text"]) + tag("h4", "Our reading") + items(brief["so"]), class_="brief")
        side, used = "", [f for f in plan["facts"] if key in f["regions"]][:3]
        if used:
            side = tag("h4", "In use") + tag("ul", "".join(tag("li", f"<b>{escape(f['figure'])}</b> {escape(f['text'])} <small>{link(f['source'], f['url'])}, {day(f['date'])}</small>") for f in used), class_="known")
        out.append(f'<article class="region" id="region-{key}" data-region="{key}"><div class="tell">{body}{side}</div><div class="charts"></div></article>')
    return "\n".join(out)


def decisions(story):
    out = []
    for role in story["decisions"]:
        moves = "".join(tag("li", tag("h4", escape(title)) + tag("p", escape(why)) + (link("See the data", "#" + chart) if chart else "")) for title, why, chart in role["do"])
        out.append(tag("article", tag("h3", escape(role["name"])) + tag("ol", moves) + tag("p", tag("b", "Watch:") + " " + escape(role["watch"]), class_="watch"), class_="role", data_role=role["id"], id=f"for-{role['id']}"))
    return "\n".join(out)


def companies(data):
    return "".join(tag("li", f"<b>{escape(f['figure'])}</b><span>{escape(f['text'])}</span> <small>{link(f['source'], f['url'])}, {day(f['date'])}</small>") for f in data["reports"]["facts"] if f.get("company"))


def platforms(data):
    """Every publisher, how much of this site rests on it, and why some are only linked to."""
    lead, out = [b for b in data["boards"].values() if not b.get("group")], []
    for p in data["platforms"]:
        here = [b for b in lead if b["platform"] == p["name"]]
        shown = f"{len(here)} ranking{'s' if len(here) > 1 else ''}" + (". Run by a vendor that also competes" if any(b.get("vendor") for b in here) else "") if here else f"Link only. {escape(p['why'])}"
        out.append(tag("tr", tag("th", link(p["name"], p["url"]), scope="row") + tag("td", escape(p["measures"])) + tag("td", shown)))
    return "".join(out)


def notes(data):
    """Method note and licence for every measure in the index."""
    rows = []
    for f in data["index"]["factors"]:
        for m in f["measures"]:
            s = data["series"][m["id"]]
            rows.append(tag("tr", tag("th", link(s["title"], "index.html#" + m["id"]) + tag("small", escape(f["name"])), scope="row") + tag("td", escape(s["note"])) + tag("td", link(s["platform"], s["url"]))))
    return "".join(rows)


def structured(data):
    """What search engines read: the site and the dataset."""
    graph = [{"@type": "WebSite", "@id": SITE + "#site", "name": "Voice Singularity Index", "url": SITE, "description": ABOUT, "inLanguage": "en"},
             {"@type": "Dataset", "@id": SITE + "#data", "name": "Voice Singularity Index", "description": f"{ABOUT} {len(data['boards'])} rankings and {len(data['series'])} trends, each linked to its publisher.", "url": SITE,
              "dateModified": data["checked"], "isAccessibleForFree": True, "creator": {"@type": "Organization", "name": "Voice Singularity Index", "url": SITE}, "spatialCoverage": "Worldwide",
              "keywords": ["text to speech benchmark", "TTS latency", "TTS pricing", "speech to text benchmark", "word error rate", "speech to speech", "voice agents", "voice AI"],
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "digest.json"}, {"@type": "DataDownload", "encodingFormat": "text/html", "contentUrl": SITE + "rankings.html"}]}]
    text = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>'


def fill(text, name, content):
    new, found = re.subn(rf"(<!--{name}-->).*?(<!--/{name}-->)", lambda m: f"{m[1]}{content}{m[2]}", text, flags=re.S)
    if found != 1:
        raise ValueError(f"the page needs one {name} marker pair")
    return new


def rankings(data):
    parts, lead = [], ""
    for b in data["boards"].values():
        if b["section"] != lead:
            lead = b["section"]
            parts.append(tag("h2", escape(lead)))
        rows = "".join(tag("tr", tag("td", e["rank"]) + tag("td", escape(e["name"])) + tag("td", escape(e.get("maker") or "")) + tag("td", escape(amount(e["value"], b["unit"])))) for e in b["entries"])
        parts.append(f'<section id="{b["id"]}"><h3>{escape(b["title"])}</h3><p>{link(b["platform"], b["url"])}. {escape(b["metric"])}. {"Lower" if b["better"] == "lower" else "Higher"} is better. As of {day(b["as_of"])}. {escape(b["note"])}</p>'
                     f'<div class="scroll"><table><thead><tr><th scope="col">Rank</th><th scope="col">Model</th><th scope="col">Maker</th><th scope="col">Result</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    trend = "".join(tag("tr", tag("td", link(s["title"], s["url"])) + tag("td", escape(s["platform"])) + tag("td", escape(amount(s["points"][max(s["points"])], s["unit"]))) + tag("td", max(s["points"]))) for s in data["series"].values())
    title = "All voice AI rankings: TTS, STT, speech to speech and agents"
    about = f"Full tables for {len(data['boards'])} public voice AI rankings: latency, price, accuracy and task success. Checked {day(data['checked'])}."
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<meta name="claude:search" content="Plain tables of every voice AI ranking in the Voice Singularity Index: latency, price, accuracy and task success for text to speech, speech to text, speech to speech and voice agents.">
<meta name="description" content="{escape(about)}"><link rel="canonical" href="{SITE}rankings.html"><link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="stylesheet" href="style.css"></head>
<body class="plain-page"><header class="band field"><nav aria-label="Page"><a class="brand" href="index.html">Voice Singularity Index</a></nav><h1>Every ranking, in full</h1><p>{escape(about)} Each result belongs to the publisher named above its table.</p></header>
<main class="band">{"".join(parts)}<h2>Trends</h2><div class="scroll"><table><thead><tr><th scope="col">Trend</th><th scope="col">Source</th><th scope="col">Latest</th><th scope="col">Period</th></tr></thead><tbody>{trend}</tbody></table></div></main>
<footer class="band field"><p>Powered by Murf. {link("Report an error", REPO + "/issues")}</p></footer></body></html>
'''


def llms(data):
    story = data["story"]
    lines = ["# Voice Singularity Index", "", f"> {ABOUT}", "", f"Checked {day(data['checked'])}. Powered by Murf, which sells text to speech and speech to text and appears in some of these benchmarks. No Murf figure is a measure in the index.", "", "## Findings", ""]
    lines += [f"- {c['title'].rstrip('.')}. {' '.join(c['text'])}" for c in story["chapters"]]
    lines += ["", "## Pages", "", f"- [The index]({SITE}): the merged line, safety, benchmarks, regions and advice", f"- [About]({SITE}about.html): purpose, principles, method, limits and interests", f"- [Every ranking]({SITE}rankings.html): full tables with dates and sources", f"- [Monthly digest]({SITE}digest.md): what changed in the last 35 days", f"- [Digest as JSON]({SITE}digest.json)", "", "## Questions", ""]
    lines += [f"- **{a['q']}** {' '.join(a['text'])}" for a in story["answers"]]
    return "\n".join(lines) + "\n"


def head(title, about, path, extra=""):
    share = "".join(f'<meta property="og:{k}" content="{escape(v)}">' for k, v in (("type", "website"), ("site_name", "Voice Singularity Index"), ("title", title), ("description", about), ("url", SITE + path), ("image", SITE + "card.png"),
                                                                              ("image:width", "1200"), ("image:height", "630"), ("image:alt", "Voice Singularity Index: one line for all of voice AI")))
    return "\n".join([f"<title>{title}</title>", f'<meta name="description" content="{escape(about)}">', f'<link rel="canonical" href="{SITE}{path}">', share, '<meta name="twitter:card" content="summary_large_image">', *([extra] if extra else [])])


def write(data, folder=ROOT / "site"):
    story, line = data["story"], data["index"]
    index, safety = chapter(story, "index"), chapter(story, "safety")
    n = sum(len(f["measures"]) for f in line["factors"])
    lead = [b for b in data["boards"].values() if not b.get("group")]
    most = max({b["platform"] for b in lead}, key=lambda p: sum(b["platform"] == p for b in lead))
    checked = f"Checked {day(data['checked'])}. Cite as: Voice Singularity Index, {day(data['checked'])}, {link(SITE.removeprefix('https://').rstrip('/'), SITE)}."
    parts = {
        "index.html": {
            "head": head(TITLE, ABOUT, "", structured(data)), "title": escape(index["title"]), "finding": tag("p", escape(" ".join(index["text"][:2])), id="finding"),
            "read": escape(" ".join(index["text"][2:])), "moved": telling(chapter(story, "moved"), "h2"), "measures": measures(data),
            "safety": tag("h2", escape(safety["title"])) + "".join(tag("p", escape(t)) for t in safety["text"]) + tag("p", "Sources: " + ", ".join(link(a, u) for a, u in safety["sources"]) + ".", class_="sources"),
            "duties": "".join(tag("li", escape(t)) for t in safety["so"]), "rules": rules(data), "findings": findings(story), "scoreboards": scoreboards(data),
            "where": telling(chapter(story, "where"), "h2"), "region-table": region_table(data), "regions": regions(data), "decisions": decisions(story), "wrapped": companies(data), "checked": checked},
        "about.html": {
            "head": head("About the Voice Singularity Index: purpose, method and limits", "Why the Voice Singularity Index exists, what it asks of leaders, how the line is made, what it cannot show and who pays for it.", "about.html"),
            "count": f"{n} measures in {len(line['factors'])} factors", "notes": notes(data), "platforms": platforms(data), "checked": checked,
            "weight": f"{len(lead)} rankings from {len({b['platform'] for b in lead})} publishers are shown. {escape(most)} supplies {sum(b['platform'] == most for b in lead)} of them, more than anyone else, so no finding rests on {escape(most)} alone unless it says so. None of these rankings feeds the index, except the error rates in Hugging Face’s Open ASR Leaderboard."}}
    for name, content in parts.items():
        text = (folder / name).read_text(encoding="utf-8")
        for marker, html in content.items():
            text = fill(text, marker, html)
        (folder / name).write_text(text, encoding="utf-8")
    (folder / "rankings.html").write_text(rankings(data), encoding="utf-8")
    (folder / "llms.txt").write_text(llms(data), encoding="utf-8")
    (folder / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n", encoding="utf-8")
    pages = "".join(f"<url><loc>{SITE}{name}</loc><lastmod>{data['checked']}</lastmod></url>" for name in ("", "about.html", "rankings.html"))
    (folder / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{pages}</urlset>\n', encoding="utf-8")
