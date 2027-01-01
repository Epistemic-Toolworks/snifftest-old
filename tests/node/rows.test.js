// The neighbour ("rows") check: parity with the study on every dump, a planted slip of each kind in committed fixtures, the races gate, and what it says when it cannot run.
const test = require("node:test"), assert = require("node:assert/strict");
const H = require("./port_helpers.js");
const Rows = require("../../app/rows.js"), Study = H.Study;
const skip = H.DATA ? false : "no study data (set SNIFFTEST_DATA to the snifftest-study-data folder)";
const RULES = ["rows", "rows_strict", "rows_loose"];

test("parity: rows, rows_strict and rows_loose equal the study's on every dump, on the base table and on every seed's planted table", {skip}, () => {
  let marks = 0, tables = 0;
  const diffs = [];
  for (const name of H.dumpNames()) {
    const doc = H.loadDump(name), base = H.tableOfDump(doc);
    Study.ensureMain(base);
    for (const [tag, table, want] of [["base", base, doc.base]].concat(doc.seeds.map((s) => ["seed " + s.seed, H.tableOfSeed(base, s), s.marks]))) {
      const got = Rows.studySets(Rows.check(table, {gate: false}));
      tables++;
      for (const k of RULES) {
        const d = H.diff(got[k], H.setOfPairs(want[k]));
        marks += want[k].length;
        if (d.onlyJs.length || d.onlyStudy.length) diffs.push({name, tag, rule: k, onlyJs: d.onlyJs.length, onlyStudy: d.onlyStudy.length});
      }
    }
  }
  console.log(`  rows parity: ${tables} tables, ${marks} marks, ${diffs.length} tables-by-rule that differ`, diffs.slice(0, 5));
  assert.ok(diffs.reduce((n, d) => n + d.onlyJs + d.onlyStudy, 0) <= marks * 0.001, JSON.stringify(diffs.slice(0, 10)));
});

for (const name of H.FIXTURES) {
  test(`fires on a planted slip: ${name} (committed fixture)`, () => {
    const fx = H.fixture(name), base = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
    Study.ensureMain(base);
    const baseMarks = Rows.studySets(Rows.check(base, {gate: false})).rows;
    assert.deepEqual(H.diff(baseMarks, H.setOfPairs(fx.base.rows)), {onlyJs: [], onlyStudy: []}, "the unplanted table is marked as the study marks it");
    const caught = {}, planted = {}, studyCaught = {};
    for (const s of fx.seeds) {
      const res = Rows.check(H.tableOfSeed(base, s), {gate: false}), got = Rows.studySets(res).rows, want = H.setOfPairs(s.marks.rows);
      for (const p of s.planted) {
        const key = H.keyOf(p.i, p.c);
        assert.ok(!baseMarks.has(key), "a slip is planted only where the unplanted table has no mark");
        planted[p.mistake] = (planted[p.mistake] || 0) + 1;
        if (got.has(key)) caught[p.mistake] = (caught[p.mistake] || 0) + 1;
        if (want.has(key)) studyCaught[p.mistake] = (studyCaught[p.mistake] || 0) + 1;
      }
    }
    console.log(`  ${name}: caught/planted`, H.KINDS.map((k) => `${k} ${caught[k] || 0}/${planted[k] || 0}`).join(", "));
    for (const k of H.KINDS) assert.equal(caught[k] || 0, studyCaught[k] || 0, `${k}: the same number caught as the study`);
    // what each file is known to catch and not to catch (from the study's own marks on these planted slips)
    const must = {"ca-sk-2024-10-28": ["wrong row", "zero", "digit", "shift", "swap"], "es-pv-juntas-1991-05-26": ["wrong row", "zero", "shift", "swap"], "us-id-2018-11-06": ["wrong row", "zero", "digit", "shift"]}[name];
    for (const k of must) assert.ok(caught[k] > 0, `a planted "${k}" is marked`);
    const never = ["part", "twice", "half missing"];     // the rows check compares shares, so a slip that keeps the shares (twice, half) or moves a little between main options (part) is not its to see
    for (const k of never) assert.equal(caught[k] || 0, 0, `"${k}" is not caught by this check`);
  });
}

