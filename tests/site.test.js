// Opens the real page in Chromium: node tests/site.test.js
const { chromium } = require("playwright"), assert = require("node:assert"), path = require("node:path");
const page = "file://" + path.join(__dirname, "../site/index.html");
(async () => {
  const browser = await chromium.launch();
  for (const width of [1280, 720, 360]) {
    const tab = await browser.newPage({ viewport: { width, height: 800 } }), errors = [];
    tab.on("pageerror", e => errors.push(e.message)); tab.on("console", m => m.type() === "error" && errors.push(m.text()));
    await tab.goto(page);
    const total = await tab.evaluate(() => Object.keys(VOICE_DATA.series).length + Object.keys(VOICE_DATA.boards).length + VOICE_DATA.reports.series.length);
    assert.equal(await tab.locator(".card").count(), total);
    await tab.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 500) { scrollTo({ top: y, behavior: "instant" }); await new Promise(r => setTimeout(r, 25)); } });
    await tab.waitForTimeout(150);
    assert.equal(await tab.locator(".card .plot:empty").count(), 0, "every card draws");
    assert.equal(await tab.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, `no sideways scroll at ${width}`);
    // Every chart opens in full without an error.
    for (const id of await tab.evaluate(() => [...document.querySelectorAll(".card h3 a")].map(a => a.hash))) {
      await tab.evaluate(h => { location.hash = h; }, id);
      await tab.waitForFunction(h => document.querySelector("dialog").open && location.hash === h, id);
    }
    await tab.keyboard.press("Escape");
    await tab.waitForFunction(() => !document.querySelector("dialog").open && !location.hash);
    await tab.fill("#search", "murf");
    const found = await tab.locator(".card").count();
    assert.ok(found > 0 && found < total);
    await tab.fill("#search", "zzzz");
    assert.match(await tab.textContent("#count"), /No charts match/);
    assert.deepEqual(errors, []);
    await tab.close();
  }
  await browser.close();
  console.log("Page checks passed.");
})().catch(e => { console.error(e); process.exit(1); });
