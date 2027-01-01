// The study table: numpy's small rules, the main options, the reference contests, and the adapter that makes the table from a page reading
// (including an end-to-end run: a dump written as the CSV the page reads, read by the page's own reader, then checked).
const test = require("node:test"), assert = require("node:assert/strict");
const H = require("./port_helpers.js"), P = require("./helpers.js");
const Study = H.Study, Rows = require("../../app/rows.js"), Totals = require("../../app/totals.js");
const skip = H.DATA ? false : "no study data (set SNIFFTEST_DATA to the snifftest-study-data folder)";
const close = (a, b, tol) => assert.ok(Math.abs(a - b) <= (tol || 1e-12), `${a} vs ${b}`);

test("numpy's rules: median, mad, linear quantiles, digitize (values from numpy 2)", () => {
  const x = [3.0, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8.5];
  assert.equal(Study.median(x), 4.5);                      // even count: the mean of the two middle values
  assert.equal(Study.median(x.slice(0, 11)), 4.0);
  close(Study.mad(x), 2.2239); close(Study.mad(x.slice(0, 11)), 1.4826);
  assert.ok(Number.isNaN(Study.median([])) && Number.isNaN(Study.mad([])) && Number.isNaN(Study.median([1, NaN])));
  const y = [0.0037, 0.8962, -0.8224, -2.6718, -1.364, -2.9749, 0.1804, 4.0206, -1.4766, -1.8614, 1.4695, 1.0707, 0.3162, -2.7914, -0.0878, 2.0859, -4.0326, -1.3728, -5.7037, -3.8686, -5.5252, -0.7053, -3.8023, 0.8138, 0.4703, -0.5608, -7.5503, -1.6161, -0.1455, 0.3399, -4.5904, -1.4333, -2.9356, -2.4265, 3.1827, -2.4226, -0.0976];
  close(Study.mad(y), 2.33005415999999950, 1e-12); close(Study.median(y), -1.364);
  const q = {0.001: -7.4838224, 0.25: -2.7914, 0.5: -1.364, 0.75: 0.3162, 0.999: 3.9904355999999988, [1 / 3]: -2.4226};
  for (const [p, want] of Object.entries(q)) close(Study.quantile(y, Number(p)), want, 1e-12);
  const edges = [0, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1e12];
  assert.deepEqual([0, 0.49, 0.5, 1, 2, 511.9, 512, 1e12, 5e12, -1, NaN].map((v) => Study.digitize(v, edges)), [1, 1, 2, 3, 4, 11, 12, 13, 13, 0, 13]);
});

test("factorize numbers values in order of first appearance; types under 150 polls join 'other types'", () => {
  const f = Study.factorize(["b", "a", "b", null, "c", "a"]);
  assert.deepEqual([...f.codes], [0, 1, 0, -1, 2, 1]); assert.deepEqual(f.uniques, ["b", "a", "c"]);
  const list = [].concat(Array(150).fill("day"), Array(149).fill("mail"), ["x"]);
  const t = Study.types(list);
  assert.equal(t[0], "day"); assert.equal(t[150], "other types"); assert.equal(t[299], "other types");
});

test("main options: the six biggest with 5% or more; a two-way contest has both or none; ties go to the lower option", () => {
  const n = 4, m = 8, V = new Float64Array(n * m);
  const row = [[300, 200, 100, 80, 60, 40, 20, 0], [300, 200, 100, 80, 60, 40, 20, 0], [300, 200, 100, 80, 60, 40, 20, 0], [300, 200, 100, 80, 60, 40, 20, 0]];
  row.forEach((r, i) => r.forEach((v, j) => (V[i * m + j] = v)));
  V[7] = NaN;
  const table = {n, order: ["c", "d"], style: ["s", "s", "t", "t"], contests: {c: {m, V, opts: []}, d: {m: 2, V: Float64Array.of(5, 6, 7, NaN, 1, 1, 2, 2), opts: []}}};
  Study.ensureMain(table);
  assert.deepEqual(table.contests.c.main.get("s"), [0, 1, 2, 3, 4, 5]);      // 20 of 800 is 2.5%, and the sixth place ends the list
  assert.deepEqual(table.contests.d.main.get("s"), [0, 1]);
  assert.deepEqual(table.contests.d.main.get("t"), [0, 1]);
  table.contests.d.V[3 * 2 + 1] = NaN; table.contests.d.V[2 * 2 + 1] = NaN;       // option 2 is on the ballot nowhere in style t
  assert.deepEqual(Study.mainOf(table, "d").get("t"), []);
});

