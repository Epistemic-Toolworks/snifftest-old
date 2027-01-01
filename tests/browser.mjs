// The whole page, in real browsers, opened from a folder the way an office would open it.
//
//   node tests/browser.mjs                 every browser engine that is installed
//   node tests/browser.mjs chromium        one of chromium, firefox, webkit (edge: the Edge that is on the computer)
//   node tests/browser.mjs chromium -k slider     only the checks whose name has "slider" in it
//   SNIFFTEST_PAGES=some/folder node tests/browser.mjs     the two pages in another folder, not the ones beside this folder
//   SNIFFTEST_REAL="results.csv|results2.csv+areas.zip" node tests/browser.mjs -k "real file"
//                                          also open results files of your own (a map file after a +); nothing of theirs is printed
//
// Needs the developer tools in package.json (npm install; npx playwright install). The app itself needs none of this.
// Run python3 build.py first: the two built pages are what is tested.
//
// What it checks. The page is one scrolling page: a file goes straight to it, with no step to confirm. So: the first screen; the
// practice file and its 7 planted mistakes; files of other shapes; files that cannot be read (one plain message) and files the
// page must ask about (the "How it was read" screen); the cards (a bar never changes sides, and each has its number); the
// picture (expected against in the file: it holds what the check holds, all the questions together and each on its own, at every
// marking line); one poll in focus everywhere, and the stepper in the bar; the one filter; the summary (the headline with who
// wins, and the grid of marks) and the file (the totals as read, what was checked, its own problems); the map, flat, in 3D and full
// screen; the CSV; the four other kinds of vote; a dark page and a narrow window; the keyboard; the print report. Every check
// also holds the page to its rules: no request leaves, nothing in the console, nothing blocked by the page's own security rule,
// and none of the words the page never uses on screen.
//
// One outcome besides ok and NOT OK:
//   known   a defect in the page that is written down here with its steps. The check says "known" only where it saw that very
//           defect (the page did exactly what the steps say, in a browser the note names); it does not fail the run. Anything
//           else the same check sees, a different fault at the same place, a console error, a request, is NOT OK like any other check
//   ok ...  (a note says so when a known defect has gone, so the note can be removed)
// Only made-up files are used, and only made-up files are in this folder.
import { chromium, firefox, webkit } from "playwright";
import path from "path"; import fs from "fs"; import os from "os"; import { fileURLToPath, pathToFileURL } from "url";
import { createRequire } from "module";
const { shpOf, dbfOf, zipOf } = createRequire(import.meta.url)("./node/shapefile.js");

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const PAGES = process.env.SNIFFTEST_PAGES ? path.resolve(process.env.SNIFFTEST_PAGES) : ROOT;          // another folder's copies of the two pages can be tested instead
const CORE = pathToFileURL(path.join(PAGES, "snifftest-core.html")).href, FULL = pathToFileURL(path.join(PAGES, "snifftest.html")).href;   // a file address that is right on Windows too
const corpus = (n) => path.join(ROOT, "tests", "corpus", n), practiceCsv = path.join(ROOT, "examples", "example_results.csv"), exampleMap = path.join(ROOT, "examples", "example_map.geojson");
const args = process.argv.slice(2), only = args.includes("-k") ? args[args.indexOf("-k") + 1] : "", wanted = args.filter((a, i) => !a.startsWith("-") && args[i - 1] !== "-k");
const ENGINES = {chromium, firefox, webkit};
if (wanted.includes("edge")) ENGINES.edge = {launch: (o) => chromium.launch({...o, channel: "msedge"})};   // the Edge that is on the computer: asked for by name
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "snifftest-"));
const make = (name, bytes) => { const f = path.join(tmp, name); fs.mkdirSync(path.dirname(f), {recursive: true}); fs.writeFileSync(f, bytes); return f; };

