/* Everything the report says that is not the check itself: is the file sound, does the check fit this file,
   how often it catches a planted swap here, what the marked counts could add up to, and what changed between two files.
   Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Checks) and in Node. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Sniff = node ? require("./engine.js") : root.Sniff, Read = node ? require("./read.js") : root.Read, Kinds = node ? require("./kinds.js") : root.Kinds;
const fin = Number.isFinite, FAR = 6, SEEN = FAR + Sniff.NEAR;   // a swap "can be seen" where it would move the count 9+ standard deviations
const MIN_Q = 2, MIN_POLLS = 100;   // two questions: each is set against the other (a mark there is the whole poll)

// ---------- the table the check reads, from a reading
function prepare(reading) {
  const general = ballotKind(reading);
  if (Kinds.GENERAL.includes(general)) return Kinds.table(reading, general);      // the four other kinds of vote: kinds.js
  const rows = Read.engineRows(reading), fw = reading.labels ? Read.norm(reading.labels[0]) : "";
  const T = Sniff.table(rows, {soft: true, firstWord: fw});
  if (reading.labels) T.labels = reading.labels.slice();
  T.optionNames = T.questions.map((q) => { const C = reading.contests.find((c) => c.two && (c.label === q || String(Number(c.label)) === q)); return C ? C.options.slice() : T.labels.slice(); });
  T.unitOf = new Map(reading.units.map((x, i) => [x.id, i]));
  return T;
}

// ---------- which kind of vote is this?
const GENERIC = /^(first|second|option ?[12]|opt ?[12]|a|b)$/;
/* questions: the same two answers to every question (Yes and No). races: two-way contests whose answers are names. */
function ballotKind(reading) {
  const two = reading.contests.filter((c) => c.two), many = reading.contests.filter((c) => !c.two && c.options.length > 2);
  // The four other kinds (kinds.js). A file with no two-way contest is one of them. A file with one two-way contest whose two
  // names also stand in its one other contest is a run-off with its first round. Anything else is one only when the person says so.
  const can = Kinds.options(reading), want = reading.layout && reading.layout.kind;
  if (can.includes(want)) return want;
  if (!two.length) return can.length ? can[0] : many.length ? "many_options" : "none";
  if (can.includes("rounds") && !want) return "rounds";
  if (reading.layout && reading.layout.kind) return reading.layout.kind;
  // Questions that each have their own pair of answers (Approved or Rejected, Repealed or Maintained, Yes or No, on one ballot) are a
  // vote on questions when every two-way contest has a pair the page knows, and at least one says more than "first" and "second".
  if (!reading.labels) {
    const pair = (C) => [Read.norm(C.options[0]), Read.norm(C.options[1])];
    const known = ([a, b]) => Read.PAIRS.some(([x, y]) => (x === a && y === b) || (x === b && y === a));
    return two.every((C) => known(pair(C))) && two.some((C) => !GENERIC.test(pair(C)[0])) ? "questions" : "races";
  }
  // Answers the page knows as the two sides of a question (Yes and No, For and Against, in several languages) make it a vote on
  // questions. "First" and "second", or two names the page does not know, do not say what kind of vote it is: the page asks.
  const a = Read.norm(reading.labels[0]), b = Read.norm(reading.labels[1]);
  const known = !GENERIC.test(a) && Read.PAIRS.some(([x, y]) => (x === a && y === b) || (x === b && y === a));
  return known ? "questions" : "unknown";
}

