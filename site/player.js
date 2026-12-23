// The briefing: a chapter at a time, read aloud by Murf Falcon where a clip exists, with questions at any point.
(() => {
  const { html, show, hush } = Charts, data = window.VOICE_DATA, story = data.story, $ = id => document.getElementById(id);
  const clips = window.VOICE_CLIPS?.clips || {};
  // The live voice server: this machine when the page comes from serve.py, or the address in the meta tag.
  const meta = document.querySelector('meta[name="voice-server"]')?.content, local = /^http:$/.test(location.protocol) && ["localhost", "127.0.0.1"].includes(location.hostname);
  const server = meta || (local ? location.origin : "");
  let live = false;

  // ---- sound. One audio element, so that a single tap unlocks it on phones.
  const audio = new Audio(), made = new Map();
  let run = null, rate = 1;
  const voiced = lines => lines.length > 0 && lines.every(t => clips[t] || live);
  async function source(text) {
    if (clips[text]) return "audio/" + clips[text][0];
    if (!made.has(text)) made.set(text, fetch(server + "/api/say", { method: "POST", body: JSON.stringify({ text }) }).then(r => r.ok ? r.blob() : r.json().then(e => { throw new Error(e.error); })).then(URL.createObjectURL));
    try { return await made.get(text); } catch (e) { made.delete(text); throw e; }
  }
  function stop() { if (!run) return; const old = run; run = null; audio.pause(); clearTimeout(old.wait); old.line?.(-1); old.state?.(false); }
  // Reads lines in order. `line(i)` marks the one being read, `state(on)` flips the button, `done()` runs at the end.
  function read(lines, { from = 0, line, state, done, fail } = {}) {
    stop();
    const me = run = { lines, i: from, line, state };
    state?.(true);
    const step = async () => {
      if (run !== me) return;
      if (me.i >= lines.length) { run = null; line?.(-1); state?.(false); done?.(); return; }
      line?.(me.i);
      try {
        const src = await source(lines[me.i]);
        if (run !== me) return;
        audio.src = src; audio.playbackRate = rate; audio.preservesPitch = true;
        if (lines[me.i + 1]) source(lines[me.i + 1]).then(s => { if (!s.startsWith("blob:")) new Audio(s).preload = "auto"; }).catch(() => {});
        await audio.play();
      } catch (e) { if (run === me && e.name !== "AbortError") { stop(); fail?.(e.message); } }
    };
    audio.onended = () => { if (run === me) { me.i++; me.wait = setTimeout(step, 260 / rate); } };
    audio.onerror = () => { if (run === me && audio.src) { stop(); fail?.("That clip did not load."); } };
    step();
  }
  // A small play button for one passage on the page. It stays hidden until every line has a voice.
  const small = [];
  function playButton(label, lines, elements) {
    const button = html("button", { class: "play", "aria-label": `Listen: ${label}`, "aria-pressed": "false" }), item = { button, lines };
    button.addEventListener("click", () => {
      if (button.getAttribute("aria-pressed") === "true") return stop();
      const list = item.lines(), marks = elements();
      read(list, { line: i => marks.forEach((m, k) => m?.classList.toggle("now", k === i)), state: on => button.setAttribute("aria-pressed", String(on)), fail: m => { button.title = m; } });
    });
    small.push(item); button.hidden = !voiced(lines());
    return button;
  }
  const refresh = () => { small.forEach(s => { s.button.hidden = !voiced(s.lines()); }); launch(); };

  // ---- answers
  const PHRASES = [[/text[- ]to[- ]speech/g, "tts"], [/speech[- ]to[- ]text|transcription|transcribe\w*/g, "stt"], [/speech[- ]to[- ]speech|voice[- ]to[- ]voice/g, "sts"], [/voice (ai )?agents?/g, "agent"], [/voice of india/g, "voi"]];
  const COMMON = new Set("a an and are as at be by can could do does for from give has have how i in is it me my of on or our show should so some tell than that the their them there these they this to us voice ai was we what when where which who why will with would you your about right now most many much any best good".split(" "));
  function words(text, keep) {
    let t = " " + text.toLowerCase().replace(/[’']s\b/g, "") + " ";
    for (const [from, to] of PHRASES) t = t.replace(from, ` ${to} `);
    return [...new Set(t.match(/[\p{L}\d]+/gu) || [])].filter(w => keep || !COMMON.has(w)).map(w => w.length > 4 ? w.replace(/(ies)$/, "y").replace(/(ing|est|er|ed|es|s)$/, "") : w.replace(/s$/, ""));
  }
  // A place named in the question decides between regions that overlap.
  const PLACES = [["anz", /austral|zealand/], ["mena", /middle east|gulf|uae|emirates|saudi|dubai|arab|egypt|israel/], ["amet", /africa|turk|nigeria|kenya/], ["emea", /europe|german|france|spain|britain|\buk\b/], ["apac", /asia|china|japan|korea|singapore|pacific/], ["amer", /america|\busa?\b|canada|brazil|mexico/]];
  const bank = story.answers.map(a => ({ ...a, bag: new Set(words(`${a.q} ${a.words}`)), title: new Set(words(a.q)) }));
  const weight = w => Math.log(1 + bank.length / (1 + bank.filter(a => a.bag.has(w)).length));
  const lead = Object.values(data.boards).filter(b => !b.group), makers = new Map();
  for (const b of lead) for (const e of b.entries) if (e.maker && e.maker !== "Cascade baseline" && e.maker.length > 2) makers.set(e.maker.toLowerCase(), e.maker);
  const joint = (b, e) => `${b.entries.filter(o => o.rank === e.rank).length > 1 ? "joint " : ""}${e.rank} of ${b.entries.length}`;

  function company(maker) {
    const places = lead.map(b => ({ b, e: b.entries.find(e => e.maker === maker) })).filter(p => p.e).sort((p, q) => p.e.rank / p.b.entries.length - q.e.rank / q.b.entries.length);
    const say = p => `${joint(p.b, p.e)} for ${p.b.title[0].toLowerCase() + p.b.title.slice(1)} on ${p.b.platform}, with ${p.e.name}`;
    return { q: `How does ${maker} do?`, chart: places[0].b.id, text: [`${maker} is listed in ${places.length} of the ${lead.length} benchmarks here.`, `Its best place is ${say(places[0])}.`, ...(places.length > 1 ? [`Its lowest is ${say(places.at(-1))}.`] : [])], also: places.slice(1, 5).map(p => p.b) };
  }
  function answer(question) {
    const asked = words(question), low = ` ${question.toLowerCase().replace(/[^\p{L}\d]+/gu, " ")} `;
    if (/ (murf|falcon|finch) /.test(low)) return bank.find(a => a.id === "murf");
    const named = [...makers].filter(([k]) => low.includes(` ${k.replace(/[^\p{L}\d]+/gu, " ")} `)).map(([, m]) => m);
    if (named.length) { const all = named.slice(0, 2).map(company); return all.length === 1 ? all[0] : { q: question, chart: all[0].chart, text: all.flatMap(a => a.text.slice(0, 2)), also: all.map(a => data.boards[a.chart]) }; }
    const total = asked.reduce((s, w) => s + weight(w), 0) || 1;
    const place = PLACES.find(([, names]) => names.test(low))?.[0];
    const scored = bank.map(a => ({ a, s: asked.reduce((s, w) => s + (a.title.has(w) ? 1.25 : a.bag.has(w) ? 1 : 0) * weight(w), 0) / total + (place && a.region === place ? .2 : 0) })).sort((p, q) => q.s - p.s);
    if (asked.length && scored[0].s >= .5) return scored[0].a;
    const all = [...Object.values(data.boards), ...Object.values(data.series)], hits = all.map(i => ({ i, s: words(`${i.title} ${i.section} ${i.platform} ${i.metric || ""}`).filter(w => asked.includes(w)).length })).filter(h => h.s).sort((p, q) => q.s - p.s).slice(0, 4).map(h => h.i);
    return { q: question, none: true, text: [hits.length ? "I have no prepared answer for that. These charts come closest." : "I have no answer for that. Try one of these questions."], also: hits };
  }

  // ---- the briefing
  const box = $("player"), slides = [
    { id: "intro", title: "Where voice AI stands", lines: story.headline, intro: true },
    ...story.chapters.map(c => ({ id: c.id, title: c.title, lines: [...c.text, c.so[0]], chapter: c })),
    { id: "decide", title: "What to do next", decide: true }];
  let slide = 0, role = 0, showing = null;  // showing: an answer in place of the slide
  const spokenLines = s => s.decide ? decided().lines : s.intro ? s.lines : [s.title, ...s.lines];
  const decided = () => { const r = story.decisions[role]; return { lines: [...r.do.map(([t, w]) => `${t}. ${w}`), r.watch], r }; };

  function paint() {
    hush();
    const s = slides[slide], words = $("player-words"), side = $("player-side");
    side.replaceChildren();
    $("player-progress").replaceChildren(...slides.map((p, i) => { const b = html("button", { "aria-label": p.title, "aria-current": String(i === slide && !showing) }, html("i", { style: `width:${i < slide ? 100 : 0}%` })); b.addEventListener("click", () => go(i, !!run)); return b; }));
    let lines, title, marks;
    if (showing) {
      title = showing.q; lines = showing.text; marks = lines.map(t => html("p", {}, t));
      const links = (showing.also || []).map(b => html("a", { href: "#" + b.id }, `${b.platform}: ${b.title}`));
      words.replaceChildren(html("h2", {}, title), ...marks, ...(links.length ? [html("div", { class: "links" }, ...links)] : []), html("button", { class: "back", id: "player-back" }, "Back to the briefing"));
      $("player-back").addEventListener("click", () => { stop(); showing = null; paint(); });
      if (showing.region) side.append(card({ title: "Python downloads, compared with a year ago", kind: "lines", step: 1, unit: "×", lines: regionLines(showing.region) }));
      else if (showing.chart) side.append(card(chartOf(showing.chart)));
      else side.append(suggestions());
      showing.marks = marks;
    } else if (s.decide) {
      const { lines: l, r } = decided(); lines = l; marks = lines.map((t, i) => html("p", { class: i === 3 ? "watch" : "" }, i === 3 ? html("b", {}, "Watch: ") : null, t));
      const chips = html("div", { class: "chips", role: "group", "aria-label": "Your business" }, ...story.decisions.map((d, i) => { const b = html("button", { "aria-pressed": String(i === role) }, d.name); b.addEventListener("click", () => { const on = !!run; stop(); role = i; paint(); if (on) play(); }); return b; }));
      words.replaceChildren(html("h2", {}, s.title), chips, ...marks);
      const id = r.do.map(d => d[2]).find(Boolean); if (id) side.append(card(chartOf(id)));
    } else {
      const head = html("h2", {}, s.title); lines = s.lines; marks = lines.map((t, i) => html("p", { class: s.chapter && i === lines.length - 1 ? "todo" : "" }, s.chapter && i === lines.length - 1 ? html("b", {}, "What to do: ") : null, t));
      words.replaceChildren(head, ...marks);
      if (!s.intro) marks.unshift(head);
      if (s.intro) side.append(html("dl", { class: "figures" }, ...story.figures.map(([v, t]) => html("div", {}, html("dd", {}, v), html("dt", {}, t)))));
      else if (s.chapter.charts.length) side.append(card(s.chapter.charts[0]));
      else side.append(window.regionTable(true));
    }
    s.marks = marks;
    marks.forEach((m, i) => m.addEventListener("click", () => { if (voiced(lines)) play(i); }));
    $("player-step").textContent = showing ? "Answer" : `${slide + 1} of ${slides.length}`;
    $("player-prev").disabled = !slide; $("player-next").disabled = slide === slides.length - 1;
    buttons(false);
    words.scrollTop = 0; box.scrollTop = 0;
  }
  const chartOf = id => { const b = data.boards[id] || data.series[id]; return { kind: "item", id, title: b.title, caption: `${b.platform}. ${b.metric || b.scope || ""}` }; };
  function card(spec) { const host = html("div", { class: "plot" }), c = html("figure", { class: "sheet" }, html("figcaption", {}, html("b", {}, spec.title), spec.caption ? html("span", {}, spec.caption) : null), host); show(host, spec); return c; }
  const suggestions = () => html("div", { class: "asks" }, html("b", {}, "People also ask"), ...["best-agent", "build", "cost", "languages", "do-agents", "region-apac"].map(id => bank.find(a => a.id === id)).filter(Boolean).map(a => { const b = html("button", {}, a.q); b.addEventListener("click", () => reply(a)); return b; }));
  function regionLines(id) {
    const d = data.regions.rows[id].downloads, end = data.regions.month, from = `${end.slice(0, 4) - 1}${end.slice(4)}`;
    return [["stt", "Speech to text"], ["tts", "Text to speech"], ["agents", "Voice agents"], ["base", "Python in general"]].map(([k, name]) => ({ name, points: Object.fromEntries(Object.entries(d[k]).filter(([m]) => m >= from).map(([m, v]) => [m, v / d[k][from]])) }));
  }

  const current = () => showing ? showing.text : spokenLines(slides[slide]);
  function buttons(on) {
    const able = voiced(current()), b = $("player-play");
    b.hidden = !able; b.setAttribute("aria-pressed", String(on)); b.setAttribute("aria-label", on ? "Pause" : "Play");
    $("player-rate").hidden = !able;
    $("player-credit").textContent = able ? "Read by Murf Falcon" + (live ? ". Questions heard by Murf Finch." : "") : "";
  }
  function play(from = 0) {
    const lines = current(), marks = (showing || slides[slide]).marks, bar = $("player-progress").children[slide]?.firstChild, answering = showing;
    if (!voiced(lines)) return;
    box.classList.add("reading");
    read(lines, { from, state: on => { buttons(on); if (!on) box.classList.remove("reading"); }, fail: m => { $("player-note").textContent = m; },
      line: i => { marks.forEach((m, k) => m.classList.toggle("now", k === i)); if (i >= 0) { marks[i].scrollIntoView({ block: "nearest" }); if (!answering) bar.style.width = `${(i + 1) / lines.length * 100}%`; } },
      done: () => { if (!answering && slide < slides.length - 1) { slide++; paint(); play(); } } });
  }
  function go(to, on) { stop(); showing = null; slide = Math.max(0, Math.min(slides.length - 1, to)); $("player-note").textContent = ""; paint(); if (on) play(); }
  function openAt(id, on) { const i = slides.findIndex(s => s.id === id); if (!box.open) box.showModal(); go(i < 0 ? 0 : i, on); $($("player-play").hidden ? "player-next" : "player-play").focus(); }
  function reply(a) { stop(); showing = { ...a }; $("player-note").textContent = ""; if (!box.open) box.showModal(); paint(); play(); }

  $("player-prev").addEventListener("click", () => go(slide - (showing ? 0 : 1), !!run));
  $("player-next").addEventListener("click", () => go(slide + 1, !!run));
  $("player-play").addEventListener("click", () => run ? (stop()) : play());
  $("player-rate").addEventListener("click", e => { rate = { 1: 1.25, 1.25: 1.5, 1.5: 1 }[rate]; audio.playbackRate = rate; e.currentTarget.textContent = `${rate}×`; });
  $("player-close").addEventListener("click", () => box.close());
  box.addEventListener("close", () => { stop(); hush(); hangUp(true); });
  box.addEventListener("keydown", e => {
    if (e.target.matches("input")) return;
    if (e.key === "ArrowRight" && slide < slides.length - 1) go(slide + 1, !!run);
    else if (e.key === "ArrowLeft" && slide) go(slide - 1, !!run);
    else if (e.key === " " && !e.target.matches("button, a")) { e.preventDefault(); $("player-play").hidden || $("player-play").click(); }
  });
  // A link to a chart leaves the briefing.
  box.addEventListener("click", e => { if (e.target.closest("a[href^='#']")) box.close(); });
  for (const form of document.querySelectorAll("form.ask")) form.addEventListener("submit", e => { e.preventDefault(); const q = form.elements.question.value.trim(); if (q) { form.elements.question.value = ""; form.elements.question.blur(); reply(answer(q)); } });

  // ---- spoken questions, through the live voice server
  let recorder = null, timer = 0;
  function hangUp(drop) { if (!recorder) return; recorder.dropped = drop; clearTimeout(timer); if (recorder.state !== "inactive") recorder.stop(); }
  function wav(samples, hz) {
    const v = new DataView(new ArrayBuffer(44 + samples.length * 2)), put = (o, t) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt()));
    put(0, "RIFF"); v.setUint32(4, 36 + samples.length * 2, true); put(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, hz, true); v.setUint32(28, hz * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); put(36, "data"); v.setUint32(40, samples.length * 2, true);
    samples.forEach((s, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 32767, true));
    return new Blob([v], { type: "audio/wav" });
  }
  async function listen(button) {
    if (recorder) return hangUp(false);
    stop();
    const note = $("player-note"); note.textContent = "";
    if (!box.open) { box.showModal(); paint(); }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true }), parts = [];
      recorder = new MediaRecorder(stream);
      recorder.ondataavailable = e => parts.push(e.data);
      recorder.onstop = async () => {
        const dropped = recorder.dropped; recorder = null; stream.getTracks().forEach(t => t.stop()); document.querySelectorAll(".mic").forEach(m => m.setAttribute("aria-pressed", "false"));
        if (dropped) return;
        note.textContent = "Working out what you said…";
        try {
          const context = new OfflineAudioContext(1, 1, 16000), sound = await context.decodeAudioData(await new Blob(parts).arrayBuffer());
          const answered = await fetch(server + "/api/hear", { method: "POST", body: wav(sound.getChannelData(0), 16000) }), said = await answered.json();
          if (!answered.ok) throw new Error(said.error);
          if (!said.text.trim()) throw new Error("I heard nothing. Try again, closer to the microphone.");
          reply({ ...answer(said.text), heard: said.text }); note.textContent = `You asked: “${said.text.trim()}”`;
        } catch (e) { note.textContent = e.message || "That did not work. Type the question instead."; }
      };
      recorder.start(); document.querySelectorAll(".mic").forEach(m => m.setAttribute("aria-pressed", "true"));
      note.textContent = "Listening. Press the microphone again when you finish."; timer = setTimeout(() => hangUp(false), 30000);
    } catch { recorder = null; note.textContent = "The microphone is not available. Type the question instead."; }
  }
  document.querySelectorAll(".mic").forEach(m => m.addEventListener("click", () => listen(m)));

  // ---- the launch button says what it can do
  function launch() {
    const every = slides.flatMap(spokenLines), on = voiced(every), seconds = every.reduce((s, t) => s + (clips[t]?.[1] || t.length / 15), 0);
    document.querySelectorAll(".launch").forEach(b => { b.classList.toggle("sound", on); b.lastChild.textContent = on ? `Play the ${Math.round(seconds / 60)}-minute briefing` : "Open the briefing"; });
    document.querySelectorAll(".by-voice").forEach(e => { e.hidden = !on; });
    if (box.open) buttons(!!run);
  }
  document.querySelectorAll(".launch").forEach(b => b.addEventListener("click", () => openAt("intro", voiced(spokenLines(slides[0])))));
  launch();
  if (server) fetch(server + "/api/voice").then(r => r.ok && r.json()).then(r => { live = !!r?.ready; if (live) { document.querySelectorAll(".mic").forEach(m => { m.hidden = false; }); refresh(); } }).catch(() => {});

  window.Briefing = { playButton, openAt, answer, regionLines, stop, refresh };
})();
