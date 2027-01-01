/* The voters column: a contest's valid votes against the number of people who voted, and the number who voted against the number
   registered, at each polling station. A port of study/turnout.py (the main version of 19 December 2026, 15:36 / 15:47: a registered
   figure of 0 was kept as a number until 21 Dec 2026; since then the page reads it as "not given", as the second version "noreg0" of 16:29
   does: thousands of abroad, special and postal stations were marked for it).
   The rule and its cut-offs are the study's, unchanged:
     cannot be    more valid votes than voters, or more voters than registered, by any amount
     votes far    valid votes against voters, by the total check's own rule (slips.totals_check): usual ratio = the middle ratio in the
                  poll's type, types under 100 polls pooled; spread = robust spread of the log ratio, never under 0.005;
                  marked at 6 spreads AND a third of the expected count AND 25 votes; only stations with 25 or more voters
     voters far   voters against registered, same rule
     votes far, race   (the study's alternative, kept for the record) the usual ratio is the middle ratio of the poll's own race
                  (ballot style) where the race has 10 or more read polls
   Where a file gives no voters, the votes are set against the registered. A file where more than 1 station in 20 has more votes
   than that figure is left out and listed (the column is not what the rule assumes).
   Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Turnout) and in Node.

   numpy's rules, copied: the median of an even count is the mean of the two middle values; the spread is
   1.4826 * median(|r - median(r)|) (engine.mad); the log ratio is log((votes + 1) / (reference + 1)). */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const fin = Number.isFinite;
// the study's cut-offs (slips.py: FAR, MIN_N, MIN_DIFF, TOL; turnout.py: RACE_MIN, GATE; against(): the 100-poll pooling, the 0.005 floor)
const FAR = 6, MIN_N = 25, MIN_DIFF = 25, TOL = 1 / 3, RACE_MIN = 10, GATE = 0.05, GROUP_MIN = 100, SPREAD_FLOOR = 0.005, MAD_SCALE = 1.4826;
const KINDS = ["cannot_votes", "cannot_voters", "votes_far", "votes_far_race", "voters_far"];
const PRIMARY = ["cannot_votes", "cannot_voters", "votes_far", "voters_far"];   // turnout.PRIMARY: what the page shows
const VOTE_MARKS = ["cannot_votes", "votes_far", "votes_far_race"];            // the marks the planted-slip test counts (turnout.VOTE_MARKS)

const CARD = {
  id: "turnout",
  title: "Votes against the people who voted",
  number: "At each polling station: the valid votes in a contest, the number of people who voted, and the number registered.",
  why: "A station cannot have more votes than voters, or more voters than people on its list. And its votes are usually about the same share of its voters as at the stations like it. A sheet counted twice, half of a sheet missing, a zero or a digit slip pulls the votes away from the voters.",
  means: "Check this station against the paper. It has more votes than voters, more voters than registered, or its votes are far from the usual share of its voters.",
  limits: [
    "It needs a count of the people who voted, or of the people registered, for each station in the file.",
    "A swap of two counts is not seen: the total stays the same.",
    "If the file's figure for voters is only the votes added up, a sheet counted twice raises both and the check cannot see it.",
    "A station with a registered figure of 0 (a special polling place with no list of its own) is not set against it, so a register lost as 0 is not seen.",
    "Where a voter may mark more than one choice, votes can honestly be more than voters. A file where more than 1 station in 20 has more votes than voters is left out, and said so."
  ],
  needs: "A column of ballots cast (people who voted) or of registered electors, with a number at each station."
};

// ---------- small numeric helpers (numpy's rules)
function median(a) {
  const n = a.length;
  if (!n) return NaN;
  const s = Float64Array.from(a).sort();
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
}
function mad(r) {
  if (!r.length) return NaN;
  const m = median(r), d = new Float64Array(r.length);
  for (let i = 0; i < r.length; i++) d[i] = Math.abs(r[i] - m);
  return MAD_SCALE * median(d);
}
const num = (v) => (v === null || v === undefined ? NaN : +v);
const column = (x, n) => { const o = new Float64Array(n); if (x == null) { o.fill(NaN); return o; } for (let i = 0; i < n; i++) o[i] = num(x[i]); return o; };

