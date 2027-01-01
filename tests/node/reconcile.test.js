// Two copies of one set of results, side by side (app/reconcile.js).
//   (a) parity with the study's Python (study/reconcile_sov.py): the names given to rows of numbers, the three-readings label, the "itself" label
//   (b) planted: slips put into a second copy of each small corpus file, read through the page's reader, are each named with the right class
//   (c) what the study measured with this (real differences in California's documents; nothing was planted there)
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path");
const {ROOT, Read, Checks, corpus, practice, specCsv} = require("./helpers.js");
const Reconcile = require(path.join(ROOT, "app/reconcile.js"));
const FIX = JSON.parse(fs.readFileSync(path.join(ROOT, "tests", "corpus", "port", "reconcile.json"), "utf8"));
const DATA = process.env.SNIFFTEST_DATA || "";
const REAL = DATA && fs.existsSync(path.join(DATA, "_derived", "reconcile_sov")) ? path.join(DATA, "_derived", "reconcile_sov") : "";

// ---------------------------------------------------------------- (a) parity with the Python
test("parity: the name for two figures, the name for a row, who stands alone, what the supplement says: the Python's, on every example", () => {
  let n = 0;
  for (const part of ["real", "synthetic"]) {
    for (const x of FIX[part].pair) { n++; assert.equal(Reconcile.namePair(x.a, x.b), x.kind, JSON.stringify(x)); }
    for (const x of FIX[part].seq) { const r = Reconcile.nameRow(x.a, x.b); n++; assert.equal(r.kind, x.kind, JSON.stringify(x)); assert.deepEqual(r.diffs, x.diffs, JSON.stringify(x)); }
    for (const x of FIX[part].three) { n++; assert.equal(Reconcile.three(x.s, x.t, x.p), x.w, JSON.stringify(x)); }
  }
  for (const x of FIX.synthetic.itself) { n++; assert.equal(Reconcile.itself(x.pairs, x.blk), x.w, JSON.stringify(x)); }
  assert.ok(n > 1500, n + " examples");
  assert.deepEqual(FIX.stored_vs_now, {}, "in the dump, the name the study stored is the name its functions give now");
  console.log(`  parity: ${n} examples (${FIX.real.pair.length + FIX.real.seq.length} real rows, ${FIX.real.three.length} real three-readings), 0 differences`);
  const seen = {};
  for (const x of [...FIX.real.pair, ...FIX.synthetic.pair, ...FIX.real.seq, ...FIX.synthetic.seq]) seen[x.kind] = (seen[x.kind] || 0) + 1;
  for (const k of ["same", "exchanged", "exchanged, nearly", "one figure differs", "both differ", "several differ", "not compared", "differs, not lined up"]) assert.ok(seen[k] > 0, "no example of " + k);
  const w = {};
  for (const x of [...FIX.real.three, ...FIX.synthetic.three]) w[x.w] = (w[x.w] || 0) + 1;
  for (const k of ["all agree", "statement alone", "totals line alone", "districts alone", "all three differ", "no districts to add"]) assert.ok(w[k] > 0, "no example of " + k);
  const it = {};
  for (const x of FIX.synthetic.itself) it[x.w] = (it[x.w] || 0) + 1;
  assert.equal(Object.keys(it).length, 5, JSON.stringify(it));
});

test("parity, live: every row the study stored for the 31 California elections gets the same name (when SNIFFTEST_DATA is set)", { skip: REAL ? false : "no study data (set SNIFFTEST_DATA)" }, () => {
  let n = 0, rows = 0;
  for (const f of fs.readdirSync(REAL).filter((x) => x.endsWith(".json")).sort()) {
    const d = JSON.parse(fs.readFileSync(path.join(REAL, f), "utf8"));
    for (const r of d.rows) {
      if (r.kind === "in one document only") continue;
      rows++;
      if ("three" in r) {
        assert.equal(Reconcile.namePair(r.statement, r.supplement), r.kind, f + " " + JSON.stringify(r));
        if (r.three !== "not read") assert.equal(Reconcile.three(r.statement, r.supplement, r.districts_added), r.three, f);
      } else assert.equal(Reconcile.nameRow(r.statement, r.supplement).kind, r.kind, f + " " + JSON.stringify(r));
      n++;
    }
  }
  console.log(`  live parity: ${n} stored rows from the study's output, 0 differences`);
  assert.equal(n, rows);
});

