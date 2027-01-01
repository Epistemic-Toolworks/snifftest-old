"use strict";
/* The page's frame: opening files, running the check, the whole-screen states (start, reading, join, page) and the one page
   with its sections. The check itself is engine.js; the reader is read.js; every word shown is in words.js.

   How the page redraws:
     show(view)           builds a whole screen: "start", "reading", "join" or "page". Nothing inside the page calls it.
     SECTIONS[name]       {draw(host), focus(u), reserve()}: one part of the page; the other files add theirs.
     redraw([names])      draws those sections again where they stand. The window does not move.
     Page.drawAll()       draws every section that has not come near the window yet (for print and for tests).
     setPin(u)            the one poll in focus for the whole page (S.pin); each drawn section's focus(u) repaints its overlay.
     again()              shows a message (S.err, S.note) without building anything again. */
const {t, tn, W} = Words;
const isGeneral = (kind) => Kinds.GENERAL.includes(kind);       // two rounds, several contests, party lists, two votes: checked by kinds.js
const VERSION = "/*__VERSION__*/", BUILT = "/*__BUILT__*/", BUILD = "/*__BUILD__*/", FLAVOUR = "/*__FLAVOUR__*/";
let FAR = Checks.FAR;                                             // the marking line: 6 unless the person moves it on the Chart screen
const fmt = (n) => Number(n).toLocaleString("en-CA");
const pct = (v) => Math.round(v * 100) + "%";
/* Does the poll's name already say its number ("Poll 0019" for 0019)? Then the number is shown once, not twice. */
const namedBy = (name, id) => !name || name === id || (String(name).endsWith(id) && /[\s#.:\-]$/.test(String(name).slice(0, -String(id).length)));
const $ = (id) => document.getElementById(id);
// Build an element: el("p", {class: "x"}, "text", child, ...). Text is never read as HTML.
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) { if (v == null || v === false) continue; if (k === "style") e.style.cssText = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "value") e.value = v; else if (k === "checked") e.checked = !!v; else e.setAttribute(k, v === true ? "" : v); }
  return add(e, ...kids);
}
// Put children into an element. Nothing, null and false are skipped (the browser's own append would print "null").
function add(host, ...kids) {
  for (const k of kids.flat(3)) if (k != null && k !== false) host.append(k.nodeType ? k : document.createTextNode(String(k)));
  return host;
}
const data = (id) => JSON.parse($(id).textContent);
const S = {cap: null, kinds: data("data-kinds"), reference: data("data-reference"),
  src: null, book: null, layout: null, reading: null, T: null, R: null, verdict: null, sound: null, tails: null, effect: null, planted: null, marks: [], geo: null,
  view: "start", err: null, note: null, practice: false,
  byPoll: [], maxz: null, nmark: null, worst: null,
  pin: -1, filter: null, chartQ: -1, cx: 0, cy: -1, mapQ: 0, mode: "check", show: "marked", search: "", sort: "far", shown: 60};
const VIEWS = {};      // name -> function(host) that builds a whole screen: start, reading, join, page
const SECTIONS = {};   // name -> {draw(host), focus(u), reserve()}: the parts of the one page; the other files add theirs