// ---------- a very small test harness
const results = [];
const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${what || "values differ"}: got ${JSON.stringify(a)}, wanted ${JSON.stringify(b)}`); };
const ok = (v, what) => { if (!v) throw new Error(what || "not true"); };
const has = (text, part, what) => { if (!String(text).includes(part)) throw new Error(`${what || "text"}: ${JSON.stringify(String(text).slice(0, 200))} does not include ${JSON.stringify(part)}`); };
class Known extends Error {}
const known = (what) => { throw new Known(what); };

/* Words the page never puts on screen (app/words.js keeps to this; here it is held against what a browser really shows:
   the text of the page, of an open box, of a pointer's tip, and of every title, label and menu entry in view). Whole words only. */
const NEVER = "fraud\\w*|suspicious\\w*|irregular\\w*|anomal\\w*|flagged|exchanged|put right|corrected|fixed|errors?|predict(?:ion|ions|ed)|suggest\\w*|reported|another kind|out of line|median\\w*|robust\\w*|outliers?";

/* Words that only show when the code has let something slip (null, undefined, NaN, a wording key in square brackets), and the
   words the page never uses, in a piece of text. */
const wordsHold = (text, where) => {
  eq(text.match(/(^|[\s(“])(null|undefined|NaN)(?=[\s).,”:%]|$)|\[[a-z][a-z0-9_]+\]/gm), null, `words ${where} that the code let slip`);
  eq([...new Set((text.match(new RegExp("\\b(" + NEVER + ")\\b", "gi")) || []).map((w) => w.toLowerCase()))], [], `words ${where} that the page never uses`);
};

const contexts = [];
/* Opens the page in a fresh, offline browser context. o: {url, scheme, width, height, locale, init: a script run before the page's own}. */
async function open(browser, o = {}) {
  const ctx = await browser.newContext({viewport: {width: o.width || 1366, height: o.height || 768}, acceptDownloads: true, reducedMotion: "reduce", colorScheme: o.scheme || "light", ...(o.locale ? {locale: o.locale} : {})});
  contexts.push(ctx);
  const page = await ctx.newPage(), problems = [], requests = [];
  page.setDefaultTimeout(20000);
  page.on("console", (m) => { if (m.type() === "error") problems.push("console: " + m.text()); });
  page.on("pageerror", (e) => problems.push("error: " + e.message));
  page.on("request", (r) => { if (!r.url().startsWith("file://") && !r.url().startsWith("blob:") && !r.url().startsWith("data:")) requests.push(r.url()); });
  await page.addInitScript(() => {
    window.__violations = []; window.__printed = 0; window.__during = null; window.__moves = 0; window.__fs = 0; window.__carded = []; window.__cardWords = [];
    // what the page has left running: repeating timers not yet cleared, and background workers not yet stopped
    window.__ticking = new Set(); window.__workers = new Set();
    { const si = window.setInterval, ci = window.clearInterval; window.setInterval = (...a) => { const id = si(...a); window.__ticking.add(id); return id; }; window.clearInterval = (id) => { window.__ticking.delete(id); return ci(id); };
      if (window.Worker) { const Real = window.Worker; window.Worker = class extends Real { constructor(...a) { super(...a); window.__workers.add(this); } terminate() { window.__workers.delete(this); return super.terminate(); } }; } }
    document.addEventListener("securitypolicyviolation", (e) => window.__violations.push(e.violatedDirective + " " + e.blockedURI));
    // printing: counted, with the two events a real print sends, and a look at the page between them where a check asks for one
    window.print = () => {
      window.__printed++;
      window.dispatchEvent(new Event("beforeprint"));
      try { window.__during = window.__snap ? window.__snap() : null; } catch (e) { window.__during = {failed: String(e)}; }
      window.dispatchEvent(new Event("afterprint"));
    };
    window.confirm = () => true;
    // anything that moves the page under the pointer: a scroll, a new size, full screen coming or going, a new map canvas
    // (the last of them are kept, with their times, for the message of a check that fails on a click)
    window.__log = []; const t0 = performance.now(), bump = (what) => { window.__moves++; window.__log.push(Math.round(performance.now() - t0) + " " + what); if (window.__log.length > 40) window.__log.shift(); };
    window.addEventListener("scroll", () => bump("scroll " + Math.round(window.scrollY)), true); window.addEventListener("resize", () => bump("resize " + window.innerWidth + "x" + window.innerHeight));
    document.addEventListener("fullscreenchange", () => { window.__fs++; bump("full screen " + (document.fullscreenElement ? "on" : "off")); });
    document.addEventListener("pointerup", () => window.__log.push(Math.round(performance.now() - t0) + " click"), true);
    new MutationObserver((list) => { for (const m of list) { for (const n of m.addedNodes) if (n.nodeType === 1 && (n.id === "map" || n.id === "pcard" || (n.querySelector && n.querySelector("#map")))) { if (n.id === "pcard") { window.__carded.push(Number(n.dataset.u)); window.__cardWords.push([n.innerText || n.textContent, ...[...n.querySelectorAll("[title], [aria-label]")].map((x) => (x.getAttribute("title") || "") + " " + (x.getAttribute("aria-label") || ""))].join("\n")); } bump(n.id === "pcard" ? "card up" : "map drawn"); } for (const n of m.removedNodes) if (n.id === "pcard") window.__log.push(Math.round(performance.now() - t0) + " card away"); } }).observe(document, {childList: true, subtree: true});
  });
  if (o.init) await page.addInitScript(o.init);
  // a wait that runs out says what it was waiting for
  const wait = page.waitForFunction.bind(page);
  page.waitForFunction = (fn, ...rest) => wait(fn, ...rest).catch((e) => { throw new Error(`${String(e.message).split("\n")[0]} Waiting for: ${String(fn).replace(/\s+/g, " ").slice(0, 260)}`); });
  await page.goto(o.url || CORE);
  // every screen the page goes to is written down, so a check can say that no screen came between the file and the page
  await page.evaluate(() => { window.__views = []; const real = show; show = function (v) { window.__views.push(v); return real.apply(this, arguments); }; });
  // Chromium and Firefox are also cut off from the network outright. (WebKit's offline switch stops a page reading a file the
  // user has just chosen, so there the proof is the list of requests and the page's own security rule.)
  if (browser.browserType().name() !== "webkit") await ctx.setOffline(true);
  const view = () => page.evaluate(() => S.view);
  const views = () => page.evaluate(() => { const v = window.__views; window.__views = []; return v; });
  /* Words that only show when the code has let something slip (null, undefined, NaN, a wording key in square brackets), and the
     words the page never uses. Looked for at every state a check reaches. */
  const slips = async () => {
    wordsHold(await page.evaluate(() => {
      const shown = (x) => x.getClientRects().length > 0, parts = [document.body.innerText];
      for (const x of document.querySelectorAll("[title], [aria-label], [placeholder], [alt]")) if (shown(x)) for (const a of ["title", "aria-label", "placeholder", "alt"]) if (x.hasAttribute(a)) parts.push(x.getAttribute(a));
      for (const s of document.querySelectorAll("select")) if (shown(s)) for (const op of s.options) parts.push(op.textContent);
      return parts.join("\n");
    }), "on screen");
  };
  /* The page has stopped: nothing is being worked out and no map file is still to be read. (Functions, not text: the page's own
     security rule will not run text as code.) */
  // a wait that runs out says where the page was, which is what is wanted from a run on someone else's machine
  const stuck = (what) => async (e) => { const at = await page.evaluate(() => ({view: S.view, busy: !document.getElementById("busy").hidden, mapComing: !!S.mapComing, pendingMap: !!S.pendingMap, results: !!S.T, message: document.getElementById("msg").innerText.slice(0, 200)})).catch(() => null); throw new Error(`waited for ${what}: ${String(e.message).split("\n")[0]} The page was at ${JSON.stringify(at)}`); };
  const idle = async () => { await page.waitForFunction(() => document.getElementById("busy").hidden && !S.mapComing && (!S.pendingMap || !S.T), null, {timeout: 120000}).catch(stuck("the page to stop")); await slips(); };
  /* The one page is up, and has stopped. */
  const ready = async () => { await page.waitForFunction(() => document.getElementById("busy").hidden && !S.mapComing && (!S.pendingMap || !S.T) && S.view === "page", null, {timeout: 120000}).catch(stuck("the one page, and for it to stop")); await slips(); };
  /* Nothing has moved the page for a few frames: the moment a person could point at something. (A scroll puts a floating card
     away, and the page scrolls itself after a jump, a new map, or leaving full screen; a click sent before that ends is lost.) */
  const calm = () => page.evaluate(() => new Promise((res) => { let last = window.__moves, n = 0; const tick = () => { if (window.__moves === last && document.getElementById("busy").hidden) n++; else { n = 0; last = window.__moves; } if (n >= 4) res(); else requestAnimationFrame(tick); }; requestAnimationFrame(tick); }));
  const before = () => page.evaluate(() => { window.__before = S.reading; window.__geo = S.geo; window.__view = S.view; document.getElementById("msg").replaceChildren(); });
  const after = async () => { await page.waitForFunction(() => document.getElementById("busy").hidden && !S.mapComing && (!S.pendingMap || !S.T) && (S.reading !== window.__before || S.geo !== window.__geo || S.view !== window.__view || !!document.getElementById("err") || !!document.getElementById("notice")), null, {timeout: 120000}).catch(stuck("a file to be read, or turned away")); await slips(); };
  // a load is over when the page is idle again and either holds a new reading (or a new map) or says why it could not use the file
  const load = async (...files) => { await before(); await page.setInputFiles("#file", files); await after(); };
  // files dropped on the window, whatever screen is showing (where a browser will not build a drop, they are handed to the same function the drop calls)
  const drop = async (...files) => {
    await before();
    await page.evaluate((data) => {
      const made = data.map((d) => new File([Uint8Array.from(atob(d.b64), (c) => c.charCodeAt(0))], d.name));
      try { const dt = new DataTransfer(); for (const f of made) dt.items.add(f); document.dispatchEvent(new DragEvent("drop", {dataTransfer: dt, bubbles: true, cancelable: true})); }
      catch (e) { takeFiles(made); }
    }, files.map((f) => ({name: path.basename(f), b64: fs.readFileSync(f).toString("base64")})));
    await after();
  };
  /* Every section drawn (the page draws a section when it comes into view). */
  const all = async () => { await page.evaluate(() => Page.drawAll()); await slips(); };
  /* To a section, by its own jump, and still. */
  const go = async (name) => { await page.evaluate((n) => Page.go(n), name); await calm(); await slips(); };
  /* An element brought to the middle of the window, and still. */
  const into = async (sel) => { await page.evaluate((s) => document.querySelector(s).scrollIntoView({block: "center"}), sel); await calm(); };
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
  const shown = (sel) => page.evaluate((s) => [...document.querySelectorAll(s)].filter((x) => x.getClientRects().length > 0 && !x.disabled).map((x) => x.id || x.textContent.trim().slice(0, 24)), sel);
  /* The computer's own box for choosing a file, opened by act(). The browser is told to hand the box over before anything is
     pressed: asked for in the same breath as the press, the press can win, and the box then opens where no test can see it. */
  const chooser = async (act) => { const got = page.waitForEvent("filechooser"); got.catch(() => {}); await page.evaluate(() => 0); await act(); return got; };
  /* A press with the mouse where the thing is, as a hand does it. (The test tool's own click first brings its target "into view",
     and for a button in the bar, which stays at the top of the window, Chromium and WebKit then move the page under it: 388
     pixels with the window at the map. A press that must leave the window where it is goes through here.) text: the one among
     those sel finds whose words contain it. */
  const press = async (sel, text) => {
    const at = await page.evaluate(([s, text]) => { const e = [...document.querySelectorAll(s)].find((x) => !text || x.textContent.includes(text)); if (!e) return null; const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, top = document.elementFromPoint(x, y); return {x, y, hit: !!top && (top === e || e.contains(top)), off: !!e.disabled}; }, [sel, text || ""]);
    ok(at && at.hit, `${sel}${text ? " “" + text + "”" : ""} is not on the page, not in view, or under something`);
    if (!at.off) await page.mouse.click(at.x, at.y);
    return !at.off;
  };
  const save = async (click) => { const [d] = await Promise.all([page.waitForEvent("download"), click()]); const f = path.join(tmp, Date.now() + "-" + d.suggestedFilename()); await d.saveAs(f); return f; };
  const done = async () => {
    const v = await page.evaluate(() => window.__violations);
    await slips();
    await ctx.close();
    eq(v, [], "things the page's own security rule had to block");
    eq(problems, [], "errors in the browser console");
    eq(requests, [], "requests to another computer");
  };
  const log = () => page.evaluate(() => window.__log.slice(-14).join("; ")).catch(() => "");
  return {page, log, view, views, idle, ready, calm, load, drop, all, go, into, fits, shown, save, press, chooser, done, slips, problems, text: (sel) => page.textContent(sel), count: (sel) => page.locator(sel).count()};
}
/* The practice file open, or a file (or files) open, on the one page. */
const practice = async (b, o) => { const p = await open(b, o); await p.page.click("#practice"); await p.ready(); return p; };
const opened = async (b, files, o) => { const p = await open(b, o); await p.load(...[].concat(files)); await p.ready(); return p; };

const CHECKS = [];
const check = (name, fn) => CHECKS.push([name, fn]);
// A check of the 3D map. Where the browser stops drawing 3D part-way (a computer with no graphics chip can), the page is meant to
// fall back to the flat map; the check then confirms that it did, says so in the log, and stops there.
const check3d = (name, fn) => check(name, async (b) => {
  let page = null; const seen = b.newContext.bind(b), b2 = Object.create(b); b2.newContext = async (...a) => { const c = await seen(...a), np = c.newPage.bind(c); c.newPage = async (...x) => (page = await np(...x)); return c; };
  try { await fn(b2); }
  catch (e) {
    const lost = page && !page.isClosed() && await page.evaluate(() => !!S.lost3 && S.map3d === false && S.view === "page" && !!document.getElementById("map") && !document.getElementById("map")._view.three).catch(() => false);
    if (!lost) throw e;
    console.log("        # the browser stopped drawing 3D on this computer; the page fell back to the flat map, as it should");
  }
});
// A defect in the page, written down with its steps. The check runs. It calls known(...) where it sees that very defect, and
// only there: any other failure in it (another fault at the same place, the console, a request) is NOT OK like any other check.
// where: the browsers the defect is in, where it is not in all of them (the same thing seen in another browser is NOT OK).
const defect = (name, steps, fn, where) => { const c = [name, fn]; c.steps = steps; c.where = where || null; CHECKS.push(c); };

// ---------- made-up files
const planted = fs.readFileSync(path.join(ROOT, "examples", "planted.csv"), "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(",")).map((c) => `${c[0]}/${c[1]}`).sort();
const plantedPolls = [...new Set(planted.map((x) => x.split("/")[0]))];
const marksOf = (p) => p.page.evaluate(() => S.marks.map((m) => `${m.unit}/${m.q}`).sort());
/* A made-up vote written the way these tests build one, a line for each poll and question (poll,name,question,yes,no, with
   district columns in front where there are any), as the file the page reads: one row for each answer at each poll
   (poll,contest,answer,votes; docs/INPUT.md). */
const quoted = (c) => (/[",\n\r]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c);
function toSpec(text) {
  const rows = cells(text, ","), head = rows[0], at = (n) => head.indexOf(n), has2 = (n) => at(n) >= 0, out = [];
  const keep = [["poll", "poll"], ["poll_name", "name"], ...(has2("district") ? [["district", "district"]] : [])];
  out.push([...keep.map((k) => k[0]), "contest", "answer", "votes"].join(","));
  for (const r of rows.slice(1)) {
    const front = keep.map((k) => quoted(r[at(k[1])]));
    out.push([...front, quoted(r[at("question")]), "Yes", r[at("yes")]].join(","));
    out.push([...front, quoted(r[at("question")]), "No", r[at("no")]].join(","));
  }
  return out.join("\n") + "\n";
}
/* The practice results with each line changed: change(cells, i) -> cells, or null to leave the line out. The cells are those of
   the poll's line before the file was made one row for each answer: poll, name, question, yes, no. head: other headings. */
function practiceWith(name, change, head) {
  const tall = fs.readFileSync(practiceCsv, "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(",")), out = [head || "poll,name,question,yes,no"];
  for (let i = 0; i + 1 < tall.length; i += 2) {
    const c = change([tall[i][0], "Made-up poll " + Number(tall[i][0].slice(1)), tall[i][1], tall[i][3], tall[i + 1][3]], i / 2);
    if (c) out.push(c.map(quoted).join(","));
  }
  return make(name, toSpec(out.join("\n") + "\n"));
}
/* A made-up vote where every poll is expected to vote alike: what is expected hardly differs from poll to poll. swap: a poll to plant a swap at. */
function flatVote(name, swap) {
  let seed = 12345; const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const base = [0.3, 0.44, 0.58, 0.71], lines = ["poll,name,question,yes,no"];
  for (let i = 1; i <= 240; i++) {
    const n = 300 + Math.floor(rnd() * 300), lean = (rnd() - 0.5) * 0.06;
    base.forEach((s, q) => { let yes = Math.round(n * (s + lean + (rnd() - 0.5) * 0.04)), no = n - yes; if (swap && i === swap && q === 0) [yes, no] = [no, yes]; lines.push(`F${String(i).padStart(3, "0")},Flat poll ${i},${q + 1},${yes},${no}`); });
  }
  return make(name, toSpec(lines.join("\n") + "\n"));
}
/* A CSV as rows of cells (quotes and line ends as a spreadsheet reads them). */
function cells(text, sep) {
  if (!sep) { let q = false; for (const c of text) { if (c === '"') q = !q; else if (!q && (c === "," || c === ";")) { sep = c; break; } else if (!q && c === "\n") break; } sep = sep || ","; }
  const rows = []; let row = [], cur = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c; }
    else if (c === '"') q = true;
    else if (c === sep) { row.push(cur); cur = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cur); rows.push(row); row = []; cur = ""; }
    else cur += c;
  }
  if (cur || row.length) { row.push(cur); rows.push(row); }
  return rows;
}

// ---------- the first screen, and the rule that nothing leaves
check("opens from a folder with a security rule that allows nothing outside the page", async (b) => {
  for (const url of [CORE, FULL]) {
    const p = await open(b, {url});
    eq(await p.view(), "start");
    const csp = await p.page.getAttribute('meta[http-equiv="Content-Security-Policy"]', "content");
    has(csp, "default-src 'none'"); ok(!/unsafe-inline|unsafe-eval|https?:|connect-src/.test(csp), "the rule allows something it should not: " + csp);
    eq(await p.page.evaluate(() => S.cap.csp), true);
    // the rule is live: a connection attempt from inside the page is refused by the browser
    const blocked = await p.page.evaluate(async () => { try { await fetch("https://example.com/"); return false; } catch (e) { return true; } });
    ok(blocked, "a connection from inside the page was allowed");
    await p.page.evaluate(() => { window.__violations.length = 0; });
    p.problems.length = 0;                      // the browser's own note that it refused the connection
    await p.done();
  }
});

check("the first screen: a place to drop a file, the practice file, and nothing to set up", async (b) => {
  for (const url of [CORE, FULL]) for (const width of [1366, 1024]) {
    const p = await open(b, {url, width});
    eq(await p.view(), "start");
    eq(await p.shown("button, input, select, a[href], [tabindex='0']"), ["choose", "practice", "btn-about"], "what there is to press before a file is open");
    const words = await p.page.evaluate(() => document.body.innerText);
    has(words, "Drop your results file here"); has(words, "Try the practice file"); has(words, "Nothing leaves this computer.");
    eq(await p.fits(), true, "the first screen is wider than the window");
    await p.done();
  }
});

for (const [url, which] of [[CORE, "small page"], [FULL, "full page"]]) check(`practice file, ${which}: straight to the page, the 7 planted mistakes marked and nothing else`, async (b) => {
  const p = await open(b, {url});
  await p.page.click("#practice"); await p.ready();
  eq(await p.views(), ["page"], "screens on the way from the file to the page");
  eq(await marksOf(p), planted, "the marks against the planted mistakes");
  eq(await p.page.getAttribute("#headline", "data-state"), "marks");
  has(await p.text("#head-n"), "7 polls to check"); has(await p.text("#head-counts"), "7 counts marked, out of 3,600 checked"); has(await p.text("#head-means"), "A mark means: check this against paper.");
  has(await p.text("#strip-read"), "Read 600 polls · 6 questions"); eq(await p.count("#strip-look"), 0, "nothing to look at in a plain file"); has(await p.text("#btn-reading"), "How it was read");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#nav button")].map((x) => x.textContent)), which === "small page" ? ["Summary", "Pictures", "Polls to check", "More checks", "The file"] : ["Summary", "Pictures", "Map", "Polls to check", "More checks", "The file"]);
  const tools = await p.page.evaluate(() => [...document.querySelectorAll("#tools button")].map((x) => [x.id, x.textContent, x.disabled]));
  eq(tools.map((x) => x[0]), ["btn-print", "btn-csv", "btn-open"]); ok(tools[0][1].startsWith("Print report") && tools[1][1] === "Download CSV" && tools[2][1] === "Open another file", "the words on the three buttons: " + tools.map((x) => x[1])); eq(tools.map((x) => x[2]), [false, false, false]);
  await p.all();
  eq(await p.count("#cards .card"), 7, "a card for each marked poll");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => [...c.querySelectorAll(".card-kind")].map((k) => k.dataset.kind).join()).sort()), ["one_digit", "same_numbers", "swapped", "swapped", "swapped", "swapped", "swapped"]);
  has(await p.text("#foot .stamp"), "Practice file (made-up vote)"); has(await p.text("#foot .stamp"), "SNIFFTEST");
  eq([await p.count("#pic-b canvas"), await p.count("#sec-pictures canvas"), await p.page.evaluate(() => [...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent))], [1, 2, ["Expected against in the file", "Swap pile-up"]], "the two pictures the page opens with, and their headings");
  eq(await p.fits(), true);
  await p.done();
});

// ---------- the one kind of file goes straight to the page
check("a dropped results CSV (the practice file, and one row for each answer with more columns) goes straight to the page, with no step to confirm, on both pages", async (b) => {
  for (const url of [CORE, FULL]) for (const f of [practiceCsv, corpus("tall_precinct.csv")]) {
    const p = await open(b, {url});
    await p.drop(f); await p.ready();
    eq(await p.views(), ["page"], path.basename(f) + ": screens on the way from the file to the page");
    eq(await marksOf(p), planted, path.basename(f));
    eq(await p.page.getAttribute("#headline", "data-state"), "marks"); has(await p.text("#head-n"), "7 polls to check");
    has(await p.text("#foot .stamp"), path.basename(f));
    await p.done();
  }
});

check("a file that breaks a rule of the layout is turned away in one sentence that names its columns or rows, and the page stays usable", async (b) => {
  const spec = "poll,contest,answer,votes\n", rows = (n) => Array.from({length: n}, (_, i) => `P${i + 1},Q1,Yes,${100 + i}\nP${i + 1},Q1,No,${50 + i}`).join("\n") + "\n";
  const wideHead = "poll,name,question,yes,no\nP001,Made-up poll 1,1,92,214\nP001,Made-up poll 1,2,68,238\n";
  const cases = [
    ["an old wide file", make("wide.csv", wideHead), ["“name”, “question”, “yes”, “no”", "docs/INPUT.md"]],
    ["a file with no votes column", make("novotes.csv", "poll,contest,answer\nP1,Q1,Yes\n"), ["no column “votes”"]],
    ["columns split by semicolons", make("semi.csv", "poll;contest;answer;votes\nP1;Q1;Yes;5\n"), ["splits its columns with ;"]],
    ["a percentage where a count goes", make("pct.csv", spec + "P1,Q1,Yes,45%\nP1,Q1,No,55%\n"), ["row 2", "“45%”"]],
    ["a decimal where a count goes", make("dec.csv", spec + "P1,Q1,Yes,5\nP1,Q1,No,4.5\n"), ["row 3"]],
    ["an answer given twice at a poll", make("twice.csv", spec + "P1,Q1,Yes,5\nP1,Q1,No,4\nP1,Q1,Yes,6\n"), ["Row 4"]],
    ["a file not saved as UTF-8", make("latin.csv", Buffer.concat([Buffer.from(spec + "P1,Q1,Yes,5\nP1,Q"), Buffer.from([0xe9]), Buffer.from(",No,4\n")])), ["UTF-8", "row 3"]],
    ["numbers and no names", make("nums.csv", "a,b,c\n" + Array.from({length: 40}, (_, i) => `${i + 1},${200 + i},${300 - i}`).join("\n") + "\n"), ["“a”, “b”, “c”"]],
  ];
  for (const [what, f, words] of cases) {
    const p = await open(b);
    await p.load(f);
    eq([await p.view(), await p.count("#err"), await p.count("#notice")], ["start", 1, 0], what + ": where the page stopped, and how many messages");
    const e = await p.text("#err"); has(e, "This file could not be used", what); for (const w of words) has(e, w, what);
    ok(e.length < 500, what + ": the message is long");
    eq(await p.shown("#choose, #practice"), ["choose", "practice"], what + ": the first screen is still there to try again");
    await p.done();
  }
  // an Excel workbook, a JSON file and a zip of results are not results files: the one sentence that says what the page reads
  const book = make("results.xlsx", zipOf({"xl/workbook.xml": "<workbook/>", "[Content_Types].xml": "<Types/>"}));
  for (const f of [book, make("results.json", '{"polls": []}'), make("results.zip", zipOf({"results.csv": spec + rows(3)})), make("results.txt", spec + rows(3)), make("results.dbf", Buffer.alloc(64, 3))]) {
    const p = await open(b);
    await p.load(f);
    eq([await p.view(), await p.count("#err")], ["start", 1], path.basename(f));
    ok((await p.text("#err")).length < 500, path.basename(f) + ": the message is long");
    await p.done();
  }
  for (const f of [book, make("results.json", '{"polls": []}'), make("results.txt", spec + rows(3))]) { const p = await open(b); await p.load(f); has(await p.text("#err"), "not a results CSV", path.basename(f)); has(await p.text("#err"), "poll, contest, answer and votes", path.basename(f)); await p.done(); }
  // two results files at once
  let p = await open(b);
  await p.load(practiceCsv, corpus("one_question.csv"));
  eq([await p.view(), await p.count("#err")], ["start", 1]); has(await p.text("#err"), "2 results files were dropped together"); await p.done();
  // with results open, a refused file leaves the page and its marks as they were
  p = await practice(b);
  await p.page.evaluate(() => { window.__r = S.reading; });
  await p.load(cases[0][1]);
  eq([await p.view(), await p.count("#msg #err"), await p.page.evaluate(() => S.reading === window.__r), (await marksOf(p)).length], ["page", 1, true, 7]);
  await p.done();
});

check("a file that cannot be read stops with one plain message, and a page that is already open stays", async (b) => {
  const bad = [make("old.xls", Buffer.from([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1, 0, 0, 0, 0])), make("results.pdf", Buffer.from("%PDF-1.7\n%âãÏÓ\n")), make("words.csv", "This is a letter.\nIt has no table.\n"), make("nocontests.csv", "poll,name\nP1,One\nP2,Two\nP3,Three\n")];
  for (const f of bad) {
    const p = await open(b);
    await p.load(f);
    eq([await p.view(), await p.count("#err"), await p.count("#notice")], ["start", 1, 0], path.basename(f) + ": where the page stopped, and how many messages");
    has(await p.text("#err"), "This file could not be used", path.basename(f));
    ok((await p.text("#err")).length < 400, "the message is long");
    eq(await p.shown("#choose, #practice"), ["choose", "practice"], "the first screen is still there to try again");
    await p.done();
  }
  // a file too large is turned away by its size, before any of it is read
  let p = await open(b);
  const read = await p.page.evaluate(async () => { let read = 0; const big = {name: "huge.csv", size: Xlsx.MAX_UNPACKED + 1, arrayBuffer: async () => { read++; return new ArrayBuffer(8); }}; await takeFiles([big]); return read; });
  eq(read, 0, "times the oversized file was read into memory");
  has(await p.text("#err"), "huge.csv"); eq(await p.view(), "start");
  await p.done();
  // with results open: the message comes under the bar, and the page and its marks are as they were
  p = await practice(b);
  await p.page.evaluate(() => { window.__r = S.reading; });
  await p.load(bad[0]);
  eq([await p.view(), await p.count("#msg #err"), await p.page.evaluate(() => S.reading === window.__r), (await marksOf(p)).length], ["page", 1, true, 7]);
  await p.page.click("#msg-close"); eq(await p.count("#err"), 0, "Close did not put the message away");
  // a review or layout file from the page as it used to be is left out in one sentence, and the results beside it are used
  await p.load(practiceCsv, make("old_review.csv", "snifftest_review,1\npoll,question,status\nP001,3,checked\n"));
  await p.ready();
  has(await p.text("#notice"), "“old_review.csv” was left out: this page no longer uses review or layout files."); eq((await marksOf(p)).length, 7);
  await p.done();
  // a map file on its own, before any results
  p = await open(b, {url: FULL});
  await p.load(exampleMap);
  eq(await p.view(), "start"); has(await p.page.evaluate(() => document.getElementById("msg").innerText), "Drop a results file first");
  await p.done();
});

check("stop or go: the page asks only where it cannot tell, and what it could tell is one line to look at", async (b) => {
  // one contest between two names and no kind column: the page cannot tell what kind of vote it is, and asks
  let p = await open(b);
  await p.load(make("races.csv", "poll,poll_name,contest,answer,votes\n" + Array.from({length: 130}, (_, i) => `R${i + 1},Poll ${i + 1},Mayor,Smith,${100 + (i * 37) % 90}\nR${i + 1},Poll ${i + 1},Mayor,Jones,${80 + (i * 53) % 110}`).join("\n") + "\n"));
  eq(await p.view(), "reading"); eq(await p.count("#doubts p[data-doubt]"), 1, "one thing asked");
  eq(await p.page.evaluate(() => document.getElementById("read-again").disabled), true, "the page can go on before the question is answered");
  const kinds = await p.page.evaluate(() => [...document.getElementById("kind-select").options].map((x) => x.value).filter(Boolean));
  eq(kinds, ["questions", "races"], "kinds of vote to choose from");
  eq(await p.page.evaluate(() => document.getElementById("kind-select").disabled), false, "a file with no kind column lets the kind be chosen");
  await p.page.selectOption("#kind-select", "races"); await p.idle();
  eq([await p.view(), await p.count("#doubts p[data-doubt]"), await p.page.evaluate(() => document.getElementById("read-again").disabled)], ["reading", 0, false], "an answer was given: nothing more is asked, and the page can go on");
  await p.page.click("#read-again"); await p.ready();
  // contests between two named candidates are a kind of vote the check has not been tested on: nothing is marked, and the page says so
  eq(await p.page.getAttribute("#headline", "data-state"), "not"); has(await p.text("#headline"), "Not checked"); eq(await p.page.evaluate(() => S.marks.length), 0);
  await p.all(); ok(await p.count("#cards .card") >= 1, "the polls of a vote with nothing marked can still be read");
  await p.done();
  // a file that says its kind (a kind column) is not asked, and the choice on the reading screen is fixed
  p = await opened(b, corpus("kind_lists.csv"));
  await p.page.click("#btn-reading"); eq(await p.view(), "reading");
  eq([await p.count("#doubts p[data-doubt]"), await p.page.evaluate(() => document.getElementById("kind-select").disabled)], [0, false], "a file with no kind column and a kind the page can tell");
  await p.done();
  const said = make("said.csv", fs.readFileSync(corpus("kind_lists.csv"), "utf8").trim().split(/\r?\n/).map((l, i) => l + "," + (i ? "lists" : "kind")).join("\n") + "\n");
  p = await opened(b, said);
  await p.page.click("#btn-reading"); eq(await p.view(), "reading");
  eq(await p.page.evaluate(() => document.getElementById("kind-select").disabled), true, "a kind the file states cannot be changed on the reading screen");
  await p.done();
  // the reading screen shows the first rows as the file has them, and nothing to choose the columns by
  p = await practice(b);
  await p.page.click("#btn-reading"); eq(await p.view(), "reading");
  eq(await p.page.evaluate(() => [[...document.querySelectorAll("#preview thead th")].map((x) => x.textContent), document.querySelectorAll("#preview tbody tr").length > 0, document.querySelectorAll("#doubts, select:not(#kind-select), #read-again").length]), [["poll", "contest", "answer", "votes"], true, 1], "the file's own headings, its first rows, one button, no way to choose columns");
  await p.slips(); await p.done();
  // a file the page could read but has a doubt about: it goes on, and the strip under the bar says there is one thing to look at
  // (the practice file with one more question that has an answer at one poll only)
  p = await opened(b, make("one_option.csv", fs.readFileSync(practiceCsv, "utf8") + "P001,7,Yes,50\n"));
  eq(await p.views(), ["page"]); has(await p.text("#strip-look"), "1 thing to look at");
  await p.page.evaluate(() => { window.__v = S.verdict; });
  await p.page.click("#btn-reading");
  eq(await p.view(), "reading"); eq(await p.count("#doubts p[data-doubt]"), 1); has(await p.text("#doubts p[data-doubt]"), "only one answer column"); await p.slips();
  eq(await p.page.evaluate(() => document.getElementById("read-again").disabled), false);
  await p.page.click("#read-again"); await p.ready();
  eq(await p.page.evaluate(() => S.verdict === window.__v && !!S.verdict), true, "going back to the page checked the file again though nothing was changed");
  await p.done();
});

check("files the check does not fit: “Not checked”, the reason in plain words, no CSV, and the polls still to read", async (b) => {
  for (const [f, why] of [["one_question.csv", "Too few questions: this file has 1, the check needs 2."], ["sixty_polls.csv", "Too few polls: 60 have 3 or more questions with 25 or more ballots, the check needs 100."]]) {
    const p = await opened(b, corpus(f));
    eq(await p.views(), ["page"], f);
    eq(await p.page.getAttribute("#headline", "data-state"), "not", f); has(await p.text("#headline"), "Not checked", f); has(await p.text("#headline"), why, f);
    eq(await p.page.evaluate(() => [document.getElementById("btn-csv").disabled, S.marks.length, document.querySelector("#nav button[data-sec='polls']").textContent]), [true, 0, "Polls"], f);
    await p.all();
    ok(await p.count("#cards .card") >= 1, f + ": no cards to read the polls by"); eq(await p.count("#cards .card-kind[data-kind]"), 0, f + ": a mark on a file that was not checked");
    eq(await p.count("#far"), 0, f + ": a marking line to move on a file that was not checked");
    await p.done();
  }
});

check("the three headlines: polls to check, nothing stood out, not checked; and part results said on every stamp", async (b) => {
  let p = await opened(b, flatVote("flat_vote.csv"));
  eq(await p.page.getAttribute("#headline", "data-state"), "none"); has(await p.text("#headline"), "Nothing stood out. That is not proof the file is right.");
  eq(await p.page.evaluate(() => [S.marks.length, document.getElementById("btn-csv").disabled, !!S.R]), [0, true, true], "checked, with nothing marked");
  await p.all(); ok(await p.count("#cards .card") >= 1); eq(await p.fits(), true);
  await p.done();
  p = await opened(b, corpus("partial.csv"));
  const part = "PART RESULTS: 240 of 600 polls have no numbers yet";
  has(await p.text("#headline"), part); has(await p.text("#readstrip"), part); has(await p.text("#foot .stamp"), part);
  const csv = cells(fs.readFileSync(await p.save(() => p.press("#btn-csv")), "utf8").replace(/^﻿/, ""));
  ok(csv.length > 1 && csv.slice(1).every((r) => r[csv[0].indexOf("Part results")].includes("240 of 600")), "every row of the CSV says the results are part results");
  await p.done();
});

check("problems in the file itself: listed in “The file” with the number first, one press on the bar away, and left out where there are none", async (b) => {
  let p = await practice(b);
  await p.all();
  eq(await p.count("#sound"), 0, "a clean file has a list of problems");
  await p.done();
  // one poll with numbers on five questions and none on the sixth
  p = await opened(b, practiceWith("gap.csv", (c) => (c[0] === "P050" && c[2] === "4" ? null : c)));
  eq(await p.page.evaluate(() => S.sound.items.map((i) => [i.key, i.n])), [["gaps", 1]], "what the page holds about the file");
  // the list is in “The file”, which the bar has a link to: one press brings the list into the window
  ok(await p.press("#nav button[data-sec='file']", "The file"), "the bar's link to “The file” cannot be pressed"); await p.page.waitForSelector("#sec-file #sound"); await p.calm(); await p.slips();
  has(await p.text("#sound h3"), "Problems in the file itself");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#sound tr[data-sound]")].map((tr) => [tr.dataset.sound, tr.cells[0].textContent.trim(), tr.cells[1].firstChild.textContent])), [["gaps", "1", "place where a poll has numbers but a question has none"]], "one line: its number first, then what it is");
  ok(await p.page.evaluate(() => { const s = document.getElementById("sound").getBoundingClientRect(), bar = document.getElementById("top").getBoundingClientRect().bottom; return document.querySelectorAll("#sound").length === 1 && !document.querySelector("#sec-summary #sound") && s.top >= bar - 1 && s.top < window.innerHeight - 40; }), "the list is not in “The file” alone, or the bar's link did not bring it into the window");
  await p.page.click("#sound details summary"); has(await p.text("#sound details"), "Made-up poll 50, Question 4"); await p.slips();
  eq([(await marksOf(p)).length, await p.page.getAttribute("#headline", "data-state")], [7, "marks"], "the check still ran");
  eq(await p.fits(), true);
  await p.done();
});

check("another file: the button asks for one, a drop on the open page takes one, and the words go back to questions after a vote of names", async (b) => {
  const p = await opened(b, corpus("kind_rounds.csv"));
  await p.all();
  // a vote of names has its own words: the grid of marks counts pairs of names; and a vote of one pair has no questions to pick from above the picture
  const words = () => p.page.evaluate(() => [[...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent), [...document.querySelectorAll("#pic-b .ctlrow .cap")].map((x) => x.textContent), document.querySelector("#sec-summary .sum-marks h3").textContent]);
  eq(await words(), [["Expected against in the file", "Swap pile-up"], ["Marking line"], "Marked counts, by pair of names"], "a vote of names: the picture's heading, what there is to set above it, and the heading over the grid of marks");
  const chooser = await p.chooser(() => p.press("#btn-open"));
  await p.page.evaluate(() => { window.__before = S.reading; });
  await chooser.setFiles(practiceCsv);
  await p.page.waitForFunction(() => S.reading !== window.__before && document.getElementById("busy").hidden && S.view === "page"); await p.ready(); await p.all();
  eq(await marksOf(p), planted);
  eq(await words(), [["Expected against in the file", "Swap pile-up"], ["Question", "Marking line"], "Marked counts, by question"], "the practice file after a vote of names: the picture's heading, what there is to set above it, and the heading over the grid of marks");
  has(await p.text("#cards .card"), "Yes"); has(await p.text("#foot .stamp"), "example_results.csv");
  await p.drop(corpus("partial.csv")); await p.ready();
  has(await p.text("#foot .stamp"), "partial.csv"); has(await p.text("#headline"), "PART RESULTS");
  await p.done();
});

// ---------- the cards
/* Every bar under a place on the page: where its two parts sit, how wide, in what colours, and the numbers beside it. */
const bars = (page, root) => page.evaluate((root) => {
  const T = S.T, Q = T.Q, num = (x) => Number(x.textContent.replace(/[^\d]/g, "")), out = {cards: 0, rows: 0, bad: [], both: 0, colours: {}};
  for (const card of document.querySelectorAll(root + " .card")) {
    out.cards++; const u = Number(card.dataset.u); let low = false, high = false;
    for (const row of card.querySelectorAll(".card-row")) {
      const bar = row.querySelector(".card-bar"), f = bar && bar.querySelector(".card-f"), s = bar && bar.querySelector(".card-s"); if (!f || !s) continue;
      out.rows++;
      const B = bar.getBoundingClientRect(), F = f.getBoundingClientRect(), R = s.getBoundingClientRect(), a = num(row.querySelector(".card-a")), b2 = num(row.querySelector(".card-b")), share = a / (a + b2), where = `${T.units[u]}, ${row.dataset.q != null ? "row " + row.dataset.q : "the pale row"}`;
      if (Math.abs(F.left - B.left) > 1.5) out.bad.push(where + ": the first answer's part does not start at the left end");
      if (Math.abs(R.right - B.right) > 1.5) out.bad.push(where + ": the second answer's part does not end at the right end");
      if (F.right > R.left + 1.5 || F.left > R.left) out.bad.push(where + ": the first answer's part is not to the left of the second's");
      if (Math.abs(F.width / B.width - share) > 0.02) out.bad.push(`${where}: the first part is ${(F.width / B.width).toFixed(3)} of the bar, the numbers say ${share.toFixed(3)}`);
      const kind = row.classList.contains("card-pale") ? "pale" : row.classList.contains("card-un") ? "not checked" : "plain";
      (out.colours[kind] = out.colours[kind] || {})[getComputedStyle(f).backgroundColor + " then " + getComputedStyle(s).backgroundColor] = 1;
      if (row.dataset.q != null && !row.classList.contains("card-pale")) {
        const js = T.questions.map((q, j) => (String(q) === row.dataset.q ? j : -1)).filter((j) => j >= 0);
        if (!js.some((j) => T.o1[u * Q + j] === a && T.o2[u * Q + j] === b2)) out.bad.push(where + ": the numbers beside the bar are not the file's, first answer first");
        if (share < 0.3) low = true; if (share > 0.7) high = true;
      }
    }
    if (low && high) out.both++;
  }
  for (const k of Object.keys(out.colours)) out.colours[k] = Object.keys(out.colours[k]);
  return out;
}, root);
/* The bars keep to one rule: first answer on the left, in the same two colours, in every row. -> what was looked at. */
async function neverFlips(p, root, what) {
  const r = await bars(p.page, root);
  ok(r.cards >= 1 && r.rows >= 1, `${what}: no bars to look at under ${root}`);
  eq(r.bad.slice(0, 4), [], what + ": a bar that changes sides");
  for (const [kind, pairs] of Object.entries(r.colours)) { eq(pairs.length, 1, `${what}: the ${kind} rows are not all in the same two colours`); ok(pairs[0].split(" then ")[0] !== pairs[0].split(" then ")[1], `${what}: the two answers are the same colour`); }
  return r;
}

check("the cards never flip: the first answer is on the left in the same two colours, in every row of every card and in the opened poll", async (b) => {
  const p = await practice(b, {url: FULL});
  await p.all();
  let r = await neverFlips(p, "#cards", "the marked polls");
  eq(r.cards, 7); ok(r.both >= 5, "the swapped polls should each have a row under 30% beside a row over 70% (question 3 against the others): " + r.both);
  // every poll, in the file's order: the planted question against the five others on the same card, 24 cards and more
  await p.page.selectOption("#polls-show", "all"); await p.page.click("#polls-more");
  r = await neverFlips(p, "#cards", "all the polls"); ok(r.cards >= 40 && r.rows >= 240, "cards and rows looked at: " + [r.cards, r.rows]);
  // the card beside the pictures, and the opened poll
  const u = await p.page.evaluate(() => { const m = S.marks[0]; Page.go("pictures"); picFocusOn(m.u, m.j); return m.u; });
  r = await neverFlips(p, "#pic-focus", "the card beside the pictures"); eq(r.cards, 1);
  await p.page.evaluate((u) => openPoll(u), u); await p.page.waitForSelector("#poll-dialog[open]");
  r = await neverFlips(p, "#poll-dialog", "the opened poll"); eq(r.rows >= 6, true); await p.slips();
  await p.page.keyboard.press("Escape");
  // dark, and a narrow window
  for (const o of [{scheme: "dark"}, {width: 1024}]) { const q = await practice(b, o); await q.all(); await neverFlips(q, "#cards", JSON.stringify(o)); await q.done(); }
  // votes between names: a pair's two names at the two ends, and the bar still the first name's on the left
  for (const f of ["kind_two_votes.csv", "kind_contests.csv"]) { const q = await opened(b, corpus(f)); await q.all(); const k = await neverFlips(q, "#cards", f); ok(k.rows >= 10, f); await q.done(); }
  await p.done();
});

check("a card says what the check holds: the kind of mark, where expected sits, the what-if row, and one line in one unit", async (b) => {
  const p = await practice(b);
  await p.all();
  const got = await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => {
    const u = Number(c.dataset.u), marks = S.byPoll[u].filter((r) => r && r.far), m = marks[0], row = c.querySelector(`.card-row.card-mark[data-q="${S.T.questions[m.j]}"]`), tick = row && row.querySelector(".card-tick");
    return {unit: S.T.units[u], kind: m.kind, found: m.found, name: c.querySelector("h3").textContent === S.T.names[u], kinds: [...c.querySelectorAll(".card-kind")].map((k) => k.dataset.kind), marked: c.querySelectorAll(".card-row.card-mark[data-q]").length, n: marks.length,
      tick: tick ? Math.abs(parseFloat(tick.style.left) - 100 * m.pred) < 0.01 : false, gap: !!(row && row.querySelector(".card-gap")), pale: c.querySelectorAll(".card-row.card-pale").length, paleNums: [...c.querySelectorAll(".card-row.card-pale .card-a, .card-row.card-pale .card-b")].map((x) => Number(x.textContent.replace(/\D/g, ""))), ab: [m.a != null ? m.a : S.T.o1[u * S.T.Q + m.j], S.T.o2[u * S.T.Q + m.j]],
      hill: c.querySelectorAll(".card-hillrow").length, joined: c.querySelectorAll(".card-j1, .card-j2").length, foot: (c.querySelector(".card-foot") || {}).textContent || "", label: c.getAttribute("aria-label"), share: Math.round(100 * m.share), pred: Math.round(100 * m.pred)};
  }));
  eq(got.length, 7);
  for (const g of got) {
    ok(g.name, g.unit + ": the card's heading is not the poll's name"); eq(g.kinds, [g.kind], g.unit + ": the kinds of mark on the card"); eq(g.marked, g.n, g.unit + ": marked rows");
    ok(g.tick && g.gap, g.unit + ": the marked row does not show where expected sits and how far the file's share is from it");
    ok(g.hill >= 1, g.unit + ": no row showing where all the polls sit");
    has(g.foot, `in the file ${g.share}%`, g.unit); has(g.foot, `expected ${g.pred}%`, g.unit);
    if (g.found === "swapped") { eq(g.pale, 1, g.unit + ": one what-if row"); eq(g.paleNums, [g.ab[1], g.ab[0]], g.unit + ": the what-if row is the two numbers the other way round"); }
    if (g.found === "one_digit") eq(g.pale, 1, g.unit + ": one what-if row");
    if (g.found === "same_numbers") eq(g.joined, 2, g.unit + ": the two rows with the same numbers are not joined");
  }
  eq(got.map((g) => g.found).sort(), ["one_digit", "same_numbers", "swapped", "swapped", "swapped", "swapped", "swapped"]);
  has(await p.text(".card-key"), "expected"); has(await p.text(".card-key"), "what if");
  await p.done();
});

check("polls: the order, finding a poll, showing more and every poll change the cards alone; “Show” set to a kind of mark is the page's one filter, and the pictures follow it", async (b) => {
  const p = await practice(b);
  await p.all(); await p.go("polls");
  has(await p.text("#polls-h"), "Polls to check"); eq(await p.count("#cards .card"), 7);
  // furthest first: the cards are in the order of how far each poll's furthest count sits
  const far = await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => S.maxz[Number(c.dataset.u)]));
  eq(far, far.slice().sort((x, y) => y - x), "the marked polls are not furthest first");
  await p.page.evaluate(() => { document.querySelector("#pic-b canvas").__mine = 1; document.getElementById("headline").__mine = 1; });
  await p.page.selectOption("#polls-show", "all");
  has(await p.text("#polls-h"), "Polls"); const n0 = await p.count("#cards .card");
  ok(n0 > 7 && n0 < 600, "every poll at once, or none: " + n0); has(await p.text("#polls-n"), `The first ${n0} of 600 polls are shown.`);
  await p.into("#polls-more");
  const top = await p.page.evaluate(() => document.querySelector("#cards .card").getBoundingClientRect().top);
  await p.page.click("#polls-more");
  ok(await p.count("#cards .card") > n0, "Show more did not show more");
  eq(await p.page.evaluate(() => document.querySelector("#cards .card").getBoundingClientRect().top), top, "the page moved when more cards were shown");
  await p.page.selectOption("#polls-sort", "file");
  eq(await p.page.evaluate(() => S.T.units[Number(document.querySelector("#cards .card").dataset.u)]), "P001", "in the file's order the first card is the file's first poll");
  await p.page.fill("#polls-find", "P011");
  await p.page.waitForFunction(() => document.querySelectorAll("#cards .card").length === 1);
  eq(await p.page.evaluate(() => [S.T.units[Number(document.querySelector("#cards .card").dataset.u)], document.activeElement.id]), ["P011", "polls-find"], "the poll that was looked for, and the box still under the hand");
  await p.page.fill("#polls-find", "no such poll anywhere"); await p.page.waitForFunction(() => document.querySelectorAll("#cards .card").length === 0); await p.slips();
  await p.page.fill("#polls-find", "");
  const kinds = await p.page.evaluate(() => [...document.getElementById("polls-show").options].map((x) => x.value));
  ok(kinds.includes("swapped"), "the kinds of mark are not offered: " + kinds);
  // so far only the cards changed (every poll, more cards, the order, the find box): no filter is on, and neither the pictures nor
  // the summary were drawn again
  eq(await p.page.evaluate(() => [document.querySelector("#pic-b canvas").__mine, document.getElementById("headline").__mine, S.filter]), [1, 1, null], "the picture or the summary was drawn again, or a filter was set, when only the cards changed");
  // “Show” set to a kind of mark is the page's one filter: the cards keep to it, the bar says so, and the pictures, the list
  // beside them and the stepper follow. The headline still counts every mark, and is not drawn again.
  await p.page.selectOption("#polls-sort", "far");
  await p.page.selectOption("#polls-show", "swapped"); eq(await p.count("#cards .card"), 5, "polls with a count that looks swapped");
  eq(await p.page.evaluate(() => [S.filter && S.filter.kind, S.filter && S.filter.question, document.getElementById("polls-show").value]), ["swapped", null, "swapped"], "“Show” set to “Looks swapped”: the page's filter, and what the menu says");
  const chip = await chipOf(p.page); ok(chip && /Looks swapped/.test(chip.words) && chip.close, "the bar does not say what is shown: " + JSON.stringify(chip));
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => Number(c.dataset.u))), await stepOrder(p.page, {kind: "swapped", question: null}), "the cards under the filter: the polls it keeps, the furthest first");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#chart-ranked button[data-u]")].map((x) => S.byPoll[Number(x.dataset.u)][Number(x.dataset.q)].kind)), ["swapped", "swapped", "swapped", "swapped", "swapped"], "the list beside the pictures did not follow “Show”");
  await p.page.evaluate(() => Page.setFocus(-1));
  const rings = await dotsByFilter(p.page); eq([rings.filter((r) => r.shown).length, wrongWay(rings)], [5, []], "the picture did not follow “Show”: marked dots it keeps, and dots painted the wrong way (in full though left out, or faint though kept)");
  has(await p.text("#step-at"), "5 polls to check", "the stepper did not follow “Show”");
  eq(await p.page.evaluate(() => [document.getElementById("headline").__mine, document.getElementById("head-n").textContent]), [1, "7 polls to check"], "the headline under a filter: left as it was, with every mark");
  // inside the filter the order is still the cards' own business, and “Polls to check” in “Show” ends the filter everywhere
  await p.page.evaluate(() => { document.querySelector("#pic-b canvas").__mine = 2; });
  await p.page.selectOption("#polls-sort", "file");
  eq(await p.page.evaluate(() => { const us = [...document.querySelectorAll("#cards .card")].map((c) => Number(c.dataset.u)); return [us.length, us.every((u, i) => !i || us[i - 1] < u), document.querySelector("#pic-b canvas").__mine]; }), [5, true, 2], "in the file's order under the filter: the cards, their order, and the picture left alone");
  await p.page.selectOption("#polls-show", "marked");
  eq([await p.page.evaluate(() => S.filter), await p.count("#cards .card"), await chipOf(p.page), (await dotsByFilter(p.page)).filter((r) => !r.under && !r.ink).length], [null, 7, null, 0], "“Polls to check” in “Show”: the filter, the cards, the chip, and marked dots still faint");
  await p.done();
});

// ---------- the picture: “Expected against in the file”, every checked count a dot (app/explore.js: chartPart, predictionChart, picPanel)
/* What the picture says of itself, beside what the check holds. B: the picture; null where the file was not checked.
   questions: how many questions have a checked count (with one, the picture is of that question; with more, of all together
   until one is picked). */
const picState = (page) => page.evaluate(() => {
  const B = document.getElementById("pic-b"), cv = B ? B.querySelector("canvas") : null, marks = S.R ? S.R.marked : [];
  return {marks: marks.length, swapped: marks.filter((r) => r.kind === "swapped").length, checked: S.R ? S.R.counts.length : 0, questions: S.R ? new Set(S.R.counts.map((r) => r.j)).size : 0, pin: S.pin, far: FAR,
    B: B ? {check: B._check(), q: B._view.q, together: B._view.together, rings: B._view.rings, canvases: B.querySelectorAll("canvas").length, points: cv._view.points, full: cv._view.full, far: cv._view.far, focus: cv._view.focus} : null,
    side: {card: document.querySelectorAll("#pic-focus .card").length, on: document.querySelectorAll("#chart-ranked button.on").length}, floating: !!document.getElementById("pcard")};
});
/* How far what is expected for a question differs from poll to poll: on each question, the expected share of the poll 5 in a
   hundred from the top less that of the poll 5 in a hundred from the bottom; the middle one of those. Under 0.2 the file is
   flat: every poll is expected to vote much alike. */
const spreadOf = (page) => page.evaluate(() => {
  const by = new Map(); for (const r of S.R.counts) { let v = by.get(r.j); if (!v) by.set(r.j, v = []); v.push(r.pred); }
  const all = [...by.values()].filter((v) => v.length >= 20).map((v) => { v.sort((a, b) => a - b); return v[Math.floor((v.length - 1) * 0.95)] - v[Math.floor((v.length - 1) * 0.05)]; }).sort((a, b) => a - b);
  return all.length ? (all[(all.length - 1) >> 1] + all[all.length >> 1]) / 2 : 0;
});
/* Where the picture writes “a swapped count lands here” along its dotted line, worked out by the page's own rule (app/explore.js,
   picPanel): on the half of the dotted line with fewer marked counts near it (within 0.17 each way of 19 across and 81 up, or of
   81 across and 19 up), the lower half where they are level; and not at all on a wide picture where both halves have more than
   6. The words are 9 pixels above the line, with paper round the letters, and are written after the dots. -> a function of a
   place on the picture and a radius: whether the words' box comes within that radius of the place. (Worked out inside
   dotsPainted, below: the page's rule lets nothing be handed to it as code.)
   The picture's two other lines of words, “More … than expected” above the solid line and below it, are written the same way,
   each in its answer's colour (violet, green). Nothing else on the picture has a colour while no poll is in focus, so a
   coloured point at a dot, or within 3 pixels of it, is those words. */
/* What is painted where the picture says its marked counts are, read off the canvas itself. Looked at with no poll in focus (a
   poll in focus is drawn over its dots). The page's rule: a marked count is a dot of 3 + min(sqrt(its ballots) / 6, 5) pixels;
   ink all through where the count looks swapped, paper with an edge of ink where it is any other kind; faint where the page's
   filter leaves the count out. For every marked count on the picture -> shown: the filter keeps it; fill: how many of 5 points
   within it are ink (its middle and four points half way to its edge: all five for a filled dot, none for an open one, and
   three is enough for filled, since the picture's own words may be written across a dot with paper round the letters);
   edge: how many of 4 points of its edge are ink (an open dot: on its edge; a filled one: just inside it); out: how many of 4
   points a little outside it are ink; under: a dot painted after it (a count further from expected) lies over it; alone: no
   other marked dot comes near the points looked at outside it; words: the picture's own words are written across it or
   touch it (see above, and the defect written down under "pictures: no marked dot lies under the picture's
   words"). */
const dotsPainted = (page) => page.evaluate(() => {
  const wordsOver = (cv, q) => {
    const css = parseFloat(cv.style.aspectRatio), rc = cv.getBoundingClientRect(), k = css / rc.width;
    const counts = S.R.counts.filter((r) => (q < 0 || r.j === q) && r.pred > 0 && r.pred < 1 && r.share > 0 && r.share < 1), marked = S.R.marked.filter((r) => q < 0 || r.j === q);
    if (counts.length < 2) return () => false;
    const ends = (key) => counts.reduce((m, r) => [r[key] < m[0][key] ? r : m[0], r[key] > m[1][key] ? r : m[1]], [counts[0], counts[0]]);
    const place = (r) => { const p = cv._at(r.u, r.j); return [(p.clientX - rc.left) * k, (p.clientY - rc.top) * k]; };
    const [xa, xb] = ends("pred"), [ya, yb] = ends("share"); if (xa.pred === xb.pred || ya.share === yb.share) return () => false;
    const X = (v) => place(xa)[0] + (v - xa.pred) * (place(xb)[0] - place(xa)[0]) / (xb.pred - xa.pred), Y = (v) => place(ya)[1] + (v - ya.share) * (place(yb)[1] - place(ya)[1]) / (yb.share - ya.share);
    const by = (vx, vy) => marked.filter((r) => Math.abs(r.pred - vx) < 0.17 && Math.abs(r.share - vy) < 0.17).length, left = by(0.19, 0.81) < by(0.81, 0.19);
    if (cv._view.ends && Math.min(by(0.19, 0.81), by(0.81, 0.19)) > 6) return () => false;
    const g = document.createElement("canvas").getContext("2d"); g.font = picFont(11.5);
    const half = g.measureText(W.pic_mirror).width / 2 + 2, tall = 8, r2 = Math.SQRT1_2, cx = X(left ? 0.19 : 0.81) + 9 * r2, cy = Y(left ? 0.81 : 0.19) - 9 * r2;
    return (x, y, rad) => Math.abs((x - cx) * r2 + (y - cy) * r2) < half + rad && Math.abs((y - cy) * r2 - (x - cx) * r2) < tall + rad;
  };
  const cv = document.querySelector("#pic-b canvas"), q = cv._chart.q, g = cv.getContext("2d"), rc = cv.getBoundingClientRect(), css = parseFloat(cv.style.aspectRatio), k = cv.width / css, f = S.filter;
  const lum = (d) => 0.299 * d[0] + 0.587 * d[1] + 0.114 * d[2], at = (x, y) => lum(g.getImageData(Math.floor(x * k), Math.floor(y * k), 1, 1).data), paper = at(2, 2), ink = (x, y) => Math.abs(at(x, y) - paper) > 70;
  const dots = S.R.marked.filter((r) => q < 0 || r.j === q).map((r) => { const p = cv._at(r.u, r.j); return {r, x: (p.clientX - rc.left) * css / rc.width, y: (p.clientY - rc.top) * css / rc.width, rad: 3 + Math.min(Math.sqrt(r.n) / 6, 5)}; });
  const over = wordsOver(cv, q);
  const coloured = (d) => { const e = Math.ceil((d.rad + 3) * k), n = 2 * e + 1, im = g.getImageData(Math.floor(d.x * k) - e, Math.floor(d.y * k) - e, n, n).data;
    for (let i = 0; i < im.length; i += 4) { const dx = (i / 4) % n - e, dy = Math.floor(i / 4 / n) - e; if (dx * dx + dy * dy <= e * e && Math.max(im[i], im[i + 1], im[i + 2]) - Math.min(im[i], im[i + 1], im[i + 2]) > 40) return true; }
    return false; };
  const four = (d, e) => [[e, 0], [-e, 0], [0, e], [0, -e]].filter(([dx, dy]) => ink(d.x + dx - 0.4 * Math.sign(dx), d.y + dy - 0.4 * Math.sign(dy)) || ink(d.x + dx + 0.4 * Math.sign(dx), d.y + dy + 0.4 * Math.sign(dy))).length;
  return dots.map((d) => { const swapped = d.r.kind === "swapped", gap = (o) => Math.hypot(o.x - d.x, o.y - d.y) - o.rad - d.rad, others = dots.filter((o) => o !== d);
    return {poll: S.T.units[d.r.u], q: d.r.j, kind: d.r.kind, swapped, ballots: d.r.n, rad: Math.round(d.rad * 10) / 10, shown: !f || ((!f.kind || d.r.kind === f.kind) && (f.question == null || f.question < 0 || d.r.j === f.question)),
      fill: [[0, 0], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]].filter(([dx, dy]) => ink(d.x + dx * d.rad, d.y + dy * d.rad)).length, edge: four(d, swapped ? d.rad - 1.8 : d.rad), out: four(d, d.rad + 3), under: others.some((o) => Math.abs(o.r.z) >= Math.abs(d.r.z) && gap(o) < 1.5), alone: others.every((o) => gap(o) > 5), words: over(d.x, d.y, d.rad) || coloured(d)}; });
});
/* -> what is wrong with the marked dots as painted, if anything. (A dot that lies under another, or under the picture's own
   words, is not looked at here.) */
const dotsWrong = (dots) => dots.filter((d) => !d.under && !d.words).map((d) => {
  const where = `${d.poll}, question ${d.q + 1} (${d.ballots} ballots)`;
  if (d.edge < 3) return `${where}: no dot of ${d.rad} pixels is painted at its place (${d.edge} of 4 points of its edge in ink)`;
  if ((d.fill >= 3) !== d.swapped || (!d.swapped && d.fill > 1)) return `${where}: the dot is ${d.swapped ? "open, and the count looks swapped" : "filled, and the count does not look swapped"} (ink at ${d.fill} of 5 points within it)`;
  // (one of the picture's lines can pass a dot and take two of the four points outside it, the marking line beside a count that is only just marked; a dot that is too large takes them all)
  if (d.alone && d.out >= 3) return `${where}: the dot is larger than ${d.rad} pixels, which is what its ballots make it (ink at ${d.out} of 4 points outside it)`;
  return null;
}).filter(Boolean);
/* The picture under the page's filter: for every marked count on it, whether the filter keeps it and whether its dot is in full ink. */
const dotsByFilter = async (page) => (await dotsPainted(page)).map((d) => ({poll: d.poll, q: d.q, shown: d.shown, under: d.under || d.words, ink: d.edge >= 3 && (d.fill >= 3) === d.swapped}));
const wrongWay = (dots) => dots.filter((d) => !d.under && d.shown !== d.ink);
/* The same for the flat map: at every marked poll that stands alone on the map, a ring in ink (6 from the poll's place) with a
   pale edge inside it. A marked poll's own area is dark grey, so a pale point just inside the ring can only be the ring's edge. */
const mapRingsPainted = (page) => page.evaluate(() => {
  const cv = document.getElementById("map"), v = cv._view, bad = [];
  if (v.three || v.badges || cv._pin >= 0) return null;         // (the name of a poll in focus is written over its neighbours' rings)
  const g = cv.getContext("2d"), rc = cv.getBoundingClientRect(), k = cv.width / rc.width, G = S.geo, px = (x, y) => g.getImageData(Math.round(x * k), Math.round(y * k), 1, 1).data;
  for (let u = 0; u < S.T.U; u++) if (S.nmark[u] > 0 && G.shapesT[u]) {
    const f = Map2d.mainShape(u), x = v.w / 2 + (G.map.at[f * 2] - G.view.cx) * G.view.k, y = v.h / 2 - (G.map.at[f * 2 + 1] - G.view.cy) * G.view.k;
    if (x < 12 || y < 12 || x > v.w - 12 || y > v.h - 12) continue;
    const on = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => [5, 6, 7].some((r) => Math.max(...px(x + r * dx, y + r * dy).slice(0, 3)) < 60) && [3, 4, 5].some((r) => Math.min(...px(x + r * dx, y + r * dy).slice(0, 3)) > 190)).length;
    if (on < 3) bad.push(`${S.T.units[u]}: no ring is painted round it (${on} of 4 points)`);
  }
  return bad;
});
/* The marking line set to v, the pictures drawn again with no poll in focus. (Which poll is in focus when a page opens is never
   taken for granted in these checks.) */
const farTo = async (p, v) => {
  await p.page.evaluate((x) => setFar(x), v);
  await p.page.waitForFunction((x) => FAR === x && document.getElementById("busy").hidden && S.view === "page" && (!S.R || S.R.facts.far === x), v, {timeout: 120000});
  await p.page.evaluate(() => { Page.setFocus(-1); Page.go("pictures"); redraw(["pictures"]); }); await p.calm(); await p.slips();
};
/* The picture holds every mark there is, at this marking line: all the questions together, and each question on its own. With a
   poll in focus it shows that poll and no other. */
async function picturesHold(p, what) {
  let s = await picState(p.page);
  ok(s.B, what + ": a file that was checked has no picture of expected against in the file");
  eq(s.B.check, [], what + ": the picture against the check"); eq([s.B.canvases, s.B.together], [1, s.questions > 1], what + ": one picture, of all the questions together where there is more than one");
  eq([s.B.points, s.B.rings, s.B.full], [s.checked, s.marks, s.swapped], what + ": a dot for every checked count, a marked dot for every marked count, a filled one for every count that looks swapped");
  eq(s.B.far, s.far, what + ": the marking line the picture was drawn at"); eq(s.B.focus, [], what + ": no poll in focus, none drawn");
  const dots = await dotsPainted(p.page); eq(dotsWrong(dots).slice(0, 4), [], what + ": the marked dots as painted"); eq(dots.length, s.marks); if (s.marks) ok(dots.some((d) => !d.under), what + ": every marked dot lies under another, so none could be looked at");
  // each question on its own: its checked counts and its marks, and no others
  const each = await p.page.evaluate(() => { const bad = [], Q = S.T.Q, was = S.chartQ;
    for (let j = 0; j < Q; j++) { const counts = S.R.counts.filter((r) => r.j === j), marks = counts.filter((r) => r.far); if (!counts.length) continue;
      S.chartQ = j; redraw(["pictures"]);
      const B = document.getElementById("pic-b"), cv = B.querySelector("canvas"), got = [B._view.q, B._check(), cv._view.points, cv._view.rings, cv._view.full, B.querySelectorAll("canvas").length], want = [j, [], counts.length, marks.length, marks.filter((r) => r.kind === "swapped").length, 1];
      if (JSON.stringify(got) !== JSON.stringify(want)) bad.push(`${qshort(j)}: got ${JSON.stringify(got)}, wanted ${JSON.stringify(want)}`); }
    S.chartQ = was; redraw(["pictures"]); return bad; });
  eq(each.slice(0, 4), [], what + ": a question on its own: the question shown, the picture against the check, its dots, its marked dots, the filled ones, and how many pictures");
  // no picture is turned round to make questions run the same way, so nothing in the section has a word for doing it
  ok(!/\b(flip\w*|turned|opposite)\b/i.test(await p.page.evaluate(() => document.getElementById("sec-pictures").innerText)), what + ": the pictures section speaks of flipping or turning a question round");
  if (!s.marks) return s;
  const m = await p.page.evaluate(() => { const m = S.marks[0]; picFocusOn(m.u, m.j); return {u: m.u, j: m.j, counts: S.R.counts.filter((r) => r.u === m.u).length}; });
  s = await picState(p.page);
  eq(s.pin, m.u); eq([[...new Set(s.B.focus.map((x) => x.u))], s.B.focus.length], [[m.u], s.B.together ? m.counts : 1], what + ": the poll in focus on the picture is the page's, at every count it has there, and no other poll is");
  ok(s.B.focus.some((x) => x.j === m.j && x.ring), what + ": the count the poll is in focus for is not drawn in focus, as a marked dot");
  eq(s.B.check, []); eq(s.side.card, 1, what + ": its card is beside the picture"); ok(s.side.on >= 1); eq(s.floating, false, what + ": no card over the picture");
  await p.slips();
  return s;
}

check("pictures, practice file: the marked dots drawn are the marks, all together and question by question, at 6, 4.5 and 8 standard deviations, with and without a poll in focus", async (b) => {
  const p = await practice(b, {url: FULL});
  for (const v of [6, 4.5, 8]) { await farTo(p, v); const s = await picturesHold(p, "marking line " + v); if (v === 6) eq([s.marks, s.questions], [7, 6]); }
  await p.done();
});

check("pictures, other kinds of vote: the picture is drawn on pairs of names, and holds every mark, all together and pair by pair", async (b) => {
  for (const f of ["kind_contests.csv", "kind_lists.csv", "kind_rounds.csv", "kind_two_votes.csv"]) {
    const p = await opened(b, corpus(f));
    await farTo(p, 6);
    eq(await p.page.evaluate(() => [...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent)), ["Expected against in the file", "Swap pile-up"], f + ": the pictures drawn as the page opens");
    // what is picked above the picture is a pair of names (“Count”): a button for each, or a menu past 14 of them or where their names are too long for a row or two of buttons (each counted to 26 letters, and 3 for the button: over 110 in all); with one pair there is nothing to pick
    const pick = await p.page.evaluate(() => { const e = document.getElementById("chart-q"), pairs = [...new Set(S.R.counts.map((r) => r.j))].sort((x, y) => x - y); return {pairs: pairs.length, names: pairs.map((j) => qname(j)), long: pairs.reduce((n, j) => n + Math.min(26, qshort(j).length) + 3, 0), kind: e ? e.tagName : null, cap: e ? e.closest(".ctlrow").querySelector(".cap").textContent : null, said: e ? [...e.children].slice(1).map((x) => (e.tagName === "SELECT" ? x.textContent : x.title)) : []}; });
    eq([pick.kind, pick.cap, pick.said], pick.pairs < 2 ? [null, null, []] : [pick.pairs <= 14 && pick.long <= 110 ? "SPAN" : "SELECT", "Count", pick.names], f + ": what there is to pick above the picture, for " + pick.pairs + " pairs of names");
    for (const v of [6, 4.5]) { if (v !== 6) await farTo(p, v); await picturesHold(p, f + " at " + v); }
    await p.done();
  }
});

check("pictures: no marked dot lies under the picture's words (they are written before the dots)", async (b) => {
    const lost = [];
    let inBox = 0;
    for (const f of ["kind_contests.csv", "kind_rounds.csv", "kind_lists.csv", "kind_two_votes.csv"]) {
      const p = await opened(b, corpus(f));
      await farTo(p, 6);
      const pairs = await p.page.evaluate(() => [...new Set(S.R.marked.map((r) => r.j))].sort((x, y) => x - y));
      for (const j of [-1, ...(pairs.length > 1 ? pairs : [])]) {
        await p.page.evaluate((j) => { S.chartQ = j; redraw(["pictures"]); }, j); await p.calm();
        const dots = await dotsPainted(p.page);
        eq(dotsWrong(dots).slice(0, 4), [], `${f}, ${j < 0 ? "all together" : "pair " + (j + 1)}: the marked dots clear of the words, as painted`); ok(dots.filter((d) => d.words).length <= Math.max(6, dots.length / 2), `${f}: more than half of the marked dots are taken to be under the picture's words, which is not believable: ${dots.filter((d) => d.words).length} of ${dots.length}`);
        for (const d of dots.filter((d) => d.words && !d.under)) { inBox++; if (!(d.edge >= 3 && (d.swapped ? d.fill >= 3 : d.fill <= 1))) lost.push(`${f}, ${j < 0 ? "all together" : "pair " + (j + 1)}: ${d.poll}, pair ${d.q + 1} (${d.kind}): ink at ${d.edge} of 4 points of its edge and ${d.fill} of 5 within it`); }
      }
      await p.page.evaluate(() => { S.chartQ = -1; redraw(["pictures"]); }); await p.done();
    }
    ok(inBox > 0, "none of these files has a marked dot where the picture's words are, so the check looked at nothing");
    eq(lost.slice(0, 6), [], "marked dots under the picture's words that cannot be seen whole");
  });