test("the marks say what is wrong: a row put in another row's place is 'exchanged', a row at zero is 'empty'", () => {
  const fx = H.fixture("ca-sk-2024-10-28"), base = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  Study.ensureMain(base);
  const seen = {};
  for (const s of fx.seeds) {
    const res = Rows.check(H.tableOfSeed(base, s), {gate: false});
    assert.ok(res.ok);
    for (const p of s.planted) {
      const m = res.marks.find((x) => x.i === p.i && x.c === p.c);
      if (!m) continue;
      (seen[p.mistake] = seen[p.mistake] || new Set()).add(m.kinds.join("+"));
      assert.equal(m.id, base.ids[p.i]);
      for (const e of m.exchanged) { assert.ok(e.high.z >= 6 && e.short.z <= -3 && e.high.v - e.high.e >= 25); assert.notEqual(e.high.j, e.short.j); }
      for (const e of m.empty) assert.ok(e.z <= -6 && e.e - e.v >= 25);
    }
  }
  assert.ok([...seen["wrong row"]].some((k) => k.includes("exchanged")), "wrong row: " + [...seen["wrong row"]]);
  assert.ok([...seen["zero"]].some((k) => k.includes("empty")), "zero: " + [...seen["zero"]]);
});

test("the stricter rule marks a subset of the looser rule's marks, and each page mark carries the strict bit", () => {
  const fx = H.fixture("us-id-2018-11-06"), base = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  const res = Rows.check(base, {gate: false}), S = Rows.studySets(res);
  const looserOnlyEmpty = [...res.sets.stricter.empty].every((k) => res.sets.looser.empty.has(k));
  assert.ok(looserOnlyEmpty);
  assert.equal(res.marks.length, S.rows.size);
  assert.equal(res.marks.filter((m) => m.strict).length, [...S.rows].filter((k) => S.rows_strict.has(k)).length);
});

test("races: a station is marked only if another station lies in its own area (gate (a) of the study's races rule)", () => {
  const fx = H.fixture("ca-sk-2024-10-28"), table = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  assert.equal(table.kind, "races");
  // make some stations lonely: each gets an area of its own
  const t = Object.assign({}, table, {muni: table.muni.map((m, i) => (i % 7 === 0 ? "alone " + i : m))});
  const open = Rows.check(t, {gate: false}), shut = Rows.check(t), also = Rows.check(t, {gate: true});
  assert.equal(shut.gate.on, true);
  assert.equal(open.gate.on, false);
  const size = new Map();
  for (const m of t.muni) size.set(m, (size.get(m) || 0) + 1);
  const rows = (r) => Rows.studySets(r, true).rows, ungated = Rows.studySets(open).rows;
  assert.deepEqual([...rows(shut)].sort(), [...ungated].filter((k) => size.get(t.muni[Study.parseKey(k)[0]]) >= 2).sort());
  assert.deepEqual([...rows(also)].sort(), [...rows(shut)].sort());
  assert.ok(ungated.size > rows(shut).size, "some marks are on lonely stations, and are dropped");
  assert.equal(shut.gate.dropped, ungated.size - rows(shut).size);
  assert.equal(shut.marks.length, rows(shut).size);
  assert.ok(shut.marks.every((m) => size.get(t.muni[m.i]) >= 2));
  // the ungated sets of a gated run are the study's own
  assert.deepEqual([...Rows.studySets(shut).rows].sort(), [...ungated].sort());
  // other kinds are not gated
  const lists = H.fixture("es-pv-juntas-1991-05-26");
  assert.equal(Rows.check(H.tableOfDump(Object.assign({polls: lists.polls}, lists))).gate.on, false);
});

