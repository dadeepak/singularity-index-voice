// Opens the real page in Chromium: node tests/site.test.js
const { chromium } = require("playwright"), assert = require("node:assert"), path = require("node:path");
const file = name => "file://" + path.join(__dirname, "../site", name);

async function check(browser, width, scheme) {
  const tab = await browser.newPage({ viewport: { width, height: 800 }, colorScheme: scheme }), errors = [];
  tab.setDefaultTimeout(8000);
  tab.on("pageerror", e => errors.push(e.message)); tab.on("console", m => m.type() === "error" && errors.push(m.text()));
  await tab.goto(file("index.html"));
  // The line, its factors, and a play button and drawn charts for every finding.
  await tab.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { scrollTo({ top: y, behavior: "instant" }); await new Promise(r => setTimeout(r, 20)); } });
  await tab.waitForTimeout(150);
  assert.equal(await tab.locator("#factors button").count(), await tab.evaluate(() => VOICE_DATA.index.factors.length));
  const lines = await tab.locator("#line path").count();
  await tab.click("#factors button >> nth=3");
  assert.equal(await tab.locator("#line path").count(), lines + 1, "a factor is laid over the index");
  assert.ok(await tab.locator("#factor-note a").count());
  // Up to four factors at once, and every factor in the hint.
  for (const n of [0, 5, 7, 9]) await tab.click(`#factors button >> nth=${n}`);
  assert.equal(await tab.locator("#line path").count(), lines + 4, "four factors at most");
  assert.equal(await tab.locator('#factors button[aria-pressed="true"]').count(), 4);
  assert.match(await tab.textContent("#factor-note"), /4 at a time/);
  await tab.evaluate(() => document.querySelector("#line svg").scrollIntoView({ block: "center", behavior: "instant" }));
  await tab.waitForTimeout(100);
  const plot = await tab.locator("#line svg").first().boundingBox();
  for (const part of [.25, .9]) {
    await tab.mouse.move(plot.x + plot.width * part, plot.y + plot.height / 2);
    assert.equal(await tab.locator("#tip > div").count(), await tab.evaluate(() => VOICE_DATA.index.factors.length + 1), "the index and all its factors");
    const box = await tab.locator("#tip").boundingBox();
    assert.ok(box.x >= 0 && box.y >= 0 && box.x + box.width <= width && box.y + box.height <= 800, `the hint fits at ${width}`);
  }
  await tab.mouse.move(0, 0);
  await tab.click("#factor-note button");
  assert.equal(await tab.locator("#line path").count(), lines, "all cleared");
  assert.equal(await tab.locator("[data-chapter] .tell .play:not(.region *)").count(), await tab.evaluate(() => VOICE_DATA.story.chapters.length - 1), "every finding can be played");
  assert.equal(await tab.locator("#measures tbody tr:visible").count(), await tab.locator("#factors button").count());
  await tab.click("#every-measure");
  assert.equal(await tab.locator("#measures tbody tr:visible").count(), await tab.evaluate(() => VOICE_DATA.index.factors.flatMap(f => f.measures).length));
  assert.equal(await tab.evaluate(() => [...document.querySelectorAll(".sheet .plot, .card .plot")].filter(e => e.offsetParent && !e.childElementCount).length), 0, "every chart in view is drawn");
  assert.equal(await tab.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, `no sideways scroll at ${width}`);
  // Regions and roles: one at a time, all reachable.
  for (const kind of [".region", ".role"]) {
    const all = await tab.locator(kind).count();
    assert.ok(all >= 5 && await tab.locator(kind + ":visible").count() === 1, `${kind}: one of ${all} shows`);
  }
  for (const chip of await tab.locator("#regions .chips button, #decisions .chips button").all()) {
    await chip.click();
    assert.equal(await tab.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, `no sideways scroll after ${await chip.textContent()} at ${width}`);
  }
  // The library: closed, then twelve, then all of them, then a search.
  await tab.click("#library > summary");
  const total = await tab.evaluate(() => Object.keys(VOICE_DATA.series).length + Object.keys(VOICE_DATA.boards).length + VOICE_DATA.reports.series.length);
  assert.ok(await tab.locator("#grid .card").count() < total);
  await tab.click("#more");
  assert.equal(await tab.locator("#grid .card").count(), total);
  for (const id of await tab.evaluate(() => [...document.querySelectorAll("#grid .card h3 a")].map(a => a.hash))) {
    await tab.evaluate(h => { location.hash = h; }, id);
    await tab.waitForFunction(h => document.getElementById("chart").open && location.hash === h, id);
  }
  await tab.keyboard.press("Escape");
  await tab.waitForFunction(() => !document.getElementById("chart").open && !location.hash);
  await tab.fill("#search", "zzzz");
  assert.match(await tab.textContent("#count"), /No charts match/);
  // The briefing: every page of it, then a question.
  await tab.click(".launch >> nth=0");
  assert.ok(await tab.evaluate(() => document.getElementById("player").open));
  while (await tab.isEnabled("#player-next")) await tab.click("#player-next");
  await tab.keyboard.press("Escape");
  await tab.fill(".start input", "which text to speech is cheapest?"); await tab.keyboard.press("Enter");
  await tab.waitForFunction(() => /lowest list price/.test(document.getElementById("player-words").textContent));
  assert.deepEqual(errors, []);
  await tab.close();
}

async function answers(browser) {
  const tab = await browser.newPage(); await tab.goto(file("index.html"));
  const asked = { "who is the fastest tts": "fast-tts", "what is happening in europe": "region-emea", "middle east": "region-mena", "what about japan": "region-apac", "is it safe to let an agent run alone": "reliable", "what should a voice agent startup do": "do-agents", "background noise": "noise", "are deepfakes growing": "fakes", "jobs in call centres": "jobs", "2026 wrapped": "wrapped", "eu ai act": "rules", "who made this, murf?": "murf" };
  const got = await tab.evaluate(qs => qs.map(q => Briefing.answer(q).id || "none"), Object.keys(asked));
  assert.deepEqual(got, Object.values(asked));
  assert.ok(await tab.evaluate(() => Briefing.answer("weather in paris").none), "says so when it does not know");
  assert.match(await tab.evaluate(() => Briefing.answer("How does Deepgram do?").text.join(" ")), /Deepgram is listed in/);
  await tab.close();
}

// Without scripts, readers and search engines still get the whole story.
async function plain(browser) {
  const context = await browser.newContext({ javaScriptEnabled: false }), tab = await context.newPage();
  for (const [name, wanted] of [["index.html", /What to do next, by business/], ["about.html", /How the line is made/], ["rankings.html", /Falcon 2\.1/]]) {
    await tab.goto(file(name)); const text = await tab.locator("body").innerText();
    assert.match(text, wanted); assert.ok(text.length > 12000, `${name} has its text`);
  }
  assert.equal(await tab.goto(file("index.html")).then(() => tab.locator(".region:visible").count()), 9);
  await context.close();
}

(async () => {
  const browser = await chromium.launch();
  await Promise.all([check(browser, 1280, "light"), check(browser, 720, "dark"), check(browser, 360, "light"), answers(browser), plain(browser)]);
  await browser.close();
  console.log("Page checks passed.");
})().catch(e => { console.error(e); process.exit(1); });