check("pictures: a file where expected hardly varies has the picture too, with its one mark; a file with nothing marked has it with no list beside it; a file not checked has no such picture, and “More pictures” stands open", async (b) => {
  let p = await opened(b, flatVote("flat_swap.csv", 17));
  await farTo(p, 6);
  let s = await picState(p.page);
  const spread = await spreadOf(p.page); ok(spread < 0.2, "the made-up flat vote is not flat: " + spread);
  eq([s.marks, !!s.B, s.B && s.B.rings, s.B && s.B.points, s.B && s.B.check], [1, true, 1, s.checked, []], "one planted swap in a flat vote: the picture is drawn, with a dot for every checked count, and one marked dot");
  eq([await p.page.evaluate(() => [...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent)), await p.count("#chart-ranked button[data-u]"), await p.count("#far")], [["Expected against in the file", "Swap pile-up"], 1, 1], "a flat vote: the picture's heading, the rows of the list beside it, and the marking line to move");
  await picturesHold(p, "flat vote");
  await p.done();
  // nothing marked: the picture is every checked count, with no marked dot; there is no list beside it, and the marking line can still be moved
  p = await opened(b, flatVote("flat_plain.csv")); await farTo(p, 6); s = await picState(p.page);
  eq([s.marks, !!s.B, s.B && s.B.rings, s.B && s.B.points, await p.count("#pic-side"), await p.count("#far")], [0, true, 0, s.checked, 0, 1], "nothing marked: the picture, its marked dots, its dots, the list beside it, and the marking line");
  await picturesHold(p, "nothing marked");
  await p.done();
  // the practice file varies, and has the same one picture
  p = await practice(b); await farTo(p, 6); s = await picState(p.page);
  ok(await spreadOf(p.page) >= 0.2 && s.B && s.B.canvases === 1, "the practice file varies and has no picture, or more than one");
  await p.done();
  // a file that was not checked has nothing expected to draw: no such picture and no marking line; “More pictures” stands open, with one question against the other
  p = await opened(b, corpus("two_questions_few.csv")); await p.all(); s = await picState(p.page);
  eq([s.marks, s.B, await p.count("#far"), await p.page.evaluate(() => [...document.querySelectorAll("#sec-pictures h3")].map((x) => x.textContent))], [0, null, 0, ["One question against another"]], "a file not checked: marks, the picture of expected against in the file, the marking line, and the headings in the section");
  eq(await p.page.evaluate(() => [document.getElementById("more-pictures").open, document.querySelectorAll("#more-pictures .picpair canvas").length, document.querySelectorAll("#sec-pictures canvas").length]), [true, 1, 1], "a file not checked: “More pictures” open, its picture drawn, and the pictures in the section");
  const r = await pairRule(p.page); eq(r.got, r.want, "a file not checked: the dots of one question against the other"); ok(r.want[0] >= 80 && r.want[1] === 0, "a file not checked: polls drawn, and polls marked: " + r.want);
  await p.slips(); eq(await p.fits(), true);
  await p.done();
});

check("pictures: printed copies are static, light on a dark page, and hold the same marks", async (b) => {
  const p = await practice(b, {url: FULL, scheme: "dark"});
  await farTo(p, 6);
  const r = await p.page.evaluate(() => {
    const host = document.createElement("div"); document.body.append(host);
    const a = chartPart(host, {print: true, width: 720, focus: S.marks[0].u}), b = chartPart(host, {print: true, width: 720, focus: -1}), one = chartPart(host, {print: true, width: 720, q: 2}), c = pairPart(host, {print: true, width: 470});
    const cv = (x) => x.querySelector("canvas"), px = (x) => [...x.getContext("2d").getImageData(2, 2, 1, 1).data].slice(0, 3), ink = getComputedStyle(host.querySelector(".picprint .key")).color;
    const out = {a: a._check(), aw: cv(a).width, afocus: [...new Set(cv(a)._view.focus.map((x) => x.u))].join() === String(S.marks[0].u), rings: a._view.rings, b: b._check(), bfocus: cv(b)._view.focus.length, together: [a._view.together, b._view.together],
      one: [one._view.q, one._check(), cv(one)._view.rings, cv(one)._view.points], oneWant: [2, [], S.R.marked.filter((x) => x.j === 2).length, S.R.counts.filter((x) => x.j === 2).length], c: !!c,
      controls: host.querySelectorAll("button, select, input, [tabindex='0']").length, boxes: host.querySelectorAll(".picprint").length, canvases: host.querySelectorAll("canvas").length, corner: px(cv(a)), ink, pagePin: S.pin, pageQ: [S.chartQ, document.getElementById("pic-b")._view.q]};
    host.remove(); return out;
  });
  // (on paper the picture is 590 across at most, drawn at twice that so it prints sharp)
  eq([r.a, r.b, r.controls, r.boxes, r.canvases, r.aw, r.afocus, r.bfocus, r.together, r.c, r.pagePin, r.rings], [[], [], 0, 4, 4, 1180, true, 0, [true, true], true, -1, 7]);
  eq(r.one, r.oneWant, "a printed copy of one question: the question, the picture against the check, its marked dots and its dots"); eq(r.pageQ, [-1, -1], "a printed copy of one question changed what the page itself shows");
  eq(r.corner, [255, 255, 255], "a printed copy is drawn on white whatever the page is wearing"); ok(Number(r.ink.match(/\d+/)[0]) < 128, "its key is in dark ink: " + r.ink);
  await p.done();
});

/* The picture under "More pictures", for questions, beside its rule: a dot for every poll with a result on the question across
   (and on the question up, where one is chosen), and a ring where the poll is marked on either of them. */
const pairRule = (page) => page.evaluate(() => {
  const cv = document.querySelector("#more-pictures .picpair canvas"), T = S.T, Q = T.Q, a = cv._view.across, b = cv._view.up, ok = (u, j) => Number.isFinite(T.arr[u * Q + j]) && T.valid[u * Q + j] >= Sniff.MIN_N;
  let points = 0, rings = 0, full = 0; const ringed = [];
  for (let u = 0; u < T.U; u++) {
    if (!ok(u, a) || (b >= 0 && !ok(u, b))) continue;
    if (b < 0) { let n = 0; for (let k = 0; k < Q; k++) if (k !== a && ok(u, k)) n++; if (!n) continue; }
    points++;
    const ra = S.byPoll[u][a], rb = b >= 0 ? S.byPoll[u][b] : null, hit = (ra && ra.far && ra) || (rb && rb.far && rb) || null;
    if (hit) { rings++; ringed.push(u); if (hit.kind === "swapped") full++; }
  }
  const box = document.querySelector("#more-pictures .morepics");
  return {a, b, want: [points, rings, full], got: [cv._view.points, cv._view.rings, cv._view.full], ringed, key: box.querySelector(".key").innerText, words: box.innerText, qa: qshort(a), qb: b >= 0 ? qshort(b) : null,
    on: [[...document.querySelectorAll("#q-across button[aria-pressed=true]")].map((x) => Number(x.dataset.q)), [...document.querySelectorAll("#q-up button[aria-pressed=true]")].map((x) => Number(x.dataset.q))]};
});
/* A ring on a picture of dots that has room round it: where it is in the window. */
const clearRing = (page, sel, polls) => page.evaluate(([sel, polls]) => {
  const cv = document.querySelector(sel), at = polls.map((u) => ({u, ...cv._at(u)})).filter((p) => p.clientX != null);
  const one = at.find((p) => p.u !== S.pin && at.every((q) => q === p || Math.hypot(q.clientX - p.clientX, q.clientY - p.clientY) > 16)) || at.find((p) => p.u !== S.pin);
  return one ? {u: one.u, x: one.clientX, y: one.clientY, name: S.T.names[one.u]} : null;
}, [sel, polls]);
/* Pointing at a count on a picture shows a tip and brings nothing into focus; a click brings its poll into focus, with one card
   (the one beside the pictures) and nothing over the picture; a second click opens the poll. */
async function tipThenFocusThenOpen(p, sel, at, what) {
  const start = await p.page.evaluate(() => S.pin);
  await p.page.mouse.move(at.x, at.y); await p.page.waitForFunction(() => !document.getElementById("tip").hidden);
  has(await p.page.evaluate(() => document.getElementById("tip").innerText), at.name, what + ": the tip names the poll under the pointer"); await p.slips();
  eq(await p.page.evaluate(() => [S.pin, !!document.getElementById("pcard")]), [start, false], what + ": pointing brought a poll into focus, or put a card over the picture");
  await p.page.mouse.click(at.x, at.y); await p.page.waitForFunction((u) => S.pin === u, at.u);
  const f = await focusCards(p.page);
  eq([f.pin, f.B, f.beside + f.floating + f.opened, f.floating], [at.u, at.u, 1, 0], what + ": the poll in focus, the poll drawn in focus on “Expected against in the file”, the cards up for it, cards over the picture");
  ok(await p.page.evaluate(([sel, u]) => document.querySelector(sel)._view.focus.some((x) => x.u === u), [sel, at.u]), what + ": the picture that was clicked does not show the poll in focus");
  eq(await p.count("#poll-dialog[open]"), 0, what + ": the first click opened the poll outright"); await p.slips();
  await p.page.mouse.click(at.x, at.y); await p.page.waitForSelector("#poll-dialog[open] .card");
  has(await p.text("#poll-dialog"), at.name, what + ": the second click"); await p.slips();
  await p.page.keyboard.press("Escape"); await p.page.waitForFunction(() => !document.getElementById("poll-dialog").open);
  eq(await p.page.evaluate(() => S.pin), at.u, what + ": closing the opened poll took it out of focus");
}

check("pictures: the question buttons: “All” is every checked count with a marked dot for every mark, a question picked is that question's counts and marks, and past 14 questions the buttons are a menu; a click on a marked dot brings its poll into focus before it opens it", async (b) => {
  /* The picture and what is picked above it, beside the check's own counts and marks, question by question. */
  const B = (page) => page.evaluate(() => { const b = document.getElementById("pic-b"), v = b._view, pick = document.getElementById("chart-q"), by = S.T.questions.map(() => [0, 0]); for (const r of S.R.counts) { by[r.j][0]++; if (r.far) by[r.j][1]++; }
    return {q: v.q, together: v.together, held: S.chartQ, panels: [...b.querySelectorAll("canvas")].map((c) => [c._chart.q, c._chart.counts, c._chart.marked, c._view.points, c._view.rings]), check: b._check(), cap: pick.closest(".ctlrow").querySelector(".cap").textContent,
      on: pick.tagName === "SELECT" ? Number(pick.value) : [...pick.querySelectorAll("button")].map((x) => [x.textContent, x.getAttribute("aria-pressed"), Number(x.dataset.q)]), menu: pick.tagName === "SELECT" ? [...pick.options].map((x) => [x.textContent, Number(x.value)]) : null,
      all: S.R.counts.length, marks: S.R.marked.length, byQ: by, names: S.T.questions.map((_, j) => [qshort(j), qname(j)])}; });
  const p = await practice(b);
  await p.all(); await p.page.evaluate(() => Page.setFocus(-1)); await p.go("pictures"); await p.into("#chart-q");
  const shows = async (q, what) => {
    await p.page.waitForFunction((q) => document.getElementById("pic-b")._view.q === q, q); await p.calm(); await p.slips();
    const s = await B(p.page), want = q < 0 ? [s.all, s.marks] : s.byQ[q];
    eq([s.together, s.held, s.check], [q < 0, q, []], what + ": all together or not, the question the page holds as picked, and the picture against the check");
    eq(s.panels, [[q, want[0], want[1], want[0], want[1]]], what + ": one picture: what it is of, the counts and marks it was given, and the dots and marked dots it drew, against the check's own");
    eq(s.on, [["All", String(q < 0), -1], ...s.names.map((n, j) => [n[0], String(j === q), j])], what + ": the buttons, and the one shown as pressed");
    eq(dotsWrong(await dotsPainted(p.page)).slice(0, 4), [], what + ": the marked dots as painted"); eq(await p.fits(), true);
    return s;
  };
  let s = await shows(-1, "as it opens"); eq(s.cap, "Question");
  ok(s.byQ.filter((x) => x[1] > 0).length >= 2 && s.byQ.some((x) => x[1] === 0), "the practice file should have marks on two questions and none on some other: " + s.byQ.map((x) => x[1]));
  // each question in turn, by its button: that question's counts and its marks, and no others
  for (let j = 0; j < s.byQ.length; j++) { ok(await p.press(`#chart-q button[data-q="${j}"]`), "a question's button cannot be pressed"); await shows(j, `question ${j + 1} picked`); }
  // by keyboard: “All” again, then a question
  await p.page.focus("#chart-q button[data-q='-1']"); await p.page.keyboard.press("Enter"); await shows(-1, "“All”, by keyboard");
  await p.page.focus("#chart-q button[data-q='2']"); await p.page.keyboard.press("Enter"); await shows(2, "question 3, by keyboard");
  // what is picked stays picked when the section is drawn again, and when the marking line is moved and the file is checked again
  await p.page.evaluate(() => redraw(["pictures"])); await shows(2, "the section drawn again");
  const at6 = s.marks;
  await p.page.evaluate(() => setFar(4)); await p.page.waitForFunction(() => FAR === 4 && document.getElementById("busy").hidden && S.R.facts.far === 4, null, {timeout: 120000}); await p.all();
  await p.page.evaluate(() => Page.setFocus(-1)); s = await shows(2, "the marking line at 4"); ok(s.marks > at6, `at 4 the file should have more marks than at 6: ${s.marks} against ${at6}`);
  await p.page.evaluate(() => setFar(6)); await p.page.waitForFunction(() => FAR === 6 && document.getElementById("busy").hidden && S.R.facts.far === 6, null, {timeout: 120000}); await p.all();
  await p.page.evaluate(() => Page.setFocus(-1)); await p.go("pictures"); await p.into("#chart-q");
  ok(await p.press("#chart-q button[data-q='-1']"), "“All” cannot be pressed"); await shows(-1, "“All” again");
  // a marked dot: a tip, then focus, then the poll opened
  const m = await p.page.evaluate(() => { const m = S.marks[1]; return {u: m.u, j: m.j, name: m.name}; });
  await p.into("#pic-b canvas");
  const at = await p.page.evaluate((m) => document.querySelector("#pic-b canvas")._chart.near(m.u, m.j), m);
  await tipThenFocusThenOpen(p, "#pic-b canvas", {...at, u: m.u, name: m.name}, "a marked dot on the picture");
  const tip = await p.page.evaluate((m) => { const r = S.byPoll[m.u][m.j]; return picTip(r); }, m);
  ok(tip.length === 4 && tip[1].startsWith("In the file:") && tip[2].startsWith("Expected:") && tip[3].includes("standard deviations from expected"), "the tip's four lines: " + JSON.stringify(tip));
  eq((await B(p.page)).q, -1, "a click on a dot while all the questions are shown picked one question");
  await p.done();
  // past 14 questions the buttons are a menu, with every question's full name, and it does the same
  const w = await opened(b, wideVote("wide_pick.csv", 16, 3)); await w.all(); await w.page.evaluate(() => Page.setFocus(-1)); await w.go("pictures");
  let sw = await B(w.page);
  eq([sw.on, sw.menu.map((x) => x[1]), sw.menu[0][0], sw.menu.slice(1).map((x) => x[0]), sw.cap], [-1, [-1, ...sw.names.map((_, j) => j)], "All together", sw.names.map((n) => n[1]), "Question"], "16 questions: what the menu shows as picked, what it offers, and its words");
  eq([sw.together, sw.check, sw.panels], [true, [], [[-1, sw.all, sw.marks, sw.all, sw.marks]]], "16 questions, all together");
  ok(sw.byQ[2][1] >= 1 && sw.byQ[15][1] === 0, "the made-up vote should have a mark on question 3 and none on question 16");
  for (const j of [2, 15, 0]) {
    await w.page.selectOption("#chart-q", String(j)); await w.page.waitForFunction((j) => document.getElementById("pic-b")._view.q === j, j); await w.calm(); await w.slips();
    sw = await B(w.page); eq([sw.together, sw.held, sw.on, sw.check, sw.panels], [false, j, j, [], [[j, ...sw.byQ[j], ...sw.byQ[j]]]], `16 questions, question ${j + 1} chosen from the menu`);
    eq(dotsWrong(await dotsPainted(w.page)).slice(0, 4), [], `16 questions, question ${j + 1}: the marked dots as painted`);
  }
  await w.page.selectOption("#chart-q", "-1"); await w.page.waitForFunction(() => document.getElementById("pic-b")._view.q === -1); await w.calm();
  sw = await B(w.page); eq([sw.together, sw.held, sw.on, sw.check], [true, -1, -1, []], "16 questions, all together again"); eq(await w.fits(), true);
  await w.done();
});

check("pictures: the swap pile-up places every count where a swap would be past the marking line, on the question the picture above it shows; its zoom holds the counts of its part of the line, goes to the count in focus, and moves with the pointer and the keys; a count in the zoom can be clicked", async (b) => {
  /* The pile-up beside the check's own counts: in which counts a swap would land past the marking line, where each sits between "as expected" (0)
     and "swapped" (1), and which of them fall in the 17 bars round the middle of the zoom. Worked out here, not asked of the page. */
  const V = (page) => page.evaluate(() => { const p = document.getElementById("pic-pile"), v = p._view, q = v.q, at = (r) => Math.round(Math.min(1.6, Math.max(-0.6, (r.share - r.pred) / (1 - 2 * r.pred))) / 0.02);
    const own = S.R.counts.filter((r) => r.zrev >= FAR && (q < 0 || r.j === q)), k = Math.round(v.zoom.at / 0.02), inside = own.filter((r) => Math.abs(at(r) - k) <= 8);
    const fu = S.pin, fj = fu >= 0 ? picQOf(fu) : -1, fr = fu >= 0 ? own.find((r) => r.u === fu && r.j === fj) : null;
    return {q, finder: document.getElementById("pic-b")._view.q, shown: v.shown, want: own.length, marks: v.marks, wantMarks: own.filter((r) => r.far).length, k, n: v.zoom.n, wantN: inside.length, marked: v.zoom.marked, wantMarked: inside.filter((r) => r.far).length, full: v.zoom.full, wantFull: inside.filter((r) => r.far && r.kind === "swapped").length, swapped: S.R.counts.filter((r) => r.far && r.kind === "swapped").length,
      bad: p._check(), all: S.verdict.numbers.seen, status: p.querySelector(".pilestatus").textContent, pin: fu, focusK: fr ? at(fr) : null, heads: [...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent), note: p.querySelector(".pilenote").textContent, every: S.R.counts.filter((r) => q < 0 || r.j === q).length}; });
  const holds = async (p, what) => { await p.calm(); const s = await V(p.page);
    eq([s.q, s.shown, s.marks, s.n, s.marked, s.full, s.bad], [s.finder, s.want, s.wantMarks, s.wantN, s.wantMarked, s.wantFull, []], what + ": the question of the picture above it, the counts and marks placed, the counts and marks in the zoom, and the picture against the check");
    has(s.status, s.n === 1 ? "1 count" : s.n.toLocaleString("en-CA") + " counts", what + ": the zoom's words say how many counts it holds"); has(s.note, s.shown.toLocaleString("en-CA") + " counts", what + ": the line under it says how many counts are placed");
    if (s.every > s.shown) has(s.note, (s.every - s.shown).toLocaleString("en-CA"), what + ": and how many are not");
    return s; };
  const p = await practice(b);
  await p.go("pictures"); await p.into("#pic-pile");
  let s = await holds(p, "to start with");
  eq([s.heads, s.shown, s.all, s.marks, s.swapped], [["Expected against in the file", "Swap pile-up"], 2315, 1812, 7, 5], "the two pictures, the counts placed (more than the “Checked” bar's number of counts a swap would stand out in: the cut is the marking line itself), the marks among them, and the counts that look swapped in the file");
  eq([s.k, s.marked >= 5], [s.focusK, true], "to start with the zoom is at the count in focus, which looks swapped, and holds the swapped counts");
  // a step to the next poll: the zoom goes to its count
  await p.page.click("#step-next"); s = await holds(p, "after “Next”"); eq(s.k, s.focusK, "after “Next” the zoom is at the new poll's count");
  // the question buttons above: the pile-up shows that question, and “All” again
  await p.page.click('#chart-q button[data-q="2"]'); await p.page.waitForFunction(() => document.getElementById("pic-pile")._view.q === 2); s = await holds(p, "Q3 picked"); eq([s.q, s.shown < 2315], [2, true], "Q3 picked: the pile-up is of Q3 alone");
  await p.page.click('#chart-q button[data-q="-1"]'); await p.page.waitForFunction(() => document.getElementById("pic-pile")._view.q === -1); s = await holds(p, "“All” again"); eq(s.shown, 2315);
  // the keys: Home is "as expected", End is "swapped", the arrows move the zoom three bars
  await p.page.mouse.move(3, 3);      // off the pictures: a pointer resting where the picture comes to lie would move the zoom, as it should
  await p.page.focus("#pic-pile canvas");
  await p.page.keyboard.press("Home"); s = await holds(p, "Home"); eq([s.k, s.marked, s.n > 1000], [0, 0, true], "Home: the zoom is at “as expected”, where most counts are and none is marked");
  await p.page.keyboard.press("End"); s = await holds(p, "End"); eq([s.k, s.n, s.marked, s.full], [50, 6, 6, 5], "End: the zoom is at “swapped”, and holds every count that looks swapped in the file, one other marked count and nothing else");
  await p.page.keyboard.press("ArrowLeft"); s = await holds(p, "left arrow"); eq(s.k, 47, "the left arrow moves the zoom three bars");
  // the pointer along the line moves the zoom; in the zoom it does not, and a click on a count there puts its poll in focus
  const box = await p.page.locator("#pic-pile canvas").boundingBox(), X = (f) => box.x + 46 + (f + 0.6) / 2.2 * (box.width - 60);
  await p.page.mouse.move(X(0), box.y + box.height - 50); s = await holds(p, "the pointer at “as expected”"); eq(s.k, 0, "the zoom follows the pointer along the line");
  await p.page.mouse.move(X(1), box.y + box.height - 50); s = await holds(p, "the pointer at “swapped”"); eq(s.k, 50, "the zoom follows the pointer to “swapped”");
  const other = await p.page.evaluate(() => { const cv = document.querySelector("#pic-pile canvas"); for (const m of S.marks) { if (m.u === S.pin) continue; const at = cv._zoomAt(m.u, m.j); if (at) return {u: m.u, x: at.clientX, y: at.clientY}; } return null; });
  ok(other, "no other marked count in the zoom at “swapped” to click");
  await p.page.mouse.move(other.x, other.y); s = await holds(p, "the pointer on a count in the zoom"); eq(s.k, 50, "with the pointer in the zoom, the zoom stays where it is");
  await p.page.mouse.click(other.x, other.y); await p.calm();
  eq(await p.page.evaluate(() => S.pin), other.u, "a click on a count in the zoom puts its poll in focus");
  // the marking line moved: the cut moves with it, and the picture still holds the counts of the new cut
  await farTo(p, 4.5); s = await holds(p, "marking line at 4.5"); ok(s.shown > 2315, `marking line at 4.5: more counts are placed than at 6 (${s.shown} against 2,315)`);
  await farTo(p, 6); await holds(p, "marking line back at 6");
  // a filter: marks outside it are drawn faint, and the key counts the ones kept
  await p.page.evaluate(() => Page.setFilter({kind: "swapped"})); s = await holds(p, "filter: looks swapped");
  eq(await p.page.evaluate(() => document.querySelector("#pic-pile .key").textContent), "CountsLooks swapped 5", "filter: the pile-up's key");
  eq(await p.fits(), true); await p.done();
  // a file that was not checked has no pile-up; a file on pairs of names has one that holds what its check holds
  const k = await opened(b, corpus("kind_contests.csv")); await k.go("pictures");
  const g = await k.page.evaluate(() => { const p = document.getElementById("pic-pile"); return p ? {shown: p._view.shown, want: S.R.counts.filter((r) => r.zrev >= FAR).length, bad: p._check()} : null; });
  if (g) eq([g.shown, g.bad], [g.want, []], "pairs of names: the counts placed are the ones where a swap would be past the marking line, and the picture against the check");
  await k.done();
});

check("pictures: with a question picked, a step to a poll marked on another question takes the picture to that question, and so does a row of the list; with “All” picked the picture stays as it is", async (b) => {
  const p = await practice(b);
  await p.all(); await p.go("pictures"); await p.into("#chart-q");
  // the polls to check in the stepper's order, each with the question its furthest marked count is on (worked out here from the
  // check's own counts); and two that follow one another on different questions
  const order = await p.page.evaluate(() => { const out = []; for (let u = 0; u < S.T.U; u++) { let best = null; for (const r of S.byPoll[u]) if (r && r.far && (!best || Math.abs(r.z) > Math.abs(best.z))) best = r; if (best) out.push({u, j: best.j, z: Math.abs(best.z)}); } return out.sort((x, y) => y.z - x.z); });
  eq(order.map((x) => x.u), await stepOrder(p.page));
  const i = order.findIndex((x, k) => k + 1 < order.length && order[k + 1].j !== x.j);
  ok(i >= 0, "the practice file should have two polls, one after the other in the stepper, marked on different questions");
  const A = order[i], Z = order[i + 1], C = order.find((x) => x.j === A.j && x.u !== A.u);
  ok(C, "the practice file should have two polls marked on the same question");
  const pic = () => p.page.evaluate(() => { const b = document.getElementById("pic-b"), cv = b.querySelector("canvas"); return {q: b._view.q, held: S.chartQ, check: b._check(), pressed: [...document.querySelectorAll("#chart-q button[aria-pressed=true]")].map((x) => Number(x.dataset.q)), focus: cv._view.focus, mine: cv.__mine || 0, pin: S.pin,
    dots: [cv._view.points, b._view.q < 0 ? S.R.counts.length : S.R.counts.filter((r) => r.j === b._view.q).length], beside: [...document.querySelectorAll("#pic-focus .card")].map((c) => Number(c.dataset.u)), canvases: b.querySelectorAll("canvas").length}; });
  // (the picture is given a mark of ours: one that is drawn again has lost it)
  const mark = () => p.page.evaluate(() => { document.querySelector("#pic-b canvas").__mine = 1; });
  const on = async (x, what, again) => {
    await p.page.waitForFunction(([u, j]) => S.pin === u && document.getElementById("pic-b")._view.q === j, [x.u, x.j]).catch(async () => { throw new Error(`${what}: the poll in focus and the question shown are ${JSON.stringify(await p.page.evaluate(() => [S.pin, document.getElementById("pic-b")._view.q]))}, wanted ${JSON.stringify([x.u, x.j])}`); });
    await p.calm(); await p.slips(); const s = await pic();
    eq([s.held, s.pressed, s.check, s.canvases, s.dots[0] === s.dots[1]], [x.j, [x.j], [], 1, true], what + ": the question the page holds as picked, the button shown as pressed, the picture against the check, how many pictures, and whether its dots are that question's counts");
    eq([s.focus, s.beside], [[{u: x.u, j: x.j, ring: true}], [x.u]], what + ": drawn in focus on the picture (the poll's count on that question, a marked dot), and the card beside it");
    eq(s.mine, again ? 0 : 1, what + (again ? ": the picture was not drawn again for the other question" : ": the picture was drawn again though the question did not change"));
    await mark();
  };
  const next = () => p.press("#bar-focus button", "Next"), prev = () => p.press("#bar-focus button", "Previous");
  await p.page.evaluate((u) => Page.setFocus(u), A.u); await p.calm();
  ok(await p.press(`#chart-q button[data-q="${A.j}"]`), "the question's button cannot be pressed"); await on(A, "a question picked, with a poll marked on it in focus", true);
  ok(await next(), "Next cannot be pressed"); await on(Z, "Next, to a poll marked on another question", true);
  ok(await prev(), "Previous cannot be pressed"); await on(A, "Previous, back to the poll marked on the first question", true);
  // a row of the list beside the picture does the same; and a poll marked on the question that is shown leaves the picture as it is
  await p.page.click(`#chart-ranked button[data-u="${Z.u}"]`); await on(Z, "a row of the list, of a poll marked on another question", true);
  await p.page.click(`#chart-ranked button[data-u="${A.u}"]`); await on(A, "a row of the list, back", true);
  await p.page.click(`#chart-ranked button[data-u="${C.u}"]`); await on(C, "a row of the list, of a poll marked on the question that is shown", false);
  // with “All” picked the picture shows every question, and a step changes only which poll is drawn in focus
  await p.page.evaluate((u) => Page.setFocus(u), A.u); await p.go("pictures"); await p.into("#chart-q");
  ok(await p.press("#chart-q button[data-q='-1']"), "“All” cannot be pressed"); await p.page.waitForFunction(() => document.getElementById("pic-b")._view.q === -1); await p.calm(); await mark();
  for (const [x, step, what] of [[Z, next, "Next"], [A, prev, "Previous"]]) {
    ok(await step(), what + " cannot be pressed"); await p.page.waitForFunction((u) => S.pin === u, x.u); await p.calm(); await p.slips();
    const s = await pic();
    eq([s.q, s.held, s.pressed, s.check, s.mine, s.dots[0] === s.dots[1]], [-1, -1, [-1], [], 1, true], `“All” picked, ${what}: the question shown, the one held, the button pressed, the picture against the check, whether it is the same drawing, and whether its dots are every checked count`);
    eq([[...new Set(s.focus.map((f) => f.u))], s.focus.some((f) => f.j === x.j && f.ring), s.beside], [[x.u], true, [x.u]], `“All” picked, ${what}: the poll drawn in focus, its marked count among its dots, and the card beside the picture`);
  }
  await p.done();
});

check("pictures: “More pictures” opens one question against another: a ring for each poll marked on either question, at every choice, and a click on a ring brings its poll into focus", async (b) => {
  const p = await practice(b);
  await p.all(); await p.go("pictures");
  eq(await p.page.evaluate(() => [document.getElementById("more-pictures").open, document.querySelectorAll("#more-pictures canvas").length]), [false, 0], "closed to start with, and not drawn");
  has(await p.text("#more-pictures summary"), "More pictures");
  await p.into("#more-pictures"); await p.page.click("#more-pictures summary");
  await p.page.waitForSelector("#more-pictures .picpair canvas"); await p.calm();
  has(await p.text("#more-pictures h3"), "One question against another");
  const drawn = (a, up) => p.page.waitForFunction(([a, up]) => { const cv = document.querySelector("#more-pictures .picpair canvas"); return !!cv && cv._view.across === a && cv._view.up === up; }, [a, up]);
  const holds = async (what, a, up) => {
    await drawn(a, up); await p.calm(); await p.slips();
    const r = await pairRule(p.page);
    eq(r.got, r.want, `${what}: dots, rings and filled rings against the marks on the two questions`); eq(r.on, [[a], [up]], what + ": the choices that are shown as pressed");
    if (r.want[1]) { has(r.key, r.qa, what + ": the key names the question across"); if (r.qb) has(r.key, r.qb, what + ": the key names the question up"); }
    ok(!/\b(flip\w*|turned|opposite)\b/i.test(r.words), what + ": the picture speaks of flipping or turning a question round");
    eq(await p.page.evaluate(() => document.getElementById("more-pictures").open), true, what + ": the picture closed itself"); eq(await p.fits(), true);
    return r;
  };
  let r = await holds("as it opens", 0, -1);
  // another question across; a question up; the two the other way round; the arrows
  await p.page.click("#q-across button[data-q='2']"); r = await holds("question 3 across", 2, -1); ok(r.want[1] >= 1, "the practice file's planted mistakes on question 3 are not ringed");
  await p.page.click("#q-up button[data-q='0']"); r = await holds("question 3 across, question 1 up", 2, 0);
  await p.page.click("#q-swap"); r = await holds("the two the other way round", 0, 2);
  await p.page.click("#q-up-next"); await holds("the next question up", 0, 3);
  await p.page.click("#q-up-prev"); r = await holds("and back", 0, 2);
  // a ring: a tip, then focus, then the poll opened
  await p.into("#more-pictures .picpair canvas");
  const at = await clearRing(p.page, "#more-pictures .picpair canvas", r.ringed);
  ok(at, "no ring to click");
  await tipThenFocusThenOpen(p, "#more-pictures .picpair canvas", at, "a ring on one question against another");
  // it stays open when the page is drawn again, and closes when asked
  await p.page.evaluate(() => redraw(["pictures"])); await holds("drawn again", 0, 2);
  await p.page.click("#more-pictures summary"); await p.page.waitForFunction(() => !document.getElementById("more-pictures").open && !document.querySelector("#more-pictures canvas"));
  await p.done();
  // votes between names: one line of the results against another
  const q = await opened(b, corpus("kind_two_votes.csv"));
  await q.all(); await q.go("pictures"); await q.into("#more-pictures"); await q.page.click("#more-pictures summary");
  await q.page.waitForSelector("#more-pictures .picpair canvas"); await q.calm(); await q.slips();
  const L = () => q.page.evaluate(() => { const pic = document.querySelector("#more-pictures .picpair"), cv = pic.querySelector("canvas"); return {...pic._lines, view: [cv._view.points, cv._view.rings], marked: S.nmark.filter(Boolean).length, picks: [Number(document.getElementById("cl-across").value), Number(document.getElementById("cl-up").value)], options: document.getElementById("cl-across").options.length}; });
  let l = await L();
  ok(l.cols >= 2 && l.options === l.cols, "lines of the results to choose from: " + l.cols); eq(l.view, [l.points, l.rings], "the picture's dots and rings"); eq(l.picks, [l.a, l.b], "the two menus show what is drawn");
  ok(l.points >= 100 && l.rings >= 1 && l.rings <= l.marked, `dots ${l.points}, rings ${l.rings}, marked polls ${l.marked}`);
  await q.page.click("#q-swap"); await q.page.waitForFunction(([a, b2]) => { const pic = document.querySelector("#more-pictures .picpair"); return !!pic && !!pic._lines && pic._lines.a === b2 && pic._lines.b === a; }, [l.a, l.b]); await q.calm(); await q.slips();
  const l2 = await L(); eq([l2.points, l2.rings, l2.picks], [l.points, l.rings, [l.b, l.a]], "the two the other way round");
  eq(await q.fits(), true);
  await q.into("#more-pictures .picpair canvas");
  const at2 = await clearRing(q.page, "#more-pictures .picpair canvas", await q.page.evaluate(() => S.marks.slice(0, 40).map((m) => m.u)));
  ok(at2, "no marked poll on the picture to click");
  await q.page.mouse.click(at2.x, at2.y); await q.page.waitForFunction(() => S.pin >= 0);
  const f = await focusCards(q.page); eq([f.B, f.beside + f.floating + f.opened, f.floating], [f.pin, 1, 0], "a click on the picture: the poll drawn in focus on “Expected against in the file”, one card, none over the picture"); await q.slips();
  await q.done();
});

