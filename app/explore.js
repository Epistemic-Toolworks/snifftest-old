"use strict";
/* The pictures: across the questions, expected against in the file, one question against another, a card for each poll, and
   the polls as tiles. Purple and green always mean the two answers and nothing else. Marks are black rings. */
const KINDS = Sniff.KIND_ORDER;
/* The colours every picture is drawn with. On a dark page they turn round; a printed page and a saved picture are always light. */
let DARK = false, INK = "#1d1d1b", INK2 = "#5f5e59", PAPER = "#ffffff", FAINT = "#c9c8c1", RULEC = "#dedcd5", MAPBG = "#f6f6f3", BLUE = "#1f6fb2", VIOLET_T = "#5a40b8", GREEN_T = "#1c7451", LAND = [239, 238, 233];
const hexRgb = (h) => h.slice(1).match(/../g).map((x) => parseInt(x, 16));
const sh = (r, g, b, a) => (DARK ? `rgba(${Math.min(255, 262 - r)},${Math.min(255, 262 - g)},${Math.min(255, 262 - b)},${a})` : `rgba(${r},${g},${b},${a})`);   // a grey, turned round on a dark page
const paperA = (a) => `rgba(${hexRgb(PAPER).join(",")},${a})`;
function theme(light) {
  DARK = !light && typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches;
  [INK, INK2, PAPER, FAINT, RULEC, MAPBG, BLUE] = DARK ? ["#ecebe4", "#a9a79f", "#161615", "#4f4f4a", "#3a3936", "#1f1f1d", "#6db3ee"] : ["#1d1d1b", "#5f5e59", "#ffffff", "#c9c8c1", "#dedcd5", "#f6f6f3", "#1f6fb2"];
  [VIOLET_T, GREEN_T] = DARK ? ["#b5a5f2", "#6cc8a0"] : ["#5a40b8", "#1c7451"];      // the two answers, as words on a picture
  LAND = DARK ? [51, 51, 47] : [239, 238, 233];          // the land under the sand piles: no vote colour of its own
}
/* Draw these sections of the page in light colours, do one thing with them, and put the page's own colours back. */
function inLight(names, fn) { if (!DARK) return fn(); theme(true); S.still = true; redraw(names); try { fn(); } finally { theme(); setTimeout(() => { redraw(names); S.still = false; }, 0); } }
theme();
if (typeof document !== "undefined" && document.fonts && document.fonts.load) { document.fonts.load("12px Inter"); document.fonts.load("600 12px Inter"); }   // ready before the first picture is drawn
if (typeof matchMedia === "function") {
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { theme(); if (S.view === "page") Page.redrawAll(); });
  // Paper never gets the page as it stands: it gets a light copy made for it and taken away afterwards (print.js), so nothing
  // on screen is drawn again for a print. Ctrl+P does the same as the button.
  window.addEventListener("beforeprint", () => Print_.before());
  window.addEventListener("afterprint", () => Print_.after());
}
/* The scale for a share of the vote: nine fixed colours, an eighth apart, from all for the second answer (dark green) through the
   green of the cards' bars, a pale grey where the two are even, and a pale purple, to all for the first answer (the purple of
   the cards' bars). Stronger is darker. Every picture of a share is painted from this, and every key shows it with the first
   answer on the left, as the cards have it. */
const STOPS = [[21, 101, 70], [40, 140, 98], [86, 180, 133], [154, 217, 179], [226, 224, 216], [183, 172, 215], [132, 108, 205], [100, 72, 180], [74, 47, 156]];
const voteRGB = (s) => { const x = Math.min(1, Math.max(0, s)) * 8, i = Math.min(7, Math.floor(x)), k = x - i; return STOPS[i].map((c, n) => Math.round(c + (STOPS[i + 1][n] - c) * k)); };
const mix = (s) => `rgb(${voteRGB(s).join(",")})`;
const rampStops = () => STOPS.slice().reverse().map((c) => `rgb(${c.join(",")})`);      // as a key shows them: the first answer on the left
const rampCss = () => `linear-gradient(90deg, ${rampStops().join(", ")})`;
const grey = (z) => { const k = Math.min(1, Math.max(0, z / FAR)), v = Math.round(DARK ? 50 + 160 * k * k : 238 - 150 * k * k); return `rgb(${v},${v},${v - 4})`; };   // how far a poll's furthest count sits: light to dark on a light page, dark to light on a dark one

// ---------- what the pictures are drawn with (every name here starts with pic)
const picFont = (size, bold) => `${bold ? 600 : 400} ${size}px Inter, system-ui, sans-serif`;
/* A canvas at most `wide` across and as tall as tallOf(its width) says. o.print: exactly `wide`, whatever the page is doing. */
function picCanvas(host, wide, tallOf, o) {
  const print = !!(o && o.print), cv = el("canvas", {}), wrap = el("div", {class: "picwrap", style: `max-width:${wide}px`}, cv);
  add(host, wrap);
  const w = print ? wide : Math.max(60, Math.min(wrap.clientWidth || wide, wide)), h = Math.round(tallOf(w)), dpr = print ? 2 : window.devicePixelRatio || 1;
  cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.aspectRatio = `${w} / ${h}`;
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  return {cv, g, w, h, dpr};
}
/* Words on a picture. o: {align, base, size, bold, fill, halo: a pale edge so the words read over what lies under them, max: cut to this width}. */
function picText(g, s, x, y, o) {
  o = o || {};
  g.font = picFont(o.size || 11.5, o.bold); g.textAlign = o.align || "left"; g.textBaseline = o.base || "middle";
  s = String(s);
  if (o.max && g.measureText(s).width > o.max) { let n = s.length; while (n > 1 && g.measureText(s.slice(0, n) + "…").width > o.max) n--; s = s.slice(0, n) + "…"; }
  if (o.halo) { g.lineJoin = "round"; g.strokeStyle = paperA(0.9); g.lineWidth = 3.5; g.strokeText(s, x, y); }
  g.fillStyle = o.fill || INK2; g.fillText(s, x, y);
}
/* Words written along one of a picture's two slanted lines, just above it. up: the line that rises to the right. */
function picAlong(g, s, x, y, up) { g.save(); g.translate(x, y); g.rotate(up ? -Math.PI / 4 : Math.PI / 4); picText(g, s, 0, -9, {align: "center", fill: INK, halo: true}); g.restore(); }
/* A printed copy of a picture is drawn in light colours, whatever the page is wearing. */
function picLight(o, fn) { if (!(o && o.print) || !DARK) return fn(); theme(true); try { return fn(); } finally { theme(); } }
/* Where a picture's title, key and canvas go. A printed copy gets a box of its own that wears light colours whatever the page
   is wearing, so its key matches its canvas on a dark page too. */
const picInto = (host, o) => (o && o.print ? host.appendChild(el("div", {class: "picprint"})) : host);
/* Is this count inside the page's filter (a kind of mark, a question, or both)? A marked count outside it is drawn faint. */
const picOn = (r) => { const f = S.filter; return !f || ((!f.kind || r.kind === f.kind) && (f.question == null || f.question < 0 || r.j === f.question)); };
/* The number on a poll's card, where the page gives its cards numbers. The 20 furthest marked counts carry it on the pictures. */
const picNum = (u) => (typeof cardNumber === "function" ? cardNumber(u) : null);
const picNums = () => { const m = new Map(); if (S.R) for (const r of S.R.marked) { if (m.size >= 20) break; const n = picNum(r.u); if (n != null) m.set(r.u * S.T.Q + r.j, n); } return m; };
/* The question a poll is in focus for: its furthest marked count, or its furthest count where none is marked. */
const picQOf = (u) => { if (S.picAt && S.picAt.T === S.T && S.picAt.u === u && S.byPoll[u] && S.byPoll[u][S.picAt.j]) return S.picAt.j;      // the count that was clicked or stepped to
  let best = null; for (const r of S.byPoll[u] || []) if (r && r.far && (!best || Math.abs(r.z) > Math.abs(best.z))) best = r; return best ? best.j : S.worst && S.worst[u] >= 0 ? S.worst[u] : -1; };
/* Bring a poll into focus for the whole page, from a picture. The card that goes with it is the one beside the pictures, so no
   card is put over a picture. (Page.setFocus where the page has it; setPin otherwise.) */
function picFocusOn(u, j) { S.picAt = j != null && j >= 0 ? {T: S.T, u, j} : null; if (cardUp()) closeCard(); if (typeof Page.setFocus === "function") Page.setFocus(u, j); else setPin(u); }
/* A click on a count in a picture, or on a row of the list beside the pictures: the poll comes into focus; a second click on
   the same poll opens it in full. Where there is no card beside the pictures, the page's own pickPoll shows one by the pointer. */
function picPick(u, ev, j) { if (!(u >= 0)) return; if (!$("pic-focus")) return pickPoll(u, ev, j); if (u === S.pin && !cardUp()) return openPoll(u, j); picFocusOn(u, j); }
/* A long name cut to n letters. */
const picCut = (s, n) => (String(s).length > n ? String(s).slice(0, n - 1).trimEnd() + "…" : String(s));
/* What every question's name begins with, up to a colon ("Lists: "), so that small pictures need not all start with it;
   or, where the names begin differently ("Party vote: ", "Candidate vote: "), that each can go on a line of its own. -> {head, two} */
const picHeads = new WeakMap();
const picHead = () => { const T = S.T; if (!picHeads.has(T)) { const all = T.questions.map((_, j) => qshort(j)), at = all[0].indexOf(": "), head = at > 0 ? all[0].slice(0, at + 2) : "", one =!!head && all.length > 1 && all.every((s) => s.startsWith(head) && s.length > head.length); picHeads.set(T, {head: one ? head : "", two: !one && all.length > 1 && all.every((s) => s.indexOf(": ") > 0)}); } return picHeads.get(T); };
/* The small tip beside the pointer for one checked count: poll and question, in the file, expected, what it looks like. */
const picTip = (r) => [S.T.names[r.u] + " · " + qshort(r.j), t("pic_tip_file", {share: pct(r.share), first: optName(r.j, 0), a: fmt(r.a), b: fmt(r.b)}), t("pic_tip_exp", {share: pct(r.pred)}),
  (r.far ? W["k_" + r.kind] + " · " : "") + t("pic_tip_sd", {z: zText(r.z)})];
/* The key's entries for the marks on a picture, each with its number. The picture has two marks and so the key has two: a
   filled ring (looks swapped) and an open one (anything else, the kinds that are on the picture named after it). */
const picKindKey = (recs) => { const n = (k) => recs.filter((r) => r.kind === k).length, rest = KINDS.filter((k) => k !== "swapped" && n(k)).map((k) => `${W["k_" + k]} ${fmt(n(k))}`);
  return [n("swapped") ? ["dot full", `${W.k_swapped} ${fmt(n("swapped"))}`] : null, rest.length === 1 ? ["dot", rest[0]] : rest.length ? ["dot", t("pic_k_other", {list: rest.join(" · ")})] : null]; };
/* The key's entry for the grey of a picture of dots: one dot for each poll, or, past 5,000 of them, a shade for how many. */
const picGreyKey = (dense, one, many) => [dense.some((d) => !d) ? ["pt", one] : null, dense.some(Boolean) ? ["picdense", many] : null];
/* The key's entry for the poll in focus: its name beside the mark the picture draws for it. cls: that mark's sample. */
const picFocusKey = (box, u, cls, more) => box.replaceChildren(...(u >= 0 && u < S.T.U ? [el("span", {}, el("i", {class: "sw " + cls}), S.T.names[u]), ...(more || []).map(([c, words]) => el("span", {}, el("i", {class: "sw " + c}), words))] : []));
/* The keyboard on a picture. Left and right step the page's poll in focus through the picture's marked counts, the furthest
   first (Home and End: the first and the last), going on from the poll in focus; Enter opens that poll in full. Up and down
   are left to the page, which scrolls. list: [{u, j}] in that order; show(i): put the keyboard's square and the tip on that
   count, or take them away (-1). */
function picKeys(cv, list, show) {
  let cur = -1;
  cv.tabIndex = 0;
  cv.addEventListener("keydown", (ev) => {
    if (!list.length || ev.altKey || ev.ctrlKey || ev.metaKey) return;
    if (cur < 0 || list[cur].u !== S.pin) cur = list.findIndex((p) => p.u === S.pin);
    if (ev.key === "ArrowRight") cur = Math.min(list.length - 1, cur + 1);
    else if (ev.key === "ArrowLeft") cur = Math.max(0, cur - 1);
    else if (ev.key === "Home") cur = 0; else if (ev.key === "End") cur = list.length - 1;
    else if ((ev.key === "Enter" || ev.key === " ") && cur >= 0) { ev.preventDefault(); ev.stopPropagation(); tipAt(); return openPoll(list[cur].u, list[cur].j); }
    else return;
    ev.preventDefault(); ev.stopPropagation();
    picFocusOn(list[cur].u, list[cur].j); if (cv.isConnected) show(cur);
  });
  cv.addEventListener("blur", () => { if (cur >= 0) { cur = -1; show(-1); } });
}
/* One square picture of shares, 0 to 100% each way. pts: [{x, y, u, j, z, ring, full, dim, r: the checked count where a dot is one}].
   o: {size; big: with its axes and words (a small one has only its name); title; xname, yname; cross: the line where a count is
   as expected, and the dotted one where a swapped count lands; first: the first answer's name; names: [{name, x, y}] written on
   the picture; nums: numbers to write beside rings; tip(p) -> lines; pick(p, ev); whole(): a click anywhere (a small picture);
   focus() -> the poll in focus; aria; print}. -> the canvas. Marked: a ring, filled where the count looks swapped. */
