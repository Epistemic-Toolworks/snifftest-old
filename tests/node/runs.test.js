// The run check (app/runs.js): parity with study/runs.py, planted runs of 3, 5 and 10 polls in a committed fixture, the "total short too" label,
// what the check does not catch, the races gate, catch rates against the study's stored figures, cost, and the card.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs");
const H = require("./port_helpers.js");
const Runs = require("../../app/runs.js"), Rows = require("../../app/rows.js"), Totals = require("../../app/totals.js"), Study = H.Study;
const RR = require("./runs_rates.js");
const skip = H.DATA && fs.existsSync(require("path").join(H.DATA, "_derived", "port_runs")) ? false : "no study data (set SNIFFTEST_DATA to the snifftest-study-data folder; run study/portdump_runs.py)";
const keysOf = (runs) => new Set(runs.flatMap((r) => r.polls.map((i) => RR.key3(i, r.c, r.j))));
const runId = (r) => r.c + "|" + r.j + "|" + r.polls.join(",");

test("parity: the runs equal the study's on every dump, on the file as published and on every planted table; labels and shortfalls too", {skip}, () => {
  let marks = 0, tables = 0, runsN = 0, labels = 0;
  const diffs = [];
  for (const name of RR.dumpNames()) {
    const dd = RR.loadRuns(name), base = RR.tableOf(name), rb = Rows.check(base, {gate: false});
    const one = (tag, res, wantRuns, wantStrict) => {
      tables++;
      const got = new Set(res.runs.map(runId)), want = new Set(wantRuns.map(runId));
      for (const [what, g, w] of [["runs", got, want], ["marks", res.sets.run, keysOf(wantRuns)], ["strict marks", res.sets.run_strict, keysOf(wantStrict)]]) {
        const d = H.diff(g, w);
        if (what === "marks") marks += w.size;
        if (d.onlyJs.length || d.onlyStudy.length) diffs.push({name, tag, what, onlyJs: d.onlyJs.length, onlyStudy: d.onlyStudy.length});
      }
      runsN += wantRuns.length;
      for (const w of wantRuns) {
        const g = res.runs.find((r) => runId(r) === runId(w));
        if (!g) continue;
        labels++;
        if (g.totalShort !== w.total_short_too && !(w.total_short_too === undefined && g.totalShort === null)) diffs.push({name, tag, what: "label", got: g.totalShort, want: w.total_short_too});
        if (w.short !== undefined && Math.abs(g.short - w.short) > 1e-6 * Math.max(1, w.short)) diffs.push({name, tag, what: "shortfall", got: g.short, want: w.short});
      }
      if (tag === "base") assert.equal(res.pollsRead, dd.polls_read, name + ": polls read");
    };
    one("base", Runs.check(base, {rows: rb}), dd.base.runs, dd.base.runs_strict);
    for (const cs of dd.cases) {
      const t = RR.plant(base, cs.sites);
      one(`${cs.length} ${cs.how} draw ${cs.draw}`, Runs.check(t, {rows: Rows.check(t, {gate: false})}), cs.runs.map((r) => Object.assign({}, r)), cs.runs_strict);
    }
  }
  console.log(`  runs parity: ${RR.dumpNames().length} files, ${tables} tables, ${runsN} runs, ${marks} marked (poll, option) pairs, ${labels} labels, ${diffs.length} differences`, diffs.slice(0, 5));
  assert.ok(diffs.length <= marks * 0.001, JSON.stringify(diffs.slice(0, 10)));
  assert.equal(diffs.length, 0, "exact: " + JSON.stringify(diffs.slice(0, 10)));
});