/* Strings -> small integer codes (the type of poll, the ballot style). */
function codes(strings, n) {
  const ix = new Map(), names = [], c = new Int32Array(n);
  for (let i = 0; i < n; i++) {
    const s = String(strings ? strings[i] : "all");
    let k = ix.get(s);
    if (k === undefined) { k = names.length; ix.set(s, k); names.push(s); }
    c[i] = k;
  }
  return {c, names};
}

/* turnout.against(): slips.totals_check's rule with the reference handed in as a column.
   T, ref: Float64Array(n). g: {c, names} the types; st: {c, names} the ballot styles or null.
   -> {i: Int32Array, T, ref, want, z, far: Uint8Array} for the stations that are read (T and ref finite, ref >= 25). */
function against(T, ref, g, st) {
  const n = T.length, idx = [];
  for (let i = 0; i < n; i++) if (fin(T[i]) && fin(ref[i]) && ref[i] >= MIN_N) idx.push(i);
  const k = idx.length, lr = new Float64Array(k), size = new Map();
  for (let j = 0; j < k; j++) { const i = idx[j]; lr[j] = Math.log((T[i] + 1) / (ref[i] + 1)); size.set(g.c[i], (size.get(g.c[i]) || 0) + 1); }
  // types under 100 polls (counted among the stations read) share one "small groups" bucket
  let pool = g.names.indexOf("small groups"); if (pool < 0) pool = g.names.length;
  const gj = new Int32Array(k);
  for (let j = 0; j < k; j++) gj[j] = size.get(g.c[idx[j]]) >= GROUP_MIN ? g.c[idx[j]] : pool;
  const byG = groupMedian(lr, gj), centre = new Float64Array(k);
  for (let j = 0; j < k; j++) centre[j] = byG.get(gj[j]);
  if (st) {
    const sc = new Int32Array(k), cnt = new Map();
    for (let j = 0; j < k; j++) { sc[j] = st.c[idx[j]]; cnt.set(sc[j], (cnt.get(sc[j]) || 0) + 1); }
    const byS = groupMedian(lr, sc);
    for (let j = 0; j < k; j++) if (cnt.get(sc[j]) >= RACE_MIN) centre[j] = byS.get(sc[j]);
  }
  const r = new Float64Array(k);
  for (let j = 0; j < k; j++) r[j] = lr[j] - centre[j];
  const sdBy = new Map(), members = new Map();
  for (let j = 0; j < k; j++) { const a = members.get(gj[j]); if (a) a.push(r[j]); else members.set(gj[j], [r[j]]); }
  for (const [key, a] of members) sdBy.set(key, Math.max(mad(a), SPREAD_FLOOR));
  const want = new Float64Array(k), z = new Float64Array(k), far = new Uint8Array(k), Tk = new Float64Array(k), Rk = new Float64Array(k);
  for (let j = 0; j < k; j++) {
    const i = idx[j]; Tk[j] = T[i]; Rk[j] = ref[i];
    want[j] = Math.exp(centre[j]) * (ref[i] + 1) - 1; z[j] = r[j] / sdBy.get(gj[j]);
    far[j] = Math.abs(z[j]) >= FAR && Math.abs(T[i] - want[j]) >= Math.max(MIN_DIFF, TOL * want[j]) ? 1 : 0;
  }
  return {i: Int32Array.from(idx), T: Tk, ref: Rk, want, z, far};
}
function groupMedian(values, key) {
  const by = new Map();
  for (let j = 0; j < values.length; j++) { const a = by.get(key[j]); if (a) a.push(values[j]); else by.set(key[j], [values[j]]); }
  const out = new Map();
  for (const [k, a] of by) out.set(k, median(a));
  return out;
}

/* turnout.handed(): the reader's two columns, per contest -> [{contest, registered, voters, ref, refName}], or null.
   t.turnout is {registered: [...], voters: [...]} (one pair for every contest) or {<contest>: {registered, voters}} (only those named).
   Either figure may be missing (null); a missing cell is null or NaN. */