function picPanel(host, pts, o) {
  const big = !!o.big, stat = !!o.print, M = big ? {l: 46, r: 14, t: o.title ? 46 : 28, b: 40} : {l: 2, r: 2, t: o.over ? 30 : 18, b: 2};
  let ends = false;                                    // a wide picture of expected against the file names its lines in a margin on the right
  const {cv, g, w: css, h: tall, dpr} = picCanvas(host, o.size, (w) => { ends = big && !!o.cross && w >= 540; if (ends) M.r = 124; return w - M.l - M.r + M.t + M.b; }, o);
  const w = css - M.l - M.r, X = (v) => M.l + v * w, Y = (v) => M.t + (1 - v) * w, rad = big ? 4.5 : 2.5, clamp = (v) => Math.min(1, Math.max(0, v));
  // a marked count is a larger dot, larger with more ballots (as on the finder this picture comes from)
  for (const p of pts) { p.px = X(clamp(p.x)); p.py = Y(clamp(p.y)); p.rad = !p.ring ? 0 : big && p.r ? 3 + Math.min(Math.sqrt(p.r.n) / 6, 5) : rad; }
  const plain = pts.filter((p) => !p.ring), marked = pts.filter((p) => p.ring).sort((a, b) => Math.abs(b.z) - Math.abs(a.z)), binned = plain.length > (big ? 150000 : 5000);
  const base = document.createElement("canvas"); base.width = cv.width; base.height = cv.height;
  const c = base.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
  c.fillStyle = PAPER; c.fillRect(0, 0, css, tall);
  if (big) { c.strokeStyle = RULEC; c.lineWidth = 1; for (const v of [0, 0.2, 0.4, 0.6, 0.8, 1]) { c.beginPath(); c.moveTo(X(v) + 0.5, Y(0)); c.lineTo(X(v) + 0.5, Y(1)); c.moveTo(X(0), Y(v) + 0.5); c.lineTo(X(1), Y(v) + 0.5); c.stroke(); } }
  // the usual range (a band, 2 standard deviations each way) and the marking line (dashed), for one size of poll: o.band.se(expected)
  const edge = (k) => { const out = []; for (let i = 0; i <= 200; i++) { const x = i / 200, y = x + k * o.band.se(x); if (y >= -0.001 && y <= 1.001) out.push([X(x), Y(clamp(y))]); } return out; };
  if (big && o.band) {
    c.save(); c.beginPath(); c.rect(X(0), Y(1), w, w); c.clip();
    c.fillStyle = sh(120, 119, 113, DARK ? 0.22 : 0.16); c.beginPath();
    for (let i = 0; i <= 200; i++) { const x = i / 200; c.lineTo(X(x), Y(Math.min(1, x + 2 * o.band.se(x)))); }
    for (let i = 200; i >= 0; i--) { const x = i / 200; c.lineTo(X(x), Y(Math.max(0, x - 2 * o.band.se(x)))); }
    c.closePath(); c.fill(); c.restore();
  }
  if (binned) {      // past 150,000 dots (5,000 on a small picture): how many fall in each small square, as one flat layer
    const n = big ? 110 : 44, cells = new Uint32Array(n * n); let most = 1;
    for (const p of plain) { const k = Math.min(n - 1, Math.floor(clamp(p.y) * n)) * n + Math.min(n - 1, Math.floor(clamp(p.x) * n)); if (++cells[k] > most) most = cells[k]; }
    const top = Math.log(1 + most);
    for (let k = 0; k < n * n; k++) if (cells[k]) { c.fillStyle = sh(110, 109, 104, (0.1 + 0.6 * Math.log(1 + cells[k]) / top).toFixed(3)); c.fillRect(X((k % n) / n), Y((Math.floor(k / n) + 1) / n), w / n + 0.4, w / n + 0.4); }
  } else if (big) {      // round dots in two sizes: close to expected (small and faint), and past the usual range of 2 standard deviations
    const many = plain.length > 20000, tiers = [[], []];
    for (const p of plain) tiers[Math.abs(p.z) >= 2 ? 1 : 0].push(p);
    for (const k of [0, 1]) { const r = k ? 2.1 : many ? 1.3 : 1.7; c.fillStyle = sh(120, 119, 113, k ? (DARK ? 0.6 : 0.46) : many ? (DARK ? 0.24 : 0.14) : plain.length > 3000 ? 0.26 : 0.42); for (const p of tiers[k]) { c.beginPath(); c.arc(p.px, p.py, r, 0, 7); c.fill(); } }
  } else { const d = 1.5; c.fillStyle = sh(110, 109, 104, plain.length > 1500 ? 0.32 : 0.5); for (const p of plain) c.fillRect(p.px - d / 2, p.py - d / 2, d, d); }
  c.strokeStyle = FAINT; c.lineWidth = 1; if (!big) c.strokeRect(X(0) + 0.5, Y(1) + 0.5, w - 1, w - 1);
  if (o.cross) { c.save(); c.strokeStyle = INK2; c.globalAlpha = 0.85; c.lineWidth = big ? 1.3 : 0.9; c.beginPath(); c.moveTo(X(0), Y(0)); c.lineTo(X(1), Y(1)); c.stroke(); c.globalAlpha = 1; c.lineWidth = big ? 1.6 : 1; c.lineCap = "round"; c.setLineDash(big ? [0.5, 4] : [0.5, 3]); c.beginPath(); c.moveTo(X(0), Y(1)); c.lineTo(X(1), Y(0)); c.stroke(); c.restore(); }
  if (big && o.band) { c.save(); c.beginPath(); c.rect(X(0), Y(1), w, w); c.clip(); c.strokeStyle = INK2; c.lineWidth = 1.2; c.setLineDash([6, 4]); for (const k of [FAR, -FAR]) { c.beginPath(); for (const [x, y] of edge(k)) c.lineTo(x, y); c.stroke(); } c.restore(); }
  // The words on the picture itself are written before the marked dots, so that a word never hides a mark: what the dotted
  // line is, along it (a wide picture names its lines in the margin instead), and what the space above and below the solid
  // line means, each in its answer's colour. ("as expected" is written last, in paint(), clear of the marking line's words.)
  if (big && o.cross) {
    const by = (vx, vy) => marked.filter((p) => Math.abs(p.x - vx) < 0.17 && Math.abs(p.y - vy) < 0.17).length, left = by(0.19, 0.81) < by(0.81, 0.19);       // on the half of the dotted line with fewer marks: the lower one unless that is the fuller
    if (!ends) picAlong(c, W.pic_mirror, X(left ? 0.19 : 0.81), Y(left ? 0.81 : 0.19), false);
    picText(c, t("pic_more", {first: picCut(o.first, 22)}), X(0.02), Y(0.56), {size: 11.5, bold: true, fill: VIOLET_T, halo: true, max: w * 0.46});
    picText(c, t("pic_less", {second: picCut(o.second || "", 22)}), X(0.985), Y(0.46), {align: "right", size: 11.5, bold: true, fill: GREEN_T, halo: true, max: w * 0.46});
  }
  // marked: looks swapped is a filled dot, any other kind an open one
  for (const p of marked.slice().reverse()) { c.globalAlpha = p.dim ? 0.18 : 1; c.beginPath(); c.arc(p.px, p.py, p.rad, 0, 2 * Math.PI); c.fillStyle = p.full ? INK : PAPER; c.fill(); c.lineWidth = p.full ? 1.3 : big ? 1.4 : 1; c.strokeStyle = p.full ? PAPER : INK; c.stroke(); }
  c.globalAlpha = 1;
  // the picture's name, cut to fit: the name is cut (a pair of names: each of the two), never the number after it
  const titled = (max, size, bold) => { let s = o.title; c.font = picFont(size, bold); if (o.fit) for (let m = o.name.length - 1; m > 3 && c.measureText(s).width > max; m--) s = o.fit(o.cut ? o.cut(m) : o.name.slice(0, m).trimEnd() + "…"); return s; };
  if (big) {
    for (const v of [0, 0.2, 0.4, 0.6, 0.8, 1]) { picText(c, pct(v), X(v), Y(0) + 6, {align: "center", base: "top", size: 11}); picText(c, pct(v), X(0) - 6, Y(v), {align: "right", size: 11}); }
    c.font = picFont(11.5); picText(c, (o.xlong && c.measureText(o.xlong + " →").width < X(1) - 8 ? o.xlong : o.xname) + " →", X(1), tall - 4, {align: "right", base: "bottom", max: X(1) - 8});
    if (o.title) picText(c, titled(css - 10, 12.5, true), 4, 11, {bold: true, fill: INK, size: 12.5, max: css - 8});      // the panel's name has the top line to itself
    picText(c, "↑ " + o.yname, 4, o.title ? 31 : 11, {max: css - 8, fill: INK});
    if (o.cross) {
      if (ends) {      // each line is named where it leaves the picture, in the margin on the right; names that would touch are moved apart, with a short line to each
        const L = [{y: Y(1), t: [W.pic_end_exp]}, {y: Y(0), t: W.pic_end_swap, bottom: true}], lh = 14, lx = X(1) + 10;
        if (o.band) { const b = 1 - 2 * o.band.se(1), a = 1 - FAR * o.band.se(1); if (b > 0) L.push({y: Y(b), t: [W.pic_end_usual]}); if (a > 0) L.push({y: Y(a), t: [W.pic_end_line]}); }
        for (const d of L) { d.h = d.t.length * lh; d.c = d.bottom ? d.y - d.h / 2 - 4 : d.y; }
        L.sort((p, q) => p.c - q.c);
        for (let i = 1; i < L.length; i++) { const p = L[i - 1]; if (L[i].c - L[i].h / 2 < p.c + p.h / 2 + 3) L[i].c = p.c + p.h / 2 + 3 + L[i].h / 2; }
        for (const d of L) {
          if (Math.abs(d.c - d.y) > 2 || d.bottom) { c.strokeStyle = FAINT; c.lineWidth = 1; c.beginPath(); c.moveTo(X(1) + 3, d.y - 2); c.lineTo(lx - 3, d.bottom ? d.c - d.h / 2 + lh / 2 : d.c); c.stroke(); }
          d.t.forEach((s, i) => picText(c, s, lx, d.c - d.h / 2 + lh / 2 + i * lh, {size: 11.5, fill: INK, max: css - lx - 2}));
        }
      }
    }
    for (const x of o.names || []) picText(c, x.name, X(clamp(x.x)), Y(clamp(x.y)), {align: "center", bold: true, fill: INK, halo: true, max: 130});
    // a card number is written beside its ring, clear of the ring drawn round the poll in focus: to the right, or where that sits
    // on another number or another ring, to the left, above or below; where none of the four is free it is left out
    const said = [];
    if (o.nums) for (const p of marked) { const num = o.nums.get(p.u * S.T.Q + p.j); if (num == null) continue; const wd = 3 + 6.5 * String(num).length, out = p.rad + 6;
      for (const [x0, y] of [[p.px + out, p.py], [p.px - out - wd, p.py], [p.px - wd / 2, p.py - out - 5], [p.px - wd / 2, p.py + out + 5]]) { const x1 = x0 + wd;
        if (x0 < X(0) + 1 || x1 > X(1) - 1 || y < Y(1) + 6 || y > Y(0) - 6) continue;
        if (said.some((q) => x0 < q.x1 && x1 > q.x0 && Math.abs(y - q.y) < 11) || marked.some((q) => q !== p && q.px > x0 - q.rad - 1 && q.px < x1 + q.rad + 1 && Math.abs(q.py - y) < q.rad + 6)) continue;
        said.push({x0, x1, y}); picText(c, num, x0 + 1, y, {size: 10, bold: true, fill: INK, halo: true}); break; } }
  } else {             // a small picture has only its name; where that is too long the name is cut, never the number after it
    if (o.over) picText(c, o.over, M.l + 2, 9, {size: 10, max: css - 6});
    const some = marked.some((p) => !p.dim);
    picText(c, titled(css - 6, 10.5, some), M.l + 2, o.over ? 21 : 9, {size: 10.5, bold: some, fill: some ? INK : INK2, max: css - 6});
  }
  // over the picture: the poll in focus, and the count under the pointer or the keyboard
  let hot = null, cur = null, mineU = -2, mine = [];
  const mineOf = (u) => { if (u !== mineU) { mineU = u; mine = u >= 0 ? pts.filter((p) => p.u === u) : []; } return mine; };
  const circle = (p, strong) => { g.beginPath(); g.arc(p.px, p.py, (p.ring ? p.rad : rad) + (big ? 4.5 : 2.5), 0, 2 * Math.PI); g.strokeStyle = paperA(0.9); g.lineWidth = strong ? 5 : 4; g.stroke(); g.strokeStyle = INK; g.lineWidth = strong ? 2.2 : 1.2; g.stroke();
    if (!p.ring) { g.beginPath(); g.arc(p.px, p.py, big ? 2.2 : 1.4, 0, 2 * Math.PI); g.fillStyle = INK; g.fill(); } };
  // a count's own marking line: how far from expected it may sit, up and down, before it is marked
  const range = (p) => { const r = p.r, yOf = (k) => Y(clamp(r.pred + k * r.sd)), x = p.px, s = t("pic_far_at", {far: FAR}), past = r.share > r.pred ? FAR : -FAR, side = x < X(0.7);
    g.font = picFont(10.5); const tw = g.measureText(s).width; let at = null;
    // its words go beside the end the count went past, or the other end where that one is off the picture
    const clear = (lx, ly) => lx > X(0) + 2 && lx + tw < X(1) - 2 && ly > Y(1) + 22 && ly < Y(0) - 22;
    for (const k of [past, -past]) for (const right of [side, !side]) { const lx = right ? x + 11 : x - 11 - tw, ly = yOf(k); if (!at && clear(lx, ly)) at = [lx, ly]; }
    if (!at) at = [side ? x + 11 : x - 11 - tw, yOf(past)];
    g.strokeStyle = INK; g.lineWidth = 1.2; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, yOf(-FAR)); g.lineTo(x, yOf(FAR)); g.stroke(); g.setLineDash([]);
    for (const k of [-FAR, FAR]) { g.beginPath(); g.moveTo(x - 7, yOf(k)); g.lineTo(x + 7, yOf(k)); g.stroke(); }
    if (lines.length || ends) return;                    // a second marking line (the count under the pointer) is not named again; nor is any where the margin names the marking line
    picText(g, s, at[0], at[1], {size: 10.5, fill: INK, halo: true}); lines.push({x0: at[0], x1: at[0] + tw, y: at[1]}); };
  let lines = [];
  const paint = () => {
    g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(base, 0, 0); g.setTransform(dpr, 0, 0, dpr, 0, 0); lines = [];
    const u = o.focus ? o.focus() : -1, own = mineOf(u >= 0 ? u : -1);
    const far1 = own.reduce((a, p) => (p.r && (!a || Math.abs(p.z) > Math.abs(a.z)) ? p : a), null);      // one marking line, at its furthest count
    if (big && o.cross && far1) range(far1);
    for (const p of own) circle(p, true);
    if (hot && !own.includes(hot)) { if (big && o.cross && hot.r) range(hot); circle(hot, false); }
    if (big && o.cross && !ends) { const ax = X(0.81) - 6, ay = Y(0.81) - 6, v = lines.some((b) => b.x0 < ax + 38 && b.x1 > ax - 38 && Math.abs(b.y - ay) < 40) ? 0.3 : 0.81; picAlong(g, W.pic_as_exp, X(v), Y(v), true); }
    if (cur) { g.strokeStyle = BLUE; g.lineWidth = 2; g.strokeRect(cur.px - rad - 7, cur.py - rad - 7, 2 * rad + 14, 2 * rad + 14); }
    cv._view.focus = own.map((p) => ({u: p.u, j: p.j, ring: !!p.ring}));
  };
  cv._view = {points: pts.length, rings: marked.length, full: marked.filter((p) => p.full).length, binned, far: FAR, focus: [], ends, band: o.band ? o.band.n : null};
  cv._repin = paint;
  cv._hot = (u, j) => { hot = u >= 0 ? pts.find((p) => p.u === u && (j == null || p.j === j) && !p.dim) || null : null; paint(); };
  cv._at = (u, j) => { const p = pts.find((q) => q.u === u && (j == null || q.j === j)), rc = cv.getBoundingClientRect(); return p ? {clientX: rc.left + p.px * rc.width / css, clientY: rc.top + p.py * rc.height / tall} : null; };
  paint();
  if (stat) return cv;
  cv.setAttribute("role", "img"); cv.setAttribute("aria-label", o.aria || o.title || "");
  if (o.whole) {      // a small picture: a click, or Enter, makes it the large one
    cv.tabIndex = 0; cv.classList.add("onpoll");
    cv.addEventListener("click", () => o.whole());
    cv.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); o.whole(); } });
    cv.addEventListener("mousemove", (ev) => tipAt(ev, o.hint || o.title)); cv.addEventListener("mouseleave", () => tipAt());
    return cv;
  }
  // which dot is under the pointer: looked up in a grid of squares, so a large file is not searched from end to end
  const CELL = 24, grid = new Map();
  for (const p of binned ? marked : pts) { if (p.dim) continue; const k = Math.floor(p.px / CELL) * 4096 + Math.floor(p.py / CELL); let a = grid.get(k); if (!a) grid.set(k, a = []); a.push(p); }
  const near = (ev) => { const rc = cv.getBoundingClientRect(), x = (ev.clientX - rc.left) * css / rc.width, y = (ev.clientY - rc.top) * tall / rc.height, gx = Math.floor(x / CELL), gy = Math.floor(y / CELL); let best = null, bd = 150;
    for (let i = gx - 1; i <= gx + 1; i++) for (let k = gy - 1; k <= gy + 1; k++) for (const p of grid.get(i * 4096 + k) || []) { const d = (p.px - x) ** 2 + (p.py - y) ** 2 - (p.ring ? 60 : 0); if (d < bd) { bd = d; best = p; } }
    return best; };
  const setHot = (p, ev) => { if (p !== hot) { hot = p; paint(); cv.classList.toggle("onpoll", !!p); } if (ev) { if (p) tipAt(ev, ...o.tip(p)); else tipAt(); } };
  cv.addEventListener("mousemove", (ev) => setHot(near(ev), ev));
  cv.addEventListener("mouseleave", () => { setHot(null); tipAt(); });
  cv.addEventListener("click", (ev) => { const p = near(ev); tipAt(); if (p) o.pick(p, ev); });
  const live = marked.filter((p) => !p.dim);
  picKeys(cv, live, (i) => { cur = i >= 0 ? live[i] : null; hot = cur; paint(); if (cur) tipAt(cv._at(cur.u, cur.j), ...o.tip(cur)); else tipAt(); });
  return cv;
}
const key = (...items) => el("div", {class: "key"}, ...items.filter(Boolean).map((it) => (it.nodeType ? it : el("span", {}, it[0] ? el("i", {class: "sw " + it[0]}) : null, it[1]))));
/* A distance in standard deviations, never rounded up across the marking line: 5.97 is shown as 5.9, not 6.0. */
const zText = (z) => (Math.floor(Math.abs(z) * 10) / 10).toFixed(1);
/* One panel of Picture B: every checked count of one question (o.q), or of all of them together (o.q < 0). Across: what is
   expected for the count. Up: what is in the file. A count on the solid line is as expected; a swapped count lands on the dotted one.
   o: {q, list: those counts where the caller has them sorted out already, size, big, print, focus(), whole(), nums}. -> the canvas */