/* The slider itself, moved as a hand moves it. */
const slide = (page, v) => page.evaluate((v) => { const r = document.getElementById("far"); r.value = String(v); r.dispatchEvent(new Event("input", {bubbles: true})); r.dispatchEvent(new Event("change", {bubbles: true})); }, v);
check("the marking-line slider moves the marks, the picture, the cards, the summary, the stamp and the CSV together", async (b) => {
  const p = await practice(b);
  await p.all(); await p.go("pictures");
  eq(await p.count("#far-note"), 0, "at the usual line the summary says nothing about it"); eq([await p.text("#far-out"), await p.page.getAttribute("#far", "aria-label")], ["6 standard deviations", "Mark at 6 or more standard deviations from expected"], "the words beside the slider, and the slider's own name");
  const agree = async (v) => {
    await p.page.waitForFunction((x) => FAR === x && document.getElementById("busy").hidden && S.R.facts.far === x, v); await p.all();
    const s = await p.page.evaluate(() => { const B = document.getElementById("pic-b"), cv = B.querySelector("canvas"), polls = new Set(S.marks.map((m) => m.u)).size;
      return {n: S.marks.length, polls, checked: S.R.counts.length, least: Math.min(...S.R.marked.map((r) => Math.abs(r.z))), B: [B._check(), B._view.rings, cv._view.points, cv._view.far], cards: document.querySelectorAll("#cards .card").length, head: document.getElementById("head-n").textContent, counts: document.getElementById("head-counts").textContent, ranked: document.querySelectorAll("#chart-ranked button[data-u]").length, slider: Number(document.getElementById("far").value), out: document.getElementById("far-out").textContent, label: document.getElementById("far").getAttribute("aria-label")}; });
    ok(s.least >= v, `at ${v}: a count nearer than the line is marked`);
    eq(s.B, [[], s.n, s.checked, v], `at ${v}: the picture: against the check, its marked dots, its dots, and the marking line it was drawn at`);
    eq(s.cards, Math.min(s.polls, 24), `at ${v}: the cards`); has(s.head, `${s.polls} poll`, `at ${v}: the headline`); has(s.counts, `${s.n} count`, `at ${v}`);
    ok(s.ranked >= 1 && s.ranked <= s.n, `at ${v}: the list of the furthest`); eq(s.slider, v); eq([s.out, s.label], [`${v} standard deviations`, `Mark at ${v} or more standard deviations from expected`], `at ${v}: the words beside the slider, and the slider's own name`);
    const csv = cells(fs.readFileSync(await p.save(() => p.press("#btn-csv")), "utf8").replace(/^﻿/, ""));
    eq(csv.length - 1, s.n, `at ${v}: rows in the CSV`); ok(csv.slice(1).every((r) => r[csv[0].indexOf("Marking line")] === String(v)), `at ${v}: the CSV's marking line`);
    return s;
  };
  const at6 = await agree(6);
  eq(at6.n, 7);
  await slide(p.page, 4); const at4 = await agree(4);
  ok(at4.n > at6.n, `a lower line marks more (${at6.n} at 6, ${at4.n} at 4)`);
  has(await p.text("#far-note"), "marking line 4, not the usual 6"); has(await p.text("#foot .stamp"), "marking line 4"); has(await p.text("#readstrip"), "marking line 4");
  await slide(p.page, 9); const at9 = await agree(9); ok(at9.n <= at6.n, "a higher line marks no more");
  await p.page.click("#far-reset"); const back = await agree(6);
  eq([back.n, await p.count("#far-note"), await p.count("#far-reset")], [7, 0, 0]); ok(!(await p.text("#foot .stamp")).includes("marking line"), "the stamp still names a marking line at the usual one");
  await p.done();
});

check("the slider moved quickly, several times, on a file checked in the background: the busy line goes away and the last line set is the one shown", async (b) => {
  const p = await opened(b, corpus("kind_lists.csv"));
  eq(await p.page.evaluate(() => !!S.away), false, "a small file is checked at once");
  const here = {};
  for (const v of [6, 5.5]) { await farTo(p, v); here[v] = await p.page.evaluate(() => S.marks.map((m) => m.unit + "/" + m.q + "/" + m.kind).sort()); }
  await p.page.evaluate(() => { AWAY_FROM = 1; setFar(6); });
  await p.page.waitForFunction(() => FAR === 6 && document.getElementById("busy").hidden && S.R.facts.far === 6, null, {timeout: 120000});
  if (!(await p.page.evaluate(() => S.cap.worker && !!S.away))) { console.log("        # this browser gives the page no background work: the quick moves are checked on the page itself"); }
  else eq(await p.page.evaluate(() => S.marks.map((m) => m.unit + "/" + m.q + "/" + m.kind).sort()), here[6], "the background check and the page's own give different marks");
  await p.all(); await p.go("pictures");
  // six moves with no pause between them, as a hand dragging the slider and letting go, again and again
  await p.page.evaluate(() => { const r = document.getElementById("far"); for (const v of [5, 4, 7, 4.5, 8, 5.5]) { const s = document.getElementById("far") || r; s.value = String(v); s.dispatchEvent(new Event("input", {bubbles: true})); s.dispatchEvent(new Event("change", {bubbles: true})); } });
  await p.page.waitForFunction(() => document.getElementById("busy").hidden && FAR === 5.5 && S.R.facts.far === 5.5, null, {timeout: 120000});
  // and it stays away: nothing is left running that could bring the busy line back. The line's seconds counter is a repeating
  // timer that belongs to one background check; a check that was dropped must have taken its timer and its worker with it.
  eq(await p.page.evaluate(() => [window.__ticking.size, window.__workers.size <= (S.away ? 1 : 0), document.getElementById("busy").hidden]), [0, true, true], "repeating timers still running after the last move was answered, whether only the last check's worker is alive, and the busy line away");
  await p.all();
  eq(await p.page.evaluate(() => S.marks.map((m) => m.unit + "/" + m.q + "/" + m.kind).sort()), here[5.5], "the marks shown are not the marks at the line the slider ended on");
  const s = await picState(p.page); eq([s.B.check, s.B.rings, s.B.far, Number(await p.page.inputValue("#far"))], [[], s.marks, 5.5, 5.5]);
  await p.done();
});

// ---------- one poll in focus
/* How many cards are up for the poll in focus, away from the list of polls. */
/* B: the poll drawn in focus on “Expected against in the file” (-1: none; null: the picture is not on the page). */
const focusCards = (page) => page.evaluate(() => ({pin: S.pin, beside: document.querySelectorAll("#pic-focus .card").length, floating: document.querySelectorAll("#pcard").length, opened: document.querySelectorAll("dialog[open] .card").length, B: (() => { const cv = document.querySelector("#pic-b canvas"); if (!cv) return null; const us = [...new Set(cv._view.focus.map((x) => x.u))]; return us.length > 1 ? us : us.length ? us[0] : -1; })(), row: [...document.querySelectorAll("#chart-ranked button.on")].map((x) => Number(x.dataset.u)), map: document.getElementById("map") && document.getElementById("map")._view && !document.getElementById("map")._view.three ? document.getElementById("map")._pin : null}));
const ringAt = async (p, k) => { await p.into("#pic-b canvas"); return p.page.evaluate((k) => { const m = S.marks[k], cv = document.querySelector("#pic-b canvas"); return {...cv._at(m.u, m.j), u: m.u, j: m.j}; }, k); };

check("focus: a click on a marked dot puts that poll in focus on the picture, in the list beside it and on the map, with one card and nothing over the picture", async (b) => {
  const p = await opened(b, [practiceCsv, exampleMap], {url: FULL});
  await p.all(); await p.go("pictures");
  // (which poll is in focus when the page opens is the page's business: a marked dot of another poll is the one pointed at and clicked)
  const start = await p.page.evaluate(() => S.pin), at = await ringAt(p, await p.page.evaluate(() => [2, 3, 4].find((k) => S.marks[k].u !== S.pin)));
  await p.page.mouse.move(at.clientX, at.clientY);
  await p.page.waitForFunction(() => !document.getElementById("tip").hidden);
  has(await p.text("#tip"), await p.page.evaluate((u) => S.T.names[u], at.u), "the tip names the poll under the pointer");
  eq(await p.page.evaluate(() => [S.pin, !!document.getElementById("pcard")]), [start, false], "pointing shows a tip, and brings nothing into focus"); await p.slips();
  const top = await p.page.evaluate(() => document.querySelector("#pic-b canvas").getBoundingClientRect().top);
  await p.page.mouse.click(at.clientX, at.clientY);
  await p.page.waitForFunction((u) => S.pin === u, at.u);
  let f = await focusCards(p.page);
  eq([f.pin, f.B, f.beside + f.floating + f.opened, f.floating, f.map], [at.u, at.u, 1, 0, at.u], "the poll in focus, the poll drawn in focus on the picture, cards up for it, cards over the picture, the poll outlined on the map");
  ok(f.row.includes(at.u), "the list of the furthest does not show the poll in focus");
  eq(await p.page.evaluate(() => document.querySelector("#pic-b canvas").getBoundingClientRect().top), top, "the picture moved when a poll came into focus");
  await p.slips();
  await p.page.mouse.click(at.clientX, at.clientY); await p.page.waitForSelector("#poll-dialog[open]");
  has(await p.text("#poll-dialog"), await p.page.evaluate((u) => S.T.names[u], at.u)); await p.slips();
  await p.page.keyboard.press("Escape");
  // the arrow keys step the focus, the furthest first
  await p.page.evaluate(() => { Page.setFocus(-1); document.querySelector("#pic-b canvas").focus(); });
  const want = await p.page.evaluate(() => S.R.marked.slice().sort((a, b) => Math.abs(b.z) - Math.abs(a.z)).map((r) => r.u)), got = [];
  for (const k of ["ArrowRight", "ArrowRight", "ArrowRight", "ArrowLeft", "End", "Home"]) { await p.page.keyboard.press(k); got.push(await p.page.evaluate(() => S.pin)); }
  eq(got, [want[0], want[1], want[2], want[1], want[want.length - 1], want[0]], "left and right step the focus, the furthest first");
  f = await focusCards(p.page); eq([f.beside + f.floating + f.opened, f.map], [1, want[0]]);
  // the down arrow is left to the page, which scrolls with it: the picture does not take the key, the focus stays where it is,
  // and the window moves down. The key is held until the window has moved: the scroll itself is waited for, however long the
  // browser takes over it (no fixed wait; and WebKit scrolls only while the key is down).
  await p.calm();
  const y0 = await p.page.evaluate(() => { window.__took = null; window.addEventListener("keydown", (e) => { if (e.key === "ArrowDown") window.__took = e.defaultPrevented; }); return window.scrollY; });
  await p.page.keyboard.down("ArrowDown");
  const scrolled = await p.page.waitForFunction((y) => window.scrollY > y, y0).then(() => true, () => false);
  await p.page.keyboard.up("ArrowDown");
  eq(await p.page.evaluate(() => [window.__took, S.pin]), [false, want[0]], "the down arrow is not left to the page");
  ok(scrolled, "the down arrow was left to the page, and the page did not scroll with it");
  await p.calm();
  await p.page.keyboard.press("Enter"); await p.page.waitForSelector("#poll-dialog[open]"); await p.page.keyboard.press("Escape");
  await p.done();
});

check("focus: a row of “Marked counts, furthest first” puts its poll in focus everywhere, with one card", async (b) => {
  const p = await opened(b, [practiceCsv, exampleMap], {url: FULL});
  await p.all(); await p.go("pictures"); await p.into("#chart-ranked");
  const rows = await p.page.evaluate(() => ({us: [...document.querySelectorAll("#chart-ranked button[data-u]")].map((x) => Number(x.dataset.u)), pin: S.pin})), u = rows.us.find((x, i) => i >= 3 && x !== rows.pin);
  await p.page.click(`#chart-ranked button[data-u="${u}"]`);
  let f = await focusCards(p.page);
  eq([f.pin, f.B, f.beside + f.floating + f.opened, f.map, [...new Set(f.row)]], [u, u, 1, u, [u]]);
  eq(await p.page.evaluate(() => Number(document.querySelector("#pic-focus .card").dataset.u)), u, "the card is the poll's own");
  // every row: the poll's name, and at its end how many standard deviations from expected its count sits (never rounded up); the furthest first
  const said = await p.page.evaluate(() => [...document.querySelectorAll("#chart-ranked button[data-u]")].map((x) => { const r = S.byPoll[Number(x.dataset.u)][Number(x.dataset.q)], z = x.lastElementChild, name = x.querySelector(".rk-name"); return {z: Math.abs(r.z), ok: !!z && z.classList.contains("rk-z") && z.textContent === (Math.floor(Math.abs(r.z) * 10) / 10).toFixed(1) && !!name && name.firstChild.textContent === S.T.names[r.u]}; }));
  eq([said.filter((x) => !x.ok).length, said.every((x, i) => !i || said[i - 1].z >= x.z)], [0, true], "rows of the list that do not hold the poll's name and end with how far its count sits; and whether the rows are the furthest first");
  // another row: the focus moves, and there is still one card
  const u2 = rows.us.find((x) => x !== u);
  await p.page.click(`#chart-ranked button[data-u="${u2}"]`);
  f = await focusCards(p.page); eq([f.pin, f.beside + f.floating + f.opened, [...new Set(f.row)]], [u2, 1, [u2]]);
  // pointing at a row rings its count on the pictures and brings nothing into focus
  const u3 = rows.us.find((x) => x !== u && x !== u2);
  await p.page.hover(`#chart-ranked button[data-u="${u3}"]`);
  eq(await p.page.evaluate(() => S.pin), u2, "pointing at a row of the list moved the focus");
  await p.done();
});

check("focus: a click on a card in the list opens that poll and puts it in focus everywhere", async (b) => {
  const p = await practice(b);
  await p.all(); await p.go("polls");
  const {u, was, name} = await p.page.evaluate(() => { const u = Number([...document.querySelectorAll("#cards .card")].map((c) => c.dataset.u).filter((x) => Number(x) !== S.pin)[2]); return {u, was: S.pin, name: S.T.names[u]}; });
  ok(u >= 0 && was >= 0 && u !== was, "a card of a poll that is not the one in focus");
  await p.page.click(`#cards .card[data-u="${u}"] h3`); await p.page.waitForSelector("#poll-dialog[open] .card");
  let f = await focusCards(p.page);
  eq([f.pin, f.opened, f.floating], [u, 1, 0], "after the click: the poll in focus, the poll opened in its box, and cards by the pointer");
  has(await p.text("#poll-dialog"), name, "the box that opened is another poll's"); await p.slips();
  await p.page.keyboard.press("Escape"); await p.page.waitForFunction(() => !document.getElementById("poll-dialog").open);
  f = await focusCards(p.page);
  eq([f.pin, f.B, await p.page.evaluate(() => [...document.querySelectorAll("#pic-focus .card")].map((c) => Number(c.dataset.u))), await p.page.evaluate(() => [...document.querySelectorAll("#cards .card.on")].map((c) => Number(c.dataset.u))), f.floating + f.opened], [u, u, [u], [u], 0],
    "the box closed: the poll in focus, the poll drawn in focus on the picture, the one card beside the picture, the card picked out in the list, and cards left over the page");
  ok(f.row.includes(u), "the list beside the pictures does not show the poll in focus"); has(await p.text("#bar-focus"), name, "the stepper does not name the poll in focus");
  await p.done();
});

// ---------- the map (full page)
/* A map for the practice vote: a square for each poll but twenty (one of them a poll with a planted mistake), and ten squares with no poll. */
const offMap = new Set([plantedPolls[0], ...Array.from({length: 19}, (_, i) => "P" + String(581 + i).padStart(3, "0")).filter((id) => !plantedPolls.includes(id))]);
function practiceMap() {
  const feats = [], cell = (i, props) => { const x = -114 + (i % 30) * 0.02, y = 53 + Math.floor(i / 30) * 0.012; feats.push({type: "Feature", properties: props, geometry: {type: "Polygon", coordinates: [[[x, y], [x + 0.02, y], [x + 0.02, y + 0.012], [x, y + 0.012], [x, y]]]}}); };
  for (let i = 0; i < 600; i++) { const id = "P" + String(i + 1).padStart(3, "0"); if (!offMap.has(id)) cell(i, {OBJECTID: 5000 + i, POLL: id, NAME: "Area " + (i + 1)}); }
  for (let i = 600; i < 610; i++) cell(i, {OBJECTID: 5000 + i, POLL: "Z" + i, NAME: "Spare " + i});
  return make("practice_areas.geojson", JSON.stringify({type: "FeatureCollection", features: feats}));
}
/* A made-up map of the practice polls, each a cell of a grid. change(feature, id, i) may alter a feature, return several, or return null to leave it out. */
function gridMap(name, change) {
  const feats = [];
  for (let i = 0; i < 600; i++) {
    const id = "P" + String(i + 1).padStart(3, "0"), x = -114 + (i % 30) * 0.02, y = 53 + Math.floor(i / 30) * 0.012;
    let f = {type: "Feature", properties: {POLL: id, NAME: "Area " + (i + 1)}, geometry: {type: "Polygon", coordinates: [[[x, y], [x + 0.02, y], [x + 0.02, y + 0.012], [x, y + 0.012], [x, y]]]}};
    if (change) f = change(f, id, i);
    if (f) feats.push(...[].concat(f));
  }
  return make(name, JSON.stringify({type: "FeatureCollection", features: feats}));
}
const gridCell = (i) => { const x = -114 + (i % 30) * 0.02, y = 53 + Math.floor(i / 30) * 0.012; return [[x, y], [x, y + 0.012], [x + 0.02, y + 0.012], [x + 0.02, y], [x, y]]; };
/* The colour of the flat map at the middle of a poll's area, and the colour the page's own rule gives that poll. */
const paintAt = (page, u) => page.evaluate((u) => {
  const cv = document.getElementById("map"), v = cv._view, G = S.geo, f = G.shapesT[u][0], b = G.map.fbox, x = (b[f * 4] + b[f * 4 + 2]) / 2, y = (b[f * 4 + 1] + b[f * 4 + 3]) / 2;
  const dpr = cv.width / v.w, px = Math.round((v.w / 2 + (x - G.view.cx) * G.view.k) * dpr), py = Math.round((v.h / 2 - (y - G.view.cy) * G.view.k) * dpr);
  if (px < 2 || py < 2 || px > cv.width - 3 || py > cv.height - 3) return null;                    // not in view at this zoom
  const d = cv.getContext("2d").getImageData(px, py, 1, 1).data, want = paintOf(u, S.mode, S.mapQ);
  return {got: [d[0], d[1], d[2]], want: want ? want.match(/\d+/g).map(Number) : null};
}, u);
/* Where a poll's area is in the window, on the flat map. */
const mapSpot = (page, u) => page.evaluate((u) => { const G = S.geo, cv = document.getElementById("map"), v = cv._view, r = cv.getBoundingClientRect(), f = Map2d.mainShape(u); return {x: r.left + (v.w / 2 + (G.map.at[f * 2] - G.view.cx) * G.view.k) * r.width / v.w, y: r.top + (v.h / 2 - (G.map.at[f * 2 + 1] - G.view.cy) * G.view.k) * r.height / v.h, name: S.T.names[u]}; }, u);
/* A click on a poll's area on the flat map (or wherever spot says), once the page is still. -> what the page did with it: whether it
   put the poll's card up at the pointer, what is up for the poll once the page is still again, and where the window stood before and after (y). The card's words are held to
   the page's rules as the card comes up (they are kept by the page-side watcher, so a card that has gone again is still read),
   and the whole page's words once more while it is up. trail: what the page did from the click on, in order. */
async function clickPoll(p, u, spot) {
  await p.calm();
  const at = spot || await mapSpot(p.page, u), n = await p.page.evaluate(() => { window.__log.push("0 --- the click"); return window.__carded.length; }), y0 = await p.page.evaluate(() => Math.round(window.scrollY));
  ok(await p.page.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return !!e && e.id === "map"; }, [at.x, at.y]), "the poll's place on the map is not in view, or something is over it");
  await p.page.mouse.click(at.x, at.y);
  await p.page.waitForFunction((n) => window.__carded.length > n, n).catch(async () => { throw new Error("a click on the map put no card up. What moved the page: " + await p.log()); });
  const words = await p.page.evaluate((n) => window.__cardWords[n], n);
  ok(words && words.trim().length > 10, "the card by the pointer came up empty"); wordsHold(words, "on the card by the pointer");
  await p.calm();
  const f = await focusCards(p.page);
  if (f.floating) await p.slips();
  const trail = await p.page.evaluate(() => { const l = window.__log, i = l.lastIndexOf("0 --- the click"); return l.slice(i + 1).map((x) => x.replace(/^\d+ /, "")); });
  return {came: await p.page.evaluate((n) => window.__carded[n], n), pin: f.pin, floating: f.floating, beside: f.beside, map: f.map, trail, y: [y0, await p.page.evaluate(() => Math.round(window.scrollY))]};
}
/* The two ways the page is known to fail on a click on a map area (the defect written down under "focus: a click on a map area"):
   the card stays at the pointer and the same poll's card is still drawn beside the pictures as well; or the card at the pointer
   is put away again by a scroll event that the click itself set off, the window having ended where it began. (The poll stays in
   focus either way: putting the card away no longer lets the poll go.) */
const twoCards = (got, u) => got.came === u && got.pin === u && got.map === u && got.floating === 1 && got.beside === 1;
const scrolledAway = (got, u) => { const t = got.trail, up = t.indexOf("card up"), away = t.indexOf("card away", up + 1); return got.came === u && got.floating === 0 && up >= 0 && away > up && t.slice(up + 1, away).some((x) => x.startsWith("scroll")) && got.y[0] === got.y[1]; };
const mapView = (page) => page.evaluate(() => { const v = document.getElementById("map")._view; return v && JSON.parse(JSON.stringify(v)); });
/* Another map file, chosen where the page asks for one: over when the page holds a new map or says why not. */
const useMap = async (p, ...files) => {
  if (!(await p.count("#mapfile"))) { await p.page.click("#map-how"); await p.page.waitForFunction(() => S.view === "join"); }
  await p.page.evaluate(() => { window.__geo = S.geo; window.__before = S.reading; document.getElementById("msg").replaceChildren(); });
  await p.page.setInputFiles("#mapfile", files);
  await p.page.waitForFunction(() => document.getElementById("busy").hidden && !S.mapComing && (S.geo !== window.__geo || !!document.getElementById("err")), null, {timeout: 60000});
  await p.slips();
};
const onMapScreen = async (p) => { await p.idle(); if (await p.view() !== "join") { await p.go("map"); await p.page.click("#map-how"); } await p.page.waitForFunction(() => S.view === "join"); await p.slips(); };

check("a map file dropped with the results is used at once: every area painted by the page's rule, a ring for each marked poll on the map", async (b) => {
  const p = await open(b, {url: FULL}), map = practiceMap();
  await p.drop(practiceCsv, map); await p.ready();
  eq(await p.views(), ["page"], "screens on the way: a good match is not put in front of the page");
  eq(await p.page.evaluate(() => [S.geo.join.matched, S.geo.join.spec.fields, !!S.geo.seen]), [580, ["POLL"], true], "the page chose the poll field, not the record counter");
  eq(await marksOf(p), planted);
  await p.all(); await p.go("map");
  has(await p.text("#map-cover"), "580 of 600 polls");
  let v = await mapView(p.page);
  eq([!!v.three, v.rings], [false, 6], "the flat map, with a ring for each of the seven marked polls but the one with no area");
  eq(await p.page.evaluate(() => { const on = new Set(S.marks.filter((m) => S.geo.shapesT[m.u]).map((m) => m.u)); return on.size; }), v.rings + v.badges, "rings and badges against the marked polls that have an area");
  has(await p.text("#map-marks-off"), "1 marked poll");
  await p.page.evaluate(() => Page.setFocus(-1)); await p.calm();
  const ringed = await mapRingsPainted(p.page); ok(ringed, "marked polls share a badge here, or a poll is still in focus, so no ring can be looked for"); eq(ringed, [], "the rings as painted on the flat map");
  eq(await p.page.evaluate(() => document.querySelector("canvas.tiles")._tiles), 20, "tiles for the polls with no area");
  // the picture against its rule, at the default setting and at others
  const plain = await p.page.evaluate(() => { const out = []; for (let u = 0; u < S.T.U && out.length < 12; u += 37) if (S.geo.shapesT[u] && !S.nmark[u]) out.push(u); return out; });
  const same = async (what) => { let n = 0; for (const u of plain) { const c = await paintAt(p.page, u); if (!c) continue; n++; ok(c.want && c.got.every((x, i) => Math.abs(x - c.want[i]) <= 2), `${what}: poll ${u} is drawn ${c.got}, its rule says ${c.want}`); } ok(n >= 2, what + ": too few areas in view to compare"); };
  await same("the check");
  await p.page.click("#mode button[data-mode=vote]"); await same("the result, question 1");
  await p.page.click("#qpick button[data-q='2']"); eq(await p.page.evaluate(() => S.mapQ), 2); await same("the result, question 3");
  await p.page.click("#map-in"); await p.page.click("#map-in"); await same("the result, closer");
  v = await mapView(p.page); ok(v.k > v.fit * 2, "the + button did not bring the map closer");
  await p.page.click("#map-whole"); await p.slips();
  // an area with no poll is drawn empty, and says so
  await p.into("#map");
  const spare = await p.page.evaluate(() => { const G = S.geo, f = G.join.shapesLeft[0], b = G.map.fbox, cv = document.getElementById("map"), v = cv._view, r = cv.getBoundingClientRect(); return {x: r.left + (v.w / 2 + ((b[f * 4] + b[f * 4 + 2]) / 2 - G.view.cx) * G.view.k) * r.width / v.w, y: r.top + (v.h / 2 - ((b[f * 4 + 1] + b[f * 4 + 3]) / 2 - G.view.cy) * G.view.k) * r.height / v.h}; });
  await p.page.mouse.move(spare.x, spare.y);
  await p.page.waitForFunction(() => !document.getElementById("tip").hidden); has(await p.text("#tip"), "no poll"); await p.slips();
  // a marked poll: found from the menu, and opened
  await p.page.click("#mode button[data-mode=check]");
  await p.page.selectOption("#map-goto", {index: 1});
  ok(await p.page.evaluate(() => S.geo.focus >= 0 && S.nmark[S.geo.focus] > 0), "the menu did not go to a marked poll");
  await p.page.click("#map-open"); await p.page.waitForSelector("#poll-dialog[open] .card"); await p.slips();
  await p.page.keyboard.press("Escape");
  // the saved picture is a real image, with the screen's marks and every entry of the key
  const pic = await p.save(() => p.page.click("#map-save"));
  ok(/_map\.png$/.test(pic) && fs.statSync(pic).size > 20000, "the saved picture is missing or empty"); eq([...fs.readFileSync(pic).subarray(0, 4)], [0x89, 0x50, 0x4e, 0x47]);
  v = await mapView(p.page); const kept = await p.page.evaluate(() => Map2d.lastPicture()); eq([kept.rings, kept.badges.length], [v.rings, v.badges], "the saved picture's marks are not the screen's");
  // the same results read again: the map stays, tied to the polls as now read
  await p.load(practiceCsv); await p.ready(); await p.all();
  eq(await p.page.evaluate(() => [S.geo && S.geo.join.matched, !!document.getElementById("map")]), [580, true], "the map was lost when the results were read again");
  // how it was matched: the numbers, the file to keep, and taking the map away
  await p.go("map"); await p.page.click("#map-how"); await p.page.waitForFunction(() => S.view === "join"); await p.slips();
  has(await p.text("#join-cover"), "580 of 600 polls"); has(await p.text("#join-shapes"), "580 of 590 areas"); has(await p.text("#join-crs"), "longitude and latitude");
  eq([await p.count("#join-polls-left li"), await p.count("#join-shapes-left li")], [20, 10]);
  const match = fs.readFileSync(await p.save(() => p.page.click("#join-save")), "utf8").trim().split(/\r?\n/);
  eq(match.length, 1 + 600 + 10, "lines in the saved match: a heading, every poll, and every area with no poll");
  await p.page.selectOption("[data-join=field0]", "NAME");
  ok(await p.count("#join-none") === 1 && await p.count("#join-use") === 0, "a field that matches nothing still offers the map");
  await p.page.click("#join-guess"); eq(await p.page.evaluate(() => S.geo.join.matched), 580);
  await p.page.click("#join-remove"); await p.ready(); await p.all();
  eq(await p.page.evaluate(() => [S.geo, !!document.getElementById("map"), !!document.getElementById("choose-map")]), [null, false, true], "the map was not taken away");
  await p.done();
});

check("a match the page is not sure of stops on how the map was matched, and says why", async (b) => {
  const p = await open(b, {url: FULL});
  // few of the polls and few of the areas: probably the map of another vote
  await p.load(practiceCsv, gridMap("weak.geojson", (f, id, i) => { if (i >= 40) f.properties.POLL = "X" + i; return i < 590 ? f : null; }));
  await p.idle();
  eq(await p.view(), "join", "a match of 40 polls in 600 was used without a word");
  has(await p.text("#join-doubt"), "Only 40 of 600 polls matched an area, and only 40 of 590 areas have a poll");
  eq([await p.count("#join-use"), await p.count("#join-use.primary")], [1, 0], "the map is still offered, but not as the plain next step");
  eq(await p.fits(), true);
  // the only field is a record counter by its name
  await useMap(p, gridMap("counter.geojson", (f, id) => { f.properties = {FID: id}; return f; }));
  await onMapScreen(p); has(await p.text("#join-cover"), "600 of 600 polls"); has(await p.text("#join-doubt"), "“FID” looks like a counter");
  // a table one row short of its outlines
  const shapes = Array.from({length: 600}, (_, i) => [gridCell(i)]), rows = Array.from({length: 599}, (_, i) => ["P" + String(i + 1).padStart(3, "0"), "Area " + (i + 1)]);
  await useMap(p, make("short.zip", zipOf({"areas.shp": shpOf(shapes), "areas.dbf": dbfOf([["POLL", 8], ["NAME", 20]], rows)})));
  await onMapScreen(p); has(await p.text("#join-doubt"), "its table lists 599 areas but 600 outlines were found");
  // outlines with nothing said about them: nothing to choose, and no map offered
  await useMap(p, gridMap("bare.geojson", (f) => { f.properties = {}; return f; }));
  await onMapScreen(p); has(await p.text("#join-no-fields"), "holds outlines only"); eq([await p.count("#join-how"), await p.count("#join-use")], [0, 0]);
  // a good map with two polls missing: used at once, and never "100%" while something is missing
  await useMap(p, gridMap("good.geojson", (f, id, i) => (i === 300 || i === 301 ? null : f)));
  await p.ready(); await p.all();
  eq(await p.page.evaluate(() => S.geo.join.matched), 598); has(await p.text("#map-cover"), "more than 99% of the votes"); ok(!(await p.text("#map-cover")).includes("100%"), "100% while two polls are missing");
  await p.done();
});

check("map files the page cannot use: the small page says where the map is, the full page says what is wrong with the file", async (b) => {
  const map = practiceMap(), points = make("points.geojson", JSON.stringify({type: "FeatureCollection", features: [{type: "Feature", properties: {POLL: "P001"}, geometry: {type: "Point", coordinates: [-114, 53]}}]}));
  const small = await open(b);
  await small.load(practiceCsv, map); await small.ready();
  has(await small.text("#err"), "small version"); eq([await small.count("#mapfile"), (await marksOf(small)).length], [0, 7], "the results beside the map file are still read and checked");
  await small.done();
  const first = await open(b);
  await first.load(gridMap("first.geojson")); has(await first.text("#err"), "small version"); await first.done();
  const full = await practice(b, {url: FULL});
  await full.all(); await full.go("map");
  has(await full.text("#choose-map"), "map file");
  await useMap(full, points); has(await full.text("#err"), "holds points, not areas"); eq(await full.page.evaluate(() => S.geo), null);
  // the parts of a shapefile chosen loose are one map file; a part on its own gets its own words; a map zipped inside a zip is opened
  const shapes = Array.from({length: 600}, (_, i) => [gridCell(i)]), rows = Array.from({length: 600}, (_, i) => ["P" + String(i + 1).padStart(3, "0"), "Area " + (i + 1)]);
  const shp = make("loose/areas.shp", shpOf(shapes)), dbf = make("loose/areas.dbf", dbfOf([["POLL", 8], ["NAME", 20]], rows)), cpg = make("loose/areas.cpg", "UTF-8");
  const prj = make("loose/areas.prj", 'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]');
  await useMap(full, dbf); has(await full.text("#err"), "is one part of a shapefile");
  await useMap(full, shp); has(await full.text("#err"), "has no table (the .dbf file)");
  await useMap(full, make("download.zip", zipOf({"areas.zip": zipOf({"areas.shp": shpOf(shapes.slice(0, 3))})}))); { const e = await full.text("#err"); has(e, "has no table (the .dbf file)"); }   // the map zipped inside the download is opened, and its own fault is named   // a zip inside a zip is not opened: the words say to unzip it once (before the results were made one CSV, the inner zip was opened)
  await full.done();
  const loose = await open(b, {url: FULL});
  await loose.load(practiceCsv, shp, dbf, prj, cpg); await loose.ready();
  eq(await loose.page.evaluate(() => [S.src.files.map((f) => f.name), S.geo.file.kind, S.geo.join.matched]), [["example_results.csv"], "shapefile_parts", 600], "the parts were read as results, or not as one map");
  await loose.done();
});