// ---------- is the file sound?
function soundness(reading) {
  const {units, contests} = reading, U = units.length, items = [];
  const add = (key, list, n) => { if (n || list.length) items.push({key, n: n != null ? n : list.length, list: list.slice(0, 300)}); };
  if (reading.facts.dupRows) add("repeats", reading.leftOut.filter((x) => x.why === "repeat_poll").map((x) => ({unit: x.text, row: x.row, sheet: x.sheet})), reading.facts.dupRows);
  if (reading.facts.fracCells) add("fractions", [], reading.facts.fracCells);
  if (reading.facts.negCells) add("negative", [], reading.facts.negCells);
  if (reading.facts.textCells) add("words", [], reading.facts.textCells);
  const gaps = [], sumValid = [], overCast = [], sumCast = [], overElectors = [], overVotes = [];
  let castTested = 0, notOn = 0;
  for (let u = 0; u < U; u++) {
    const x = units[u];
    if (!x.reported) continue;
    let most = fin(x.cast) ? x.cast : -1;
    for (const C of contests) {
      const n = C.options.length;
      let sum = 0, have = 0;
      for (let o = 0; o < n; o++) { const v = C.counts[u * n + o]; if (fin(v)) { sum += v; have++; } }
      // In a contest between many names, a blank beside numbers is a name that is not on this poll's ballot (a party with no
      // list in this district): counted apart, and the names that are there are still added up.
      if (have < n && n > 2 && have >= 2) notOn++;
      else if (have < n) { gaps.push({unit: x.id, name: x.name, contest: C.label, have, of: n}); continue; }
      if (fin(C.valid[u]) && C.valid[u] !== sum) sumValid.push({unit: x.id, name: x.name, contest: C.label, sum, stated: C.valid[u]});
      // ballots cast: the question's own figure where the file gives one, the poll's otherwise
      const cast = C.cast && fin(C.cast[u]) ? C.cast[u] : x.cast, rej = fin(C.rejected[u]) ? C.rejected[u] : null;
      if (fin(cast)) {
        if (cast > most) most = cast;
        if (rej != null) castTested++;
        if (rej != null && sum + rej !== cast) sumCast.push({unit: x.id, name: x.name, contest: C.label, sum: sum + rej, stated: cast});
        else if (rej == null && sum > cast) overCast.push({unit: x.id, name: x.name, contest: C.label, sum, stated: cast});
      } else if (fin(x.electors) && sum + (rej || 0) > x.electors) overVotes.push({unit: x.id, name: x.name, contest: C.label, sum: sum + (rej || 0), stated: x.electors});
    }
    if (most >= 0 && fin(x.electors) && most > x.electors) overElectors.push({unit: x.id, name: x.name, sum: most, stated: x.electors});
  }
  add("gaps", gaps); add("sum_valid", sumValid); add("sum_cast", sumCast); add("over_cast", overCast); add("over_electors", overElectors); add("over_electors_votes", overVotes);
  { const sc = items.find((i) => i.key === "sum_cast"); if (sc && sumCast.length > castTested * 0.2) sc.many = true; }
  const zero = reading.notReported.filter((x) => x.why === "all_zero").map((x) => ({unit: units[x.u].id, name: units[x.u].name}));
  add("all_zero", zero);
  return {items, clean: !items.length, checkedCast: reading.facts.hasCast, checkedElectors: reading.facts.hasElectors, waiting: reading.notReported.filter((x) => x.why === "blank").length, notOn};
}

// ---------- does the check fit this file?
/* -> {level: "fits" | "limits" | "untested" | "early" | "no", why: [{key, ...numbers}], limits: [{key, ...numbers}], kind, marks: bool}
   kinds: the table shipped with the page (app/kinds.json) that says which kinds of vote the check has been tested on. */