function predictionChart(host, o) {
  o = o || {};
  return picLight(o, () => {
    const q = o.q != null && o.q >= 0 ? o.q : -1, list = o.list || S.R.counts.filter((r) => q < 0 || r.j === q), first = q >= 0 ? optName(q, 0) : FIRST();
    const pts = list.map((r) => ({x: r.pred, y: r.share, u: r.u, j: r.j, z: r.z, r, ring: r.far, full: r.far && r.kind === "swapped", dim: r.far && !picOn(r)}));
    const n = pts.filter((p) => p.ring).length, nk = pts.filter((p) => p.ring && !p.dim).length, big = o.big !== false, full = q < 0 ? W.pic_together : qshort(q), hd = picHead();
    // A pair of names (the other kinds of vote): both names always show, each cut no more than it must be. Large: "A · B", with
    // the contest in front where the pairs are not all of one contest. Small: A on one line and B on the next; or, where
    // the contest has to be said, the contest on one line and "A · B" on the next.
    const pair = !!S.T.K && q >= 0, pre = pair && !S.T.pairs.every((x) => x.c === S.T.pairs[0].c) ? S.T.K.contests[S.T.pairs[q].c].label + ": " : "", pa = pair ? optName(q, 0) : "", pb = pair ? optName(q, 1) : "";
    const head = pair || big || q < 0 ? 0 : hd.head ? hd.head.length : hd.two ? full.indexOf(": ") + 2 : 0, name = pair ? (big ? pre + pa + " · " + pb : pre ? pa + " · " + pb : pb) : full.slice(head), over = pair ? (big ? "" : pre ? pre.slice(0, -2) : pa) : !big && q >= 0 && hd.two ? full.slice(0, head - 2) : "";
    const lead = big ? pre : "", cut = pair && (big || pre) ? (m) => { let na = pa.length, nb = pb.length; while (lead.length + na + nb + 3 > m && (na > 3 || nb > 3)) { if (na >= nb && na > 3) na--; else nb--; } return lead + picCut(pa, na) + " · " + picCut(pb, nb); } : null;
    const fit = (s) => (nk ? t(big || (!pair && (o.size || 0) >= 130) ? "pic_row" : "pic_row_short", {q: s, n: fmt(nk)}) : s);      // the number in the name: the marked counts the page's filter keeps
    const names = [];                                   // all together: each question's name where its counts sit
    if (q < 0) { const at = new Map(); for (const r of list) { let a = at.get(r.j); if (!a) at.set(r.j, a = [0, 0, 0]); a[0] += r.pred; a[1] += r.share; a[2]++; } if (at.size <= 14) for (const [j, a] of at) names.push({name: qshort(j), x: a[0] / a[2], y: a[1] / a[2]});
      if (names.some((a, i) => names.some((b, k) => k > i && Math.abs(a.x - b.x) < 0.14 && Math.abs(a.y - b.y) < 0.06))) names.length = 0; }
    const second = q >= 0 ? optName(q, 1) : SECOND(), band = big ? picBand(list, q < 0) : null;
    const cv = picPanel(host, pts, {size: o.size || 440, big, title: big ? null : fit(name), name, fit, cut, over, hint: fit(pair ? pre + pa + " · " + pb : full), cross: true, first, second, band, names, nums: big ? o.nums : null,
      xname: t("pic_axis_exp", {first}), xlong: t("pic_axis_exp_long", {first}), yname: t("pic_axis", {first}), tip: (p) => picTip(p.r), pick: (p, ev) => picPick(p.u, ev, p.j), whole: o.whole, print: o.print,
      focus: o.focus || (() => (o.print ? -1 : S.pin)), aria: t(o.whole ? "pic_aria_small" : "pic_aria", {title: W.ex_chart_h + ", " + (q < 0 ? name : qname(q)), n: fmt(n)})});
    cv._chart = {q, counts: pts.length, marked: n, kept: nk, band, near: (u, j) => { const at = cv._at(u, j); return at ? {x: at.clientX, y: at.clientY} : null; }};
    return cv;
  });
}
/* The usual range and the marking line can be drawn for one size of poll only, because one standard deviation is a different
   number of points for every count: it is sqrt(a + c * p * (1 - p) / n), with a and c measured for the count's group. Take the
   group most of these counts are in, work its a and c back out of the counts' own standard deviations, and use the middle
   number of ballots. several: the counts are of more than one question. -> {n, q: the one question the group is of, or -1,
   se(expected) -> one standard deviation, as a share}, or null where the counts' own numbers are not given back. */
function picBand(list, several) {
  const by = new Map(), cl = (x) => Math.min(0.98, Math.max(0.02, x));
  for (const r of list) { let a = by.get(r.grp); if (!a) by.set(r.grp, a = []); a.push(r); }
  let top = null;
  for (const a of by.values()) if (!top || a.length > top.length) top = a;
  if (!top || top.length < 20) return null;
  let sx = 0, sy = 0, sxx = 0, sxy = 0; const m = top.length;
  for (const r of top) { const p = cl(r.pred), x = p * (1 - p) / r.n, y = r.sd * r.sd; sx += x; sy += y; sxx += x * x; sxy += x * y; }
  const den = m * sxx - sx * sx, c = den > 0 ? (m * sxy - sx * sy) / den : 0, a = (sy - c * sx) / m, sd = (p, n) => Math.sqrt(Math.max(0, a + c * cl(p) * (1 - cl(p)) / n));
  for (const r of [top[0], top[m >> 1], top[m - 1]]) if (!(Math.abs(sd(r.pred, r.n) - r.sd) < 1e-4)) return null;
  const ns = top.map((r) => r.n).sort((x, y) => x - y), n = ns[m >> 1];
  return {n, q: several && top.every((r) => r.j === top[0].j) ? top[0].j : -1, se: (x) => sd(x, n)};
}
function qSelect(value, onchange, extra) {
  const s = el("select", {onchange: (e) => onchange(Number(e.target.value))}, ...(extra || []).map(([v, name]) => el("option", {value: v}, name)), ...S.T.questions.map((_, j) => el("option", {value: j}, qname(j))));
  s.value = value;
  return s;
}

// ---------- the pictures section: the explorer ("Expected against in the file"), then, closed, one line or question against another.
//            Every control here draws this section again and nothing else; the marking line (setFar) checks again and moves the whole page.
const redo = { pictures: () => redraw(["pictures"]), map: () => redraw(["map"]), polls: () => redraw(["polls"]) };
/* The marking line: how far from expected a count must sit to be marked. Moving it checks the file again (setFar). */
function picFarRow() {
  const out = el("b", {id: "far-out"}, t("pic_far_at", {far: FAR}));
  const r = el("input", {type: "range", id: "far", min: 3, max: 12, step: 0.5, value: FAR, "aria-label": t("pic_far", {far: FAR}), oninput: (e) => { out.textContent = t("pic_far_at", {far: Number(e.target.value)}); e.target.setAttribute("aria-label", t("pic_far", {far: Number(e.target.value)})); }, onchange: (e) => setFar(Number(e.target.value))});
  return el("span", {class: "picfar onscreen"}, r, out, FAR !== Checks.FAR ? el("button", {class: "small", id: "far-reset", onclick: () => setFar(Checks.FAR)}, t("ch_line_reset", {far: Checks.FAR})) : null);
}
/* The explorer, "Expected against in the file": every checked count as one dot, all the questions together unless one is
   picked. It is the finder of the referendum site, for any file. o: {print, width, focus: a poll or -1, q: one question}.
   -> its box, or null where nothing was checked. */
/* How large the picture is in a room `wide` across: its square of dots no taller than the window leaves, and never over 520. */
function picChartSize(wide, stat) {
  const room = stat ? 420 : Math.max(300, Math.min(520, window.innerHeight - barHeight() - 262)), size = Math.min(wide, room + 170), plot = size - 46 - (size >= 540 ? 124 : 14);
  return {size, tall: plot + 68};
}
function chartPart(host, o) {
  o = o || {};
  if (!S.R) return null;
  const {T} = S, Q = T.Q, stat = !!o.print, byJ = Array.from({length: Q}, () => []), nm = new Int32Array(Q), nk = new Int32Array(Q);      // nk: of a question's marked counts, those the page's filter keeps (what the words count)
  for (const r of S.R.counts) { byJ[r.j].push(r); if (r.far) { nm[r.j]++; if (picOn(r)) nk[r.j]++; } }
  const shown = [...Array(Q).keys()].filter((j) => byJ[j].length), has = (j) => j >= 0 && j < Q && byJ[j].length > 0;
  if (!shown.length) return null;
  const box = el("div", {class: "picb", id: stat ? null : "pic-b"}), focusOf = () => (o.focus != null ? o.focus : stat ? -1 : S.pin);
  add(picInto(host, o), box);
  let q = -1;
  const fill = () => picLight(o, () => {
    q = shown.length === 1 ? shown[0] : o.q != null ? (has(o.q) ? o.q : -1) : !stat && has(S.chartQ) ? S.chartQ : -1;
    const list = q < 0 ? S.R.counts : byJ[q], wide = o.width || box.clientWidth || 720, had = !stat && box.contains(document.activeElement) && document.activeElement.tagName === "CANVAS";
    box.style.minHeight = box.offsetHeight ? box.offsetHeight + "px" : "";
    box.replaceChildren();
    const pickQ = (v) => { S.chartQ = Number(v); fill(); }, focusKey = el("span", {class: "picfocuskey"}), bigHost = el("div", {class: "chartpic"});
    // a button for each question where they fit in a row or two; otherwise a menu
    const few = shown.length <= 14 && shown.reduce((n, j) => n + Math.min(26, qshort(j).length) + 3, 0) <= 110;
    const chips = stat || shown.length < 2 ? null : few ? picks("chart-q", "q", [[-1, W.pic_all, W.pic_together], ...shown.map((j) => [j, picCut(qshort(j), 26), qname(j)])], q, pickQ) : qSelect(q, pickQ, [[-1, W.pic_together]]);
    if (chips && chips.tagName === "SELECT") chips.id = "chart-q";
    add(box, el("h3", {class: "pich"}, W.ex_chart_h),
      stat ? null : el("div", {class: "ctl"}, chips ? ctlRow(W.ex_chart_q, chips) : null, ctlRow(W.pic_far_cap, picFarRow())),
      el("div", {class: "key"}, el("span", {}, el("i", {class: "sw pt1"}), W.pic_k_close), el("span", {}, el("i", {class: "sw pt2"}), W.pic_k_past),
        ...key(...picKindKey(list.filter((r) => r.far && picOn(r)))).childNodes, el("span", {class: "picbandkey"}, el("i", {class: "sw band"}), W.pic_k_band), el("span", {class: "picbandkey"}, el("i", {class: "sw ldash"}), W.pic_k_line2)),
      bigHost, el("div", {class: "key picfocusrow"}, focusKey), el("p", {class: "note picbandnote"}));
    const cv = predictionChart(bigHost, {q, list, size: picChartSize(wide, stat).size, big: true, print: stat, focus: focusOf, nums: picNums()}), band = cv._chart.band;
    for (const k of box.querySelectorAll(".picbandkey")) k.hidden = !band;
    const note = box.querySelector(".picbandnote");
    if (band) note.textContent = t(stat ? "pic_band_note_paper" : "pic_band_note", {n: fmt(band.n), q: band.q >= 0 ? t("pic_band_on", {q: qshort(band.q)}) : ""}); else note.remove();
    const repin = cv._repin; cv._repin = () => { repin(); picFocusKey(focusKey, focusOf(), "picfocus"); }; cv._repin();
    if (had) cv.focus({preventScroll: true});            // the keyboard was on the picture when it changed question: it stays there
    box.style.minHeight = "";
    const marks = q < 0 ? S.R.marked.length : nm[q];
    box._view = {q, together: q < 0, rings: cv._view.rings, marks, kept: q < 0 ? S.R.marked.filter(picOn).length : nk[q], band: band ? band.n : null};
    /* Does the picture hold what the check holds? One marked dot for each marked count of what it shows. -> what is wrong, if anything */
    box._check = () => (cv._view.rings !== marks ? [`marks ${marks}, marked dots ${cv._view.rings}`] : []);
    { const p = stat ? null : $("pic-pile"); if (p && p._fill && p._q !== q) p._fill(); }      // the pile-up under it shows the same question
  });
  /* The poll in focus changed. With one question picked, the picture follows the poll to its question. -> was it drawn again? */
  box._follow = () => { if (stat || q < 0) return false; const u = focusOf(), fq = u >= 0 && u < T.U ? picQOf(u) : -1; if (!has(fq) || fq === q) return false; S.chartQ = fq; fill(); return true; };
  fill();
  return box;
}

// ---------- the swap pile-up: every count on one line, from "as expected" to "its two numbers swapped"
/* Where a count sits on that line: 0 as expected, 1 with its two numbers swapped, (share - expected) / (1 - 2 * expected).
   Only the counts where a swap would land past the marking line are placed (as expected and swapped are at least FAR standard
   deviations apart), since for the others the two ends of the line are too close together to tell apart. This is a wider net
   than the "Checked" bar's "a swap would stand out" (FAR + NEAR, and the poll's ballots as usual): with that one, a third of the
   counts marked "Looks swapped" were missing from the picture. The cut moves with the marking line. */
const PILE = {lo: -0.6, hi: 1.6, bin: 0.02, half: 8}, PILE_ROOM = 373;      // PILE_ROOM: how tall the part is on the page (picsRoom)
const pileSeen = (r) => r.zrev >= FAR;
const pileAt = (r) => Math.min(PILE.hi, Math.max(PILE.lo, (r.share - r.pred) / (1 - 2 * r.pred)));
/* The picture: a bar for every 2 hundredths of the line (PILE.bin; a bar is centred on its place, so "as expected" and
   "swapped" are each the middle of one), as tall as the counts that sit there (the whole file at one scale, so a few dozen
   swapped counts beside tens of thousands of others cannot be seen in it), and a zoom of the 17 bars round the pointer
   (PILE.half each way), the same bars drawn to the tallest of them: each count a square where they fit, bars where they do not. Marked counts are
   dark (filled: looks swapped; open: any other kind). An arrow stands where swapped counts would land. The zoom follows the
   pointer (a finger; the left and right arrow keys) along the line and stays where it was left; a count in the zoom can be
   pointed at and clicked. It goes to the count in focus when the poll in focus changes. It shows the question the explorer
   above it shows. o: {print, width, focus}. -> its box, or null where no count can be placed. */
