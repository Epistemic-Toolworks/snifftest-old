/* The totals check: a contest's valid total against its reference contest at the same poll.
   Carried over from study/slips.py (totals_check) and study/engine.py (totals), with its cut-offs, step for step.

   WHAT IT DOES
     The reference contest of a contest is the other round, the other vote, or (for questions and for a file of mixed contests) the biggest other
     contest of its family (study/sweep.py set_refs; see Study.setRefs). At each poll where the reference has 25 or more valid votes, the ratio
     (T + 1) / (Tref + 1) is looked at on the log scale, where T is the contest's valid total. The usual ratio is the median in the poll's group (the
     file's own type of poll; a group with fewer than 100 such polls joins one group called "small groups"). The spread is the robust spread of the log
     ratio in that group (1.4826 times the median distance from the median), never under 0.005.
     A total is marked when it is 6 spreads from the usual AND at least a third more or fewer ballots than usual AND at least 25 ballots from usual.

   INTERFACE
     Totals.check(table) -> {
       ok, why,       false when no contest has a reference contest in the table (then rows and marks are empty)
       rows: {n, contests: [names], c: Uint16Array (index into contests), i: Int32Array (poll), T, want, z: Float64Array, far: Uint8Array}
       marks: [{i, c, id, T, want, z, ref, refTotal}]   the rows that are far, in file order (contest, then poll)
       keys: Set of "i|c" (Study.keyOf) of the marks; checked: rows.n; perTenThousand
     }
     Totals.studySets(result) -> Set of "i|c"   (the study's "totals" marks)
     Totals.canRun(table) -> "" or why. Totals.CARD: the words for the screen.
   Works in a browser (window.Totals) and in Node. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Study = node ? require("./study.js") : root.Study;
const FAR = 6, MIN_N = 25, MIN_DIFF = 25, TOL = 1 / 3, SD_FLOOR = 0.005, POOL_BELOW = 100, SMALL = "small groups";

const CARD = {
  id: "totals",
  title: "A contest's total against the other contest at the same poll",
  number: "The number of valid votes in one contest at a poll, set against the number in a reference contest at the same poll (the other round, the other vote, or the biggest other contest), as the polls of the same type in this file usually stand.",
  why: "A sheet counted twice, or half of it missed, or put under the wrong contest, changes the whole total and not just one row.",
  means: "Check this poll's count sheets against the paper. The total for this contest is a third or more away from what the polls of its type give, and 25 or more ballots away.",
  limits: [
    "Where many people vote on one contest and skip the other, a poll that differs can be marked although nothing is wrong.",
    "It does not see one row moved to another row, or two options trading numbers; the total stays the same.",
    "It reads polls where the reference contest has 25 or more valid votes.",
  ],
  needs: "At least two contests counted at the same polls: two rounds, two votes, or several contests or questions.",
};

function canRun(table) {
  if (!table || !table.kind) return (table && table.why) || "the page does not know what kind of vote this is";
  if (!Study.contestsOf(table).some((c) => table.contests[c].ref && table.contests[table.contests[c].ref])) return "no contest has another contest to be set against, so there are no totals to compare";
  return "";
}

/* study/slips.py totals_check. */
/* study: true reads a contest with no number at a poll as 0, as the study does (for the parity tests). */
function totalsCheck(table, study) {
  const T = Study.totals(table), parts = [], names = [];
  for (const c of Study.contestsOf(table)) {
    const ref = table.contests[c].ref;
    if (!ref || !table.contests[ref]) continue;
    const Tc = T[c], Tr = T[ref], idx = [], C = table.contests[c];
    // a contest with no number at all at a poll is not given there (a copy that leaves a race out for a whole county), not 0 votes
    // (21 Dec 2026: a research copy of New York 2018 has no comptroller rows for Queens, and 2,903 polls were marked "0 valid votes")
    const given = (i) => { for (let j = 0; j < C.m; j++) if (C.V[i * C.m + j] === C.V[i * C.m + j]) return true; return false; };
    for (let i = 0; i < table.n; i++) if (Tr[i] >= MIN_N && (study || given(i))) idx.push(i);
    const k = idx.length, count = new Map();
    for (const i of idx) count.set(table.grp[i], (count.get(table.grp[i]) || 0) + 1);
    const lab = idx.map((i) => (count.get(table.grp[i]) >= POOL_BELOW ? table.grp[i] : SMALL));   // pandas: group sizes are counted among these polls only
    const codes = new Int32Array(k), at = new Map();
    lab.forEach((g, q) => { let a = at.get(g); if (a === undefined) { a = at.size; at.set(g, a); } codes[q] = a; });
    const lr = new Float64Array(k), byG = Array.from({length: at.size}, () => []);
    for (let q = 0; q < k; q++) { lr[q] = Math.log((Tc[idx[q]] + 1) / (Tr[idx[q]] + 1)); byG[codes[q]].push(lr[q]); }
    const med = byG.map((l) => Study.median(l)), r = new Float64Array(k), rG = byG.map(() => []);
    for (let q = 0; q < k; q++) { r[q] = lr[q] - med[codes[q]]; rG[codes[q]].push(r[q]); }
    const sd = rG.map((l) => Math.max(Study.mad(l), SD_FLOOR));
    const I = Int32Array.from(idx), TT = new Float64Array(k), W = new Float64Array(k), Z = new Float64Array(k), F = new Uint8Array(k);
    for (let q = 0; q < k; q++) {
      const want = Math.exp(med[codes[q]]) * (Tr[idx[q]] + 1) - 1, z = r[q] / sd[codes[q]], t = Tc[idx[q]];
      TT[q] = t; W[q] = want; Z[q] = z;
      F[q] = Math.abs(z) >= FAR && Math.abs(t - want) >= Math.max(MIN_DIFF, TOL * want) ? 1 : 0;
    }
    names.push(c);
    parts.push({c: names.length - 1, I, T: TT, W, Z, F, ref});
  }
  const n = parts.reduce((t, p) => t + p.I.length, 0);
  const rows = {n, contests: names, refs: parts.map((p) => p.ref), c: new Uint16Array(n), i: new Int32Array(n), T: new Float64Array(n), want: new Float64Array(n), z: new Float64Array(n), far: new Uint8Array(n)};
  let at = 0;
  for (const p of parts) { rows.c.fill(p.c, at, at + p.I.length); rows.i.set(p.I, at); rows.T.set(p.T, at); rows.want.set(p.W, at); rows.z.set(p.Z, at); rows.far.set(p.F, at); at += p.I.length; }
  return {rows, totals: T};
}