function verdict(reading, T, R, kinds, far) {
  const SEEN = (far || FAR) + Sniff.NEAR;
  const kind = ballotKind(reading), status = ((kinds && kinds.kinds && kinds.kinds[kind]) || {}).status || "untested";
  const out = {kind, level: "fits", why: [], limits: [], marks: false, provisional: reading.notReported.filter((x) => x.why === "blank").length};
  const reportedPolls = reading.units.filter((x) => x.reported).length;
  if (kind === "none" || kind === "many_options") { out.level = "no"; out.why.push({key: kind === "none" ? "no_two_way" : "only_many_options", contests: reading.contests.length}); return out; }
  if (reading.doubts.includes("fractions")) { out.level = "no"; out.why.push({key: "fractions", n: reading.facts.fracCells}); return out; }
  // candidate races (a file that says races): the party-list check is off by default. Run on races it marked about four times the polls the
  // neighbour check marks for 4 more planted mistakes caught in 100 (base-rate run, Dec 21); the neighbour check runs under "More checks".
  // Choosing party lists on the reading screen turns it on.
  if (reading.layout && reading.layout.declared === "races") { out.level = "untested"; out.kind = "races"; out.why.push({key: "kind_untested", kind: "races"}); return out; }
  if (Kinds.GENERAL.includes(kind)) return verdictGeneral(reading, T, R, kinds, out);
  if (T.Q < MIN_Q) { out.level = "no"; out.why.push({key: "few_questions", n: T.Q, need: MIN_Q}); return out; }
  if (T.enough < MIN_POLLS) { out.level = out.provisional ? "early" : "no"; out.why.push({key: out.provisional ? "early" : "few_polls", n: T.enough, need: MIN_POLLS, reported: reportedPolls, waiting: out.provisional}); if (!out.provisional) out.why[0].least = T.least || 3; return out; }
  if (kind === "unknown") { out.level = "untested"; out.why.push({key: "kind_unknown"}); return out; }
  if (status === "untested" || status === "no") { out.level = status === "no" ? "no" : "untested"; out.why.push({key: "kind_" + status, kind}); return out; }
  out.marks = true;
  if (!R) return out;
  const all = R.counts.length;
  let seen = 0;
  for (const r of R.counts) if (r.totOk && r.zrev >= SEEN) seen++;
  let small = 0, cells = 0;
  for (let u = 0; u < T.U; u++) for (let j = 0; j < T.Q; j++) { if (fin(T.arr[u * T.Q + j])) { cells++; if (!(T.valid[u * T.Q + j] >= Sniff.MIN_N)) small++; } }
  out.numbers = {counts: all, cells, seen, unseen: all - seen, small, notChecked: R.facts.notChecked, rowPolls: R.facts.rowPolls, fit: R.facts.fit};
  if (all - seen > 0) out.limits.push({key: "near_even", n: all - seen, of: all, seen});
  if (small > 0) out.limits.push({key: "small", n: small, min: Sniff.MIN_N});
  if (R.facts.notChecked > 0) out.limits.push({key: "not_checked", n: R.facts.notChecked});
  if (T.Q === 2) out.limits.unshift({key: "two_questions"});
  else if (R.facts.rowPolls > 0) out.limits.push({key: "row_polls", n: R.facts.rowPolls});
  if (!reading.facts.hasPlace) out.limits.push({key: "no_place"});
  if (out.provisional) out.limits.push({key: "provisional", n: out.provisional, of: reading.units.length});
  const weak = !(R.facts.fit.ratio >= 3);
  if (weak) out.limits.unshift({key: "weak_fit", spread: R.facts.fit.spread, miss: R.facts.fit.miss});
  if (status === "limits") out.limits.unshift({key: "kind_limits", kind});
  if (T.Q === 2 || weak || status === "limits" || seen < all * (2 / 3) || (small + R.facts.notChecked) > cells * 0.2) out.level = "limits";
  return out;
}