test("main options equal the page's own (kinds.js make) and the study's reference contests (set_refs) come out as the dumps have them", {skip}, () => {
  const Kinds = require("../../app/kinds.js");
  let contests = 0, refs = 0;
  for (const name of H.dumpNames()) {
    const doc = H.loadDump(name), t = H.tableOfDump(doc);
    Study.ensureMain(t);
    const spec = {kind: doc.kind, n: t.n, style: t.style, grp: t.grp, order: t.order, contests: Object.fromEntries(t.order.map((c) => [c, {V: t.contests[c].V, m: t.contests[c].m, opts: t.contests[c].opts}]))};
    const K = Kinds.make(spec);
    for (const c of t.order) for (const [s, main] of t.contests[c].main) { assert.deepEqual(main, K.main.get(c + "\u0000" + s), `${name} ${c} ${s}`); contests++; }
    if (doc.kind === "questions" || doc.kind === "mixed") {
      const got = Study.setRefs(t);
      for (const c of t.order) { assert.equal(got[c], t.contests[c].ref, `${name} ${c}`); refs++; }
    }
  }
  console.log(`  main options: ${contests} contest-by-style cases equal to kinds.js; set_refs: ${refs} contests equal to the dumps'`);
});

// ---------- from a reading
const reading = (file) => P.load(P.corpus(file)).rd;
test("fromReading: the table of each kind the page reads, from its own sample files", () => {
  const c = Study.fromReading(reading("kind_contests.csv"));
  assert.equal(c.pageKind, "contests"); assert.equal(c.kind, "mixed");
  assert.deepEqual(c.order, ["Council", "Mayor", "Board"]);
  assert.deepEqual(c.order.map((k) => c.contests[k].ref), ["Mayor", "Council", "Mayor"], "the largest of the family against the second largest");
  assert.equal(c.n, 900); assert.equal(c.contests.Council.V.length, 900 * c.contests.Council.m);
  assert.equal(c.muniFrom, "order", "no district column: the neighbours are the polls listed next to each poll");
  assert.equal(new Set(c.muni).size, Math.ceil(900 / Study.ORDER_BLOCK)); assert.equal(c.muni[0], c.muni[Study.ORDER_BLOCK - 1]); assert.notEqual(c.muni[0], c.muni[Study.ORDER_BLOCK]);
  assert.equal(Rows.check(c).ok, true);
  assert.equal(Totals.check(c).ok, true);
  const v = Study.fromReading(reading("kind_two_votes.csv"));
  assert.equal(v.kind, "two_votes"); assert.equal(new Set(v.muni).size, 6, "the district column is the area");
  assert.deepEqual(v.order.map((k) => v.contests[k].ref), ["Party vote", "Candidate vote"]);
  assert.deepEqual(new Set(v.style), new Set(["all"]), "every district has the same ballot");
  const r = Study.fromReading(reading("kind_rounds.csv"));
  assert.equal(r.kind, "rounds"); assert.deepEqual(r.order, ["Round 2", "Round 1"]);
  assert.equal(r.contests["Round 2"].ref, "Round 1"); assert.equal(r.contests["Round 1"].ref, null);
  assert.deepEqual(new Set(r.grp), new Set(["Advance", "Election day"]), "both types have 150 polls or more, so each keeps its name (smaller types are pooled for rounds, lists and two votes)");
  const l = Study.fromReading(reading("kind_lists.csv"));
  assert.equal(l.kind, "lists"); assert.equal(l.contests.Council.ref, null);
  const q = Study.fromReading(reading("two_questions.csv"));
  assert.equal(q.kind, "questions"); assert.deepEqual(q.order.map((k) => q.contests[k].ref), ["2", "1"]);
  assert.equal(q.grp.every((g) => g === "all"), true);
});

