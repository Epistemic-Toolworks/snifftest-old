/* The study table, and what the study's checks share: numpy's small rules, and the adapter that makes the table from a reading.
   The study (study/*.py) runs its checks on a "table" that one of its readers makes from a published file. The checks that were
   carried into the page (rows.js, totals.js, and the ones other builders write) read that same table, so the same rules and
   cut-offs give the same marks. Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Study) and in Node.

   THE TABLE (all the checks read this)
     { n, kind, order: [contest names, in the file's order], ids: string[n], muni: string[n] | null, grp: string[n], style: string[n],
       contests: { [name]: { opts: string[], m, V: Float64Array(n * m) (NaN = not on the ballot there), ref: string | null, family?: "q" | "office",
                             main?: Map(style -> [option numbers, ascending]) } },
       why?: string (set when kind is null: the page cannot say what kind of vote this is), muniWhy?: string (set when muni is null), units?, pageKind? }
     kind: "questions" | "rounds" | "lists" | "two_votes" | "races" | "mixed" (the page calls "mixed" "contests").
     muni: the smallest published area that groups polls; when the file names none, blocks of 8 polls in the file's order (muniFrom "order").
     grp: the file's own type of poll; style: the area inside which the same options are on the ballot, or "all".
     main: filled by ensureMain(table) (study/engine.py Kind.main); a check run on a changed copy of a table should be given the
     original's main (copy the field) as the study does, where its Kind is made once from the file as published.

   numpy and pandas rules copied here (each is noted where it is used): median of an even count is the mean of the two middle values;
   mad is 1.4826 times the median distance from the median; quantiles are linear (numpy's lerp, which counts back from the upper value
   at or above one half); digitize puts x in bin i when edges[i-1] <= x < edges[i]; factorize numbers values in order of first appearance. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const fin = Number.isFinite;
const MIN_N = 25, MAIN = 0.05, INPUT = 0.02, MAXMAIN = 6, TYPE_LEAST = 150;

// ---------- numpy / pandas rules
function sortedCopy(a) { const s = Float64Array.from(a); s.sort(); return s; }          // typed-array sort is numeric; NaN goes last, as in numpy
/* np.median: NaN if any value is NaN, NaN for an empty list. */
function median(a) {
  const n = a.length;
  if (!n) return NaN;
  const s = sortedCopy(a);
  if (Number.isNaN(s[n - 1])) return NaN;
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
}
/* study/engine.py: mad = 1.4826 * median(|r - median(r)|); NaN for an empty list. */
function mad(r) {
  if (!r.length) return NaN;
  const m = median(r), d = new Float64Array(r.length);
  for (let i = 0; i < r.length; i++) d[i] = Math.abs(r[i] - m);
  return 1.4826 * median(d);
}
/* np.quantile(x, p) (method "linear") of an already sorted list. */
function quantileSorted(s, p) {
  const n = s.length;
  if (!n) return NaN;
  const h = (n - 1) * p, lo = Math.min(Math.max(Math.floor(h), 0), n - 1), hi = Math.min(lo + 1, n - 1), t = h - lo, a = s[lo], b = s[hi], diff = b - a;
  return t >= 0.5 ? b - diff * (1 - t) : a + diff * t;       // numpy's _lerp: counts back from b at t >= 0.5
}
function quantile(a, p) { return quantileSorted(sortedCopy(a), p); }
/* np.digitize(x, edges) with right = False: i such that edges[i-1] <= x < edges[i]; NaN goes past the last edge, as numpy's searchsorted puts it. */
function digitize(x, edges) {
  if (Number.isNaN(x)) return edges.length;
  let lo = 0, hi = edges.length;                     // the number of edges that are <= x
  while (lo < hi) { const mid = (lo + hi) >> 1; if (edges[mid] <= x) lo = mid + 1; else hi = mid; }
  return lo;
}
/* pandas.factorize: codes in order of first appearance (null and undefined get -1). -> {codes: Int32Array, uniques: [...]} */
function factorize(list) {
  const at = new Map(), uniques = [], codes = new Int32Array(list.length);
  for (let i = 0; i < list.length; i++) {
    const x = list[i];
    if (x == null) { codes[i] = -1; continue; }
    let k = at.get(x);
    if (k === undefined) { k = uniques.length; at.set(x, k); uniques.push(x); }
    codes[i] = k;
  }
  return {codes, uniques};
}
/* study/study.py types(): a type with fewer than 150 polls (counted over the whole file) joins "other types". */
function types(list, least) {
  least = least == null ? TYPE_LEAST : least;
  const n = new Map(), s = list.map(String);
  for (const t of s) n.set(t, (n.get(t) || 0) + 1);
  return s.map((t) => (n.get(t) >= least ? t : "other types"));
}

