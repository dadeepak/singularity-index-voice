# Voice Singularity Index

Is voice AI accelerating? This site merges 28 public measures into one line, for founders and leaders in text to speech, speech to text, speech to speech and voice agents. Below the line it asks whether protection keeps up, compares benchmarks from many publishers, covers nine regions and suggests what to do next. Every number links to its publisher. A narrator can read it aloud, and you can ask it questions.

`site/about.html` explains why the index exists, how the line is made, what it cannot show and who pays for it.

Open `site/index.html` in a browser. There is no build step and nothing to install.

Powered by [Murf](https://murf.ai). Murf also competes in some of these benchmarks. No Murf figure is a measure in the index, and Murf gets no special place in the story, regions or rankings. It is labelled in the chart of price and speed and has its own section at the end, which includes its weak results.

## Refresh the data

```bash
python3 refresh.py
```

This needs Python 3.10 or later and `git`, with no packages. To refresh some sources only, name them:

```bash
python3 refresh.py coval cekura_tts
```

If a source fails, its last good values stay on the site and the chart says "saved data". A refresh is refused for a chart if readings disappear, months are missing, a percentage passes 100, or every value jumps fivefold.

## Listen and ask

[Murf Falcon](https://murf.ai) reads the page aloud, and Murf Finch checks each recording against its script. To record what changed since the last refresh:

```bash
MURF_API_KEY=your-key python3 narrate.py
```

Typed questions work anywhere, because the answers are built from the data on the page. Spoken questions need a small server that keeps the key off the page:

```bash
MURF_API_KEY=your-key python3 serve.py
```

It listens on your own computer only. To offer spoken questions on a public site, host the same three `/api/` routes and put the address in `<meta name="voice-server">` in `site/index.html`. Add a limit on requests first, because every question uses your Murf credit.

## Files

| File | What it holds |
| --- | --- |
| `index.json` | The twelve factors and the measures in each |
| `registry.json` | One row for each trend chart |
| `boards.json` | One row for each benchmark, including figures entered by hand |
| `regions.json` | Region definitions, regional figures and rules on AI voices |
| `reports.json` | Figures from companies, investors and surveys, each with a date and source link |
| `platforms.json` | Every platform followed, including those that can only be linked to |
| `voiceindex/` | Collectors, checks, index, story, pages, digest and voice |
| `site/` | The published site |
| `SOURCES.md` | Where each source comes from, its limits, and what was left out |

A refresh writes `data.js`, `digest.md`, `digest.json`, `rankings.html`, `llms.txt`, `robots.txt` and `sitemap.xml` in `site/`, and the marked parts of `index.html` and `about.html`. `narrate.py` writes `voice.js` and `audio/`.

## How the index is made

`voiceindex/index.py` smooths each measure, scales it from its own low (0) to its own high (100), averages the monthly changes inside each factor and then across factors, and adds them up. It repeats the sum with one factor left out at a time, which gives the shaded band. A measure needs 24 months of history before it counts. To add one, put its id under a factor in `index.json`. `"log"` counts it in powers of ten, `"falls"` means less is better, and `"holds"` means that a record stands until someone beats it.

## How the story stays true

`voiceindex/story.py` builds every sentence from the data and tests each headline first. If the data stops supporting a headline, a neutral one replaces it and the refresh prints a warning. "Typical" always means the median.

## Publish

1. In the repository settings, open Pages and set the source to GitHub Actions.
2. Under Secrets and variables, then Actions, add a secret named `MURF_API_KEY`. Without it, passages that change lose their recording until someone runs `narrate.py`.
3. Merge to `main`. The workflow publishes the site, then refreshes it every Monday.

The address used for search engines is `SITE` in `voiceindex/page.py`. Change it if the site moves.

## Monthly digest

`site/digest.md` lists the findings, regions, new benchmark leaders and the largest trends. Point an agent at the published copy, using the prompt on the site.

## Tests

```bash
python3 -m unittest discover -s tests
```

```bash
node tests/site.test.js
```

The second test needs Playwright and Chromium.

## Credits

The index follows the method of Will DePue's [Singularity Index](https://singularity-index.org/), with changes described on the About page. Also inspired by Paras Chopra's [Singularity Index India](https://paraschopra.github.io/singularity-index-india/). The code here is written from scratch. The typeface is Instrument Sans, under the SIL Open Font License (`site/fonts/OFL.txt`). Benchmark results belong to their publishers.
