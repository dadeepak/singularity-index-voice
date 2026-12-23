# Working on this repository

- Never enter a number you have not read on the publisher's own page or file. Every hand-entered figure needs its date and link.
- Treat Murf like any other vendor. It is highlighted, never reordered, rounded up or left out where it does badly. If a benchmark does not list it, say so.
- Rank only within one benchmark. Do not average ranks or combine scores across benchmarks.
- Mark a benchmark run by a vendor that also competes in it with `"vendor": true`.
- `site/data.js`, `site/digest.md` and `site/digest.json` are generated. Change the definitions or collectors, then run `python3 refresh.py`.
- To add a trend, add a row to `registry.json`. To add a benchmark, add a row to `boards.json` and a reader to `voiceindex/boards.py`, or use `"source": "manual"` with `entries` and `as_of`.
- A new platform also needs a row in `platforms.json`. Read its terms first. If they bar copying or automated access, link to it and say why.
- Give the languages of one benchmark a shared `group`, so they count once.
- Python uses the standard library only. The site has no dependencies and must work when opened from disk.
- Run both test commands in `README.md` before you commit.