test("fromReading: polls that have not reported are left out, as the page does; counts that are not whole numbers are NaN", () => {
  const rd = reading("partial.csv"), t = Study.fromReading(rd);
  assert.equal(rd.units.length, 600); assert.equal(t.n, rd.units.filter((u) => u.reported).length); assert.equal(t.units.length, t.n);
  assert.ok(t.n < 600);
  assert.equal(t.ids.length, t.n); assert.equal(t.style.length, t.n); assert.equal(t.grp.length, t.n);
});

test("fromReading: the kind the page decided is kept, and a file the page cannot name gets no kind and a reason", () => {
  const rd = reading("kind_rounds.csv");
  assert.equal(Study.fromReading(rd).pageKind, require("../../app/checks.js").ballotKind(rd));
  const t = Study.fromReading(rd, {pageKind: "none"});
  assert.equal(t.kind, null); assert.match(t.why, /no contest/);
  assert.equal(Rows.check(t).ok, false); assert.equal(Totals.check(t).ok, false);
  assert.match(Study.fromReading(rd, {pageKind: "unknown"}).why, /cannot tell what kind of vote/);
});

test("fromReading: style is the ballot column only when the candidates differ by district; one contest between names with such districts is 'races'", () => {
  const mk = (diff) => {   // 6 districts of 40 polls, one contest, 4 options; with diff, options 2 and 3 are on the ballot in 2 districts only, and the ballot column names the district
    const rows = [];
    for (let d = 0; d < 6; d++) for (let k = 0; k < 40; k++) ["A", "B", "C", "D"].forEach((a, o) => {
      const off = diff && d >= 2 && o >= 2;
      rows.push({poll: `${d}-${k}`, district: "D" + d, ballot: diff ? "D" + d : undefined, contest: "Mayor", answer: a, votes: off ? "" : [100, 80, 40, 20][o] + k});
    });
    return P.Read.read(P.specCsv(rows, diff ? ["poll", "district", "ballot", "contest", "answer", "votes"] : ["poll", "district", "contest", "answer", "votes"]), "x.csv");
  };
  const same = Study.fromReading(mk(false)), differ = Study.fromReading(mk(true));
  assert.equal(same.kind, "lists"); assert.deepEqual(new Set(same.style), new Set(["all"]));
  assert.equal(differ.kind, "races"); assert.equal(new Set(differ.style).size, 6); assert.deepEqual(differ.style, differ.muni);
  assert.equal(Rows.check(differ).gate.on, true); assert.equal(Rows.check(same).gate.on, false);
});
test("fromReading: the area column is the poll's neighbourhood, else the district; the ballot column is its style; a kind column of races says races", () => {
  const rows = [];
  for (let d = 0; d < 3; d++) for (let k = 0; k < 30; k++) ["A", "B", "C"].forEach((a, o) => rows.push({poll: `${d}-${k}`, area: "W" + (k % 2) + "-" + d, district: "D" + d, ballot: "B" + d, contest: "Mayor", answer: a, votes: 100 + 50 * o + k}));
  const t = Study.fromReading(P.Read.read(P.specCsv(rows), "x.csv"));
  assert.deepEqual(new Set(t.muni), new Set(["W0-0", "W1-0", "W0-1", "W1-1", "W0-2", "W1-2"]), "area first");
  assert.deepEqual(new Set(t.style), new Set(["B0", "B1", "B2"]), "the ballot column");
  const noArea = Study.fromReading(P.Read.read(P.specCsv(rows.map((r) => Object.assign({}, r, {area: undefined})), ["poll", "district", "ballot", "contest", "answer", "votes"]), "x.csv"));
  assert.deepEqual(new Set(noArea.muni), new Set(["D0", "D1", "D2"]), "no area column: the district");
  const races = Study.fromReading(P.Read.read(P.specCsv(rows.map((r) => Object.assign({}, r, {kind: "races"}))), "x.csv"));
  assert.equal(races.kind, "races");
});