check("marks and pointers on the map: a poll with no outline, areas that overlap, polls on one spot, and the tiles by keyboard", async (b) => {
  const idx = (id) => Number(id.slice(1)) - 1, [gone, twinA, twinB] = plantedPolls, plantedAt = new Set(plantedPolls.map(idx));
  let under = 200; while (plantedAt.has(under) || plantedAt.has(under + 1)) under += 2;                 // two unmarked neighbours: the second is drawn small, on top of the first
  const map = gridMap("marks.geojson", (f, id, i) => {
    if (id === gone) f.geometry = null;                                                              // a marked poll the map file lists with no outline
    if (id === twinB) f.geometry.coordinates = [gridCell(idx(twinA))];                               // two marked polls on one spot
    if (i === under + 1) { const c = gridCell(under), x = c[0][0] + 0.006, y = c[0][1] + 0.004; f.geometry.coordinates = [[[x, y], [x + 0.008, y], [x + 0.008, y + 0.004], [x, y + 0.004], [x, y]]]; }
    return i === 599 ? [f, {type: "Feature", properties: {POLL: "Z1", NAME: "Spare"}, geometry: {type: "Polygon", coordinates: [gridCell(605)]}}] : f;
  });
  const p = await opened(b, [practiceCsv, map], {url: FULL});
  await p.all(); await p.go("map");
  has(await p.text("#map-cover"), "599 of 600 polls");
  let v = await mapView(p.page);
  eq(v.rings, plantedPolls.length - 1, "every marked poll with an area is a ring or is counted in a badge"); ok(v.badges >= 1, "two marked polls on one spot are not shown as a badge");
  // the key's bar is the rule's own shades
  eq(await p.page.evaluate(() => getComputedStyle(document.querySelector(".sw.scale.check")).backgroundImage.replace(/\s/g, "").includes(grey(FAR / 2).replace(/\s/g, ""))), true, "the key's bar is not made from the rule that shades the polls");
  // the marked poll with no outline: in the menu, opened from it, and the map is still there
  eq(await p.count("#map-goto optgroup option"), 1);
  await p.page.selectOption("#map-goto", {label: await p.text("#map-goto optgroup option")});
  eq(await p.page.evaluate((id) => [S.T.units[S.geo.focus], document.getElementById("map-open").disabled, Number.isFinite(S.geo.view.k)], gone), [gone, false, true]);
  await p.page.click("#map-open"); await p.page.waitForSelector("#poll-dialog[open] .card"); await p.page.keyboard.press("Escape");
  // two areas, one over the other: the pointer names the one that is painted
  await p.into("#map");
  const id = (i) => "P" + String(i + 1).padStart(3, "0"), spot = (pid) => p.page.evaluate((pid) => { const G = S.geo, u = S.T.units.indexOf(pid), f = G.shapesT[u][0], cv = document.getElementById("map"), w = cv._view.w, h = cv._view.h, r = cv.getBoundingClientRect(); return {x: r.left + (w / 2 + (G.map.at[f * 2] - G.view.cx) * G.view.k) * r.width / w, y: r.top + (h / 2 - (G.map.at[f * 2 + 1] - G.view.cy) * G.view.k) * r.height / h, name: S.T.names[u]}; }, pid);
  const top = await spot(id(under + 1));
  await p.page.mouse.move(top.x, top.y); await p.page.waitForFunction(() => !document.getElementById("tip").hidden);
  has(await p.text("#tip"), top.name, "the pointer named the area underneath"); await p.slips();
  // two marked polls on one spot: the tip says so
  const twin = await spot(twinA);
  await p.page.mouse.move(twin.x, twin.y); await p.page.waitForFunction((a) => document.getElementById("tip").textContent.includes(a), twinA);
  has(await p.text("#tip"), "2 marked polls"); has(await p.text("#tip"), twinB); await p.slips();
  // no map: the polls a district at a time as tiles, no wider than their box in a narrow window, and reachable by keyboard
  const q = await opened(b, practiceWith("districts.csv", (c, i) => { const d = Math.floor(Math.floor(i / 6) / 100) + 1; return [d, "Made-up district " + d, ...c]; }, "district,district name,poll,name,question,yes,no"), {width: 1024});
  await q.all(); await q.go("map");
  eq(await q.page.evaluate(() => { const cv = document.querySelector("canvas.tiles"); return [cv._tiles, cv._bands]; }), [600, 6], "a tile for every poll, in a band for each district");
  eq(await q.fits(), true, "the tiles make the page wider than the window");
  await q.page.focus("canvas.tiles"); await q.page.keyboard.press("m");
  const on = await q.page.evaluate(() => { const cv = document.querySelector("canvas.tiles"), u = cv._at(0).cur; return {id: S.T.units[u], marked: S.nmark[u]}; });
  ok(on.marked > 0, "M did not go to a marked poll"); has(await q.text("#tip"), on.id); await q.slips();
  await q.page.keyboard.press("ArrowRight");
  eq(await q.page.evaluate(() => { const cv = document.querySelector("canvas.tiles"); return S.T.units[cv._at(0).cur]; }), id(idx(on.id) + 1));
  await q.page.keyboard.press("ArrowLeft"); await q.page.keyboard.press("Enter");
  await q.page.waitForSelector("#poll-dialog[open] .card"); has(await q.text("#poll-dialog"), on.id);
  await q.done(); await p.done();
});

defect("focus: a click on a map area puts that poll in focus and leaves one card up for it, the one at the pointer",
  "Open the full page, drop examples/example_results.csv with examples/example_map.geojson, scroll down through the pictures to the map and click an area (not the poll already in focus). In Firefox and WebKit (Safari) the poll's card comes up at the pointer and is gone at once; the poll stays in focus, but its only card is the one beside the pictures, which is off the screen. In Chromium and Edge the card at the pointer stays, and the same poll's card is drawn beside the pictures as well (blanked there, not taken away). Cause: pickPoll (app/explore.js) calls Page.setFocus(u), which draws the focus parts of the pictures section, above the map, again; in Firefox and WebKit that sends a scroll event to the window though the window ends where it was, and the page's own scroll listener (the last line of the card-by-the-pointer part of app/explore.js: closeCard on any scroll) takes it for the person scrolling away. On a machine where the redraw does move the page the same would happen in Chromium and Edge.",
  async (b) => {
    const p = await opened(b, [practiceCsv, exampleMap], {url: FULL});
    await p.all(); await p.go("map"); await p.into("#map");
    ok(await p.page.evaluate(() => S.pin !== 315), "the poll to be clicked is already the one in focus");
    const got = await clickPoll(p, 315);
    await p.page.evaluate(() => { closeCard(); Page.setFocus(-1); });
    await p.done();                                       // the page's own rules hold whatever the click did
    // the defect, exactly as written down, in one of its two forms; anything else is a failure like any other
    if (twoCards(got, 315)) known("the card stayed up at the pointer, and the same poll's card was drawn a second time beside the pictures");
    if (scrolledAway(got, 315)) known(`the card came up and a scroll event put it away again, the window having ended where it began (${got.y[0]}): ` + got.trail.join("; "));
    eq([got.came, got.pin, got.map], [315, 315, 315], "the card that came up, the poll in focus once the page is still, and the poll outlined on the map. What the page did: " + got.trail.join("; "));
    eq([got.floating, got.beside], [1, 0], "cards for the one poll: the one at the pointer, still up, and no second one beside the pictures. What the page did: " + got.trail.join("; "));
  });

/* 3D: the colour drawn at the middle of a poll's block top, and the colour the page's own rule gives that poll. null where another block stands in front. */
const topAt = (page, u) => page.evaluate((u) => {
  const cv = document.getElementById("map"), v = cv._view, pr = cv._probe(u);
  if (!pr || !pr.seen || pr.x < 3 || pr.y < 3 || pr.x > v.w - 4 || pr.y > v.h - 4) return null;
  cv._now();                                                                                        // a 3D picture can only be read back in the moment it is drawn
  const c = document.createElement("canvas"); c.width = cv.width; c.height = cv.height;
  const g = c.getContext("2d", {willReadFrequently: true}); g.drawImage(cv, 0, 0);
  const dpr = cv.width / v.w, d = g.getImageData(Math.round(pr.x * dpr), Math.round(pr.y * dpr), 1, 1).data, want = paintOf(u, S.mode, S.mapQ);
  return {got: [d[0], d[1], d[2]], want: want ? want.match(/\d+/g).map(Number) : null, tall: pr.tall};
}, u);
const mapReady = (p) => p.page.waitForFunction(() => document.getElementById("busy").hidden && S.view === "page" && !!document.getElementById("map") && !!document.getElementById("map")._view, null, {timeout: 60000});
const mapIn3d = async (b, o) => {
  const p = await opened(b, [practiceCsv, practiceMap()], Object.assign({url: FULL}, o || {}));
  await p.all(); await p.go("map");
  await p.page.click("#map-kind button[data-three='1']"); await mapReady(p); await p.calm();
  return p;
};

check3d("the 3D map: each block's top is painted as the flat map paints its area, heights are what the key says, a click brings the poll's card, and the rings stay", async (b) => {
  const p = await mapIn3d(b);
  let v = await mapView(p.page);
  ok(v.three, "the 3D map did not start");
  eq([v.areas, v.failed, v.rings, v.height], [590, 0, 6, "far"], "areas, tops that could not be cut, rings, what height shows");
  await p.slips();
  // the tallest block is the poll with the furthest count on the map, and a poll's block is as tall as its number says
  const tall = await p.page.evaluate(() => { const sc = Map3d.scale(); let top = -1; for (let u = 0; u < S.T.U; u++) if (S.geo.shapesT[u] && (top < 0 || S.maxz[u] > S.maxz[top])) top = u; return {max: sc.max, z: S.maxz[top], h: Map3d.heightOf(top), some: Map3d.heightOf(40), z40: S.maxz[40]}; });
  ok(Math.abs(tall.max - tall.z) < 1e-9 && tall.h === 1, "the tallest block is not the poll with the furthest count on the map");
  ok(Math.abs(tall.some - tall.z40 / tall.max) < 1e-9, "a block's height is not its number over the tallest");
  // the picture against its rule: from nearly overhead, at the default setting and at others
  for (let i = 0; i < 4; i++) await p.page.click("#map-up");
  const plain = await p.page.evaluate(() => { const out = []; for (let u = 0; u < S.T.U && out.length < 16; u += 29) if (S.geo.shapesT[u] && !S.nmark[u]) out.push(u); return out; });
  const same = async (what) => { let n = 0; for (const u of plain) { const c = await topAt(p.page, u); if (!c) continue; n++; ok(c.want && c.got.every((x, i) => Math.abs(x - c.want[i]) <= 2), `${what}: the top of poll ${u} is drawn ${c.got}, its rule says ${c.want}`); } ok(n >= 6, `${what}: only ${n} tops in view to compare`); };
  await same("the check, height by standard deviations");
  await p.page.click("#map-height button[data-h=ballots]"); await mapReady(p); await same("the check, height by ballots"); await p.slips();
  await p.page.click("#mode button[data-mode=vote]"); await mapReady(p);
  eq((await mapView(p.page)).height, "first"); await same("the result, question 1"); await p.slips();
  let c = await p.page.evaluate(() => document.getElementById("map")._check());
  eq([c.bad, c.ramp, c.side], [0, 1, 1], "every block as tall and as coloured as the key says; the sides carry the scale"); ok(Math.abs(c.line - c.pooled) < 1e-12, "the line round the blocks is not at the whole file's share");
  await p.page.click("#qpick button[data-q='2']"); await mapReady(p);
  eq(await p.page.evaluate(() => S.mapQ), 2); await same("the result, question 3");
  eq(await p.page.evaluate(() => Math.abs(Map3d.heightOf(40) - S.T.arr[40 * S.T.Q + 2]) < 1e-12), true, "height by share is the share");
  await p.page.click("#map-height button[data-h=flat]"); await mapReady(p); await same("the result, flat");
  eq((await mapView(p.page)).rings, 6, "the rings are still there with flat blocks");
  // what is under the pointer, and a click
  await p.into("#map");
  const spot = await p.page.evaluate((u) => { const cv = document.getElementById("map"), r = cv.getBoundingClientRect(), pr = cv._probe(u), v = cv._view; return {x: r.left + pr.x * r.width / v.w, y: r.top + pr.y * r.height / v.h, name: S.T.names[u]}; }, plain[2]);
  await p.page.mouse.move(spot.x, spot.y); await p.page.waitForFunction(() => !document.getElementById("tip").hidden);
  has(await p.text("#tip"), spot.name);
  // (the card's words are read as it comes up; what the click may leave is one of three things: the card and its poll in focus,
  // or one of the two forms of the defect written down above, under "focus: a click on a map area")
  const hit = await clickPoll(p, plain[2], spot);
  eq(hit.came, plain[2], "the card that came up is not the clicked block's"); eq(await p.count("#poll-dialog[open]"), 0, "the first click on a block opened the poll outright"); await p.slips();
  ok((hit.pin === plain[2] && hit.floating + hit.beside >= 1) || scrolledAway(hit, plain[2]), "after a click on a block the card is gone and nothing says why: " + JSON.stringify(hit));
  await p.page.keyboard.press("Escape"); await p.page.evaluate(() => { closeCard(); Page.setFocus(-1); });
  // the keyboard: closer, turned, and home again
  await p.page.click("#mode button[data-mode=check]"); await mapReady(p);
  const home = await mapView(p.page);
  await p.page.focus("#map"); await p.page.keyboard.press("+");
  ok((await mapView(p.page)).dist < home.dist * 0.7, "+ did not move the eye closer");
  await p.page.keyboard.press("Shift+ArrowLeft"); ok((await mapView(p.page)).az !== home.az, "Shift and an arrow did not turn the map");
  await p.page.keyboard.press("0"); v = await mapView(p.page); ok(Math.abs(v.dist - v.home) < 1e-9 && v.az === 0, "0 did not bring the whole map back");
  // the picture to keep
  const pic = await p.save(() => p.page.click("#map-save"));
  ok(/_map_3d\.png$/.test(pic) && fs.statSync(pic).size > 20000, "the saved 3D picture is missing or empty");
  // and back to the flat map, which still matches its rule
  await p.page.click("#map-kind button[data-three='0']"); await mapReady(p);
  v = await mapView(p.page); ok(!v.three && v.rings === 6, "the flat map did not come back");
  const flat = await paintAt(p.page, plain[2]); ok(flat && flat.want && flat.got.every((x, i) => Math.abs(x - flat.want[i]) <= 2), "the flat map after 3D is not painted by its rule");
  await p.done();
});

check3d("the 3D map's sand and glide: the sand is every vote for the answer, and a change of question glides to where the key says", async (b) => {
  const p = await mapIn3d(b);
  await p.page.click("#mode button[data-mode=vote]"); await mapReady(p);
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#map-height button")].map((x) => x.dataset.h)), ["first", "second", "flat", "pile-first", "pile-second"]);
  await p.page.click("#map-height button[data-h=pile-first]"); await mapReady(p); await p.slips();
  let c = await p.page.evaluate(() => document.getElementById("map")._check()); eq([c.bad, c.ramp, c.line], [0, 0, -9], "under the sand the land is flat and plain, with no line");
  const sand = await p.page.evaluate(() => { const v = document.getElementById("map")._view, T = S.T; let a = 0, all = 0; for (let u = 0; u < T.U; u++) if (S.geo.shapesT[u]) { const x = T.o1[u * T.Q + S.mapQ], y = T.o2[u * T.Q + S.mapQ]; if (Number.isFinite(x) && Number.isFinite(y)) { a += x; all += x + y; } } return {v: v.sand, a, all, pile: v.pile}; });
  eq([sand.pile, sand.v.n, sand.v.of], [true, sand.a, sand.all], "the sand is every vote for that answer at the polls on the map");
  await p.page.click("#map-height button[data-h=first]"); await mapReady(p);
  await p.page.emulateMedia({reducedMotion: "no-preference"});
  const glides0 = (await mapView(p.page)).glides;                                           // counted by the page: on a slow computer the glide can be over before the test looks
  await p.page.click("#qpick button[data-q='3']"); await mapReady(p);
  ok((await mapView(p.page)).glides === glides0 + 1, "the change of question did not glide");
  await p.page.waitForFunction(() => !document.getElementById("map")._view.moving, null, {timeout: 10000});
  c = await p.page.evaluate(() => document.getElementById("map")._check()); eq(c.bad, 0, "after the glide the blocks are not where the key says");
  await p.page.emulateMedia({reducedMotion: "reduce"});
  await p.done();
});

check("3D refused or lost: the page says so in plain words and the flat map carries everything", async (b) => {
  // the browser lets the page's first test of 3D pass and then refuses the real thing
  const refuse = () => { const real = HTMLCanvasElement.prototype.getContext; let n = 0; HTMLCanvasElement.prototype.getContext = function (kind, ...a) { if (/webgl/.test(kind) && n++ >= 1) return null; return real.call(this, kind, ...a); }; };
  let p = await mapIn3d(b, {init: refuse});
  has(await p.text("#map3d-no"), "the flat map is shown");
  eq(await p.page.evaluate(() => { const v = document.getElementById("map")._view; return [!!v.three, v.rings, S.cap.webgl]; }), [false, 6, false]);
  await p.page.click("#btn-about"); await p.page.waitForSelector("#computer-dialog[open]"); await p.slips();
  ok(await p.count("#computer-dialog[open] #caps tr.no") >= 1, "“About this page” does not show that 3D is missing");
  await p.done();
  // 3D never allowed at all: the page still opens, draws every section, and offers no 3D that would fail
  p = await opened(b, [practiceCsv, practiceMap()], {url: FULL, init: () => { const real = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (kind, ...a) { return /webgl/.test(kind) ? null : real.call(this, kind, ...a); }; }});
  eq(await p.page.evaluate(() => S.cap.webgl), false);
  await p.all(); await p.go("map");
  eq(await p.page.evaluate(() => { const v = document.getElementById("map")._view; return [!!v.three, v.rings]; }), [false, 6]);
  if (await p.count("#map-kind button[data-three='1']")) { await p.page.click("#map-kind button[data-three='1']"); await mapReady(p); eq(await p.page.evaluate(() => !!document.getElementById("map")._view.three), false); has(await p.text("#map3d-no"), "the flat map is shown"); }
  await p.done();
});

check("3D taken away part-way: the page says the browser stopped drawing it, and the flat map is shown with its rings", async (b) => {
  const p = await mapIn3d(b);
  ok(await p.page.evaluate(() => document.getElementById("map")._view.three), "the 3D map did not start");
  await p.page.evaluate(() => { const cv = document.getElementById("map"), gl = cv.getContext("webgl2") || cv.getContext("webgl"); gl.getExtension("WEBGL_lose_context").loseContext(); });
  await p.page.waitForFunction(() => { const cv = document.getElementById("map"); return cv && cv._view && !cv._view.three; }, null, {timeout: 10000});
  has(await p.page.evaluate(() => document.getElementById("msg").innerText), "The browser stopped drawing 3D, so the flat map is shown."); await p.slips();
  eq(await p.page.evaluate(() => document.getElementById("map")._view.rings), 6);
  p.problems.length = 0;                                                                    // the browser's own note that the 3D drawing was lost
  await p.done();
});

check("the map full screen and back: it grows, it shrinks, and a click on the flat map afterwards still brings up the poll's card", async (b) => {
  const p = await opened(b, [practiceCsv, practiceMap()], {url: FULL});
  await p.all(); await p.go("map");
  ok(/Full screen|Bigger map/.test(await p.text("#map-big")), "the words on the button");
  // before: what a click on a poll's area does on this page, in this browser. (The window is left where the map is in its middle,
  // not at the top of the section: from there the page has further to move itself on the way back from full screen.)
  await p.into("#map");
  const first = await clickPoll(p, 315);
  eq(first.came, 315, "the card that came up is not the clicked poll's");
  await p.page.evaluate(() => { closeCard(); Page.setFocus(-1); }); await p.calm();
  const w0 = (await mapView(p.page)).w, fs0 = await p.page.evaluate(() => window.__fs);
  await p.page.click("#map-big");
  await p.page.waitForFunction((w) => S.mapBig && document.body.classList.contains("bigmap") && document.getElementById("busy").hidden && !!document.getElementById("map") && document.getElementById("map")._view.w > w, w0, {timeout: 15000});
  const real = await p.page.evaluate(() => !!document.fullscreenElement);                   // a browser that gives no full screen gets the bigger map in the window
  if (real) await p.page.waitForFunction((n) => window.__fs > n, fs0);
  await p.calm(); await p.slips();
  eq(await p.page.getAttribute("#map-big", "aria-pressed"), "true"); eq(await p.fits(), true, "the full-screen map is wider than the window");
  eq((await mapView(p.page)).rings, 6, "the rings on the bigger map");
  const fs1 = await p.page.evaluate(() => window.__fs);
  await p.page.click("#map-big");
  // back: the page has left full screen and has been told so, the map is its old size again, and the page has stopped moving.
  // Leaving full screen, the page draws the map again and jumps to it, once when the browser's promise settles and once more when
  // the browser says the screen changed. Each jump scrolls the window, and a scroll puts a floating card away. The old check
  // clicked as soon as the page said it was no longer big: where the browser's word came late (it does, by some frames, in
  // Firefox and WebKit, and on a slow machine anywhere) the card was up and then gone, and the check waited 30 seconds for it.
  await p.page.waitForFunction(([n, real, w]) => !S.mapBig && !document.fullscreenElement && !document.body.classList.contains("bigmap") && (!real || window.__fs > n) && document.getElementById("busy").hidden && !!document.getElementById("map") && !!document.getElementById("map")._view && document.getElementById("map")._view.w <= w, [fs1, real, w0], {timeout: 15000});
  await p.calm(); await p.slips();
  eq(await p.page.getAttribute("#map-big", "aria-pressed"), "false"); eq((await mapView(p.page)).rings, 6);
  // the map answers the pointer where its areas are drawn: the tip names the poll, and a click brings up that poll's card.
  // (Whether the card then stays up is the defect written down under "focus: a click on a map area": in Firefox and WebKit the
  // page takes its own redraw of the pictures for a scroll and puts the card away, though the window has not moved.)
  const spot = await mapSpot(p.page, 315);
  await p.page.mouse.move(spot.x, spot.y); await p.page.waitForFunction((name) => !document.getElementById("tip").hidden && document.getElementById("tip").textContent.includes(name), spot.name);
  const again = await clickPoll(p, 315);
  eq(again.came, 315, "the card that came up after leaving full screen is not the clicked poll's. What moved the page: " + await p.log());
  // and it stays up. Where the same click left the card up before full screen, it must leave it up after; where it did not
  // (the defect above), the card may only have gone the way that defect takes it: by a scroll event, never any other way.
  const kept = (g) => g.pin === 315 && g.map === 315 && g.floating === 1;
  if (kept(first)) ok(kept(again), `before full screen the card stayed up; after it, it did not: ${JSON.stringify(again)}`);
  else ok(kept(again) || scrolledAway(again, 315), `after full screen the card is gone, and not the way the written-down defect takes it (a scroll event, with the window where it was): ${JSON.stringify(again)}`);
  ok(kept(first) || scrolledAway(first, 315), `before full screen the card is gone, and not the way the written-down defect takes it (a scroll event, with the window where it was): ${JSON.stringify(first)}`);
  if (again.floating) { await p.page.keyboard.press("Escape"); eq(await p.count("#pcard"), 0, "Escape did not put the card away"); }
  await p.done();
});

// ---------- Download CSV
check("Download CSV: a row for each mark, headings that fit the file, a name that cannot become a formula, and a file name ending _marked.csv", async (b) => {
  const odd = {P001: "=SUM(A1:A9)", P002: "+41 555 0100", P003: "-2 East", P004: "@home", P005: "<b>Bold</b> & Sons", P006: "Smith; \"The Hall\""};
  const p = await opened(b, practiceWith("odd names.csv", (c) => (odd[c[0]] ? [c[0], odd[c[0]], ...c.slice(2)] : c)));
  eq(await marksOf(p), planted);
  const file = await p.save(() => p.press("#btn-csv")), raw = fs.readFileSync(file);
  ok(/odd names_marked\.csv$/.test(file), "the file's name: " + path.basename(file));
  eq([...raw.subarray(0, 3)], [0xef, 0xbb, 0xbf], "the mark that tells a spreadsheet the file is UTF-8");
  const text = raw.toString("utf8").slice(1); ok(!/[^\r]\n/.test(text) && text.includes("\r\n"), "lines do not end the way a spreadsheet on Windows expects");
  const rows = cells(text), head = rows[0], at = head.indexOf("District");
  ok(at === 0 || at === 1, "the headings begin with the district, or with a card number and then the district: " + head.slice(0, 3));
  eq(head.slice(at), ["District", "Poll", "Poll name", "Question", "What it looks like", "First answer", "First answer, in the file", "Second answer", "Second answer, in the file", "First answer, expected", "Second answer, expected", "Standard deviations from expected", "What to check", "Marking line", "Part results", "Results file", "Fingerprint", "SNIFFTEST version"]);
  eq(rows.length - 1, 7, "a row for each marked count"); ok(rows.every((r) => r.length === head.length), "a row with more or fewer cells than the headings");
  const want = await p.page.evaluate(() => S.marks.map((m) => [m.unit, String(m.q), m.kindWords, String(m.a), String(m.b)]));
  eq(rows.slice(1).map((r) => [r[at + 1], r[at + 3].replace(/\D/g, ""), r[at + 4], r[at + 6], r[at + 8]]), want.map((w) => [w[0], w[1].replace(/\D/g, ""), w[2], w[3], w[4]]), "the rows against the marks, furthest first");
  for (const r of rows.slice(1)) for (const c of r) ok(!/^[=+\-@\t\r]/.test(c) || /^-?\d+([.,]\d+)?$/.test(c), "a cell a spreadsheet would run as a formula: " + c);
  for (const [id, name] of Object.entries(odd)) { const r = rows.find((x) => x[at + 1] === id); ok(r && r[at + 2].includes(name), `the name of ${id} did not come through whole: ${r && r[at + 2]}`); }
  ok(rows.slice(1).every((r) => r[at + 15] === "odd names.csv" && /^[0-9a-f]{64}$/.test(r[at + 16]) && r[at + 13] === "6"), "the file, its fingerprint and the marking line on every row");
  // a name with marks of its own is shown on the page as text
  await p.all();
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card h3")].some((h) => h.textContent === "<b>Bold</b> & Sons") && !document.querySelector("#cards h3 b")), true, "a poll's name was read as HTML");
  await p.done();
  // a computer that writes decimals with a comma: the numbers follow it, and every row still has as many cells as the headings
  const de = await practice(b, {locale: "de-DE"});
  const dr = cells(fs.readFileSync(await de.save(() => de.press("#btn-csv")), "utf8").slice(1)), sd = dr[0].indexOf("Standard deviations from expected");
  eq(dr.length - 1, 7); ok(sd >= 0 && dr.slice(1).every((r) => r.length === dr[0].length && /^\d+,\d$/.test(r[sd])), "decimal commas broke the rows apart, or were not used: " + dr[1]);
  await de.done();
  // votes between names: the headings say contest and names, not question and answers
  const k = await opened(b, corpus("kind_two_votes.csv"));
  const kf = await k.save(() => k.press("#btn-csv")), kr = cells(fs.readFileSync(kf, "utf8").slice(1)), kat = kr[0].indexOf("District");
  ok(/kind_two_votes_marked\.csv$/.test(kf));
  eq(kr[0].slice(kat, kat + 11), ["District", "Poll", "Poll name", "Contest", "What it looks like", "First name", "First name's votes, in the file", "Second name", "Second name's votes, in the file", "First name's votes, expected", "Second name's votes, expected"]);
  eq(kr.length - 1, await k.page.evaluate(() => S.marks.length));
  await k.done();
});

// ---------- the four other kinds of vote (app/kinds.js), each on a made-up file with planted swaps (tools/make_kinds.py)
const kindKey = JSON.parse(fs.readFileSync(corpus("kind_planted.json"), "utf8"));
for (const [file, kind] of [["kind_rounds.csv", "rounds"], ["kind_two_votes.csv", "two_votes"], ["kind_lists.csv", "lists"], ["kind_contests.csv", "contests"]]) {
  check(`other kinds of vote, ${kind}: opens straight to the page, the planted swaps are marked, and the cards, the picture and the opened poll hold them`, async (b) => {
    for (const url of kind === "rounds" ? [CORE, FULL] : [CORE]) {
      const p = await open(b, {url});
      await p.drop(corpus(file)); await p.ready();
      eq(await p.views(), ["page"], "screens on the way from the file to the page");
      eq(await p.page.evaluate(() => S.verdict.kind), kind); eq(await p.page.getAttribute("#headline", "data-state"), "marks");
      // every planted swap is marked. Two votes on one ballot: the mark may sit on the same pair in the other vote.
      const marks = await p.page.evaluate(() => S.marks.map((m) => [m.unit, S.T.pairs[m.j].c, S.T.pairs[m.j].a, S.T.pairs[m.j].b, m.kind]));
      let swapped = 0;
      for (const [poll, a, b2] of kindKey[file]) {
        const [contest, first] = a.split(" - "), second = b2.split(" - ")[1], pair = [first, second].sort().join("|");
        const hit = marks.filter((m) => m[0] === poll && [m[2], m[3]].sort().join("|") === pair && (kind === "two_votes" || m[1] === contest));
        ok(hit.length >= 1, `the swap planted at ${poll} (${a}, ${b2}) is not marked`);
        if (hit.some((m) => m[4] === "swapped")) swapped++;
      }
      ok(swapped >= kindKey[file].length * 0.75, `only ${swapped} of ${kindKey[file].length} planted swaps are named “Looks swapped”`);
      await p.all();
      const polls = await p.page.evaluate(() => new Set(S.marks.map((m) => m.u)).size);
      has(await p.text("#head-n"), `${polls} polls to check`); has(await p.text("#head-counts"), `${marks.length} counts marked`);
      // the cards: every poll to check, or the first 60 of them, the furthest first
      const first = Math.min(polls, 60);
      eq(await p.count("#cards .card"), first, "the cards to start with: every poll to check, or the first 60"); eq(await p.count("#cards .card .card-pairs"), first, "the cards are not laid out as pairs of names");
      eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => Number(c.dataset.u))), (await stepOrder(p.page)).slice(0, first), "the cards are not the polls to check, the furthest first");
      ok(await p.count("#cards .card .card-row.card-mark") >= 1 && await p.count("#cards .card .card-foot") >= 1, "a marked row and the one line under the bars");
      eq(await p.page.evaluate(() => [...document.querySelectorAll("#sec-pictures h3.pich")].map((x) => x.textContent)), ["Expected against in the file", "Swap pile-up"]);
      const s = await picState(p.page); eq([s.B.check, s.B.rings, s.B.points], [[], marks.length, s.checked], "the picture against the marks: the check's own count, its marked dots, and its dots");
      await p.page.evaluate(() => { document.getElementById("how").open = true; });
      if (await p.page.evaluate(() => S.effect && S.effect.swapped)) has(await p.text("#effect-note"), "votes, not seats");
      const said = (await p.page.evaluate(() => document.body.innerText)).toLowerCase();
      for (const bad of ["does not apply", "does not work", "fails", "other questions", "all questions"]) ok(!said.includes(bad), `the page says “${bad}” on a vote between names`);
      await p.slips();
      // a card opens the whole poll
      await p.go("polls"); await p.page.click("#cards .card h3"); await p.page.waitForSelector("#poll-dialog[open] .card");
      await neverFlips(p, "#poll-dialog", "the opened poll"); await p.slips();
      await p.page.keyboard.press("Escape");
      eq(await p.fits(), true);
      // past 60 polls to check: the page says how many are shown; a poll that comes into focus beyond them has its card drawn
      // (the cards are drawn up to the 60 that holds it); and the button shows the next 60, or what is left
      if (polls > 60) {
        has(await p.text("#polls-n"), `The first 60 of ${polls} polls are shown.`); has(await p.text("#polls-more"), `Show ${Math.min(60, polls - 60)} more`);
        const order = await stepOrder(p.page), far = order[Math.min(polls, 120) - 1];
        await p.page.evaluate((u) => Page.setFocus(u), far);
        eq([await p.count("#cards .card"), await p.page.evaluate((u) => [...document.querySelectorAll("#cards .card.on")].map((c) => Number(c.dataset.u)), far)], [Math.min(polls, 120), [far]], "a poll in focus past the first 60: the cards drawn, and the one picked out");
        await p.page.evaluate((u) => Page.setFocus(u), order[0]);
        if (polls > 120) { await p.page.click("#polls-more"); eq(await p.count("#cards .card"), Math.min(polls, 180), "“Show more” after the focus had drawn 120"); }
      } else eq(await p.count("#polls-more"), 0, "a button for more cards when every card is shown");
      await p.done();
    }
  });
}

// ---------- how the check works, and about this page
check("the planted-swap test: in the background it gives the same answer twice; with no background work it runs on the page; and on a vote of names", async (b) => {
  let p = await practice(b);
  await p.all(); await p.page.evaluate(() => { document.getElementById("how").open = true; }); await p.slips();
  eq(await p.count("#tails tr"), 5);
  has(await p.text("#rate"), "That is how long the list is, not a score."); ok(!/pass mark|most of them|score[^.]*\bhigh/i.test(await p.text("#rate")), "the rate line ranks the file");
  const run = async () => { await p.page.click("#run-planted"); await p.page.waitForFunction(() => S.planted && document.getElementById("busy").hidden && !!document.getElementById("planted-seen"), null, {timeout: 120000}); await p.slips(); return p.page.evaluate(() => JSON.stringify(S.planted)); };
  const first = await run();
  ok(await p.page.evaluate(() => S.cap.worker), "background work was not used");
  await p.page.evaluate(() => { S.planted = null; S.howOpen = true; redraw(["how"]); });
  eq(await run(), first, "the second run");
  await p.done();
  p = await practice(b, {init: () => { window.Worker = function () { throw new Error("blocked by policy"); }; }});
  await p.all(); await p.page.evaluate(() => { document.getElementById("how").open = true; });
  await p.page.click("#run-planted"); await p.page.waitForFunction(() => S.planted && document.getElementById("busy").hidden && !!document.getElementById("planted-seen"), null, {timeout: 180000});
  eq(await p.page.evaluate(() => [S.cap.worker, S.planted.seen > 0]), [false, true]);
  await p.page.click("#btn-about"); await p.page.waitForSelector("#computer-dialog[open]");
  ok(await p.count("#computer-dialog[open] #caps tr.no") >= 1, "“About this page” does not show that background work is missing"); await p.slips();
  await p.done();
  p = await opened(b, corpus("kind_rounds.csv"));
  await p.all(); await p.page.evaluate(() => { document.getElementById("how").open = true; });
  await p.page.click("#run-planted");
  await p.page.waitForFunction(() => S.planted && document.getElementById("busy").hidden && !!document.getElementById("planted-all"), null, {timeout: 180000}); await p.slips();
  const P = await p.page.evaluate(() => S.planted);
  ok(P.seen >= 15 && P.seenCaught >= P.seen * 0.9, `planted swaps that should stand out: ${P.seenCaught} of ${P.seen} caught`);
  await p.done();
});

check("About this page: what this browser can do, the practice file run to 7 of 7, and the build code", async (b) => {
  for (const url of [CORE, FULL]) {
    const p = await open(b, {url});
    await p.page.click("#btn-about"); await p.page.waitForSelector("#computer-dialog[open]"); await p.slips();
    await p.page.click("#run-practice");
    await p.page.waitForFunction(() => document.getElementById("practice-result").textContent.length > 0, null, {timeout: 60000});
    has(await p.text("#practice-result"), "7 of 7"); eq(await p.page.getAttribute("#practice-result", "class"), "good");
    has(await p.text("#caps"), "Present in this copy of the page");
    ok(/build code [0-9a-f]{8}\./.test(await p.text("#computer-dialog")), "no build code beside the version");
    eq(await p.fits(), true); await p.slips();
    await p.page.keyboard.press("Escape"); eq(await p.count("#computer-dialog[open]"), 0);
    await p.done();
  }
});