// ---------- the table
const contestsOf = (table) => table.order || Object.keys(table.contests);
/* study/engine.py E.totals: the valid total of every contest at every poll (NaN counts as nothing). -> {name: Float64Array(n)} */
function totals(table) {
  const out = {};
  for (const c of contestsOf(table)) {
    const {V, m} = table.contests[c], t = new Float64Array(table.n);
    for (let i = 0; i < table.n; i++) { let s = 0; for (let j = 0; j < m; j++) { const v = V[i * m + j]; if (v === v) s += v; } t[i] = s; }
    out[c] = t;
  }
  return out;
}
/* study/engine.py Kind.__init__, the part that decides K.main: for each contest and each ballot style, the options that are "main".
   An option is on the ballot in a style where any poll has a number for it and the style's total for it is above zero. Its share is its total
   over the style's total of all options (at least 1). The main options are the six biggest with a share of 5% or more; a two-way contest has
   both options as main when both are on the ballot there, and none otherwise.
   Ties in share: numpy sorts with an unstable quicksort; here a tie goes to the lower option number. Only a tie on the sixth place can matter.
   -> Map(style -> [option numbers]); also stored as table.contests[c].main. */
function mainOf(table, c) {
  const C = table.contests[c], m = C.m, V = C.V, n = table.n, rowsOf = new Map();
  for (let i = 0; i < n; i++) { const s = table.style[i]; let r = rowsOf.get(s); if (!r) rowsOf.set(s, r = []); r.push(i); }
  const out = new Map();
  for (const [s, rows] of rowsOf) {
    const tot = new Float64Array(m), any = new Uint8Array(m);
    for (const i of rows) for (let j = 0; j < m; j++) { const v = V[i * m + j]; if (v === v) { tot[j] += v; any[j] = 1; } }
    let sum = 0;
    for (let j = 0; j < m; j++) sum += tot[j];
    sum = Math.max(sum, 1);
    const on = new Uint8Array(m), sh = new Float64Array(m);
    for (let j = 0; j < m; j++) { on[j] = any[j] === 1 && tot[j] > 0 ? 1 : 0; sh[j] = on[j] ? tot[j] / sum : 0; }
    const order = Array.from({length: m}, (_, j) => j).sort((a, b) => sh[b] - sh[a] || a - b);
    let main = order.slice(0, MAXMAIN).filter((j) => sh[j] >= MAIN).sort((a, b) => a - b);
    if (m === 2) main = on[0] && on[1] ? [0, 1] : [];
    out.set(s, main);
  }
  C.main = out;
  return out;
}
/* Fill in contests[c].main for every contest that has none (or all of them with force). Returns the table. */
function ensureMain(table, force) {
  for (const c of contestsOf(table)) if (force || !table.contests[c].main) mainOf(table, c);
  return table;
}
/* The options that are main for each poll: Uint8Array(m) for each style. */
function mainMasks(table, c) {
  const C = table.contests[c], out = new Map();
  for (const [s, js] of C.main) { const k = new Uint8Array(C.m); for (const j of js) k[j] = 1; out.set(s, k); }
  return out;
}
/* study/sweep.py set_refs: the reference contest of the total check, for files that are not two rounds or two votes.
   A question is set against the question with the most valid votes in the file; a contest for an office against the office contest with the
   most valid votes (the largest of a family against the second largest, since it cannot be its own reference). A contest alone in its family is
   set against the largest contest of the other family; alone in the file: none. Ties: the first in the file's order.
   fam(name) says whether a contest is a question; the study's readers name questions "Q...", so that is the default. */
