(() => {
  const { line, strip, rows, html, when, number, amount, at, hush } = Charts;
  const data = window.VOICE_DATA, $ = id => document.getElementById(id);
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

  // ---- first screen
  const frontier = data.series["tau-frontier"];
  if (frontier) {
    const k = keysOf(frontier), a = k[0], z = k.at(-1);
    $("finding").textContent = `The best voice agent on τ-voice finished ${Math.round(frontier.points[a])}% of simulated customer service tasks in ${when(a.slice(0, 7), 1)}. By ${when(z.slice(0, 7), 1)}, ${frontier.labels[z]} finished ${Math.round(frontier.points[z])}%.`;
    line($("hero"), [{ name: "Best score so far", points: frontier.points, color: "var(--on-field)" }], { height: 330, unit: "%", step: 0, labels: frontier.labels, frontier: true, max: 100, ink: "var(--on-field)", ring: "var(--field)", ends: true });
  }
  const topic = id => data.series[id]?.points, grew = id => { const p = topic(id), e = keysOf({ points: p }).at(-1); return p[e] / p["2024-12"]; };
  // Languages of one benchmark share a group, so they count once.
  const lead = boards.filter(b => !b.group), murfBoards = lead.filter(b => b.entries.some(e => e.murf));
  const platforms = new Set(boards.map(b => b.platform));
  const figures = [
    ["livekit-tts", s => ["TTS providers with a LiveKit plugin, " + when(keysOf(s).at(-1), 1), number(s.points[keysOf(s).at(-1)])]],
    ["us-tts", s => ["US developers on TTS projects since Q4 2024", number(grew("us-tts")) + "×"]],
  ].filter(([id]) => data.series[id]).map(([id, f]) => f(data.series[id]));
  const quick = data.boards["cekura-tts-ttfa"];
  if (quick) figures.push([`Fastest start of speech on Cekura, ${quick.entries[0].name}`, amount(quick.entries[0].value, quick.unit)]);
  figures.push([`Benchmarks from ${platforms.size} platforms`, lead.length]);
  $("figures").append(...figures.map(([label, value]) => html("div", {}, html("dd", {}, String(value)), html("dt", {}, label))));

  // ---- Murf
  const rankOf = b => b.entries.find(e => e.murf);
  const place = (b, m) => `${b.entries.filter(e => e.rank === m.rank).length > 1 ? "Joint " : ""}${m.rank} of ${b.entries.length}`;
  const listed = new Set(murfBoards.map(b => b.platform));
  const first = murfBoards.filter(b => rankOf(b).rank === 1).length, low = murfBoards.filter(b => rankOf(b).rank > b.entries.length / 2).length;
  $("murf-intro").textContent = `Murf appears in ${murfBoards.length} of the ${lead.length} benchmarks charted here, from ${listed.size} of ${platforms.size} platforms. It is first or joint first in ${first} and in the bottom half of ${low}. Each dot is one model. Better results sit to the right.`;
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

  // ---- developers
  const TOPICS = [["us-tts", "tts", "--one"], ["us-audio", "audio", "--two"], ["us-webrtc", "webrtc", "--three"], ["us-realtime", "realtime", "--four"]].filter(([id]) => topic(id));
  const index = p => Object.fromEntries(Object.entries(p).filter(([k]) => k >= "2024-12").map(([k, v]) => [k, v / p["2024-12"]]));
  if (TOPICS.length && topic("us-developers")) {
    const lines = [...TOPICS.map(([id, name, c]) => ({ name, points: index(topic(id)), color: `var(${c})` })), { name: "all GitHub", points: index(topic("us-developers")), color: "var(--soft)", dashed: true }];
    const end = l => l.points[keysOf(l).at(-1)];
    if (lines.slice(0, -1).every(l => end(l) > end(lines.at(-1)))) $("dev-title").textContent = "Voice projects are drawing developers faster than GitHub is growing";
    line($("overview"), lines, { height: 340, step: 3, ring: "var(--tint)", direct: innerWidth > 560, unit: "" });
    $("overview-legend").append(...lines.map(l => html("span", {}, html("i", { style: `border-color:${l.color};border-top-style:${l.dashed ? "dashed" : "solid"}` }), l.name)), html("span", {}, "1 = level in Q4 2024"));
  } else $("developers").hidden = true;

  // ---- reported figures
  $("facts").append(...data.reports.facts.map(f => html("li", {}, html("b", {}, f.figure), html("span", {}, f.text + " "), html("small", {}, html("a", { href: f.url }, f.source), `, ${day(f.date)}`))));
  $("reports").hidden = !data.reports.facts.length;

  // ---- platforms
  $("platforms").querySelector("tbody").append(...data.platforms.map(p => {
    const here = lead.filter(b => b.platform === p.name), listing = here.filter(rankOf).length;
    return html("tr", {}, html("th", { scope: "row" }, html("a", { href: p.url }, p.name)), html("td", {}, p.measures),
      html("td", {}, here.length ? `${here.length} ${here.length === 1 ? "ranking" : "rankings"}` : `Link only. ${p.why}`),
      html("td", {}, p.murf || (listing ? `Listed in ${listing} of ${here.length}` : "Not listed")));
  }));

  // ---- all charts
  const state = { section: "", platform: "", words: "" };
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
    return { item, card, plot, text, drawn: item.board };
  });
  const near = new IntersectionObserver(entries => {
    for (const e of entries) if (e.isIntersecting) {
      const c = cards.find(c => c.card === e.target); near.unobserve(e.target);
      if (!c.drawn) { c.drawn = true; line(c.plot, [{ name: c.item.title, points: c.item.points, color: "var(--one)" }], { height: 118, step: c.item.step, unit: c.item.unit, compact: true, gapsAllowed: !!c.item.gaps, labels: c.item.labels, frontier: c.item.id === "tau-frontier", ...(c.item.reported && { dots: true }) }); }
    }
  }, { rootMargin: "600px" });
  function filter() {
    const words = state.words.toLowerCase().split(/\s+/).filter(Boolean);
    const shown = cards.filter(c => (!state.section || c.item.section === state.section) && (!state.platform || c.item.platform === state.platform) && words.every(w => c.text.includes(w)));
    $("grid").replaceChildren(...shown.map(c => c.card)); shown.forEach(c => c.drawn || near.observe(c.card));
    $("count").textContent = shown.length ? `${shown.length} of ${items.length} charts` : "No charts match. Clear the search or pick another section.";
  }
  const present = SECTIONS.filter(s => items.some(i => i.section === s));
  $("sections").append(...["", ...present].map(s => { const b = html("button", { "aria-pressed": String(!s) }, s || "All"); b.addEventListener("click", () => { state.section = s; [...$("sections").children].forEach(o => o.setAttribute("aria-pressed", String(o === b))); filter(); }); return b; }));
  $("platform").append(...[...new Set(items.map(i => i.platform))].sort((a, b) => a.localeCompare(b)).map(p => html("option", { value: p }, p)));
  $("platform").addEventListener("change", e => { state.platform = e.target.value; filter(); });
  $("search").addEventListener("input", e => { state.words = e.target.value; filter(); });
  $("charts-title").textContent = `All ${items.length} charts`;
  filter();

  // ---- one chart in full
  const dialog = document.querySelector("dialog"), body = $("dialog-body");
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
      if (item.baseline) parts.push(html("p", {}, `Bars start at ${item.baseline}, not zero.`));
      if (item.history.length > 1) parts.push(table("How the ranking moved", ["Date", "Leader", "Value", "Murf"], [...item.history].reverse().map(h => [day(h.date), h.leader, amount(h.leader_value, item.unit), h.murf ? `${h.murf_rank} of ${h.n}` : "Not listed"])));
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
  const route = () => { const id = location.hash.slice(1); if (byId[id]) open(id); else if (dialog.open) dialog.close(); };
  $("close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });
  dialog.addEventListener("close", () => { hush(); if (byId[location.hash.slice(1)]) history.pushState(null, "", location.pathname + location.search); });
  addEventListener("hashchange", route); addEventListener("popstate", route);

  // ---- agent prompt and footer
  const home = location.protocol.startsWith("http") && !/claude/.test(location.hostname) ? new URL(".", location.href).href : "https://dadeepak.github.io/singularity-index-voice/";
  $("prompt").textContent = `On the 5th of every month, read ${home}digest.md\n\nTell me in under 200 words:\n1. Which voice benchmarks have a new leader, and by how much.\n2. Every place Murf moved up or down, or was added to a benchmark.\n3. The three developer, research or adoption trends that changed most.\n\nLink each point to its chart. Say if a source was stale. If nothing changed, say so in one line.`;
  $("copy-prompt").addEventListener("click", e => copy($("prompt").textContent, e.target));
  $("sources-line").append(`Sources: ${[...new Set(items.map(i => i.platform))].sort((a, b) => a.localeCompare(b)).join(", ")}.`);
  $("checked").textContent = `Checked ${day(data.checked)}.`;
  route();
})();