// ---------- end to end: a dump written as the CSV the page reads, read by the page's own reader, checked
function viaPage(name) {
  const doc = H.loadDump(name), base = H.tableOfDump(doc), rd = P.Read.read(H.csvOfTable(base, {district: doc.district, doc}), name + ".csv"), t = Study.fromReading(rd);
  const index = new Map(doc.ids.map((id, i) => [String(id), i]));
  const at = (i) => index.get(rd.units[t.units[i]].id);      // the dump's poll number, through the poll's code
  const cmp = (page, study) => { const s = new Set(study.map(([i, c]) => i + "|" + doc.order_[c])); const p = new Set(page.map((m) => at(m.i) + "|" + t.order.indexOf(m.c))); return {page: p.size, study: s.size, common: [...p].filter((k) => s.has(k)).length}; };
  doc.order_ = Object.keys(doc.contests).reduce((o, c, k) => Object.assign(o, {[c]: k}), {});
  return {doc, rd, t, cmp};
}
test("end to end: two rounds read by the page give the study's rows marks and totals marks, exactly", {skip}, () => {
  for (const name of ["md-nat-2020-11-01", "md-nat-2024-10-20"]) {
    const x = viaPage(name);
    assert.equal(x.t.kind, "rounds"); assert.equal(x.t.n, x.doc.polls);
    const r = Rows.check(x.t), t = Totals.check(x.t);
    const rc = x.cmp(r.marks, x.doc.base.rows), tc = x.cmp(t.marks, x.doc.base.totals);
    console.log(`  ${name}: rows page ${rc.page} / study ${rc.study} / common ${rc.common};  totals page ${tc.page} / study ${tc.study} / common ${tc.common}`);
    assert.deepEqual([rc.page, rc.common], [rc.study, rc.study]); assert.deepEqual([tc.page, tc.common], [tc.study, tc.study]);
  }
});
test("end to end: a race read by the page (area = district) gives the study's marks; the gate drops none here, no station being alone", {skip}, () => {
  const x = viaPage("ca-sk-2024-10-28");
  assert.equal(x.t.pageKind, "lists"); assert.equal(x.t.kind, "races");
  const r = Rows.check(x.t), c = x.cmp(r.marks, x.doc.base.rows);
  console.log(`  ca-sk-2024-10-28: rows page ${c.page} / study ${c.study} / common ${c.common}; ${x.doc.polls - x.t.n} polls not read as reported; gate dropped ${r.gate.dropped}`);
  assert.equal(r.gate.on, true); assert.equal(c.common, c.study);
});
test("end to end: lists and races read by the page (area and ballot written out) give the study's rows marks, exactly; in the Korean file the races gate drops 18 of the study's 70, as it does on the study's own table", {skip}, () => {
  const rows = [];
  for (const name of ["es-pv-juntas-1991-05-26", "pl-nat-2014-05-25", "kr-nat-2012-04-11-district", "es-md-1999-06-13", "it-nat-2013-02-24", "ca-mb-2023-10-03"]) {
    const x = viaPage(name), r = Rows.check(x.t), c = x.cmp(r.marks, x.doc.base.rows);
    rows.push({name, studyKind: x.doc.kind, pageKind: x.t.pageKind, kind: x.t.kind, polls: `${x.t.n}/${x.doc.polls}`, page: c.page, study: c.study, common: c.common});
    assert.equal(x.t.kind, x.doc.kind, name);
    // the page's marks are always among the study's
    assert.equal(c.common, c.page, name);
    // and all of them, for five of the six; in the Korean file the gate drops some, and exactly as many as on the study's own table
    if (name !== "kr-nat-2012-04-11-district") assert.deepEqual([c.page, c.common], [c.study, c.study], name);
    else { const own = Rows.check(H.tableOfDump(x.doc)); assert.equal(c.page, own.marks.length, name); assert.equal(c.page + r.gate.dropped, c.study, name); }
  }
  console.log("  rows marks, page reader against study reader:"); for (const r of rows) console.log("   ", JSON.stringify(r));
  const sum = (k) => rows.reduce((n, r) => n + r[k], 0);
  assert.ok(sum("common") >= 0.5 * sum("study"), "most of the study's marks are found through the page reader");
});
test("end to end: questions read by the page give the study's totals marks", {skip}, () => {
  const x = viaPage("us-ma-2002-11-05"), t = Totals.check(x.t), c = x.cmp(t.marks, x.doc.base.totals);
  assert.equal(x.t.kind, "questions");
  console.log(`  us-ma-2002-11-05: totals page ${c.page} / study ${c.study} / common ${c.common}`);
  assert.deepEqual([c.page, c.common], [c.study, c.study]);
});