// ---------- a dark page, and a narrow window
check("a dark page and a 1024-pixel window: nothing runs off the side, on any screen of either page", async (b) => {
  const lum = (css) => { const m = css.match(/\d+/g).map(Number); return (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / 255; };
  for (const o of [{scheme: "dark", width: 1366}, {scheme: "light", width: 1024}, {scheme: "dark", width: 1024}]) for (const url of [CORE, FULL]) {
    const what = `${o.scheme}, ${o.width} wide, ${url === CORE ? "small page" : "full page"}`, fit = async (p, where) => { const w = await p.page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]); ok(w[0] <= w[1], `${what}: ${where} is ${w[0]} wide in a window of ${w[1]}`); };
    const p = await open(b, {...o, url});
    await fit(p, "the first screen");
    await (url === FULL ? p.load(practiceCsv, exampleMap) : p.page.click("#practice")); await p.ready(); await p.all();
    await fit(p, "the page");
    if (o.scheme === "dark") {
      ok(lum(await p.page.evaluate(() => getComputedStyle(document.body).backgroundColor)) < 0.2, what + ": the page is not dark"); ok(lum(await p.page.evaluate(() => getComputedStyle(document.body).color)) > 0.8, what + ": the words are not light");
      eq(await p.page.evaluate(() => DARK), true);
      // the pictures: their ground is the page's dark ground, with light ink on it
      const px = await p.page.evaluate(() => { const cv = document.querySelector("#pic-b canvas"), g = cv.getContext("2d"), d = g.getImageData(3, 3, 1, 1).data; let light = 0; const all = g.getImageData(0, 0, cv.width, cv.height).data; for (let i = 0; i < all.length; i += 4) if (all[i] > 200 && all[i + 1] > 200 && all[i + 2] > 190) light++; return {corner: [d[0], d[1], d[2]], light}; });
      ok(px.corner.every((v) => v < 60), what + ": the picture's ground is not dark: " + px.corner); ok(px.light > 100, what + ": no light ink on the picture");
    }
    for (const sec of ["pictures", "polls"].concat(url === FULL ? ["map"] : [])) { await p.go(sec); await fit(p, "the page at " + sec); }
    // every poll, the opened poll, how it was read, how the check works, about this page
    await p.page.selectOption("#polls-show", "all"); await fit(p, "the list of every poll");
    await p.page.evaluate(() => openPoll(S.marks[0].u)); await p.page.waitForSelector("#poll-dialog[open]"); await fit(p, "the opened poll");
    eq(await p.page.evaluate(() => { const d = document.getElementById("poll-dialog").getBoundingClientRect(); return d.left >= 0 && d.right <= window.innerWidth + 0.5; }), true, what + ": the opened poll is wider than the window");
    await p.page.keyboard.press("Escape");
    await p.page.evaluate(() => { document.getElementById("how").open = true; }); await p.go("how"); await fit(p, "how the check works");
    await p.page.click("#btn-about"); await p.page.waitForSelector("#computer-dialog[open]"); await fit(p, "about this page"); await p.page.keyboard.press("Escape");
    if (url === FULL) {
      if (o.scheme === "dark") {     // a saved picture is for a printed page: light, whatever the screen is
        await p.go("map"); const png = fs.readFileSync(await p.save(() => p.page.click("#map-save")));
        const corner = await p.page.evaluate(async (b64) => { const img = new Image(); img.src = "data:image/png;base64," + b64; await img.decode(); const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; const g = c.getContext("2d"); g.drawImage(img, 0, 0); return [...g.getImageData(3, 3, 1, 1).data]; }, png.toString("base64"));
        ok(corner[0] > 240 && corner[1] > 240 && corner[2] > 240, what + ": the saved map is not on white: " + corner);
        await p.page.waitForFunction(() => DARK === true);
      }
      await p.go("map"); await p.page.click("#map-how"); await p.page.waitForFunction(() => S.view === "join"); await p.slips(); await fit(p, "how the map was matched");
      await p.page.click("#join-back"); await p.ready();
    }
    await p.page.click("#btn-reading"); await p.page.waitForFunction(() => S.view === "reading"); await p.slips(); await fit(p, "how it was read");
    await p.page.click("#read-again"); await p.ready();
    await p.load(corpus("kind_two_votes.csv")); await p.ready(); await p.all(); await fit(p, "a vote between names"); await p.go("polls"); await fit(p, "a vote between names, at the polls");
    await p.done();
  }
});

// ---------- the keyboard
check("keyboard: every control in the bar is reached and pressed, and an opened poll keeps the keys until it is closed, then gives them back", async (b) => {
  const p = await open(b, {url: FULL});
  // some browsers on a Mac keep Tab for text boxes: there the key that reaches a button is Option and Tab
  await p.page.keyboard.press("Tab");
  const tab = await p.page.evaluate(() => document.activeElement && document.activeElement !== document.body) ? "Tab" : "Alt+Tab";
  await p.page.click("#practice"); await p.ready(); await p.all();
  const want = await p.shown("#top button, #top select, #top input, #top a[href]");
  ok(want.includes("btn-print") && want.includes("btn-csv") && want.includes("btn-open") && want.length >= 7, "the controls in the bar: " + want);
  await p.page.focus("#nav button"); const seen = [await p.page.evaluate(() => document.activeElement.id || document.activeElement.textContent.trim().slice(0, 24))];
  for (let i = 0; i < want.length + 4; i++) { await p.page.keyboard.press(tab); const at = await p.page.evaluate(() => (document.activeElement.closest("#top") ? document.activeElement.id || document.activeElement.textContent.trim().slice(0, 24) : null)); if (at == null) break; seen.push(at); }
  eq(seen, want, "the controls in the bar that the Tab key reaches, in order");
  // each is pressed with Enter: a jump puts its section just under the bar
  for (const sec of await p.page.evaluate(() => [...document.querySelectorAll("#nav button")].map((x) => x.dataset.sec))) {
    await p.page.focus(`#nav button[data-sec=${sec}]`); await p.page.keyboard.press("Enter"); await p.calm();
    const at = await p.page.evaluate((s) => { const bar = document.getElementById("top").getBoundingClientRect().bottom, top = document.getElementById("sec-" + s).getBoundingClientRect().top, strip = document.getElementById("readstrip").getBoundingClientRect(); return {top, bar: Math.max(bar, strip.height && strip.top < bar + 4 ? strip.bottom : bar), end: window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2}; }, sec);
    ok((at.top >= at.bar - 2 && at.top <= at.bar + 90) || at.end || (sec === "summary" && at.top >= 0), `Enter on “${sec}” left the section at ${Math.round(at.top)} with the bar ending at ${Math.round(at.bar)}`);
  }
  await p.page.focus("#btn-print"); await p.page.keyboard.press("Enter");
  await p.page.waitForFunction(() => window.__printed === 1);
  await p.page.focus("#btn-csv"); ok(/_marked\.csv$/.test(await p.save(() => p.page.keyboard.press("Enter"))), "Enter on Download CSV");
  await p.page.focus("#btn-open"); ok(await p.chooser(() => p.page.keyboard.press("Enter")), "Enter on Open another file");
  // a card is opened from the keyboard; the keys stay inside the opened poll; Escape closes it and the card has the keys again
  await p.go("polls"); await p.page.focus("#cards .card");
  const from = await p.page.evaluate(() => document.activeElement.dataset.u);
  ok(from != null, "a card cannot be reached by keyboard");
  await p.page.keyboard.press("Enter"); await p.page.waitForSelector("#poll-dialog[open]");
  eq(await p.page.evaluate(() => document.activeElement.id), "poll-close", "the opened poll does not take the keys");
  for (let i = 0; i < 6; i++) { await p.page.keyboard.press(i % 3 === 2 ? "Shift+" + tab : tab); ok(await p.page.evaluate(() => { const a = document.activeElement; return a === document.body || !!a.closest("#poll-dialog"); }), "the Tab key left the opened poll for something behind it"); }
  await p.page.keyboard.press("Escape"); await p.page.waitForFunction(() => !document.getElementById("poll-dialog").open);
  eq(await p.page.evaluate(() => document.activeElement.dataset && document.activeElement.dataset.u), from, "closing the poll did not give the keys back to its card");
  // the same for “About this page”
  await p.page.focus("#btn-about"); await p.page.keyboard.press("Enter"); await p.page.waitForSelector("#computer-dialog[open]");
  ok(await p.page.evaluate(() => !!document.activeElement.closest("#computer-dialog")), "“About this page” does not take the keys");
  await p.page.keyboard.press("Escape"); await p.page.waitForFunction(() => !document.getElementById("computer-dialog").open);
  eq(await p.page.evaluate(() => document.activeElement.id), "btn-about");
  await p.done();
});

// ---------- results files of your own (never run unless asked for; nothing of theirs is printed or kept)
if (process.env.SNIFFTEST_REAL) check("a real file: opens to the page, the cards never flip, the pictures hold the marks, nothing runs off the side", async (b) => {
  const groups = process.env.SNIFFTEST_REAL.split("|").map((g) => g.split("+").map((f) => path.resolve(f)));
  for (const [i, files] of groups.entries()) for (const scheme of ["light", "dark"]) {
    const what = `file ${i + 1}, ${scheme}`, p = await open(b, {url: FULL, scheme});
    await p.load(...files); await p.idle();
    if (await p.view() === "reading") { console.log(`        # ${what}: the page asks how to read it; left there`); await p.done(); continue; }
    if (await p.view() === "join") { await p.page.click(await p.count("#join-use") ? "#join-use" : "#join-back"); }
    await p.ready(); await p.all();
    eq(await p.fits(), true, what + ": wider than the window");
    const s = await picState(p.page); if (s.B) eq([s.B.check, s.B.rings], [[], s.marks], what + ": the picture against the check");
    const r = await neverFlips(p, "#cards", what);
    for (const sec of ["pictures", "map", "polls"]) await p.go(sec);
    console.log(`        # ${what}: state “${await p.page.getAttribute("#headline", "data-state")}”, ${s.marks} marks, ${r.cards} cards and ${r.rows} bars looked at${files.length > 1 ? ", map " + (await p.page.evaluate(() => (S.geo ? "used" : "not used"))) : ""}`);
    await p.done();
  }
});

// ---------- the poll in focus as the page opens, the numbers on the cards, the stepper in the bar, and the one filter
// What these lean on, in the page (app/ui.js, app/report.js):
//   Page.setFocus(u, j) puts poll u in focus (S.pin); Page.setFocus(-1) leaves none. The stepper and the filter's chip are in #bar-focus.
//   Page.setFilter({kind, question}) is the page's one filter (S.filter; null when every mark is shown).
//   cardNumber(u) is the number on a poll's card: 1 for the furthest marked poll, nothing for a poll with no mark.
/* The polls to check, the furthest first, each once. With a filter: the polls with a count it keeps, each standing where the
   furthest of the counts it keeps puts it. Worked out here from the check's own counts, not taken from the page's list. */
const stepOrder = (page, f) => page.evaluate((f) => { const far = new Map(); for (let u = 0; u < S.T.U; u++) for (const r of S.byPoll[u]) if (r && r.far && (!f || ((!f.kind || r.kind === f.kind) && (f.question == null || r.j === f.question)))) far.set(u, Math.max(far.get(u) || 0, Math.abs(r.z))); return [...far.keys()].sort((a, b) => far.get(b) - far.get(a)); }, f || null);
/* The chip that says what is shown: its words, and whether it has a button. */
const chipOf = (page) => page.evaluate(() => { const e = [...document.querySelectorAll("#top *, #readstrip *")].filter((x) => x.children.length <= 3 && /Showing/.test(x.textContent) && x.getClientRects().length).pop(); return e ? {words: e.textContent, close: !!e.querySelector("button") || !!(e.parentElement && e.parentElement.querySelector("button"))} : null; });
/* (The picture under a filter, dot by dot: dotsByFilter, with the picture's other helpers.) */

check("focus, to start with: the furthest marked poll is in focus: its card beside the pictures, nothing over the page, nothing scrolled", async (b) => {
  const p = await open(b, {url: FULL});
  await p.page.click("#practice"); await p.ready();
  const want = (await stepOrder(p.page))[0];
  eq(await p.page.evaluate(() => [S.pin, window.scrollY, !!document.getElementById("pcard")]), [want, 0, false], "as the page opens: the poll in focus, how far the window has moved, a card over the page");
  await p.all(); await p.go("pictures");
  const f = await focusCards(p.page);
  eq([f.pin, f.B, f.beside, f.floating, f.opened], [want, want, 1, 0, 0], "the furthest marked poll: in focus, drawn in focus on the picture, its card beside the picture, none over the page, none opened"); ok(f.row.includes(want), "its row in the list beside the picture is not picked out");
  await p.done();
  // nothing marked: no poll in focus, and no stepper
  const q = await opened(b, flatVote("flat_start.csv"));
  eq(await q.page.evaluate(() => [S.pin, document.getElementById("bar-focus").getClientRects().length]), [-1, 0], "a file with nothing marked: the poll in focus, and the stepper");
  await q.done();
});

check("card numbers: 1 for the furthest poll, on every card, beside the pictures, and first in the CSV", async (b) => {
  const p = await practice(b); await p.all();
  eq(await p.count("#cards .card .card-num"), 7, "a number on every card of a marked poll");
  const got = await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].map((c) => [Number(c.querySelector(".card-num").textContent.replace(/\D/g, "")), cardNumber(Number(c.dataset.u)), S.maxz[Number(c.dataset.u)], Number(c.dataset.u)]));
  eq(got.map((g) => g[0]), [1, 2, 3, 4, 5, 6, 7], "the numbers on the cards, in the order shown"); eq(got.map((g) => g[1]), got.map((g) => g[0]), "the number on a card is not cardNumber(u)");
  eq(got.map((g) => g[2]), got.map((g) => g[2]).sort((x, y) => y - x), "card 1 is not the furthest poll"); eq(got.map((g) => g[3]), await stepOrder(p.page), "the cards are not in the order the stepper walks");
  const rows = cells(fs.readFileSync(await p.save(() => p.press("#btn-csv")), "utf8").slice(1));
  eq(rows[0].indexOf("District"), 1, "the card number is not the CSV's first column"); ok(rows[0][0].trim().length > 0, "the card number's column has no heading");
  const byUnit = await p.page.evaluate(() => Object.fromEntries(S.marks.map((m) => [m.unit, cardNumber(m.u)])));
  ok(rows.slice(1).every((r) => Number(r[0]) === byUnit[r[2]]), "a row's card number is not its poll's");
  // beside the pictures: each row of the list starts with its poll's number, and the pictures are given the numbers of the 12 furthest marks
  await p.go("pictures");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#chart-ranked button[data-u]")].filter((x) => !x.querySelector("b") || Number(x.querySelector("b").textContent) !== cardNumber(Number(x.dataset.u))).length), 0, "rows of the list beside the pictures that do not start with their poll's number");
  const nums = await p.page.evaluate(() => { const m = picNums(), far = S.R.marked.slice().sort((a, b) => Math.abs(b.z) - Math.abs(a.z)).slice(0, 12); return {n: m.size, right: far.every((r) => m.get(r.u * S.T.Q + r.j) === cardNumber(r.u))}; });
  eq([nums.n, nums.right], [7, true], "the numbers the pictures write beside their rings: how many, and whether each is its poll's");
  // the card beside the pictures, the stepper, and the opened poll
  const m = await p.page.evaluate(() => { const m = S.marks[3]; picFocusOn(m.u, m.j); return {u: m.u, n: cardNumber(m.u)}; });
  eq(Number((await p.text("#pic-focus .card .card-num")).replace(/\D/g, "")), m.n, "the number on the card beside the pictures");
  eq(Number((await p.text("#step-open .card-num")).replace(/\D/g, "")), m.n, "the number beside the poll's name in the stepper");
  await p.page.evaluate((u) => openPoll(u), m.u); await p.page.waitForSelector("#poll-dialog[open] .card");
  eq(Number((await p.text("#poll-dialog .card .card-num")).replace(/\D/g, "")), m.n, "the number on the opened poll"); await p.slips(); await p.page.keyboard.press("Escape");
  // the number stays the poll's own in every other order; a poll with no mark has none
  await p.page.selectOption("#polls-sort", "file");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].every((c) => Number(c.querySelector(".card-num").textContent.replace(/\D/g, "")) === cardNumber(Number(c.dataset.u)))), true, "in the file's order the numbers no longer belong to their polls");
  await p.page.selectOption("#polls-show", "all");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#cards .card")].filter((c) => { const u = Number(c.dataset.u), n = c.querySelector(".card-num"), has = !!n && /\d/.test(n.textContent); return S.nmark[u] > 0 ? !has || Number(n.textContent.replace(/\D/g, "")) !== cardNumber(u) : has; }).length), 0, "among all the polls: a marked poll without its number, or a poll with no mark that has one");
  await p.done();
});

check("the stepper in the bar: Previous, “Poll 3 of 7”, the poll's name, Next; by arrow keys; inside a filter; and with no poll in focus it stays, names no poll, and Next gives poll 1", async (b) => {
  const p = await practice(b, {url: FULL}); await p.all();
  const order = await stepOrder(p.page), names = await p.page.evaluate(() => S.T.names);
  await p.page.evaluate((u) => Page.setFocus(u), order[2]); await p.calm();
  const bar = async () => p.page.evaluate(() => { const h = document.getElementById("bar-focus"); return {shown: !h.hidden && h.getClientRects().length > 0, inBar: !!h.closest("#top"), words: h.innerText.replace(/\s+/g, " ").trim(), buttons: [...h.querySelectorAll("button")].map((x) => x.textContent.trim())}; });
  const pin = () => p.page.evaluate(() => S.pin), next = () => p.press("#bar-focus button", "Next"), prev = () => p.press("#bar-focus button", "Previous");
  let s = await bar();
  ok(s.shown && s.inBar, "the stepper is not in the bar with a poll in focus");
  ok(/\bPoll 3 of 7\b/.test(s.words), "the stepper's words: " + s.words); has(s.words, names[order[2]], "the stepper names the poll in focus");
  ok(s.buttons.some((x) => /Previous/.test(x)) && s.buttons.some((x) => /Next/.test(x)), "the stepper's buttons: " + s.buttons);
  eq(await p.page.evaluate(() => cardNumber(S.pin)), 3, "the stepper's number and the card's number for the same poll");
  await p.go("pictures");
  await next();
  eq(await pin(), order[3], "Next did not go to the next furthest poll"); s = await bar(); ok(/\bPoll 4 of 7\b/.test(s.words), s.words); has(s.words, names[order[3]]);
  const y0 = await p.page.evaluate(() => window.scrollY);
  await prev(); await prev();
  eq(await pin(), order[1]);
  let f = await focusCards(p.page); eq([f.B, f.beside + f.floating + f.opened], [order[1], 1], "the poll the stepper is on is the one drawn in focus on the picture, with one card");
  eq(await p.page.evaluate(() => window.scrollY), y0, "the window moved when the stepper was pressed with the card beside the picture in sight");
  // the two ends: Previous on the first and Next on the last go nowhere
  await p.page.evaluate((u) => Page.setFocus(u), order[0]); eq(await prev(), false, "Previous can be pressed on the first poll"); eq(await pin(), order[0], "Previous on the first poll");
  await p.page.evaluate((u) => Page.setFocus(u), order[6]); eq(await next(), false, "Next can be pressed on the last poll"); eq(await pin(), order[6], "Next on the last poll"); ok(/\bPoll 7 of 7\b/.test((await bar()).words));
  // the arrow keys, with the keyboard on the stepper
  await p.page.evaluate((u) => { Page.setFocus(u); [...document.querySelectorAll("#bar-focus button")].find((x) => x.textContent.includes("Next")).focus(); }, order[1]);
  await p.page.keyboard.press("ArrowRight"); eq(await pin(), order[2], "the right arrow key on the stepper");
  await p.page.keyboard.press("ArrowLeft"); await p.page.keyboard.press("ArrowLeft"); eq(await pin(), order[0], "the left arrow key on the stepper");
  ok(await p.page.evaluate(() => !!document.activeElement.closest("#bar-focus")), "stepping by keyboard took the keyboard off the stepper");
  eq(await p.fits(), true); await p.slips();
  // inside a filter: only the polls it lets through, the furthest first
  const inside = await stepOrder(p.page, {kind: "swapped", question: null});
  eq(inside.length, 5, "the practice file's polls with a count that looks swapped");
  await p.page.evaluate((u) => { Page.setFilter({kind: "swapped", question: null}); Page.setFocus(u); }, inside[0]); await p.calm();
  s = await bar(); ok(/\bPoll 1 of 5\b/.test(s.words), "the stepper inside a filter: " + s.words);
  const seen = [inside[0]]; for (let i = 0; i < 4; i++) { await next(); seen.push(await pin()); }
  eq(seen, inside, "Next inside a filter: the polls it lets through, the furthest first"); ok(/\bPoll 5 of 5\b/.test((await bar()).words));
  await p.page.evaluate(() => Page.setFilter(null)); await p.page.evaluate((u) => Page.setFocus(u), order[2]); ok(/\bPoll 3 of 7\b/.test((await bar()).words), "the filter gone, the stepper counts every marked poll again");
  // the poll's name in the stepper opens that poll, and leaves it in focus
  await p.press("#step-open"); await p.page.waitForSelector("#poll-dialog[open] .card");
  has(await p.text("#poll-dialog"), names[order[2]], "the name in the stepper opened another poll"); await p.slips();
  await p.page.keyboard.press("Escape"); await p.page.waitForFunction(() => !document.getElementById("poll-dialog").open); eq(await pin(), order[2]);
  // the ✕ beside the name lets the poll go. The stepper stays, so that stepping can start again: it says how many polls there
  // are to check, names no poll, and Next gives poll 1
  ok(await p.press("#step-clear"), "the button that lets the poll in focus go cannot be pressed"); await p.calm();
  s = await bar(); f = await focusCards(p.page);
  eq([f.pin, f.B, f.floating + f.opened], [-1, -1, 0], "after ✕: the poll in focus, the poll drawn in focus on the picture, cards over the page");
  eq([s.shown, s.words, await p.count("#step-open"), await p.count("#step-clear")], [true, "‹ Previous 7 polls to check Next ›", 0, 0], "with no poll in focus the stepper stays in the bar, says how many polls there are to check, and names none");
  eq(names.filter((n, u) => order.includes(u) && s.words.includes(n)), [], "the stepper names a poll with none in focus");
  eq(await p.page.evaluate(() => window.scrollY), y0, "the window moved when the poll in focus was let go");
  ok(await next(), "Next cannot be pressed with no poll in focus"); eq(await pin(), order[0], "Next with no poll in focus does not give poll 1");
  s = await bar(); ok(/\bPoll 1 of 7\b/.test(s.words), s.words); has(s.words, names[order[0]]); eq(await p.page.evaluate(() => cardNumber(S.pin)), 1);
  await p.slips();
  await p.done();
});

check("the stepper, where the window shows no card for its poll: from the top of a long page, and from its foot, a step brings the pictures up with the poll's card; at the map, at the cards, and with that card in sight, the window stays", async (b) => {
  // a short window: the summary fills it, and the card beside the picture is below its lower edge
  const p = await opened(b, [practiceCsv, exampleMap], {url: FULL, height: 460});
  const order = await stepOrder(p.page), next = () => p.press("#bar-focus button", "Next"), prev = () => p.press("#bar-focus button", "Previous");
  /* Where the window is: how far down; the section its middle is in; the card beside the picture, and whether it is in sight
     (its top under the bar, and 140 pixels of it, or all of it, above the window's lower edge); and how far under the bar
     the pictures section starts. */
  const where = () => p.page.evaluate(() => { const bar = document.getElementById("top").getBoundingClientRect().bottom, mid = window.innerHeight / 2, c = document.querySelector("#pic-focus .card"), r = c ? c.getBoundingClientRect() : null;
    return {y: Math.round(window.scrollY), pin: S.pin, beside: c ? Number(c.dataset.u) : null, seen: !!r && r.top >= bar - 1 && window.innerHeight - r.top >= Math.min(r.height, 140), pictures: Math.round(document.getElementById("sec-pictures").getBoundingClientRect().top - bar),
      mid: [...document.querySelectorAll("section.sec")].filter((h) => { const q = h.getBoundingClientRect(); return !h.hidden && q.top < mid && q.bottom > mid; }).map((h) => h.dataset.sec)}; });
  const brought = async (u, what) => { await p.page.waitForFunction((u) => S.pin === u, u); await p.calm(); await p.slips(); const w = await where();
    eq([w.beside, w.seen, w.mid.includes("pictures")], [u, true, true], what + ": the card beside the picture, whether it is in sight, and whether the window is at the pictures");
    ok(w.pictures >= -2 && w.pictures <= 90, `${what}: the pictures section starts ${w.pictures} pixels under the bar`); return w; };
  let w = await where();
  eq([w.y, w.pin, w.seen, w.mid.includes("map") || w.mid.includes("polls")], [0, order[0], false, false], "as the page opens in a short window: at the top, the furthest poll in focus, its card beside the picture out of sight, and neither the map nor the cards in the middle of the window");
  ok(await next(), "Next cannot be pressed"); w = await brought(order[1], "Next from the top of the page"); ok(w.y > 0, "Next from the top of the page left the window at the top");
  // the card is in sight now: another step changes the card and leaves the window where it is
  ok(await next(), "Next cannot be pressed"); const w2 = await brought(order[2], "Next with the card in sight"); eq(w2.y, w.y, "the window moved on a step with the card beside the picture in sight");
  // from the foot of the page, past the cards
  await p.all(); await p.page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight)); await p.calm();
  w = await where(); ok(!w.seen && !w.mid.includes("map") && !w.mid.includes("polls") && !w.mid.includes("pictures"), "the foot of the page should show neither the pictures, the map nor the cards: " + JSON.stringify(w));
  const foot = w.y;
  ok(await prev(), "Previous cannot be pressed"); w = await brought(order[1], "Previous from the foot of the page"); ok(w.y < foot, "Previous from the foot of the page left the window at the foot");
  // at the map the window stays: the poll in focus is shown on the map
  await p.go("map"); w = await where(); ok(w.mid.includes("map"), "the window is not at the map: " + JSON.stringify(w));
  ok(await next(), "Next cannot be pressed"); await p.page.waitForFunction((u) => S.pin === u, order[2]); await p.calm(); await p.slips();
  let f = await focusCards(p.page); eq([(await where()).y, f.map == null || f.map === order[2]], [w.y, true], "a step at the map: where the window is, and the poll in focus on the map");
  // at the cards (the list of cards across the middle of the window) the window stays at the cards, and the card of the poll in
  // focus is kept in the window: the fourth card stands in the second row, which this short window does not reach until it is stepped to
  await p.go("polls"); await p.into("#cards .card"); w = await where();
  const cardsAt = () => p.page.evaluate(() => { const mid = window.innerHeight / 2, box = document.getElementById("cards").getBoundingClientRect(), on = [...document.querySelectorAll("#cards .card.on")], r = on.length ? on[0].getBoundingClientRect() : null, bar = document.getElementById("top").getBoundingClientRect().bottom; return {across: box.top < mid && box.bottom > mid, us: on.map((x) => Number(x.dataset.u)), inWindow: !!r && r.top >= bar - 1 && r.bottom <= window.innerHeight + 1}; });
  let c = await cardsAt(); ok(w.mid.includes("polls") && c.across, "the window is not at the cards: " + JSON.stringify([w, c]));
  await p.page.evaluate((u) => Page.setFocus(u), order[2]); await p.calm();
  const cut = await p.page.evaluate((u) => document.querySelector(`#cards .card[data-u="${u}"]`).getBoundingClientRect().bottom > window.innerHeight + 40, order[3]);
  ok(cut, "the made-up window is not short enough: the whole of the fourth card is in it before it is stepped to");
  ok(await next(), "Next cannot be pressed"); await p.page.waitForFunction((u) => S.pin === u, order[3]); await p.calm(); await p.slips();
  c = await cardsAt();
  eq([c.us, c.inWindow, c.across, (await where()).mid.includes("polls")], [[order[3]], true, true, true], "a step at the cards: the card picked out, whether all of it is in the window, and whether the window is still at the cards");
  await p.done();
});

check("one filter: a chip says what is shown; the cards, the list and the picture keep to it; the CSV still holds every mark", async (b) => {
  const p = await practice(b); await p.all();
  const cardsKeep = (f) => p.page.evaluate((f) => [...document.querySelectorAll("#cards .card")].filter((c) => !S.byPoll[Number(c.dataset.u)].some((r) => r && r.far && (!f.kind || r.kind === f.kind) && (f.question == null || r.j === f.question))).length, f);
  await p.page.evaluate(() => Page.setFilter({kind: "swapped", question: null})); await p.all();
  eq(await p.page.evaluate(() => [S.filter && S.filter.kind, S.filter && S.filter.question == null]), ["swapped", true]);
  let chip = await chipOf(p.page);
  ok(chip && /Looks swapped/.test(chip.words) && chip.close, "no chip that says what is shown, with a button to end it: " + JSON.stringify(chip));
  eq([await cardsKeep({kind: "swapped", question: null}), await p.count("#cards .card")], [0, 5], "cards the filter should have left out, and cards shown");
  eq(cells(fs.readFileSync(await p.save(() => p.press("#btn-csv")), "utf8").slice(1)).length - 1, 7, "the CSV holds only what is shown, not every mark");
  await p.slips(); eq(await p.fits(), true);
  // the picture: the list beside it, and the marked dots (in full where the filter lets a count through, faint where it does not)
  await p.page.evaluate(() => Page.setFocus(-1));
  await p.go("pictures");
  eq(await p.page.evaluate(() => [...document.querySelectorAll("#chart-ranked button[data-u]")].map((x) => S.byPoll[Number(x.dataset.u)][Number(x.dataset.q)].kind)), ["swapped", "swapped", "swapped", "swapped", "swapped"], "the list beside the picture");
  let rings = await dotsByFilter(p.page);
  eq([rings.filter((r) => r.shown).length, wrongWay(rings)], [5, []], "marked dots the filter lets through, and dots painted the wrong way (in full though left out, or faint though let through)");
  const hid = await p.page.evaluate(() => { const r = S.R.marked.find((x) => x.kind !== "swapped"), at = document.querySelector("#pic-b canvas")._at(r.u, r.j); return {x: at.clientX, y: at.clientY, name: S.T.names[r.u], u: r.u}; });
  await p.into("#pic-b canvas"); const hid2 = await p.page.evaluate((u) => { const r = S.R.marked.find((x) => x.u === u), at = document.querySelector("#pic-b canvas")._at(r.u, r.j); return {x: at.clientX, y: at.clientY}; }, hid.u);
  await p.page.mouse.move(hid2.x, hid2.y); await p.calm();
  ok(await p.page.evaluate((name) => { const t = document.getElementById("tip"); return t.hidden || !t.textContent.includes(name); }, hid.name), "a marked dot the filter leaves out still answers the pointer");
  await p.page.mouse.click(hid2.x, hid2.y); await p.calm(); ok(await p.page.evaluate((u) => S.pin !== u, hid.u), "a click on a marked dot the filter leaves out brought its poll into focus");
  // a question; a kind and a question together
  await p.page.evaluate(() => { Page.setFocus(-1); Page.setFilter({kind: null, question: 2}); }); await p.all();
  chip = await chipOf(p.page); const q3 = await p.page.evaluate(() => qshort(2));
  ok(chip && chip.words.includes(q3) && !/Looks swapped/.test(chip.words), `the chip for a question alone (wanted “${q3}”): ` + JSON.stringify(chip));
  const onQ3 = await p.page.evaluate(() => new Set(S.R.marked.filter((r) => r.j === 2).map((r) => r.u)).size);
  eq([await cardsKeep({kind: null, question: 2}), await p.count("#cards .card")], [0, onQ3], "a question alone: cards the filter should have left out, and cards shown");
  rings = await dotsByFilter(p.page); eq([rings.filter((r) => r.shown).length, wrongWay(rings)], [await p.page.evaluate(() => S.R.marked.filter((r) => r.j === 2).length), []], "a question alone: marked dots the filter lets through, and dots painted the wrong way");
  await p.page.evaluate(() => Page.setFilter({kind: "swapped", question: 2})); await p.all();
  chip = await chipOf(p.page); ok(chip && chip.words.includes(q3) && /Looks swapped/.test(chip.words), "the chip for a kind and a question: " + JSON.stringify(chip));
  eq(await cardsKeep({kind: "swapped", question: 2}), 0, "a kind and a question: cards the filter should have left out"); await p.slips(); eq(await p.fits(), true);
  // the chip's button ends it, everywhere, and the window stays where it is
  const y = await p.page.evaluate(() => window.scrollY);
  ok(await p.press("#bar-focus .sum-chip button"), "the chip's button cannot be pressed");
  eq(await p.page.evaluate(() => S.filter), null, "the chip's button did not clear the filter"); await p.all();
  eq([await p.count("#cards .card"), await chipOf(p.page), (await dotsByFilter(p.page)).filter((r) => !r.under && !r.ink).length, await p.page.evaluate(() => window.scrollY)], [7, null, 0, y], "the filter gone: the cards, the chip, marked dots still faint, and where the window is");
  await p.done();
});

