/* The run check ("runs"): several polls in a row, in one area, where the same option is far below what is usual there.
   Carried over from study/runs.py (positions, find_runs, run_marks, total_labels) with its cut-offs, step for step. The study measured it on 702 files.

   WHAT IT DOES
     It reads the neighbour check's own numbers (Rows.check: for each row of each poll with 25 or more valid votes, in contests with three or more
     options, the count v, the count e expected from the rest of the area, and the distance z in standard deviations).
     A row is LOW when z <= -3, e >= 10 and v <= LOW x e (LOW = 0.2: at most a fifth of what is usual; the stricter setting is 0.1).
     A RUN is 3 or more low rows of the same option at polls that follow one another among the polls of one area (the file's order; polls of other
     areas listed in between do not count; polls the neighbour check does not read are stepped over; a poll where the row is read and is not low
     ends the run), whose shortfall (the sum of e - v) is 50 ballots or more. Every poll of a run is marked. Same rule for every poll.
     The ordinary rule is the page's mark; the stricter rule (v <= 0.1 x e) is a bit on each mark (`strict`). Every stricter run lies inside an ordinary run.
     "Total short too": where the contest has a reference contest (Totals), a run is labelled so when the contest's ballot total at the run's polls is below
     what the reference contest suggests by at least half the run's shortfall. A column pasted over takes ballots out of the total; a place that really
     votes differently does not. Where the contest has no reference contest at those polls the label is null (the file gives no help).
     A mark means "check these polls against the office's own totals", nothing more: a place that really votes differently looks the same inside one contest.

   THE RACES GATE
     The neighbour check's gate for candidate races (a station alone in its area is not marked) filters marks, not rows: Rows.check returns the same R
     with or without it. A run needs 3 polls in one area, so no station of a run is ever alone in its area: the gate changes nothing here.

   INTERFACE
     Runs.check(table, opts) -> {
       ok, why,        false when the neighbour check cannot read the table (then runs and marks are empty)
       kind, pollsRead (polls with at least one row read), rowsRead,
       runs: [{i0 (first poll), polls: [poll numbers, file order], c (contest), j (option number), option (name), n, short (ballots), v: [...], e: [...],
               gaps: [e - v at each poll], strict (true when the stricter rule also finds a run among these polls), totalShort: true | false | null}]   by first poll
       strictRuns: [{i0, polls, c, j, option, n, short, v, e, gaps}] the stricter rule's own runs (each lies inside one of runs),
       marks: [{i, c, id, j, option, run (index into runs), n, short, strict, totalShort}]  one per poll and option, in poll order
       sets: {run, run_strict}   Sets of "i|c|j" (the study's run marks as Sets of (poll, contest, option))
       pollSets: {run, run_strict}   Sets of "i|c" (a poll and its contest, as the other checks give theirs)
       pollsMarked, perTenThousand: polls in runs per 10,000 polls read (the study's cost figure)
     }
     opts.rows, opts.totals: results of Rows.check and Totals.check on the same table, if the caller has them already (saves running them again).
     Runs.canRun(table) -> "" or why. Runs.CARD, Runs.WORDS: the words for the screen.
   Pure JavaScript on typed arrays; a 300,000-poll file takes seconds. Works in a browser (window.Runs) and in Node. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Study = node ? require("./study.js") : root.Study;
const Rows = node ? require("./rows.js") : root.Rows;
const Totals = node ? require("./totals.js") : root.Totals;
const NEAR = 3.0, MIN_E = 10.0, RUN = 3, MIN_SHORT = 50.0, LOW = 0.2, LOW_STRICT = 0.1;

const CARD = {
  id: "runs",
  title: "Three or more polls in a row where one option is far too low",
  number: "How many votes one option got at each poll of a stretch of polls in one area, set against how many it would have got if each poll had voted like the other polls of its area.",
  why: "A column pasted over, or left out, for a few polls in a row leaves the same option at a fraction of its usual number at each of them, and no one of those polls is far enough away to be marked on its own.",
  means: "Three or more polls in a row where the same party is far below what the area usually gives it. Check these polls against the office's own totals; a run is nothing more than that.",
  limits: [
    "A place that really votes differently looks the same inside one contest, so a run can be marked although nothing is wrong.",
    "Where the ballot has a second contest, the label \"total short too\" helps tell the two apart; with one contest per ballot there is no such help.",
    "One ordinary poll in the middle ends a run, a stretch of only two polls is not a run, and an area with fewer than three polls cannot hold one.",
    "It reads only polls with 25 or more valid votes, in contests with three or more options, where the option is expected to get 10 votes or more; polls it does not read are stepped over.",
  ],
  needs: "A contest with three or more options. A district, town or ward for each poll helps; without one, the polls are taken in the file's order.",
};
const WORDS = {
  totalShort: "The number of ballots in this contest is short at these polls too, which a column pasted over would do and a real difference in votes would not.",
  totalNotShort: "The number of ballots in this contest at these polls is not short.",
  totalUnknown: "This file gives no second contest at these polls to compare the number of ballots with.",
  strict: "Also found by the stricter setting: at every one of these polls the option is at a tenth of what is usual or less.",
};

function canRun(table) { return Rows.canRun(table, {many: true}); }

/* study/runs.py positions + find_runs for both settings at once. R is the neighbour check's rows (sorted by contest, then poll, then option, so the rows of
   one option in one area are met in the file's order). A row's place `pos` is the number of rows of the same option in the same area read before it
   (pandas: groupby(c, j, m).cumcount() after sorting by poll). -> [ordinary runs, stricter runs], each [{r: [row numbers]}] in the order they close. */
