// Takes the pictures the instructions show, from the built page itself, with the made-up vote and the made-up map.
// No real results are in them, ever: the practice file, and examples/example_map.geojson.
//
//   python3 build.py && node tools/pictures.mjs      (needs Playwright: see package.json)
//   node tools/pictures.mjs some/folder              the same pictures into another folder, to look at, leaving docs/pictures/ alone
//
// What it writes into docs/pictures/:
//   start.png          the first screen (of the full page, the one the instructions say to open)
//   report.png         the practice file open, at the top of the page: the bar, how it was read, and the whole summary
//   pictures.png       the Pictures section
//   cards.png          the "Polls to check" section: the cards
//   poll.png           one poll opened
//   map.png            the Map section of the full page, with the made-up map (flat)
//   match.png          "How the map was matched", down to the foot of the page (the stamp there carries the clock, and is left out)
//   map3d.png          the 3D map
//   map3d-result.png   the 3D map showing the result of one question
// The two 3D pictures need a browser that will draw 3D with no graphics chip. Where it will not, the page falls back to the flat
// map, this tool says so, and the two files are left as they were.
import { chromium } from "playwright"; import path from "path"; import fs from "fs"; import os from "os"; import { fileURLToPath, pathToFileURL } from "url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), out = process.argv[2] ? path.resolve(process.argv[2]) : path.join(ROOT, "docs", "pictures"); fs.mkdirSync(out, {recursive: true});
const shown = path.relative(ROOT, out).split(path.sep).join("/") || ".";      // the folder as the messages name it
const W = 1100, H = 760;
const args = ["--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--ignore-gpu-blocklist"];    // 3D with no graphics chip, so the picture is the same on any computer
/* A copy of the browser that Playwright downloaded for another version of itself will do. */
function installed() {
  const cache = process.env.PLAYWRIGHT_BROWSERS_PATH || path.join(os.homedir(), process.platform === "darwin" ? "Library/Caches/ms-playwright" : process.platform === "win32" ? "AppData/Local/ms-playwright" : ".cache/ms-playwright");
  if (!fs.existsSync(cache)) return null;
  const find = (dir, depth) => { for (const e of fs.readdirSync(dir, {withFileTypes: true})) { const f = path.join(dir, e.name); if (e.isFile() && /^(chrome-headless-shell|headless_shell)(\.exe)?$/.test(e.name)) return f; if (e.isDirectory() && depth < 5) { const got = find(f, depth + 1); if (got) return got; } } return null; };
  for (const d of fs.readdirSync(cache).filter((d) => /^chromium_headless_shell-/.test(d)).sort().reverse()) { const got = find(path.join(cache, d), 0); if (got) return got; }
  return null;
}
let browser;
try { browser = await chromium.launch({args}); }
catch (e) { const exe = installed(); if (!exe) throw e; browser = await chromium.launch({args, executablePath: exe}); }

/* The page, open on the practice vote (and the made-up map, on the full page). */
async function open(file, withMap) {
  const ctx = await browser.newContext({viewport: {width: W, height: H}, deviceScaleFactor: 1.5, reducedMotion: "reduce", colorScheme: "light"}), page = await ctx.newPage();
  page.on("pageerror", (e) => { console.log("the page failed: " + e.message); process.exitCode = 1; });
  await page.goto(pathToFileURL(path.join(ROOT, file)).href);
  /* Nothing being worked out, no map file still to be read, and nothing drawn or moved for a few frames. */
  const still = async () => {
    await page.waitForFunction(() => document.getElementById("busy").hidden && !S.mapComing && (!S.pendingMap || !S.T), null, {timeout: 120000});
    await page.evaluate(() => new Promise((res) => { let n = 0, y = window.scrollY; const tick = () => { if (window.scrollY === y && document.getElementById("busy").hidden) n++; else { n = 0; y = window.scrollY; } if (n >= 6) res(); else requestAnimationFrame(tick); }; requestAnimationFrame(tick); }));
  };
  /* No picture may carry the clock (the time the file was read, in the stamp at the foot and under "what was read"): it would
     make the picture different on every run, and date the instructions. Where those words fall inside what is to be
     photographed, the picture is not taken and the tool fails. */
  const clockIn = (clip) => page.evaluate((clip) => {
    const when = typeof S !== "undefined" && S.src && !S.practice ? String(S.src.readAt || "") : ""; if (!when) return "";
    const box = clip ? {top: clip.y - window.scrollY, bottom: clip.y + clip.height - window.scrollY, left: clip.x, right: clip.x + clip.width} : {top: 0, bottom: window.innerHeight, left: 0, right: window.innerWidth};
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
    while ((n = walk.nextNode())) {
      const at = n.nodeValue.indexOf(when); if (at < 0) continue;
      const r = document.createRange(); r.setStart(n, at); r.setEnd(n, at + when.length);
      for (const b of r.getClientRects()) if (b.width > 0 && b.height > 0 && b.bottom > box.top && b.top < box.bottom && b.right > box.left && b.left < box.right) return n.nodeValue.trim();
    }
    return "";
  }, clip || null);
  const keep = async (name, opt) => {
    await still();
    const clock = await clockIn(opt && (opt.clip || (opt.fullPage ? {x: 0, y: 0, width: 1e6, height: 1e6} : null)));
    if (clock) { console.log("NOT written: " + shown + "/" + name + ".png would carry the time the file was read (“" + clock + "”)"); process.exitCode = 1; return; }
    await page.screenshot({path: path.join(out, name + ".png"), ...(opt || {})}); console.log("wrote " + shown + "/" + name + ".png");
  };
  /* One section as a reader sees it: under the bar, in a window tall enough to hold all of it. */
  const section = async (name, sec) => {
    await page.evaluate((s) => Page.go(s), sec); await still();
    const tall = await page.evaluate((s) => Math.ceil(document.getElementById("sec-" + s).getBoundingClientRect().height + document.getElementById("top").getBoundingClientRect().bottom + 24), sec);
    await page.setViewportSize({width: W, height: Math.max(H, Math.min(2600, tall))}); await still();
    await page.evaluate((s) => Page.go(s), sec);
    await keep(name);
    await page.setViewportSize({width: W, height: H}); await still();
  };
  if (!withMap) return {page, still, keep, section, close: () => ctx.close()};
  await page.setInputFiles("#file", [path.join(ROOT, "examples", "example_results.csv"), path.join(ROOT, "examples", "example_map.geojson")]);
  await page.waitForFunction(() => S.view === "page" && !!S.geo && document.getElementById("busy").hidden, null, {timeout: 120000});
  await still(); await page.evaluate(() => Page.drawAll()); await still();
  return {page, still, keep, section, close: () => ctx.close()};
}