test("difflib's tie-breaks: the matcher gives the Python's blocks where the same number repeats", () => {
  // checked against Python 3.13: SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
  const O = (a, b) => Reconcile.opcodes(a, b).map((x) => x.join(","));
  assert.deepEqual(O([1, 2, 3], [3, 2, 1]), ["insert,0,0,0,2", "equal,0,1,2,3", "delete,1,3,3,3"]);
  assert.deepEqual(O([10, 20, 1, 2], [20, 10, 2, 1]), ["insert,0,0,0,1", "equal,0,1,1,2", "replace,1,2,2,3", "equal,2,3,3,4", "delete,3,4,4,4"]);
  assert.deepEqual(O([7, 8, 1, 5], [1, 2, 3, 4]), ["delete,0,2,0,0", "equal,2,3,0,1", "replace,3,4,1,4"]);
  assert.equal(Reconcile.nameSeq([1, 2, 3], [3, 2, 1]).kind, "exchanged");
  assert.equal(Reconcile.nameSeq([10, 20, 1, 2], [20, 10, 2, 1]).kind, "one figure differs", "the study's matcher: two pairs exchanged in a row of four reads as one figure");
  assert.equal(Reconcile.nameSeq([7, 8, 1, 5], [1, 2, 3, 4]).kind, "not compared");
  assert.equal(Reconcile.nameRow([7, 8, 1, 5], [1, 2, 3, 4]).kind, "differs, not lined up");
  assert.equal(Reconcile.nameSeq([0, 1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 7]).kind, "same", "the study's rule: one place skipped, 83% alike, is the same (see the report)");
  assert.equal(Reconcile.nameSeq([5, 5, 5, 5], [5, 5, 5, 5]).kind, "same");
  assert.equal(Reconcile.nameSeq([1, 2, 3, 4, 5], [2, 3, 4, 5, 1]).kind, "exchanged");
  assert.equal(Reconcile.ratio([1, 2, 3, 4], [1, 2, 3, 5]), 0.75);
});

test("the three readings and what the supplement says, by hand", () => {
  assert.equal(Reconcile.three([5, 6], [5, 6], [5, 6]), "all agree");
  assert.equal(Reconcile.three([9, 6], [5, 6], [5, 6]), "statement alone");
  assert.equal(Reconcile.three([5, 6], [9, 6], [5, 6]), "totals line alone");
  assert.equal(Reconcile.three([5, 6], [5, 6], [9, 6]), "districts alone");
  assert.equal(Reconcile.three([1, 6], [2, 6], [3, 6]), "all three differ");
  assert.equal(Reconcile.three([1, 6], [2, 6], null), "no districts to add");
  const blk = {unapp: [3, 0], multi: [2, 0], dist: [100, 50], other: []};
  assert.equal(Reconcile.itself([[105, 100, 0]], blk), "its own extra rows make up the difference");
  assert.equal(Reconcile.itself([[100, 90, 0]], blk), "its districts add to the Statement's figure");
  assert.equal(Reconcile.itself([[77, 90, 1]], Object.assign({}, blk, {other: [[0, 77]]})), "another district line carries the Statement's figure");
  assert.equal(Reconcile.itself([[77, 90, 1]], blk), "nothing in it carries the Statement's figure");
  assert.equal(Reconcile.itself([[77, 90, 1]], null), "no block read");
});

// ---------------------------------------------------------------- made-up readings, to reach every name through compare()
function mini(polls, contests) {   // polls: ids; contests: [{label, options, rows: [[figures] per poll]}]
  const U = polls.length;
  return {units: polls.map((id) => ({id, name: "Poll " + id})), contests: contests.map((c) => {
    const n = c.options.length, counts = new Float64Array(U * n).fill(NaN);
    c.rows.forEach((r, u) => r.forEach((v, o) => { counts[u * n + o] = v == null ? NaN : v; }));
    return {label: c.label, options: c.options, two: n === 2, counts, valid: new Float64Array(U).fill(NaN), rejected: new Float64Array(U).fill(NaN)};
  })};
}
const one = (opts, a, b) => Reconcile.compare(mini(["1"], [{label: "Q", options: opts, rows: [a]}]), mini(["1"], [{label: "Q", options: opts, rows: [b]}]));

