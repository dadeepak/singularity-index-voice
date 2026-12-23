(() => {
  const { line, strip, rows, bars, gaps, multi, market, show, html, when, number, amount, at, hush } = Charts;
  const data = window.VOICE_DATA, story = data.story, $ = id => document.getElementById(id), all = (q, from = document) => [...from.querySelectorAll(q)];
  const SECTIONS = ["Text to speech", "Speech to text", "Speech to speech", "Voice agents", "Adoption", "Developers", "Research & attention"];
  const day = d => when(d, 1);

  const reported = data.reports.series.map(r => ({ ...r, step: 0, reported: true, platform: r.platform, points: Object.fromEntries(r.points.map(p => [p.date, p.value])), labels: Object.fromEntries(r.points.map(p => [p.date, p.source])), links: r.points }));
  const boards = Object.values(data.boards).map(b => ({ ...b, board: true }));
  const items = [...boards, ...reported, ...Object.values(data.series)];
  const byId = Object.fromEntries(items.map(i => [i.id, i]));
  const keysOf = s => Object.keys(s.points).sort();

  // The change over the last twelve months, or since the first reading if there are fewer.
  function change(s) {
    const keys = keysOf(s).filter(k => k !== s.provisional), end = keys.at(-1), year = keys.filter(k => at(end) - at(k) > .97).at(-1);
    const from = s.step === 0 || !year || at(end) - at(year) > 1.3 ? keys[0] : year, a = s.points[from], b = s.points[end];
    if (!a) return { end, value: b, text: `First reading ${when(from, s.step)}` };
    const ratio = b / a, points = s.unit.startsWith("%");
    const text = points ? `${b >= a ? "Up" : "Down"} ${number(Math.abs(b - a))} points` : ratio >= 3 ? `${number(ratio)} times the level` : ratio === 1 ? "No change" : `${ratio > 1 ? "Up" : "Down"} ${number(Math.abs(ratio - 1) * 100)}%`;
    return { end, value: b, ratio, text: text + ` since ${when(from, s.step)}` };
  }
  // Charts draw when they come near the screen.
  const waiting = new Map(), near = new IntersectionObserver(entries => { for (const e of entries) if (e.isIntersecting) { near.unobserve(e.target); waiting.get(e.target)?.(); waiting.delete(e.target); } }, { rootMargin: "600px" });
  const later = (element, paint) => { waiting.set(element, paint); near.observe(element); };
  function sheet(spec, paint = host => show(host, spec)) {
    const host = html("div", { class: "plot" }), link = spec.url || (spec.id || spec.ids?.[0] ? "#" + (spec.id || spec.ids[0]) : "");
    const figure = html("figure", { class: "sheet" }, html("figcaption", {}, html("b", {}, spec.title), spec.caption ? html("span", {}, spec.caption) : null), host, link ? html("a", { class: "more", href: link }, spec.url ? "Source" : "Every value and source") : null);
    later(host, () => paint(host));
    return figure;
  }
  // Text stays in the HTML. This adds a play button that marks each line as it is read.
  function speak(title, label, elements, lines = elements.map(e => e.textContent)) { title.prepend(Briefing.playButton(label, () => lines, () => elements)); }

  // ---- first screen
  market($("hero"), story.hero);
  const lead = boards.filter(b => !b.group), platforms = new Set(boards.map(b => b.platform));

  // ---- the story
  for (const c of story.chapters) {
    const section = document.querySelector(`[data-chapter="${c.id}"]`), side = section.querySelector(".charts"), title = section.querySelector("h2");
    if (c.charts.length) side.append(...c.charts.map(s => sheet(s))); else section.classList.add("words");
    if (c.calculator) side.append(calculator(c.calculator));
    speak(title, c.title, [title, ...all(".tell > p:not(.sources), .moves li", section)], [c.title, ...c.text, ...c.so]);
  }

  // ---- what a call costs
  function calculator(rates) {
    const fields = [["calls", "Calls a month", 10000, "1", "100"], ["minutes", "Minutes in a call", 3, "0.5", "0.5"], ["talk", "Share of the call the agent speaks, %", 50, "1", "5"], ["pace", "Characters spoken in a minute", 900, "1", "50"],
      ["tts", "Text to speech, $ per 1M characters", rates.tts[1], "0", "1"], ["stt", "Speech to text, $ per hour", rates.stt[1], "0", "0.05"], ["other", "Language model and phone line, $ per minute", 0, "0", "0.01"], ["s2s", "Speech to speech model, $ per minute", +rates.s2s[1].toFixed(3), "0", "0.005"], ["done", "Calls finished without a person, %", 60, "1", "5"]];
    const out = html("output", { id: "cost" }), value = id => Math.max(0, +$("cost-" + id).value || 0), money = v => "$" + (v < 1 ? v.toFixed(3) : v < 1000 ? v.toFixed(2) : Math.round(v).toLocaleString("en-US"));
    const form = html("form", { class: "sheet calculator" }, html("div", { class: "figcaption" }, html("b", {}, "What a finished call costs"), html("span", {}, "Change any number. Prices start at the typical list price, the rest at round figures of ours.")),
      html("div", { class: "inputs" }, ...fields.map(([id, label, v, min, step]) => html("label", {}, label, html("input", { id: "cost-" + id, type: "number", inputmode: "decimal", min, step, value: v })))), out, html("p", { class: "quiet" }, "Speech to speech prices usually include the thinking. A chain of parts needs a language model too, so add its cost above before you compare. Neither includes staff or set-up."));
    const work = () => {
      const chain = value("talk") / 100 * value("pace") * value("tts") / 1e6 + value("stt") / 60 + value("other"), one = value("s2s"), done = Math.max(.01, Math.min(1, value("done") / 100));
      out.replaceChildren(...[[value("other") ? "Chain of parts" : "Chain of parts, before its language model", chain], ["One speech model", one]].map(([name, minute]) => html("div", {}, html("b", {}, name), html("strong", {}, money(minute * value("minutes") / done)), html("span", {}, `for each finished call. ${money(minute)} a minute, ${money(minute * value("minutes") * value("calls"))} a month.`))));
    };
    form.addEventListener("input", work); form.addEventListener("submit", e => e.preventDefault()); queueMicrotask(work);
    return form;
  }

  // ---- tabs: every panel is in the HTML, and one shows at a time
  function tabs(bar, panels, name, reveal) {
    const buttons = panels.map(p => html("button", { "aria-pressed": "false" }, name(p))), pick = i => { Briefing.stop(); panels.forEach((p, k) => { p.hidden = k !== i; buttons[k].setAttribute("aria-pressed", String(k === i)); }); reveal?.(panels[i], i); };
    buttons.forEach((b, i) => b.addEventListener("click", () => pick(i)));
    bar.append(...buttons); pick(0);
    return pick;
  }

  // ---- regions
  const plan = data.regions, regionOf = id => plan.regions.find(r => r.id === id), TESTED = { world: "en es pt hi zh ko", amer: "en es pt", emea: "en es pt", apac: "hi zh ko en", anz: "en", apma: "hi zh ko en", row: "es pt" };
  const SPOKEN = { en: "English", es: "Spanish", pt: "Portuguese", hi: "Hindi", zh: "Mandarin", ko: "Korean" }, middle = list => { const s = [...list].sort((a, b) => a - b), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; };
  const panels = all("article.region"), drawn = new Set();
  const pickRegion = tabs($("region-tabs"), panels, p => regionOf(p.dataset.region).name, p => {
    const id = p.dataset.region, row = plan.rows[id], side = p.querySelector(".charts");
    all("#region-table tr[data-region]").forEach(r => r.classList.toggle("on", r.dataset.region === id));
    if (drawn.has(id)) return; drawn.add(id);
    const brief = story.briefs[id];
    speak(p.querySelector("h3"), regionOf(id).name, all(".brief p, .brief li", p), [...brief.text, ...brief.so]);
    side.append(sheet({ title: "Downloads, compared with a year ago", caption: `1 = level a year before ${when(plan.month, 1)}` }, host => multi(host, { lines: Briefing.regionLines(id), step: 1, unit: "×", height: 240 })),
      sheet({ title: "Where voice software is downloaded", caption: `${when(plan.month, 1)}, Python packages` }, host => bars(host, row.countries.map(c => [c.name, c.voice, `${number(c.voice)}, against ${number(c.before)} a year earlier`]))),
      sheet({ title: "Public speech models for every 10 million speakers", caption: "Largest languages in the region, by speakers. Hugging Face and Unicode CLDR." }, host => bars(host, row.languages.map(l => [l.name, l.per_10m, `${number(l.models)} models, ${number(l.speakers)} speakers`]))),
      TESTED[id] ? sheet({ title: "Voice agents by language", caption: "Tasks completed on τ³-Voice.", id: "tau-multi" }, host => gaps(host, { unit: "%", marks: ["Typical", "Best"], rows: TESTED[id].split(" ").map(l => { const e = data.boards["tau-multi-" + l].entries; return { id: "tau-multi-" + l, name: SPOKEN[l], from: middle(e.map(x => x.value)), to: e[0].value, detail: e[0].name }; }) }))
        : html("p", { class: "sheet quiet" }, "None of the voice agent tests here covers this region’s own languages yet."));
  });
  $("region-table").addEventListener("click", e => { const row = e.target.closest("tr[data-region]"); if (!row) return; e.preventDefault(); pickRegion(panels.findIndex(p => p.dataset.region === row.dataset.region)); $("region-tabs").scrollIntoView({ block: "start" }); });
  // The briefing shows the same table, with links that open the region.
  window.regionTable = () => { const copy = $("region-table").cloneNode(true); copy.removeAttribute("id"); const host = html("div", { class: "sheet scroll" }, copy); all("a", copy).forEach(a => { a.href = "#regions"; }); return host; };

  // ---- decisions
  tabs($("role-tabs"), all("article.role"), p => p.querySelector("h3").textContent);
  all("article.role").forEach((p, i) => { const r = story.decisions[i]; speak(p.querySelector("h3"), r.name, all("ol > li, .watch", p), [...r.do.map(([t, w]) => `${t}. ${w}`), r.watch]); });
  all("#answers details").forEach((d, i) => { const a = story.answers[i], marks = all("p", d); d.querySelector("summary").after(Briefing.playButton(a.q, () => a.text, () => marks)); });

  // ---- all charts
  const state = { section: "", platform: "", words: "", every: false }, FIRST = 12;
  const cards = items.map(item => {
    const title = html("h3", {}, html("a", { href: "#" + item.id }, item.title)), plot = html("div", { class: "plot" });
    const card = html("article", { class: "card" }, title);
    if (item.board) { card.append(html("small", {}, item.metric)); rows(plot, item, 5); plot.style.marginTop = 0; plot.style.paddingTop = 0; }
    else {
      const c = change(item);
      card.append(html("small", {}, item.scope), html("div", { class: "value" }, amount(c.value, item.unit), html("span", {}, ` ${item.unit.replace(/^(%|\$[BM]?)\s?/, "")}, ${when(c.end, item.step)}`)), html("div", { class: "change" }, c.text));
    }
    card.append(plot, html("div", { class: "foot" }, html("span", {}, item.platform + (item.vendor ? " (vendor run)" : "")), html("span", {}, data.failed[item.id] ? "saved data" : item.board ? day(item.as_of) : "")));
    const text = [item.title, item.section, item.platform, item.metric, item.scope, ...(item.entries || []).flatMap(e => [e.name, e.maker])].join(" ").toLowerCase();
    if (!item.board) later(card, () => line(plot, [{ name: item.title, points: item.points, color: "var(--one)" }], { height: 118, step: item.step, unit: item.unit, compact: true, gapsAllowed: !!item.gaps, labels: item.labels, frontier: item.id === "tau-frontier", ...(item.reported && { dots: true }) }));
    return { item, card, text };
  });
  function filter() {
    const words = state.words.toLowerCase().split(/\s+/).filter(Boolean);
    const shown = cards.filter(c => (!state.section || c.item.section === state.section) && (!state.platform || c.item.platform === state.platform) && words.every(w => c.text.includes(w)));
    const some = state.every ? shown : shown.slice(0, FIRST), hidden = shown.length - some.length;
    $("grid").replaceChildren(...some.map(c => c.card));
    $("more").hidden = !hidden; $("more").textContent = `Show ${hidden} more charts`;
    $("count").textContent = shown.length ? `${shown.length} of ${items.length} charts` : "No charts match. Clear the search or pick another section.";
  }
  $("more").addEventListener("click", () => { state.every = true; filter(); });
  const present = SECTIONS.filter(s => items.some(i => i.section === s));
  $("sections").append(...["", ...present].map(s => { const b = html("button", { "aria-pressed": String(!s) }, s || "All"); b.addEventListener("click", () => { state.section = s; [...$("sections").children].forEach(o => o.setAttribute("aria-pressed", String(o === b))); filter(); }); return b; }));
  $("platform").append(...[...new Set(items.map(i => i.platform))].sort((a, b) => a.localeCompare(b)).map(p => html("option", { value: p }, p)));
  $("platform").addEventListener("change", e => { state.platform = e.target.value; filter(); });
  $("search").addEventListener("input", e => { state.words = e.target.value; filter(); });
  $("charts-title").textContent = `All ${items.length} charts`;
  filter();

  // ---- Powered by Murf
  const rankOf = b => b.entries.find(e => e.murf), murfBoards = lead.filter(rankOf), listed = new Set(murfBoards.map(b => b.platform));
  const place = (b, m) => `${b.entries.filter(e => e.rank === m.rank).length > 1 ? "Joint " : ""}${m.rank} of ${b.entries.length}`;
  const first = murfBoards.filter(b => rankOf(b).rank === 1).length, low = murfBoards.filter(b => rankOf(b).rank > b.entries.length / 2).length;
  $("murf-intro").textContent = `Murf sells text to speech and speech to text, so it competes here too. It is listed in ${murfBoards.length} of the ${lead.length} benchmarks, from ${listed.size} of ${platforms.size} platforms. It is first or joint first in ${first} and in the bottom half of ${low}. Each dot is one model. Better is to the right.`;
  if (murfBoards.length) $("strips").append(html("div", { class: "axis-note" }, html("span", {}, "Benchmark"), html("span", {}, html("span", {}, "Worse"), html("span", {}, "Better")), html("span", {}, "Murf’s place")));
  for (const b of [...murfBoards].sort((p, q) => rankOf(p).rank / p.entries.length - rankOf(q).rank / q.entries.length)) {
    const m = rankOf(b), plot = html("span", { class: "plot" }), kin = boards.filter(o => o.group === b.id && rankOf(o)), top = kin.filter(o => rankOf(o).rank === 1).length;
    const button = html("button", { class: "strip", "aria-label": `${b.title}, ${b.platform}. ${m.name}: ${amount(m.value, b.unit)}, rank ${place(b, m)}` },
      html("span", {}, html("b", {}, b.title), html("small", {}, `${b.platform}, ${day(b.as_of)}`), kin.length ? html("small", {}, `First in ${top} of ${kin.length} other languages that list it`) : ""), plot,
      html("span", { class: "place" }, place(b, m), html("small", {}, `${m.name}, ${amount(m.value, b.unit)}`)));
    button.addEventListener("click", () => open(b.id));
    $("strips").append(button); strip(plot, b);
  }
  const without = boards.filter(b => !rankOf(b));
  $("absent").hidden = !without.length;
  $("absent").querySelector("summary").textContent = "Benchmarks that do not list Murf";
  $("absent").querySelector("ul").append(...without.map(b => html("li", {}, html("a", { href: "#" + b.id }, `${b.platform}: ${b.title}`), ` (${b.section.toLowerCase()})`)));

  // ---- one chart in full
  const dialog = $("chart"), body = $("dialog-body");
  function table(caption, head, lines) { return html("div", { class: "scroll" }, html("table", {}, html("caption", {}, caption), html("thead", {}, html("tr", {}, ...head.map(h => html("th", { scope: "col" }, h)))), html("tbody", {}, ...lines.map(l => html("tr", {}, ...l.map(c => c instanceof Node ? html("td", {}, c) : html("td", {}, String(c ?? "")))))))); }
  function csv(item) {
    const q = v => /[",\n]/.test(v ?? "") ? `"${String(v).replace(/"/g, '""')}"` : v ?? "";
    const lines = item.board ? [["rank", "name", "maker", "value", "unit", "low", "high", "as_of"], ...item.entries.map(e => [e.rank, e.name, e.maker, e.value, item.unit, e.lo, e.hi, item.as_of])] : [["period", "value", "unit", "source"], ...keysOf(item).map(k => [k, item.points[k], item.unit, item.links?.find(p => p.date === k)?.url || item.url])];
    return lines.map(l => l.map(q).join(",")).join("\n") + "\n";
  }
  function open(id) {
    const item = byId[id]; if (!item) return;
    $("dialog-title").textContent = item.title;
    const plot = html("div", { class: "plot" }), save = html("button", {}, "Copy data as CSV");
    const parts = [html("p", {}, item.board ? `${item.platform}. ${item.metric}. ${item.better === "lower" ? "Lower" : "Higher"} is better. Results as of ${day(item.as_of)}.` : `${change(item).text}. ${item.scope || item.platform}.`), plot];
    if (item.board) {
      rows(plot, item);
      if (item.vendor) parts.push(html("p", {}, `${item.platform} also competes in this ranking.`));
      if (item.baseline) parts.push(html("p", {}, `Bars start at ${item.baseline}, not zero.`));
      if (item.history.length > 1) parts.push(table("How the lead moved", ["Date", "Leader", "Value"], [...item.history].reverse().map(h => [day(h.date), h.leader, amount(h.leader_value, item.unit)])));
    } else line(plot, [{ name: item.title, points: item.points, color: "var(--one)" }], { height: 320, step: item.step, unit: item.unit, gapsAllowed: !!item.gaps, labels: item.labels, frontier: item.id === "tau-frontier", ...(item.reported && { dots: true }) });
    parts.push(html("div", { class: "actions" }, ...(item.url ? [html("a", { href: item.url }, `Source: ${item.platform}`)] : []), save), html("p", {}, [item.note, item.context].filter(Boolean).join(" ")));
    if (item.provisional) parts.push(html("p", {}, `${when(item.provisional, item.step)} is still being indexed.`));
    if (data.failed[id]) parts.push(html("p", {}, `The last check failed, so these are saved values from ${day(item.checked)}.`));
    if (!item.board) parts.push(table("Every reading", item.links ? ["Date", "Value", "Source"] : item.labels ? ["Date", "Value", "Model"] : ["Period", "Value"], keysOf(item).reverse().map(k => [when(k, item.step), item.unit.startsWith("$") || item.unit === "%" ? amount(item.points[k], item.unit) : item.points[k].toLocaleString("en-US"), ...(item.links ? [html("a", { href: item.links.find(p => p.date === k).url }, item.labels[k])] : item.labels ? [item.labels[k]] : [])])));
    body.replaceChildren(...parts);
    save.addEventListener("click", () => copy(csv(item), save));
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    if (location.hash !== "#" + id) history.pushState(null, "", "#" + id);
  }
  async function copy(text, button) {
    const label = button.dataset.label ||= button.textContent;
    try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Copy was blocked by the browser"; }
    setTimeout(() => { button.textContent = label; }, 1800);
  }
  const route = () => {
    const id = location.hash.slice(1), region = panels.findIndex(p => p.id === id), role = id.startsWith("for-") ? story.decisions.findIndex(d => "for-" + d.id === id) : -1;
    if (byId[id]) return open(id);
    if (dialog.open) dialog.close();
    if (region >= 0) { pickRegion(region); $("region-tabs").scrollIntoView(); }
    if (role >= 0) $("role-tabs").children[role].click();
  };
  $("close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });
  dialog.addEventListener("close", () => { hush(); if (byId[location.hash.slice(1)]) history.pushState(null, "", location.pathname + location.search); });
  addEventListener("hashchange", route); addEventListener("popstate", route);

  // ---- a launch button that follows the reader, once the first one is out of sight
  const float = document.querySelector(".float");
  const top = new IntersectionObserver(([e]) => { float.hidden = e.isIntersecting; }); top.observe(document.querySelector(".start"));

  // ---- agent prompt
  const home = location.protocol.startsWith("http") && !/claude/.test(location.hostname) ? new URL(".", location.href).href : "https://dadeepak.github.io/singularity-index-voice/";
  $("prompt").textContent = `On the 5th of every month, read ${home}digest.md\n\nI work on [text to speech / speech to text / speech to speech / voice agents] in [region].\nTell me in under 200 words:\n1. Which headline findings changed, and what that means for me.\n2. Which benchmarks I care about have a new leader, and by how much.\n3. The three developer, research or adoption trends that moved most.\n\nLink each point to its chart. Say if a source was stale. If nothing changed, say so in one line.`;
  $("copy-prompt").addEventListener("click", e => copy($("prompt").textContent, e.target));
  $("sources-line").append(`Sources: ${[...new Set(items.map(i => i.platform))].sort((a, b) => a.localeCompare(b)).join(", ")}.`);
  route();
})();