// ---------- the summary (the headline with who wins, and the grid of marks) and the file (the totals as read, what was checked):
//            app/report.js: sumGrid, sumWins, sumTotals, sumChecked
/* A made-up vote of many questions, two answers each, with one swap planted on each of the first `swaps` questions, at a poll of its own. */
function wideVote(name, questions, swaps) {
  let seed = 2468; const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const lines = ["poll,name,question,yes,no"];
  for (let i = 1; i <= 300; i++) {
    const n = 400 + Math.floor(rnd() * 300), lean = (rnd() - 0.5) * 0.24;
    for (let q = 0; q < questions; q++) {
      const base = (q % 2 ? 0.74 : 0.26) + ((q % 5) - 2) * 0.015, sh = Math.min(0.94, Math.max(0.06, base + (q % 2 ? -lean : lean) + (rnd() - 0.5) * 0.03));
      let yes = Math.round(n * sh), no = n - yes; if (q < swaps && i === 20 * (q + 1)) [yes, no] = [no, yes];
      lines.push(`W${String(i).padStart(3, "0")},Wide poll ${i},${q + 1},${yes},${no}`);
    }
  }
  return make(name, toSpec(lines.join("\n") + "\n"));
}
/* The grid of marks as the page shows it, beside the check's own counts of marks. */
const gridOf = (page) => page.evaluate(() => {
  const grid = document.querySelector("#sec-summary .sum-grid"), R = S.R, T = S.T, n = (x) => (x && /\d/.test(x.textContent) ? Number(x.textContent.replace(/\D/g, "")) : null), count = (k, j) => R.marked.filter((r) => (k == null || r.kind === k) && (j == null || r.j === j)).length;
  if (!grid) return null;
  const cols = [...grid.querySelectorAll("thead tr:last-child th")].map((th) => ({name: th.textContent.trim(), press: !!th.querySelector("button.sum-col"), q: th.querySelector("button.sum-col") ? Number(th.querySelector("button.sum-col").dataset.q) : null, rest: th.classList.contains("sum-rest"), all: th.classList.contains("sum-tt")}));
  const cells = [...grid.querySelectorAll("tbody button.sum-cell")].map((c) => ({kind: c.dataset.kind, q: Number(c.dataset.q), says: n(c), is: count(c.dataset.kind, Number(c.dataset.q)), wide: parseFloat(c.style.getPropertyValue("--w")), col: c.closest("td").cellIndex - 1}));
  const rows = [...grid.querySelectorAll("tbody tr")].map((tr) => ({kind: tr.dataset.kind, name: tr.querySelector("th").textContent.trim(), label: W["k_" + tr.dataset.kind], press: !!tr.querySelector("th button.sum-row[data-kind]"), says: n(tr.querySelector("td.sum-tt")), is: count(tr.dataset.kind, null), bold: Number(getComputedStyle(tr.querySelector("td.sum-tt")).fontWeight) >= 600, rest: n(tr.querySelector("td.sum-rest")), restPress: !!tr.querySelector("td.sum-rest button")}));
  const want = new Map(); for (const r of R.marked) want.set(r.kind + "|" + r.j, (want.get(r.kind + "|" + r.j) || 0) + 1);
  return {cols, cells, rows, foot: [...grid.querySelectorAll("tfoot th, tfoot td")].map((x) => x.textContent.trim()), footBold: [...grid.querySelectorAll("tfoot td")].every((x) => Number(getComputedStyle(x).fontWeight) >= 600), check: grid._check(), kinds: KINDS.filter((k) => count(k, null) > 0),
    perQ: T.questions.map((_, j) => count(null, j)), qs: T.questions.map((_, j) => qshort(j)), all: R.marked.length, want: [...want.entries()].map(([k, v]) => k + "=" + v).sort(), Q: T.Q, h: grid.closest(".sum-marks").querySelector("h3").textContent};
});
/* The grid holds the marks: a number for each kind of mark on each question that has one, the totals at the right and at the foot. */
function gridHolds(g, what) {
  ok(g, what + ": no grid of marks in the summary");
  eq(g.check, [], what + ": the grid against the check, by the page's own count");
  // down: the kinds of mark that there are, by name, each with its total in bold
  eq(g.rows.map((r) => r.kind), g.kinds, what + ": the rows are not the kinds of mark that there are"); eq(g.rows.filter((r) => r.name !== r.label || !r.press), [], what + ": a row whose name is not its kind's, or cannot be pressed");
  eq(g.rows.filter((r) => r.says !== r.is || !r.bold).map((r) => [r.kind, r.says, r.is, r.bold]), [], what + ": a row's total that is not the marks of that kind, or is not bold");
  // across: the questions (10 at most, then one column for the others), then the total
  const qcols = g.cols.filter((c) => !c.rest && !c.all);
  ok(qcols.length <= 10 && g.cols[g.cols.length - 1].all && g.cols[g.cols.length - 1].name === "All", what + ": the columns: " + g.cols.map((c) => c.name));
  // in the cells: the number of marks of that kind on that question, under that question's name, on a bar scaled to the largest
  eq(g.cells.filter((c) => c.says !== c.is).slice(0, 3), [], what + ": a number in the grid that is not the count of marks of that kind on that question");
  eq(g.cells.filter((c) => g.cols[c.col].q !== c.q).slice(0, 3), [], what + ": a number that does not stand under its own question's name");
  const most = Math.max(...g.want.map((w) => Number(w.split("=")[1])), ...g.rows.map((r) => r.rest || 0)), qOf = (c) => (c.q != null ? c.q : g.qs.indexOf(c.name));
  eq(g.cells.filter((c) => Math.abs(c.wide - 100 * c.says / most) > 0.06).slice(0, 3), [], what + ": a cell's grey bar is not its number against the largest cell");
  const inCols = new Set(qcols.map((c) => c.q)), shown = g.want.filter((w) => inCols.has(Number(w.split("=")[0].split("|")[1])));
  eq(g.cells.map((c) => `${c.kind}|${c.q}=${c.says}`).sort(), shown.sort(), what + ": the cells are not the kinds and questions that have marks");
  eq(g.cells.reduce((s, c) => s + c.says, 0) + g.rows.reduce((s, r) => s + (r.rest || 0), 0), g.all, what + ": the grid's numbers do not add up to the marks");
  // at the foot: each question's marks, and all of them
  eq(g.foot[0], "All"); eq(g.foot[g.foot.length - 1], String(g.all), what + ": the total at the foot"); ok(g.footBold, what + ": the totals at the foot are not bold");
  eq(qcols.filter((c) => qOf(c) < 0).map((c) => c.name), [], what + ": a column that is not one of the file's questions");
  eq(g.foot.slice(1, 1 + qcols.length), qcols.map((c) => (g.perQ[qOf(c)] ? String(g.perQ[qOf(c)]) : "")), what + ": the totals under the questions");
  eq(qcols.filter((c) => c.press !== g.perQ[qOf(c)] > 0).map((c) => c.name), [], what + ": a question with marks whose name cannot be pressed, or one with none whose name can");
}
check("the summary grid: each number is the marks of that kind on that question, with the totals; a press on a number, a kind or a question shows just those, and a second press shows every mark again", async (b) => {
  const p = await practice(b); await p.all();
  let g = await gridOf(p.page); gridHolds(g, "the practice file"); eq(g.h, "Marked counts, by question");
  eq([g.cols.map((c) => c.name), g.all], [["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "All"], 7], "the practice file: a column for each question, then the total");
  await p.into("#sec-summary .sum-grid");
  const y = await p.page.evaluate(() => window.scrollY), cell = '#sec-summary .sum-grid button.sum-cell[data-kind="swapped"][data-q="2"]';
  const now = async () => { await p.calm(); return p.page.evaluate(() => ({f: S.filter, on: [...document.querySelectorAll("#sec-summary .sum-grid button")].filter((x) => x.classList.contains("on") || x.getAttribute("aria-pressed") === "true").map((x) => [x.classList.contains("on"), x.getAttribute("aria-pressed"), x.dataset.kind || null, x.dataset.q != null ? Number(x.dataset.q) : null]), cards: [...document.querySelectorAll("#cards .card")].map((c) => Number(c.dataset.u)), y: window.scrollY})); };
  const shows = async (f, what) => {
    const s = await now(), chip = await chipOf(p.page);
    eq(s.f, f, what + ": the page's filter"); eq(s.on, f ? [[true, "true", f.kind, f.question]] : [], what + ": what the grid shows as pressed");
    eq(s.cards, await stepOrder(p.page, f), what + ": the cards are not the polls it keeps, the furthest first");
    const said = f ? [f.kind ? {swapped: "Looks swapped", one_digit: "One digit off"}[f.kind] : null, f.question != null ? "Q" + (f.question + 1) : null].filter(Boolean).join(" · ") : "";
    if (f) ok(chip && chip.close && chip.words.includes("Showing: " + said), what + `: the bar does not say “Showing: ${said}”: ` + JSON.stringify(chip)); else eq(chip, null, what + ": the bar still says something is shown");
    eq(s.y, y, what + ": the window moved. Nothing scrolls by itself");
  };
  // a number: that kind on that question; the same number again: every mark
  await p.press(cell); await shows({kind: "swapped", question: 2}, "a press on a number");
  eq((await p.page.evaluate(() => S.marks.length)), 7, "the filter took marks away from the page's own list");
  await p.slips(); eq(await p.fits(), true);
  await p.press(cell); await shows(null, "a second press on the same number");
  // a kind's name: that kind on every question. A question's name: every kind on that question. Each takes the other's place.
  await p.press('#sec-summary .sum-grid button.sum-row[data-kind="one_digit"]'); await shows({kind: "one_digit", question: null}, "a press on a kind's name");
  await p.press('#sec-summary .sum-grid button.sum-col[data-q="2"]'); await shows({kind: null, question: 2}, "a press on a question's name");
  await p.press(cell); await shows({kind: "swapped", question: 2}, "a press on a number while a question is shown");
  await p.press('#sec-summary .sum-grid button.sum-col[data-q="2"]'); await p.press('#sec-summary .sum-grid button.sum-col[data-q="2"]'); await shows(null, "a question's name pressed twice");
  // the numbers in the grid are every mark, whatever is shown
  await p.page.evaluate(() => Page.setFilter({kind: "swapped", question: null})); gridHolds(await gridOf(p.page), "under a filter"); await p.page.evaluate(() => Page.setFilter(null));
  // by keyboard too
  ok(await p.page.evaluate((sel) => { const e = document.querySelector(sel); e.focus(); return document.activeElement === e && e.tabIndex >= 0; }, cell), "the grid cannot be reached by keyboard");
  await p.page.keyboard.press("Enter"); await shows({kind: "swapped", question: 2}, "Enter on a number");
  ok(await p.page.evaluate(() => { const a = document.activeElement; return !!a && a.matches(".sum-grid button.sum-cell.on"); }), "the keyboard is no longer on the number that was pressed");
  await p.page.keyboard.press("Enter"); await shows(null, "Enter on the same number again");
  await p.done();
  // more than 10 questions with marks: 10 columns at most, and one column for the rest, which is counted and cannot be pressed
  const w = await opened(b, wideVote("wide_marks.csv", 14, 12)); await w.all();
  g = await gridOf(w.page); gridHolds(g, "14 questions, marks on 12");
  ok(new Set(await w.page.evaluate(() => S.R.marked.map((r) => r.j))).size > 10, "the made-up vote should have marks on more than 10 questions");
  const rest = g.cols.find((c) => c.rest), restQ = g.perQ.filter((n, j) => n > 0 && !g.cols.some((c) => c.q === j)).length;
  ok(rest && rest.name === `${restQ} other question${restQ === 1 ? "" : "s"}` && !rest.press, "the column for the questions that have no column of their own: " + JSON.stringify(rest));
  eq([g.cols.filter((c) => !c.rest && !c.all).length, g.rows.filter((r) => r.restPress).length], [10, 0], "14 questions: the questions with a column, and numbers in the shared column that can be pressed");
  eq(g.rows.reduce((s, r) => s + (r.rest || 0), 0), g.perQ.reduce((s, n, j) => s + (g.cols.some((c) => c.q === j) ? 0 : n), 0), "the shared column does not hold the marks of the questions without a column");
  eq(await w.fits(), true); await w.slips();
  await w.done();
  // a vote between names: the columns are pairs of names
  const k = await opened(b, corpus("kind_rounds.csv")); await k.all();
  g = await gridOf(k.page); ok(g, "a vote between names: no grid of marks"); eq([g.check, g.cells.filter((c) => c.says !== c.is), g.rows.filter((r) => r.says !== r.is)], [[], [], []], "a vote between names: the grid against the marks");
  eq(g.h, "Marked counts, by pair of names"); eq(await k.fits(), true); await k.slips();
  await k.done();
});

/* “Totals as read” as the page shows it, beside the file's own sums. where: the section it stands in ("file" where the file has
   marks; "summary", in the grid's place, where it has none); n: how many times it is on the page. */
const totalsOf = (page) => page.evaluate(() => {
  const T = S.T, Q = T.Q, box = document.querySelector("#sec-file .sum-tot") || document.querySelector("#sec-summary .sum-tot"), sums = [], rect = (e) => e.getBoundingClientRect(), num = (x) => Number(x.textContent.replace(/\D/g, "")), bg = (e) => getComputedStyle(e).backgroundColor;
  // a sample of colour beside a name: its background colour, or, where it is painted as a picture, the one colour of that picture (two colours in it, or none, is said as it is)
  const sample = (e) => { const st = getComputedStyle(e), flat = st.backgroundColor, img = st.backgroundImage; if (!img || img === "none") return flat; const stops = img.match(/rgba?\([^)]*\)/g) || []; return /^linear-gradient\(/.test(img) && stops.length === 2 && stops[0] === stops[1] && /^rgba\(0, 0, 0, 0\)$|^transparent$/.test(flat) && e.getBoundingClientRect().width >= 6 && e.getBoundingClientRect().height >= 6 ? stops[0] : "not one colour: " + flat + " " + img; };
  if (!box) return null;
  for (let j = 0; j < Q; j++) { let a = 0, b2 = 0; for (let u = 0; u < T.U; u++) { const x = T.o1[u * Q + j], y = T.o2[u * Q + j]; if (Number.isFinite(x) && Number.isFinite(y)) { a += x; b2 += y; } } sums.push([a, b2]); }
  const rows = [...box.querySelectorAll(".card-row[data-q]")].map((row) => { const bar = row.querySelector(".card-bar"), f = bar.querySelector(".card-f"), s2 = bar.querySelector(".card-s"), B = rect(bar), F = rect(f), R = rect(s2);
    return {q: row.dataset.q, label: (row.querySelector(".card-l") || {}).textContent || "", a: num(row.querySelector(".card-a")), b: num(row.querySelector(".card-b")), sides: Math.abs(F.left - B.left) <= 1.5 && Math.abs(R.right - B.right) <= 1.5 && F.right <= R.left + 1.5 && F.left < R.left, share: F.width / B.width, colours: [bg(f), bg(s2)], order: rect(row.querySelector(".card-a")).right <= B.left + 1 && rect(row.querySelector(".card-b")).left >= B.right - 1, wide: B.width}; });
  const ends = [...box.querySelectorAll(".card-endsrow")].map((e) => { const a = e.querySelector(".card-e1"), b2 = e.querySelector(".card-e2"); return {first: a.textContent.trim(), second: b2.textContent.trim(), sides: rect(a).left < rect(b2).left, colours: [sample(a.querySelector(".card-f")), sample(b2.querySelector(".card-s"))]}; });
  const cardF = document.querySelector("#cards .card .card-row:not(.card-pale) .card-bar .card-f"), cardS = document.querySelector("#cards .card .card-row:not(.card-pale) .card-bar .card-s");
  return {where: box.closest("section.sec").dataset.sec, n: document.querySelectorAll(".sum-tot").length, h: box.querySelector("h3").textContent, rows, ends, sums, questions: T.questions.map(String), shorts: T.questions.map((_, j) => qshort(j)), names: [optName(0, 0), optName(0, 1)], cards: cardF && cardS ? [bg(cardF), bg(cardS)] : null, words: box.innerText, note: (box.querySelector("p.note") || {}).textContent || ""};
});
function totalsHold(t, what) {
  ok(t, what + ": “Totals as read” is not on the page"); eq(t.n, 1, what + ": “Totals as read” is on the page more than once"); eq(t.h, "Totals as read. Do they match yours?", what);
  const n = Math.min(t.sums.length, 12);
  eq(t.rows.map((r) => r.q), t.questions.slice(0, n), what + ": a bar for each question, in the file's order, 12 at most"); eq(t.rows.map((r) => r.label), t.shorts.slice(0, n), what + ": the names beside the bars");
  eq(t.rows.map((r) => [r.a, r.b]), t.sums.slice(0, n), what + ": the two numbers beside each bar are not the file's totals, first answer first");
  eq(t.rows.filter((r) => !r.sides || !r.order).map((r) => r.q), [], what + ": a bar that is not the first answer's part on the left and the second's on the right, between its two numbers");
  eq(t.rows.filter((r) => Math.abs(r.share - r.a / (r.a + r.b)) > 0.02).map((r) => [r.q, r.share.toFixed(3), (r.a / (r.a + r.b)).toFixed(3)]), [], what + ": a bar whose first part is not as wide as the first answer's share");
  eq([...new Set(t.rows.map((r) => r.colours.join(" then ")))], [t.cards.join(" then ")], what + ": the bars are not in the cards' two colours"); ok(t.cards[0] !== t.cards[1], what + ": the two answers are the same colour");
  eq([...new Set(t.rows.map((r) => Math.round(r.wide)))].length, 1, what + ": the bars are not all the same length, so they cannot be compared");
  // above the bars, once: the file's own names for the two answers, the first at the left, each beside its colour
  eq(t.ends.map((e) => [e.first, e.second, e.sides]), [[t.names[0], t.names[1], true]], what + ": the two answers' names above the bars"); eq(t.ends[0].colours, t.cards, what + ": the colours beside the two names");
  eq(t.note, t.sums.length > 12 ? `and ${t.sums.length - 12} more question${t.sums.length - 12 === 1 ? "" : "s"}, under “How it was read”` : "", what + ": the line for the questions past 12");
  ok(!/\b(flip\w*|turned|opposite)\b/i.test(t.words), what + ": the totals speak of flipping or turning a question round");
}
check("the file, totals as read: one bar for each question in the cards' two colours, the first answer on the left, as wide as its share, between its two totals; 12 at most; names with their votes for a vote between names; and in the summary, in the grid's place, where nothing is marked", async (b) => {
  const p = await practice(b); await p.all();
  const t = await totalsOf(p.page); totalsHold(t, "the practice file"); eq([t.rows.length, t.where], [6, "file"], "the practice file: the bars, and the section the totals stand in");
  eq(await p.page.evaluate(() => document.querySelectorAll("#sec-file .sum-tot button, #sec-file .sum-tot a, #sec-file .sum-tot [tabindex]").length), 0, "the totals are a picture to read: nothing in them to press");
  eq(await p.fits(), true); await p.slips();
  await p.done();
  // dark, and a narrow window: the same rule
  for (const o of [{scheme: "dark"}, {width: 1024}]) { const q = await practice(b, o); await q.all(); totalsHold(await totalsOf(q.page), JSON.stringify(o)); eq(await q.fits(), true, JSON.stringify(o)); await q.done(); }
  // 14 questions: the first 12 have a bar, and one line says where the other 2 are
  const w = await opened(b, wideVote("wide_totals.csv", 14, 3)); await w.all();
  const tw = await totalsOf(w.page); totalsHold(tw, "14 questions"); eq([tw.rows.length, tw.where], [12, "file"]); eq(await w.fits(), true); await w.slips();
  await w.done();
  // nothing marked: there is no grid of marks, and the totals stand in its place in the summary
  const none = await opened(b, flatVote("flat_totals.csv")); await none.all();
  const tn = await totalsOf(none.page); totalsHold(tn, "nothing marked");
  eq([tn.where, await none.count("#sec-summary .sum-grid"), await none.count("#sec-file .sum-tot"), await none.page.evaluate(() => !!document.querySelector("#sec-summary .sum-right .sum-tot"))], ["summary", 0, 0, true], "nothing marked: where the totals stand, the grid of marks, totals in “The file”, and whether they are in the summary's right-hand column");
  eq(await none.fits(), true); await none.slips();
  await none.done();
  // a vote between names: each contest's names with their votes, the most votes first, the bars against the largest
  const k = await opened(b, corpus("kind_rounds.csv")); await k.all();
  const names = await k.page.evaluate(() => { const rd = S.reading, box = document.querySelector("#sec-file .sum-tot"); return {h: box.querySelector("h3").textContent, two: box.querySelectorAll(".card-row").length,
    lists: [...box.querySelectorAll(".sum-names")].map((l) => { const C = rd.contests.findIndex((c) => c.label === l.dataset.contest), tot = rd.facts.totals[C], rows = [...l.querySelectorAll(".sum-name")].map((x) => ({name: x.textContent, votes: Number(x.nextElementSibling.nextElementSibling.textContent.replace(/\D/g, "")), wide: x.nextElementSibling.firstElementChild.getBoundingClientRect().width / x.nextElementSibling.getBoundingClientRect().width}));
      return {found: C >= 0, rows, wrong: rows.filter((r) => tot[rd.contests[C].options.indexOf(r.name)] !== r.votes).map((r) => r.name), top: Math.max(...tot), left: rd.contests[C].options.length - rows.length, note: l.nextElementSibling && l.nextElementSibling.matches("p.note") ? l.nextElementSibling.textContent : ""}; })}; });
  eq([names.h, names.two], ["Totals as read. Do they match yours?", 0], "a vote between names"); ok(names.lists.length >= 1 && names.lists.length <= 3, "a vote between names: the contests listed: " + names.lists.length);
  for (const l of names.lists) {
    ok(l.found && l.rows.length >= 2, "a contest's names"); eq(l.wrong, [], "a name whose votes are not the file's total for it");
    eq(l.rows.map((r) => r.votes), l.rows.map((r) => r.votes).sort((x, y) => y - x), "the names are not the most votes first"); eq(l.rows[0].votes, l.top, "the first name is not the one with the most votes");
    eq(l.rows.filter((r) => Math.abs(r.wide - r.votes / l.top) > 0.02).map((r) => r.name), [], "a name's bar is not its votes against the most votes");
    if (l.left > 0) has(l.note, `and ${l.left} more name`, "the names left out are not counted");
  }
  eq(await k.fits(), true); await k.slips();
  await k.done();
});

/* “Checked” as the page shows it, in “The file”: the heading, the parts of the bar, and the key under it (what a part is, then its number). */
const checkedOf = (page) => page.evaluate(() => {
  const box = document.querySelector("#sec-file .sum-chk"), n = S.verdict.numbers, num = (x) => Number(x.textContent.replace(/\D/g, ""));
  if (!box) return null;
  const part = (e) => (e.className.match(/\bsum-(seen|unseen|small|not)\b/) || [])[1];
  return {count: document.querySelectorAll(".sum-chk").length, h: box.querySelector("h3").textContent, key: [...box.querySelectorAll(".sum-key li")].map((li) => { const b = li.querySelector("b"), w = li.querySelector("span"); return {part: li.dataset.part, says: num(b), words: w.textContent, number: b.textContent, whole: li.textContent, swatch: part(li.querySelector("i")), sees: b.getClientRects().length > 0 && w.getClientRects().length > 0}; }),
    bar: [...box.querySelectorAll(".sum-bar i")].map((i) => ({part: part(i), w: i.getBoundingClientRect().width, left: i.getBoundingClientRect().left, paint: getComputedStyle(i).backgroundColor + " " + getComputedStyle(i).backgroundImage})),
    n: {seen: n.seen, unseen: n.unseen, small: n.small, not: n.notChecked}, general: !!S.T.K, lim: S.verdict.limits.find((x) => x.key === "near_even") || null, checked: S.R.counts.length, far: S.R.counts.filter((r) => r.far).length, marks: S.marks.length, headline: document.getElementById("head-counts").textContent,
    fmt: Object.fromEntries([n.seen, n.unseen, n.small, n.notChecked, S.R.counts.length, n.seen + n.unseen + n.small + n.notChecked].map((x) => [x, fmt(x)]))};
});
function checkedHolds(c, what) {
  ok(c, what + ": “Checked” is not in “The file”"); eq(c.count, 1, what + ": “Checked” is on the page more than once");
  const order = ["seen", "unseen", "small", "not"], there = order.filter((k) => c.n[k] > 0), all = there.reduce((s, k) => s + c.n[k], 0);
  // the check's own numbers hang together: where a swap would stand out and where it could hide are the counts checked, which is the headline's number
  eq(c.n.seen + c.n.unseen, c.checked, what + ": the check's two numbers do not add up to the counts it checked"); has(c.headline, `out of ${c.fmt[c.checked]} checked`, what + ": the headline's number");
  if (c.n.unseen > 0) eq([c.lim && c.lim.seen, c.lim && c.lim.n, c.lim && c.lim.of], [c.n.seen, c.n.unseen, c.checked], what + ": the numbers against the check's own note on where a swap could hide");
  // the key: every part that has a count, in the part's own colour: what it is, then its number, as the brief writes it
  // ("could hide 14,208 (numbers too close, or poll too small)"); only the part where a swap could hide says why, after its number
  eq(c.key.map((k) => [k.part, k.says]), there.map((k) => [k, c.n[k]]), what + ": the parts under the bar and their numbers"); eq(c.key.filter((k) => !k.sees || k.swatch !== k.part).map((k) => k.part), [], what + ": a part that cannot be seen, or wears another part's colour");
  const words = {seen: "a swap would stand out", unseen: "a swap could hide", small: "not checked: too few ballots", not: c.general ? "not checked: too few other counts at the poll" : "not checked: too few other questions at the poll"}, why = {unseen: " (numbers too close, or poll too small)"};
  for (const k of c.key) { eq([k.words, k.whole, k.number], [words[k.part] + " " + c.fmt[c.n[k.part]] + (why[k.part] || ""), words[k.part] + " " + c.fmt[c.n[k.part]] + (why[k.part] || ""), c.fmt[c.n[k.part]]], what + ": the words for “" + k.part + "”: what it is, then its number"); }
  eq(c.h, all > c.checked ? `Checked · ${c.fmt[c.checked]} of ${c.fmt[all]} counts` : `Checked · ${c.fmt[c.checked]} counts`, what + ": the heading");
  // the bar: one part for each count that is at least a hundredth of the whole, left to right in the same order, each as long
  // as its count; a thinner one is written under the bar and not drawn
  const drawn = there.filter((k) => c.n[k] / all >= 0.01);
  eq(c.bar.map((s) => s.part), drawn, what + ": the parts of the bar"); ok(c.bar.every((s, i) => !i || c.bar[i - 1].left < s.left), what + ": the parts of the bar are not side by side in order");
  const wide = c.bar.reduce((s, x) => s + x.w, 0), sum = drawn.reduce((s, k) => s + c.n[k], 0);
  eq(c.bar.filter((s) => Math.abs(s.w / wide - c.n[s.part] / sum) > 0.03).map((s) => [s.part, (s.w / wide).toFixed(3), (c.n[s.part] / sum).toFixed(3)]), [], what + ": a part of the bar that is not as long as its count"); ok(c.bar.every((s) => s.w >= 2.5), what + ": a part of the bar too thin to see");
  eq(new Set(c.bar.map((s) => s.paint)).size, c.bar.length, what + ": two parts of the bar are painted alike");
}
check("the file, what was checked: one bar in counts, each part with its number, and the numbers are the check's own; a part too thin to draw is written", async (b) => {
  const p = await practice(b); await p.all();
  let c = await checkedOf(p.page); checkedHolds(c, "the practice file");
  eq([c.key.map((k) => k.part), c.checked], [["seen", "unseen"], 3600], "the practice file: every count is checked, and a swap would stand out at some and could hide at others");
  eq(await p.page.evaluate(() => document.querySelectorAll("#sec-file .sum-chk button, #sec-file .sum-chk a").length), 0, "nothing to press in it");
  eq(await p.fits(), true); await p.slips();
  // the marking line moved: fewer counts are far, and the numbers follow the check
  await p.page.evaluate(() => setFar(8)); await p.page.waitForFunction(() => FAR === 8 && document.getElementById("busy").hidden && S.R.facts.far === 8, null, {timeout: 120000}); await p.all();
  checkedHolds(await checkedOf(p.page), "the marking line at 8");
  await p.done();
  // three polls with too few ballots (18 counts in 3,600, half a hundredth): written under the bar, not drawn
  const tiny = (n) => practiceWith(`small_${n}.csv`, (cl) => (Number(cl[0].slice(1)) > 600 - n ? [cl[0], cl[1], cl[2], "3", "2"] : cl));
  let q = await opened(b, tiny(3)); await q.all();
  c = await checkedOf(q.page); checkedHolds(c, "3 small polls"); eq([c.n.small, c.key.some((k) => k.part === "small"), c.bar.some((s) => s.part === "small")], [18, true, false], "3 small polls: counted, written, not drawn");
  has(c.h, "of 3,600 counts"); await q.slips(); await q.done();
  // sixty of them (a tenth): drawn, after the checked parts
  q = await opened(b, tiny(60)); await q.all();
  c = await checkedOf(q.page); checkedHolds(c, "60 small polls"); eq([c.n.small, c.bar.map((s) => s.part).pop()], [360, "small"], "60 small polls: counted, and drawn last"); eq(await q.fits(), true); await q.slips();
  await q.done();
  // a vote between names has the same bar, on its own numbers
  const k = await opened(b, corpus("kind_rounds.csv")); await k.all();
  checkedHolds(await checkedOf(k.page), "a vote between names"); await k.done();
});

/* A made-up vote where one question is nearly even over the whole file, and some of the polls that lean to its first answer have
   its two numbers the wrong way round (one poll in ten, of the first 10 × swaps): were they swapped back, the first answer would be ahead. */
function closeVote(name, swaps) {
  let seed = 97531; const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const base = [0.27, 0.73, 0.504, 0.31, 0.69, 0.26], lines = ["poll,name,question,yes,no"];
  for (let i = 1; i <= 300; i++) {
    const n = 400 + Math.floor(rnd() * 300), lean = (rnd() - 0.5) * 0.5;
    base.forEach((s, q) => { const sh = Math.min(0.95, Math.max(0.05, s + (q % 2 ? -lean : lean) * (q === 2 ? 1 : 0.5) + (rnd() - 0.5) * 0.03)); let yes = Math.round(n * sh), no = n - yes; if (q === 2 && i % 10 === 0 && i <= 10 * swaps && sh > 0.5) [yes, no] = [no, yes]; lines.push(`C${String(i).padStart(3, "0")},Close poll ${i},${q + 1},${yes},${no}`); });
  }
  return make(name, toSpec(lines.join("\n") + "\n"));
}
check("the summary, would it change who wins: the last line of the headline's box, “No” where no result would change; “Yes”, the question, and an arrow from where it is to where it would be, where one would; and “votes, not seats” for a vote between names", async (b) => {
  const line = () => { const e = document.querySelector("#headline .sum-winline"); return {words: e ? e.textContent : "", last: !!e && e === document.getElementById("headline").lastElementChild, lines: document.querySelectorAll("#sec-summary .sum-winline").length, summary: document.getElementById("sec-summary").innerText}; };
  /* The arrows under the headline's box, beside the check's own numbers: one for a question whose total would cross 50%, or go
     more than a quarter of the way there, if its counts that look swapped were swapped; three at most, the largest move first. */
  const moves = () => { const p1 = (x) => (100 * x).toFixed(1) + "%", head = document.getElementById("headline"), box = document.querySelector("#sec-summary .sum-win");
    const qs = S.effect.questions.filter((q) => q.swapped && q.first + q.second > 0).map((q) => { const all = q.first + q.second, from = q.first / all, to = (q.first + q.net / 2) / all; return {q: String(S.T.questions[q.j]), name: qshort(q.j), flips: q.flips, from, to, move: Math.abs(to - from)}; }).sort((x, y) => y.move - x.move);
    return {want: qs.filter((x) => x.flips || x.move > 0.25 * Math.abs(x.from - 0.5)).slice(0, 3).map((x) => [x.q, x.name, p1(x.from) + " → " + p1(x.to), x.to < x.from]), flips: qs.filter((x) => x.flips).map((x) => x.name), crosses: qs.filter((x) => (x.from - 0.5) * (x.to - 0.5) < 0).map((x) => x.name),
      got: [...document.querySelectorAll("#sec-summary .sum-move")].map((m) => [m.dataset.q, m.querySelector(".sum-move-q").textContent, m.querySelector(".sum-move-n").textContent, m.querySelector(".sum-arrow").classList.contains("sum-back")]),
      under: !!box && !!box.closest(".sum-left") && !head.contains(box) && !!(head.compareDocumentPosition(box) & 4) && box.getBoundingClientRect().top >= head.getBoundingClientRect().bottom - 1}; };
  const p = await practice(b); await p.all();
  let l = await p.page.evaluate(line), m = await p.page.evaluate(moves);
  ok(l.words, "no line about who wins in the headline's box");
  has(l.words, "Would it change who wins?"); eq([l.last, l.lines], [true, 1], "the line is not the last in the headline's box, or is said more than once");
  eq(m.flips, [], "the practice file's planted mistakes would not change a result");
  ok(/\bNo\b/.test(l.words), "the line does not say “No”: " + l.words);
  ok(l.words.length < 200, "the line is long: " + l.words.length + " characters");
  // the line gives the answer and no numbers; a move is drawn as an arrow under the box, and only where it is a large one
  ok(!/→|\d%/.test(l.words) && !/Largest move/i.test(l.summary), "the line, or the summary, still spells out a move in words: " + l.words);
  eq([m.got, m.want], [[], []], "the practice file: arrows drawn, and the arrows the check's own numbers ask for");
  await p.slips(); await p.done();
  // a question that is nearly even, with swaps enough to put the other answer ahead: “Yes”, the question, and its arrow
  const c = await opened(b, closeVote("close_vote.csv", 30)); await c.all();
  l = await c.page.evaluate(line); m = await c.page.evaluate(moves);
  eq([m.flips, m.crosses], [["Q3"], ["Q3"]], "the made-up close vote: the questions whose result would change, by the check and by its own numbers");
  eq([l.words, l.last, l.lines], ["Would it change who wins? Yes: Q3.", true, 1], "a result that would change: the line, whether it is the last in the headline's box, and how often it is said");
  ok(m.want.length >= 1 && m.want[0][1] === "Q3", "the made-up close vote should have an arrow to draw for question 3: " + JSON.stringify(m.want));
  eq(m.got, m.want, "the arrows: the question, its name, where its first answer is in the file → where it would be, and whether the arrow points back"); ok(m.under, "the arrows are not under the headline's box, in the summary's left-hand column");
  eq(await c.fits(), true); await c.slips(); await c.done();
  const k = await opened(b, corpus("kind_rounds.csv")); await k.all();
  const kw = await k.page.evaluate(line);
  ok(await k.page.evaluate(() => !!(S.effect && S.effect.swapped)), "the made-up vote between names should have counts that look swapped"); has(kw.words, "votes, not seats", "a vote between names"); eq([kw.last, kw.lines], [true, 1], "a vote between names: the line is not the last in the headline's box, or is said more than once");
  await k.slips(); await k.done();
});

// ---------- “The file”: the totals as read, what was checked, and the file's own problems (app/report.js: SECTIONS.file)
/* What the summary and “The file” each hold, in the order they stand; the bar's links; and the sections on the page, in order. */
const fileParts = (page) => page.evaluate(() => {
  const name = (x) => (x.id === "headline" ? "headline" : x.id === "sound" ? "problems" : x.classList.contains("sum-marks") ? "grid" : x.classList.contains("sum-tot") ? "totals" : x.classList.contains("sum-chk") ? "checked" : x.classList.contains("sum-win") ? "arrows" : x.className);
  const of = (id) => { const h = document.getElementById(id); return !h || h.hidden ? null : [...h.querySelectorAll("#headline, .sum-marks, .sum-tot, .sum-chk, .sum-sound, .sum-win")].map(name); };
  return {nav: [...document.querySelectorAll("#nav button")].map((x) => x.textContent), secs: [...document.querySelectorAll("section.sec")].filter((x) => !x.hidden).map((x) => x.dataset.sec), summary: of("sec-summary"), file: of("sec-file"), h2: (document.querySelector("#sec-file h2") || {}).textContent || null,
    weak: !!document.getElementById("head-weak")};
});
check("“The file”: a section after the polls, with a link in the bar, that holds the totals as read, what was checked and the file's own problems; the summary keeps the headline and the grid of marks", async (b) => {
  // the practice file. The link in the bar, pressed from the top of the page before the section has been drawn: it is drawn, and brought up under the bar
  let p = await practice(b);
  let s = await fileParts(p.page);
  eq([s.nav.slice(-2), s.secs.slice(s.secs.indexOf("polls")), s.weak], [["More checks", "The file"], ["polls", "more", "file", "how"], false], "the practice file: the last two links in the bar (More checks, The file), the sections from the polls on, and a line under the headline about a rough guide");
  ok(await p.press("#nav button[data-sec='file']", "The file"), "the bar's link to “The file” cannot be pressed"); await p.page.waitForSelector("#sec-file .sum-tot"); await p.calm(); await p.slips();
  const at = await p.page.evaluate(() => { const bar = document.getElementById("top").getBoundingClientRect().bottom, h = document.getElementById("sec-file").getBoundingClientRect(), t = document.querySelector("#sec-file .sum-tot").getBoundingClientRect(); return {top: Math.round(h.top - bar), whole: h.top >= bar - 2 && h.bottom <= window.innerHeight + 2, left: Math.round(document.documentElement.scrollHeight - window.scrollY - window.innerHeight), seen: t.top < window.innerHeight - 40 && t.bottom > bar}; });
  // under the bar; or, the section being short and near the foot of the page, all of it in the window with the page as far down as it goes (what follows it is drawn as it comes into sight, and may add a line or two to the page after that)
  ok(((at.top >= -2 && at.top <= 90) || (at.whole && at.left <= 40)) && at.seen, "the bar's link did not bring “The file” up: " + JSON.stringify(at));
  s = await fileParts(p.page);
  eq([s.h2, s.summary, s.file], ["The file", ["headline", "grid"], ["totals", "checked"]], "the practice file: the section's heading, what the summary holds, and what “The file” holds");
  eq(await p.fits(), true);
  await p.done();
  // a file with a problem of its own: the three parts, in that order
  p = await opened(b, practiceWith("gap_file.csv", (c) => (c[0] === "P050" && c[2] === "4" ? null : c))); await p.all();
  s = await fileParts(p.page); eq([s.summary, s.file], [["headline", "grid"], ["totals", "checked", "problems"]], "a file with a problem of its own: what the summary holds, and what “The file” holds");
  await p.go("file"); eq(await p.fits(), true);
  await p.done();
  // checked, with nothing marked: the totals stand in the summary, where the grid would be, and “The file” holds what was checked
  p = await opened(b, flatVote("flat_file.csv")); await p.all();
  s = await fileParts(p.page); eq([s.nav.includes("The file"), s.summary, s.file], [true, ["headline", "totals"], ["checked"]], "nothing marked: the link in the bar, what the summary holds, and what “The file” holds");
  checkedHolds(await checkedOf(p.page), "nothing marked");
  await p.done();
  // not checked, and nothing wrong with the file: no such section, and no link to it
  p = await opened(b, corpus("one_question.csv")); await p.all();
  s = await fileParts(p.page); eq([s.nav.includes("The file"), s.secs.includes("file"), s.summary, s.file], [false, false, ["headline", "totals"], null], "not checked, a clean file: the link in the bar, the section, what the summary holds, and what “The file” holds");
  await p.done();
  // not checked, with a problem of its own: the section holds the problem alone
  // (one question, as the file above, with a stated total of valid votes that one poll's answers do not add up to)
  const stated = fs.readFileSync(corpus("one_question.csv"), "utf8").trim().split(/\r?\n/), sv = stated.slice(1).map((l) => l.split(","));
  p = await opened(b, make("not_valid.csv", ["poll,contest,answer,votes,valid", ...sv.map((c, i) => [...c, Number(c[3]) + Number(sv[i ^ 1][3]) + (c[0] === "P007" ? 1 : 0)].join(","))].join("\n") + "\n")); await p.all();
  s = await fileParts(p.page); eq([s.nav.slice(-1), s.summary, s.file], [["The file"], ["headline", "totals"], ["problems"]], "not checked, with a problem of its own: the last link in the bar, what the summary holds, and what “The file” holds");
  await p.go("file"); has(await p.text("#sound h3"), "Problems in the file itself"); eq(await p.fits(), true);
  await p.done();
});

// ---------- Print report (app/print.js)
// The report is a copy made for paper: it is built into #print, the page is told to print that and nothing else (body.print-only),
// and it is taken away when the printing is over. The page on screen is never changed. window.print is replaced in these checks
// (see open): it sends the two events a real print sends and, between them, takes the look that window.__snap gives.
/* A made-up vote with a great many planted swaps: one poll in three has its two numbers the wrong way round on one question. */
function manyVote(name, polls) {
  let seed = 4321; const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const base = [0.24, 0.33, 0.68, 0.77, 0.29, 0.72], lines = ["poll,name,question,yes,no"];
  for (let i = 1; i <= polls; i++) {
    const n = 350 + Math.floor(rnd() * 300), lean = (rnd() - 0.5) * 0.3;
    base.forEach((s, q) => { const sh = Math.min(0.95, Math.max(0.05, s + (s < 0.5 ? lean : -lean) * 0.5 + (rnd() - 0.5) * 0.03)); let yes = Math.round(n * sh), no = n - yes; if (i % 3 === 0 && q === i % 6) [yes, no] = [no, yes]; lines.push(`M${String(i).padStart(4, "0")},Made-up poll ${i},${q + 1},${yes},${no}`); });
  }
  return make(name, toSpec(lines.join("\n") + "\n"));
}
/* How light a colour is, 0 (black) to 1 (white); a colour that lets everything through counts as paper. */
const lum = (css) => { const m = (css.match(/[\d.]+/g) || []).map(Number); return m.length > 3 && m[3] === 0 ? 1 : (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / 255; };
/* Put into the page before its own code: window.__look() says what the copy in #print holds, by the copy's own computed
   colours and by what can be seen in it (what the print rules take out of it is not counted). text: everything written in the
   copy; words: what a reader sees of it, which is nothing while the copy is off to the side of the screen and everything
   where paper is emulated. */
const printLook = () => {
  window.__look = () => {
    const h = document.getElementById("print"), doc = h && h.querySelector(".print-doc"), css = (e) => (e ? getComputedStyle(e) : null), seen = (x) => x.getClientRects().length > 0;
    if (!doc) return {doc: false, only: document.body.classList.contains("print-only")};
    const cs = [...doc.querySelectorAll(".card")], st = css(doc);
    // the first pixel of every picture in the copy: paper. (A copy holds only pixels, so it is drawn onto a canvas that can be read.)
    const corner = (cv) => { try { const c = document.createElement("canvas"); c.width = c.height = 4; const g = c.getContext("2d", {willReadFrequently: true}); g.fillStyle = "#f0f"; g.fillRect(0, 0, 4, 4); g.drawImage(cv, 0, 0, 4, 4, 0, 0, 4, 4); const d = g.getImageData(1, 1, 1, 1).data; return `rgb(${d[0]}, ${d[1]}, ${d[2]})`; } catch (e) { return "unread: " + e.message; } };
    // every pixel of every picture in the copy, added up (only where a check asks: window.__sums), to tell two copies apart
    const sum = (cv) => { const c = document.createElement("canvas"); c.width = cv.width; c.height = cv.height; const g = c.getContext("2d", {willReadFrequently: true}); g.drawImage(cv, 0, 0); const d = new Uint32Array(g.getImageData(0, 0, c.width, c.height).data.buffer); let a = 0, b2 = 0; for (let i = 0; i < d.length; i++) { a = (a + d[i]) >>> 0; b2 = (b2 + a) >>> 0; } return cv.width + "x" + cv.height + ":" + a + ":" + b2; };
    const mapCv = doc.querySelector(".print-map canvas");
    return {doc: true, only: document.body.classList.contains("print-only"), parts: [...doc.children].map((c) => c.className.split(" ").pop()),
      cards: cs.length, polls: new Set(cs.map((c) => c.dataset.u)).size, us: cs.map((c) => Number(c.dataset.u)), nums: cs.map((c) => { const n = c.querySelector(".card-num"); return n ? Number(n.textContent.replace(/\D/g, "")) : null; }),
      rows: [...doc.querySelectorAll(".print-row")].map((r) => r.querySelectorAll(".card").length), rowBreak: [...new Set([...doc.querySelectorAll(".print-row, .print-row .card")].map((r) => css(r).breakInside))],
      tops: cs.slice(0, 4).map((c) => Math.round(c.getBoundingClientRect().top)), lefts: cs.slice(0, 4).map((c) => Math.round(c.getBoundingClientRect().left)),
      pics: doc.querySelectorAll(".picprint").length, press: [...doc.querySelectorAll("button, select, input, textarea, a[href], summary, [tabindex], [role=button]")].filter(seen).map((x) => x.tagName + "." + x.className + " " + x.textContent.trim().slice(0, 30)),
      map: !!mapCv, mapClass: mapCv ? mapCv.className : "", view: JSON.parse(JSON.stringify(Print_.last())),
      title: (doc.querySelector(".print-title") || {textContent: ""}).textContent, text: doc.textContent, words: doc.innerText, page: css(h).page || "", stamps: [...doc.querySelectorAll(".stamp")].map((x) => x.textContent),
      colours: {paper: st.backgroundColor, ink: st.color, card: cs.length ? [css(cs[0]).backgroundColor, css(cs[0]).color] : null, head: [css(doc.querySelector(".headline")).backgroundColor, css(doc.querySelector(".headline")).color], pics: [...doc.querySelectorAll(".picprint")].map((x) => [css(x).backgroundColor, css(x).color]),
        answers: cs.length ? [css(doc.querySelector(".card .card-row:not(.card-pale) .card-bar .card-f")).backgroundColor, css(doc.querySelector(".card .card-row:not(.card-pale) .card-bar .card-s")).backgroundColor] : null,
        totals: doc.querySelector(".sum-tot .card-bar .card-f") ? [css(doc.querySelector(".sum-tot .card-bar .card-f")).backgroundColor, css(doc.querySelector(".sum-tot .card-bar .card-s")).backgroundColor] : null,
        // the hatch that keeps the two answers apart without colour: which of these carry a striped picture over their colour
        hatch: Object.fromEntries([["cardFirst", ".card .card-row:not(.card-pale) .card-bar .card-f"], ["cardSecond", ".card .card-row:not(.card-pale) .card-bar .card-s"], ["paleSecond", ".card .card-pale .card-bar .card-s"], ["cardKeyFirst", ".card .card-ends .card-sw.card-f"], ["cardKeySecond", ".card .card-ends .card-sw.card-s"],
          ["totalFirst", ".sum-tot .card-bar .card-f"], ["totalSecond", ".sum-tot .card-bar .card-s"], ["totalKeySecond", ".sum-tot .card-ends .card-sw.card-s"]].map(([k, sel]) => [k, doc.querySelector(sel) ? /repeating-linear-gradient/.test(css(doc.querySelector(sel)).backgroundImage) : null]))},
      canvases: [...doc.querySelectorAll("canvas")].map((cv) => ({still: cv._still || "", corner: corner(cv), w: cv.width})), sums: window.__sums ? [...doc.querySelectorAll("canvas")].map(sum) : null,
      live: ["top", "readstrip", "main", "foot"].filter((id) => { const e = document.getElementById(id); return e && e.getClientRects().length > 0; }), body: css(document.body).backgroundColor,
      margins: typeof CSSMarginRule !== "undefined", norun: doc.classList.contains("print-norun"), runs: [...doc.querySelectorAll(".print-run")].filter(seen).map((x) => x.textContent),
      vars: Object.fromEntries(["--print-stamp", "--print-part", "--print-s1", "--print-s2", "--print-s3"].map((k) => [k, document.documentElement.style.getPropertyValue(k)]))};
  };
  window.__snap = () => window.__look();
};
/* The page on screen, as far as a print could change it: its colours, where it is scrolled to, the poll in focus, the filter,
/* The page on screen, as far as a print could change it: its colours, where it is scrolled to, the poll in focus, the filter,
   what is drawn (each part was given a mark of ours: a part drawn again has lost it), and the first pixel of the picture. */
const screenNow = (page) => page.evaluate(() => { const cv = document.querySelector("#pic-b canvas"), d = cv.getContext("2d").getImageData(3, 3, 1, 1).data, b = getComputedStyle(document.body);
  return {dark: DARK, paper: b.backgroundColor, ink: b.color, y: window.scrollY, pin: S.pin, filter: JSON.stringify(S.filter), view: S.view, marks: S.marks.length, cards: document.querySelectorAll("#cards .card").length, beside: document.querySelectorAll("#pic-focus .card").length,
    mine: ["#top", "#readstrip", "#headline", "#pic-b canvas", "#pic-focus", "#cards", "#foot"].map((s) => (document.querySelector(s) || {}).__mine || 0), corner: [d[0], d[1], d[2]], bar: document.getElementById("bar-focus").innerText.replace(/\s+/g, " ").trim(), only: document.body.classList.contains("print-only"), copy: document.getElementById("print").childElementCount,
    vars: ["--print-stamp", "--print-part", "--print-s1"].map((k) => document.documentElement.style.getPropertyValue(k)).join("")}; });
const sheetsSaid = (words) => { const m = words.match(/(\d[\d,]*)\s+sheets?\b/); return m ? Number(m[1].replace(/,/g, "")) : null; };

check("Print report: the report is a light copy made beside the page; a dark page stays dark, and the page is never changed: the same scroll, focus, filter and drawing, while it prints and after", async (b) => {
  const p = await opened(b, practiceCsv, {url: FULL, scheme: "dark", init: printLook});
  await p.all();
  // (with “More pictures” open, so that two pictures are on screen for a print to leave alone)
  await p.into("#more-pictures"); await p.page.click("#more-pictures summary"); await p.page.waitForSelector("#more-pictures .picpair canvas");
  await p.go("pictures");
  // the page as a person may have left it: part-way down, dark, some marks shown and not others, a poll in focus that is not the first
  await p.page.evaluate(() => { Page.setFilter({kind: "swapped", question: null}); const L = sumList(); Page.setFocus(L[2].u, L[2].j); });
  await p.calm();
  await p.page.evaluate(() => { for (const s of ["#top", "#readstrip", "#headline", "#pic-b canvas", "#pic-focus", "#cards", "#foot"]) document.querySelector(s).__mine = 1; });
  // the first pixel of every picture on screen (not the copy's): a picture drawn again in paper's colours would show here
  await p.page.evaluate(() => { window.__pixels = () => [...document.querySelectorAll("#sec-pictures canvas")].filter((cv) => !cv.closest("#print")).map((cv) => { try { const d = cv.getContext("2d").getImageData(3, 3, 1, 1).data; return cv.id + " " + d[0] + "," + d[1] + "," + d[2] + "," + d[3]; } catch (e) { return cv.id + " unread"; } }); });
  const was = await screenNow(p.page), pixels = await p.page.evaluate(() => window.__pixels());
  ok(pixels.length >= 2 && pixels.every((x) => !/unread/.test(x)), "the pictures on screen cannot be read: " + JSON.stringify(pixels));
  ok(was.y > 100 && was.dark && lum(was.paper) < 0.2 && lum(was.ink) > 0.7 && was.pin >= 0 && was.cards === 5 && Math.max(...was.corner) < 80, "the page before printing is not dark, part-way down, with a filter on and a poll in focus: " + JSON.stringify(was));
  // while it prints, the screen is looked at in the same moment as the copy
  await p.page.evaluate(() => { const look = window.__look; window.__snap = () => { const cv = document.querySelector("#pic-b canvas"), d = cv.getContext("2d").getImageData(3, 3, 1, 1).data, bd = getComputedStyle(document.body); return {copy: look(), screen: {pixels: window.__pixels(), paper: bd.backgroundColor, ink: bd.color, y: window.scrollY, pin: S.pin, filter: JSON.stringify(S.filter), corner: [d[0], d[1], d[2]], cards: document.querySelectorAll("#cards .card").length, mine: ["#top", "#readstrip", "#headline", "#pic-b canvas", "#pic-focus", "#cards", "#foot"].map((s) => (document.querySelector(s) || {}).__mine || 0)}}; }; });
  let first = null;
  for (const how of ["the button", "the browser's own Print"]) {
    await p.page.evaluate(() => { window.__during = null; window.__sums = true; });
    const n = await p.page.evaluate(() => window.__printed);
    if (how === "the button") ok(await p.press("#btn-print"), "Print report cannot be pressed"); else await p.page.evaluate(() => window.print());
    await p.page.waitForFunction((n) => window.__printed === n + 1, n);
    const d = await p.page.evaluate(() => window.__during), c = d.copy, s = d.screen;
    ok(c && c.doc && c.only, how + ": no copy for paper while printing: " + JSON.stringify(d).slice(0, 200));
    // the copy is light, by its own colours: paper and ink, the headline, a card, the frame of each picture, and the paint of every picture and of the map
    ok(lum(c.colours.paper) > 0.95 && lum(c.colours.ink) < 0.3, how + ": the copy's paper and ink: " + [c.colours.paper, c.colours.ink]);
    for (const [name, pair] of [["a card", c.colours.card], ["the headline", c.colours.head], ...c.colours.pics.map((x) => ["a picture's frame", x])]) ok(lum(pair[0]) > 0.95 && lum(pair[1]) < 0.3, `${how}: ${name} in the copy is not dark ink on white: ${pair}`);
    ok(c.canvases.length >= 2 && c.pics === 2, how + ": the copy does not hold the two pictures, each in its frame: " + [c.canvases.length, c.pics]); eq(c.canvases.filter((x) => !/^rgb/.test(x.corner) || lum(x.corner) < 0.95).map((x) => x.corner), [], how + ": a picture in the copy that is not painted on white");
    eq(c.canvases.filter((x) => x.still !== "bitmap" && x.still !== "drawn").length, 0, how + ": a picture in the copy that is still a live drawing");
    // it holds every mark, though the page shows only some
    eq([c.cards, c.polls], [7, 7], how + ": the copy's cards, with a filter on the page");
    if (!first) first = {text: c.text, sums: c.sums}; else eq([c.text === first.text, c.sums], [true, first.sums], how + ": not the same report as the button's: its words, and its pictures pixel for pixel");
    // and the page under it is as it was: still dark paper and light ink, every picture the same pixels, in the same place,
    // nothing drawn again. (While the sheets print the page draws in paper's colours, so that anything drawn then is drawn
    // for paper: app/print.js, arm. Nothing on screen may show it, and the page's own colours are back afterwards: below.)
    eq(s, {pixels, paper: was.paper, ink: was.ink, y: was.y, pin: was.pin, filter: was.filter, corner: was.corner, cards: was.cards, mine: was.mine}, how + ": the page on screen while the report prints");
    // afterwards the copy is gone, with everything that was set for it, and the page is still as it was
    await p.page.waitForFunction(() => !document.body.classList.contains("print-only") && !document.getElementById("print").childElementCount); await p.calm();
    eq(await screenNow(p.page), was, how + ": the page after printing"); eq(await p.page.evaluate(() => window.__pixels()), pixels, how + ": the pictures on screen after printing");
  }
  eq(await p.page.evaluate(() => Print_.on()), false);
  // the report is the same whatever the page shows: with the filter gone and no poll in focus, the same words and the same
  // pictures, pixel for pixel (a ring the filter left out on screen was never faint on paper, and no poll was picked out)
  await p.page.evaluate(() => { Page.setFilter(null); Page.setFocus(-1); window.__during = null; window.print(); });
  const plain = (await p.page.evaluate(() => window.__during)).copy;
  ok(first.sums.length >= 1 && first.text.length > 400, "nothing to compare two reports by");
  eq([plain.text === first.text, plain.sums], [true, first.sums], "the report with every mark shown and no poll in focus, against the report made with a filter on and a poll in focus: its words, and its pictures");
  await p.done();
});

check("Print report: what the copy holds: the read strip and the summary, the picture, the flat map, then a card for every marked poll, three across, numbered, whatever is shown; nothing to press; 500 cards at most; and the button says how many sheets", async (b) => {
  const p = await opened(b, [practiceCsv, exampleMap], {url: FULL, scheme: "dark", init: printLook});
  await p.all();
  const words = await p.text("#btn-print");
  ok(/^Print report · about \d+ sheets?$/.test(words.trim()) && sheetsSaid(words) >= 1, "the words on the button: " + words);
  await p.page.evaluate(() => Page.setFilter({kind: "one_digit", question: null}));
  // the 3D map on screen, where this computer draws one: paper still gets the flat map
  await p.go("map");
  if (await p.count("#map-kind button[data-three='1']")) { await p.page.click("#map-kind button[data-three='1']"); await mapReady(p); await p.calm(); }
  // the button, pressed as a person presses it, on the screen
  const y = await p.page.evaluate(() => window.scrollY);
  await p.press("#btn-print"); await p.page.waitForFunction(() => window.__printed === 1);
  let d = await p.page.evaluate(() => window.__during);
  ok(d.doc && d.only, "no copy for paper while printing");
  eq(d.parts, ["print-title", "print-summary", "print-pictures", "print-map", "print-polls"], "the parts of the report, in order");
  eq([d.cards, d.polls, d.press], [7, 7, []], "while printing: a card for every marked poll whatever is shown, each poll once, and nothing to press that can be seen in the copy");
  eq(d.us, await stepOrder(p.page), "the cards on the print report are not the marked polls, the furthest first"); eq(d.nums, [1, 2, 3, 4, 5, 6, 7], "the numbers on the report's cards");
  eq(d.rows, [3, 3, 1], "the cards in rows of three");
  // the read strip, and the summary by the summary's own code
  has(d.title, "example_results.csv", "the file's name at the head of the report"); has(d.title, "Read 600 polls", "the read strip on the print report");
  for (const part of ["7 polls to check", "7 counts marked, out of 3,600 checked", "A mark means: check this against paper.", "Would it change who wins?", "Marked counts, by question", "Totals as read", "Checked · 3,600 counts"]) has(d.text, part, "the summary on the print report");
  // the pictures hold what the check holds, and the map is the flat one, with a ring for each marked poll that is on it
  eq(d.pics, 2, "the pictures on the print report"); eq(d.view.pictures.map((x) => [x.name, x.bad]), [["expected", []], ["pile", []]], "the report's pictures against the check");
  const onMap = await p.page.evaluate(() => S.marks.filter((m, i, a) => a.findIndex((x) => x.u === m.u) === i && S.geo.shapesT[m.u]).length);
  eq([d.map, d.mapClass, d.view.map.mode, d.view.map.rings, d.view.map.offMap], [true, "print-mapcv", "check", onMap, 7 - onMap], "the map on the print report: there, flat, showing the check, a ring for each marked poll on the map, and the marked polls that are not on it");
  eq(d.view.map.numbered + d.view.map.badges > 0, true, "no ring on the printed map carries its poll's number");
  wordsHold(d.text, "in the print report");
  // under the title on the first sheet: when the file was read, its fingerprint and the version
  const src = await p.page.evaluate(() => ({when: S.src.readAt, print: S.src.fingerprint, version: VERSION}));
  ok(/^[0-9a-f]{64}$/.test(src.print) && /\d{4}-\d\d-\d\d \d\d:\d\d/.test(src.when), "the page holds no fingerprint or no time for the file: " + JSON.stringify(src));
  eq(d.stamps.length, 1); for (const part of ["read " + src.when, "fingerprint " + src.print.slice(0, 12), "SNIFFTEST " + src.version]) has(d.stamps[0], part, "the stamp under the title");
  await p.page.waitForFunction(() => !document.body.classList.contains("print-only") && DARK === true);
  eq([await p.view(), (await marksOf(p)).length, await p.page.evaluate(() => window.scrollY), await p.page.evaluate(() => !!document.querySelector("#pic-b canvas") && document.querySelectorAll("#cards .card").length === 1 && S.filter.kind === "one_digit")], ["page", 7, y, true], "the page after printing: where it was, as it was");
  // on paper: the browser's own Print (Ctrl+P) makes the same copy, and the print rules lay it out. (The bar is not on paper,
  // so the button cannot be pressed there: the print is asked for the way the browser's menu asks.)
  await p.page.emulateMedia({media: "print", colorScheme: "dark"});
  await p.page.evaluate(() => { window.__during = null; window.print(); });
  d = await p.page.evaluate(() => window.__during);
  eq([d.only, d.cards, d.live, d.press], [true, 7, [], []], "printing from the browser's own menu: the copy, its cards, parts of the live page still showing on paper, and things to press");
  // what a reader sees on paper: the words the page uses, and none of the screen's hints and links
  ok(d.words.length > 400, "the report's words cannot be seen on paper"); wordsHold(d.words, "on the print report");
  for (const part of ["example_results.csv", "Read 600 polls", "7 polls to check", "Polls to check"]) has(d.words, part, "on paper");
  for (const screen of ["How it was read", "Click a number", "Show 60 more"]) ok(!d.words.includes(screen), `the screen's “${screen}” is on paper`);
  eq([d.tops[0] === d.tops[1] && d.tops[1] === d.tops[2], d.tops[3] > d.tops[0], d.lefts[0] < d.lefts[1] && d.lefts[1] < d.lefts[2], d.lefts[3] === d.lefts[0]], [true, true, true, true], "the cards are not three across on paper, read along each row: tops " + d.tops + ", lefts " + d.lefts);
  eq(d.rowBreak, ["avoid"], "a row of cards, or a card, may be split between two sheets");
  // light on paper, whatever the screen wears: white paper, dark ink, and the two answers in one pair of colours on the cards and in the totals
  ok(lum(d.body) > 0.95 && lum(d.colours.paper) > 0.95 && lum(d.colours.ink) < 0.3, "paper is not white under the print report, or its ink is not dark: " + [d.body, d.colours.paper, d.colours.ink]);
  eq(d.colours.totals, d.colours.answers, "on paper the totals and the cards do not wear the same two colours"); ok(d.colours.answers[0] !== d.colours.answers[1], "on paper the two answers are the same colour: " + d.colours.answers);      // (told apart without colour: the defect written down under "Print report: without colour")
  eq(d.canvases.filter((x) => !/^rgb/.test(x.corner) || lum(x.corner) < 0.95).map((x) => x.corner), [], "a picture on paper that is not painted on white");
  await p.page.emulateMedia({media: "screen", colorScheme: "dark"});
  await p.page.waitForFunction(() => !document.body.classList.contains("print-only") && DARK === true);
  await p.done();
  // the small page, with no map: no map on the report
  const small = await practice(b, {init: printLook});
  await small.press("#btn-print"); await small.page.waitForFunction(() => window.__printed === 1);
  d = await small.page.evaluate(() => window.__during); eq([d.cards, d.map, d.parts], [7, false, ["print-title", "print-summary", "print-pictures", "print-polls"]], "the small page's print report");
  has(d.stamps[0] || "", "Practice file (made-up vote)");
  await small.done();
  // nothing marked: no cards, and one line that says so
  const none = await opened(b, flatVote("flat_print.csv"), {init: printLook});
  await none.press("#btn-print"); await none.page.waitForFunction(() => window.__printed === 1);
  d = await none.page.evaluate(() => window.__during); eq(d.cards, 0); has(d.text, "0 polls to check"); has(d.text, "Nothing is marked, so there are no polls to show here."); eq(d.press, []);
  await none.done();
  // more than 500 marked polls: the 500 furthest as cards, and one line that says how many more are in the CSV
  const many = await opened(b, manyVote("many_marks.csv", 1800), {init: printLook});
  const all = await stepOrder(many.page);
  ok(all.length > 520, "the made-up file should have more than 500 marked polls: " + all.length);
  await many.page.waitForFunction(() => /sheets?\b/.test(document.getElementById("btn-print").textContent), null, {timeout: 120000});
  const manySheets = sheetsSaid(await many.text("#btn-print"));
  ok(manySheets > 10 * sheetsSaid(words), `the button says ${manySheets} sheets for ${all.length} marked polls and ${sheetsSaid(words)} for 7`);
  await many.press("#btn-print"); await many.page.waitForFunction(() => window.__printed === 1, null, {timeout: 120000});
  d = await many.page.evaluate(() => window.__during);
  eq([d.cards, d.polls], [500, 500], `cards on the print report for ${all.length} marked polls`);
  eq(d.us, all.slice(0, 500), "the cards are not the 500 furthest polls, the furthest first");
  has(d.text, `The 500 furthest are on these sheets. The other ${all.length - 500} are in the CSV.`, "the line that says how many more are in the CSV");
  wordsHold(d.text, "in the print report");
  eq(cells(fs.readFileSync(await many.save(() => many.press("#btn-csv")), "utf8").slice(1)).length - 1, await many.page.evaluate(() => S.marks.length), "the CSV holds every mark, past 500 too");
  await many.done();
});

check("Print report: without colour, the two answers can still be told apart on paper: the second answer's bars carry a hatch there, on the cards, in the totals and in their keys, and nothing on screen does", async (b) => {
    const p = await practice(b, {init: printLook});
    await p.all();
    await p.page.emulateMedia({media: "print"});
    await p.page.evaluate(() => { window.__during = null; window.print(); });
    const d = await p.page.evaluate(() => window.__during);
    await p.page.emulateMedia({media: "screen"});
    ok(d && d.doc && d.colours.answers && d.colours.totals, "no copy for paper, or no bars in it: " + JSON.stringify(d && d.colours));
    eq(d.colours.totals, d.colours.answers, "on paper the totals and the cards do not wear the same two colours");
    // (the two colours are about as dark as each other, 45 and 46 in a hundred as light as white, so colour alone would print as one grey)
    eq(d.colours.hatch, {cardFirst: false, cardSecond: true, paleSecond: true, cardKeyFirst: false, cardKeySecond: true, totalFirst: false, totalSecond: true, totalKeySecond: true}, "on paper: which bars and key samples carry the hatch");
    await p.all();
    const screen = await p.page.evaluate(() => [...document.querySelectorAll("#main .card-s, #main .card-f, #main .sw.second")].filter((e) => !e.closest("#print") && /repeating-linear-gradient/.test(getComputedStyle(e).backgroundImage)).length);
    await p.done();
    eq(screen, 0, "on screen no bar is hatched: there the two colours do the work");
  });

defect("Print report: every sheet carries the stamp: the file, when it was read, its fingerprint and the version; the marking line where it was moved; and “part results”",
  "In Firefox or Safari (WebKit), open examples/example_results.csv and press “Print report” (or Ctrl+P). Sheet 1 has the file's name, when it was read, its fingerprint and the version under the title. From sheet 2 on no sheet carries them: these browsers cannot write in the margins of a sheet (CSSMarginRule is missing), and the page's stand-in (`margins` in app/print.js, .print-norun in app/style.css) writes only the file's name and “SNIFFTEST” beside the heading of each part (Pictures, Map, Polls to check). The sheets of cards after the first carry nothing, and neither the marking line nor “part results” is on any sheet but the first. In Chromium and Edge the whole stamp, “Sheet 2 of 9” and “part results” are in the margins of every sheet (on sheet 1 the stamp is under the title, and the margin does not say it twice). The brief (.scratch/REDESIGN.md, “Print report and CSV”): “Every sheet carries the stamp (file, time, fingerprint, version, the marking line if moved, ‘part results’).”",
  async (b) => {
    /* The rule that writes in the margins of every sheet of the report, read from the page's own style sheet: what it puts where. */
    const marginRule = (page) => page.evaluate(() => { const out = {every: {}, first: {}, other: []}; const walk = (rules) => { for (const r of rules) { if (typeof CSSPageRule !== "undefined" && r instanceof CSSPageRule && /report/.test(r.selectorText)) { const to = r.selectorText.trim() === "report" ? out.every : r.selectorText.trim() === "report:first" ? out.first : (out.other.push(r.selectorText), {}); for (const m of r.cssRules || []) to[m.name] = m.style.content; } else if (r.cssRules && r.media && window.matchMedia(r.media.mediaText).matches) walk(r.cssRules); } }; for (const sh of document.styleSheets) walk(sh.cssRules); return out; });
    const printed = async (p) => { await p.page.emulateMedia({media: "print"}); await p.page.evaluate(() => { window.__during = null; window.print(); }); const d = await p.page.evaluate(() => window.__during), rule = await marginRule(p.page); await p.page.emulateMedia({media: "screen"}); return {...d, rule}; };
    const unq = (s) => s.trim().replace(/^"|"$/g, "").replace(/\\(.)/g, "$1");
    /* -> what is wrong with the margins of the sheets, or "no margins" where this browser has none to write in. */
    const everySheet = (d, parts, what) => {
      for (const part of parts.first) has(d.title, part, what + ": under the title on the first sheet");
      if (!d.margins) {
        // the defect, exactly as written down: no margins, so the file's name alone beside each part's heading
        ok(d.norun && d.runs.length >= 1 && d.runs.every((r) => r.includes(parts.name)), what + ": this browser cannot write in the margins, and the parts of the report do not carry the file's name either: " + JSON.stringify(d.runs));
        return "no margins";
      }
      const stamp = unq(d.vars["--print-stamp"]);
      for (const part of parts.every) has(stamp, part, what + ": the stamp for the margin of every sheet");
      ok(!/[\n\r]/.test(stamp) && stamp.length <= 175, what + ": the stamp does not fit on one line of the margin: " + stamp.length + " characters");
      eq(unq(d.vars["--print-part"]), parts.part || "", what + ": “part results” for the margin of every sheet");
      eq([unq(d.vars["--print-s1"]), unq(d.vars["--print-s2"])], ["Sheet ", " of "], what + ": the words round the sheet's number");
      // and the page's print rules put them there: the report's sheets take these margins, the stamp at the top left, the sheet's number at the top right, “part results” at the foot
      eq(d.page, "report", what + ": the copy is not laid out on the report's sheets"); eq(d.runs, [], what + ": the file's name is written twice, in the margin and beside the headings");
      const every = d.rule.every, one = d.rule.first;
      ok(/var\(--print-stamp/.test(every["top-left"] || "") && /counter\(page\)/.test(every["top-right"] || "") && /counter\(pages\)/.test(every["top-right"] || "") && /var\(--print-part/.test(every["bottom-left"] || ""), what + ": the margins of the report's sheets do not carry the stamp, the sheet's number and “part results”: " + JSON.stringify(d.rule));
      // the first sheet may leave the stamp out of its margin, and nothing else, and only because the same words stand under the title there: every part of them
      eq([d.rule.other, Object.keys(one).filter((k) => k !== "top-left")], [[], []], what + ": the first sheet's margins leave out more than the stamp, or another rule changes the report's margins");
      if ("top-left" in one) { eq(unq(one["top-left"]), "", what + ": the first sheet's margin holds other words than the stamp"); for (const part of parts.every) has(d.title, part, what + ": the first sheet's margin leaves the stamp out, and the words under the title do not say it instead"); }
      return "";
    };
    const found = [];
    // a plain file
    let p = await opened(b, practiceCsv, {url: FULL, init: printLook}); await p.all();
    let src = await p.page.evaluate(() => ({name: S.src.name, when: S.src.readAt, print: S.src.fingerprint.slice(0, 12), version: VERSION}));
    const base = [src.name, "read " + src.when, "fingerprint " + src.print, "SNIFFTEST " + src.version];
    found.push(everySheet(await printed(p), {name: src.name, first: base, every: base}, "a plain file"));
    // the marking line moved: the stamp says so
    await p.page.evaluate(() => setFar(4.5)); await p.page.waitForFunction(() => FAR === 4.5 && document.getElementById("busy").hidden && S.R.facts.far === 4.5, null, {timeout: 120000});
    const far = "marking line 4.5, not the usual 6";
    found.push(everySheet(await printed(p), {name: src.name, first: [...base, far], every: [...base, far]}, "the marking line at 4.5"));
    await p.done();
    // a very long file name: when it was read, the fingerprint and the version are never the part that is cut
    const long = "results_" + "of_a_very_long_name_".repeat(9) + "final.csv";
    p = await opened(b, make(long, fs.readFileSync(practiceCsv)), {init: printLook}); await p.all();
    src = await p.page.evaluate(() => ({name: S.src.name, when: S.src.readAt, print: S.src.fingerprint.slice(0, 12), version: VERSION}));
    found.push(everySheet(await printed(p), {name: src.name, first: [src.name], every: ["results_of_a_very", "final.csv", "read " + src.when, "fingerprint " + src.print, "SNIFFTEST " + src.version]}, "a very long file name"));
    await p.done();
    // part results
    p = await opened(b, corpus("partial.csv"), {init: printLook}); await p.all();
    const part = "PART RESULTS: 240 of 600 polls have no numbers yet";
    const d = await printed(p); has(d.words, part, "part results: on the first sheet");
    found.push(everySheet(d, {name: "partial.csv", first: ["partial.csv"], every: ["partial.csv"], part}, "part results"));
    await p.done();
    if (found.every((x) => x === "no margins")) known("this browser cannot write in the margins of a sheet: the stamp is under the title on the first sheet only, and the later sheets carry at most the file's name beside a heading");
    eq(found, ["", "", "", ""], "sheets with and without the stamp in their margins, file by file");
  }, ["firefox", "webkit"]);

// ---------- run
function installed(name) {
  const cache = process.env.PLAYWRIGHT_BROWSERS_PATH || path.join(os.homedir(), process.platform === "darwin" ? "Library/Caches/ms-playwright" : process.platform === "win32" ? "AppData/Local/ms-playwright" : ".cache/ms-playwright");
  const want = {chromium: /^chromium_headless_shell-/, firefox: /^firefox-/, webkit: /^webkit-/}[name], file = {chromium: /^(chrome-headless-shell|headless_shell)(\.exe)?$/, firefox: /^firefox(\.exe)?$/, webkit: /^(pw_run\.sh|Playwright\.exe)$/}[name];
  if (!want || !fs.existsSync(cache)) return null;
  const find = (dir, depth) => { for (const e of fs.readdirSync(dir, {withFileTypes: true})) { const f = path.join(dir, e.name); if (e.isFile() && file.test(e.name)) return f; if (e.isDirectory() && depth < 5) { const got = find(f, depth + 1); if (got) return got; } } return null; };
  for (const d of fs.readdirSync(cache).filter((d) => want.test(d)).sort().reverse()) { const got = find(path.join(cache, d), 0); if (got) return got; }
  return null;
}
const count = (name, how) => results.filter((r) => r[0] === name && r[2] === how).length;
for (const [name, engine] of Object.entries(ENGINES)) {
  if (wanted.length && !wanted.includes(name)) continue;
  let browser;
  try { browser = await engine.launch(); }
  catch (e) {
    // a copy of the browser from another version of the test tool will do
    const exe = installed(name);
    try { if (!exe) throw e; browser = await engine.launch({executablePath: exe}); }
    catch (e2) { console.log(`# ${name}: not installed, skipped (${String(e.message).split("\n")[0]})`); continue; }
  }
  for (const c of CHECKS) {
    const [title, fn] = c;
    if (only && !title.includes(only)) continue;
    const t0 = Date.now(), ms = () => `(${Date.now() - t0} ms)`, first = (e) => String(e.message).split("\n").slice(0, 6).join("\n        ");
    try {
      await fn(browser); results.push([name, title, "ok"]);
      console.log(`ok      ${name}  ${title}  ${ms()}${c.steps && (!c.where || c.where.includes(name)) ? "\n        # this was written down as a defect in the page, and it is gone: the note in tests/browser.mjs can be removed" : ""}`);
    } catch (e) {
      if (c.steps && e instanceof Known && (!c.where || c.where.includes(name))) { results.push([name, title, "known"]); console.log(`known   ${name}  ${title}\n        # a defect in the page, not in this check: ${c.steps}\n        # what the check saw: ${first(e)}`); }
      else { results.push([name, title, "fail"]); console.log(`NOT OK  ${name}  ${title}\n        ${first(e)}`); }
    }
    for (const ctx of contexts.splice(0)) await ctx.close().catch(() => {});
  }
  await browser.close();
  console.log(`# ${name}: ${count(name, "ok")} passed, ${count(name, "fail")} failed, ${count(name, "known")} known defects in the page`);
}
fs.rmSync(tmp, {recursive: true, force: true});
const failed = results.filter((r) => r[2] === "fail").length;
console.log(`\n${results.filter((r) => r[2] === "ok").length} passed, ${failed} failed, in ${new Set(results.map((r) => r[0])).size} browser(s)`);
process.exit(failed || !results.length ? 1 : 0);