test("compare names a row of any length as the Python does, for every example of the study's rows with the same length in both copies", () => {
  let n = 0;
  for (const x of [...FIX.real.seq, ...FIX.synthetic.seq]) {
    if (x.a.length !== x.b.length || x.a.length < 3) continue;
    const r = one(x.a.map((_, i) => "opt" + i), x.a, x.b);
    n++;
    if (x.kind === "same" && x.a.every((v, i) => v === x.b[i])) { assert.equal(r.rows.length, 0); assert.equal(r.polls.length, 0); continue; }
    assert.equal(r.rows.length, 1, JSON.stringify(x)); assert.equal(r.rows[0].kind, x.kind, JSON.stringify(x));
    if (x.kind === "same") assert.match(r.rows[0].plain, /not equal/, "a row the study calls the same, whose figures are not equal, is listed and says so");
    assert.equal(r.polls[0].kind, x.kind);
    assert.deepEqual(r.rows[0].diffs.map((d) => [d.a, d.b]), x.diffs.map((d) => [d[0], d[1]]));
    assert.ok(r.rows[0].plain.length > 5);
  }
  for (const x of [...FIX.real.pair, ...FIX.synthetic.pair]) {
    const r = one(["First", "Second"], x.a, x.b);
    n++;
    if (x.kind === "same") { assert.equal(r.rows.length, 0); continue; }
    assert.equal(r.rows[0].kind, x.kind, JSON.stringify(x));
  }
  assert.ok(n > 400, String(n));
});

test("a row the study's rule calls the same although one place is skipped is still listed, with the words saying so", () => {
  const r = one(["a", "b", "c", "d", "e", "f"], [0, 1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 7]);
  assert.equal(r.rows.length, 1); assert.equal(r.rows[0].kind, "same"); assert.match(r.rows[0].plain, /not equal/);
  assert.equal(r.counts.same, 1);
});

test("a big file: 300,000 polls, six contests, runs in seconds", () => {
  const U = 300000, mk = (flip) => {
    const contests = [];
    for (let q = 0; q < 6; q++) { const counts = new Float64Array(U * 2); for (let u = 0; u < U; u++) { counts[2 * u] = (u * 7 + q) % 500 + 20; counts[2 * u + 1] = (u * 13 + q) % 400 + 20; if (flip && u % 100 === 0 && q === 2) { const t = counts[2 * u]; counts[2 * u] = counts[2 * u + 1]; counts[2 * u + 1] = t; } } contests.push({label: "Q" + q, options: ["Yes", "No"], two: true, counts, valid: new Float64Array(U), rejected: new Float64Array(U)}); }
    return {units: Array.from({length: U}, (_, i) => ({id: "P" + i, name: "n" + i})), contests};
  };
  const t0 = Date.now(), c = Reconcile.compare(mk(false), mk(true)), ms = Date.now() - t0;
  let flipped = 0;
  for (let u = 0; u < U; u += 100) if ((u * 7 + 2) % 500 !== (u * 13 + 2) % 400) flipped++;   // where the two figures were equal, swapping them changes nothing
  assert.equal(c.rows.length, flipped); assert.equal(c.counts.exchanged, flipped); assert.equal(c.compared.rows, U * 6);
  console.log(`  300,000 polls x 6 contests: ${ms} ms`);
  assert.ok(ms < 8000, ms + " ms");
});