const fmtN = (n) => Number(n).toLocaleString("en-CA");
/* The four other kinds. There is no pass or fail here: the page gives the rates measured on the files the kind was tried on. */
function verdictGeneral(reading, T, R, kinds, out) {
  const kind = out.kind, info = (kinds && kinds.kinds && kinds.kinds[kind]) || {};
  if (!T.K.units.length || T.enough < MIN_POLLS) { out.level = out.provisional ? "early" : "no"; out.why.push({key: out.provisional ? "early" : "general_few", n: T.enough, need: MIN_POLLS, waiting: out.provisional}); return out; }
  out.marks = true; out.level = "limits";
  if (!R) return out;
  const all = R.counts.length, seen = R.general.seen;
  out.numbers = {counts: all, cells: R.general.cells, seen, unseen: all - seen, small: 0, notChecked: R.facts.notChecked, rowPolls: 0, fit: R.facts.fit, by: R.general.by};
  out.limits.push({key: "kind_" + kind});
  for (const r of info.rates || []) out.limits.push({key: "kind_rate", file: r.file, caught: fmtN(r.caught), planted: fmtN(r.planted_where_a_swap_can_be_seen), testable: r.testable_in_100, all: fmtN(r.caught_over_every_count), every: fmtN(r.planted_over_every_count), marks: r.marks_per_10000});
  out.limits.push({key: "kind_both", both: R.general.by.both, fitted: R.general.by.fitted, mean: R.general.by.mean});
  if (all - seen > 0) out.limits.push({key: "near_even", n: all - seen, of: all, seen});
  if (R.facts.notChecked > 0) out.limits.push({key: "general_not_checked", n: R.facts.notChecked, min: Sniff.MIN_N});
  if (out.provisional) out.limits.push({key: "provisional", n: out.provisional, of: reading.units.length});
  return out;
}
/* The check itself: engine.js for questions, kinds.js for the four other kinds. */
function run(T, far) { return T.K ? Kinds.check(T, far || FAR) : Sniff.run(T, {far: far || FAR}); }

// ---------- how far out the counts sit, in this file
function tails(R) {
  const at = [3, 4, 5, 6], n = [0, 0, 0, 0];
  for (const r of R.counts) { const z = Math.abs(r.z); for (let i = 0; i < 4; i++) if (z >= at[i]) n[i]++; }
  return {counts: R.counts.length, at, n, per10k: n.map((x) => (R.counts.length ? 1e4 * x / R.counts.length : 0))};
}
/* Where this file's rate of marked counts falls among the other votes the same check has been run on. */
function place(rate, reference) {
  const list = reference.per10k, near = (x) => Math.abs(x - rate) <= 0.0051, below = list.filter((x) => x < rate && !near(x)).length, same = list.filter(near).length;   // the list is kept to two decimal places
  const q = (p) => list[Math.min(list.length - 1, Math.floor(p * list.length))];
  return {events: list.length, below, same, above: list.length - below - same, median: q(0.5), q1: q(0.25), q3: q(0.75), max: list[list.length - 1], min: list[0]};
}

