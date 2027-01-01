/* The neighbour check ("rows"): every row of every poll against the same row at the polls next to it.
   Carried over from study/slips.py (rows_check, rows_marks) with its cut-offs, step for step. The study measured it on 776 files.

   WHAT IT DOES
     For every poll with 25 or more valid votes, in every contest with three or more options, each option's number v is set against e, the
     number expected from the other polls in the same area ("muni"): the poll's valid total times the option's share at the other polls of the
     area, with that share pulled towards the share in the wider group (the ballot style) while the area is small (KAPPA = 200 ballots' weight).
     The distance is d = 2 (sqrt(v) - sqrt(e)), about one unit of counting noise. Its centre and spread are measured on the file itself, among
     rows that expected about as many votes (12 bands of e, a band needs 200 rows, otherwise the nearest band is used); the spread is never under 1.
     z = (d - centre) / spread.
     Two kinds of mark (the "looser" rule, which is the one the page ships):
       exchanged: a row far too high (z >= 6 and 25+ votes above e) and a row short at the same poll (z <= -3) that both fit again (z within 3)
                  once their two numbers are put in each other's place; at least one of the two must not be a main option (two main options trading
                  numbers is the question-to-question check's job).
       empty:     a row far too low (z <= -6, 25+ votes below e).
     The "stricter" rule marks an empty row only if it holds at most a tenth of what is expected. "high" (every row far too high, matched or not)
     is kept only because the study printed it (rows_loose = high + empty); the page does not use it.
     Candidate races (kind "races"): the study's rule is NOT shipped as it ran. The audit found that in races it mostly marks places that vote
     differently (a reserve, a remote village), above all stations alone in their area, which are compared with the whole district. So a station
     is marked only if at least one other station lies in its own area (gate (a) of study/races_gate.py). Gate (b) of that file needs an earlier
     election's file for the same stations, which the page does not have, and is left out. The ungated marks are kept in `sets` so the study can be matched.

   INTERFACE
     Rows.check(table, opts) -> {
       ok,            false when the check cannot run on this table; `why` says why in plain words. Then marks is [] and the sets are empty.
       why,
       kind,          the table's kind
       gate,          {on: bool, dropped: n} (gate (a) for races; on by default for races; opts.gate = false turns it off)
       R,             every scored row, columns in the order contest, poll, option: {n, contests: [names], c: Uint16Array (index into contests),
                      i: Int32Array (poll), j: Uint16Array (option), v, e, z: Float64Array, main: Uint8Array (1 = a main option here)}
       score(c, v, e) -> z, for any other number v on a row of contest c (name or index) that expects e (what rows_check's score returns)
       checked,       how many (poll, contest) units were scored (the study's "checked")
       sets: {looser: {exchanged, empty, high}, stricter: {exchanged, empty, high}}   Sets of "i|c" keys (Study.keyOf), NOT gated
       gated: the same shape, with the gate applied (equal to sets when the gate is off)
       marks: [{i, c, id, kinds: ["exchanged"|"empty"...], strict: bool, exchanged: [{high: {j, v, e, z}, short: {j, v, e, z}}], empty: [{j, v, e, z}]}]
              the page's marks: looser exchanged + empty, after the gate; strict = also marked by the stricter rule
       perTenThousand: marks per 10,000 units scored, gated
     }
     Rows.studySets(result, gated) -> {rows, rows_strict, rows_loose}: Sets of "i|c" in the study's names (rows = looser exchanged + empty;
     rows_strict = exchanged + stricter empty; rows_loose = high + empty).
     Rows.canRun(table) -> "" or the reason the check cannot run. Rows.CARD, Rows.RACES_NOTE: the words for the screen.
     The runs check calls Rows.check and reads R and score. Both stay as documented here.
   Pure JavaScript on typed arrays; a 300,000-poll file takes seconds. Works in a browser (window.Rows) and in Node. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Study = node ? require("./study.js") : root.Study;
const FAR = 6, NEAR = 3, MIN_N = 25, MIN_DIFF = 25, KAPPA = 200, MIN_BAND = 200, LOW_LOOSE = 9e9, LOW_STRICT = 0.1;
const EDGES = [0, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1e12];

const CARD = {
  id: "rows",
  title: "Each row against its neighbours",
  number: "How many votes each option got at a poll, set against how many it would have got if the poll had voted like the other polls in its area.",
  why: "A number keyed on the wrong row, or left at zero, sits far from what the polls around it point to.",
  means: "Check this poll against the paper count sheet. Either two rows look as if their numbers were put in each other's place, or one row is far lower than the polls around it make usual.",
  limits: [
    "A place that really votes differently, such as a reserve or a small village, can be marked too.",
    "Two big options that trade numbers are not seen here; the question-to-question check looks for that.",
    "It reads polls with 25 or more valid votes, in contests with three or more options.",
    "It cannot say which of two rows holds the mistake, or that there is one.",
  ],
  needs: "A contest with three or more options. A district, town or ward for each poll helps; without one, each poll is set against the 8 polls listed next to it in the file.",
};
const RACES_NOTE = "In a race between candidates this check compares each station with the other stations in its own area, so places that really vote differently can be marked. A station that has no other station in its area is not marked.";

class RowsError extends Error {}

/* A vote on one or two questions, each with two answers. The question-to-question check has too few questions there to see two answers
   that trade places (none with one question; with two, it cannot say which), so here the neighbour check scores the two answers too and
   looks for that one thing: Yes and No exchanged. It looks for no low rows in them. Not part of the study's rows_check. */
