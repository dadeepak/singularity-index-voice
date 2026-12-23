# Working on this repository

- Never enter a number you have not read on the publisher's own page or file. Every hand-entered figure needs its date and link.
- Murf powers this site. Treat it like any other vendor in the story, regions, decisions and rankings. Label it only in the chart of price and speed and in its own section at the end, and show its weak results and the benchmarks that do not list it there.
- Story sentences are built in `voiceindex/story.py`. Give every headline a condition and a neutral fallback. Do not type a figure into a sentence.
- Label advice as this site’s own reading, and mark company figures in `reports.json` with `"company": true`.
- The index in `index.json` merges changes over time in public measures. Keep Murf figures and vendor-run benchmarks out of it. A measure of use has to be counted against general growth and needs 24 months of history.
- Rank only within one benchmark. Do not average ranks or combine scores across benchmarks.
- Do not put "since 2000" in headings or the introduction. Lead with recent change. The long view belongs in the chart’s filter.
- Do not show Artificial Analysis scores or OpenRouter rankings. Their terms bar it without written consent. Link to them.
- Mark a benchmark run by a vendor that also competes in it with `"vendor": true`.
- `python3 refresh.py` writes `site/data.js`, the digests, `rankings.html`, `llms.txt`, `robots.txt`, `sitemap.xml` and everything between `<!--name-->` markers in `site/index.html` and `site/about.html`. Change the definitions or code, not those files. `python3 refresh.py manual` rebuilds them without fetching.
- If wording changes, run `python3 narrate.py`, which needs `MURF_API_KEY`. Never write the key into a file or send it to the browser.
- To add a trend, add a row to `registry.json`. To add a benchmark, add a row to `boards.json` and a reader to `voiceindex/boards.py`, or use `"source": "manual"` with `entries` and `as_of`.
- A new platform also needs a row in `platforms.json`. Read its terms first. If they bar copying or automated access, link to it and say why.
- Give the languages of one benchmark a shared `group`, so they count once.
- Python uses the standard library only. The site has no dependencies and must work when opened from disk.
- Run both test commands in `README.md` before you commit.