// ---------- the planted-swap test: put swaps in, and see how many come back out
function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const SIZE_BINS = [[25, 99], [100, 299], [300, 999], [1000, Infinity]];
function plantedOne(T, R, seed, far) {
  if (T.K) return Kinds.plantedOne(T, R, seed, far, {k: 100});
  const Q = T.Q, pool = R.counts.filter((r) => !r.far && !r.row), k = Math.min(200, Math.max(10, Math.floor(pool.length / 200)), pool.length);
  const rand = rng(seed), idx = pool.map((_, i) => i);
  for (let i = 0; i < k; i++) { const j = i + Math.floor(rand() * (idx.length - i)); const t = idx[i]; idx[i] = idx[j]; idx[j] = t; }
  const V = Object.assign({}, T, {arr: T.arr.slice(), o1: T.o1.slice(), o2: T.o2.slice()}), picked = new Map();
  for (let i = 0; i < k; i++) { const r = pool[idx[i]], key = r.u * Q + r.j; picked.set(key, r); V.o1[key] = T.o2[key]; V.o2[key] = T.o1[key]; V.arr[key] = 1 - T.arr[key]; }
  const SEEN = (far || FAR) + Sniff.NEAR;
  const X = Sniff.run(V, {far: far || FAR}), now = new Map(X.marked.map((r) => [r.u * Q + r.j, r])), before = new Set(R.marked.map((r) => r.u * Q + r.j));
  const bins = SIZE_BINS.map(() => ({planted: 0, caught: 0, swapped: 0}));
  const tot = {planted: 0, seen: 0, seenCaught: 0, seenSwapped: 0, unseen: 0, unseenCaught: 0, falseAlarms: 0, hidden: 0, bins};
  for (const [key, r] of picked) {
    const seen = r.totOk && r.zrev >= SEEN, hit = now.get(key);
    tot.planted++;
    if (seen) { tot.seen++; if (hit) { tot.seenCaught++; if (hit.kind === "swapped") tot.seenSwapped++; } } else { tot.unseen++; if (hit) tot.unseenCaught++; }
    const b = SIZE_BINS.findIndex(([lo, hi]) => r.n >= lo && r.n <= hi);
    if (b >= 0) { bins[b].planted++; if (hit) { bins[b].caught++; if (hit.kind === "swapped") bins[b].swapped++; } }
  }
  for (const key of now.keys()) if (!picked.has(key) && !before.has(key)) tot.falseAlarms++;
  for (const key of before) if (!now.has(key)) tot.hidden++;
  return tot;
}
function plantedSum(parts) {
  const tot = {planted: 0, seen: 0, seenCaught: 0, seenSwapped: 0, unseen: 0, unseenCaught: 0, falseAlarms: 0, hidden: 0, bins: SIZE_BINS.map(([lo, hi]) => ({lo, hi, planted: 0, caught: 0, swapped: 0})), runs: parts.length};
  for (const p of parts) { for (const k of ["planted", "seen", "seenCaught", "seenSwapped", "unseen", "unseenCaught", "falseAlarms", "hidden"]) tot[k] += p[k]; p.bins.forEach((b, i) => { tot.bins[i].planted += b.planted; tot.bins[i].caught += b.caught; tot.bins[i].swapped += b.swapped; }); }
  return tot;
}
const PLANT_SEEDS = [1, 2, 3];
function planted(T, R, far) { return plantedSum(PLANT_SEEDS.map((s) => plantedOne(T, R, s, far))); }

// ---------- what the marked counts could add up to
/* For each question: the totals in this file, and the totals if every count marked as looking swapped were swapped. */
function effect(T, R) {
  const Q = T.Q, out = [];
  for (let j = 0; j < Q; j++) {
    let a = 0, b = 0, move = 0, n = 0;
    for (let u = 0; u < T.U; u++) { const k = u * Q + j; if (fin(T.o1[k])) { a += T.o1[k]; b += T.o2[k]; } }
    for (const r of R.marked) if (r.j === j && r.kind === "swapped") { move += r.b - r.a; n++; }
    const margin = a - b, after = margin + 2 * move;
    out.push({j, first: a, second: b, margin, swapped: n, net: 2 * move, after, flips: n > 0 && Math.sign(margin) !== Math.sign(after)});
  }
  return {questions: out, flips: out.filter((x) => x.flips).length, swapped: out.reduce((s, x) => s + x.swapped, 0)};
}

/* The four other kinds: who has the most votes in each contest, in the whole file and in each district the file names,
   as the file stands and with every count that looks swapped put right. A swap is put right once: at one poll, in one
   contest, a second pair that shares a candidate or party with a pair already put right is left alone. */