// ---------- the full page: the first screen, as the instructions' reader meets it
let p = await open("snifftest.html");
await p.keep("start");
await p.close();

// ---------- the small page: the top of the page, the pictures, the cards, one poll opened
p = await open("snifftest-core.html");
await p.page.click("#practice");
await p.page.waitForFunction(() => S.view === "page" && document.getElementById("busy").hidden, null, {timeout: 120000});
await p.still(); await p.page.evaluate(() => { Page.drawAll(); window.scrollTo(0, 0); });
// the bar and the whole summary, and no further: the window would cut the first picture in half
{ const end = await p.page.evaluate(() => Math.ceil(document.getElementById("sec-summary").getBoundingClientRect().bottom + window.scrollY) + 16);
  await p.keep("report", {fullPage: true, clip: {x: 0, y: 0, width: W, height: end}}); }
await p.section("pictures", "pictures");
await p.section("cards", "polls");
await p.page.evaluate(() => { window.scrollTo(0, 0); openPoll(S.marks[0].u); }); await p.page.waitForSelector("#poll-dialog[open]");
await p.keep("poll");
await p.close();

// ---------- the full page, with the made-up map: the map, how it was matched, and the two 3D pictures
p = await open("snifftest.html", true);
await p.section("map", "map");
if (await p.page.locator("#map-how").count()) {
  await p.page.click("#map-how"); await p.page.waitForFunction(() => S.view === "join"); await p.page.evaluate(() => window.scrollTo(0, 0));
  // all of it, down to the foot of the page and no further: the stamp there carries the time the file was read
  const end = await p.page.evaluate(() => Math.floor(document.getElementById("foot").getBoundingClientRect().top + window.scrollY) - 1);
  await p.keep("match", {fullPage: true, clip: {x: 0, y: 0, width: W, height: end}});
  await p.page.click("#join-back"); await p.page.waitForFunction(() => S.view === "page"); await p.still();
  await p.page.evaluate(() => Page.drawAll()); await p.still();
} else console.log("“How the map was matched” is not on this page: " + shown + "/match.png was left as it was");
const three = async () => p.page.evaluate(() => { const cv = document.getElementById("map"); return !!(cv && cv._view && cv._view.three); });
await p.page.evaluate(() => Page.go("map")); await p.still();
if (await p.page.locator("#map-kind button[data-three='1']").count()) {
  await p.page.click("#map-kind button[data-three='1']");
  await p.page.waitForFunction(() => document.getElementById("busy").hidden && !!document.getElementById("map") && !!document.getElementById("map")._view, null, {timeout: 60000}); await p.still();
  if (await three()) {
    await p.section("map3d", "map");
    // the result of one question in 3D: block tops and sides in the colour scale, and the dark line at the share across all polls
    await p.page.click("#mode button[data-mode='vote']");
    await p.page.waitForFunction(() => document.getElementById("busy").hidden && !!document.getElementById("map") && !!document.getElementById("map")._view && S.mode === "vote", null, {timeout: 60000}); await p.still();
    // one step back, so that the tall blocks at the front corners are inside the picture
    if (await three()) { await p.page.click("#map-out"); await p.still(); }
    if (await three()) await p.section("map3d-result", "map"); else console.log("the browser stopped drawing 3D: " + shown + "/map3d-result.png was left as it was");
  } else console.log("this browser will not draw 3D on this computer, and the page fell back to the flat map: map3d.png and map3d-result.png in " + shown + " were left as they were");
} else console.log("the page offers no 3D map: map3d.png and map3d-result.png in " + shown + " were left as they were");
await p.close();
await browser.close();
