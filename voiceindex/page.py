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
TITLE = "Voice Singularity Index: TTS, STT and voice agent benchmarks"
ABOUT = ("Public benchmarks, prices, latency and adoption for text to speech, speech to text, speech to speech and voice agents, "
         "by region, with what it means for founders and leaders.")


def day(value):
    parts = value.split("-")
    return " ".join(([str(int(parts[2]))] if len(parts) > 2 else []) + [MONTHS[int(parts[1]) - 1], parts[0]])


def amount(value, unit):
    number = f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.4g}"
    return f"${number}{unit[1:]}" if unit.startswith("$") else f"{number}{unit}" if unit.startswith("%") else f"{number} {unit}".strip()


def tag(name, text, **attributes):
    extra = "".join(f' {k.rstrip("_").replace("_", "-")}="{escape(str(v))}"' for k, v in attributes.items())
    return f"<{name}{extra}>{text}</{name}>"


def link(text, url):
    return tag("a", escape(text), href=url)


def items(texts):
    return tag("ul", "".join(tag("li", escape(t)) for t in texts), class_="moves")


def chapters(story):
    out = []
    for i, c in enumerate(story["chapters"]):
        body = tag("h2", escape(c["title"])) + "".join(tag("p", escape(t)) for t in c["text"])
        body += tag("h3", "What to do") + items(c["so"]) + tag("p", "Sources: " + ", ".join(link(n, u) for n, u in c["sources"]) + ".", class_="sources")
        out.append(f'<section class="band chapter{" tint" if i % 2 else ""}" id="story-{c["id"]}" data-chapter="{c["id"]}"><div class="tell">{body}</div><div class="charts"></div></section>')
    return "\n".join(out)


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
        body += tag("div", "".join(tag("p", escape(t)) for t in brief["text"]) + tag("h4", "What to do") + items(brief["so"]), class_="brief")
        side = ""
        for title, rows, line in (("In use", [f for f in plan["facts"] if key in f["regions"]], lambda f: f"<b>{escape(f['figure'])}</b> {escape(f['text'])}"),
                                  ("Rules on AI voices", [r for r in plan["rules"] if key in r["regions"]], lambda r: f"<b>{escape(r['place'])}.</b> {escape(r['status'])}. {escape(r['text'])}")):
            if rows:
                side += tag("h4", title) + tag("ul", "".join(tag("li", line(r) + f" <small>{link(r['source'], r['url'])}, {day(r['date'])}</small>") for r in rows), class_="known")
        out.append(f'<article class="region" id="region-{key}" data-region="{key}"><div class="tell">{body}{side}</div><div class="charts"></div></article>')
    return "\n".join(out)


def decisions(story):
    out = []
    for role in story["decisions"]:
        moves = "".join(tag("li", tag("h4", escape(title)) + tag("p", escape(why)) + (link("See the data", "#" + chart) if chart else "")) for title, why, chart in role["do"])
        out.append(tag("article", tag("h3", escape(role["name"])) + tag("ol", moves) + tag("p", tag("b", "Watch:") + " " + escape(role["watch"]), class_="watch"), class_="role", data_role=role["id"], id=f"for-{role['id']}"))
    return "\n".join(out)


def answers(story):
    return "\n".join(f'<details id="q-{a["id"]}"><summary>{escape(a["q"])}</summary>{"".join(tag("p", escape(t)) for t in a["text"])}{link("See the data", "#" + a["chart"]) if a.get("chart") else ""}</details>' for a in story["answers"])


def facts(data, company):
    return "".join(tag("li", f"<b>{escape(f['figure'])}</b><span>{escape(f['text'])}</span> <small>{link(f['source'], f['url'])}, {day(f['date'])}</small>") for f in data["reports"]["facts"] if bool(f.get("company")) == company)


def platforms(data):
    lead, out = [b for b in data["boards"].values() if not b.get("group")], []
    for p in data["platforms"]:
        here = [b for b in lead if b["platform"] == p["name"]]
        shown = f"{len(here)} ranking{'s' if len(here) > 1 else ''}" + (". Run by a vendor that also competes" if any(b.get("vendor") for b in here) else "") if here else f"Link only. {escape(p['why'])}"
        out.append(tag("tr", tag("th", link(p["name"], p["url"]), scope="row") + tag("td", escape(p["measures"])) + tag("td", shown)))
    return "".join(out)