function twoAnswers(table) {
  if (!table || table.kind !== "questions") return false;
  const cs = Study.contestsOf(table);
  return cs.length >= 1 && cs.length <= 2 && cs.every((c) => table.contests[c].m === 2);
}
const TWO_NOTE = "This vote has one or two questions, so this check also looks for a poll whose two numbers look as if they were put in each other's place: far from the polls in its area, and back in line once the two trade places. A place that really votes the other way from its neighbours can be marked.";
const TWO_LIMITS = [
  "A place that really votes differently from its area, such as a big city, a college town or a care home, can be marked too. Where the vote has two questions, a poll that is off from its area on both is not marked: a slip is on one.",
  "A poll that votes close to half and half looks much the same with its two numbers in each other's place, so such a slip there is not seen.",
  "It reads polls with 25 or more valid votes.",
  "It cannot say that there is a mistake, only where to look.",
];

/* The reason the check cannot run on this table, or "". opts.many: only on contests with three or more options (the runs check, and the study's
   own check: opts.two = false). */
function canRun(table, opts) {
  opts = opts || {};
  if (!table || !table.kind) return (table && table.why) || "the page does not know what kind of vote this is";
  if (!table.muni) return table.muniWhy || "the file names no area for its polls, so the neighbours of a poll cannot be told";
  if (!Study.contestsOf(table).some((c) => table.contests[c].m > 2) && !(twoAnswers(table) && !opts.many && opts.two !== false)) return "no contest has three or more options";
  return "";
}

/* The area a poll is compared with: its own town (muni) and, since 21 Dec 2026, only the polls of that town that have the same ballot
   (style). A town split between constituencies (Paris: 18; Zagreb; Budapest) has different candidates or lists on each side, and a poll
   compared with the other side's candidates is marked for nothing. study: true gives the study's own areas (the town alone), for the
   parity tests. */
function areaCodes(table, study) {
  if (study || !table.style) return Study.muniCodes(table);
  const key = table.muni.map((m, i) => (m === null || m === undefined || m === "" ? m : m + "\u0001" + table.style[i]));
  return Study.muniCodes(Object.assign({}, table, {muni: key}));
}