function check(table, opts) {
  opts = opts || {};
  const out = {ok: false, why: "", rows: {n: 0, contests: [], c: new Uint16Array(0), i: new Int32Array(0), T: new Float64Array(0), want: new Float64Array(0), z: new Float64Array(0), far: new Uint8Array(0)}, marks: [], keys: new Set(), checked: 0, perTenThousand: 0};
  const why = canRun(table);
  if (why) { out.why = why; return out; }
  const {rows, totals} = totalsCheck(table, !!opts.study), marks = [];
  for (let r = 0; r < rows.n; r++) {
    if (!rows.far[r]) continue;
    const i = rows.i[r], c = rows.contests[rows.c[r]], ref = rows.refs[rows.c[r]];
    marks.push({i, c, id: table.ids ? table.ids[i] : String(i), T: rows.T[r], want: rows.want[r], z: rows.z[r], ref, refTotal: totals[ref][i]});
  }
  return Object.assign(out, {ok: true, rows, marks, keys: new Set(marks.map((x) => Study.keyOf(x.i, x.c))), checked: rows.n, perTenThousand: rows.n ? 1e4 * marks.length / rows.n : 0});
}
const studySets = (result) => result.keys;

const api = {FAR, MIN_N, MIN_DIFF, TOL, SD_FLOOR, POOL_BELOW, CARD, canRun, totalsCheck, check, studySets};
if (node) module.exports = api; else root.Totals = api;
})(typeof window !== "undefined" ? window : globalThis);