function handed(table) {
  const tn = table.turnout, n = table.n;
  if (!tn) return null;
  const names = Object.keys(table.contests);
  const per = ("voters" in tn || "registered" in tn) ? Object.fromEntries(names.map((c) => [c, tn])) : tn;
  const out = [];
  for (const c of Object.keys(per)) {
    if (!(c in table.contests)) throw new Error("turnout names a contest the table does not have: " + c);
    const d = per[c], a = {contest: c, registered: column(d.registered, n), voters: column(d.voters, n)};
    if (a.voters.length !== n || a.registered.length !== n) throw new Error("the columns are not as long as ids");
    const hasV = a.voters.some(fin), hasR = a.registered.some(fin);
    if (hasV || hasR) { a.refName = hasV ? "voters" : "registered"; a.ref = hasV ? a.voters : a.registered; out.push(a); }
  }
  return out.length ? out : null;
}

/* The valid votes at each station of a contest: the sum of its options; NaN where the contest is not on the ballot there
   (every option blank). Same as the study's `np.nansum` where any option is present. */
function totalsOf(C, n) {
  const m = C.opts ? C.opts.length : C.m, V = C.V, T = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    let s = 0, on = false;
    for (let o = 0; o < m; o++) { const v = V[i * m + o]; if (fin(v)) { s += v; on = true; } }
    T[i] = on ? s : NaN;
  }
  return T;
}

/* turnout.marks() (and the "gate" of turnout.summary).
   table: the study table (see port-brief): {n, grp, style, contests: {name: {opts, V: Float64Array(n*m), m}}, turnout}.
   opts.votesOnly: skip the two marks on the columns alone (the planted-slip test counts only the vote marks).
   -> {marks: {kind: [[poll, contest]...]}, lines, gate: {share, read, over, limit, leftOut}, against: {contest: "voters"|"registered"}, readPolls: n, contests: [...]} or null */
function check(table, opts) {
  opts = opts || {};
  const tn = handed(table);
  if (!tn) return null;
  const n = table.n, g = codes(table.grp, n), st = codes(table.style, n);
  const marks = Object.fromEntries(KINDS.map((k) => [k, []])), lines = [], read = new Uint8Array(n), over = new Uint8Array(n), refs = {};
  for (const d of tn) {
    const c = d.contest, T = totalsOf(table.contests[c], n), vot = d.voters, reg = d.registered, ref = d.ref;
    refs[c] = d.refName;
    for (let i = 0; i < n; i++) if (fin(ref[i]) && ref[i] >= MIN_N) read[i] = 1;   // a poll is "read" if any contest reads it (turnout.one: `read`)
    for (let i = 0; i < n; i++) {
      if (fin(T[i]) && fin(ref[i]) && T[i] > ref[i]) { marks.cannot_votes.push([i, c]); over[i] = 1; lines.push({mark: "cannot_votes", i, contest: c, votes: T[i], voters: vot[i], registered: reg[i], expected: NaN, z: NaN}); }
    }
    for (const [key, style] of [["votes_far", null], ["votes_far_race", st]]) {
      const a = against(T, ref, g, style);
      for (let j = 0; j < a.i.length; j++) if (a.far[j]) { marks[key].push([a.i[j], c]); lines.push({mark: key, i: a.i[j], contest: c, votes: T[a.i[j]], voters: vot[a.i[j]], registered: reg[a.i[j]], expected: a.want[j], z: a.z[j]}); }
    }
    if (opts.votesOnly) continue;
    for (let i = 0; i < n; i++) if (fin(vot[i]) && fin(reg[i]) && vot[i] > reg[i]) { marks.cannot_voters.push([i, c]); lines.push({mark: "cannot_voters", i, contest: c, votes: T[i], voters: vot[i], registered: reg[i], expected: NaN, z: NaN}); }
    const a = against(vot, reg, g, null);
    for (let j = 0; j < a.i.length; j++) if (a.far[j]) { marks.voters_far.push([a.i[j], c]); lines.push({mark: "voters_far", i: a.i[j], contest: c, votes: T[a.i[j]], voters: vot[a.i[j]], registered: reg[a.i[j]], expected: a.want[j], z: a.z[j]}); }
  }
  let nRead = 0, nOver = 0;
  for (let i = 0; i < n; i++) { nRead += read[i]; nOver += over[i]; }
  const share = nOver / Math.max(nRead, 1);
  // turnout.summary: a file where more than GATE of the polls read have more votes than the figure they are set against is left out
  return {marks, lines, against: refs, readPolls: nRead, contests: tn.map((d) => d.contest), gate: {share, read: nRead, over: nOver, limit: GATE, leftOut: share > GATE}};
}