def structured(data):
    """What search engines read: the site, the dataset and the questions shown on the page."""
    faq = [{"@type": "Question", "name": a["q"], "acceptedAnswer": {"@type": "Answer", "text": " ".join(a["text"])}} for a in data["story"]["answers"]]
    graph = [{"@type": "WebSite", "@id": SITE + "#site", "name": "Voice Singularity Index", "url": SITE, "description": ABOUT, "inLanguage": "en"},
             {"@type": "Dataset", "@id": SITE + "#data", "name": "Voice Singularity Index", "description": f"{ABOUT} {len(data['boards'])} rankings and {len(data['series'])} trends, each linked to its publisher.", "url": SITE,
              "dateModified": data["checked"], "isAccessibleForFree": True, "creator": {"@type": "Organization", "name": "Voice Singularity Index", "url": SITE}, "spatialCoverage": "Worldwide",
              "keywords": ["text to speech benchmark", "TTS latency", "TTS pricing", "speech to text benchmark", "word error rate", "speech to speech", "voice agents", "voice AI"],
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "digest.json"}, {"@type": "DataDownload", "encodingFormat": "text/html", "contentUrl": SITE + "rankings.html"}]},
             {"@type": "FAQPage", "@id": SITE + "#questions", "mainEntity": faq}]
    text = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>'


def fill(text, name, content):
    new, found = re.subn(rf"(<!--{name}-->).*?(<!--/{name}-->)", lambda m: f"{m[1]}\n{content}\n{m[2]}", text, flags=re.S)
    if found != 1:
        raise ValueError(f"index.html needs one {name} marker pair")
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
    lines = ["# Voice Singularity Index", "", f"> {ABOUT}", "", f"Checked {day(data['checked'])}. Powered by Murf, which sells text to speech and speech to text and appears in some of these benchmarks.", "", "## Findings", ""]
    lines += [f"- {c['title'].rstrip('.')}. {' '.join(c['text'])}" for c in story["chapters"]]
    lines += ["", "## Pages", "", f"- [The index]({SITE}): the story, regions, decisions and charts", f"- [Every ranking]({SITE}rankings.html): full tables with dates and sources", f"- [Monthly digest]({SITE}digest.md): what changed in the last 35 days", f"- [Digest as JSON]({SITE}digest.json)", "", "## Questions", ""]
    lines += [f"- **{a['q']}** {' '.join(a['text'])}" for a in story["answers"]]
    return "\n".join(lines) + "\n"


def write(data, folder=ROOT / "site"):
    page = folder / "index.html"
    text = page.read_text(encoding="utf-8")
    story = data["story"]
    head = "\n".join([f"<title>{TITLE}</title>", f'<meta name="description" content="{escape(ABOUT)}">', f'<link rel="canonical" href="{SITE}">',
                      f'<meta property="og:type" content="website"><meta property="og:site_name" content="Voice Singularity Index"><meta property="og:title" content="{TITLE}"><meta property="og:description" content="{escape(ABOUT)}"><meta property="og:url" content="{SITE}"><meta property="og:image" content="{SITE}card.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Voice Singularity Index: where voice AI stands, and what to do next">',
                      '<meta name="twitter:card" content="summary_large_image">', structured(data)])
    hero = story["hero"]
    for name, content in (("head", head), ("headline", tag("p", escape(" ".join(story["headline"])), id="finding")),
                          ("figures", "".join(f"<div><dd>{escape(v)}</dd><dt>{escape(t)}</dt></div>" for v, t in story["figures"])),
                          ("hero", tag("figcaption", tag("b", "What 1,000 characters of speech cost, and how fast they start") + tag("span", escape(hero["text"])))), ("hero-note", tag("p", escape(hero["note"]), class_="hero-note")),
                          ("story", chapters(story)), ("region-table", region_table(data)), ("regions", regions(data)), ("decisions", decisions(story)), ("answers", answers(story)),
                          ("wrapped", facts(data, True)), ("facts", facts(data, False)), ("platforms", platforms(data)), ("checked", f"Checked {day(data['checked'])}. Cite as: Voice Singularity Index, {day(data['checked'])}, {link(SITE.removeprefix('https://').rstrip('/'), SITE)}.")):
        text = fill(text, name, content)
    page.write_text(text, encoding="utf-8")
    (folder / "rankings.html").write_text(rankings(data), encoding="utf-8")
    (folder / "llms.txt").write_text(llms(data), encoding="utf-8")
    (folder / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n", encoding="utf-8")
    pages = "".join(f"<url><loc>{SITE}{name}</loc><lastmod>{data['checked']}</lastmod></url>" for name in ("", "rankings.html"))
    (folder / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{pages}</urlset>\n', encoding="utf-8")