// ---------- planted runs in a committed fixture
const fx = H.fixture("runs"), table0 = () => { const f = H.fixture(fx.source); const t = H.tableOfDump(Object.assign({polls: f.polls}, f)); Study.ensureMain(t); return t; };
test("fires on a planted run of 3, 5 and 10 polls, zeroed and pasted from a short column: marked at every poll of the run; the unplanted table is not marked there (committed fixture)", () => {
  const base = table0(), rb = Rows.check(base, {gate: false}), b = Runs.check(base, {rows: rb});
  assert.deepEqual(H.diff(b.sets.run, keysOf(fx.base_runs)), {onlyJs: [], onlyStudy: []}, "the unplanted table has the study's runs");
  const seen = {};
  for (const cs of fx.cases) {
    const t = RR.plant(base, cs.sites), res = Runs.check(t, {rows: Rows.check(t, {gate: false})});
    assert.deepEqual(H.diff(res.sets.run, keysOf(cs.study_runs)), {onlyJs: [], onlyStudy: []}, `${cs.length} ${cs.how}: the same runs as the study`);
    assert.deepEqual(H.diff(res.sets.run_strict, keysOf(cs.study_runs_strict)), {onlyJs: [], onlyStudy: []}, `${cs.length} ${cs.how}: the same stricter runs`);
    for (const s of cs.sites) {
      for (const i of s.polls) assert.ok(!b.sets.run.has(RR.key3(i, s.c, s.j)), "a run is planted only where the unplanted table has no mark");
      const everyPoll = s.polls.every((i) => res.sets.run.has(RR.key3(i, s.c, s.j)));
      const lowByConstruction = s.new.every((v, q) => v <= 0.2 * s.e0[q]);
      assert.equal(lowByConstruction, !!s.low_by_construction);
      const tag = `${cs.length} ${cs.how}`, o = seen[tag] || (seen[tag] = {sites: 0, every: 0, lowSites: 0, lowEvery: 0});
      o.sites++; o.every += everyPoll;
      if (lowByConstruction) { o.lowSites++; o.lowEvery += everyPoll; }
      assert.equal(everyPoll, s.study_hits.run === cs.length, "marked at every poll exactly where the study marks every poll");
    }
  }
  console.log("  planted runs, every poll marked / planted (of them with every planted count at most a fifth of usual):", Object.entries(seen).map(([k, o]) => `${k}: ${o.every}/${o.sites} (${o.lowEvery}/${o.lowSites})`).join("; "));
  for (const len of [3, 5, 10]) for (const how of ["zero", "pasted"]) {
    const o = seen[`${len} ${how}`];
    assert.ok(o.every >= 1, `a planted run of ${len} (${how}) is marked at every one of its polls`);
    assert.ok(o.lowEvery / o.lowSites >= 0.7, `${len} ${how}: runs whose counts are all low by construction are nearly always marked at every poll`);
  }
});