function pilePart(host, o) {
  o = o || {};
  if (!S.R || !S.R.counts.some(pileSeen)) return null;
  const stat = !!o.print, box = el("div", {class: "picb pile", id: stat ? null : "pic-pile"}), focusOf = () => (o.focus != null ? o.focus : stat ? -1 : S.pin);
  add(picInto(host, o), box);
  let at = null, seenU = -2, seenJ = -2;                 // the middle of the zoom, and the count in focus it last went to: both outlive a redraw
  const fill = () => picLight(o, () => {
    const b = stat ? null : $("pic-b"), q = b && b._view ? b._view.q : -1, T = S.T;
    const every = q < 0 ? S.R.counts : S.R.counts.filter((r) => r.j === q), list = every.filter(pileSeen);
    const pts = list.map((r) => ({r, u: r.u, j: r.j, f: pileAt(r), k: 0, mark: !!r.far, full: !!r.far && r.kind === "swapped", dim: !!r.far && !picOn(r)})).sort((p, k) => p.f - k.f || k.full - p.full || k.mark - p.mark);
    for (const p of pts) p.k = Math.round(p.f / PILE.bin);          // its bar: the same one in the whole picture and in the zoom
    const had = !stat && box.contains(document.activeElement) && document.activeElement.tagName === "CANVAS";
    box.style.minHeight = box.offsetHeight ? box.offsetHeight + "px" : "";
    box.replaceChildren();
    const host2 = el("div", {class: "chartpic"}), status = el("p", {class: "pilestatus", role: "status"}), wide = Math.min(o.width || box.clientWidth || 720, 690);
    add(box, el("h3", {class: "pich"}, W.pile_h),
      key(["pilesq", W.pile_k], ...picKindKey(list.filter((r) => r.far && picOn(r)))),
      host2, status,
      el("p", {class: "note pilenote"}, t("pile_shown", {n: fmt(list.length)}), every.length > list.length ? " · " + t("pile_hidden", {n: fmt(every.length - list.length)}) : ""));
    const M = {l: 46, r: 14, t: 26, b: 34}, {cv, g, w: css, h: tall, dpr} = picCanvas(host2, wide, () => (stat ? 226 : 270), o);
    cv.classList.add("pilecv");
    const w = css - M.l - M.r, Y0 = tall - M.b, span = PILE.hi - PILE.lo, X = (f) => M.l + (f - PILE.lo) / span * w, F = (x) => PILE.lo + (x - M.l) / w * span;
    // the whole file: how many counts in each bar
    const K0 = Math.round(PILE.lo / PILE.bin), K1 = Math.round(PILE.hi / PILE.bin), nb = K1 - K0 + 1, bins = new Uint32Array(nb), BW = w / (nb - 1); let most = 1;
    for (const p of pts) if (++bins[p.k - K0] > most) most = bins[p.k - K0];
    const base = document.createElement("canvas"); base.width = cv.width; base.height = cv.height;
    const c = base.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.fillStyle = PAPER; c.fillRect(0, 0, css, tall);
    c.strokeStyle = RULEC; c.lineWidth = 1; c.beginPath(); c.moveTo(X(PILE.lo), M.t + 0.5); c.lineTo(X(PILE.hi), M.t + 0.5); c.stroke();
    c.fillStyle = sh(120, 119, 113, DARK ? 0.75 : 0.62);
    for (let k = 0; k < nb; k++) if (bins[k]) { const h = Math.max(1, bins[k] / most * (Y0 - M.t)), x0 = X((K0 + k) * PILE.bin) - BW / 2; c.fillRect(x0 + 0.5, Y0 - h, Math.max(1, BW - 1), h); }
    c.strokeStyle = FAINT; c.beginPath(); c.moveTo(X(PILE.lo), Y0 + 0.5); c.lineTo(X(PILE.hi), Y0 + 0.5); c.stroke();
    c.strokeStyle = INK2; for (const v of [-0.5, 0, 0.5, 1, 1.5]) { const long = v === 0 || v === 1; c.beginPath(); c.moveTo(Math.round(X(v)) + 0.5, Y0); c.lineTo(Math.round(X(v)) + 0.5, Y0 + (long ? 6 : 3)); c.stroke(); }
    picText(c, W.pic_end_exp, X(0), Y0 + 17, {align: "center", size: 11, fill: INK}); picText(c, W.pile_x1, X(1), Y0 + 17, {align: "center", size: 11, fill: INK});
    picText(c, W.pile_y, M.l - 38, 10, {size: 10.5}); picText(c, fmt(most), M.l - 6, M.t + 1, {align: "right", size: 10.5}); picText(c, "0", M.l - 6, Y0, {align: "right", size: 10.5});
    // the zoom's box: over the empty right of the picture, clear of the bars round "as expected"
    const I = {x0: Math.round(X(0.47)), x1: css - M.r, y0: M.t + 8, y1: Y0 - 66}, IP = {x0: I.x0 + 34, x1: I.x1 - 8, y0: I.y0 + 22, y1: I.y1 - 8}, iw = IP.x1 - IP.x0, ih = IP.y1 - IP.y0;
    // where swapped counts would land: an arrow down to the line, under the zoom's box
    const arrow = (c) => { const x = Math.round(X(1)) + 0.5, y1 = Y0 - 5, y0 = Y0 - 41; c.font = picFont(11, true); picText(c, W.pile_arrow, Math.min(x, css - M.r - 2 - c.measureText(W.pile_arrow).width / 2), Y0 - 51, {align: "center", size: 11, bold: true, fill: INK, halo: true});
      c.strokeStyle = INK; c.fillStyle = INK; c.lineWidth = 1.6; c.beginPath(); c.moveTo(x, y0); c.lineTo(x, y1 - 4); c.stroke(); c.beginPath(); c.moveTo(x, y1); c.lineTo(x - 4.5, y1 - 8); c.lineTo(x + 4.5, y1 - 8); c.closePath(); c.fill(); };
    const lo = (k) => { let a = 0, z = pts.length; while (a < z) { const m = (a + z) >> 1; if (pts[m].k < k) a = m + 1; else z = m; } return a; };       // the first count in bar k or after it
    const NH = PILE.half, clampAt = (f) => Math.min(K1 - NH, Math.max(K0 + NH, Math.round(f / PILE.bin))) * PILE.bin;      // the zoom moves a bar at a time, so no bar is cut by its edge
    const goFocus = (force) => {                         // the count in focus: the zoom goes to it, once for each change of focus
      const u = focusOf(), j = u >= 0 && u < T.U ? picQOf(u) : -1;
      if (!force && u === seenU && j === seenJ) return;
      seenU = u; seenJ = j;
      const own = u >= 0 ? pts.filter((p) => p.u === u) : [], p = own.find((k) => k.j === j) || own.filter((k) => k.mark).sort((x, y) => Math.abs(y.r.z) - Math.abs(x.r.z))[0];
      if (p) at = clampAt(p.f);
    };
    if (stat) at = 1; else { if (at == null) { at = 1; goFocus(true); } else goFocus(false); }
    let hot = null, units = [], zoom = null;
    const paint = () => {
      g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(base, 0, 0); g.setTransform(dpr, 0, 0, dpr, 0, 0);
      const ak = Math.round(at / PILE.bin), f0 = (ak - NH - 0.5) * PILE.bin, f1 = (ak + NH + 0.5) * PILE.bin, inside = pts.slice(lo(ak - NH), lo(ak + NH + 1)), u = focusOf();
      // the part of the line the zoom shows, and the two lines that tie it to the zoom's box
      const bx0 = X(f0), bx1 = X(f1), under = bx1 > I.x0 - 6, by0 = under ? Y0 - 26 : M.t + 1;
      g.fillStyle = sh(120, 119, 113, 0.1); g.fillRect(bx0, by0, bx1 - bx0, Y0 - by0);
      g.strokeStyle = INK2; g.lineWidth = 1; g.strokeRect(Math.round(bx0) + 0.5, Math.round(by0) + 0.5, Math.round(bx1 - bx0), Math.round(Y0 - by0));
      g.strokeStyle = FAINT; g.beginPath();
      if (under) { g.moveTo(bx0, by0); g.lineTo(I.x0, I.y1); g.moveTo(bx1, by0); g.lineTo(I.x1, I.y1); } else { g.moveTo(bx1, by0); g.lineTo(I.x0, I.y0); g.moveTo(bx1, Y0); g.lineTo(I.x0, I.y1); }
      g.stroke();
      arrow(g);
      g.fillStyle = PAPER; g.fillRect(I.x0, I.y0, I.x1 - I.x0, I.y1 - I.y0); g.strokeStyle = INK2; g.lineWidth = 1; g.strokeRect(I.x0 + 0.5, I.y0 + 0.5, I.x1 - I.x0 - 1, I.y1 - I.y0 - 1);
      // the zoom: the same bars, to the tallest of them
      const nf = 2 * NH + 1, cols = new Map(); let top = 0;
      for (const p of inside) { const k = p.k; let a = cols.get(k); if (!a) cols.set(k, a = []); a.push(p); if (a.length > top) top = a.length; }
      const IX = (f) => IP.x0 + (f - f0) / (f1 - f0) * iw, bw = iw / nf, colX = (k) => IP.x0 + (k - (ak - NH)) * bw, side = Math.min(13, Math.floor(bw) - 1, top ? Math.floor(ih / top) : 13), each = side >= 6;
      g.save(); g.beginPath(); g.rect(IP.x0 - 1, I.y0 + 1, iw + 2, I.y1 - I.y0 - 2); g.clip();
      units = [];
      for (const [k, a] of cols) {
        const x = colX(k);
        a.sort((p, q) => q.full - p.full || q.mark - p.mark);      // in a bar the marked counts sit lowest, the ones that look swapped first
        if (each) a.forEach((p, n) => { const s = side - 1, ux = x + (bw - s) / 2, uy = IP.y1 - (n + 1) * side; units.push({p, x: ux, y: uy, s});
          g.globalAlpha = p.dim ? 0.25 : 1;
          if (!p.mark) { g.fillStyle = sh(120, 119, 113, DARK ? 0.7 : 0.55); g.fillRect(ux, uy, s, s); }
          else if (p.full) { g.fillStyle = INK; g.fillRect(ux, uy, s, s); }
          else { g.fillStyle = PAPER; g.fillRect(ux, uy, s, s); g.strokeStyle = INK; g.lineWidth = 1.2; g.strokeRect(ux + 0.6, uy + 0.6, s - 1.2, s - 1.2); }
          g.globalAlpha = 1; });
        else { const nFull = a.filter((p) => p.full).length, nOpen = a.filter((p) => p.mark && !p.full).length, hOf = (n) => n / top * ih, bx = x + 0.5, ww = Math.max(1, bw - 1); let y = IP.y1;
          units.push({p: a.find((p) => p.mark && !p.dim) || a[0], x: bx, y: IP.y1 - hOf(a.length), s: ww, h: hOf(a.length)});
          if (nFull) { const h = Math.max(1.5, hOf(nFull)); g.fillStyle = INK; g.fillRect(bx, y - h, ww, h); y -= h; }
          if (nOpen) { const h = Math.max(1.5, hOf(nOpen)); g.fillStyle = PAPER; g.fillRect(bx, y - h, ww, h); g.strokeStyle = INK; g.lineWidth = 1; g.strokeRect(bx + 0.5, y - h + 0.5, ww - 1, h - 1); y -= h; }
          const rest = a.length - nFull - nOpen; if (rest) { g.fillStyle = sh(120, 119, 113, DARK ? 0.7 : 0.55); g.fillRect(bx, IP.y1 - hOf(a.length), ww, Math.max(0, y - (IP.y1 - hOf(a.length)))); } }
      }
      // "as expected" and "swapped", where the zoom holds them
      for (const v of [0, 1]) if (v > f0 && v < f1) { g.strokeStyle = INK2; g.lineWidth = 1; g.setLineDash([2, 3]); g.beginPath(); g.moveTo(Math.round(IX(v)) + 0.5, IP.y0 - 4); g.lineTo(Math.round(IX(v)) + 0.5, IP.y1); g.stroke(); g.setLineDash([]); }
      g.restore();
      g.strokeStyle = FAINT; g.lineWidth = 1; g.beginPath(); g.moveTo(IP.x0, IP.y1 + 0.5); g.lineTo(IP.x1, IP.y1 + 0.5); g.stroke();
      const nIn = inside.length, nMark = inside.filter((p) => p.mark).length, words = nMark ? t("pile_zoom_m", {n: tn("count", nIn), m: fmt(nMark)}) : t("pile_zoom", {n: tn("count", nIn)});
      g.font = picFont(10.5, true);                    // in a narrow zoom the words are the number of counts alone
      picText(g, g.measureText(words).width > I.x1 - I.x0 - 16 ? t("pile_zoom", {n: tn("count", nIn)}) : words, I.x0 + 8, I.y0 + 11, {size: 10.5, bold: true, fill: INK, max: I.x1 - I.x0 - 16});
      if (top) { const ty = each ? IP.y1 - top * side : IP.y0; g.strokeStyle = FAINT; g.beginPath(); g.moveTo(IP.x0 - 3, Math.round(ty) + 0.5); g.lineTo(IP.x0, Math.round(ty) + 0.5); g.stroke(); picText(g, fmt(top), IP.x0 - 5, ty, {align: "right", size: 10}); if (ty < IP.y1 - 11) picText(g, "0", IP.x0 - 5, IP.y1, {align: "right", size: 10}); }
      // the poll in focus: a ring on the line for each of its counts, and round each of them in the zoom
      const ring = (x, y, r, strong) => { g.beginPath(); g.arc(x, y, r, 0, 2 * Math.PI); g.strokeStyle = paperA(0.9); g.lineWidth = strong ? 5 : 4; g.stroke(); g.strokeStyle = INK; g.lineWidth = strong ? 2.2 : 1.2; g.stroke(); };
      const fj = u >= 0 && u < T.U ? picQOf(u) : -1, mine = u >= 0 ? pts.filter((p) => p.u === u && (p.mark || p.j === fj)) : [];      // its marked counts, and the count the page has in focus
      for (const p of mine) { ring(X(p.f), Y0, 5.5, true); g.beginPath(); g.arc(X(p.f), Y0, 1.8, 0, 2 * Math.PI); g.fillStyle = INK; g.fill(); }
      for (const p of mine) { if (p.k < ak - NH || p.k > ak + NH) continue; const un = each ? units.find((k) => k.p === p) : null; if (un) ring(un.x + un.s / 2, un.y + un.s / 2, un.s / 2 + 3.5, true); else ring(colX(p.k) + bw / 2, IP.y1, 5, true); }
      if (hot) { const un = units.find((k) => k.p === hot); if (un) ring(un.x + un.s / 2, each ? un.y + un.s / 2 : un.y, each ? un.s / 2 + 3.5 : 5, false); }
      zoom = {at, n: nIn, marked: nMark, full: inside.filter((p) => p.full).length, top, each, drawn: each ? units.length : [...cols.values()].reduce((s, a) => s + a.length, 0)};
      status.textContent = words;
      box._view = cv._view = {q, shown: pts.length, marks: pts.filter((p) => p.mark).length, most, zoom, focus: mine.length};
    };
    cv._repin = () => { if (!stat) goFocus(false); paint(); };
    cv._zoomAt = (u, j) => { const un = units.find((k) => k.p.u === u && k.p.j === j), rc = cv.getBoundingClientRect(); return un ? {clientX: rc.left + (un.x + un.s / 2) * rc.width / css, clientY: rc.top + (un.y + (un.h != null ? un.h : un.s) / 2) * rc.height / tall} : null; };      // where a count is in the zoom, on the screen
    paint();
    box._q = q;
    /* Does the picture hold what the check holds? Every placed count is in one bar, and the zoom holds the counts a plain
       search finds in its part of the line; and no placed count is one where a swap would land short of the marking line. */
    box._check = () => { const bad = [], sum = bins.reduce((s, x) => s + x, 0);
      if (sum !== pts.length) bad.push(`placed ${pts.length}, in bars ${sum}`);
      const ak = Math.round(at / PILE.bin), plain = pts.filter((p) => Math.abs(Math.round(p.f / PILE.bin) - ak) <= NH).length;
      if (plain !== zoom.n || zoom.drawn !== zoom.n) bad.push(`zoom ${zoom.n}, drawn ${zoom.drawn}, found ${plain}`);
      const short = pts.filter((p) => !(p.r.zrev >= FAR)).length; if (short) bad.push(`${short} placed where a swap would land short of the marking line`);
      return bad; };
    box._to = (f) => { at = clampAt(f); paint(); };
    if (stat) return;
    cv.setAttribute("role", "img"); cv.setAttribute("aria-label", W.pile_aria); cv.tabIndex = 0;
    const where = (ev) => { const rc = cv.getBoundingClientRect(); return {x: (ev.clientX - rc.left) * css / rc.width, y: (ev.clientY - rc.top) * tall / rc.height}; };
    const inZoom = (m) => m.x >= I.x0 && m.x <= I.x1 && m.y >= I.y0 && m.y <= I.y1;
    const unitAt = (m) => { let best = null, bd = 64; for (const un of units) { const h = un.h != null ? un.h : un.s, dx = Math.max(un.x - m.x, 0, m.x - un.x - un.s), dy = Math.max(un.y - m.y, 0, m.y - un.y - h), d = dx * dx + dy * dy; if (d < bd) { bd = d; best = un; } } return best; };
    let drag = false;
    const move = (ev) => {
      const m = where(ev);
      if (!drag && inZoom(m)) { const un = unitAt(m), p = un ? un.p : null; if (p !== hot) { hot = p; paint(); } cv.classList.toggle("onpoll", !!p); if (p) tipAt(ev, ...picTip(p.r)); else tipAt(); return; }
      cv.classList.remove("onpoll"); tipAt();
      const f = clampAt(F(m.x)); if (hot || f !== at) { hot = null; at = f; paint(); }
    };
    cv.addEventListener("pointermove", move);
    cv.addEventListener("pointerdown", (ev) => { const m = where(ev); if (inZoom(m)) return; drag = true; if (cv.setPointerCapture) try { cv.setPointerCapture(ev.pointerId); } catch (e) { /* a pointer that is gone already */ } move(ev); });
    for (const k of ["pointerup", "pointercancel"]) cv.addEventListener(k, () => { drag = false; });
    cv.addEventListener("pointerleave", () => { if (hot) { hot = null; paint(); } cv.classList.remove("onpoll"); tipAt(); });
    cv.addEventListener("click", (ev) => { const m = where(ev); if (!inZoom(m)) return; const un = unitAt(m); tipAt(); if (un) picPick(un.p.u, ev, un.p.j); });
    cv.addEventListener("keydown", (ev) => {
      if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
      const step = ev.shiftKey ? PILE.bin : 3 * PILE.bin;
      if (ev.key === "ArrowRight") at = clampAt(at + step); else if (ev.key === "ArrowLeft") at = clampAt(at - step); else if (ev.key === "Home") at = clampAt(0); else if (ev.key === "End") at = clampAt(1); else return;
      ev.preventDefault(); ev.stopPropagation(); hot = null; paint();
    });
    if (had) cv.focus({preventScroll: true});
    box.style.minHeight = "";
  });
  box._fill = fill;
  fill();
  return box;
}

// ---------- Questions: any question against any other
/* The four other kinds of vote, under "More pictures": any candidate's or party's share of one contest against any other, poll
   by poll. The lines offered are the ones the check tests (the pairs' own candidates and parties), plus the same names in a
   contest that is only read, such as a first round. A dot is one poll; marked polls are rings, as on the other pictures.
   o: {print, width, focus: a poll or -1}. -> the canvas, or null where there are fewer than two lines. */
