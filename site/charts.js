// Small SVG charts. Every label is set with textContent, never as markup.
(() => {
  const NS = "http://www.w3.org/2000/svg", MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  const tip = document.getElementById("tip");

  function node(tag, attributes = {}, text) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v);
    if (text != null) e.textContent = text;
    return e;
  }
  function html(tag, attributes = {}, ...children) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attributes)) e.setAttribute(k, v);
    e.append(...children.filter(c => c != null));
    return e;
  }

  // Periods are "2026-06" (the last month covered) or "2026-10-27".
  const at = period => { const [y, m, d = 15] = period.split("-").map(Number); return y + (m - 1) / 12 + (d - 1) / 372; };
  function when(period, step) {
    const [y, m, d] = period.split("-").map(Number);
    if (d) return `${d} ${MONTHS[m - 1]} ${y}`;
    return step === 12 ? `${y}` : step === 3 ? `Q${m / 3} ${y}` : `${MONTHS[m - 1]} ${y}`;
  }
  function number(v) {
    const a = Math.abs(v);
    if (a >= 1e9) return +(v / 1e9).toFixed(a >= 1e10 ? 1 : 2) + "B";
    if (a >= 1e6) return +(v / 1e6).toFixed(a >= 1e7 ? 1 : 2) + "M";
    if (a >= 1e4) return +(v / 1e3).toFixed(a >= 1e5 ? 0 : 1) + "K";
    if (a >= 100 || Number.isInteger(v)) return Math.round(v).toLocaleString("en-US");
    return String(+v.toFixed(a >= 10 ? 1 : 2));
  }
  function amount(v, unit) {
    if (unit?.startsWith("%")) return number(v) + "%";
    if (unit === "×") return number(+v.toFixed(1)) + "×";
    if (unit === "$B" || unit === "$M") return "$" + number(v) + unit[1];
    if (unit?.startsWith("$")) return "$" + (v < 100 ? v.toFixed(2) : number(v));
    return unit === "ms" || unit === "s" ? `${number(v)} ${unit}` : number(v);
  }
  function ticks(max, count = 4) {
    const raw = max / count, power = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find(s => s * power >= raw) * power;
    return Array.from({ length: Math.ceil(max / step - 1e-9) + 1 }, (_, i) => +(i * step).toPrecision(12));
  }

  function hint(event, title, lines) {
    (event.target.closest("dialog") || document.body).append(tip);
    tip.replaceChildren(html("b", {}, title), ...lines.map(l => html("div", {}, l)));
    tip.hidden = false;
    const box = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(innerWidth - box.width - 8, event.clientX + 14)) + "px";
    tip.style.top = (event.clientY - box.height - 14 < 8 ? event.clientY + 18 : event.clientY - box.height - 14) + "px";
  }
  const hush = () => { tip.hidden = true; };
  addEventListener("scroll", hush, { passive: true });

  // Redraw at the real width, so text never scales.
  const drawings = new WeakMap(), widths = new WeakMap();
  const resize = new ResizeObserver(entries => {
    for (const { target, contentRect } of entries) {
      const w = Math.round(contentRect.width);
      if (w && widths.get(target) !== w) { widths.set(target, w); drawings.get(target)(w); }
    }
  });
  function draw(host, paint) { drawings.set(host, paint); widths.delete(host); resize.observe(host); }

  // lines: [{ name, points, color, dashed, step }]
  function line(host, lines, { height = 260, unit = "", step = 1, gapsAllowed = false, compact = false, labels = {}, frontier = false, dots = frontier, max, ink = "var(--soft)", ring = "var(--card)", ends = false, direct = false } = {}) {
    draw(host, width => {
      const all = lines.flatMap(l => Object.entries(l.points)), xs = all.map(([p]) => at(p));
      const left = compact ? 2 : 50, right = direct ? 122 : compact ? 8 : 20, top = compact ? 8 : 24, bottom = compact ? 22 : 28;
      const x0 = Math.min(...xs), x1 = Math.max(...xs), rule = ticks(max || Math.max(...all.map(([, v]) => v)) || 1, compact ? 2 : 4), y1 = max || rule.at(-1);
      const X = v => left + (v - x0) / (x1 - x0 || 1) * (width - left - right), Y = v => height - bottom - v / y1 * (height - top - bottom);
      const svg = node("svg", { width, height, role: "img", "aria-label": lines.map(l => { const k = Object.keys(l.points).sort(); return `${l.name}: ${amount(l.points[k[0]], unit)} in ${when(k[0], step)}, ${amount(l.points[k.at(-1)], unit)} in ${when(k.at(-1), step)}`; }).join(". ") });
      for (const t of rule) if (t <= y1) {
        svg.append(node("line", { x1: left, x2: width - right, y1: Y(t), y2: Y(t), stroke: ink, "stroke-opacity": t ? .22 : .7 }));
        if (!compact) svg.append(node("text", { x: left - 8, y: Y(t) + 4, "text-anchor": "end" }, amount(t, unit)));
      }
      const ordered = Object.fromEntries(all.map(([p]) => [p, 1])), periods = Object.keys(ordered).sort();
      if (compact || periods.length < 4) {
        svg.append(node("text", { x: left, y: height - 4 }, when(periods[0], step)), node("text", { x: width - right, y: height - 4, "text-anchor": "end" }, when(periods.at(-1), step)));
      } else if (step === 3 && periods.length < 14) {
        let last = -99;
        for (const p of [...periods].reverse()) if (last < 0 || last - X(at(p)) > 74) { last = X(at(p)); if (last - 26 > 0) svg.append(node("text", { x: last, y: height - 6, "text-anchor": p === periods.at(-1) && !direct ? "end" : "middle" }, when(p, 3))); }
      } else if (x1 - x0 < (step ? 1.6 : 2.2)) {
        let last = -99;
        for (let v = Math.ceil(x0 * 12 - .01); v <= x1 * 12; v++) if (X(v / 12) - last > 62) { last = X(v / 12); svg.append(node("text", { x: last, y: height - 6, "text-anchor": last < left + 14 ? "start" : "middle" }, MONTHS[((v % 12) + 12) % 12] + (v % 12 === 0 ? ` ${v / 12}` : ""))); }
      } else {
        let last = -99;
        for (let v = Math.ceil(x0); v <= x1; v++) if (X(v) - last > 52) { last = X(v); svg.append(node("text", { x: last, y: height - 6, "text-anchor": "middle" }, v)); }
      }
      const places = [];
      for (const l of lines) {
        const keys = Object.keys(l.points).sort(); let d = "", before = null;
        for (const k of keys) {
          const x = X(at(k)), y = Y(l.points[k]), gap = before && gapsAllowed && at(k) - at(before) > (step + .6) / 12;
          d += !before || gap ? `M${x} ${y}` : frontier ? `H${x}V${y}` : `L${x} ${y}`;
          before = k;
        }
        svg.append(node("path", { d, fill: "none", stroke: l.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round", ...(l.dashed ? { "stroke-dasharray": "3 5" } : {}) }));
        if (gapsAllowed) keys.forEach((k, i) => {  // lone points between gaps still show
          const far = o => !o || Math.abs(at(o) - at(k)) > (step + .6) / 12;
          if (far(keys[i - 1]) && far(keys[i + 1])) svg.append(node("circle", { cx: X(at(k)), cy: Y(l.points[k]), r: 2.5, fill: l.color }));
        });
        for (const k of dots ? keys : [keys.at(-1)]) svg.append(node("circle", { cx: X(at(k)), cy: Y(l.points[k]), r: compact ? 4 : 5, fill: l.color, stroke: ring, "stroke-width": 2 }));
        const end = keys.at(-1);
        if (direct) places.push({ y: Y(l.points[end]), x: X(at(end)) + 10, text: `${l.short || l.name}`, value: amount(l.points[end], unit) });
        if (ends) for (const k of [keys[0], end]) {
          const x = X(at(k)), low = k === keys[0] || Y(l.points[k]) - 30 < 0;
          svg.append(node("text", { x: Math.min(x, width - right), y: Y(l.points[k]) + (low ? 30 : -12), "text-anchor": k === end ? "end" : "start", style: "font-size:22px;font-weight:650" }, amount(l.points[k], unit)));
        }
      }
      places.sort((a, b) => a.y - b.y).forEach((p, i) => { if (i && p.y - places[i - 1].y < 17) p.y = places[i - 1].y + 17; svg.append(node("text", { x: p.x, y: p.y + 4 }, `${p.text} ${p.value}`)); });

      const guide = node("line", { y1: top, y2: height - bottom, stroke: ink, "stroke-opacity": .7, visibility: "hidden" });
      svg.append(guide);
      svg.addEventListener("pointermove", event => {
        const px = event.clientX - svg.getBoundingClientRect().left;
        const near = periods.reduce((a, b) => Math.abs(X(at(b)) - px) < Math.abs(X(at(a)) - px) ? b : a), x = X(at(near));
        guide.setAttribute("x1", x); guide.setAttribute("x2", x); guide.setAttribute("visibility", "visible");
        const rows = lines.filter(l => near in l.points).map(l => [l.points[near], lines.length > 1 ? `${l.name}: ${amount(l.points[near], unit)}` : `${amount(l.points[near], unit)}${unit.length > 3 && !/[%$]/.test(unit) ? " " + unit : ""}`]).sort((a, b) => b[0] - a[0]).map(r => r[1]);
        hint(event, when(near, step), labels[near] ? [labels[near], ...rows] : rows);
      });
      svg.addEventListener("pointerleave", () => { guide.setAttribute("visibility", "hidden"); hush(); });
      host.replaceChildren(svg);
    });
  }

  // One row of dots on one benchmark's own scale. Better is always to the right.
  function strip(host, board) {
    draw(host, width => {
      const values = board.entries.map(e => e.value), log = board.better === "lower" && Math.min(...values) > 0 && Math.max(...values) / Math.min(...values) > 12;
      const f = log ? Math.log : v => v, a = f(Math.min(...values)), b = f(Math.max(...values));
      const X = v => { const s = (f(v) - a) / (b - a || 1); return 9 + (board.better === "lower" ? 1 - s : s) * (width - 18); };
      const svg = node("svg", { width, height: 34, "aria-hidden": "true" });
      svg.append(node("line", { x1: 0, x2: width, y1: 17, y2: 17, stroke: "var(--line)" }));
      for (const e of [...board.entries].sort((p, q) => !!p.murf - !!q.murf)) {
        const dot = node("circle", { cx: X(e.value), cy: 17, r: e.murf ? 8 : 5, fill: e.murf ? "var(--murf)" : "var(--rest)", stroke: "var(--bg)", "stroke-width": 1.5 });
        dot.addEventListener("pointermove", event => hint(event, amount(e.value, board.unit), [`${e.name}${e.maker ? `, ${e.maker}` : ""}`, `Rank ${e.rank} of ${board.entries.length}`]));
        dot.addEventListener("pointerleave", hush);
        svg.append(dot);
      }
      host.replaceChildren(svg);
    });
  }

  function row(board, entry, detail) {
    const values = board.entries.map(e => e.value), base = board.baseline || 0, top = Math.max(...values, ...board.entries.map(e => e.hi ?? 0));
    const place = v => Math.max(0, (v - base) / (top - base) * 100);
    const bar = html("span", { class: "bar" }, html("i", { style: `width:${place(entry.value)}%` }));
    if (detail && entry.lo != null && entry.hi != null) bar.append(html("u", { style: `left:${place(entry.lo)}%;width:${place(entry.hi) - place(entry.lo)}%` }));
    const name = html("span", { class: "name", title: entry.name }, entry.name);
    if (detail && entry.maker && !entry.name.startsWith(entry.maker)) name.append(html("small", {}, entry.maker));
    const line = html("div", { class: "row" }, html("span", { class: "n" }, String(entry.rank)), name, bar, html("span", { class: "v" }, amount(entry.value, board.unit)));
    line.addEventListener("pointermove", event => hint(event, amount(entry.value, board.unit), [`${entry.name}${entry.maker ? `, ${entry.maker}` : ""}`, ...(entry.lo != null ? [`Range ${amount(entry.lo, board.unit)} to ${amount(entry.hi, board.unit)}`] : []), ...(entry.detail ? [entry.detail] : [])]));
    line.addEventListener("pointerleave", hush);
    return line;
  }
  function rows(host, board, limit) {
    const shown = limit ? board.entries.slice(0, limit) : board.entries;
    host.append(html("div", { class: "rows" }, ...shown.map(e => row(board, e, !limit))));
  }
  const hover = (mark, title, lines) => { mark.addEventListener("pointermove", e => hint(e, title, lines)); mark.addEventListener("pointerleave", hush); return mark; };
  const key = (...pairs) => html("div", { class: "legend" }, ...pairs.map(([color, name]) => html("span", {}, html("i", { class: "dot", style: `background:${color}` }), name)));

  // Two marks on one line: typical and best, or repeat and single tries.
  function gaps(host, { rows: all, unit, marks }) {
    const top = unit === "%" ? 100 : Math.max(...all.map(r => Math.max(r.from, r.to))) * 1.04, place = v => v / top * 100;
    host.append(key(["var(--rest-dark)", marks[0]], ["var(--one)", marks[1]]));
    let group = "";
    for (const r of all) {
      if (r.group && r.group !== group) host.append(html("div", { class: "group" }, group = r.group));
      const a = Math.min(r.from, r.to), b = Math.max(r.from, r.to), say = v => unit === "s" && v < 1 ? `${Math.round(v * 1000)} ms` : amount(unit === "%" ? Math.round(v) : +v.toFixed(1), unit);
      host.append(hover(html("a", { class: "gap-row", href: "#" + r.id }, html("span", { class: "name" }, r.name),
        html("span", { class: "track" }, html("i", { style: `left:${place(a)}%;width:${place(b) - place(a)}%` }), html("b", { style: `left:${place(r.from)}%` }), html("b", { class: "best", style: `left:${place(r.to)}%` })),
        html("span", { class: "pair" }, html("span", {}, say(r.from)), html("strong", {}, say(r.to)))), r.name, [`${marks[0]}: ${say(r.from)}`, `${marks[1]}: ${say(r.to)}${r.detail ? `, ${r.detail}` : ""}`]));
    }
  }

  function columns(host, { sets }) {
    host.append(html("div", { class: "sets" }, ...sets.map(set => {
      const top = Math.max(...set.bars.map(b => b[1]));
      return html("div", {}, html("small", {}, set.name), html("div", { class: "bars" }, ...set.bars.map(([name, v], i) => html("div", {}, html("strong", {}, amount(v, set.unit)), html("i", { class: i === set.bars.length - 1 ? "last" : "", style: `height:${v / top * 130}px` }), html("span", {}, name)))));
    })));
  }

  function scatter(host, { points, x, y, xunit, yunit }) {
    draw(host, width => {
      const height = 290, left = 46, right = 16, top = 14, bottom = 46, xs = points.map(p => p.x), ys = points.map(p => p.y);
      const pad = (Math.max(...ys) - Math.min(...ys)) * .08, y0 = yunit === "%" ? 0 : Math.min(...ys) - pad, y1 = Math.max(...ys) + pad, x1 = Math.max(...xs) * 1.05;
      const X = v => left + v / x1 * (width - left - right), Y = v => height - bottom - (v - y0) / (y1 - y0) * (height - top - bottom);
      const svg = node("svg", { width, height, role: "img", "aria-label": `${points.length} services. ${x} against ${y}.` });
      const rule = ticks(y1 - y0, 4), first = Math.ceil(y0 / rule[1]) * rule[1];
      for (let v = first; v <= y1; v += rule[1]) svg.append(node("line", { x1: left, x2: width - right, y1: Y(v), y2: Y(v), stroke: "var(--line)" }), node("text", { x: left - 8, y: Y(v) + 4, "text-anchor": "end" }, amount(+v.toFixed(2), yunit)));
      for (const v of ticks(x1, width < 420 ? 4 : 6)) if (v <= x1) svg.append(node("text", { x: X(v), y: height - 26, "text-anchor": "middle" }, "$" + number(v)));
      svg.append(node("text", { x: width - right, y: height - 6, "text-anchor": "end" }, x));
      for (const p of points) svg.append(hover(node("circle", { cx: X(p.x), cy: Y(p.y), r: 6, fill: "var(--one)", "fill-opacity": .75, stroke: "var(--card)", "stroke-width": 1.5 }), p.name, [p.maker, amount(p.x, xunit), `${y}: ${amount(p.y, yunit)}`]));
      host.replaceChildren(html("div", { class: "y-title" }, y), svg);
    });
  }

  function types(host, { rows: all, unit }) {
    host.append(key(["var(--one)", all[0].groups[0].name], ["var(--two)", all[0].groups[1].name]));
    for (const r of all) {
      host.append(html("div", { class: "group" }, html("a", { href: "#" + r.id }, r.name)));
      r.groups.forEach((g, i) => {
        const best = g.values[0], track = html("span", { class: "track" });
        for (const [v, name] of g.values) track.append(hover(html("b", { class: i ? "two" : "best", style: `left:${v}%` }), name, [amount(v, unit), g.name]));
        host.append(html("div", { class: "gap-row" }, html("span", { class: "name" }, g.name), track, html("span", { class: "pair" }, html("strong", {}, `best ${Math.round(best[0])}${unit}`))));
      });
    }
    host.append(html("div", { class: "scale" }, html("span", {}), html("span", {}, html("span", {}, "0%"), html("span", {}, "50%"), html("span", {}, "100%")), html("span", {})));
  }

  function leaders(host, { rows: all, until }) {
    const a = at(all[0].date), z = at(until), days = (p, q) => Math.round((Date.parse(q) - Date.parse(p)) / 864e5);
    all.forEach((r, i) => {
      const end = all[i + 1]?.date || until, stay = days(r.date, end), span = stay < 14 ? `${stay} days` : `${Math.round(stay / 7)} weeks`;
      host.append(hover(html("div", { class: "gap-row lead-row" }, html("span", { class: "name" }, r.name), html("span", { class: "track" }, html("i", { class: i === all.length - 1 ? "last" : "", style: `left:${(at(r.date) - a) / (z - a) * 100}%;width:${(at(end) - at(r.date)) / (z - a) * 100}%` })),
        html("span", { class: "pair" }, html("strong", {}, i === all.length - 1 ? `${span} so far` : span))), r.name, [`${Math.round(r.value)}% of tasks`, `Took the lead on ${when(r.date, 1)}`]));
    });
    host.append(html("div", { class: "scale" }, html("span", {}), html("span", {}, html("span", {}, when(all[0].date.slice(0, 7), 1)), html("span", {}, when(until.slice(0, 7), 1))), html("span", {})));
  }

  // Bars for one plain list: [[name, value, note]].
  function bars(host, list, unit = "") {
    const top = Math.max(...list.map(l => l[1]));
    host.append(html("div", { class: "rows plain" }, ...list.map(([name, v, note]) => hover(html("div", { class: "row" }, html("span", { class: "name" }, name), html("span", { class: "bar" }, html("i", { style: `width:${v / top * 100}%` })), html("span", { class: "v" }, amount(v, unit))), name, [note || amount(v, unit)]))));
  }

  // The opening chart: price against speed, on the coral band. Known names are labelled where there is room.
  function market(host, { points, median }) {
    draw(host, width => {
      const height = width < 480 ? 330 : 380, left = 50, right = 14, top = 12, bottom = 44, log = Math.log10;
      const x0 = 10, x1 = 2500, y1 = Math.max(...points.map(p => p.price)) * 1.12;
      const X = v => left + (log(v) - log(x0)) / (log(x1) - log(x0)) * (width - left - right), Y = v => height - bottom - v / y1 * (height - top - bottom);
      const svg = node("svg", { width, height, role: "img", "aria-label": `Price and speed of ${points.length} text to speech services. ` + points.filter(p => p.label).map(p => `${p.maker} ${p.name}: $${p.price.toFixed(3)} per 1,000 characters, ${Math.round(p.ms)} ms`).join(". ") });
      for (const v of [0, .02, .04, .06, .08]) svg.append(node("line", { x1: left, x2: width - right, y1: Y(v), y2: Y(v), stroke: "var(--on-field)", "stroke-opacity": v ? .2 : .7 }), node("text", { x: left - 8, y: Y(v) + 4, "text-anchor": "end" }, "$" + v.toFixed(2)));
      for (const v of width < 480 ? [10, 100, 1000] : [10, 30, 100, 300, 1000]) svg.append(node("text", { x: X(v), y: height - 25, "text-anchor": v === 10 ? "start" : "middle" }, v < 1000 ? `${v} ms` : "1 s"));
      svg.append(node("text", { x: width - right, y: height - 6, "text-anchor": "end" }, "Time to first audio"));
      const boxes = points.map(p => ({ x: X(p.ms) - 7, y: Y(p.price) - 7, w: 14, h: 14 })), clash = b => b.x < left + 2 || b.x + b.w > width - 2 || b.y < 0 || b.y + b.h > height - bottom + 2 || boxes.some(o => b.x < o.x + o.w && o.x < b.x + b.w && b.y < o.y + o.h && o.y < b.y + b.h);
      const order = [...points].sort((a, b) => !!a.murf - !!b.murf);
      for (const p of order) {
        const c = node("circle", { cx: X(p.ms), cy: Y(p.price), r: p.murf ? 9 : 6, fill: p.murf ? "var(--mark)" : "var(--on-field)", "fill-opacity": p.murf ? 1 : .6, stroke: p.murf ? "var(--on-field)" : "var(--field)", "stroke-width": p.murf ? 3 : 1.5 });
        svg.append(hover(c, `${p.maker} ${p.name}`, [`$${p.price.toFixed(3)} per 1,000 characters`, `${Math.round(p.ms)} ms to first audio`]));
      }
      for (const p of order.filter(p => p.label).reverse()) {
        const text = p.murf ? `Murf ${p.name}` : p.maker.replace(/ \(.*/, "").replace("SpeechifyAI", "Speechify"), w = text.length * (p.murf ? 8.4 : 7) + 4, cx = X(p.ms), cy = Y(p.price), far = p.murf ? 14 : 10;
        const spots = [{ x: cx + far, y: cy - 8 }, { x: cx - far - w, y: cy - 8 }, { x: cx - w / 2, y: cy - far - 17 }, { x: cx - w / 2, y: cy + far }, { x: cx + 4, y: cy - far - 17 }, { x: cx - w - 4, y: cy - far - 17 }, { x: cx - w - 4, y: cy + far }].map(s => ({ ...s, w, h: 17 }));
        let spot = spots.find(s => !clash(s));
        if (!spot && p.murf) spot = { ...spots[3], y: cy + 10 };
        if (spot) { boxes.push(spot); svg.append(node("text", { x: spot.x + 2, y: spot.y + 13, style: `paint-order:stroke;stroke:var(--field);stroke-width:4px;${p.murf ? "font-size:16px;font-weight:700" : ""}` }, text)); }
      }
      host.replaceChildren(html("div", { class: "y-title" }, "Price per 1,000 characters"), svg);
    });
  }

  const PAINT = ["var(--one)", "var(--two)", "var(--three)", "var(--four)"];
  function multi(host, spec) {
    const lines = spec.lines.map((l, i) => ({ ...l, color: l.name === "Python in general" ? "var(--soft)" : PAINT[i], dashed: l.name === "Python in general" }));
    const plot = html("div", { class: "plot" });
    host.append(key(...lines.map(l => [l.color, l.name])), plot);
    line(plot, lines, { height: spec.height || 280, step: spec.step, unit: spec.unit });
  }

  // Draw any chart the story asks for. Board and series charts are looked up in the data.
  function show(host, spec) {
    const data = window.VOICE_DATA, board = data.boards[spec.id], series = data.series[spec.id];
    if (spec.kind === "lines") multi(host, spec);
    else if (spec.kind === "gaps") gaps(host, spec);
    else if (spec.kind === "columns") columns(host, spec);
    else if (spec.kind === "scatter") scatter(host, spec);
    else if (spec.kind === "types") types(host, spec);
    else if (spec.kind === "leaders") leaders(host, spec);
    else if (board) rows(host, board, spec.limit || 8);
    else if (series) line(host, [{ name: series.title, points: series.points, color: "var(--one)" }], { height: 280, step: series.step, unit: series.unit, gapsAllowed: !!series.gaps, labels: series.labels, frontier: spec.id === "tau-frontier" });
  }

  window.Charts = { line, strip, rows, bars, gaps, multi, market, show, html, when, number, amount, at, hush };
})();