// ---------- hand-made rows: the rule, edge by edge (study/runs.py find_runs, written out)
function crafted(rows, muniOf) {      // rows: [poll, option, v, e, z] in the order of the neighbour check (contest, poll, option)
  const n = rows.length, R = {n, contests: ["c"], c: new Uint16Array(n), i: Int32Array.from(rows.map((r) => r[0])), j: Uint16Array.from(rows.map((r) => r[1])), v: Float64Array.from(rows.map((r) => r[2])), e: Float64Array.from(rows.map((r) => r[3])), z: Float64Array.from(rows.map((r) => r[4]))};
  const polls = Math.max(...rows.map((r) => r[0])) + 1, labels = Array.from({length: polls}, (_, i) => muniOf(i)), mu = Study.muniCodes({muni: labels});
  return Runs.findRuns(R, mu, [Runs.LOW, Runs.LOW_STRICT]).map((l) => l.map((x) => x.rows.map((r) => R.i[r])));
}
const same = () => "a";
test("the rule edge by edge: low rows, run length, shortfall, breaks, other areas, rows not read", () => {
  const low = (i, e = 20, v = 0, z = -5, j = 0) => [i, j, v, e, z];
  assert.deepEqual(crafted([low(0), low(1), low(2)], same)[0], [[0, 1, 2]], "three low rows in a row, shortfall 60: a run");
  assert.deepEqual(crafted([low(0), low(1)], same)[0], [], "two low rows are not a run");
  assert.deepEqual(crafted([low(0, 17), low(1, 16), low(2, 16)], same)[0], [], "shortfall 49: not a run");
  assert.deepEqual(crafted([low(0, 20), low(1, 20), low(2, 10)], same)[0], [[0, 1, 2]], "shortfall exactly 50: a run");
  assert.deepEqual(crafted([low(0), low(1), low(2, 9.9)], same)[0], [], "an expected count under 10 is not a low row");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 0, -2.999)], same)[0], [], "z above -3 is not low");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 0, -3)], same)[0], [[0, 1, 2]], "z of exactly -3 is low");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 4)], same)[0], [[0, 1, 2]], "v = 0.2 x e is low (4 of 20)");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 4.01)], same)[0], [], "a hair over a fifth is not");
  assert.deepEqual(crafted([low(0), low(1), low(2), low(3, 20, 20, 0), low(4), low(5)], same)[0], [[0, 1, 2]], "one ordinary poll ends the run: 3 + 2");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 20, 0), low(3), low(4)], same)[0], [], "2 + 2 around one ordinary poll: nothing");
  // other areas listed in between do not count; the polls of one area follow one another
  assert.deepEqual(crafted([low(0), low(1), low(2), low(3), low(4), low(5)], (i) => (i % 2 ? "b" : "a"))[0].sort(), [[0, 2, 4], [1, 3, 5]].sort(), "areas a and b interleaved: a run in each");
  // a poll the rows check does not read (no row) is stepped over; so is a poll with the other option only
  assert.deepEqual(crafted([low(0), low(1), low(3), low(4)], same)[0], [[0, 1, 3, 4]], "poll 2 is not read: stepped over");
  assert.deepEqual(crafted([low(0), low(1), [2, 1, 30, 30, 0], low(3), low(4)], same)[0], [[0, 1, 3, 4]], "poll 2 has rows of another option only: this option is not read there, stepped over");
  assert.deepEqual(crafted([low(0), low(1), low(2, 20, 0, -5, 1)], same)[0], [], "different options do not join");
  // an area of one or two polls cannot hold a run
  assert.deepEqual(crafted([low(0), low(1), low(2)], (i) => "area" + i)[0], [], "each poll alone in its area");
  assert.deepEqual(crafted([low(0), low(1), low(2)], (i) => (i < 2 ? "a" : "b"))[0], [], "two polls in an area and one alone");
  // stricter: v <= 0.1 e
  const both = crafted([low(0, 20, 2), low(1, 20, 2), low(2, 20, 2), low(3, 20, 3), low(4, 20, 3), low(5, 20, 3)], same);
  assert.deepEqual(both[0], [[0, 1, 2, 3, 4, 5]], "ordinary: one run of six");
  assert.deepEqual(both[1], [[0, 1, 2]], "stricter: the run of three at a tenth (the polls at 3 of 20 are over a tenth)");
});

// ---------- a small table to plant in: 300 polls, 10 areas, a contest of three options and a second contest to be set against
function synth(seed) {
  let a = seed || 7; const rnd = () => { a = (Math.imul(a, 1103515245) + 12345) & 0x7fffffff; return a / 0x7fffffff; };
  const n = 300, share = [0.5, 0.3, 0.2], A = new Float64Array(n * 3), B = new Float64Array(n * 3);
  for (let i = 0; i < n; i++) {
    const t = 250 + Math.floor(rnd() * 150);
    for (let j = 0; j < 3; j++) { A[i * 3 + j] = Math.round(t * share[j] * (0.9 + 0.2 * rnd())); B[i * 3 + j] = Math.round(t * share[j] * (0.9 + 0.2 * rnd())); }
  }
  return {n, kind: "mixed", order: ["A", "B"], ids: Array.from({length: n}, (_, i) => "p" + i), muni: Array.from({length: n}, (_, i) => "area" + (i % 10)),
    grp: Array.from({length: n}, () => "all"), style: Array.from({length: n}, () => "all"), contests: {A: {opts: ["x", "y", "z"], m: 3, V: A, ref: "B"}, B: {opts: ["p", "q", "r"], m: 3, V: B, ref: "A"}}};
}
// polls of one area, in file order: area k holds polls k, k+10, k+20, ...
const areaPolls = (k, count, from) => Array.from({length: count}, (_, q) => k + 10 * ((from || 0) + q));
function put(t, polls, fn) {      // fn(poll, old row) -> new row of contest A
  const V = t.contests.A.V.slice();
  for (const i of polls) { const row = fn(i, [V[i * 3], V[i * 3 + 1], V[i * 3 + 2]]); for (let j = 0; j < 3; j++) V[i * 3 + j] = row[j]; }
  return Object.assign({}, t, {contests: Object.assign({}, t.contests, {A: Object.assign({}, t.contests.A, {V})})});
}
const zero = (i, r) => [0, r[1], r[2]];
const marked = (res, polls) => polls.filter((i) => res.sets.run.has(RR.key3(i, "A", 0))).length;
test("the synthetic table: nothing as published; a column left out at 5 polls in a row is marked at every one", () => {
  const t = synth(); Study.ensureMain(t);
  assert.equal(Runs.check(t).runs.length, 0, "no run in the unplanted table");
  const p = areaPolls(3, 5, 4), r = Runs.check(put(t, p, zero));
  assert.equal(marked(r, p), 5); assert.equal(r.runs.length, 1); assert.equal(r.runs[0].n, 5);
  assert.ok(r.runs[0].short >= 50); assert.equal(r.marks.length, 5);
  assert.deepEqual(r.marks.map((m) => m.i), p); assert.ok(r.marks.every((m) => m.option === "x" && m.c === "A"));
});