function picContestPair(host, o) {
  o = o || {};
  host = picInto(host, o);
  const {T} = S, K = T.K, n = K.n, cols = [], seen = new Set(), stat = !!o.print;
  const tested = new Map();                                    // contest -> the options that stand in a tested pair
  for (const p of T.pairs) { const C = K.contests[p.c], s = tested.get(p.c) || tested.set(p.c, new Set()).get(p.c); s.add(C.opts.indexOf(p.a)); s.add(C.opts.indexOf(p.b)); }
  const names = new Set([...tested].flatMap(([c, s]) => [...s].map((j) => K.contests[c].opts[j].toLowerCase())));
  for (const c of K.order) {
    const C = K.contests[c], own = tested.get(c) || new Set();
    C.opts.forEach((opt, j) => { if ((own.has(j) || (!C.test && names.has(opt.toLowerCase()))) && !seen.has(c + "\u0000" + j)) { seen.add(c + "\u0000" + j); cols.push({c, j, contest: C.label, option: opt}); } });
  }
  if (cols.length < 2) { add(host, el("h3", {class: "pich"}, W.ex_q_h), el("p", {class: "note"}, W.cl_none)); return null; }
  const tot = (c) => { const C = K.contests[c]; if (!C._tot) { C._tot = new Float64Array(n); for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < C.m; j++) { const v = C.V[i * C.m + j]; if (Number.isFinite(v)) s += v; } C._tot[i] = s; } } return C._tot; };
  const a = Math.min(Math.max(S.cx, 0), cols.length - 1);
  // up, to start with: the same name in another contest where there is one, the next line otherwise
  const twin = cols.findIndex((x, k) => k !== a && x.c !== cols[a].c && x.option.toLowerCase() === cols[a].option.toLowerCase());
  const b = S.cy >= 0 && S.cy < cols.length && S.cy !== a ? S.cy : twin >= 0 ? twin : (a + 1) % cols.length;
  const A = cols[a], B = cols[b], ta = tot(A.c), tb = tot(B.c), CA = K.contests[A.c], CB = K.contests[B.c], pts = [];
  for (let i = 0; i < n; i++) {
    const x = CA.V[i * CA.m + A.j], y = CB.V[i * CB.m + B.j];
    if (!Number.isFinite(x) || !Number.isFinite(y) || !(ta[i] >= Sniff.MIN_N) || !(tb[i] >= Sniff.MIN_N)) continue;
    const hit = S.byPoll[i].find((r) => r && r.far && (r.c === A.c || r.c === B.c));
    pts.push({x: x / ta[i], y: y / tb[i], ring: !!hit, full: !!hit && hit.kind === "swapped", dim: !!hit && !picOn(hit), kind: hit ? hit.kind : "", z: hit ? hit.z : 0, u: i, j: hit ? hit.j : (T.order[i][0] || 0)});
  }
  const name = (x) => t("cl_line", x), go = (x, y) => { S.cx = x; S.cy = y; redo.pictures(); };
  const sel = (id, value, skip, fn) => { const s = el("select", {id, onchange: (e) => fn(Number(e.target.value))}, ...cols.map((x, k) => (k === skip ? null : el("option", {value: k}, name(x))))); s.value = value; return s; };
  const step = (from, d, skip) => { let k = from; do k = (k + d + cols.length) % cols.length; while (k === skip); return k; };
  const arrow = (id, words, sign, fn) => el("button", {class: "pick step", id, "aria-label": words, title: words, onclick: fn}, sign);
  const focusKey = el("span", {class: "picfocuskey"}), focusOf = () => (o.focus != null ? o.focus : stat ? -1 : S.pin), pic = el("div", {class: "picpair"});
  add(host, el("h3", {class: "pich"}, W.ex_q_h),
    stat ? null : el("div", {class: "ctl"},
      ctlRow(W.ex_q_across, el("span", {class: "picks"}, arrow("q-across-prev", W.q_prev, "‹", () => go(step(a, -1, -1), -1))), sel("cl-across", a, -1, (v) => go(v, v === b ? -1 : b)), el("span", {class: "picks"}, arrow("q-across-next", W.q_next, "›", () => go(step(a, 1, -1), -1)))),
      ctlRow(W.ex_q_up, el("span", {class: "picks"}, arrow("q-up-prev", W.q_prev, "‹", () => go(a, step(b, -1, a)))), sel("cl-up", b, a, (v) => go(a, v)), el("span", {class: "picks"}, arrow("q-up-next", W.q_next, "›", () => go(a, step(b, 1, a))),
        el("button", {class: "pick", id: "q-swap", onclick: () => go(b, a)}, "⇄ " + W.q_swap)))),
    key(...picGreyKey([pts.filter((p) => !p.ring).length > 5000], W.key_poll, W.pic_k_dense), pts.some((p) => p.full && !p.dim) ? ["dot full", W.cl_key_full] : null, pts.some((p) => p.ring && !p.full && !p.dim) ? ["dot", W.cl_key_ring] : null), el("div", {class: "key picfocusrow"}, focusKey), pic);
  return picLight(o, () => {
    const cv = picPanel(pic, pts, {size: o.width || 470, big: true, xname: t("pic_cl_share", A), yname: t("pic_cl_share", B), print: stat, focus: focusOf, aria: t("pic_aria", {title: W.ex_q_h, n: fmt(pts.filter((p) => p.ring).length)}),
      tip: (p) => [T.names[p.u], name(A) + ": " + pct(p.x), name(B) + ": " + pct(p.y), p.ring ? W["k_" + p.kind] : null], pick: (p, ev) => picPick(p.u, ev, p.j)});
    const repin = cv._repin; cv._repin = () => { repin(); picFocusKey(focusKey, focusOf(), "picfocus"); }; cv._repin();
    pic._lines = {cols: cols.length, a, b, points: pts.length, rings: pts.filter((p) => p.ring).length};
    add(host, el("p", {class: "note"}, t("pic_cl_note", {min: Sniff.MIN_N})));
    return cv;
  });
}
/* One question against another: any two of them, or one against the average of the poll's other questions. A dot is one poll.
   Every share is the first answer's, as it is in the file. o: {print, width, focus: a poll or -1}. -> the canvas */
function pairPart(host, o) {
  o = o || {};
  host = picInto(host, o);
  const {T} = S, Q = T.Q, stat = !!o.print, a = Math.min(Math.max(S.cx, 0), Q - 1), b = S.cy >= Q || S.cy === a ? -1 : S.cy, ok = (u, j) => Number.isFinite(T.arr[u * Q + j]) && T.valid[u * Q + j] >= Sniff.MIN_N;
  const others = (u) => { let s = 0, n = 0; for (let k = 0; k < Q; k++) if (k !== a && ok(u, k)) { s += T.arr[u * Q + k]; n++; } return n ? s / n : NaN; };
  const pts = [];
  for (let u = 0; u < T.U; u++) {
    if (!ok(u, a) || (b >= 0 && !ok(u, b))) continue;
    const y = b < 0 ? others(u) : T.arr[u * Q + b];
    if (!Number.isFinite(y)) continue;
    const ra = S.byPoll[u][a], rb = b >= 0 ? S.byPoll[u][b] : null, hit = (ra && ra.far && ra) || (rb && rb.far && rb) || null;
    pts.push({x: T.arr[u * Q + a], y, ring: !!hit, full: !!hit && hit.kind === "swapped", dim: !!hit && !picOn(hit), kind: hit ? hit.kind : "", z: hit ? hit.z : 0, u, j: hit ? hit.j : a});
  }
  const setA = (v) => { S.cx = v; if (S.cy === v) S.cy = -1; redo.pictures(); }, setB = (v) => { S.cy = v === S.cx ? -1 : v; redo.pictures(); };
  const upList = [-1, ...[...Array(Q).keys()].filter((k) => k !== a)], stepB = (d) => upList[(upList.indexOf(b) + d + upList.length) % upList.length];
  const arrow = (id, words, sign, fn) => el("button", {class: "pick step", id, "aria-label": words, title: words, onclick: fn}, sign);
  const pa = Q <= 14 ? picks("q-across", "q", T.questions.map((_, j) => [j, qshort(j), qname(j)]), a, setA) : qSelect(a, setA);
  const pb = Q <= 14 ? picks("q-up", "q", [[-1, W.ex_q_others], ...T.questions.map((_, j) => [j, qshort(j), qname(j)]).filter(([j]) => j !== a)], b, setB) : qSelect(b, setB, [[-1, W.ex_q_others]]);
  const on = b >= 0 ? {a: qshort(a), b: qshort(b)} : {a: qshort(a)}, focusKey = el("span", {class: "picfocuskey"}), focusOf = () => (o.focus != null ? o.focus : stat ? -1 : S.pin), pic = el("div", {class: "picpair"});
  add(host, el("h3", {class: "pich"}, W.ex_q_h),
    stat ? null : el("div", {class: "ctl"},
      ctlRow(W.ex_q_across, el("span", {class: "picks"}, arrow("q-across-prev", W.q_prev, "‹", () => setA((a + Q - 1) % Q)), arrow("q-across-next", W.q_next, "›", () => setA((a + 1) % Q))), pa),
      ctlRow(W.ex_q_up, el("span", {class: "picks"}, arrow("q-up-prev", W.q_prev, "‹", () => setB(stepB(-1))), arrow("q-up-next", W.q_next, "›", () => setB(stepB(1)))), pb, el("span", {class: "picks"},
        b >= 0 ? el("button", {class: "pick", id: "q-swap", onclick: () => { S.cx = b; S.cy = a; redo.pictures(); }}, "⇄ " + W.q_swap) : null))),
    key(...picGreyKey([pts.filter((p) => !p.ring).length > 5000], W.key_poll, W.pic_k_dense), pts.some((p) => p.full && !p.dim) ? ["dot full", t(b >= 0 ? "pic_pair_full" : "pic_one_full", on)] : null, pts.some((p) => p.ring && !p.full && !p.dim) ? ["dot", t(b >= 0 ? "pic_pair_ring" : "pic_one_ring", on)] : null), el("div", {class: "key picfocusrow"}, focusKey), pic);
  return picLight(o, () => {
    const share = (j, v) => t("tip_share", {q: qshort(j), share: pct(v), first: optName(j, 0)});
    const cv = picPanel(pic, pts, {size: o.width || 470, big: true, xname: t("pic_share", {side: optName(a, 0), q: qname(a)}), yname: b < 0 ? W.ex_q_avg : t("pic_share", {side: optName(b, 0), q: qname(b)}), print: stat, focus: focusOf,
      aria: t("pic_aria", {title: W.ex_q_h, n: fmt(pts.filter((p) => p.ring).length)}), tip: (p) => [T.names[p.u], share(a, p.x), b < 0 ? W.ex_q_avg + ": " + pct(p.y) : share(b, p.y), p.ring ? W["k_" + p.kind] : null], pick: (p, ev) => picPick(p.u, ev, p.j)});
    const repin = cv._repin; cv._repin = () => { repin(); picFocusKey(focusKey, focusOf(), "picfocus"); }; cv._repin();
    cv._view.across = a; cv._view.up = b;
    return cv;
  });
}

// ---------- a card for one poll
/* The first answer is always on the left and the second always on the right: in every row, on every card, at every setting.
   The two colours mean the two answers and nothing else. Marks are black: a tick where the share is expected, and a line
   from the tick to where the two colours meet. */
const cardAt = (x) => (100 * Math.min(1, Math.max(0, x))).toFixed(2) + "%";
const CARD_LABEL = 9;                                 // a question's short name of at most this many letters sits beside its bar; a longer one is written above its own bar, and only that one
/* How wide a number is, in digits: its digits, and half a digit for each mark between them. */
const cardLen = (x) => { const s = fmt(x), d = s.replace(/\D/g, "").length; return d + 0.5 * (s.length - d); };
/* One row: label · first number · one bar · second number. label: nothing where the name is written above the row.
   o: {cls, title, tick: the expected share of the first answer, pale: the paler, half-height bar under a marked row} */
function barRow(label, a, b, o) {
  o = o || {};
  const tot = (a || 0) + (b || 0), at = tot > 0 ? a / tot : null, bar = el("span", {class: "card-bar"});
  if (at != null) add(bar, el("i", {class: "card-f", style: `width:${cardAt(at)}`}), el("i", {class: "card-s"}));
  if (o.tick != null) add(bar, el("i", {class: "card-tick", style: `left:${cardAt(o.tick)}`}));
  if (o.tick != null && at != null && !o.pale) add(bar, el("i", {class: "card-gap", style: `left:${cardAt(Math.min(o.tick, at))};width:${cardAt(Math.abs(o.tick - at))}`}));
  return el("div", {class: "card-row" + (o.pale ? " card-pale" : "") + (o.cls ? " " + o.cls : ""), title: o.title || label}, label ? el("span", {class: "card-l"}, label) : null, el("span", {class: "card-a"}, fmt(a)), bar, el("span", {class: "card-b"}, fmt(b)));
}
/* What every card from one table of results shares, so that bars start and end at the same place from card to card:
   n: how many digits wide the file's numbers run (99 counts in 100 are no wider; a card with a wider one widens its own columns),
   lab: how many letters the names beside the bars run to, or 0 where the names are written above the bars,
   contests: how many contests (the other kinds of vote), hills: by question. */
const cardFacts = new WeakMap();
function cardOf(T) {
  let F = cardFacts.get(T);
  if (F) return F;
  const digits = new Array(13).fill(0);
  let all = 0, d = 1, seen = 0, lab = 0;
  for (const o of [T.o1, T.o2]) for (let k = 0; k < o.length; k++) { let v = Math.abs(o[k]), n = 1; if (!Number.isFinite(v)) continue; while (v >= 10 && n < 12) { v /= 10; n++; } digits[n]++; all++; }
  for (; d < 12; d++) { seen += digits[d]; if (seen >= 0.99 * all) break; }
  if (!T.K) for (let j = 0; j < T.Q; j++) lab = Math.max(lab, qshort(j).length);
  // the names' column is as wide as the longest name that fits beside a bar; where fewer than half of the names fit, there is no such column
  if (lab > CARD_LABEL) { const fit = [...Array(T.Q).keys()].map((j) => qshort(j).length).filter((n) => n <= CARD_LABEL); lab = 2 * fit.length >= T.Q ? Math.max(...fit) : 0; }
  cardFacts.set(T, F = {n: cardLen(10 ** (d - 1)), lab, contests: T.K ? Object.keys(T.K.contests).length : 0, hills: []});
  return F;
}
/* Where every poll sits on one question: the first answer's share, 0 to 100% left to right like the bars, in 2-point steps,
   as tall as its own peak, on a hairline that runs the whole width. Polls with too few ballots to check are left out.
   -> a row with the strip above the bar, this poll's place marked on it */
function cardHill(j, share) {
  const {T} = S, H = cardOf(T).hills;
  if (!H[j]) {
    const bins = new Array(50).fill(0);
    for (let u = 0; u < T.U; u++) { const v = T.arr[u * T.Q + j]; if (Number.isFinite(v) && T.valid[u * T.Q + j] >= Sniff.MIN_N) bins[Math.min(49, Math.floor(v * 50))]++; }
    const top = Math.max(1, ...bins);
    H[j] = bins.map((n, i) => { const y = (100 - Math.max(7, 93 * n / top)).toFixed(0); return `${2 * i}% ${y}%,${2 * i + 2}% ${y}%`; }).join(",");      // a step for each 2 points
  }
  return el("div", {class: "card-row card-hillrow"}, cardStrip(H[j], share));
}
/* The strip itself, from its outline (points across and down, in per cents of the strip); share: where this poll sits on it, or nothing. */
function cardStrip(outline, share) {
  return el("span", {class: "card-hill", "aria-hidden": "true"}, el("i", {class: "card-shape", style: `clip-path:polygon(0% 100%,${outline},100% 100%)`}), share != null ? el("i", {class: "card-here", style: `left:${cardAt(share)}`}) : null);
}
/* The two names of a row, the first at the left end and the second at the right end, each beside its colour. A long name is cut; all of it is in its title. */
const cardEnds = (j, cls) => el("span", {class: "card-ends" + (cls ? " " + cls : "")},
  el("span", {class: "card-e1", title: optName(j, 0)}, el("i", {class: "card-sw card-f"}), el("b", {}, optName(j, 0))), el("span", {class: "card-e2", title: optName(j, 1)}, el("b", {}, optName(j, 1)), el("i", {class: "card-sw card-s"})));
/* Two shares side by side, in whole per cents; to one decimal where the whole numbers would read the same. */
const cardShares = (x, y) => (Math.round(100 * x) === Math.round(100 * y) ? [x, y].map((v) => (100 * v).toFixed(1) + "%") : [pct(x), pct(y)]);
/* The poll's place as the file gives it, less what the lines beside it already say: the leading parts it shares with the poll's id,
   and nothing at all where what is left is the poll's name again. */
function cardPlace(place, name, unit) {
  if (!place || place === name || place === unit) return null;
  const p = String(place).split("|"), id = String(unit).split("|"), same = (x) => x.trim().toLowerCase() === String(name).trim().toLowerCase();
  let k = 0;
  while (k < p.length - 1 && k < id.length && p[k] === id[k]) k++;
  return same(p.slice(k).join("|")) || same(p[p.length - 1]) ? null : p.slice(k).join("|");
}
/* The card for one poll. focus: a question to keep among the rows; every: all of the poll's rows (the large card).
   Otherwise at most 12 rows (8 for the other kinds of vote, which show the marked counts), the marked ones first in the choosing,
   and always in the file's own order on the card. brief: the small card beside the pictures or the pointer, which for a poll
   with more than 12 rows keeps 6, so its marked rows are not pushed out of sight by rows with nothing to say. */