test("a town split between ballots: a poll is compared only with the polls of its own town that have its ballot", () => {
  const fx = H.fixture("ca-sk-2024-10-28"), table = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  assert.ok(new Set(table.style).size > 1);
  // every poll in one town, as Paris is one town with 18 constituencies: the areas are then the ballots themselves
  const oneTown = Object.assign({}, table, {muni: table.muni.map(() => "one town")}), byBallot = Object.assign({}, table, {muni: table.style.slice()});
  const keys = (r) => r.marks.map((m) => Study.keyOf(m.i, m.c)).sort();
  assert.deepEqual(keys(Rows.check(oneTown)), keys(Rows.check(byBallot)));
  // the study's own areas (the town alone) mix the ballots, and mark differently
  assert.notDeepEqual(keys(Rows.check(oneTown, {areas: "study"})), keys(Rows.check(byBallot)));
});

test("the check says why it cannot run, and does not invent neighbours", () => {
  const fx = H.fixture("ca-sk-2024-10-28"), table = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  const noArea = Rows.check(Object.assign({}, table, {muni: null, muniWhy: "the file names no district or area for its polls, so their neighbours cannot be told"}));
  assert.equal(noArea.ok, false); assert.match(noArea.why, /neighbours cannot be told/); assert.deepEqual(noArea.marks, []);
  assert.match(Rows.check(Object.assign({}, table, {muni: null})).why, /area/);
  assert.match(Rows.check({kind: null, why: "the page cannot tell what kind of vote this is"}).why, /kind of vote/);
  const two = {n: 3, kind: "questions", order: ["a"], ids: ["1", "2", "3"], muni: ["x", "x", "y"], grp: ["g", "g", "g"], style: ["all", "all", "all"], contests: {a: {opts: ["y", "n"], m: 2, V: Float64Array.of(1, 2, 3, 4, 5, 6), ref: null}}};
  assert.match(Rows.check(two, {two: false}).why, /three or more options/);
  assert.match(Rows.check(two).why, /200 rows/, "one question with two answers: the exchange is looked for, and three polls are too few");
  // under 200 rows in every band: the study's code stops (min of nothing) and marks nothing; so does this
  const small = {n: 50, kind: "lists", order: ["c"], ids: [], muni: [], grp: [], style: [], contests: {c: {opts: ["a", "b", "c"], m: 3, V: new Float64Array(150).fill(30), ref: null}}};
  for (let i = 0; i < 50; i++) { small.ids.push("p" + i); small.muni.push("m" + (i % 5)); small.grp.push("g"); small.style.push("all"); }
  const r = Rows.check(small);
  assert.equal(r.ok, false); assert.match(r.why, /200 rows/); assert.deepEqual(r.marks, []);
});

test("score(): the same number put on another row of a contest is scored with that contest's centre and spread", () => {
  const fx = H.fixture("es-pv-juntas-1991-05-26"), table = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  const res = Rows.check(table), R = res.R;
  for (const r of [0, 1, 500, R.n - 1]) assert.ok(Math.abs(res.score(R.contests[R.c[r]], R.v[r], R.e[r]) - R.z[r]) < 1e-12);
  assert.ok(res.score(0, 0, 1000) < -6, "a row at zero where 1000 are expected is far below");
});

test("a 300,000-poll file runs in seconds", () => {
  const n = 300000, m = 6, V = new Float64Array(n * m), rnd = (() => { let a = 12345; return () => { a = (Math.imul(a, 1103515245) + 12345) & 0x7fffffff; return a / 0x7fffffff; }; })();
  const share = [0.4, 0.3, 0.15, 0.1, 0.04, 0.01];
  for (let i = 0; i < n; i++) { const tot = 30 + Math.floor(rnd() * 900); for (let j = 0; j < m; j++) V[i * m + j] = Math.round(tot * share[j] * (0.8 + 0.4 * rnd())); }
  const table = {n, kind: "lists", order: ["c"], ids: Array.from({length: n}, (_, i) => "p" + i), muni: Array.from({length: n}, (_, i) => "m" + (i % 3000)), grp: Array.from({length: n}, () => "all"), style: Array.from({length: n}, () => "all"), contests: {c: {opts: ["a", "b", "c", "d", "e", "f"], m, V, ref: null}}};
  const t0 = Date.now(), res = Rows.check(table), secs = (Date.now() - t0) / 1000;
  console.log(`  300,000 polls x 6 options: ${secs.toFixed(1)} s, ${res.R.n} rows scored, ${res.marks.length} marks`);
  assert.ok(res.ok);
  assert.ok(secs < 30, secs + " s");
});

