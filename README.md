# Voice Singularity Index

Is voice AI accelerating? This site tracks text to speech, speech to text, speech to speech and voice agents in one place: benchmarks from 11 platforms, developer activity, downloads, research, attention and adoption. Murf is marked on every benchmark, including the ones that do not list it.

Open `site/index.html` in a browser. There is no build step and nothing to install.

## Refresh the data

```bash
python3 refresh.py
```

This needs Python 3.10 or later and `git`, with no packages. To refresh some sources only, name them:

```bash
python3 refresh.py coval cekura_tts
```

If a source fails, its last good values stay on the site and the chart says "saved data". A refresh is refused for a chart if readings disappear, months are missing, a percentage passes 100, or every value jumps fivefold.

## Files

| File | What it holds |
| --- | --- |
| `registry.json` | One row for each trend chart |
| `boards.json` | One row for each benchmark, including figures entered by hand |
| `reports.json` | Adoption figures from founders, investors and surveys, each with a date and source link |
| `platforms.json` | Every platform followed, including those that can only be linked to |
| `voiceindex/` | Collectors, checks and the digest |
| `site/` | The published site. `data.js`, `digest.md` and `digest.json` are generated |
| `SOURCES.md` | Where each source comes from, its limits, and what was left out |

## Publish

1. In the repository settings, open Pages and set the source to GitHub Actions.
2. Merge to `main`. The workflow publishes the site, then refreshes it every Monday.

## Monthly digest

`site/digest.md` lists new benchmark leaders, every Murf rank change and the largest trends. Point an agent at the published copy, using the prompt on the site.

## Tests

```bash
python3 -m unittest discover -s tests
```

```bash
node tests/site.test.js
```

The second test needs Playwright and Chromium.

## Credits

Inspired by Will DePue's [Singularity Index](https://singularity-index.org/) and Paras Chopra's [Singularity Index India](https://paraschopra.github.io/singularity-index-india/). The code here is written from scratch. The typeface is Instrument Sans, under the SIL Open Font License (`site/fonts/OFL.txt`). Benchmark results belong to their publishers.