/* study/slips.py rows_check. -> {R, stats} (stats[c] = {ce, sd}: centre and spread for each band of expected votes) */
function rowsCheck(table, two, study) {
  const n = table.n, mu = areaCodes(table, study), gf = Study.factorize(table.style), gi = gf.codes, nG = gf.uniques.length, mi = mu.codes, nM = mu.count;
  const parts = [], stats = {}, names = [];
  for (const c of Study.contestsOf(table)) {
    const C = table.contests[c], m = C.m;
    if (m <= 2 && !two) continue;
    const V = C.V, masks = Study.mainMasks(table, c), styleOf = new Map(), maskAt = new Array(nG);
    for (let i = 0; i < n; i++) if (!styleOf.has(gi[i])) styleOf.set(gi[i], table.style[i]);
    for (const [g, s] of styleOf) maskAt[g] = masks.get(s) || new Uint8Array(m);
    const T = new Float64Array(n), ms = new Float64Array(nM * m), gs = new Float64Array(nG * m), msT = new Float64Array(nM), gsT = new Float64Array(nG);
    let cells = 0;
    for (let i = 0; i < n; i++) {
      let t = 0;
      const mo = mi[i] * m, go = gi[i] * m;
      for (let j = 0; j < m; j++) { const v = V[i * m + j]; if (v === v) { t += v; ms[mo + j] += v; gs[go + j] += v; } }
      T[i] = t; msT[mi[i]] += t; gsT[gi[i]] += t;
    }
    for (let i = 0; i < n; i++) if (T[i] >= MIN_N) for (let j = 0; j < m; j++) if (V[i * m + j] === V[i * m + j]) cells++;
    const I = new Int32Array(cells), J = new Uint16Array(cells), Vv = new Float64Array(cells), E = new Float64Array(cells), D = new Float64Array(cells), B = new Uint8Array(cells), Mn = new Uint8Array(cells);
    let k = 0;
    const bandN = new Int32Array(EDGES.length + 2);
    for (let i = 0; i < n; i++) {
      if (!(T[i] >= MIN_N)) continue;
      const mo = mi[i] * m, go = gi[i] * m, restG = gsT[gi[i]] - T[i], restM = msT[mi[i]] - T[i], den = restM + KAPPA, mask = maskAt[gi[i]];
      for (let j = 0; j < m; j++) {
        const v = V[i * m + j];
        if (v !== v) continue;
        const qg = restG > 0 ? (gs[go + j] - v) / restG : 0;       // numpy: nan_to_num(0/0 -> 0) where the rest of the group is empty
        const q = (ms[mo + j] - v + KAPPA * qg) / den;
        const e = T[i] * q, d = 2 * (Math.sqrt(v) - Math.sqrt(e)), b = Study.digitize(e, EDGES) - 1;
        I[k] = i; J[k] = j; Vv[k] = v; E[k] = e; D[k] = d; B[k] = b; Mn[k] = mask[j]; bandN[b]++; k++;
      }
    }
    // centre and spread of d in each band of 200+ rows; a band with fewer takes the nearest band that has them (a tie goes to the lower band)
    const have = [];
    for (let b = 0; b < bandN.length; b++) if (bandN[b] >= MIN_BAND) have.push(b);
    if (!have.length) throw new RowsError("under " + MIN_BAND + " rows in every band of expected votes in the contest " + c);   // study/slips.py: min() of nothing, ValueError
    const bandCe = {}, bandSd = {}, xsOf = {}, fillAt = {};
    for (const b of have) { xsOf[b] = new Float64Array(bandN[b]); fillAt[b] = 0; }
    for (let r = 0; r < cells; r++) { const x = xsOf[B[r]]; if (x) x[fillAt[B[r]]++] = D[r]; }
    for (const b of have) { bandCe[b] = Study.median(xsOf[b]); bandSd[b] = Math.max(1.0, Study.mad(xsOf[b])); }
    const ce = new Float64Array(EDGES.length), sd = new Float64Array(EDGES.length);
    for (let b = 0; b < EDGES.length; b++) {
      let at = b;
      if (!(b in bandCe)) { at = have[0]; for (const h of have) if (Math.abs(h - b) < Math.abs(at - b)) at = h; }
      ce[b] = bandCe[at]; sd[b] = bandSd[at];
    }
    stats[c] = {ce, sd}; names.push(c);
    const Z = new Float64Array(cells);
    for (let r = 0; r < cells; r++) Z[r] = (D[r] - ce[B[r]]) / sd[B[r]];
    parts.push({c: names.length - 1, I, J, V: Vv, E, Z, M: Mn});
  }
  const total = parts.reduce((t, p) => t + p.I.length, 0);
  const R = {n: total, contests: names, c: new Uint16Array(total), i: new Int32Array(total), j: new Uint16Array(total), v: new Float64Array(total), e: new Float64Array(total), z: new Float64Array(total), main: new Uint8Array(total)};
  let at = 0;
  for (const p of parts) { R.c.fill(p.c, at, at + p.I.length); R.i.set(p.I, at); R.j.set(p.J, at); R.v.set(p.V, at); R.e.set(p.E, at); R.z.set(p.Z, at); R.main.set(p.M, at); at += p.I.length; }
  const score = (c, v, e) => {
    const st = stats[typeof c === "number" ? names[c] : c], b = Study.digitize(e, EDGES) - 1;
    return (2 * (Math.sqrt(v) - Math.sqrt(e)) - st.ce[b]) / st.sd[b];
  };
  return {R, score, stats};
}

