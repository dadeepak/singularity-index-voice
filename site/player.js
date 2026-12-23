// The briefing: a chapter at a time, read aloud by Murf Falcon where a clip exists. Murf Finch timed every word, so each one
// lights up as it is said. Everything was recorded in advance: nothing here calls a server.
(() => {
  const { html, show, hush } = Charts, data = window.VOICE_DATA, story = data.story, $ = id => document.getElementById(id);
  const clips = window.VOICE_CLIPS?.clips || {};

  // ---- sound. One audio element, so that a single tap unlocks it on phones.
  const audio = new Audio();
  let run = null, rate = 1;
  const voiced = lines => lines.length > 0 && lines.every(t => clips[t]);
  // The word being said is marked with a highlight, so the text itself, links and all, stays as it is.
  const lit = window.Highlight && window.CSS?.highlights ? new Highlight() : null;
  if (lit) CSS.highlights.set("said", lit);
  function wordsIn(element, text) {
    const nodes = [], walk = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let all = "", from = 0;
    while (walk.nextNode()) { nodes.push([all.length, walk.currentNode]); all += walk.currentNode.data; }
    const spot = at => { const [start, n] = nodes.findLast(([s]) => s <= at); return [n, at - start]; };
    return text.split(/\s+/).map(word => {
      const bare = word.replace(/[.,:;?!]+$/, ""), at = all.indexOf(bare, from);
      if (at < 0 || !bare) return null;
      from = at + bare.length;
      const range = new Range(); range.setStart(...spot(at)); range.setEnd(...(([n, o]) => [n, o + 1])(spot(from - 1)));
      return range;
    });
  }
  // `said` is the text in the element and the start of each of its words, where that is not the script itself.
  function follow(me, element, text, [words, starts] = [text, clips[text][2]]) {
    const ranges = element && lit && starts ? wordsIn(element, words) : null;
    let shown = -1;
    const tick = () => {
      if (run !== me || me.follows !== text) return;
      const i = starts.findLastIndex(s => s <= 100 * audio.currentTime + 4);
      if (i !== shown) { shown = i; lit.clear(); if (ranges[i]) lit.add(ranges[i]); }
      requestAnimationFrame(tick);
    };
    me.follows = text; lit?.clear();
    if (ranges) tick();
  }
  function stop() { if (!run) return; const old = run; run = null; audio.pause(); clearTimeout(old.wait); lit?.clear(); old.line?.(-1); old.state?.(false); }
  // Reads lines in order. `marks` holds the element of each line, `line(i)` says which one is being read, `state(on)` flips
  // the button, `done()` runs at the end.
  function read(lines, { from = 0, marks = [], said, line, state, done, fail } = {}) {
    stop();
    const me = run = { lines, i: from, line, state };
    state?.(true);
    const step = async () => {
      if (run !== me) return;
      if (me.i >= lines.length) { run = null; lit?.clear(); line?.(-1); state?.(false); done?.(); return; }
      line?.(me.i);
      try {
        audio.src = "audio/" + clips[lines[me.i]][0]; audio.playbackRate = rate; audio.preservesPitch = true;
        if (lines[me.i + 1]) new Audio("audio/" + clips[lines[me.i + 1]][0]).preload = "auto";
        follow(me, marks[me.i], lines[me.i], said);
        await audio.play();
      } catch (e) { if (run === me && e.name !== "AbortError") { stop(); fail?.(e.message); } }
    };
    audio.onended = () => { if (run === me) { me.i++; me.wait = setTimeout(step, 260 / rate); } };
    audio.onerror = () => { if (run === me && audio.src) { stop(); fail?.("That clip did not load."); } };
    step();
  }
  // A small play button for one passage on the page. It stays hidden unless every line has a voice.
  function playButton(label, lines, elements, said) {
    const button = html("button", { class: "play", "aria-label": `Listen: ${label}`, "aria-pressed": "false" });
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-pressed") === "true") return stop();
      const marks = elements();
      read(lines(), { marks, said, line: i => marks.forEach((m, k) => m?.classList.toggle("now", k === i)), state: on => button.setAttribute("aria-pressed", String(on)), fail: m => { button.title = m; } });
    });
    button.hidden = !voiced(lines());
    return button;
  }

  // ---- the briefing
  const box = $("player"), slides = [
    ...story.chapters.map(c => ({ id: c.id, title: c.title, lines: [...c.text, ...c.so], chapter: c })),
    { id: "decide", title: "What to do next", decide: true }];
  let slide = 0, role = 0;
  const spokenLines = s => s.decide ? decided().lines : [s.title, ...s.lines];
  const decided = () => { const r = story.decisions[role]; return { lines: [...r.do.map(([t, w]) => `${t}. ${w}`), r.watch], r }; };

  function paint() {
    hush();
    const s = slides[slide], words = $("player-words"), side = $("player-side");
    side.replaceChildren();
    $("player-progress").replaceChildren(...slides.map((p, i) => { const b = html("button", { "aria-label": p.title, "aria-current": String(i === slide) }, html("i", { style: `width:${i < slide ? 100 : 0}%` })); b.addEventListener("click", () => go(i, !!run)); return b; }));
    let lines, marks;
    if (s.decide) {
      const { lines: l, r } = decided(); lines = l; marks = lines.map((t, i) => html("p", { class: i === 3 ? "watch" : "" }, i === 3 ? html("b", {}, "Watch: ") : null, t));
      const chips = html("div", { class: "chips", role: "group", "aria-label": "Your business" }, ...story.decisions.map((d, i) => { const b = html("button", { "aria-pressed": String(i === role) }, d.name); b.addEventListener("click", () => { const on = !!run; stop(); role = i; paint(); if (on) play(); }); return b; }));
      words.replaceChildren(html("h2", {}, s.title), chips, ...marks);
      const id = r.do.map(d => d[2]).find(Boolean); if (id) side.append(card(chartOf(id)));
    } else {
      const head = html("h2", {}, s.title); lines = s.lines; marks = lines.map(t => { return html("p", { class: t === s.chapter.so[0] ? "todo" : "" }, t === s.chapter.so[0] ? html("b", {}, "Our reading: ") : null, t); });
      words.replaceChildren(head, ...marks);
      marks.unshift(head);
      if (s.chapter.charts.length) side.append(card(s.chapter.charts[0]));
      else side.append(window.regionTable(true));
    }
    s.marks = marks;
    marks.forEach((m, i) => m.addEventListener("click", () => { if (voiced(lines)) play(i); }));
    $("player-step").textContent = `${slide + 1} of ${slides.length}`;
    $("player-prev").disabled = !slide; $("player-next").disabled = slide === slides.length - 1;
    buttons(false);
    words.scrollTop = 0; box.scrollTop = 0;
  }
  const chartOf = id => { const b = data.boards[id] || data.series[id]; return { kind: "item", id, title: b.title, caption: `${b.platform}. ${b.metric || b.scope || ""}` }; };
  function card(spec) { const host = html("div", { class: "plot" }), c = html("figure", { class: "sheet" }, html("figcaption", {}, html("b", {}, spec.title), spec.caption ? html("span", {}, spec.caption) : null), host); show(host, spec); return c; }
  function regionLines(id) {
    const d = data.regions.rows[id].downloads, end = data.regions.month, from = `${end.slice(0, 4) - 1}${end.slice(4)}`;
    return [["stt", "Speech to text"], ["tts", "Text to speech"], ["agents", "Voice agents"], ["base", "Python in general"]].map(([k, name]) => ({ name, points: Object.fromEntries(Object.entries(d[k]).filter(([m]) => m >= from).map(([m, v]) => [m, v / d[k][from]])) }));
  }

  const current = () => spokenLines(slides[slide]);
  function buttons(on) {
    const able = voiced(current()), b = $("player-play");
    b.hidden = !able; b.setAttribute("aria-pressed", String(on)); b.setAttribute("aria-label", on ? "Pause" : "Play");
    $("player-rate").hidden = !able;
    $("player-credit").textContent = able ? "Read by Murf Falcon. Words timed by Murf Finch." : "";
  }
  function play(from = 0) {
    const lines = current(), marks = slides[slide].marks, bar = $("player-progress").children[slide].firstChild;
    if (!voiced(lines)) return;
    box.classList.add("reading");
    read(lines, { from, marks, state: on => { buttons(on); if (!on) box.classList.remove("reading"); }, fail: m => { $("player-note").textContent = m; },
      line: i => { marks.forEach((m, k) => m.classList.toggle("now", k === i)); if (i >= 0) { marks[i].scrollIntoView({ block: "nearest" }); bar.style.width = `${(i + 1) / lines.length * 100}%`; } },
      done: () => { if (slide < slides.length - 1) { slide++; paint(); play(); } } });
  }
  function go(to, on) { stop(); slide = Math.max(0, Math.min(slides.length - 1, to)); $("player-note").textContent = ""; paint(); if (on) play(); }
  function openAt(id, on) { const i = slides.findIndex(s => s.id === id); if (!box.open) box.showModal(); go(i < 0 ? 0 : i, on); $($("player-play").hidden ? "player-next" : "player-play").focus(); }

  $("player-prev").addEventListener("click", () => go(slide - 1, !!run));
  $("player-next").addEventListener("click", () => go(slide + 1, !!run));
  $("player-play").addEventListener("click", () => run ? (stop()) : play());
  $("player-rate").addEventListener("click", e => { rate = { 1: 1.25, 1.25: 1.5, 1.5: 1 }[rate]; audio.playbackRate = rate; e.currentTarget.textContent = `${rate}×`; });
  $("player-close").addEventListener("click", () => box.close());
  box.addEventListener("close", () => { stop(); hush(); });
  box.addEventListener("keydown", e => {
    if (e.key === "ArrowRight" && slide < slides.length - 1) go(slide + 1, !!run);
    else if (e.key === "ArrowLeft" && slide) go(slide - 1, !!run);
    else if (e.key === " " && !e.target.matches("button, a")) { e.preventDefault(); $("player-play").hidden || $("player-play").click(); }
  });
  // A link to a chart leaves the briefing.
  box.addEventListener("click", e => { if (e.target.closest("a[href^='#']")) box.close(); });

  // ---- the launch button says what it can do
  {
    const every = slides.flatMap(spokenLines), on = voiced(every), seconds = every.reduce((s, t) => s + (clips[t]?.[1] || t.length / 15), 0);
    document.querySelectorAll(".launch").forEach(b => { b.classList.toggle("sound", on); b.lastChild.textContent = on ? `Play the ${Math.round(seconds / 60)}-minute briefing` : "Open the briefing"; });
    document.querySelectorAll(".by-voice").forEach(e => { e.hidden = !on; });
  }
  document.querySelectorAll(".launch").forEach(b => b.addEventListener("click", () => openAt("index", voiced(spokenLines(slides[0])))));
  window.Briefing = { playButton, openAt, regionLines, stop };
})();