function setRefs(table, fam) {
  fam = fam || ((c) => c.charAt(0) === "Q");
  const names = contestsOf(table), tot = {}, out = {};
  for (const c of names) { const {V} = table.contests[c]; let s = 0; for (let k = 0; k < V.length; k++) if (V[k] === V[k]) s += V[k]; tot[c] = s; }
  for (const c of names) {
    let mine = names.filter((o) => o !== c && fam(o) === fam(c));
    if (!mine.length) mine = names.filter((o) => o !== c);
    let best = null;
    for (const o of mine) if (best === null || tot[o] > tot[best]) best = o;
    out[c] = best;
  }
  return out;
}
/* study/engine.py Kind: how many polls are in each area; used to say "alone in its area". -> Int32Array(n) of codes and a count for each code. */
function muniCodes(table) {
  const f = factorize(table.muni), size = new Int32Array(f.uniques.length);
  for (const k of f.codes) if (k >= 0) size[k]++;
  return {codes: f.codes, size, count: f.uniques.length};
}
const keyOf = (i, c) => i + "|" + c;
const parseKey = (k) => { const at = k.indexOf("|"); return [Number(k.slice(0, at)), k.slice(at + 1)]; };

// ---------- from a reading (read.js) to the study table
const checks = () => (node ? require("./checks.js") : root.Checks);
const readMod = () => (node ? require("./read.js") : root.Read);
const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
/* A question has two options that are the two sides of a vote (Yes and No, For and Against, in several languages). */
function isQuestion(C) {
  if (C.options.length !== 2) return false;
  const R = readMod(), a = R.sideOf(C.options[0]), b = R.sideOf(C.options[1]);
  return a >= 0 && b >= 0 && a !== b;
}
/* The study's "style": the area inside which the same options are on the ballot. The page takes it from the file's ballot column
   (docs/INPUT.md); a file without one has a single style. */
/* How many names are on the ballot in an area, on average (a name is on it where any of the area's polls has a number for it). */
const RACE_NAMES = 7, ORDER_BLOCK = 8;
function namesPerArea(C, level) {
  const per = new Map();
  for (let i = 0; i < level.length; i++) { let s = per.get(level[i]); if (!s) per.set(level[i], s = new Set()); for (let j = 0; j < C.m; j++) if (C.V[i * C.m + j] === C.V[i * C.m + j]) s.add(j); }
  let k = 0; for (const s of per.values()) k += s.size;
  return per.size ? k / per.size : 0;
}
const UNSUPPORTED = {none: "the page found no contest to check", many_options: "the page found only contests with many options and no two-way contest to start from", unknown: "the page cannot tell what kind of vote this is (the two answers are not names it knows)"};
/* A reading -> the study table. opts.pageKind: the kind to use instead of Checks.ballotKind(reading).
   Choices made here (the lead may want to see them):
     polls: the polls that have reported (units[].reported), as kinds.js does; counts that are not whole numbers of zero or more are NaN.
     contests: questions and races: the two-way contests; the others: every contest with two or more options. For "rounds" the two-way contest
       is "round2" (its reference is the other contest), as in kinds.js.
     kind: the page's kind, with "contests" called "mixed". One contest between three or more names, with districts whose candidates differ, is
       "races" (what the study calls a file with one contest per district); with no such districts it stays "lists".
     refs: set_refs for questions and mixed (a contest is a question when its two options are the two sides of a vote); round2 -> round1; the two
       votes each other's; none otherwise.
     muni: the smaller of the file's area columns (two can be named: a constituency and its towns). A poll with no area is in an area of its own.
       No area column (or one area only): blocks of 8 polls in the file's order, and muniFrom = "order" (otherwise "areas").
     grp: the poll's type, with types under 150 polls pooled for rounds, lists and two votes, as the study does; the other kinds keep the types as they are.
     style: the district when candidates differ by district, else "all". */