test("\"total short too\": a column left out takes ballots out of the total; votes moved to another option do not", () => {
  const t = synth(); Study.ensureMain(t); const p = areaPolls(3, 5, 4);
  const left = Runs.check(put(t, p, zero));                                           // the party's votes are gone; the contest's total is short
  const moved = Runs.check(put(t, p, (i, r) => [0, r[1] + r[0], r[2]]));              // the party's votes went to another option; the total is the same
  assert.equal(left.runs.length, 1); assert.equal(moved.runs.length, 1);
  assert.equal(left.runs[0].totalShort, true, "total short too");
  assert.equal(moved.runs[0].totalShort, false, "the total is not short: the votes went elsewhere in the same contest");
  assert.ok(left.marks.every((m) => m.totalShort === true) && moved.marks.every((m) => m.totalShort === false));
  // one contest per ballot: nothing to set the total against, so no label
  const lone = put(t, p, zero); lone.contests = {A: Object.assign({}, lone.contests.A, {ref: null})};
  lone.order = ["A"];
  const solo = Runs.check(lone);
  assert.equal(solo.runs.length, 1); assert.equal(solo.runs[0].totalShort, null);
  assert.match(Runs.WORDS.totalShort, /short at these polls too/); assert.match(Runs.WORDS.totalUnknown, /no second contest/);
});

test("what it does not catch (planted in the synthetic table): a run broken by one ordinary poll, a run of two, polls in areas of their own, polls it does not read", () => {
  const t = synth(); Study.ensureMain(t);
  const six = areaPolls(2, 6, 3), broken = [six[0], six[1], six[3], six[4]];            // the third and sixth stay ordinary: 2 + 2 around one poll... (polls six[2] and six[5] ordinary)
  assert.equal(marked(Runs.check(put(t, broken, zero)), broken), 0, "2 + 2 around one ordinary poll: not marked");
  const three = areaPolls(2, 3, 3), brokenThree = [three[0], three[1]];
  assert.equal(Runs.check(put(t, brokenThree, zero)).runs.length, 0, "a run of two is not a run");
  // the same five polls, each alone in an area of its own: nothing to be set against, no run
  const five = areaPolls(4, 5, 5), alone = Object.assign({}, put(t, five, zero), {muni: t.muni.map((m, i) => (five.includes(i) ? "alone" + i : m))});
  assert.equal(Runs.check(alone).runs.length, 0, "each poll alone in its area: no run");
  // polls with under 25 valid votes are not read: a run made of them is not found
  const small = areaPolls(6, 5, 2), tiny = put(t, small, (i) => [0, 6, 4]);
  assert.equal(marked(Runs.check(tiny), small), 0, "polls with under 25 valid votes are not read");
  // and one such poll in the middle of a run is stepped over: the run is found at the other polls
  const mid = areaPolls(5, 5, 6), stepped = put(put(t, mid, zero), [mid[2]], () => [0, 6, 4]), rs = Runs.check(stepped);
  assert.equal(marked(rs, [mid[0], mid[1], mid[3], mid[4]]), 4, "stepped over: the other four are marked"); assert.equal(marked(rs, [mid[2]]), 0);
});