// ---------- small things used everywhere
const isNumQ = (q) => /^\d+$/.test(q);
const qname = (j) => (isNumQ(S.T.questions[j]) ? t("q_long", {q: S.T.questions[j]}) : S.T.questions[j]);
const qshort = (j) => (isNumQ(S.T.questions[j]) ? t("q_short", {q: S.T.questions[j]}) : S.T.questions[j]);
const qnameOf = (q) => (isNumQ(q) ? t("q_long", {q}) : q);
const generic = (w) => /^(first|second)$/i.test(w || "");
const optName = (j, side) => { const n = S.T.optionNames[j] ? S.T.optionNames[j][side] : S.T.labels[side]; return generic(n) ? (side ? W.second_generic : W.first_generic) : n; };
const FIRST = () => (generic(S.T.labels[0]) || !S.reading.labels ? W.first_generic : S.T.labels[0]), SECOND = () => (generic(S.T.labels[1]) || !S.reading.labels ? W.second_generic : S.T.labels[1]);
const now = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`; };
/* The stamp: which file, when, its fingerprint, the version, the marking line if it was moved, and "part results" while polls
   are still to come. Every printed sheet, every saved picture and the foot of the page carry the same words. */
const waitingPolls = () => (S.reading && S.reading.notReported ? S.reading.notReported.filter((x) => x.why === "blank").length : 0);
const partWords = () => (waitingPolls() ? t("part_results", {n: fmt(waitingPolls()), of: fmt(S.reading.units.length)}) : "");
const farWords = () => (FAR !== Checks.FAR ? t("stamp_far", {far: FAR, usual: Checks.FAR}) : "");
const stampBase = () => (!S.src ? "" : [S.practice ? t("stamp_practice", {version: VERSION}) : t("stamp", {file: S.src.name, when: S.src.readAt, print: S.src.fingerprint.slice(0, 12), version: VERSION}), farWords()].filter(Boolean).join(" · "));
const stampText = () => [stampBase(), partWords()].filter(Boolean).join(" · ");
const stamp = () => el("p", {class: "stamp"}, stampBase(), partWords() ? el("b", {}, " · " + partWords()) : null);
function busy(text) { $("busy").hidden = !text; if (text) $("busy-text").textContent = text; }
/* Hand the user a file to save. The page writes nothing by itself. */
function saveFile(name, content, type) {
  const blob = new Blob([content], {type: type || "text/csv"}), url = URL.createObjectURL(blob), a = el("a", {href: url, download: name});
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}
/* A cell that Excel would run as a formula is written as text instead. Where Excel splits lines on semicolons or tabs and
   not commas, what follows one inside a cell would start a cell of its own, so that is made safe too. */
const csvSafe = (v) => { const s = String(v == null ? "" : v).replace(/([;\t])(?=[=+\-@])/g, "$1'"); return /^[=+\-@\t\r]/.test(s) && !/^-?\d+(\.\d+)?$/.test(s) ? "'" + s : s; };
/* What goes between the cells of a file the page saves: what the dropped file used, else a semicolon where this computer
   writes decimals with a comma (Excel there splits on semicolons), else a comma. */
const decimalMark = () => ((1.5).toLocaleString().includes(",") ? "," : ".");
const csvSep = () => (S.src && (S.src.sep === "," || S.src.sep === ";") ? S.src.sep : decimalMark() === "," ? ";" : ",");
const csvCell = (v, sep) => { const s = csvSafe(v); return /[",;\t\r\n]/.test(s) || s.includes(sep) ? '"' + s.replace(/"/g, '""') + '"' : s; };
/* UTF-8 with a mark in front so that Excel reads the letters right, and the line ends Windows expects. */
const toCSV = (cols, rows, sep) => { sep = sep || csvSep(); return "﻿" + [cols, ...rows].map((r) => r.map((c) => csvCell(c, sep)).join(sep)).join("\r\n") + "\r\n"; };
const baseName = () => (S.src ? S.src.name.replace(/\.[^.]+$/, "").replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_") : "results");   // nothing in a saved file's name that could be read as a folder
function tipAt(ev, ...lines) {
  const tip = $("tip");
  if (!lines.length) { tip.hidden = true; return; }
  tip.replaceChildren(...lines.filter(Boolean).flatMap((l, i) => (i ? [el("br"), l] : [el("b", {}, l)])));
  tip.hidden = false;
  const wide = tip.offsetWidth || 260, high = tip.offsetHeight || 60;                                  // kept inside the window: beside the pointer, and above it when there is no room below
  tip.style.left = Math.max(4, Math.min(ev.clientX + 14, window.innerWidth - wide - 8)) + "px";
  tip.style.top = (ev.clientY + 16 + high > window.innerHeight - 4 ? Math.max(4, ev.clientY - high - 10) : ev.clientY + 16) + "px";
}

// ---------- taking files in
const SHP_PART = /\.(shp|shx|dbf|prj|cpg|sbn|sbx|qpj|qix|fix|shp\.xml)$/i;       // the files a shapefile is made of, when they are chosen together instead of zipped
async function takeFiles(fileList) {
  // a file too large to read is turned away by its size, before any of it is read into memory
  const list = [...fileList], big = list.find((f) => f.size > Xlsx.MAX_UNPACKED);
  if (big || list.reduce((n, f) => n + (f.size || 0), 0) > Xlsx.MAX_UNPACKED) { S.err = t(big ? "err_too_big" : "err_too_big_together", {file: (big || list[0]).name}); return again(); }
  const got = [];
  for (const f of list) { const bytes = new Uint8Array(await f.arrayBuffer()); got.push({name: f.name, bytes, kind: bytes.length ? Xlsx.kind(bytes, f.name) : "empty"}); }
  if (!got.length) return;
  // a zip holding the zipped map, as a download page often gives it: the map inside is taken (one level down, maps only)
  for (let k = 0; k < got.length; k++) {
    if (got[k].kind !== "zip_in_zip") continue;
    let inner = [];
    try { inner = [...Xlsx.unzip(got[k].bytes).values()].filter((e) => /\.(zip|geojson|json)$/i.test(e.name) && !/(^|\/)(__MACOSX\/|\.)/.test(e.name)).map((e) => { const bytes = e.read(); return {name: got[k].name + " › " + e.name.replace(/^.*\//, ""), bytes, kind: Xlsx.kind(bytes, e.name)}; }); } catch (e) { inner = []; }
    const map = inner.filter((g) => ["shapefile", "geojson", "zip_geojson"].includes(g.kind));
    if (map.length) got.splice(k, 1, ...map), k += map.length - 1;
  }
  // the loose parts of a shapefile are one map file, never results; without the .shp among them there is no map to read
  const loose = got.filter((g) => SHP_PART.test(g.name) && !/^(xlsx|shapefile|zip.*|bad_zip)$/.test(g.kind) && g.kind !== "empty"), shp = loose.find((g) => /\.shp$/i.test(g.name));
  const looseMap = shp ? {name: shp.name, kind: "shapefile_parts", bytes: new Uint8Array(0), parts: loose.map((g) => ({name: g.name, bytes: g.bytes}))} : null;
  const rest = got.filter((g) => !loose.includes(g));
  // a review file or a layout file from an older version of this page: one sentence, and the rest of the drop goes on
  // results are one CSV laid out as docs/INPUT.md says; any other results file is turned away (a bridge makes the CSV)
  for (const g of rest) if (["xlsx", "xls", "dbf", "json"].includes(g.kind) || (g.kind === "text" && !/\.csv$/i.test(g.name))) g.kind = "not_spec";
  const results = rest.filter((g) => g.kind === "text"), maps = [...rest.filter((g) => ["shapefile", "geojson", "zip_geojson"].includes(g.kind)), ...(looseMap ? [looseMap] : [])],
    old = rest.filter((g) => g.kind === "review" || g.kind === "layout"),
    bad = [...rest.filter((g) => ![...results, ...maps, ...old].includes(g)), ...(looseMap ? [] : loose.map((g) => Object.assign(g, {kind: "shp_alone"})))];
  S.err = bad.length ? t("err_" + bad[0].kind, {file: bad[0].name}) : null;
  S.note = old.length ? t("note_old_file", {n: old.length, file: old.map((g) => "“" + g.name + "”").join(", ")}) : null;
  const huge = got.find((g) => g.bytes.length > Xlsx.MAX_UNPACKED);
  if (huge) { S.err = t("err_too_big", {file: huge.name}); return again(); }
  if (results.length > 1) { S.err = t("err_one_file", {n: fmt(results.length)}); return again(); }
  if (results.length) return openResults(results, {map: maps[0]});
  if (!S.reading) { if (!S.err && maps.length) S.err = t(typeof Map2d === "undefined" ? "err_map_core" : "err_map_only"); return again(); }
  if (maps.length) return takeMap(maps[0]);
  again();
}
/* A map file. The small version of the page has no map; the full one adds geo.js (reading) and map2d.js (the screens). */
function takeMap(file, withResults) {
  if (typeof Map2d === "undefined") { S.err = t("err_map_core"); return again(); }
  if (!S.T) { S.pendingMap = file; S.note = t("note_map_wait", {file: file.name}); return again(); }
  Map2d.take(file, withResults);
}
/* What the page cannot go on without: the kind of vote, where the file does not say it and the page cannot tell. */
const STOP_DOUBTS = ["no_contests"];
const mustAsk = (rd) => [...STOP_DOUBTS.filter((d) => rd.doubts.includes(d)), ...(Checks.ballotKind(rd) === "unknown" ? ["kind_unknown"] : [])];      // the first is the one the reading screen says
/* A refusal, in one sentence: the rule the file breaks, its columns and its first rows (docs/INPUT.md). */
function refusal(e, file) {
  if (!(e instanceof Read.Problem)) return e.code ? t("err_" + e.code, {file}) : t("err_generic", {file, message: e.message});
  const i = e.info || {}, list = (xs) => xs.map((x) => "“" + x + "”").join(", ");
  return t("err_" + e.message, {file, cols: list(i.cols || []), col: i.col || "", rows: (i.rows || []).map(fmt).join(", ") + (i.n > (i.rows || []).length ? " …" : ""), n: fmt(i.n || 0),
    poll: i.poll || "", first: fmt(i.first || 0), value: i.value || "", values: list(i.values || []), sep: i.sep === "tab" ? W.sep_tab : i.sep || "", want: fmt(i.want || 0), got: fmt(i.got || 0), enc: i.enc || "", row: fmt(i.row || 0)});
}
function openResults(files, extra) {
  extra = extra || {};
  busy(W.busy_reading);
  setTimeout(() => {
    const f = files[0];
    try {
      const reading = Read.read(f.bytes, f.name);
      // a map file stays with a newer copy of the same results, and goes when the polls are other polls
      if (S.reading && overlap(S.reading, reading) < 0.5) S.geo = null;
      S.src = {files, name: f.name, sep: ",", fingerprint: Checks.sha256(f.bytes), readAt: now(), rows: reading.facts.pollRows + 1};
      stopAway(); FAR = Checks.FAR;
      Object.assign(S, {reading, practice: !!extra.practice, T: null, R: null, verdict: null, marks: [], planted: null, pin: -1, readAt: null});
      if (extra.map) S.pendingMap = extra.map;
      busy(null);
      // no confirmation: the page stops only where it cannot go on without being told something
      if (mustAsk(reading).length) return show("reading");
      runCheck();
    } catch (e) {
      busy(null);
      S.err = refusal(e, f.name);
      again();
    }
  }, 30);
}
function overlap(A, B) { const b = new Set(B.units.map((x) => x.id)); let n = 0; for (const x of A.units) if (b.has(x.id)) n++; return n / Math.max(1, Math.min(A.units.length, B.units.length)); }
/* The kind of vote, said by a person on the reading screen where the file does not say it. */
// races with several names in a contest are checked as party lists; two-name races stay "races", which the page has not been tested on
function setKind(k) { const many = S.reading.contests.some((C) => C.options.length > 2); S.reading.layout.kind = k === "races" && many ? "lists" : k || null; S.reading.layout.declared = k || null; show("reading"); }
// ---------- running the check
/* How many ballots a mark is about (the 3D map can stand its blocks that tall): for a count that looks one digit off, the
   difference the changed digit makes; otherwise how far the first number is from its expected share of the count's ballots. */
function suggestOf(r) { return {ballots: r.found === "one_digit" ? Math.abs(r.fix.to - r.fix.from) : Math.abs(r.a - Math.round(r.pred * (r.a + r.b)))}; }
function marksList() {
  if (!S.R) return [];
  const {T, R} = S;
  return R.marked.map((r) => { const x = S.reading.units[T.unitOf.get(T.units[r.u])] || {}; return {unit: T.units[r.u], name: T.names[r.u], q: T.questions[r.j], a: r.a, b: r.b, kind: r.kind, found: r.found, kindWords: W["k_" + r.kind], r, u: r.u, j: r.j, by: r.by || "",
    z: Math.abs(r.z), ballots: suggestOf(r).ballots, district: x.district || "", districtName: x.districtName || "", place: x.place || ""}; });
}
/* A large file of one of the four other kinds is checked off the main thread, so the page keeps answering while it works.
   The same worker keeps the table and the result, and runs the planted-swap test when asked. */
let AWAY_FROM = 30000;                                             // polls x pairs: below this the check takes a second or two
function stopAway() { if (S.away) { S.away.w.terminate(); URL.revokeObjectURL(S.away.url); clearInterval(S.away.tick); S.away = null; } }
function checkAway(T, done, fail) {
  stopAway();                                                      // never two at once: a worker left running would keep its seconds counter on the page for good
  const src =["src-words", "src-engine", "src-read", "src-kinds", "src-checks"].map((id) => ($(id) ? $(id).textContent : "")).join("\n") +
    "\nlet T, R; onmessage = (e) => { const d = e.data; if (d.T) { T = d.T; R = Checks.run(T, d.far); postMessage({R}); } else if (d.plant) { const parts = []; for (const s of Checks.PLANT_SEEDS) { parts.push(Checks.plantedOne(T, R, s, d.far)); postMessage({done: parts.length}); } postMessage({result: Checks.plantedSum(parts)}); } };";
  const url = URL.createObjectURL(new Blob([src], {type: "text/javascript"})), w = new Worker(url), t0 = Date.now();
  const say = () => { const s = Math.round((Date.now() - t0) / 1000); busy(t("busy_checking_away", {n: s, s: fmt(s)})); };
  const me = S.away = {w, url, tick: setInterval(say, 1000), on: null};
  say();
  w.onmessage = (e) => { if (S.away !== me) return; if (e.data.R) { clearInterval(me.tick); done(e.data.R); } else if (me.on) me.on(e.data); };
  w.onerror = () => { if (S.away !== me) return; stopAway(); S.cap.worker = false; fail(); };
  const copy = Object.assign({}, T); delete copy.guess;
  w.postMessage({T: copy, far: FAR});
}
/* Move the marking line and check the file again. The page stays where it is, and every number on it moves at once. */
function setFar(v) { v = Math.min(12, Math.max(3, Math.round(v * 2) / 2)); if (v === FAR || !S.reading) return; FAR = v; runCheck(true); }
/* keep: the page is already up (the marking line moved): its sections are drawn again where they stand, and what was chosen in them stays. */
let RUN = 0, runTimer = null;                                      // the check that is wanted now: one asked for before it (a slider moved again, a second file) is dropped
function runCheck(keep) {
  const nq = S.reading.contests.filter((c) => c.two).length, run = ++RUN;
  clearTimeout(runTimer); stopAway();
  busy(isGeneral(Checks.ballotKind(S.reading)) && S.reading.units.length > 5000 ? t("busy_checking_kind") : nq > 80 ? t("busy_checking_long", {n: fmt(nq)}) : W.busy_checking);
  runTimer = setTimeout(() => {
    if (run !== RUN) return;
    const failed = (e) => { if (run !== RUN) return; busy(null); S.err = t("err_engine", {message: e.message}); show(S.reading ? "reading" : "start"); };
    try {
      const T = Checks.prepare(S.reading);
      Words.general(!!T.K);                                        // the four other kinds of vote have their own words for some things
      let v = Checks.verdict(S.reading, T, null, S.kinds, FAR), R = null;
      const rest = () => { if (run !== RUN) return; try {
        if (R) v = Checks.verdict(S.reading, T, R, S.kinds, FAR);
        const hadMark = !!keep && S.pin >= 0 && !!S.nmark && S.nmark[S.pin] > 0;      // the marking line is moving: was the poll in focus one to check?
        // "would this change who won?" is worked out for questions only: a pair of parties is not a result
        Object.assign(S, {T, R, verdict: v, sound: Checks.soundness(S.reading), tails: R ? Checks.tails(R) : null, effect: R ? (T.K ? Checks.effectGeneral(T, R) : Checks.effect(T, R)) : null, planted: null},
          keep ? {} : {pin: -1, picAt: null, filter: null, chartQ: -1, cx: 0, cy: -1, mapQ: 0, search: "", shown: 60, show: "marked", tilesAll: false});
        index();
        if (S.geo) Map2d.rejoin(S.geo.join ? S.geo.join.spec : null, true);      // the same map, tied again to the polls as now read; who chose its fields (the page, or a person) stays as it was
        S.marks = marksList();
        if (!S.marks.length) S.show = "all";
        // the page's filter goes when the marking line has left it nothing to show; a file just opened starts with its furthest marked poll in focus
        if (S.filter && !S.marks.some((m) => picOn(m.r))) S.filter = null;
        if (!keep && S.marks.length) { S.pin = S.marks[0].u; S.picAt = {T, u: S.marks[0].u, j: S.marks[0].j}; }
        // the marking line moved: the poll in focus stays, for the count the filter keeps; one that is no longer marked gives way to the furthest that is
        if (keep && S.pin >= 0) { const L = sumList(), p = L.find((x) => x.u === S.pin) || (hadMark && !S.nmark[S.pin] ? L[0] || {u: -1} : null); if (p) { S.pin = p.u; S.picAt = p.u >= 0 ? {T, u: p.u, j: p.j} : null; } }
        S.readAt = S.reading.layout.declared || S.reading.layout.kind || "";                          // the reading the page now shows: "How it was read" checks again only if this changes
        S.mapComing = !!S.pendingMap && typeof Map2d !== "undefined";    // a map file is about to be read: the map section keeps the map's room for it (Map2d.take ends this)
        busy(null);
        if (keep && S.view === "page") {
          // the marking line moved: every number is drawn again, and the slider stays under the hand that moved it
          const at = () => { const e = $("far"); return e ? e.getBoundingClientRect().top : null; }, y0 = at(), held = document.activeElement && document.activeElement.id === "far";
          closeCard(); frame(); Page.redrawAll();
          const y1 = at();
          if (y0 != null && y1 != null && Math.abs(y1 - y0) > 0.5) window.scrollBy(0, y1 - y0);
          if (held && $("far")) $("far").focus({preventScroll: true});
        } else show("page");
        // a map file that came with the results is read once the page is up, so the headline is not kept waiting for it
        if (S.pendingMap) { const m = S.pendingMap; S.pendingMap = null; takeMap(m, true); }
      } catch (e) { failed(e); } };
      const here = () => { try { R = Checks.run(T, FAR); } catch (e) { return failed(e); } rest(); };
      if (!v.marks) return rest();
      if (T.K && S.cap.worker && T.U * T.Q >= AWAY_FROM) { try { return checkAway(T, (res) => { R = res; rest(); }, here); } catch (e) { stopAway(); S.cap.worker = false; } }
      here();
    } catch (e) { failed(e); }
  }, 30);
}
// per poll: its checked counts, how many are marked, and how far its furthest count sits
function index() {
  const {T, R} = S;
  S.byPoll = Array.from({length: T.U}, () => new Array(T.Q).fill(null));
  S.maxz = new Float64Array(T.U); S.nmark = new Int32Array(T.U); S.worst = new Int32Array(T.U).fill(-1);
  if (R) for (const r of R.counts) { S.byPoll[r.u][r.j] = r; const az = Math.abs(r.z); if (az > S.maxz[r.u]) { S.maxz[r.u] = az; S.worst[r.u] = r.j; } if (r.far) S.nmark[r.u]++; }
}
/* The planted-swap test, off the main thread where the browser allows it. */
function runPlanted(done) {
  // the test belongs to the result it was started on: if the file is checked again meanwhile (the marking line moved), it is dropped
  const seeds = Checks.PLANT_SEEDS, R0 = S.R, live = () => S.R === R0, finish = (res) => { if (!live()) return; S.planted = res; busy(null); done(); };
  const here = () => { const parts = []; const step = () => { if (!live()) return; busy(t("busy_planting", {done: parts.length, of: seeds.length})); setTimeout(() => { if (!live()) return; parts.push(Checks.plantedOne(S.T, S.R, seeds[parts.length], FAR)); parts.length < seeds.length ? step() : finish(Checks.plantedSum(parts)); }, 30); }; step(); };
  if (S.away) {                                                    // the worker that ran the check still holds the table and the result
    const me = S.away;
    busy(t("busy_planting", {done: 0, of: seeds.length}));
    me.on = (d) => { if (d.result) { me.on = null; finish(d.result); } else busy(t("busy_planting", {done: d.done, of: seeds.length})); };
    return me.w.postMessage({plant: true, far: FAR});
  }
  if (!S.cap.worker || S.T.K) return here();
  try {
    const src = ["src-engine", "src-read", "src-kinds", "src-checks"].map((id) => $(id).textContent).join("\n") +
      "\nonmessage = (e) => { const T = e.data.T, far = e.data.far, R = Sniff.run(T, {far}), parts = []; for (const s of Checks.PLANT_SEEDS) { parts.push(Checks.plantedOne(T, R, s, far)); postMessage({done: parts.length}); } postMessage({result: Checks.plantedSum(parts)}); };";
    const url = URL.createObjectURL(new Blob([src], {type: "text/javascript"})), w = new Worker(url);
    busy(t("busy_planting", {done: 0, of: seeds.length}));
    w.onmessage = (e) => { if (e.data.result || !live()) { w.terminate(); URL.revokeObjectURL(url); if (e.data.result) finish(e.data.result); } else busy(t("busy_planting", {done: e.data.done, of: seeds.length})); };
    w.onerror = () => { w.terminate(); S.cap.worker = false; if (live()) here(); };
    const T = Object.assign({}, S.T); delete T.guess;
    w.postMessage({T, far: FAR});
  } catch (e) { S.cap.worker = false; here(); }
}

// ---------- the frame: the bar, the read strip, messages, and the whole-screen states
const barHeight = () => { const top = $("top"); return top ? top.getBoundingClientRect().height : 0; };
const setBarHeight = () => document.documentElement.style.setProperty("--barh", Math.round(barHeight()) + "px");       // what scrolls to a section stops just under the bar
/* A file that could not be used, or one sentence about what just happened. They sit under the bar, which stays put, so they
   are seen wherever the page is scrolled to. Nothing else on the page is built again. */
function tell() {
  const host = $("msg"), kids = [];
  if (S.err) kids.push(el("p", {class: "err", id: "err", role: "alert"}, el("b", {}, W.err_h + ". "), S.err));
  if (S.note) kids.push(el("p", {class: "notice", id: "notice", role: "status"}, S.note));
  S.err = null; S.note = null;
  host.replaceChildren(...(kids.length ? [el("div", {class: "msgs"}, ...kids), el("button", {class: "small", id: "msg-close", onclick: () => { host.replaceChildren(); setBarHeight(); }}, W.btn_close)] : []));
  setBarHeight();
}
/* Stay on the screen that is showing, and say what there is to say. On the page nothing is drawn again. */
function again() { if (S.view === "page" && $("sec-summary")) tell(); else show(S.view); }
/* The read strip: one line under the bar, always on the first screen and always printed. */
function readStrip() {
  const rd = S.reading, gk = Checks.ballotKind(rd), two = rd.contests.filter((c) => c.two);
  const facts = [t("strip_read", {polls: tn("poll", rd.facts.polls)}), isGeneral(gk) ? tn("contest", rd.contests.length) : tn(rd.labels ? "question" : "contest", two.length || rd.contests.length),
    isGeneral(gk) ? W["kind_" + gk] : null].filter(Boolean);
  const dot = () => el("span", {class: "sep"}, " · ");
  return [el("span", {id: "strip-read"}, facts.join(" · ")), rd.doubts.length ? [dot(), el("button", {class: "link strong", id: "strip-look", onclick: () => show("reading")}, tn("strip_look", rd.doubts.length))] : null,
    el("span", {class: "onscreen"}, dot(), el("button", {class: "link", id: "btn-reading", onclick: () => show("reading")}, W.btn_reading)),
    farWords() ? [dot(), el("b", {id: "strip-far"}, farWords())] : null,
    partWords() ? [" ", el("b", {class: "provisional", id: "strip-part"}, partWords())] : null];
}
/* The bar, the read strip and the foot, for the screen that is showing. */
function frame() {
  const onPage = S.view === "page", open = !!S.src && S.view !== "start";
  const file = $("bar-file"); file.textContent = open ? " · " + S.src.name : ""; file.title = open ? S.src.name : "";
  const links = onPage ? Page.order.filter((n) => Page.has(n) && SECTIONS[n].name) : [];
  $("nav").replaceChildren(...links.map((n) => el("button", {"data-sec": n, onclick: () => Page.go(n)}, SECTIONS[n].name())));
  $("nav").hidden = !onPage; $("nav").dataset.has = links.join(",");
  $("tools").replaceChildren(...(onPage ? [el("button", {class: "primary", id: "btn-print", onclick: () => printReport()}, W.btn_print), el("button", {id: "btn-csv", disabled: !S.marks.length, title: S.marks.length ? null : W.csv_none, onclick: () => downloadCSV()}, W.btn_csv)] : []),
    ...(open ? [el("button", {id: "btn-open", onclick: () => $("file").click()}, W.btn_open)] : []));
  const strip = $("readstrip"); strip.hidden = !onPage; strip.replaceChildren(); if (onPage) add(strip, readStrip());
  document.title = open ? W.app + " · " + S.src.name : W.app;
  $("foot").replaceChildren(...(open ? [stamp()] : []), el("p", {class: "about"}, el("button", {class: "link", id: "btn-about", onclick: () => Probe.open()}, W.btn_about)));
  sumBar();
  barFit();
}
/* The bar is one line, and in a narrow window something in it has to give way. It is not the file's name (that was cut down to
   "ex…"). First the sheet count leaves the Print button: the button says "Print report" and keeps the count in its title
   (words: what Print_.label() worked out, kept on the button). If the name is still cut short, the tools go on a line of their
   own under it. Measured each time from the full bar, so a window made wider gets everything back. No words are added. */
function barFit() {
  const f = $("bar-file"), bar = f ? f.closest(".bar") : null, b = $("btn-print");
  if (!bar) return;
  const full = b ? b.dataset.full || W.btn_print : "", cap = parseFloat(getComputedStyle(f).maxWidth) || 384, cut = () => f.clientWidth + 1 < Math.min(f.scrollWidth, cap);
  const say = (words, title) => { if (!b) return; if (b.textContent !== words) b.textContent = words; if (title) b.title = title; else b.removeAttribute("title"); };
  bar.classList.remove("bar-two");
  say(full);
  if (b && full !== W.btn_print && cut()) say(W.btn_print, full);
  if (cut() && f.clientWidth < 144) { bar.classList.add("bar-two"); say(full); }
  setBarHeight();
}
/* Build a whole screen: "start", "reading", "join" or "page". Controls inside the page never call this: they call redraw(). */
function show(view) {
  const was = S.view;
  if (typeof closeCard === "function") closeCard();
  if (typeof Map3d !== "undefined") Map3d.release();
  if (S.mapBig) { S.mapBig = false; document.body.classList.remove("bigmap"); if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }
  S.view = VIEWS[view] ? view : "start";
  frame();
  const host = $("main");
  host.className = "view-" + S.view;
  host.replaceChildren();
  tell();
  VIEWS[S.view](host);
  if (S.view !== was || S.view === "page") window.scrollTo(0, 0);
}

// ---------- the one page: a few hosts made once, each drawn by its own section
const Page = {
  order: ["summary", "pictures", "map", "polls", "more", "file", "how"],
  drawn: new Set(), io: null, queue: [], timer: null,
  host: (name) => $("sec-" + name),
  /* Is there anything to show in this section for this file? (A section may say; without a word from it, yes.) */
  has: (name) => !!SECTIONS[name] && (!SECTIONS[name].has || !!SECTIONS[name].has()),
  /* Make the hosts. The summary is drawn at once, so the headline is on screen before any picture; every other section keeps
     a box of about its final height and is drawn when it comes within 400px of the window. */
  build(main) {
    Page.drawn.clear(); Page.queue = [];
    if (Page.io) Page.io.disconnect();
    Page.io = typeof IntersectionObserver === "function" ? new IntersectionObserver((list) => { for (const e of list) if (e.isIntersecting) Page.want(e.target.dataset.sec); }, {rootMargin: "400px 0px"}) : null;
    for (const name of Page.order) {
      if (!SECTIONS[name]) continue;
      const host = el("section", {class: "sec wait", id: "sec-" + name, "data-sec": name});
      add(main, host);
      if (!Page.has(name)) { host.hidden = true; host.classList.remove("wait"); Page.drawn.add(name); continue; }
      if (SECTIONS[name].reserve) host.style.minHeight = Math.round(SECTIONS[name].reserve()) + "px";
      add(host, el("p", {class: "waiting"}, W.busy_drawing));
    }
    Page.draw("summary");
    for (const name of Page.order) if (!Page.drawn.has(name) && Page.host(name)) { if (Page.io) Page.io.observe(Page.host(name)); else Page.want(name); }
  },
  /* Sections are drawn one at a time, with a breath between them, so the page answers while the pictures fill in. */
  want(name) { if (Page.drawn.has(name) || Page.queue.includes(name)) return; Page.queue.push(name); if (!Page.timer) Page.timer = setTimeout(Page.next, 0); },
  next() { Page.timer = null; const name = Page.queue.shift(); if (name && !Page.drawn.has(name) && Page.host(name)) Page.draw(name); if (Page.queue.length) Page.timer = setTimeout(Page.next, 0); },
  /* Draw one section now, where it stands. The window does not move: a section above the window that grows or shrinks
     takes the window with it, and a section that is being replaced keeps its height until its new content is in. */
  draw(name) {
    const host = Page.host(name), sec = SECTIONS[name];
    if (!host || !sec) return;
    const before = host.getBoundingClientRect(), y = window.scrollY, edge = barHeight();
    if (Page.io) Page.io.unobserve(host);
    host.classList.remove("wait");
    host.hidden = false;
    host.style.minHeight = Math.round(before.height) + "px";
    host.replaceChildren();
    const on = Page.has(name);
    if (on) { try { sec.draw(host); } catch (e) { console.error(e); host.replaceChildren(el("p", {class: "err"}, t("err_draw", {message: e.message}))); } }
    host.style.minHeight = "";
    host.hidden = !on;
    Page.drawn.add(name);
    const after = host.getBoundingClientRect(), above = before.bottom <= edge + 1 && before.height > 0;
    const to = above ? y + after.height - before.height : y;
    if (Math.abs(window.scrollY - to) > 0.5) window.scrollTo(window.scrollX, to);
  },
  /* Every section that has not come near the window yet, for print and for tests. again: those already drawn, too. */
  drawAll(again) { for (const name of Page.order) if (Page.host(name) && (again || !Page.drawn.has(name))) Page.draw(name); },
  redrawAll() { for (const name of Page.order) if (Page.host(name) && Page.drawn.has(name)) Page.draw(name); },
  /* A jump link in the bar: the section, drawn, at the top of the window. */
  go(name) {
    const host = Page.host(name);
    if (!host) return;
    // what stands above it is drawn first: a section above that grew afterwards would push away what was jumped to
    for (const n of Page.order) { if (n === name) break; if (!Page.drawn.has(n) && Page.host(n)) Page.draw(n); }
    if (!Page.drawn.has(name) || host.classList.contains("wait")) Page.draw(name);
    if (host.hidden) return;
    if (name === Page.order[0]) return window.scrollTo(window.scrollX, 0);      // the first section: the very top, so the read strip is not left under the bar
    host.scrollIntoView({block: "start"});
  },
  /* Build the page again and go to one of its sections (coming back from the matching screen). */
  open(name) { show("page"); if (name) Page.go(name); },
  /* Bring a poll into focus for the whole page (u < 0: none). j: the count it is in focus for, where one was clicked or stepped to.
     Every drawn section and the stepper follow. Nothing scrolls, unless o.scroll asks for the poll's card to be kept in sight. */
  setFocus(u, j, o) {
    u = u >= 0 ? u : -1;
    // with no count named, under a filter: the poll's count that the filter keeps
    if (u >= 0 && !(j != null && j >= 0) && S.filter) { const p = sumList().find((x) => x.u === u); if (p) j = p.j; }
    S.picAt = u >= 0 && j != null && j >= 0 ? {T: S.T, u, j} : null;
    setPin(u, true);
    if (o && o.scroll) sumSee(u);
  },
  /* The one filter for the whole page: a kind of mark, a question, or both ({kind, question}); nothing, or neither: every mark.
     The pictures, the map, the cards and the stepper follow. Print and the CSV always hold every mark.
     A filter always keeps at least one mark: where a kind and a question keep none between them, the one that was just chosen
     stays and the other goes; a kind or a question with no mark at all is not a filter. */
  setFilter(f) {
    let kind = f && f.kind ? f.kind : null, question = f && f.question != null && f.question >= 0 ? Number(f.question) : null;
    const was = S.filter, any = (k, q) => !!S.R && S.R.marked.some((r) => (!k || r.kind === k) && (q == null || r.j === q));
    if ((kind || question != null) && !any(kind, question)) {
      const keepQ = !!was && was.kind === kind;
      if (kind && question != null && any(keepQ ? null : kind, keepQ ? question : null)) { if (keepQ) kind = null; else question = null; }
      else { kind = null; question = null; }
    }
    S.filter = kind || question != null ? {kind, question} : null;
    if (S.filter) { S.show = "marked"; S.search = ""; }
    if (!was && !S.filter) return;
    if (typeof closeCard === "function") closeCard();      // the poll in focus may change with the filter: no card is left beside the pointer for the one before
    S.shown = 60;
    // the poll in focus stays where the filter keeps it, for a count the filter keeps; otherwise the first poll the filter keeps takes its place
    const L = sumList(), p = S.filter && L.length ? L.find((x) => x.u === S.pin) || L[0] : null;
    if (p) { const at = S.picAt && S.picAt.T === S.T && S.picAt.u === p.u ? S.byPoll[p.u][S.picAt.j] : null; S.pin = p.u; if (!(at && at.far && picOn(at))) S.picAt = {T: S.T, u: p.u, j: p.j}; }
    if (!S.filter) S.picAt = null;      // the filter is let go: the poll in focus is in focus for its furthest count again, as its card under "Polls to check" shows it
    redraw(["pictures", "map", "polls"]);
    sumGridPaint(); sumBar();
  },
};
/* Draw these sections again where they stand; a section that has not been drawn yet is left for when it comes near the window.
   Every control inside a section calls this with its own section's name (and any other section the change touches). */
function redraw(names) { for (const name of Page.order) if ((!names || names.includes(name)) && Page.drawn.has(name)) Page.draw(name); frameNav(); }
/* The jump links follow what there is to jump to (a map file added, a map file removed). */
function frameNav() { if (S.view === "page" && $("nav").dataset.has !== Page.order.filter((n) => Page.has(n) && SECTIONS[n].name).join(",")) frame(); }
/* The one poll in focus for the whole page. Each drawn section repaints only its overlay for it, and the stepper in the bar
   follows; nothing scrolls by itself. again: paint even where the poll is the same (the count it is in focus for has changed). */
function setPin(u, again) {
  u = u >= 0 ? u : -1;
  if (u === S.pin && !again) return;
  S.pin = u;
  if (typeof cardUp === "function" && cardUp() && Number($("pcard").dataset.u) !== u) closeCard();      // a card beside the pointer is for the poll in focus, and for no other
  for (const name of Page.order) if (SECTIONS[name] && SECTIONS[name].focus && Page.drawn.has(name) && Page.host(name) && !Page.host(name).hidden) SECTIONS[name].focus(u);
  sumBar();
}
VIEWS.page = (host) => Page.build(host);

// ---------- start
VIEWS.start = (host) => {
  add(host, el("div", {class: "drop", id: "drop"}, el("b", {}, W.drop_main), el("span", {}, FLAVOUR === "full" ? W.drop_sub : W.drop_sub_core), el("button", {class: "primary", id: "choose", onclick: () => $("file").click()}, W.drop_button)),
    el("p", {class: "try"}, el("button", {id: "practice", onclick: openPractice}, W.start_try_btn)),
    el("p", {class: "private"}, W.start_private));
};
function openPractice() {
  const text = $("data-practice").textContent.replace(/^\n/, "");
  openResults([{name: "practice_vote.csv", bytes: new TextEncoder().encode(text), kind: "text"}], {practice: true, fresh: true});
}

// ---------- the reading, in one line
function readingLines(rd) {
  const f = rd.facts, two = rd.contests.filter((c) => c.two), gk = Checks.ballotKind(rd), other = isGeneral(gk) ? [] : rd.contests.filter((c) => !c.two);
  const vars = {polls: tn("poll", f.polls), questions: isGeneral(gk) ? tn("contest", rd.contests.length) : tn(rd.labels ? "question" : "contest", two.length || rd.contests.length), file: S.src.name, rows: fmt(f.pollRows)};
  const lines = [el("p", {class: "big"}, t("read_line", vars))];
  if (isGeneral(gk)) lines.push(el("p", {id: "read-kind"}, t("read_kind_general", {kind: W["kind_" + gk]})));
  if (two.length) { const C = two[0], tot = f.totals[rd.contests.indexOf(C)]; lines.push(el("p", {}, t(rd.labels ? "read_adds_up" : "read_adds_up_race", {first: C.options[0], second: C.options[1], q: qnameOf(C.label), a: fmt(tot[0]), b: fmt(tot[1])}))); }
  if (other.length) lines.push(el("p", {}, t("read_not_used", {n: tn("contest", other.length), list: other.slice(0, 6).map((c) => `${c.label} (${c.options.length})`).join(", ") + (other.length > 6 ? "…" : "")})));
  // one meaning for "not reported" on every screen: no numbers at all. A poll with zero on every question is said apart.
  const blank = rd.notReported.filter((x) => x.why === "blank").length, zero = rd.notReported.length - blank;
  if (blank) lines.push(el("p", {id: "read-blank"}, t("read_not_reported", {n: blank, polls: tn("poll", blank)})));
  if (zero) lines.push(el("p", {id: "read-zero"}, t("read_all_zero", {n: zero, polls: tn("poll", zero)})));
  return lines;
}
/* The polls with nothing in them, one click away. */
function leftOutLists(rd) {
  return [rd.notReported.length ? el("details", {class: "leftout", id: "read-unreported"}, el("summary", {}, t("read_unreported_h", {n: fmt(rd.notReported.length)})), el("ul", {}, ...rd.notReported.slice(0, 200).map((x) => el("li", {}, rd.units[x.u].id + (rd.units[x.u].name ? " · " + rd.units[x.u].name : ""))), rd.notReported.length > 200 ? el("li", {}, t("sound_more", {n: fmt(rd.notReported.length - 200)})) : null)) : null].filter(Boolean);
}
/* Every question with what its two answers add up to, for a person to hold against their own totals. */
function totalsTable(rd) {
  const two = rd.contests.filter((c) => c.two);
  if (two.length < 2) return null;
  return el("details", {class: "leftout", id: "read-totals"}, el("summary", {}, W.read_totals_h), el("p", {class: "note"}, W.read_totals_note),
    el("table", {class: "mini"}, ...two.slice(0, 300).map((C) => { const tot = rd.facts.totals[rd.contests.indexOf(C)]; return el("tr", {}, el("td", {}, qnameOf(C.label)), el("td", {}, C.options[0] + ": " + fmt(tot[0])), el("td", {}, C.options[1] + ": " + fmt(tot[1]))); })));
}

// ---------- the reading, in full: the columns as the file names them, the first rows, and what was read. Reached from "How it was
//            read" in the read strip, and shown by the page itself only when it cannot go on without being told the kind of vote.
VIEWS.reading = (host) => {
  const rd = S.reading, C = rd.columns, ask = mustAsk(rd).slice(0, 1);
  add(host, el("h1", {}, W.read_h));
  if (ask.length) add(host, el("div", {class: "doubt", id: "doubts"}, el("b", {}, W.doubt_h), el("p", {"data-doubt": ask[0]}, W["doubt_" + ask[0]])));
  else if (rd.doubts.length) add(host, el("div", {class: "doubt", id: "doubts"}, el("b", {}, W.doubt_look_h), ...rd.doubts.map((d) => el("p", {"data-doubt": d}, W["doubt_" + d]))));
  if (rd.facts.polls) add(host, el("div", {class: "confirm"}, ...readingLines(rd), totalsTable(rd)));
  // the kind of vote: from the file's kind column, or worked out, or chosen here
  const kind = Checks.ballotKind(rd), can = Kinds.options(rd), anyTwo = rd.contests.some((c) => c.two), said = rd.layout.declared;
  const kindSel = el("select", {id: "kind-select", disabled: !!rd.columns.head.includes("kind"), onchange: (e) => setKind(e.target.value)}, kind === "unknown" ? el("option", {value: ""}, W.kind_unknown) : null,
    anyTwo ? el("option", {value: "questions"}, W.kind_questions) : null, anyTwo ? el("option", {value: "races"}, W.kind_races) : null, ...can.map((k) => el("option", {value: k}, W["kind_" + k])));
  kindSel.value = kind === "unknown" ? "" : said === "races" ? "races" : kind;
  if (["questions", "races", "unknown"].includes(kind) || can.length) add(host, el("div", {class: "controls stack"}, el("label", {class: ask.includes("kind_unknown") ? "needs" : null}, W.kind_label, kindSel)));
  // leaving this screen checks the file again; where nothing was changed, the page that was up comes back as it was
  const ok = rd.contests.length > 0 && kind !== "unknown";
  add(host, el("div", {class: "actions"}, el("button", {class: "primary", id: "read-again", disabled: !ok, onclick: () => { if (S.verdict && S.readAt === (rd.layout.declared || rd.layout.kind || "")) show("page"); else runCheck(); }}, W.read_again)));
  // the first rows, as the file has them
  add(host, el("h2", {}, W.read_preview_h), el("div", {class: "wide"}, el("table", {class: "preview", id: "preview"},
    el("thead", {}, el("tr", {}, ...C.head.map((h) => el("th", {}, h)))),
    el("tbody", {}, ...C.sample.map((r) => el("tr", {}, ...C.head.map((h, k) => el("td", {}, r[k] == null ? "" : String(r[k]).slice(0, 40)))))))));
  const lists = leftOutLists(rd);
  if (lists.length) add(host, el("h2", {}, W.read_lists_h), ...lists);
};

// ---------- wiring
function boot() {
  S.cap = Probe.run();
  for (const ev of ["dragenter", "dragover"]) document.addEventListener(ev, (e) => { e.preventDefault(); document.body.classList.add("dragging"); });
  for (const ev of ["dragleave", "drop"]) document.addEventListener(ev, (e) => { e.preventDefault(); document.body.classList.remove("dragging"); });
  document.addEventListener("drop", (e) => { const f = e.dataTransfer && [...e.dataTransfer.files]; if (f && f.length) takeFiles(f); });
  // one file chooser for the whole page: "Choose files" on the first screen and "Open another file" in the bar both open it
  $("file").addEventListener("change", (e) => { takeFiles([...e.target.files]); e.target.value = ""; });
  // Tab reached something on the page whose top is behind the bar (Firefox leaves a tall thing, such as a card, where it is when part of it shows): it is brought out, to just under the bar
  document.addEventListener("keydown", (e) => { if (e.key === "Tab") requestAnimationFrame(() => { const a = document.activeElement, r = a && a.closest && a.closest("main") ? a.getBoundingClientRect() : null, edge = barHeight(); if (r && r.top < edge && r.bottom > edge) window.scrollBy(0, r.top - edge - 8); }); });
  // a window made wider or narrower: the pictures are drawn again at their new size, where they stand
  let timer = null, wide = window.innerWidth;
  window.addEventListener("resize", () => { clearTimeout(timer); timer = setTimeout(() => { barFit(); if (S.view === "page" && window.innerWidth !== wide) redraw(["pictures", "map"]); wide = window.innerWidth; }, 150); });
  show("start");
}