function effectGeneral(T, R) {
  const K = T.K, n = K.n, names = [...new Set(K.style)], byDistrict = names.length > 1, where = [];
  let swapped = 0, places = 0;
  for (const c of K.order) {
    const C = K.contests[c]; if (!C.test) continue;
    const m = C.m, A = K.V[c], B = A.slice(), used = new Map();
    for (const r of R.marked) {
      if (r.c !== c || r.kind !== "swapped") continue;
      const u = used.get(r.u) || used.set(r.u, new Set()).get(r.u);
      if (u.has(r.A) || u.has(r.B)) continue;
      u.add(r.A); u.add(r.B); swapped++;
      const x = B[r.u * m + r.A]; B[r.u * m + r.A] = B[r.u * m + r.B]; B[r.u * m + r.B] = x;
    }
    const sums = new Map(), put = (g, i) => { let s = sums.get(g); if (!s) sums.set(g, s = {a: new Float64Array(m), b: new Float64Array(m), in: new Set()}); for (let j = 0; j < m; j++) { const k = i * m + j; if (fin(A[k])) { s.a[j] += A[k]; s.in.add(j); } if (fin(B[k])) s.b[j] += B[k]; } };
    for (let i = 0; i < n; i++) { put("", i); if (byDistrict) put("d:" + K.style[i], i); }
    // a contest whose candidates differ from district to district has no leader over the whole file
    const local = byDistrict && [...sums].filter(([g]) => g).every(([, s]) => [...s.in].every((j) => [...sums].filter(([g2, s2]) => g2 && s2.in.has(j)).length === 1));
    for (const [g, s] of sums) {
      if (!g && local) continue;
      const top = (v) => { let k = -1; for (let j = 0; j < m; j++) if (v[j] > 0 && (k < 0 || v[j] > v[k])) k = j; return k; }, x = top(s.a), y = top(s.b);
      if (x < 0) continue;
      places++;
      const second = (v, k) => { let q = -1; for (let j = 0; j < m; j++) if (j !== k && (q < 0 || v[j] > v[q])) q = j; return q < 0 ? 0 : v[q]; };
      if (x !== y) where.push({contest: C.label, district: g ? g.slice(2) : null, before: C.opts[x], after: C.opts[y], lead: s.a[x] - second(s.a, x), leadAfter: s.b[y] - second(s.b, y)});
    }
  }
  return {questions: [], flips: where.length, swapped, general: {where, places, districts: byDistrict ? names.length : 0}};
}

// ---------- two copies of the results: every count that differs
function compare(A, B) {
  const ua = new Map(A.units.map((x, i) => [x.id, i])), ub = new Map(B.units.map((x, i) => [x.id, i]));
  const cb = new Map(B.contests.map((c) => [Read.norm(c.label), c]));
  const changed = [], onlyA = [], onlyB = [], contestsOnlyA = [], contestsOnlyB = [], renamed = [], namesDiffer = [];
  for (const x of A.units) if (!ub.has(x.id)) onlyA.push({unit: x.id, name: x.name});
  for (const x of B.units) if (!ua.has(x.id)) onlyB.push({unit: x.id, name: x.name});
  const seenB = new Set();
  let same = 0, filled = 0;
  for (const C of A.contests) {
    const D = cb.get(Read.norm(C.label));
    if (!D) { contestsOnlyA.push(C.label); continue; }
    seenB.add(D);
    const od = new Map(D.options.map((o, i) => [Read.norm(o), i]));
    if (C.options.some((name) => !od.has(Read.norm(name)))) {
      const sa = C.options.map(Read.sideOf), sb = D.options.map(Read.sideOf);
      const sides = C.options.length === 2 && D.options.length === 2 && sa[0] + sa[1] === 1 && sb[0] + sb[1] === 1;
      if (sides) { od.clear(); C.options.forEach((name, o) => od.set(Read.norm(name), sb.indexOf(sa[o]))); if (!renamed.length) renamed.push({a: C.options.slice(), b: sa.map((k) => D.options[sb.indexOf(k)])}); }
      else namesDiffer.push({contest: C.label, a: C.options.slice(), b: D.options.slice()});
    }
    C.options.forEach((name, o) => {
      const p = od.get(Read.norm(name));
      if (p == null) return;                       // an answer the other file does not have: said in words, not listed as thousands of emptied numbers
      for (const [id, u] of ua) {
        const v = ub.get(id); if (v == null) continue;
        const a = C.counts[u * C.options.length + o], b = p == null ? NaN : D.counts[v * D.options.length + p];
        if (!fin(a) && !fin(b)) continue;
        if (a === b) { same++; continue; }
        if (!fin(a) && fin(b)) { filled++; changed.push({unit: id, name: A.units[u].name, contest: C.label, option: name, a: null, b, diff: b, kind: "filled"}); continue; }
        changed.push({unit: id, name: A.units[u].name, contest: C.label, option: name, a, b: fin(b) ? b : null, diff: fin(b) ? b - a : -a, kind: fin(b) ? "changed" : "emptied"});
      }
    });
  }
  for (const D of B.contests) if (!seenB.has(D)) contestsOnlyB.push(D.label);
  changed.sort((p, q) => (p.kind === "filled") - (q.kind === "filled") || Math.abs(q.diff) - Math.abs(p.diff));
  // a count is one question at one poll: how many counts hold a number that differs, and how many were filled in
  const pairs = (kind) => new Set(changed.filter((x) => (x.kind === "filled") === kind).map((x) => x.unit + "\u0000" + x.contest)).size;
  return {changed, same, filled, altered: changed.length - filled, alteredCounts: pairs(false), filledCounts: pairs(true), onlyA, onlyB, contestsOnlyA, contestsOnlyB, renamed, namesDiffer};
}
/* The marked counts of an earlier run against this one. key: poll id + question. */
function marksDelta(prev, now) {
  const key = (x) => x.unit + "\u0000" + x.q, was = new Map(prev.map((x) => [key(x), x])), is = new Map(now.map((x) => [key(x), x]));
  const fresh = [], gone = [], kept = [];
  for (const [k, x] of is) (was.has(k) ? kept : fresh).push(x);
  for (const [k, x] of was) if (!is.has(k)) gone.push(x);
  return {fresh, gone, kept};
}