test("two answers: exchanged, exchanged nearly, one figure, both figures, in words", () => {
  const w = (a, b) => one(["Yes", "No"], a, b).rows[0];
  assert.equal(w([92, 214], [214, 92]).kind, "exchanged");
  assert.match(w([92, 214], [214, 92]).plain, /each other's/);
  assert.equal(w([1000, 600], [605, 996]).kind, "exchanged, nearly");
  assert.equal(w([92, 214], [99, 214]).kind, "one figure differs");
  assert.match(w([92, 214], [99, 214]).plain, /Yes: 92 in the first file, 99 in the second file \(\+7\)/);
  assert.equal(w([92, 214], [99, 200]).kind, "both differ");
  assert.equal(w([300, 300], [300, 301]).kind, "one figure differs", "equal figures are not 'exchanged'");
});

test("counts, poll names, scope, polls in one file only, contests in one file only", () => {
  const A = mini(["1", "2", "3", "4"], [{label: "Q1", options: ["Yes", "No"], rows: [[10, 20], [30, 40], [50, 60], [70, 80]]},
    {label: "Q2", options: ["Yes", "No"], rows: [[1, 2], [3, 4], [5, 6], [7, 8]]}, {label: "Q3", options: ["Yes", "No"], rows: [[1, 2], [3, 4], [5, 6], [7, 8]]}]);
  const B = mini(["1", "2", "3", "5"], [{label: "Q1", options: ["Yes", "No"], rows: [[20, 10], [30, 41], [50, 60], [70, 80]]},
    {label: "Q2", options: ["Yes", "No"], rows: [[2, 1], [3, 4], [5, 6], [7, 8]]}, {label: "Q4", options: ["Yes", "No"], rows: [[1, 2], [3, 4], [5, 6], [7, 8]]}]);
  const c = Reconcile.compare(A, B);
  assert.deepEqual(c.onlyA.map((x) => x.unit), ["4"]); assert.deepEqual(c.onlyB.map((x) => x.unit), ["5"]);
  assert.deepEqual(c.contestsOnlyA, ["Q3"]); assert.deepEqual(c.contestsOnlyB, ["Q4"]);
  assert.deepEqual(c.rows.map((r) => [r.unit, r.contest, r.kind, r.scope]), [["1", "Q1", "exchanged", "whole poll"], ["1", "Q2", "exchanged", "whole poll"], ["2", "Q1", "one figure differs", "this row only"]]);
  assert.deepEqual(c.counts, {exchanged: 2, "one figure differs": 1, same: 3 * 2 - 3});
  assert.deepEqual(c.polls.map((p) => [p.unit, p.kind, p.contests, p.of]), [["1", "one figure differs", 2, 2], ["2", "one figure differs", 1, 2]]);   // poll 1 as one row of four: the study's matcher reads two exchanged pairs as one figure
  assert.equal(c.compared.polls, 3);
});

test("blanks: a figure the second copy has emptied is named; one it has filled in is not a difference (as in Checks.compare)", () => {
  const full = mini(["1", "2"], [{label: "Q", options: ["Yes", "No"], rows: [[10, 20], [30, 40]]}]), part = mini(["1", "2"], [{label: "Q", options: ["Yes", "No"], rows: [[10, 20], [null, null]]}]);
  const gone = Reconcile.compare(full, part);
  assert.equal(gone.rows.length, 1); assert.equal(gone.rows[0].kind, "blank in one copy"); assert.match(gone.rows[0].plain, /blank in the second file/);
  const filled = Reconcile.compare(part, full);
  assert.equal(filled.rows.length, 0, "filled in is not a difference");
  assert.equal(Checks.compare(part, full).altered, 0);
  assert.equal(Checks.compare(full, part).altered, 2);
});

test("answers in the other copy under other names: the same answers are matched by name; the sides of a question by side; others are said in words", () => {
  const A = mini(["1"], [{label: "Q", options: ["Yes", "No"], rows: [[10, 20]]}]), B = mini(["1"], [{label: "Q", options: ["No", "Yes"], rows: [[20, 10]]}]);
  assert.equal(Reconcile.compare(A, B).rows.length, 0, "the columns are in another order; the figures agree");
  const C = mini(["1"], [{label: "Q", options: ["Against", "For"], rows: [[20, 11]]}]);
  const r = Reconcile.compare(A, C);
  assert.equal(r.renamed.length, 1); assert.equal(r.rows[0].kind, "one figure differs");
  const D = mini(["1"], [{label: "Q", options: ["Smith", "Jones"], rows: [[20, 10]]}]);
  const r2 = Reconcile.compare(A, D);
  assert.equal(r2.namesDiffer.length, 1); assert.equal(r2.rows.length, 0);
});

test("the matching is the page's: every figure that Checks.compare lists as changed is in a row here, and no other", () => {
  const A = mini(["1", "2", "3"], [{label: "Q", options: ["a", "b", "c"], rows: [[1, 2, 3], [4, 5, 6], [7, 8, 9]]}, {label: "R", options: ["Yes", "No"], rows: [[5, 6], [7, 8], [9, 10]]}]);
  const B = mini(["1", "2", "3"], [{label: "Q", options: ["a", "b", "c"], rows: [[1, 2, 4], [4, 5, 6], [7, 9, 8]]}, {label: "R", options: ["Yes", "No"], rows: [[5, 6], [8, 7], [9, 11]]}]);
  const theirs = new Set(Checks.compare(A, B).changed.map((x) => [x.unit, x.contest, x.option, x.a, x.b].join("|")));
  const ours = new Set();
  for (const r of Reconcile.compare(A, B).rows) r.options.forEach((o, i) => { if (r.a[i] !== r.b[i]) ours.add([r.unit, r.contest, o, r.a[i], r.b[i]].join("|")); });
  assert.deepEqual([...ours].sort(), [...theirs].sort());
});

// ---------------------------------------------------------------- (b) planted slips in the small corpus files, read through the page's reader
function mulberry(seed) { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/* A results file as {head, rows: [{poll, contest, answer, votes, ...}]}, and back (the same columns, in the same order). */
function tableOf(text) {
  let head = null; const rows = [];
  Read.eachRow(text, (cells) => { if (!head) head = cells.map((h) => h.trim().toLowerCase()); else rows.push(Object.fromEntries(head.map((h, k) => [h, cells[k]]))); });
  return {head, rows};
}
const textOf = (t) => specCsv(t.rows, t.head);
/* Where each poll's figures stand in the file: id -> [row] (the file's own rows, so a change to a row is a change to the file). */
function cellsOf(t) {
  const polls = new Map();
  for (const r of t.rows) { if (!polls.has(r.poll)) polls.set(r.poll, []); polls.get(r.poll).push(r); }
  return polls;
}
const clean = (v) => (/^\d+$/.test(v) ? Number(v) : null);
const KINDS = ["exchanged", "digit", "zeroed", "shifted", "poll missing", "contest missing"];
const FILES = ["sixty_polls.csv", "two_questions.csv", "tall_precinct.csv", "kind_contests.csv", "kind_lists.csv", "kind_rounds.csv", "kind_two_votes.csv", "partial.csv"].map(corpus).concat([practice]);

function plantInto(t, A, rand) {
  const polls = cellsOf(t), planted = [], skipped = [], B = {head: t.head, rows: t.rows.map((r) => Object.assign({}, r))};
  const mine = cellsOf(B), ids = [...mine.keys()].filter((id) => A.units.some((u) => u.id === id));
  const labelsInOrder = A.contests.map((c) => c.label);
  const used = new Set(), cut = labelsInOrder.length > 1 ? labelsInOrder[labelsInOrder.length - 1] : null;
  const pick = (ok) => { for (let tries = 0; tries < 400; tries++) { const id = ids[Math.floor(rand() * ids.length)]; if (used.has(id)) continue; const r = ok(id); if (r) { used.add(id); return r; } } return null; };
  const byContest = (id) => { const m = new Map(); for (const c of mine.get(id)) { if (c.contest === cut) continue; if (!m.has(c.contest)) m.set(c.contest, []); m.get(c.contest).push(c); } return m; };
  const val = (c) => clean(c.votes);
  // 1. two figures exchanged: the first two answers of one contest at one poll
  let p = pick((id) => { for (const [q, cs] of byContest(id)) if (cs.length >= 2 && val(cs[0]) !== null && val(cs[1]) !== null && val(cs[0]) !== val(cs[1])) return {id, q, cs}; });
  if (p) { [p.cs[0].votes, p.cs[1].votes] = [p.cs[1].votes, p.cs[0].votes]; planted.push({kind: "exchanged", id: p.id, contest: p.q, n: p.cs.length}); } else skipped.push("exchanged");
  // 2. one digit changed
  p = pick((id) => { for (const [q, cs] of byContest(id)) for (const c of cs) if (val(c) !== null && val(c) >= 10) return {id, q, c}; });
  if (p) { const v = val(p.c), w = v - (v % 10) + ((v % 10) + 3) % 10; p.c.votes = String(w); planted.push({kind: "digit", id: p.id, contest: p.q}); } else skipped.push("digit");
  // 3. one number zeroed
  p = pick((id) => { for (const [q, cs] of byContest(id)) for (const c of cs) if (val(c) !== null && val(c) > 0) return {id, q, c}; });
  if (p) { p.c.votes = "0"; planted.push({kind: "zeroed", id: p.id, contest: p.q}); } else skipped.push("zeroed");
  // 4. a whole row shifted one place: every figure of one poll moves to the next place (the last to the first)
  p = pick((id) => { const cs = [...byContest(id).values()].flat(); const v = cs.map(val); if (cs.length >= 4 && v.every((x) => x !== null) && new Set(v).size === v.length) return {id, cs, v}; });
  if (p) { const orig = p.cs.map((c) => c.votes); p.cs.forEach((c, k) => { c.votes = orig[(k + p.cs.length - 1) % p.cs.length]; }); planted.push({kind: "shifted", id: p.id, contests: [...new Set(p.cs.map((c) => c.contest))]}); } else skipped.push("shifted");
  // 5. a poll missing: all its rows taken out
  p = pick((id) => ({id}));
  const gone = new Set();
  if (p) { for (const r of mine.get(p.id)) gone.add(r); planted.push({kind: "poll missing", id: p.id}); } else skipped.push("poll missing");
  // 6. a contest missing: its rows taken out
  if (cut) { for (const r of B.rows) if (r.contest === cut) gone.add(r); planted.push({kind: "contest missing", contest: cut}); } else skipped.push("contest missing");
  B.rows = B.rows.filter((r) => !gone.has(r));
  return {B, planted, skipped};
}
/* The differences, found without Reconcile: every (poll, contest) where a count differs between the readings, matched by id, label and answer name. */
function direct(A, B) {
  const ub = new Map(B.units.map((x, i) => [x.id, i])), out = new Set();
  for (const C of A.contests) {
    const D = B.contests.find((x) => Read.norm(x.label) === Read.norm(C.label)); if (!D) continue;
    A.units.forEach((x, u) => {
      const v = ub.get(x.id); if (v == null) return;
      C.options.forEach((name, o) => { const p = D.options.findIndex((z) => Read.norm(z) === Read.norm(name)); if (p < 0) return; const a = C.counts[u * C.options.length + o], b = D.counts[v * D.options.length + p]; if (a !== b && Number.isFinite(a)) out.add(x.id + "\u0000" + C.label); });
    });
  }
  return out;
}

const TALLY = {}, SKIPPED = [];
for (const file of FILES) {
  const name = path.basename(file);
  test(`planted: ${name}`, () => {
    const text = fs.readFileSync(file, "utf8"), t = tableOf(text), A = Read.read(text, name), rand = mulberry(name.length * 7919 + 13);
    const {B: tB, planted, skipped} = plantInto(t, A, rand);
    const B = Read.read(textOf(tB), name);
    const c = Reconcile.compare(A, B), want = direct(A, B);
    // 1. every planted difference is named, and nothing else is
    const got = new Set(c.rows.map((r) => r.unit + "\u0000" + r.contest));
    assert.deepEqual([...got].sort(), [...want].sort(), "the rows listed are exactly the (poll, contest) pairs that differ");
    const expected = new Set();
    for (const x of planted) {
      if (x.kind === "exchanged" || x.kind === "digit" || x.kind === "zeroed") expected.add(x.id + "\u0000" + x.contest);
      if (x.kind === "shifted") for (const q of x.contests) expected.add(x.id + "\u0000" + q);
    }
    for (const k of expected) assert.ok(got.has(k), "planted, not named: " + k.replace("\u0000", " / "));
    for (const k of got) if (!expected.has(k)) assert.fail("named, not planted: " + k.replace("\u0000", " / "));
    const gone = planted.find((x) => x.kind === "poll missing");
    if (gone) { assert.deepEqual(c.onlyA.map((x) => x.unit), [gone.id]); assert.equal(c.onlyB.length, 0); }
    else assert.equal(c.onlyA.length, 0);
    const cut = planted.find((x) => x.kind === "contest missing");
    if (cut) assert.deepEqual(c.contestsOnlyA, [cut.contest]); else assert.equal(c.contestsOnlyA.length, 0);
    assert.equal(c.contestsOnlyB.length, 0); assert.equal(c.onlyB.length, 0); assert.equal(c.namesDiffer.length, 0);
    // 2. the class
    for (const x of planted) {
      const rows = c.rows.filter((r) => r.unit === x.id && (x.contest === undefined || r.contest === x.contest));
      if (x.kind === "exchanged") { assert.equal(rows[0].kind, "exchanged", name + " " + JSON.stringify(rows[0])); TALLY[x.kind + (x.n > 2 ? " (3+ answers)" : " (2 answers)")] = (TALLY[x.kind + (x.n > 2 ? " (3+ answers)" : " (2 answers)")] || 0) + 1; }
      else if (x.kind === "digit" || x.kind === "zeroed") { assert.equal(rows[0].kind, "one figure differs", name + " " + JSON.stringify(rows[0])); TALLY[x.kind] = (TALLY[x.kind] || 0) + 1; }
      else if (x.kind === "shifted") {
        const pr = c.polls.find((q) => q.unit === x.id);
        assert.ok(pr, "the shifted poll is listed as a poll");
        assert.equal(pr.kind, "exchanged", name + ": a whole row moved one place is the same numbers in different places: " + JSON.stringify(pr));
        assert.equal(pr.contests, x.contests.length, "every contest of the shifted poll differs");
        TALLY.shifted = (TALLY.shifted || 0) + 1;
      } else if (x.kind === "poll missing") TALLY["poll missing"] = (TALLY["poll missing"] || 0) + 1;
      else TALLY["contest missing"] = (TALLY["contest missing"] || 0) + 1;
    }
    // 3. the counts add up, and the practice of the page: the same figures that Checks.compare lists as changed
    assert.equal(Object.values(c.counts).reduce((s, n) => s + n, 0), c.compared.rows);
    const theirs = new Set(Checks.compare(A, B).changed.filter((x) => x.kind !== "filled").map((x) => [x.unit, x.contest, x.option].join("\u0000"))), ours = new Set();
    for (const r of c.rows) r.options.forEach((o, i) => { if (r.a[i] !== r.b[i]) ours.add([r.unit, r.contest, o].join("\u0000")); });
    assert.deepEqual([...ours].sort(), [...theirs].sort(), "the same figures as the page's own list of changes");
    if (skipped.length) SKIPPED.push(name + ": could not plant " + skipped.join(", "));
  });
}
test("planted: summary", () => {
  console.log("  planted slips named with the right class: " + KINDS.map((k) => k + " " + (TALLY[k] || [2, 3].map((n) => TALLY[k + (n === 3 ? " (3+ answers)" : " (2 answers)")] || 0).join("+"))).join(", "));
  if (SKIPPED.length) console.log("  not planted: " + SKIPPED.join("; "));
  assert.ok((TALLY["shifted"] || 0) >= 5 && (TALLY["digit"] || 0) >= 8 && (TALLY["zeroed"] || 0) >= 8 && (TALLY["poll missing"] || 0) >= 8 && (TALLY["contest missing"] || 0) >= 5, JSON.stringify(TALLY));
});

// ---------------------------------------------------------------- (c) what the study measured here, and the card
test("what the study found in California's 2002 and 2006 documents (real differences; nothing was planted)", { skip: REAL ? false : "no study data (set SNIFFTEST_DATA)" }, () => {
  const out = {};
  for (const e of ["2002-03-05", "2002-11-05", "2006-06-06", "2006-11-07"]) {
    const d = JSON.parse(fs.readFileSync(path.join(REAL, e + ".json"), "utf8")), m = {same: 0, differ: 0};
    for (const [k, n] of Object.entries(d.counts)) { if (k === "measure: same") m.same += n; else if (/^measure: /.test(k)) m.differ += n; }
    out[e] = m;
  }
  console.log("  measure rows (Yes, No) in the Statement and the Supplement: " + Object.entries(out).map(([e, m]) => `${e}: ${m.differ} of ${m.same + m.differ} differ`).join("; "));
  assert.deepEqual(out["2002-11-05"], {same: 376, differ: 30}); assert.deepEqual(out["2006-11-07"], {same: 751, differ: 3});
});

test("the card is in plain words and says what the check cannot do", () => {
  const c = Reconcile.CARD;
  for (const k of ["id", "title", "number", "why", "means", "needs"]) assert.ok(typeof c[k] === "string" && c[k].length > 5, k);
  assert.ok(Array.isArray(c.limits) && c.limits.length >= 2);
  assert.doesNotMatch(JSON.stringify(c), /fraud|proof|rigged|cheat|stole/i);
  assert.match(c.limits.join(" "), /cannot say which copy is right/);
});