test("the races gate does not change a run: Rows.check gives the same rows gated or not", () => {
  for (const name of ["ca-sk-2024-10-28"]) {
    const f = H.fixture(name), t = H.tableOfDump(Object.assign({polls: f.polls}, f)); Study.ensureMain(t);
    assert.equal(t.kind, "races");
    const gated = Rows.check(t), open = Rows.check(t, {gate: false});
    assert.equal(gated.gate.on, true);
    for (const k of ["i", "j", "v", "e", "z"]) assert.deepEqual(gated.R[k], open.R[k], "the rows are the same, gated or not: " + k);
    const a = Runs.check(t), b = Runs.check(t, {rows: open});
    assert.deepEqual([...a.sets.run].sort(), [...b.sets.run].sort());
    // no polling station of a run is alone in its area
    const size = new Map(); for (const m of t.muni) size.set(m, (size.get(m) || 0) + 1);
    assert.ok(a.marks.every((m) => size.get(t.muni[m.i]) >= 3));
  }
});

test("it says why it cannot run, and gives no marks then", () => {
  const f = H.fixture("ca-sk-2024-10-28"), t = H.tableOfDump(Object.assign({polls: f.polls}, f));
  const none = Runs.check(Object.assign({}, t, {muni: null, muniWhy: "the file names no district or area for its polls, so their neighbours cannot be told"}));
  assert.equal(none.ok, false); assert.match(none.why, /neighbours cannot be told/); assert.deepEqual(none.marks, []); assert.equal(none.sets.run.size, 0);
  assert.match(Runs.canRun({kind: null, why: "the page cannot tell what kind of vote this is"}), /kind of vote/);
});

test("a 300,000-poll file runs in seconds, with runs planted in it", () => {
  const n = 300000, m = 6, V = new Float64Array(n * m), rnd = (() => { let a = 12345; return () => { a = (Math.imul(a, 1103515245) + 12345) & 0x7fffffff; return a / 0x7fffffff; }; })();
  const share = [0.4, 0.3, 0.15, 0.1, 0.04, 0.01];
  for (let i = 0; i < n; i++) { const tot = 30 + Math.floor(rnd() * 900); for (let j = 0; j < m; j++) V[i * m + j] = Math.round(tot * share[j] * (0.8 + 0.4 * rnd())); }
  const areas = 3000, polls = []; for (let k = 0; k < 40; k++) for (let q = 0; q < 6; q++) { const i = (k * 70 + 5) + areas * q; polls.push(i); V[i * m] = 0; }
  const table = {n, kind: "lists", order: ["c"], ids: Array.from({length: n}, (_, i) => "p" + i), muni: Array.from({length: n}, (_, i) => "m" + (i % areas)), grp: Array.from({length: n}, () => "all"), style: Array.from({length: n}, () => "all"), contests: {c: {opts: ["a", "b", "c", "d", "e", "f"], m, V, ref: null}}};
  const t0 = Date.now(), res = Runs.check(table), secs = (Date.now() - t0) / 1000;
  console.log(`  300,000 polls x 6 options: ${secs.toFixed(1)} s (neighbour check included), ${res.runs.length} runs, ${res.pollsMarked} polls marked`);
  assert.ok(res.ok); assert.ok(res.runs.length >= 30, "the planted runs are found: " + res.runs.length);
  assert.ok(secs < 30, secs + " s");
});