function card(u, focus, every, brief) {
  const {T} = S, Q = T.Q, F = cardOf(T), marks = S.byPoll[u].filter((r) => r && r.far).sort((p, q) => Math.abs(q.z) - Math.abs(p.z));
  const whole = marks.some((r) => r.kind === "row");                 // the whole poll is far off: no single row is picked out
  const twins = whole ? [] : marks.filter((r) => r.found === "same_numbers");
  let js = [...Array(Q).keys()].filter((j) => Number.isFinite(T.o1[u * Q + j]) && Number.isFinite(T.o2[u * Q + j]));
  const most = T.K ? 8 : brief && js.length > 12 ? 6 : 12, has = new Set(js), keep = new Set(), tiny = (j) => !(T.valid[u * Q + j] >= Sniff.MIN_N), allTiny = js.every(tiny);
  if (every || (js.length <= most && !(T.K && marks.length))) js.forEach((j) => keep.add(j));
  else for (const j of [focus, ...marks.map((r) => r.j), ...twins.map((r) => r.fix.same_as), ...(T.K && marks.length ? [] : js)]) { if (keep.size >= most) break; if (has.has(j)) keep.add(j); }
  const more = js.length - keep.size, moreMarked = marks.filter((r) => !keep.has(r.j)).length;
  js = js.filter((j) => keep.has(j));
  const rows = [], rowOf = new Map(), fits = (j) => F.lab > 0 && qshort(j).length <= F.lab, lines = new Set();
  let ends = null, contest = null, wide = F.n, un = 0, small = 0;
  const room = (...v) => { for (const x of v) wide = Math.max(wide, cardLen(x)); };
  for (const j of js) {
    const a = T.o1[u * Q + j], b = T.o2[u * Q + j], r = S.byPoll[u][j], hot = !!(r && r.far) && !whole, off = !r && !!S.R, names = optName(j, 0) + "\u0000" + optName(j, 1), cls = hot ? "card-mark" : off ? "card-un" : "";
    room(a, b);
    if (off) { un++; if (tiny(j)) small++; }
    if (T.K) {            // the other kinds of vote: the contest's name where it changes, then the pair's two names at the two ends
      if (F.contests > 1 && T.pairs[j].c !== contest) { contest = T.pairs[j].c; rows.push(el("div", {class: "card-contest"}, T.K.contests[contest].label)); }
      const e = cardEnds(j, cls);
      e.title = qname(j); rows.push(e);
    } else {
      if (names !== ends) { rows.push(el("div", {class: "card-row card-endsrow"}, cardEnds(j))); ends = names; }          // the two names, once, and again wherever they change
      if (!fits(j)) rows.push(el("div", {class: "card-name" + (cls ? " " + cls : ""), title: qname(j)}, qshort(j)));
    }
    if (hot) rows.push(cardHill(j, r.share));
    const row = barRow(fits(j) ? qshort(j) : null, a, b, {cls, tick: r ? r.pred : null, title: qname(j) + (off ? " · " + (tiny(j) ? W.card_un_small : W.card_un) : "")});
    row.dataset.q = T.questions[j];
    rows.push(row); rowOf.set(j, row);
    if (!hot) continue;
    // attached under a marked row: what to check, in the numbers the check holds for that kind of mark
    const line = markLine({r, u, j, kind: r.kind}), cap = (words) => el("div", {class: "card-row card-cap"}, el("span", {}, words));
    if (r.found === "swapped") rows.push(barRow(null, b, a, {pale: true, tick: r.pred, title: line}), cap(W.card_swapped_row));
    else if (r.found === "one_digit") {
      const a2 = r.fix.which === "first" ? r.fix.to : a, b2 = r.fix.which === "second" ? r.fix.to : b;
      room(a2, b2);
      rows.push(barRow(null, a2, b2, {pale: true, tick: r.pred, title: line}), cap(t("card_if_digit", {from: fmt(r.fix.from), to: fmt(r.fix.to)})));
    } else if (!lines.has(line)) { lines.add(line); rows.push(el("p", {class: "card-line"}, line)); }      // a line that is the same for several rows of the card is said once
  }
  // the same two numbers on two questions: a bracket joins the two rows
  for (const r of twins) {
    const p = rows.indexOf(rowOf.get(r.j)), q = rows.indexOf(rowOf.get(r.fix.same_as));
    if (p < 0 || q < 0) continue;
    const lo = Math.min(p, q), hi = Math.max(p, q);
    rows[lo].classList.add("card-j1"); rows[hi].classList.add("card-j2");
    for (let k = lo + 1; k < hi; k++) rows[k].classList.add("card-jm");
  }
  const kinds = [...new Set(marks.map((r) => r.kind))], x = S.reading.units[T.unitOf.get(T.units[u])] || {}, num = typeof cardNumber === "function" ? cardNumber(u) : null;
  const place = cardPlace(x.place, T.names[u], T.units[u]), where = [x.districtName, !namedBy(T.names[u], T.units[u]) ? String(T.units[u]).split("|").join(" · ") : null, T.nTypes > 1 ? T.typeNames[T.type[u]] : null].filter(Boolean);
  // what the poll looks like, as small labels: its kinds of mark; or that none of it was checked, which is not the same as nothing marked
  const none = S.R && !S.byPoll[u].some(Boolean), looks = kinds.length ? kinds.map((k) => W["k_" + k]) : [none ? (allTiny ? W.card_un_small : W.card_un) : W.card_none];
  // one line under the bars, in one unit: the whole poll's line, or the shares of the marked count in focus (the furthest one, with no focus)
  const m = marks.find((r) => r.j === focus && keep.has(r.j)) || marks.find((r) => keep.has(r.j)), v = {n: more, num: fmt(more), m: fmt(moreMarked)};
  const sh = m ? cardShares(m.share, m.pred) : null, pv = m ? {q: qshort(m.j), share: sh[0], pred: sh[1], first: optName(m.j, 0)} : null;
  const foot = whole ? markLine({r: marks[0], u, j: marks[0].j, kind: "row"}) : !m ? null : js.length > 1 ? t("card_pct_q", pv) : t("card_pct", pv);
  return el("article", {class: "card", "data-u": u, "data-more": more, "aria-label": S.R ? `${T.names[u]}: ${looks.join(", ")}` : T.names[u]},
    el("header", {class: "card-head"}, num != null ? el("span", {class: "card-num"}, num) : null, el("div", {class: "card-title"}, el("h3", {}, T.names[u]), place ? el("p", {class: "card-where card-place", title: x.place}, place) : null, where.length ? el("p", {class: "card-where"}, where.join(" · ")) : null)),
    S.R ? el("p", {class: "card-kinds"}, ...(kinds.length ? kinds.map((k) => el("span", {class: "card-kind", "data-kind": k, title: W["kt_" + k] || null}, el("i", {class: "card-ring" + (k === "swapped" ? " card-full" : "")}), W["k_" + k])) : [el("span", {class: "card-kind card-ok"}, looks[0])])) : null,
    el("div", {class: "card-rows" + (T.K ? " card-pairs" : ""), style: `--card-lw:${F.lab ? `calc(${F.lab + 0.5}ch + 0.4rem)` : "0px"};--card-nw:calc(${wide}ch + 0.4rem)`}, rows),
    un && !none ? el("p", {class: "card-more"}, t(small === un ? "card_un_rows_small" : "card_un_rows", {n: un, num: fmt(un)})) : null,
    more > 0 ? el("p", {class: "card-more"}, !S.R ? t("card_more_any", v) : moreMarked ? t("card_more_marked", v) : t("card_more", v)) : null,
    foot ? el("p", {class: "card-foot"}, foot) : null);
}
/* The key above the cards: small drawn samples with a word or two each, and only for what these cards can show.
   Its first entry says, once, what expected means. */
function cardKey() {
  const bar = (at, ...over) => el("span", {class: "card-bar card-mini"}, el("i", {class: "card-f", style: `width:${at}%`}), el("i", {class: "card-s"}), ...over), it = (sample, ...words) => el("span", {}, sample, ...words);
  const N = S.T.optionNames, one = N.every((n) => n[0] === N[0][0] && n[1] === N[0][1]), did = (f) => S.marks.some(f), hill = cardStrip("0% 93%,14% 93%,22% 79%,30% 50%,38% 21%,46% 7%,54% 14%,62% 43%,70% 71%,80% 86%,100% 93%");
  hill.classList.add("card-mini");
  return el("div", {class: "card-key"},
    S.R ? it(bar(62, el("i", {class: "card-tick", style: "left:38%"})), el("span", {}, el("b", {}, W.card_key_exp), " ", W.card_key_exp_how)) : null,
    it(el("i", {class: "card-sw card-f"}), one && N.length ? `“${optName(0, 0)}”` : W.first_generic), it(el("i", {class: "card-sw card-s"}), one && N.length ? `“${optName(0, 1)}”` : W.second_generic),
    S.R ? it(bar(72, el("i", {class: "card-tick", style: "left:24%"}), el("i", {class: "card-gap", style: "left:24%;width:48%"})), W.card_key_gap) : null,
    S.marks.length ? it(hill, W.card_key_hill) : null,
    did((k) => k.kind !== "row" && (k.found === "swapped" || k.found === "one_digit")) ? it(el("span", {class: "card-pale"}, bar(30)), W.card_key_if) : null,
    S.R && S.verdict && S.verdict.limits.some((l) => l.key === "small" || l.key === "not_checked" || l.key === "general_not_checked") ? it(el("span", {class: "card-un"}, bar(55)), W.card_un) : null,
    did((k) => k.kind === "swapped") ? it(el("i", {class: "card-ring card-full"}), W.key_ring_full) : null,
    did((k) => k.kind !== "swapped") ? it(el("i", {class: "card-ring"}), W.key_ring) : null);
}

// ---------- Polls
/* The polls whose cards are shown. To start with: the polls to check, within the page's filter (sumList in report.js), the
   furthest first. "Every poll" is every poll, marked or not, and "Find a poll" looks through those (typing in it chooses
   "Every poll"). Furthest first there: the marked polls by the number on their cards, then the others by how far their furthest count sits. */
function pollList() {
  const {T} = S, q = S.search.trim().toLowerCase(), marked = S.show !== "all" && S.marks.length > 0;
  let list = marked ? sumList().map((p) => p.u) : [...Array(T.U).keys()];
  if (q) list = list.filter((u) => T.names[u].toLowerCase().includes(q) || T.units[u].toLowerCase().includes(q));
  if (S.sort !== "far" || !S.R) list.sort((a, b) => a - b);
  else if (!marked) list.sort((a, b) => (cardNumber(a) || Infinity) - (cardNumber(b) || Infinity) || S.maxz[b] - S.maxz[a]);
  return list;
}
/* The section is "Polls to check" while there is a mark; with nothing marked (or nothing checked) it holds every poll, and says so.
   "Show" and "Question" here are the page's one filter (Page.setFilter), the same one the grid in the summary sets. */
SECTIONS.polls = {
  name: () => (S.marks.length ? W.sec_polls : W.sec_polls_all),
  reserve: () => pollsRoom(),
  /* The poll in focus has its card outlined. Stepped to past the cards that are drawn, more are drawn to reach it. */
  focus(u) {
    if (u >= 0 && S.show !== "all" && !S.search && !document.querySelector(`#cards .card[data-u="${u}"]`)) { const i = pollList().indexOf(u); if (i >= S.shown) { S.shown = 60 * Math.ceil((i + 1) / 60); return Page.draw("polls"); } }
    for (const c of document.querySelectorAll("#cards .card")) c.classList.toggle("on", Number(c.dataset.u) === u);
  },
  draw(host) {
    const list = pollList(), part = list.slice(0, S.shown), left = list.length - part.length, f = S.filter || {kind: null, question: null}, every = S.show === "all" || !S.marks.length, jOf = new Map(sumList().map((p) => [p.u, p.j]));
    // "Show" and "Question" each list what has a mark given the other, with how many polls that is, so neither can be set to nothing
    const perK = new Map(), perQ = new Map(), anyK = new Set(), put = (m, k, u) => { if (!m.has(k)) m.set(k, new Set()); m.get(k).add(u); };
    for (const m of S.marks) { if (f.question == null || m.j === f.question) { put(perK, m.kind, m.u); anyK.add(m.u); } if (!f.kind || m.kind === f.kind) put(perQ, m.j, m.u); }
    const showSel = el("select", {id: "polls-show", onchange: (e) => { const v = e.target.value; S.shown = 60; S.show = v === "all" ? "all" : "marked"; if (v !== "all") S.search = ""; if (v === "all" ? !S.filter : v === "marked" && !f.kind) return redo.polls(); Page.setFilter(v === "all" ? null : {kind: v === "marked" ? null : v, question: f.question}); }},
      S.marks.length ? el("option", {value: "marked"}, t("ex_polls_marked", {n: fmt(anyK.size)})) : null, ...KINDS.filter((k) => perK.has(k)).map((k) => el("option", {value: k}, `${W["k_" + k]} (${tn("poll", perK.get(k).size)})`)), el("option", {value: "all"}, t("ex_polls_all", {n: fmt(S.T.U)})));
    showSel.value = every ? "all" : f.kind || "marked";
    const qSel = new Set(S.marks.map((m) => m.j)).size > 1 ? el("select", {id: "polls-q", onchange: (e) => Page.setFilter({kind: f.kind, question: Number(e.target.value)})}, el("option", {value: -1}, W.sum_q_all), ...[...perQ.keys()].sort((a, b) => a - b).map((j) => el("option", {value: j}, `${picCut(sumQWords(j, 28), 60)} (${fmt(perQ.get(j).size)})`))) : null;
    if (qSel) qSel.value = f.question != null ? f.question : -1;
    const sortSel = el("select", {id: "polls-sort", onchange: (e) => { S.sort = e.target.value; redo.polls(); }}, S.R ? el("option", {value: "far"}, W.ex_polls_far) : null, el("option", {value: "file"}, W.ex_polls_file));
    sortSel.value = S.R ? S.sort : "file";
    // "Find a poll" looks through every poll, marked or not: typing in it chooses "Every poll" (and lets the page's filter go), emptying it goes back to the polls to check
    const search = el("input", {type: "search", id: "polls-find", placeholder: W.ex_polls_find, "aria-label": W.ex_polls_find, value: S.search, class: "find", oninput: (e) => { const v = e.target.value, pos = e.target.selectionStart; S.search = v; S.shown = 60; S.show = v.trim() || !S.marks.length ? "all" : "marked";
      if (S.filter && v.trim()) Page.setFilter(null); else redo.polls();
      const n = $("polls-find"); if (n) { n.focus({preventScroll: true}); n.setSelectionRange(pos, pos); } }});
    // the heading names what is listed under it: the marked polls, or (chosen in "Show", or when nothing is marked) every poll
    add(host, el("h2", {id: "polls-h"}, every ? W.sec_polls_all : W.sec_polls),
      el("div", {class: "controls"}, el("label", {}, W.ex_polls_show, showSel), qSel ? el("label", {}, W.ex_chart_q, qSel) : null, el("label", {}, W.ex_polls_order, sortSel), search), cardKey(),
      el("p", {class: "note", id: "polls-n"}, part.length < list.length ? t("ex_polls_part", {shown: fmt(part.length), n: tn("poll", list.length)}) : t("ex_polls_n", {n: tn("poll", list.length)})),
      el("div", {class: "cards", id: "cards"}, ...part.map((u) => {
        const j = S.filter ? jOf.get(u) : undefined, c = card(u, j), open = () => { Page.setFocus(u, j); openPoll(u, j); };      // under a filter: the count the filter keeps
        c.tabIndex = 0; c.setAttribute("role", "button"); c.classList.toggle("on", u === S.pin);
        c.addEventListener("click", (e) => { if (!e.target.closest("button")) open(); });
        c.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === c) { e.preventDefault(); open(); } });
        return c;
      })),
      el("div", {class: "actions"}, ...(left > 0 ? [el("button", {id: "polls-more", onclick: () => { S.shown += 60; redo.polls(); }}, t("ex_more", {n: Math.min(60, left)})), left <= 400 ? el("button", {id: "polls-all", onclick: () => { S.shown = Infinity; redo.polls(); }}, t("ex_all", {n: fmt(list.length)})) : null] : [])));
  },
};

/* One poll, large, in a box over the page: the same card with every one of the poll's rows, and nothing else.
   The poll that is open is the poll in focus, whatever opened it (a tile, several polls at one place on the map). */
function openPoll(u, j) {
  if (u !== S.pin && typeof Page.setFocus === "function") Page.setFocus(u, j);
  const d = $("poll-dialog"), big = card(u, j, true);
  big.classList.add("card-big");
  d.replaceChildren();
  add(d, el("button", {class: "close", id: "poll-close", onclick: () => d.close()}, W.btn_close), big);
  if (!d.open) d.showModal();
}