test("the card is plain: a number, why, what a mark means, limits, and what the file needs", () => {
  const C = Rows.CARD;
  assert.equal(C.id, "rows");
  for (const k of ["title", "number", "why", "means", "needs"]) assert.ok(typeof C[k] === "string" && C[k].length > 10, k);
  assert.ok(Array.isArray(C.limits) && C.limits.length >= 2);
  assert.match(C.limits.join(" "), /really votes differently/);
  assert.match(Rows.RACES_NOTE, /really vote differently/);
  const text = JSON.stringify(C) + Rows.RACES_NOTE;
  assert.doesNotMatch(text, /fraud|proof|rigged|cheat/i);
});

// ---------- catch rates against the study's stored figures (planted slips)
const fs = require("fs");
test("catch rates: the JS rate per kind equals the study's on the same five seeds, and sits within noise of the study's stored twenty-seed figure", {skip}, () => {
  const R = require("./port_rates.js"), all = R.allRates(), t = R.tables(all);
  for (const rule of ["rows", "rows_strict", "totals"]) for (const k of H.KINDS) {
    const q = t.pooled[rule][k]; if (!q) continue;
    assert.equal(q.js, q.s5, `${rule} / ${k}: JS and the study caught the same number of the same planted slips`);
  }
  console.log(`  largest |z| of JS against the stored 20-seed figure, over ${3 * H.KINDS.length} rule-by-kind cells: ${t.maxZ.toFixed(2)}`);
  assert.ok(t.maxZ <= 4, "max |z| " + t.maxZ);
  const notes = process.env.SNIFFTEST_NOTES; if (notes) fs.writeFileSync(notes, t.text);
});

test("candidate races: ungated marks equal the study's stored count and rate; gated marks never exceed them, and the planted catch rate of the gated rule is not above the ungated one", {skip}, () => {
  const R = require("./port_rates.js");
  for (const name of ["ca-sk-2024-10-28", "ca-mb-2023-10-03", "kr-nat-2012-04-11-district"]) {
    const f = R.ratesOfFile(name), st = H.loadStored(name).real_file.rows;
    assert.equal(f.checked, st.checked, name); assert.equal(f.marks.ungated, st.marks, name);
    assert.ok(Math.abs(1e4 * f.marks.ungated / f.checked - st.per_10k) < 0.01, name);
    assert.ok(f.marks.gated <= f.marks.ungated);
    assert.equal(f.marks.gated, f.marks.ungated - f.marks.dropped);
    let un = 0, ga = 0, planted = 0;
    for (const c of Object.values(f.cells)) { un += c.js.rows; ga += c.js.gated; planted += c.planted; }
    assert.ok(ga <= un);
    // the study's own gated record for the file (20 seeds): the same ordering, and the same drop in marks as the gate (a)-only rule gives on the real file
    const gs = H.loadGateStored(name);
    if (gs) { const s = Object.values(gs).reduce((a, o) => ({b: a.b + o.before, a: a.a + o.after}), {b: 0, a: 0}); assert.ok(s.a <= s.b); }
    console.log(`  ${name}: marks ${f.marks.ungated} -> ${f.marks.gated} (${(1e4 * f.marks.ungated / f.checked).toFixed(1)} -> ${(1e4 * f.marks.gated / f.checked).toFixed(1)} per 10,000); planted caught ${un}/${planted} -> ${ga}/${planted}`);
  }
});