test("the card is plain: a number, why, what a mark means, limits, and what the file needs; it says a run is only something to check", () => {
  const C = Runs.CARD;
  assert.equal(C.id, "runs");
  for (const k of ["title", "number", "why", "means", "needs"]) assert.ok(typeof C[k] === "string" && C[k].length > 10, k);
  assert.ok(Array.isArray(C.limits) && C.limits.length >= 3);
  assert.match(C.means, /three or more polls in a row where the same party is far below what the area usually gives it/i);
  assert.match(C.means, /check these polls against the office's own totals/i);
  assert.match(C.limits.join(" "), /really votes differently/);
  const text = JSON.stringify(C) + JSON.stringify(Runs.WORDS);
  assert.doesNotMatch(text, /fraud|proof|rigged|cheat|steal|stolen|tamper|manipulat/i);
  for (const f of [C.title, C.number, C.why, C.means, C.needs, ...C.limits]) assert.ok(f.split(/[.;]/).filter((s) => s.trim()).length <= 3, "short: " + f);
});

// ---------- catch rates and cost against the study's stored figures
test("catch rates: the JS rate by run length and way equals the study's on the same plantings, and sits near the study's all-file figure", {skip}, () => {
  const all = RR.allRates(), sall = RR.storedAll(), t = RR.tables(all, sall);
  let cellsN = 0;
  for (const f of all) {
    assert.deepEqual(f.diffs, [], f.name + ": every planted run is hit by as many polls as the study's run check, rows check and stricter settings hit");
    assert.equal(f.base.pollsRead, f.base.studyPollsRead, f.name);
    for (const [k, c] of Object.entries(f.cells)) { const s = f.stored[k]; for (const x of Object.keys(s)) { cellsN++; assert.equal(c[x] || 0, s[x], `${f.name} ${k} ${x}`); } }
  }
  for (const k of Object.keys(t.pooledSame)) for (const x of ["runs", "run_any", "run_strict_any", "rows_any", "either_any", "caught_total_short_too"]) assert.equal(t.pooledJs[k][x] || 0, t.pooledSame[k][x] || 0, k + " " + x);
  // JS against the study's figure over all 688 files: the same plantings are not in it, only the same rule; a binomial test of the pooled rate (the files differ, so allow what the file mix explains)
  console.log(`  ${cellsN} stored cell figures equal; largest |z| of the pooled run-check rate against the study's all-file figure over the cells of the table: ${t.maxZ.toFixed(2)} (the 15 files are not a random sample of the 688)`);
  assert.ok(t.maxZ <= 6, "max |z| " + t.maxZ);
  const notes = process.env.SNIFFTEST_NOTES; if (notes) fs.writeFileSync(notes, t.text + "\n" + RR.costText(sall).text);
});

test("cost: polls marked per 10,000 polls read, in the real files as published, from the study's stored figures; the JS reads the same on its 15 files", {skip}, () => {
  const sall = RR.storedAll(), c = RR.costText(sall);
  console.log(`  ${sall.cost.length} files, ${c.n.toLocaleString("en")} polls read: ordinary ${c.ordinary.toFixed(1)}, stricter ${c.stricter.toFixed(1)} per 10,000`);
  assert.equal(sall.cost.length, 702); assert.equal(c.n, 11062600);
  assert.ok(Math.abs(c.ordinary - 15.6) < 0.05 && Math.abs(c.stricter - 6.7) < 0.05, "the study's own figures: 15.6 and 6.7 in 10,000");
  for (const f of RR.allRates()) {
    const x = sall.cost.find((y) => y.name === f.name);
    assert.equal(f.base.polls, x.ordinary.polls, f.name + ": polls in runs, ordinary"); assert.equal(f.base.runs, x.ordinary.runs); assert.equal(f.base.strictPolls, x.stricter.polls, f.name + ": polls in runs, stricter");
  }
});

test("Manitoba 2003: the run of the known difference is found (9 of its 10 polls; the tenth follows one ordinary poll)", {skip}, () => {
  const f = require("path").join(H.DATA, "_derived", "port_runs", "ca-mb-2003-06-03.json");
  if (!fs.existsSync(f)) return;
  const base = RR.tableOf("ca-mb-2003-06-03"), r = Runs.check(base);
  assert.equal(r.runs.length, 5); assert.equal(r.pollsMarked, 27);          // study/PREREGISTRATION.md, 19 December 2026 15:02: 5 runs, 27 polls
  assert.equal(r.runs.filter((x) => x.n === 9).length, 1, "the nine-poll run");
});