function findRuns(R, mu, fracs) {
  const nF = fracs.length, nM = mu.count, groups = new Map(), done = fracs.map(() => []);
  const close = (k, run) => {
    if (!run || run.rows.length < RUN) return;
    let short = 0;
    for (const r of run.rows) short += R.e[r] - R.v[r];
    if (short >= MIN_SHORT) done[k].push({rows: run.rows, short});
  };
  for (let r = 0; r < R.n; r++) {
    const m = mu.codes[R.i[r]];
    if (m < 0 || mu.size[m] < RUN) continue;                 // an area of fewer than three polls cannot hold a run
    const key = (R.c[r] * 65536 + R.j[r]) * nM + m;
    let g = groups.get(key);
    if (!g) groups.set(key, g = {cnt: 0, open: new Array(nF).fill(null)});
    if (R.z[r] <= -NEAR && R.e[r] >= MIN_E) {
      for (let k = 0; k < nF; k++) {
        if (!(R.v[r] <= fracs[k] * R.e[r])) continue;
        const o = g.open[k];
        if (o && o.last === g.cnt - 1) { o.rows.push(r); o.last = g.cnt; }
        else { close(k, o); g.open[k] = {last: g.cnt, rows: [r]}; }
      }
    }
    g.cnt++;
  }
  for (const g of groups.values()) for (let k = 0; k < nF; k++) close(k, g.open[k]);
  return done;
}

/* study/runs.py total_labels. For each run: true (the contest's total at the run's polls is short of what its reference contest suggests by half the
   run's shortfall or more), false (it is not), null (no reference contest at those polls). `tot` is a Totals.check result. */
function totalLabels(runs, tot) {
  if (!runs.length || !tot || !tot.ok || !tot.rows.n) return runs.map(() => null);
  const T = tot.rows, gap = new Map();
  for (let r = 0; r < T.n; r++) {
    const c = T.contests[T.c[r]];
    let m = gap.get(c);
    if (!m) gap.set(c, m = new Map());
    m.set(T.i[r], T.want[r] - T.T[r]);
  }
  return runs.map((run) => {
    const m = gap.get(run.c);
    if (!m) return null;
    let g = 0, s = 0, any = false;
    run.polls.forEach((i, q) => { if (m.has(i)) { g += m.get(i); s += run.gaps[q]; any = true; } });
    return any ? g >= 0.5 * s : null;
  });
}