function fromReading(reading, opts) {
  opts = opts || {};
  const pageKind = opts.pageKind || checks().ballotKind(reading);
  const base = {pageKind, kind: null, n: 0, order: [], ids: [], muni: null, grp: [], style: [], contests: {}, units: [], why: ""};
  if (UNSUPPORTED[pageKind] || !["questions", "races", "rounds", "two_votes", "lists", "contests"].includes(pageKind)) { base.why = UNSUPPORTED[pageKind] || "the page has no check for this kind of vote (" + pageKind + ")"; return base; }
  const rows = [];
  reading.units.forEach((x, u) => { if (x.reported) rows.push(u); });
  // Questions or two-way races with other contests beside them (a governor's race on the same ballot as two questions): every contest is
  // kept and the file is "mixed", as the study reads such files. The shipped check still reads only the two-way contests (checks.js).
  const all = reading.contests.filter((C) => C.options.length >= 2), twoOnly = reading.contests.filter((C) => C.two);
  const besides = pageKind === "questions" ? all.some((C) => !isQuestion(C)) : pageKind === "races" ? all.length >= 2 : false;
  const n = rows.length, many = (pageKind === "questions" || pageKind === "races") && !besides ? twoOnly : all;
  const contests = {}, order = [];
  for (const C of many) {
    const m = C.options.length, V = new Float64Array(n * m);
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) { const v = C.counts[rows[i] * m + j]; V[i * m + j] = fin(v) && v >= 0 && Number.isInteger(v) ? v : NaN; }
    contests[C.label] = {opts: C.options.slice(), m, V, ref: null, family: isQuestion(C) ? "q" : "office"};
    order.push(C.label);
  }
  const units = rows.map((u) => reading.units[u]);
  const district = units.map((x) => clean(x.district));
  let kind = pageKind === "contests" || besides ? "mixed" : pageKind;
  if (kind === "rounds") {
    const r2 = order.find((c) => contests[c].m === 2), r1 = order.find((c) => c !== r2);
    if (r2 == null || r1 == null) { base.why = "two rounds need one two-way contest and one other contest"; return base; }
    contests[r2].ref = r1;
    order.splice(0, order.length, r2, r1);
  } else if (kind === "two_votes") {
    for (const c of order) contests[c].ref = order.find((o) => o !== c) || null;
  } else if (kind === "questions" || kind === "mixed") {
    const table0 = {order, contests}, refs = setRefs(table0, (c) => (kind === "questions" ? true : contests[c].family === "q"));
    for (const c of order) contests[c].ref = refs[c];
  }
  // The poll's area (its neighbourhood) and its ballot area (inside which the same names are on the ballot) are columns of the file
  // (docs/INPUT.md): area, or else district; ballot. Nothing is guessed.
  const area = units.map((x) => clean(x.area)), ballotCol = units.map((x) => clean(x.ballot)), distinct = (list) => new Set(list.filter(Boolean)).size;
  const fine = distinct(area) >= 2 ? area : distinct(district) >= 2 ? district : null;
  const alone = (l) => l.map((d, i) => d || "\u0000alone " + units[i].id);
  // No area column (or one area for every poll): each poll's neighbours are the polls listed next to it in the file, in blocks of 8 in the
  // file's order. Files list their polls area by area, so these are mostly the same area. Measured on the 17 sample files the check can read
  // (their real areas taken away): 48 in 100 planted slips caught, against 49 with the real areas, at 37 marks in 10,000 rows against 27.
  let muni = null, muniWhy = "", muniFrom = "areas";
  if (fine) muni = alone(fine);
  else { muni = units.map((x, i) => "\u0000next " + Math.floor(i / ORDER_BLOCK)); muniFrom = "order"; }
  const cs = order.map((c) => contests[c]);
  const differ = distinct(ballotCol) >= 2;
  const style = differ ? alone(ballotCol) : new Array(n).fill("all");
  // a file that says "races" is races; one that says "lists" stays lists; without a kind column, each district electing its own member
  // from a few names is races (the study's files of races have 3 to 4 names on a district's ballot on average)
  const declared = reading.layout && reading.layout.declared;
  if (kind === "lists" && (declared === "races" || (!declared && differ && namesPerArea(cs[0], ballotCol) < RACE_NAMES))) kind = "races";
  const rawType = units.map((x) => clean(x.type) || "all");
  const grp = ["rounds", "lists", "two_votes"].includes(kind) ? types(rawType) : rawType;
  return Object.assign(base, {kind, n, order, ids: units.map((x) => String(x.id)), muni, muniWhy, muniFrom, grp, style, contests, units: rows, why: ""});
}

const api = {MIN_N, TYPE_LEAST, median, mad, quantile, quantileSorted, digitize, factorize, types, totals, mainOf, ensureMain, mainMasks, setRefs, muniCodes, keyOf, parseKey,
  fromReading, isQuestion, namesPerArea, RACE_NAMES, ORDER_BLOCK, contestsOf};
if (node) module.exports = api; else root.Study = api;
})(typeof window !== "undefined" ? window : globalThis);