// ---------- the polls as tiles: a picture for every file, map or no map
/* What a tile, or an area on the map, is painted with. mode "check": grey by the poll's furthest count. mode "vote": the two answers' colours. */
function paintOf(u, mode, j) {
  const {T} = S;
  if (mode === "check") return S.R && S.byPoll[u].some(Boolean) ? grey(S.maxz[u]) : null;
  const s = T.arr[u * T.Q + j];
  return Number.isFinite(s) ? mix(s) : null;
}
/* A row of small buttons of which one is picked. list: [[value, name, longer name]]; attr: the data- attribute that carries the value. */
function picks(id, attr, list, now, on) {
  return el("span", {class: "picks", id}, ...list.map(([v, name, title]) => el("button", {class: "pick" + (v === now ? " on" : ""), "aria-pressed": v === now ? "true" : "false", ["data-" + attr]: v, title: title || name, onclick: () => on(v)}, name)));
}
const ctlRow = (cap, ...kids) => el("div", {class: "ctlrow"}, el("span", {class: "cap"}, cap), ...kids);
/* Which question: a button each where they fit, else a menu. */
const qPick = (now, on) => (S.T.Q <= 14 ? picks("qpick", "q", S.T.questions.map((_, j) => [j, qshort(j), qname(j)]), now, on) : qSelect(now, on));
function modeControls() {
  const canCheck = !!S.R;
  if (!canCheck) S.mode = "vote";
  return el("div", {class: "ctl"},
    canCheck ? ctlRow(W.ctl_show, picks("mode", "mode", [["check", W.mode_check], ["vote", W.mode_vote]], S.mode, (k) => { S.mode = k; redo.map(); })) : null,
    S.mode === "vote" ? ctlRow(W.ex_chart_q, qPick(S.mapQ, (v) => { S.mapQ = v; redo.map(); }), S.T.Q <= 14 && qname(S.mapQ) !== qshort(S.mapQ) ? el("b", {class: "qname"}, qname(S.mapQ)) : null) : null);
}
// ---------- a poll's card, beside the pointer, for a click on the map while the card beside the pictures cannot be seen.
//            A second click on the same poll, or a click on the card, opens the poll in full.
const cardUp = () => !!$("pcard");
let cardStood = null;                                     // where the window stood when the card beside the pointer went up
/* Put the card beside the pointer away. The poll stays in focus: the stepper in the bar lets it go. The card beside the
   pictures, which gave way to it, is put back. */
function closeCard() {
  const c = $("pcard"), side = $("pic-focus");
  if (c) c.remove();
  cardStood = null;
  if (side && (c || side.classList.contains("sum-away"))) { side.classList.remove("sum-away"); side.style.minHeight = ""; picSideFill(); }
}
/* A click on a poll outside the pictures (the map). The poll comes into focus for the whole page. There is one card for the
   poll in focus: the one beside the pictures, where its top with the poll's name and a good part of it can be seen (sumCardSeen
   in report.js). Where it cannot (the page is scrolled past it, its column cuts it off, the map is over the whole screen),
   the card goes beside the pointer instead, and the one beside the pictures is taken away while it is up (its room is kept,
   so nothing moves), so there are never two and never none. A second click on the poll in focus opens it in full; a click on
   nothing puts the card beside the pointer away, and so does scrolling the page by hand. */
function pickPoll(u, ev, focus) {
  const again = u >= 0 && u === S.pin && (cardUp() || sumCardSeen());
  closeCard();
  if (!(u >= 0)) return;
  if (again) return openPoll(u, focus);
  // under a filter, a poll the filter keeps is in focus for the count the filter keeps (while the map shows the check, not one question's votes)
  const kept = S.filter && S.mode === "check" ? sumList().find((p) => p.u === u) : null;
  if (kept) focus = kept.j;
  Page.setFocus(u, focus);
  if (sumCardSeen()) return;      // asked once the card beside the pictures holds this poll
  const side = $("pic-focus");
  if (side) { side.style.minHeight = side.offsetHeight + "px"; side.classList.add("sum-away"); side.replaceChildren(); }
  const small = card(u, focus, false, true), box = el("div", {class: "pcard", id: "pcard", "data-u": u}, small, el("p", {class: "quiet"}, Number(small.dataset.more) > 0 ? W.pcard_hint : W.pcard_hint_all));
  box.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("button")) return; closeCard(); openPoll(u, focus); });
  add(document.body, box);
  const wide = box.offsetWidth || 340, high = box.offsetHeight || 240, x = ev && ev.clientX != null ? ev.clientX : window.innerWidth / 2, y = ev && ev.clientY != null ? ev.clientY : window.innerHeight / 2;
  box.style.left = Math.max(6, x + 22 + wide > window.innerWidth - 6 ? x - wide - 22 : x + 22) + "px";
  box.style.top = Math.max(6, Math.min(y - 30, window.innerHeight - high - 8)) + "px";
  cardStood = [window.scrollX, window.scrollY];
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && cardUp()) closeCard(); });
/* Scrolling the page puts the card beside the pointer away. Only a scroll that moved the window from where it stood when the
   card went up counts: drawing a part of the page again (the pictures, for the poll that has just come into focus) makes
   some browsers send a scroll event though nothing has moved, and that is not the person scrolling away. */
window.addEventListener("scroll", () => { if (cardUp() && (!cardStood || Math.abs(window.scrollX - cardStood[0]) > 2 || Math.abs(window.scrollY - cardStood[1]) > 2)) closeCard(); }, {passive: true});
/* round: the mark is a ring (the map); otherwise a tile's black border. */
const greyStops = () => Array.from({length: 9}, (_, i) => grey(FAR * i / 8));       // the key's bar is made from the rule that shades the polls, so the two cannot differ
function modeKey(extra, round) {
  const mark = [round ? "dot" : "dot ringonly", W.key_marked];
  if (S.mode !== "check") return key(el("span", {class: "rampkey"}, el("span", {class: "ramp-a"}, t("key_vote_b", {first: optName(S.mapQ, 0)})), el("span", {class: "rampbox"}, el("i", {class: "sw scale"}), el("small", {}, W.key_even)), el("span", {class: "ramp-b"}, t("key_vote_a", {second: optName(S.mapQ, 1)}))), mark, ...(extra || []), ["sq hatch", W.key_no_result]);
  const bar = el("i", {class: "sw scale check"}); bar.style.background = `linear-gradient(90deg, ${greyStops().join(", ")})`;
  return el("div", {}, key(el("span", {class: "rampkey"}, el("span", {class: "ramp-a"}, W.key_check_scale), el("span", {class: "rampbox"}, bar), el("span", {class: "ramp-b"}, t("key_check_scale_far", {far: FAR}))), mark, ...(extra || []), ["sq hatch", W.key_unchecked]), el("p", {class: "note", id: "sd-note"}, W.key_sd_note));
}
function pollTip(ev, u) {
  const {T} = S, j = S.mapQ, s = T.arr[u * T.Q + j];
  tipAt(ev, T.names[u] + (!namedBy(T.names[u], T.units[u]) ? " · " + T.units[u] : ""),
    S.mode === "check" ? (S.worst[u] >= 0 ? t("tip_far", {q: qshort(S.worst[u]), z: zText(S.maxz[u])}) : W.key_unchecked) : Number.isFinite(s) ? t("tip_share", {q: qname(j), share: pct(s), first: optName(j, 0)}) : t("tip_none", {q: qname(j)}),
    S.nmark[u] ? t("tip_marked_n", {n: S.nmark[u]}) : W.tip_click);
}
/* A tile's side and the gap between tiles, in pixels: smaller in a larger file, so more of it is on one screen. */
const tileSize = (n) => (n > 30000 ? [6, 1] : n > 8000 ? [8, 2] : [11, 2]);
/* Where the tiles go, one band for each group. With a limit, bands are laid until the next would pass it (the first always is).
   -> {LABEL, per: tiles in a row, list: the bands laid [{label, polls, y}], height} */
function tileLayout(groups, width, SZ, GAP, limit) {
  const LABEL = groups.some((g) => g.label) ? 132 : 0, per = Math.max(1, Math.floor((width - LABEL) / (SZ + GAP))), list = [];
  let y = 0;
  for (const g of groups) {
    const h = Math.max(Math.max(1, Math.ceil(g.polls.length / per)) * (SZ + GAP), LABEL ? 12 : 0) + 5;     // a band is never lower than its label
    if (limit && list.length && y + h > limit) break;
    list.push({label: g.label, polls: g.polls, y}); y += h;
  }
  return {LABEL, per, list, height: Math.max(SZ + GAP, y) + 3};
}
/* Draws polls as square tiles in bands. groups: [{label, polls: [u...]}]; o.limit: the height the strip is held to (the bands that
   do not fit are left out, and the canvas says how many: cv._left). -> the canvas. */
function tileStrip(host, groups, o) {
  o = o || {};
  const wrap = el("div", {class: "tilewrap"}); add(host, wrap);                 // on the page first, so the strip is made no wider than the room it has
  const [SZ, GAP] = tileSize(groups.reduce((s, g) => s + g.polls.length, 0)), width = Math.max(320, Math.min(wrap.clientWidth || 880, o.width || 1100));
  const L = tileLayout(groups, width, SZ, GAP, o.limit), {LABEL, per, height} = L, at = [];
  groups = L.list;
  for (const g of groups) g.polls.forEach((u, i) => at.push([u, LABEL + (i % per) * (SZ + GAP), g.y + Math.floor(i / per) * (SZ + GAP)]));
  const cv = el("canvas", {class: "tiles", tabindex: 0, role: "img", "aria-label": t("tiles_aria", {n: fmt(at.length)})}), dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(width * dpr); cv.height = Math.round(height * dpr); cv.style.width = width + "px"; cv.style.height = height + "px";
  add(wrap, cv);
  const g = cv.getContext("2d");
  let cur = -1;                                                                 // the tile the keyboard is on
  const paintTiles = () => {
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = PAPER; g.fillRect(0, 0, width, height);
  for (const gr of groups) if (gr.label) picText(g, gr.label, 0, gr.y, {size: 11, base: "top", max: LABEL - 10});      // a long name is cut to its column, with "…"; all of it is in the tip
  for (const [u, x, yy] of at) {
    const fill = paintOf(u, S.mode, S.mapQ);
    if (fill) { g.fillStyle = fill; g.fillRect(x, yy, SZ, SZ); }
    else { g.strokeStyle = FAINT; g.lineWidth = 1; g.strokeRect(x + 0.5, yy + 0.5, SZ - 1, SZ - 1); g.beginPath(); g.moveTo(x, yy + SZ); g.lineTo(x + SZ, yy); g.stroke(); }
  }
  // a marked poll: a black border, with a pale edge outside it and a pale line inside it, so it shows on a dark tile as on a light one
  const edge = (x, yy, out, wide, colour) => { g.strokeStyle = colour; g.lineWidth = wide; g.strokeRect(x - out, yy - out, SZ + 2 * out, SZ + 2 * out); };
  for (const [u, x, yy] of at) if (sumOn(u)) edge(x, yy, 0.5, 4, paperA(0.9));
  for (const [u, x, yy] of at) if (sumOn(u)) { edge(x, yy, 0.5, 2, INK); if (SZ >= 11) edge(x, yy, -2, 1, paperA(0.9)); }
  // the poll in focus: a second, larger border round its tile
  const f = S.pin >= 0 ? at.find((a) => a[0] === S.pin) : null;
  if (f) { edge(f[1], f[2], 4, 5, paperA(0.92)); edge(f[1], f[2], 4, 2.2, INK); }
  cv._focus = f ? f[0] : -1;
  if (cur >= 0) { g.strokeStyle = BLUE; g.lineWidth = 2; g.strokeRect(at[cur][1] - 2.5, at[cur][2] - 2.5, SZ + 5, SZ + 5); }
  };
  paintTiles();
  const openTile = (u) => openPoll(u, S.mode === "check" && S.worst[u] >= 0 ? S.worst[u] : S.mapQ);
  /* The keyboard: the arrow keys walk the tiles, M goes to the next marked poll, Enter opens the one the keyboard is on. */
  const upDown = (dir) => {
    const x = at[cur][1], y0 = at[cur][2]; let j = cur + dir;
    while (j >= 0 && j < at.length && at[j][2] === y0) j += dir;                  // the next row that way
    if (j < 0 || j >= at.length) return cur;
    let best = j; const row = at[j][2];
    for (; j >= 0 && j < at.length && at[j][2] === row; j += dir) if (Math.abs(at[j][1] - x) < Math.abs(at[best][1] - x)) best = j;
    return best;
  };
  const goTile = (j) => {
    cur = Math.max(0, Math.min(at.length - 1, j)); paintTiles();
    const r = cv.getBoundingClientRect(), top = r.top + at[cur][2];
    if (top < 70) window.scrollBy(0, top - 70); else if (top > window.innerHeight - 90) window.scrollBy(0, top - window.innerHeight + 90);
    const r2 = cv.getBoundingClientRect(); pollTip({clientX: r2.left + at[cur][1] + SZ, clientY: r2.top + at[cur][2] + SZ}, at[cur][0]);
  };
  cv.addEventListener("keydown", (ev) => {
    if (!at.length) return;
    const now = Math.max(0, cur);
    if (ev.key === "ArrowRight") goTile(cur < 0 ? 0 : cur + 1);
    else if (ev.key === "ArrowLeft") goTile(now - 1);
    else if (ev.key === "ArrowDown" || ev.key === "ArrowUp") { if (cur < 0) cur = 0; goTile(upDown(ev.key === "ArrowDown" ? 1 : -1)); }
    else if (ev.key === "m" || ev.key === "M") { for (let k = 1; k <= at.length; k++) { const j = (now + (cur < 0 ? k - 1 : k)) % at.length; if (sumOn(at[j][0])) { goTile(j); break; } } }
    else if (ev.key === "Enter" && cur >= 0) openTile(at[cur][0]);
    else return;
    ev.preventDefault();
  });
  cv.addEventListener("blur", () => { if (cur >= 0) { cur = -1; paintTiles(); tipAt(); } });
  cv._at = (u) => { const a = at.find((q) => q[0] === u); return a ? {x: a[1], y: a[2], cur: cur >= 0 ? at[cur][0] : -1} : null; };
  const hit = (ev) => { const r = cv.getBoundingClientRect(), x = ev.clientX - r.left, yy = ev.clientY - r.top; for (const a of at) if (x >= a[1] - 1 && x <= a[1] + SZ + 1 && yy >= a[2] - 1 && yy <= a[2] + SZ + 1) return a[0]; return -1; };
  const band = (ev) => { const r = cv.getBoundingClientRect(), x = ev.clientX - r.left, yy = ev.clientY - r.top; if (!LABEL || x > LABEL - 4) return null; let found = null; for (const gr of groups) if (gr.label && yy >= gr.y - 2) found = gr; return found; };
  cv.addEventListener("mousemove", (ev) => { const u = hit(ev), gr = u < 0 ? band(ev) : null; u >= 0 ? pollTip(ev, u) : gr ? tipAt(ev, gr.label, tn("poll", gr.polls.length)) : tipAt(ev); });
  cv.addEventListener("mouseleave", (ev) => tipAt(ev));
  // a click brings the poll into focus, as on every other picture; a second click on it opens it (Enter opens it at once)
  cv.addEventListener("click", (ev) => { const u = hit(ev); tipAt(); if (u >= 0) pickPoll(u, ev, S.mode === "check" && S.worst[u] >= 0 ? S.worst[u] : S.mapQ); });
  cv._repin = paintTiles;
  cv._tiles = at.length; cv._bands = groups.length;
  return cv;
}
function tileGroups(polls) {
  const {T} = S, units = S.reading.units, x = (u) => units[T.unitOf.get(T.units[u])] || {};
  const by = S.reading.facts.hasDistrict ? "district" : T.nTypes > 1 ? "type" : "none", m = new Map();
  for (const u of polls) { const k = by === "district" ? (x(u).districtName || x(u).district || "") : by === "type" ? T.typeNames[T.type[u]] : ""; if (!m.has(k)) m.set(k, []); m.get(k).push(u); }
  return {by, groups: [...m].map(([label, list]) => ({label, polls: list}))};
}
/* The map section: the map when a map file is matched to the polls; without one, the tiles when the file names districts
   (a labelled block for each), and otherwise only the button that takes a map file. */
const mapShown = () => typeof Map2d !== "undefined" && !!S.geo && !!S.geo.join && S.geo.join.matched > 0 && !!S.geo.seen;
/* About how tall each section will be once drawn, from what goes into it, so the box kept for it is close to its final size
   and what stands below hardly moves when it is drawn. (Estimates: Page.draw still keeps the window still when one is off.) */
const secWide = () => { const m = $("main"); return Math.max(280, (m && m.clientWidth ? m.clientWidth : 1152) - 40); };
/* The pictures section: the pictures down the left; beside them (under them in a narrow window) the card of the poll in focus
   and the list of marked counts, which is never taller than the window while it stands beside. */