/* study/slips.py rows_marks, for both rules at once. R is sorted by contest, then poll, then option, so the rows of one (poll, contest) are together.
   -> {looser: {exchanged, empty, high}, stricter: {...}} as Maps from "i|c" to the rows behind the mark (for the cards and the poll list). */
function rowsMarks(R, score, two) {
  const loose = {exchanged: new Map(), empty: new Map(), high: new Map()}, strict = {exchanged: new Map(), empty: new Map(), high: new Map()};
  const row = (r) => ({j: R.j[r], v: R.v[r], e: R.e[r], z: R.z[r]});
  const add = (m, key, x) => { let l = m.get(key); if (!l) m.set(key, l = []); l.push(x); };
  for (let a = 0; a < R.n;) {
    let b = a + 1;
    while (b < R.n && R.c[b] === R.c[a] && R.i[b] === R.i[a]) b++;
    const hi = [], short = [], c = R.contests[R.c[a]], key = R.i[a] + "|" + c;
    for (let r = a; r < b; r++) {
      const z = R.z[r], v = R.v[r], e = R.e[r];
      if (z >= FAR && v - e >= MIN_DIFF) hi.push(r);
      if (z <= -FAR && e - v >= MIN_DIFF && !two) {
        if (v <= LOW_LOOSE * e) add(loose.empty, key, row(r));
        if (v <= LOW_STRICT * e) add(strict.empty, key, row(r));
      }
      if (z <= -NEAR) short.push(r);
    }
    for (const h of hi) {
      add(loose.high, key, row(h)); add(strict.high, key, row(h));
      for (const s of short) {
        if (R.main[h] && R.main[s] && !two) continue;
        if (Math.abs(score(c, R.v[s], R.e[h])) <= NEAR && Math.abs(score(c, R.v[h], R.e[s])) <= NEAR) {
          const pair = {high: row(h), short: row(s)};
          add(loose.exchanged, key, pair); add(strict.exchanged, key, pair);
        }
      }
    }
    a = b;
  }
  return {looser: loose, stricter: strict};
}
const setOf = (m) => new Set(m.keys());
const union = (...s) => { const o = new Set(); for (const x of s) for (const k of x) o.add(k); return o; };

/* The whole check on a study table. opts.gate: false to leave the races gate off, and with it the two-answer exchange (the study's own marks).
   opts.two: true or false, to say outright whether the two-answer exchange is looked for. */