// ---------- a fingerprint of a file's bytes (SHA-256), so a printout can be tied to the file it came from
const K = new Uint32Array([0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]);
function sha256(bytes) {
  const b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes), len = b.length, total = ((len + 9 + 63) >> 6) << 6;
  const m = new Uint8Array(total); m.set(b); m[len] = 0x80;
  const dv = new DataView(m.buffer); dv.setUint32(total - 8, Math.floor(len / 0x20000000)); dv.setUint32(total - 4, (len << 3) >>> 0);
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]), w = new Uint32Array(64);
  for (let off = 0; off < total; off += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
    for (let i = 16; i < 64; i++) { const x = w[i - 15], y = w[i - 2]; w[i] = (w[i - 16] + ((x >>> 7 | x << 25) ^ (x >>> 18 | x << 14) ^ (x >>> 3)) + w[i - 7] + ((y >>> 17 | y << 15) ^ (y >>> 19 | y << 13) ^ (y >>> 10))) >>> 0; }
    let [a, bb, c, d, e, f, g, hh] = h;
    for (let i = 0; i < 64; i++) {
      const t1 = (hh + ((e >>> 6 | e << 26) ^ (e >>> 11 | e << 21) ^ (e >>> 25 | e << 7)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
      const t2 = (((a >>> 2 | a << 30) ^ (a >>> 13 | a << 19) ^ (a >>> 22 | a << 10)) + ((a & bb) ^ (a & c) ^ (bb & c))) >>> 0;
      hh = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = bb; bb = a; a = (t1 + t2) >>> 0;
    }
    h[0] += a; h[1] += bb; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
  }
  return [...h].map((x) => x.toString(16).padStart(8, "0")).join("");
}

const api = {prepare, run, ballotKind, soundness, verdict, tails, place, planted, plantedOne, plantedSum, PLANT_SEEDS, SIZE_BINS, effect, effectGeneral, compare, marksDelta, sha256, FAR, SEEN, MIN_Q, MIN_POLLS};
if (node) module.exports = api; else root.Checks = api;
})(typeof window !== "undefined" ? window : globalThis);