function picsRoom() {
  const T = S.T, Q = T.Q, K = !!T.K, R = S.R, w = secWide(), kinds = R ? KINDS.filter((k) => R.kinds[k]).length : 0;
  const sideOn = !!R && S.marks.length > 0, beside = sideOn && window.innerWidth > 992, pic = beside ? w - 384 : w;
  // the explorer: its heading, the two rows of controls, its key, the line about the band, the poll in focus, the picture
  let h = 0;
  if (R && R.counts.length) h += 25 + (Q > 1 ? 34 : 0) + 34 + (kinds > 3 || pic < 620 ? 63 : 44) + 22 + 22 + picChartSize(pic, false).tall + 16;
  else if (R) h += 34;
  if (R && R.counts.some(pileSeen)) h += PILE_ROOM + (kinds > 3 || pic < 620 ? 25 : 0) + (pic < 420 ? 40 : 0);      // the pile-up: its key and the line under it run to more lines in a narrow window
  // "More pictures": closed, unless it was opened (a file that was not checked: it stands open until it is closed)
  if (K || Q >= 2) h += 24 + ((R ? !!S.morePics : S.morePics !== false) ? 150 + Math.min(474, pic) : 0);
  if (!sideOn) return 49 + h;
  const list = S.marks.filter((m) => picOn(m.r)), chars = beside ? 50 : Math.max(40, Math.floor(w / 7));
  // the card of the poll in focus is not guessed at: it is built once, out of sight, at the width it will have, and measured
  let side = 8 + 22 + (list.length > 60 ? 29 : 0);
  if (S.pin >= 0 && S.pin < T.U && $("main")) {
    const j = picQOf(S.pin), box = el("aside", {class: "picside", "aria-hidden": "true", style: `position:absolute;visibility:hidden;left:0;top:0;max-height:none;overflow:visible;padding:0;width:${beside ? 356 : w}px`}, card(S.pin, j >= 0 ? j : null, false, true));
    add($("main"), box); side += box.firstChild.getBoundingClientRect().height + 14; box.remove();
  }
  for (const m of list.slice(0, 60)) side += 8 + 19.5 * Math.ceil((String(m.name).length + qshort(m.j).length + String(m.kindWords).length + 11) / chars);
  return 49 + (beside ? Math.max(h, Math.min(side, window.innerHeight - barHeight() - 19)) : h + 8 + side);
}
/* The polls section: its heading, controls and key (about), then the cards. The cards are not guessed at: the ones that will
   be shown are built once, out of sight, at the width they will have, and measured. (A card is a few bars: quick to build.) */
function pollsRoom() {
  const w = secWide(), list = pollList(), n = Math.min(S.shown, list.length), nb = S.verdict ? S.verdict.numbers : null, main = $("main");
  const twoLines = !!S.R && (w < 1050 || !!S.T.K || !!(nb && (nb.small || nb.notChecked)));      // the key under the controls
  const h = 161 + (twoLines ? 24 : 0) + (w < 1000 ? 39 : 0) + (n < list.length ? 50 : 14);
  if (!n || !main) return h;
  const jOf = S.filter ? new Map(sumList().map((p) => [p.u, p.j])) : null, box = el("div", {class: "cards", "aria-hidden": "true", style: `position:absolute;visibility:hidden;left:0;top:0;margin:0;width:${w}px`}, ...list.slice(0, n).map((u) => card(u, jOf ? jOf.get(u) : undefined)));
  add(main, box);
  const tall = box.getBoundingClientRect().height;
  box.remove();
  return h + tall;
}
/* The map section: its heading, then the map in its frame as Map2d.draw sizes it with the column of words, controls and key
   beside it (under it in a narrow window), whichever of the two is taller; beside a tall map that column also holds the tiles
   of the polls with no area, and under a wide map they follow, laid out as tileStrip lays them. The column is reckoned line
   by line from the words that go into it. */
function mapRoom() {
  const w0 = secWide(), G = S.geo && S.geo.map && S.geo.join ? S.geo : null, ratio = G ? (G.map.tall || 1) / (G.map.wide || 1) : 0.7, left = G && G.left ? G.left : [];
  if (!G || typeof Map2d === "undefined") return 49 + Math.round(Math.max(340, Math.min(640, Math.min(w0, 1100) * ratio)));
  const [w, h] = Map2d.mapSize(w0 - 2, ratio), by = w0 - 2 >= 700, sideW = Math.max(200, by ? w0 - w - 24 : w0), tall = ratio > 1.15 && left.length > 0;
  const para = (chars, px, lh) => Math.ceil(chars * px / sideW) * lh + 7, rowsOf = (px) => Math.ceil((px + 84) / sideW) * 30;
  const off = left.filter(sumOn).length, vote = S.mode === "vote" || !S.R, three = !!S.map3d;
  let side = para(Map2d.coverWords().length + 22, 6.4, 18.2) + (off ? para(96, 6.9, 18.2) : 0)
    + (S.R ? 30 : 0) + (vote ? rowsOf(S.T.Q <= 14 ? S.T.questions.reduce((n, _, j) => n + 22 + 6.4 * qshort(j).length, 0) : 220) : 0)
    + rowsOf(three ? 660 : 330) + (G.left.length || S.marks.length ? rowsOf(290) : 0) - 8
    + (vote ? 108 : 96) + (three ? 60 : 0) + 41 + para(86, 5.9, 16.8) + para(Map2d.leftWords().length + W.map_area_note.length, 5.9, 16.8) + (vote ? 0 : para(W.key_sd_note.length, 5.9, 16.8));
  const groups = () => { const m = new Map(); for (const u of left) { const k = S.T.nTypes > 1 ? S.T.typeNames[S.T.type[u]] : ""; if (!m.has(k)) m.set(k, []); m.get(k).push(u); } return [...m].map(([label, polls]) => ({label, polls})); };
  const tiles = (width) => { const [SZ, GAP] = tileSize(left.length); return 44 + para(62 + (off ? 30 : 0), 5.9, 16.8) + 8 + tileLayout(groups(), Math.max(320, Math.min(width, 1100)), SZ, GAP).height + 6; };
  const inSide = tall && by && sideW > 276;
  if (left.length && inSide) side += tiles(sideW);
  return 49 + (by ? Math.max(h + 2, side) : h + 12 + side) + (left.length && !inSide ? 14 + tiles(w0) : 0);
}
/* The tiles of a file with no map are held to about one screen. A file with more districts than fit shows as many as fit, the ones
   with the most polls to check first (file order where none is marked), until "Show all" is asked for (S.tilesAll).
   -> {groups: in the order drawn, limit: the height held to (0: none), n: districts in all, cut: are some left out, height} */
const TILE_ROOM = 720;
function tilePlan(width) {
  const all = tileGroups([...Array(S.T.U).keys()]).groups, [SZ, GAP] = tileSize(S.T.U), full = tileLayout(all, width, SZ, GAP).height;
  if (full <= TILE_ROOM || S.tilesAll) return {groups: all, limit: 0, n: all.length, shown: all.length, cut: false, tall: full > TILE_ROOM && all.length > 1, height: full};
  const marked = new Map(all.map((g) => [g, g.polls.reduce((s, u) => s + (S.nmark[u] ? 1 : 0), 0)]));
  const groups = all.slice().sort((a, b) => marked.get(b) - marked.get(a));           // a stable sort: districts with as many marked polls stay in file order
  const L = tileLayout(groups, width, SZ, GAP, TILE_ROOM);
  return {groups, limit: TILE_ROOM, n: all.length, shown: L.list.length, cut: L.list.length < all.length, tall: L.list.length < all.length, height: L.height};
}
// the line above a strip that is held to one screen ("29 of 299 districts … Show all"), or that could be ("Show fewer")
const tilesPart = (P, setAll) => (P.cut ? el("p", {class: "note", id: "tiles-part"}, t(S.marks.length ? "tiles_part" : "tiles_part_plain", {shown: fmt(P.shown), n: fmt(P.n)}), " ", el("button", {class: "link onscreen", id: "tiles-all", onclick: () => setAll(true)}, t("tiles_all", {n: fmt(P.n)})))
  : P.tall ? el("p", {class: "onscreen"}, el("button", {class: "link", id: "tiles-fewer", onclick: () => setAll(false)}, W.tiles_fewer)) : null);
/* The room for the tiles of a file with no map: the heading and the line that asks for a map file (TILE_HEAD), then the note, the
   controls, the key and the line about how many districts are shown, which are not guessed at (in a narrow window the key
   alone is three times as tall): they are built once, out of sight, at the width they will have, and measured; then the strip. */
const TILE_HEAD = () => (FLAVOUR === "full" ? 94 : 44);
function tilesRoom() {
  const w = secWide(), P = tilePlan(Math.max(320, Math.min(w, 1100))), main = $("main");
  if (!main) return TILE_HEAD() + 126 + P.height + (P.tall ? 29 : 0);
  const box = el("div", {"aria-hidden": "true", style: `position:absolute;visibility:hidden;left:0;top:0;margin:0;width:${w}px`}, el("p", {class: "note"}, W.tiles_intro), modeControls(), modeKey(), tilesPart(P, () => {}));
  add(main, box);
  const tall = box.getBoundingClientRect().height;
  box.remove();
  return TILE_HEAD() + tall + P.height;
}
SECTIONS.map = {
  name: () => W.sec_map,
  has: () => mapShown() || FLAVOUR === "full" || S.reading.facts.hasDistrict,
  reserve: () => (mapShown() || S.mapComing ? mapRoom() : S.reading.facts.hasDistrict ? tilesRoom() : 94),
  focus() { if (mapShown()) Map2d.focus(); const host = $("sec-map"); if (host) for (const cv of host.querySelectorAll("canvas.tiles")) if (cv._repin) cv._repin(); },
  draw(host) {
    if (mapShown()) return Map2d.draw(host);
    add(host, el("h2", {}, W.sec_map));
    // a map file that came with the results is still being read: its room is kept, so nothing below jumps when it is drawn
    if (S.mapComing) return void add(host, el("p", {class: "waiting", id: "map-coming", style: `min-height:${mapRoom() - 60}px`}, W.busy_map));
    // a map file is held but is not on the page (it matched poorly, or not at all): say so, with the way to the matching screen
    const held = typeof Map2d !== "undefined" && S.geo && !mapShown() ? S.geo : null, J = held && held.join;
    if (held) add(host, el("p", {class: "notice", id: "map-held"}, J && J.matched ? t("map_held", {file: held.file.name, matched: fmt(J.matched), polls: fmt(J.polls)}) : t("map_held_none", {file: held.file.name}),
      " ", el("button", {class: "link onscreen", id: "map-how", onclick: () => show("join")}, W.map_how)));
    if (FLAVOUR === "full") add(host, el("p", {class: "actions"}, mapChooser(held ? W.join_other : W.tiles_choose)));
    if (!S.reading.facts.hasDistrict) return;
    add(host, el("p", {class: "note"}, W.tiles_intro), modeControls(), modeKey());
    // the plan is made for the width the strip will have (a box put where the strip goes says what that is)
    const probe = el("div", {class: "tilewrap"}); add(host, probe);
    const P = tilePlan(Math.max(320, Math.min(probe.clientWidth || 880, 1100)));
    probe.remove();
    // said above the strip, where it is seen whether the strip is one screen or thirty
    const setAll = (on) => { S.tilesAll = on; redo.map(); };
    add(host, tilesPart(P, setAll));
    tileStrip(host, P.groups, {limit: P.limit});
  },
};
/* Beside the pictures: the card of the poll in focus, and under it the marked counts, furthest first. Pointing at a row rings
   its count on the pictures; a click brings its poll into focus. */
function picSide(side) {
  const list = S.marks.filter((m) => picOn(m.r)), hotAll = (u, j) => { for (const cv of $("sec-pictures").querySelectorAll("canvas")) if (cv._hot) cv._hot(u, j); };
  const rowOf = (m, extra) => { const num = picNum(m.u); return el("li", {class: extra ? "ranked-extra" : null}, el("button", {"data-u": m.u, "data-q": m.j,
    onmouseenter: () => hotAll(m.u, m.j), onmouseleave: () => hotAll(-1), onfocus: () => hotAll(m.u, m.j), onblur: () => hotAll(-1), onclick: (ev) => picPick(m.u, ev, m.j)},
    num != null ? el("b", {}, num) : null, el("span", {class: "rk-name"}, m.name, el("span", {class: "id"}, " · " + sumQWords(m.j) + " · " + m.kindWords)), el("span", {class: "rk-z", title: t("pic_tip_sd", {z: zText(m.r.z)})}, zText(m.r.z)))); };
  add(side, el("div", {id: "pic-focus"}), el("h3", {}, W.pic_side_h),
    el("ol", {class: "ranked", id: "chart-ranked"}, ...list.slice(0, 60).map((m) => rowOf(m))),
    list.length > 60 ? el("p", {class: "note onscreen"}, t("ch_ranked_more", {n: fmt(list.length - 60)})) : null);
  side._rest = list.slice(60); side._row = rowOf;
  picSideFill();
}
/* The card of the poll in focus, drawn again when the focus moves; its rows in the list are picked out. */
function picSideFill() {
  const box = $("pic-focus"), u = S.pin;
  if (!box) return;
  box.replaceChildren();
  // while the poll's card is up beside the pointer this one stays away: one card for the poll in focus
  if (cardUp()) box.classList.add("sum-away");
  else if (u >= 0 && u < S.T.U) { const j = picQOf(u), c = card(u, j >= 0 ? j : null, false, true); c.tabIndex = 0; c.setAttribute("role", "button");
    c.addEventListener("click", (e) => { if (!e.target.closest("button")) openPoll(u, j >= 0 ? j : null); });
    c.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target === c) { e.preventDefault(); openPoll(u, j >= 0 ? j : null); } });
    add(box, c); }
  // the list shows the 60 furthest marked counts. A poll in focus from further down has its rows added at the foot while it is in
  // focus, so the poll in focus always has a row; and the list is turned to its first row where that is out of sight.
  const ol = $("chart-ranked"), side = $("pic-side");
  if (ol) for (const li of ol.querySelectorAll("li.ranked-extra")) li.remove();
  if (ol && side && side._rest && u >= 0 && !ol.querySelector(`button[data-u="${u}"]`)) for (const m of side._rest) if (m.u === u) add(ol, side._row(m, true));
  let first = null;
  for (const b of document.querySelectorAll("#chart-ranked button")) { const on = Number(b.dataset.u) === u; b.classList.toggle("on", on); if (on && !first) first = b; }
  if (first && side && side.scrollHeight > side.clientHeight + 4 && getComputedStyle(side).overflowY !== "visible") {
    const r = first.getBoundingClientRect(), q = side.getBoundingClientRect(), c = box.firstElementChild, cardH = c ? c.getBoundingClientRect().height : 0;
    if (r.bottom > q.bottom - 4 || r.top < q.top + 4) { const want = side.scrollTop + r.top - q.top - Math.min(q.height - 60, cardH + 44); if (cardH + 80 < q.height) side.scrollTop = Math.max(0, want); }
  }
}
/* The pictures section: the explorer on the left (chartPart), the poll in focus and the list of marked counts on the right.
   Closed under "More pictures", and drawn when opened: one question against another (pairPart), or for the four other kinds
   one line of the results against another (picContestPair). */
SECTIONS.pictures = {
  name: () => W.sec_pictures,
  has: () => !!S.R || S.T.Q >= 2 || !!S.T.K,
  reserve: () => picsRoom(),
  draw(host) {
    const main = el("div", {class: "picmain"}), side = S.R && S.marks.length ? el("aside", {class: "picside onscreen", id: "pic-side"}) : null;
    add(host, el("h2", {}, W.sec_pictures), el("div", {class: "picgrid" + (side ? "" : " one")}, main, side));
    const b = S.R ? chartPart(main) : null;
    if (S.R && !b) add(main, el("div", {class: "ctl"}, ctlRow(W.pic_far_cap, picFarRow())));
    if (b) pilePart(main);
    if (S.T.K || S.T.Q >= 2) {
      const box = el("div", {class: "morepics"}), more = el("details", {class: "more", id: "more-pictures"}, el("summary", {}, W.more_pictures), box);
      const fill = () => { box.replaceChildren(); if (more.open) (S.T.K ? picContestPair : pairPart)(box); };
      more.open = S.R ? !!S.morePics : S.morePics !== false;   // a file that was not checked: its other picture stands open
      more.addEventListener("toggle", () => { if (S.morePics === more.open) return; S.morePics = more.open; fill(); });
      add(main, more);
      fill();
    }
    if (side) picSide(side);
  },
};
/* The poll in focus changed: each picture paints again only what it draws for that poll, the explorer goes to the poll's
   question where one question is picked, and the card beside the pictures is changed. */
SECTIONS.pictures.focus = () => {
  const host = $("sec-pictures"), b = $("pic-b");
  if (!host) return;
  if (b && b._follow) b._follow();
  for (const cv of host.querySelectorAll("canvas")) if (cv._repin) cv._repin();
  picSideFill();
};
/* A button that opens the computer's file chooser for a map file. (Dropping the file anywhere on the page does the same.) */
function mapChooser(words) {
  const input = el("input", {type: "file", id: "mapfile", hidden: true, multiple: true, accept: ".zip,.geojson,.json,.shp,.shx,.dbf,.prj,.cpg", onchange: (e) => { takeFiles([...e.target.files]); e.target.value = ""; }});
  return el("span", {class: "chooser"}, el("button", {id: "choose-map", onclick: () => input.click()}, words), input);
}