function check(table, opts) {
  opts = opts || {};
  const two = opts.two !== undefined ? !!opts.two : opts.gate === false ? false : twoAnswers(table);
  const empty = () => ({exchanged: new Set(), empty: new Set(), high: new Set()});
  const out = {ok: false, why: "", kind: table && table.kind, gate: {on: false, dropped: 0}, R: null, score: null, checked: 0, sets: {looser: empty(), stricter: empty()}, gated: {looser: empty(), stricter: empty()}, marks: [], perTenThousand: 0};
  const why = canRun(table, {two});
  if (why) { out.why = why; return out; }
  Study.ensureMain(table);
  let run;
  const study = opts.areas === "study" || opts.gate === false;
  try { run = rowsCheck(table, two, study); } catch (err) { if (err instanceof RowsError) { out.why = "the check cannot read this file: " + err.message; return out; } throw err; }
  const {R, score} = run, M = rowsMarks(R, score, two);
  // Two questions: a place that votes differently from its area does so on both; a slip is on one. So an exchange is not marked at a poll
  // whose other question is also off from its area (a row 3 or more spreads away).
  if (two && R.contests.length === 2) {
    const off = new Map();
    for (let r = 0; r < R.n; r++) { const k = R.i[r] + "|" + R.contests[R.c[r]], z = Math.abs(R.z[r]); if (!(off.get(k) >= z)) off.set(k, z); }
    for (const rule of ["looser", "stricter"]) for (const key of [...M[rule].exchanged.keys()]) {
      const [i, c] = Study.parseKey(key), other = R.contests.find((x) => x !== c);
      if (off.get(i + "|" + other) >= NEAR) M[rule].exchanged.delete(key);
    }
  }
  let checked = 0;
  for (let a = 0; a < R.n; a++) if (a === 0 || R.c[a] !== R.c[a - 1] || R.i[a] !== R.i[a - 1]) checked++;
  const sets = {};
  for (const rule of ["looser", "stricter"]) sets[rule] = {exchanged: setOf(M[rule].exchanged), empty: setOf(M[rule].empty), high: setOf(M[rule].high)};
  const gateOn = opts.gate === undefined ? table.kind === "races" : !!opts.gate;
  let keep = () => true, dropped = 0;
  if (gateOn) {
    const mu = areaCodes(table, study);
    keep = (key) => mu.size[mu.codes[Study.parseKey(key)[0]]] >= 2;
  }
  const gated = {};
  for (const rule of ["looser", "stricter"]) {
    gated[rule] = {};
    for (const k of ["exchanged", "empty", "high"]) gated[rule][k] = new Set([...sets[rule][k]].filter(keep));
  }
  if (gateOn) dropped = union(sets.looser.exchanged, sets.looser.empty).size - union(gated.looser.exchanged, gated.looser.empty).size;
  const keys = [...union(gated.looser.exchanged, gated.looser.empty)].sort((p, q) => { const [i, c] = Study.parseKey(p), [i2, c2] = Study.parseKey(q); return i - i2 || (c < c2 ? -1 : c > c2 ? 1 : 0); });
  const strictKeys = union(gated.stricter.exchanged, gated.stricter.empty);
  const marks = keys.map((key) => {
    const [i, c] = Study.parseKey(key), kinds = [];
    if (gated.looser.exchanged.has(key)) kinds.push("exchanged");
    if (gated.looser.empty.has(key)) kinds.push("empty");
    return {i, c, id: table.ids ? table.ids[i] : String(i), kinds, strict: strictKeys.has(key), exchanged: M.looser.exchanged.get(key) || [], empty: M.looser.empty.get(key) || []};
  });
  return Object.assign(out, {ok: true, areas: study ? "study" : "ballot", two, R, score, checked, sets, gated, gate: {on: gateOn, dropped}, marks, perTenThousand: checked ? 1e4 * marks.length / checked : 0});
}
/* The marks under the study's own names, as Sets of "i|c": rows (looser: exchanged + empty), rows_strict (exchanged + stricter empty), rows_loose (high + empty). */
function studySets(result, gated) {
  const s = gated ? result.gated : result.sets;
  return {rows: union(s.looser.exchanged, s.looser.empty), rows_strict: union(s.stricter.exchanged, s.stricter.empty), rows_loose: union(s.looser.high, s.looser.empty)};
}

const api = {FAR, NEAR, MIN_N, MIN_DIFF, KAPPA, EDGES, LOW_LOOSE, LOW_STRICT, CARD, RACES_NOTE, TWO_NOTE, TWO_LIMITS, twoAnswers, canRun, areaCodes, rowsCheck, rowsMarks, check, studySets, RowsError};
if (node) module.exports = api; else root.Rows = api;
})(typeof window !== "undefined" ? window : globalThis);