/* The whole check on a study table. */
function check(table, opts) {
  opts = opts || {};
  const out = {ok: false, why: "", kind: table && table.kind, pollsRead: 0, rowsRead: 0, runs: [], strictRuns: [], marks: [], sets: {run: new Set(), run_strict: new Set()},
    pollSets: {run: new Set(), run_strict: new Set()}, pollsMarked: 0, perTenThousand: 0};
  const rows = opts.rows || Rows.check(table);        // the gate (races) filters marks, never rows: R is the same either way
  if (!rows.ok) { out.why = rows.why; return out; }
  // with no area in the file, a run is polls that follow one another anywhere in the file (the blocks the neighbour check uses would cut runs)
  // a run stays inside one area: the town and its ballot, as the neighbour check compares them (Rows.areaCodes)
  const R = rows.R, mu = table.muniFrom === "order" ? Study.muniCodes({muni: new Array(table.n).fill("all")}) : Rows.areaCodes(table, opts.areas === "study" || rows.areas === "study");
  const seen = new Uint8Array(table.n);
  let pollsRead = 0;
  for (let r = 0; r < R.n; r++) if (!seen[R.i[r]]) { seen[R.i[r]] = 1; pollsRead++; }
  const [ord, str] = findRuns(R, mu, [LOW, LOW_STRICT]);
  const shape = (x) => {
    const r0 = x.rows[0], c = R.contests[R.c[r0]], j = R.j[r0], polls = x.rows.map((r) => R.i[r]);
    return {i0: polls[0], polls, c, j, option: table.contests[c].opts[j], n: polls.length, short: x.short, v: x.rows.map((r) => R.v[r]), e: x.rows.map((r) => R.e[r]),
      gaps: x.rows.map((r) => R.e[r] - R.v[r])};
  };
  const runs = ord.map(shape), strictRuns = str.map(shape);
  const byPoll = (a, b) => a.i0 - b.i0 || (a.c < b.c ? -1 : a.c > b.c ? 1 : 0) || a.j - b.j;
  runs.sort(byPoll); strictRuns.sort(byPoll);
  const tot = opts.totals || (runs.length ? Totals.check(table) : null), labels = totalLabels(runs, tot);
  const inStrict = new Set();
  for (const s of strictRuns) for (const i of s.polls) inStrict.add(i + "|" + s.c + "|" + s.j);
  runs.forEach((run, q) => { run.totalShort = labels[q]; run.strict = run.polls.some((i) => inStrict.has(i + "|" + run.c + "|" + run.j)); });
  const marks = [];
  runs.forEach((run, q) => {
    for (const i of run.polls) {
      const k = i + "|" + run.c + "|" + run.j;
      marks.push({i, c: run.c, id: table.ids ? table.ids[i] : String(i), j: run.j, option: run.option, run: q, n: run.n, short: run.short, strict: inStrict.has(k), totalShort: run.totalShort});
      out.sets.run.add(k); out.pollSets.run.add(i + "|" + run.c);
      if (inStrict.has(k)) { out.sets.run_strict.add(k); out.pollSets.run_strict.add(i + "|" + run.c); }
    }
  });
  marks.sort((a, b) => a.i - b.i || (a.c < b.c ? -1 : a.c > b.c ? 1 : 0) || a.j - b.j);
  const polls = new Set(marks.map((x) => x.i));
  return Object.assign(out, {ok: true, pollsRead, rowsRead: R.n, runs, strictRuns, marks, pollsMarked: polls.size, perTenThousand: pollsRead ? 1e4 * polls.size / pollsRead : 0});
}

const api = {NEAR, MIN_E, RUN, MIN_SHORT, LOW, LOW_STRICT, CARD, WORDS, canRun, findRuns, totalLabels, check};
if (node) module.exports = api; else root.Runs = api;
})(typeof window !== "undefined" ? window : globalThis);
