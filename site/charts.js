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
    const line = html("div", { class: "row" + (entry.murf ? " murf" : "") }, html("span", { class: "n" }, String(entry.rank)), name, bar, html("span", { class: "v" }, amount(entry.value, board.unit)));
    line.addEventListener("pointermove", event => hint(event, amount(entry.value, board.unit), [`${entry.name}${entry.maker ? `, ${entry.maker}` : ""}`, ...(entry.lo != null ? [`Range ${amount(entry.lo, board.unit)} to ${amount(entry.hi, board.unit)}`] : []), ...(entry.detail ? [entry.detail] : [])]));
    line.addEventListener("pointerleave", hush);
    return line;
  }
  function rows(host, board, limit) {
    const shown = limit ? board.entries.slice(0, limit) : board.entries, list = html("div", { class: "rows" }, ...shown.map(e => row(board, e, !limit)));
    const murf = board.entries.find(e => e.murf);
    if (limit && murf && !shown.includes(murf)) { const extra = row(board, murf); extra.classList.add("gap"); extra.style.paddingTop = "7px"; list.append(extra); }
    if (!murf) list.append(html("div", { class: "missing" }, "Murf not listed"));
    host.append(list);
  }

  window.Charts = { line, strip, rows, html, when, number, amount, at, hush };
})();
