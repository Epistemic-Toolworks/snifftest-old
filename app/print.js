"use strict";
/* Print: one button, one report. The report is a separate, light copy made for paper and taken away again when the printing
   is over, so the page on screen is never touched: same scroll, same poll in focus, same colours.

   What is in it, in order: the title with the stamp and the read strip; the summary (drawn by the summary's own code); the
   pictures as static copies in light colours (a rows picture taller than a sheet goes on from one sheet to the next); the
   flat map, every marked poll ringed and numbered; and then a card for EVERY marked poll, three across and read across,
   numbered, furthest first, whatever the page is filtered to or happens to show. Past 500 marked polls the 500 furthest get
   a card and one line says how many more are in the CSV.

   Print_.go()       the button: build the copy, then print it.
   Print_.before()   Ctrl+P (the browser's "beforeprint"): the same copy, built on the spot.
   Print_.after()    the printing is over: the copy is taken away.
   Print_.sheets()   about how many sheets the report will take (printSheets() is the same, for the bar).
   Print_.build()    builds the copy into #print and says what it holds; Print_.clear() takes it away. For tests. */
const Print_ = (() => {
  const MAX = 500;                  // marked polls that get a card; the rest are in the CSV
  const WIDE = 680;                 // the width the pictures are drawn for, in CSS pixels: 180 mm, which fits A4 and Letter
  const SIDE = 88;                  // the rows picture keeps room at its right for the numbers of a poll in focus (112 pixels); paper has no poll in focus, so this much of it is cut off
  const MAP_TALL = 800;             // the tallest a printed map may be
  const ROWS = 60;                  // the most rows of cards laid out to measure them, for the number of sheets on the button: up to 180 cards every row is measured
  const MM = 96 / 25.4;             // CSS pixels in a millimetre
  const LETTER = (279.4 - 26) * MM; // the room on a Letter sheet, the shorter of the two papers, in CSS pixels
  const TALL = 222 * MM;            // the tallest a picture may be on a sheet; a taller rows picture is cut into bands
  let on = false;                   // a copy is in #print and the page is set to print nothing else
  let where = null;                 // where the page was scrolled to when the copy went in
  let fresh = 0;                    // when the button last built the copy: the "beforeprint" that follows does not build it again
  let last = null;                  // what the last copy held
  let guess = null;                 // the last estimate of sheets, and what it was worked out for
  let dry = false;                  // the copy is only being measured: nothing need be painted that does not change a size
  // Can the browser write in the margins of a sheet (the stamp and "Sheet 2 of 9" on every sheet)? Where it cannot, the
  // file's name is written at the head of each part instead.
  const margins = typeof CSSMarginRule !== "undefined";

  /* The marked polls, furthest first. Where the page numbers its cards (cardNumber), this is the order of those numbers. */
  function polls() {
    const seen = new Set(), list = [];
    if (S.R) for (const r of S.R.marked) if (!seen.has(r.u)) { seen.add(r.u); list.push(r.u); }
    if (typeof cardNumber === "function") {
      const at = new Map(list.map((u) => { const v = cardNumber(u); return [u, v == null ? Infinity : v]; }));
      list.sort((a, b) => (at.get(a) === at.get(b) ? 0 : at.get(a) < at.get(b) ? -1 : 1));
    }
    return list;
  }
  /* Do one thing with every card and picture carrying its poll's number. The cards and the pictures ask the page for a poll's
     number (cardNumber); where the page has none yet, the place in the list above stands in while fn runs, and is gone after. */
  function numbered(list, fn) {
    if (typeof cardNumber === "function") return fn();
    const at = new Map(list.map((u, i) => [u, i + 1]));
    window.cardNumber = (u) => (at.has(u) ? at.get(u) : null);
    try { return fn(); } finally { delete window.cardNumber; }
  }
  /* Do one thing as paper wants it: every mark (no filter), and light colours for anything drawn on a canvas. */
  function forPaper(fn) {
    const had = "filter" in S, filter = S.filter, dark = DARK;
    S.filter = null;
    if (dark) theme(true);
    try { return fn(); } finally { if (had) S.filter = filter; else delete S.filter; if (dark) theme(); }
  }
  const runWords = () => S.src.name + " · " + W.app;
  /* The head of one part of the report. (The file's name beside it shows only where the margins cannot carry it.) */
  const head = (words) => el("h2", {class: "print-h"}, el("span", {}, words), el("span", {class: "print-run"}, runWords()));

  // ---------- the parts
  /* A canvas as paper wants it: a plain picture of itself, put in its place. A browser (Chromium) prints a canvas that was
     drawn after the print was asked for by drawing it over again from its steps, and gets that wrong: the hatch for "not
     checked" is lost and the picture comes out a little small in its frame. So every canvas in the copy is swapped for one
     that holds only the pixels and has no steps to draw again (a "bitmaprenderer" canvas; where a browser has none, a canvas
     with the picture drawn onto it, which the browsers without the fault print as it looks).
     keep: only this much of its width, from the left (the rows picture, drawn `wide` across, without the empty room at its
     right). No pixel is read back to find that edge: where a computer draws without a graphics card, that can take seconds.
     bands: [[from, to], ...] down the picture, in CSS pixels: one canvas for each, one under the other, so a picture taller
     than a sheet can go on from one sheet to the next. -> the copy, or the copies. */
  function still(cv, wide, keep, bands, foot) {      // foot: [from, to] down the picture (its axis and the numbers on it): drawn again under every band but the last, which has it already
    const k = keep ? cv.width / wide : 1, w = keep ? Math.round(keep * k) : cv.width;
    const copies = (bands || [[0, cv.height / k]]).map(([y0, y1], i, every) => {
      const top = Math.round(y0 * k), h0 = Math.round(y1 * k) - top, f = foot && i < every.length - 1 ? [Math.round(foot[0] * k), Math.round((foot[1] - foot[0]) * k)] : null, h = h0 + (f ? f[1] : 0), copy = el("canvas", {class: cv.getAttribute("class"), style: cv.getAttribute("style")});
      const drawOn = (c) => { c.drawImage(cv, 0, top, w, h0, 0, 0, w, h0); if (f) c.drawImage(cv, 0, f[0], w, f[1], 0, h0, w, f[1]); };
      copy.width = w; copy.height = h; copy._still = "sized";
      if (keep) copy.style.aspectRatio = `${keep} / ${h / k}`;
      if (dry) return copy;
      let bitmap = null;
      try { const off = new OffscreenCanvas(w, h); drawOn(off.getContext("2d")); bitmap = off.transferToImageBitmap(); } catch (e) { bitmap = null; }
      const to = bitmap ? copy.getContext("bitmaprenderer") : null;
      if (to) to.transferFromImageBitmap(bitmap); else drawOn(copy.getContext("2d"));
      copy._still = to ? "bitmap" : "drawn";
      return copy;
    });
    if (keep && cv.parentNode) cv.parentNode.style.maxWidth = keep + "px";
    cv.replaceWith(...copies);
    return bands ? copies : copies[0];
  }
  /* The stamp without the file's name at its head and without the words the read strip carries: when it was read, its
     fingerprint and the version. The title writes this under the file's name. */
  function stampRest() {
    const name = S.src.name, far = farWords();
    let s = stampBase();
    if (s.startsWith(name + " · ")) s = s.slice(name.length + 3);
    if (far && s.endsWith(" · " + far)) s = s.slice(0, s.length - far.length - 3);
    return s;
  }
  /* The stamp for the margin of every sheet, on one line: a long file name is shortened in its middle, so that when it was
     read, its fingerprint and the version are never the part that is lost. */
  function stampLine() {
    const name = S.src.name, base = stampBase(), room = Math.max(24, 140 - (base.length - name.length));
    if (name.length <= room || !base.includes(name)) return picCut(base, 170);
    const a = Math.ceil(room * 0.55), short = name.slice(0, a).trimEnd() + "…" + name.slice(name.length - (room - a - 1)).trimStart();
    return base.replace(name, () => short);
  }
  function titlePart() {
    // the file's name, then when it was read, its fingerprint and the version, then how it was read
    const title = el("header", {class: "print-title"}, el("p", {class: "print-brand"}, W.app), el("div", {class: "stamp"}, el("h1", {}, S.src.name.split(/(?<=[_\-. ])/).flatMap((part, i) => (i ? [el("wbr"), part] : [part]))), el("p", {}, " " + stampRest())), el("p", {class: "print-strip"}, readStrip()));
    for (const e of title.querySelectorAll("[id]")) e.removeAttribute("id");       // the strip's names belong to the one on screen
    for (const e of title.querySelectorAll(".onscreen")) e.remove();               // paper has nothing to press: what is only for the screen goes,
    for (const e of title.querySelectorAll("button")) e.replaceWith(el("b", {}, e.textContent));      // and words that were a button stay as words
    return title;
  }
  /* The flat map, whole, in light colours: the same painting as the screen's map and its saved picture (Map2d.paint), with a
     ring on every marked poll. A ring that stands alone carries its poll's number where the number has room; polls too close
     to show apart are one black badge with how many they are, as on screen. Never the 3D view. */
  function mapPart(view) {
    if (typeof Map2d === "undefined" || !mapShown()) return null;
    const G = S.geo, J = G.join, map = G.map, ratio = (map.tall || 1) / (map.wide || 1), k = 2;
    let w = WIDE, h = Math.round(w * ratio);
    if (h > MAP_TALL) { h = MAP_TALL; w = Math.max(200, Math.round(h / ratio)); }
    const cv = el("canvas", {class: "print-mapcv", style: `aspect-ratio:${w} / ${h};max-width:${w}px`}), g = cv.getContext("2d");
    cv.width = w * k; cv.height = h * k;
    const fit = Math.min((w - 24) / (map.wide || 1), (h - 24) / (map.tall || 1)) * k, mode = S.mode, focus = G.focus;
    let marks = [], keyBox = null;
    S.mode = S.R ? "check" : "vote"; G.focus = -1;
    const check = S.mode === "check";
    // The map keeps the first hatch it ever drew, in the colours of that moment, so from a dark screen "not checked" would print
    // black. Here any hatch the painting asks for is replaced by a light one, drawn the same way.
    const tile = el("canvas"), tg = tile.getContext("2d"), fills = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, "fillStyle");
    tile.width = tile.height = 6; tg.fillStyle = PAPER; tg.fillRect(0, 0, 6, 6); tg.strokeStyle = FAINT; tg.lineWidth = 1; tg.beginPath(); tg.moveTo(-1, 7); tg.lineTo(7, -1); tg.stroke();
    const light = g.createPattern(tile, "repeat");
    if (fills && fills.set) Object.defineProperty(g, "fillStyle", {configurable: true, get() { return fills.get.call(this); }, set(v) { fills.set.call(this, v instanceof CanvasPattern ? light : v); }});
    try {
      if (!dry) marks = Map2d.paint(g, cv.width, cv.height, {cx: (map.flatBox[0] + map.flatBox[2]) / 2, cy: (map.flatBox[1] + map.flatBox[3]) / 2, k: fit}, k);
      delete g.fillStyle;
      keyBox = modeKey([dry || marks.some((m) => m.list.length > 1) ? ["badge", W.key_several] : null, J.shapesLeft.length ? ["sq nil", W.key_no_poll] : null].filter(Boolean), true);
    } finally { S.mode = mode; G.focus = focus; delete g.fillStyle; }
    // the numbers: the furthest first, each beside its ring on the first side where it sits on no ring, badge or other number
    const ones = marks.filter((m) => m.list.length === 1).map((m) => ({m, num: typeof cardNumber === "function" ? cardNumber(m.u) : null})).filter((x) => x.num != null).sort((a, b) => a.num - b.num);
    const said = [], ring = 6 * k, tall = 6 * k;
    g.font = `700 ${10 * k}px Inter, system-ui, sans-serif`; g.textBaseline = "middle"; g.textAlign = "left"; g.lineJoin = "round";
    const free = (b, me) => b.x0 > 2 && b.x1 < cv.width - 2 && b.y0 > 2 && b.y1 < cv.height - 2 && !said.some((q) => b.x0 < q.x1 && b.x1 > q.x0 && b.y0 < q.y1 && b.y1 > q.y0)
      && !marks.some((m) => { if (m === me) return false; const r = (m.r || ring) + k; return m.x > b.x0 - r && m.x < b.x1 + r && m.y > b.y0 - r && m.y < b.y1 + r; });
    for (const {m, num} of ones) {
      const s = String(num), tw = g.measureText(s).width, off = ring + 2 * k;
      const spots = [[m.x + off, m.y], [m.x - off - tw, m.y], [m.x - tw / 2, m.y - off - tall], [m.x - tw / 2, m.y + off + tall]];
      for (const [x, y] of spots) {
        const b = {x0: x - k, x1: x + tw + k, y0: y - tall, y1: y + tall};
        if (!free(b, m)) continue;
        g.strokeStyle = paperA(0.92); g.lineWidth = 3.5 * k; g.strokeText(s, x, y); g.fillStyle = INK; g.fillText(s, x, y);
        said.push(b); break;
      }
    }
    // the key: the screen's own, with what the numbers are; the sentence that goes with it stays, without the screen's name for it
    const keyAt = keyBox.classList.contains("key") ? keyBox : keyBox.querySelector(".key"), sd = keyBox.querySelector("#sd-note");
    if (sd) sd.removeAttribute("id");
    for (const b of keyBox.querySelectorAll(".sw.scale:not(.check)")) b.style.background = rampCss();
    if (said.length && keyAt) add(keyAt, el("span", {}, el("b", {class: "print-keynum"}, String(ones[0].num)), t("print_key_num", {polls: W.sec_polls})));
    const offMap = polls().filter((u) => !G.shapesT[u]).length;
    view.map = {w, h, rings: marks.reduce((n, m) => n + m.list.length, 0), badges: marks.filter((m) => m.list.length > 1).length, alone: marks.filter((m) => m.list.length === 1).length, numbered: said.length, offMap, mode: check ? "check" : "vote"};
    return el("section", {class: "print-sec print-map"}, head(W.sec_map),
      el("div", {class: "print-mapbox"}, cv, el("div", {class: "print-mapside"},
        el("p", {class: "print-mapwhat"}, check ? W.pic_check : t("pic_vote", {q: qname(S.mapQ), first: optName(S.mapQ, 0)})), keyBox,
        el("p", {}, t("join_cover_polls", {matched: fmt(J.matched), polls: fmt(J.polls)}), offMap ? " " + t("print_map_off", {n: offMap, num: fmt(offMap)}) : null))));
  }

  // ---------- the copy
  /* The front of the report, put into doc in order: the title, the summary (drawn by the summary's own code), the pictures as
     static copies, and the flat map. view is told what went in. -> the rows picture's canvas, still as it was drawn (fit()
     puts its copy in its place), or null. */
  function front(doc, view) {
    const {T} = S;
    let lines = null;
    add(doc, titlePart());
    const sum = el("section", {class: "print-sec print-summary"});
    add(doc, sum); SECTIONS.summary.draw(sum);
    // on paper the grid of marks goes beside the headline where it is narrow enough to fit there (8 columns or fewer, names written across)
    const two = sum.querySelector(".sum"), grid = sum.querySelector(".sum-grid");
    if (two && !two.classList.contains("sum-one") && (!grid || (!grid.classList.contains("sum-tall") && (parseInt(grid.style.getPropertyValue("--sum-cols"), 10) || 0) <= 8))) two.classList.add("print-two");
    // the problems in the file itself go under the two columns, across the sheet: in the narrow column their lists ran on to a sheet of their own
    { const snd = sum.querySelector(".sum-sound"); if (snd && two) two.after(snd); }
    if (Page.has("pictures")) {
      const pics = el("section", {class: "print-sec print-pictures"}, head(W.sec_pictures)), o = {print: true, width: WIDE, focus: -1};
      add(doc, pics);
      const b = S.R ? chartPart(pics, o) : null;
      if (b) view.pictures.push({name: "expected", bad: b._check ? b._check() : []});
      const pile = b ? pilePart(pics, o) : null;
      if (pile) view.pictures.push({name: "pile", bad: pile._check()});
      if (!b) pics.remove();
    }
    const m = mapPart(view);
    if (m) add(doc, m);
    return lines;
  }
  /* The pictures and the map, fitted to the sheets they will land on.
     - A picture or the map that would start a new sheet for want of a little room is made a little smaller instead (never
       more than a quarter), so the sheet before it is not left part empty: with a short summary the first sheet would
       otherwise carry the headline and nothing else. Only what is one drawing is made smaller.
     - The rows picture (`rows`, as front() left it) loses the empty room at its right. Where it is taller than a sheet (a
       vote with dozens of contests) it is cut between two of its rows into bands, each of which fits a sheet, and goes on
       from one sheet to the next at its full size; squeezed onto one sheet its words could not be read.
     The sheet is taken to be Letter or A4 by the computer's language (sheetRoom); on the other paper a picture is at worst
     a little smaller than it had to be. The bands are cut for Letter, the shorter of the two, so they fit both. */
  function fit(doc, rows) {
    const room = sheetRoom(), least = Math.min(room, LETTER) - 6, box = (e) => e.getBoundingClientRect(), sum = doc.querySelector(".print-summary");
    let y = box(sum).bottom - box(doc).top, last = sum;
    while (y > room) y -= room;
    for (const e of doc.querySelectorAll(".picprint, .print-map")) {
      const cvs = e.querySelectorAll("canvas"), over = y + box(e).bottom - box(last).bottom - room + 7;      // 7 to spare: browsers differ by a few pixels in how tall they lay the summary out on paper
      if (over > 0 && cvs.length === 1) {
        const cv = cvs[0], tall = box(cv).height;
        if (over <= tall * 0.25) { cv.style.maxHeight = (tall - over) + "px"; cv.style.maxWidth = ((tall - over) * cv.width / cv.height) + "px"; }
      }
      const h = box(e).bottom - box(last).bottom;
      if (y > 0 && y + h > room) y = 0;
      y += h; last = e;
      while (y > room) y -= room;
    }
  }
  /* The cards, put into doc: one for every poll in `shown`, three across, read along each row as the numbers run (1, 2, 3 and
     under them 4, 5, 6), as on screen; a row is never split between two sheets. With nothing marked, one line that says so.
     only: just these rows (to measure them). */
  function cardsPart(doc, view, shown, only) {
    const sec = el("section", {class: "print-sec print-polls"});
    add(doc, sec);
    if (!shown.length) return add(sec, el("p", {class: "print-none"}, W.print_none));
    const rows = el("div", {class: "print-cards"}), row = (i) => el("div", {class: "print-row"}, shown.slice(i * 3, i * 3 + 3).map((u) => card(u)));
    add(sec, el("div", {class: "print-first"}, head(W.sec_polls), view.more ? el("p", {class: "print-more"}, t("print_more", {shown: fmt(shown.length), num: fmt(view.more)})) : null, cardKey()), rows);
    add(rows, (only || [...Array(Math.ceil(shown.length / 3)).keys()]).map(row));
    view.cards = shown.length;
  }
  /* Build the report into #print. -> what it holds: {polls: marked polls, cards, more: polls in the CSV only, pictures, map, ms} */
  function build() {
    const t0 = performance.now(), host = $("print"), list = polls(), shown = list.slice(0, MAX);
    const doc = el("div", {class: "print-doc" + (margins ? "" : " print-norun")}), view = {polls: list.length, cards: 0, more: list.length - shown.length, pictures: [], map: null, ms: 0};
    host.replaceChildren(doc);       // on the page (off to the side) before it is filled, so whatever measures its own width finds a sheet's width
    forPaper(() => numbered(list, () => {
      fit(doc, front(doc, view));
      cardsPart(doc, view, shown);
      for (const cv of doc.querySelectorAll("canvas")) if (!cv._still) still(cv);
    }));
    view.ms = Math.round(performance.now() - t0);
    last = view;
    return view;
  }
  // a word or a name as CSS writes it, for the margins of the sheet
  const cssWords = (s) => '"' + String(s).replace(/[\n\r\f]/g, " ").replace(/[\\"]/g, "\\$&") + '"';
  /* Set the page to print the copy and nothing else, with the stamp and the sheet number in the margins of every sheet. */
  let wasDark = false;
  function arm() {
    const root = document.documentElement.style, sheet = W.print_sheet.split(/\{n\}|\{of\}/);
    root.setProperty("--print-stamp", cssWords(stampLine()));
    root.setProperty("--print-part", cssWords(partWords()));
    sheet.slice(0, 3).forEach((s, i) => root.setProperty("--print-s" + (i + 1), cssWords(s || "")));
    document.body.classList.add("print-only");
    if (!on) where = [window.scrollX, window.scrollY];
    if (DARK) { wasDark = true; theme(true); }      // while the sheets are being printed, anything that draws draws light; the page on screen is not drawn again
    on = true;
  }
  /* Take the copy away. The page on screen was never changed, so the only thing to put back is where it was scrolled to:
     a browser lays the sheets out in the page's own window, and a short report can leave the page further up than it was. */
  function clear() {
    const root = document.documentElement.style, at = where;
    for (const k of ["--print-stamp", "--print-part", "--print-s1", "--print-s2", "--print-s3"]) root.removeProperty(k);
    document.body.classList.remove("print-only");
    $("print").replaceChildren();
    if (wasDark) { wasDark = false; theme(); }
    on = false; fresh = 0; where = null;
    if (!at) return;
    const back = () => { if (!on && (window.scrollX !== at[0] || window.scrollY !== at[1])) window.scrollTo({left: at[0], top: at[1], behavior: "instant"}); };
    back(); setTimeout(back, 0);
  }
  /* Is the copy long enough to build that the page should say it is working? Measured on a fast computer the longest build was
     under a fifth of a second (500 cards, or 135 cards and a map of 5,400 shapes), the same with and without a graphics card,
     the fifth time as the first; an old office computer can be ten times slower, so the largest reports and any with a map
     say so while they build. */
  const slow = () => polls().length > 250 || (typeof Map2d !== "undefined" && mapShown()) || S.T.U * S.T.Q > 400000;
  /* The button. Any other screen than the page prints as it stands. */
  function go() {
    if (S.view !== "page" || !S.T) return window.print();
    const run = () => {
      let ok = true;
      try { if (on) clear(); build(); arm(); fresh = performance.now(); } catch (e) { console.error(e); ok = false; clear(); }
      busy(null);
      window.print();
      if (!ok) fresh = 0;
    };
    if (slow()) { busy(W.busy_drawing); setTimeout(run, 30); } else run();
  }
  /* The browser is about to print (the button, Ctrl+P, or its own menu). */
  function before() {
    if (on && fresh && performance.now() - fresh < 5000) { fresh = 0; return; }       // the button built it a moment ago
    if (on) clear();
    if (S.view !== "page" || !S.T || document.body.classList.contains("print-only")) return;      // another screen, or sheets someone else put in #print
    try { build(); arm(); } catch (e) { console.error(e); clear(); }
  }
  function after() { if (on) clear(); }

  // ---------- how many sheets to expect
  /* The room for the report on one sheet, in CSS pixels: Letter where the computer's language says North America, else A4,
     less the margins the print style sets (14 mm above, 12 mm below). */
  function sheetRoom() {
    const letter = /-(US|CA|MX|PH|CL|CO|VE|PR)\b/i.test((typeof navigator !== "undefined" && navigator.language) || "");
    return letter ? LETTER : (297 - 26) * MM;
  }
  /* The front of the report and a dozen rows of cards taken from along the list (every row where there are no more), laid
     out off to the side as paper will have them, measured, and taken away again.
     -> heights in CSS pixels: {flow: the title and the summary, whole: each picture, each band of a picture cut into bands, and the map (each stays on one sheet),
     lead: for each of those, the empty room above it that paper leaves out when it starts a sheet (the room above its part,
     or above itself where it is not the first in its part), head: the head of the cards and their key, headLead: the same
     room above the cards' part, rows: the measured rows, gap: the room between two rows}; or null where it cannot be done just now. */
  function measure(list) {
    const host = $("print");
    if (on || host.firstChild) return null;
    const shown = list.slice(0, MAX), n = Math.ceil(shown.length / 3), some = Math.min(ROWS, n), pick = [...new Set(Array.from({length: some}, (_, i) => Math.round(i * (n - 1) / Math.max(1, some - 1))))];
    const doc = el("div", {class: "print-doc"}), view = {more: list.length - shown.length, pictures: [], map: null};
    host.replaceChildren(doc);
    dry = true;
    try {
      return forPaper(() => numbered(list, () => {
        fit(doc, front(doc, view));
        cardsPart(doc, view, shown, pick);
        const box = (e) => e.getBoundingClientRect(), rows = [...doc.querySelectorAll(".print-row")], cards = doc.querySelector(".print-cards");
        let y = box(doc.querySelector(".print-summary")).bottom;
        const above = (e) => (e && parseFloat(getComputedStyle(e).marginTop)) || 0, parts = new Set(), lead = [];
        const flow = y - box(doc).top, whole = [...doc.querySelectorAll(".picprint:not(.print-bands), .print-bands canvas, .print-map")].map((e) => { const sec = e.closest(".print-sec"), h = box(e).bottom - y; lead.push(above(parts.has(sec) ? e : sec)); parts.add(sec); y = box(e).bottom; return h; });
        return {flow, whole, lead, head: (cards ? box(cards).top : box(doc).bottom) - y, headLead: above(doc.querySelector(".print-polls")), rows: rows.map((r) => box(r).height), gap: rows.length ? parseFloat(getComputedStyle(rows[0]).marginBottom) || 0 : 0};
      }));
    } catch (e) { console.error(e); return null; } finally { dry = false; host.replaceChildren(); }
  }
  /* About how many sheets the report will take. The front of the report is measured as it will be printed; the cards are
     counted row by row, each row taken to be as tall as the measured row nearest it in the list. Whatever must stay whole (a
     picture, the map, a row of cards) starts a new sheet when it does not fit on the one it is on, and there it stands at the
     top: paper leaves out the empty room above it. The sheet is taken to be Letter or A4 by the computer's language, so the
     button says "about". */
  const same = (g, room, map) => g && g.T === S.T && g.R === S.R && g.marks === S.marks && g.map === map && g.far === FAR && g.room === room;
  const mapOn = () => typeof Map2d !== "undefined" && mapShown();
  function sheets() {
    if (!S.T || S.view !== "page") return 0;
    const list = polls(), map = mapOn(), room = sheetRoom(), was = guess;
    if (same(was, room, map)) return was.n;
    const t0 = performance.now(), m = measure(list);
    if (!m) return was ? was.n : 0;
    let y = m.flow, n = 1;
    while (y > room) { n++; y -= room; }
    m.whole.forEach((h, i) => { if (y > 0 && y + h > room) { n++; y = -m.lead[i]; } y += h; while (y > room) { n++; y -= room; } });
    const rows = Math.ceil(Math.min(MAX, list.length) / 3), tall = (i) => m.rows[Math.round(i * (m.rows.length - 1) / Math.max(1, rows - 1))];
    if (y > 0 && y + m.head + (rows ? tall(0) : 0) > room) { n++; y = -m.headLead; }      // the head of the cards stays with their first row
    y += m.head;
    for (let i = 0; i < rows; i++) { const h = tall(i); if (y > 0 && y + h > room) { n++; y = 0; } y += h + m.gap; }
    guess = {T: S.T, R: S.R, marks: S.marks, map, far: FAR, room, n, from: m, ms: Math.round(performance.now() - t0)};
    return n;
  }
  /* The button in the bar says how big the report is before it is pressed: "Print report · about 9 sheets". The bar draws the
     button (frame in ui.js); this writes its words whenever the bar is drawn again, whenever the map section is (a map file
     that came with the results is read after the page is up, and adds a sheet), and when the pointer or the keyboard comes to
     the button. While the file, the marks and the map are the same the number is kept, and writing it costs nothing; when
     one of them has changed it is worked out a moment later, when the page has nothing else to do, so the page is drawn
     first. (It costs about as much as drawing the pictures section once: a tenth of a second on most files, more on a
     file with a hundred thousand polls.) */
  let soon = 0;
  function label() {
    try {
      const b = $("btn-print");
      if (!b || S.view !== "page" || !S.T) return;
      if (!same(guess, sheetRoom(), mapOn())) {
        const work = () => { soon = 0; try { sheets(); } catch (e) { console.error(e); return; } if (same(guess, sheetRoom(), mapOn())) label(); };
        if (!soon) soon = typeof requestIdleCallback === "function" ? requestIdleCallback(work, {timeout: 2000}) : setTimeout(work, 60);       // when the page has nothing else to do
        return;
      }
      const n = guess.n, words = t("print_btn", {btn: W.btn_print, n, num: fmt(n)});
      if (n && b.dataset.full !== words) { b.dataset.full = words; barFit(); }       // the bar writes them on the button, or in its title where the window is too narrow for both the count and the file's name
    } catch (e) { console.error(e); }
  }
  if (typeof document !== "undefined" && typeof MutationObserver === "function" && $("tools")) {
    const watch = new MutationObserver(label);
    watch.observe($("tools"), {childList: true});
    new MutationObserver(() => { const m = $("sec-map"); if (m) watch.observe(m, {childList: true}); }).observe($("main"), {childList: true});
    if ($("busy")) new MutationObserver(() => { if ($("busy").hidden) label(); }).observe($("busy"), {attributes: true, attributeFilter: ["hidden"]});     // work just ended: a map may have arrived
    for (const ev of ["pointerover", "focusin"]) $("tools").addEventListener(ev, (e) => { if (e.target && e.target.id === "btn-print") label(); });
  }
  return {MAX, polls, build, clear, go, before, after, sheets, label, last: () => last, on: () => on, guess: () => guess && {n: guess.n, room: guess.room, from: guess.from, ms: guess.ms}};
})();
/* About how many sheets the report will take, for the bar's button. */
function printSheets() { return Print_.sheets(); }