/* The polls (not poll-contest pairs) with any of the given marks. */
function polls(result, kinds) {
  const s = new Set();
  for (const k of kinds || PRIMARY) for (const [i] of result.marks[k]) s.add(i);
  return s;
}

/* A page reading (read.js) -> the `turnout` field of the study table.
   The study's "voters" is a figure the file states in its own cell: ballots cast, votants, people who voted. The page's `cast`
   (a unit's "ballots cast", or one contest's own "ballots cast" column) is that figure, so voters = cast. The study's "registered"
   is the page's `electors` (names on the list). Per station:
     voters      the contest's own ballots cast where the file gives one, else the unit's ballots cast; where neither is there but
                 the file states both a valid total and a rejected count for that contest, valid + rejected (a stated cell plus a stated cell)
     registered  the unit's electors
   Only one of the two present: the other column is null (every cell). The check then sets the votes against the one it has: voters
   first, registered where the file gives no voters at all. Neither present: null (the check does not run).
   A contest with a ballots-cast column of its own gets its own pair, so the result is {<contest label>: {registered, voters}};
   otherwise one pair for every contest: {registered, voters}.
   opts.rows: the unit indices the table's rows are, in order (default: every unit, in the reading's order).
   The result's arrays hold numbers or null (null = the file gave nothing there). */
function fromReading(reading, opts) {
  const units = reading.units, rows = (opts && opts.rows) || units.map((_, u) => u), contests = reading.contests;
  // A register of 0 at a station where people voted is a station with no list of its own (abroad, special, postal, a ship): read as not given,
  // as the study's second version ("noreg0") reads it. Changed 21 Dec 2026: marking every such station buried the real ones.
  const regAt = (u) => { const e = units[u].electors; return fin(e) && e > 0 ? e : null; };
  const registered = rows.map(regAt);
  const hasReg = registered.some((v) => v !== null);
  const votersOf = (C) => rows.map((u) => {
    const own = C && C.cast && fin(C.cast[u]) ? C.cast[u] : null;
    if (own !== null) return own;
    if (fin(units[u].cast)) return units[u].cast;
    if (C && C.valid && C.rejected && fin(C.valid[u]) && fin(C.rejected[u])) return C.valid[u] + C.rejected[u];
    return null;
  });
  const ownCast = contests.some((C) => C.cast && C.cast.some(fin));
  const pair = (voters) => ({registered: hasReg ? registered : null, voters: voters.some((v) => v !== null) ? voters : null});
  if (!ownCast) {
    // the same voters for every contest, except where the file's own valid + rejected differ by contest: those are per contest
    const perValid = contests.some((C) => C.valid && C.rejected && rows.some((u) => !fin(units[u].cast) && fin(C.valid[u]) && fin(C.rejected[u])));
    if (!perValid) {
      const t = pair(rows.map((u) => (fin(units[u].cast) ? units[u].cast : null)));
      return t.voters === null && t.registered === null ? null : t;
    }
  }
  const out = {};
  for (const C of contests) {
    const t = pair(votersOf(C));
    if (t.voters !== null || t.registered !== null) out[C.label] = t;
  }
  return Object.keys(out).length ? out : null;
}

const api = {check, handed, against, fromReading, polls, totalsOf, median, mad, CARD, KINDS, PRIMARY, VOTE_MARKS, FAR, MIN_N, MIN_DIFF, TOL, RACE_MIN, GATE};
if (node) module.exports = api; else root.Turnout = api;
})(typeof window !== "undefined" ? window : globalThis);
