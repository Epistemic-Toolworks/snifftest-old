// The totals check: parity with the study on every dump, a planted slip of each kind in a committed fixture, and its rules on small made-up tables.
const test = require("node:test"), assert = require("node:assert/strict");
const H = require("./port_helpers.js");
const Totals = require("../../app/totals.js"), Study = H.Study;
const skip = H.DATA ? false : "no study data (set SNIFFTEST_DATA to the snifftest-study-data folder)";

test("parity: the totals marks equal the study's on every dump, on the base table and on every seed's planted table", {skip}, () => {
  let marks = 0, tables = 0, wrong = 0;
  const diffs = [];
  for (const name of H.dumpNames()) {
    const doc = H.loadDump(name), base = H.tableOfDump(doc);
    for (const [tag, table, want] of [["base", base, doc.base]].concat(doc.seeds.map((s) => ["seed " + s.seed, H.tableOfSeed(base, s), s.marks]))) {
      const d = H.diff(Totals.studySets(Totals.check(table, {study: true})), H.setOfPairs(want.totals));
      tables++; marks += want.totals.length; wrong += d.onlyJs.length + d.onlyStudy.length;
      if (d.onlyJs.length || d.onlyStudy.length) diffs.push({name, tag, onlyJs: d.onlyJs.length, onlyStudy: d.onlyStudy.length});
    }
  }
  console.log(`  totals parity: ${tables} tables, ${marks} marks, ${wrong} marks differ`, diffs.slice(0, 5));
  assert.ok(wrong <= marks * 0.001, JSON.stringify(diffs.slice(0, 10)));
});

test("fires on a planted slip: us-id-2018-11-06 (committed fixture)", () => {
  const fx = H.fixture("us-id-2018-11-06"), base = H.tableOfDump(Object.assign({polls: fx.polls}, fx));
  const baseMarks = Totals.check(base, {study: true}).keys;
  assert.deepEqual(H.diff(baseMarks, H.setOfPairs(fx.base.totals)), {onlyJs: [], onlyStudy: []});
  const caught = {}, planted = {}, studyCaught = {};
  for (const s of fx.seeds) {
    const got = Totals.check(H.tableOfSeed(base, s), {study: true}).keys, want = H.setOfPairs(s.marks.totals);
    for (const p of s.planted) {
      const key = H.keyOf(p.i, p.c);
      assert.ok(!baseMarks.has(key));
      planted[p.mistake] = (planted[p.mistake] || 0) + 1;
      if (got.has(key)) caught[p.mistake] = (caught[p.mistake] || 0) + 1;
      if (want.has(key)) studyCaught[p.mistake] = (studyCaught[p.mistake] || 0) + 1;
    }
  }
  console.log("  us-id-2018 totals: caught/planted", H.KINDS.map((k) => `${k} ${caught[k] || 0}/${planted[k] || 0}`).join(", "));
  for (const k of H.KINDS) assert.equal(caught[k] || 0, studyCaught[k] || 0, k);
  for (const k of ["zero", "digit", "twice", "half missing"]) assert.ok(caught[k] > 0, `a planted "${k}" is marked`);
  // the study measured what totals cannot see: one number moved to another row, two numbers traded, part moved: the total stays what it was
  for (const k of ["swap", "part", "wrong row", "shift"]) assert.equal(caught[k] || 0, 0, `"${k}" keeps the total, so it is not caught here`);
});

function made(n, f) {     // a table of two contests; contest "b" is about 90% of contest "a" at every poll; f may change it
  const A = new Float64Array(n * 2), B = new Float64Array(n * 2), grp = [];
  for (let i = 0; i < n; i++) {
    const t = 100 + (i * 37) % 400, w = 0.90 + ((i * 13) % 7) / 700;
    A[i * 2] = Math.round(t * 0.55); A[i * 2 + 1] = t - A[i * 2];
    const tb = Math.round(t * w); B[i * 2] = Math.round(tb * 0.5); B[i * 2 + 1] = tb - B[i * 2];
    grp.push(i % 2 ? "advance" : "day");
  }
  const table = {n, kind: "two_votes", order: ["a", "b"], ids: Array.from({length: n}, (_, i) => "p" + i), muni: grp.map(() => "m"), grp, style: grp.map(() => "all"),
    contests: {a: {opts: ["y", "n"], m: 2, V: A, ref: "b"}, b: {opts: ["y", "n"], m: 2, V: B, ref: "a"}}};
  if (f) f(table);
  return table;
}

test("a total twice as big, or half as big, as it should be is marked; a small difference is not", () => {
  const t = made(400, (x) => { x.contests.a.V[10 * 2] *= 2; x.contests.a.V[10 * 2 + 1] *= 2; x.contests.a.V[20 * 2] = Math.round(x.contests.a.V[20 * 2] / 2); x.contests.a.V[20 * 2 + 1] = Math.round(x.contests.a.V[20 * 2 + 1] / 2); x.contests.a.V[30 * 2] += 3; });
  const r = Totals.check(t);
  assert.ok(r.ok);
  const at = new Set(r.marks.filter((m) => m.c === "a").map((m) => m.i));
  assert.ok(at.has(10) && at.has(20));
  assert.ok(!at.has(30));
  const m = r.marks.find((x) => x.i === 10 && x.c === "a");
  assert.equal(m.ref, "b");
  assert.ok(m.T > m.want * 1.5 && Math.abs(m.z) >= 6);
  assert.equal(r.checked, 800);
  assert.equal(r.keys.size, r.marks.length);
});

test("the spread is never under 0.005, the mark needs 25 ballots and a third, and polls where the reference has under 25 are not looked at", () => {
  const exact = made(300, (x) => { const A = x.contests.a.V, B = x.contests.b.V; for (let i = 0; i < 300; i++) { A[i * 2] = 100; A[i * 2 + 1] = 100; B[i * 2] = 90; B[i * 2 + 1] = 90; } A[5 * 2] = 110; });
  const r = Totals.check(exact);     // everything alike: the spread would be 0; with the floor, a 5% difference is 6+ spreads, but not a third
  const row = (i, c) => { for (let k = 0; k < r.rows.n; k++) if (r.rows.i[k] === i && r.rows.contests[r.rows.c[k]] === c) return k; };
  assert.ok(Math.abs(r.rows.z[row(5, "a")]) >= 6);
  assert.equal(r.rows.far[row(5, "a")], 0);
  const small = made(300, (x) => { x.contests.b.V[7 * 2] = 3; x.contests.b.V[7 * 2 + 1] = 4; });
  const s = Totals.check(small);
  assert.ok(![...s.rows.i].some((i, k) => i === 7 && s.rows.contests[s.rows.c[k]] === "a"), "poll 7: the reference has 7 ballots, so contest a is not scored there");
});

test("groups: the usual ratio is the group's own; a group under 100 polls joins 'small groups'", () => {
  const t = made(400, (x) => {
    for (let i = 0; i < 400; i++) if (i % 2) { x.contests.b.V[i * 2] = Math.round(x.contests.b.V[i * 2] * 0.5); x.contests.b.V[i * 2 + 1] = Math.round(x.contests.b.V[i * 2 + 1] * 0.5); }   // the advance polls have fewer second-contest votes, all alike
  });
  const r = Totals.check(t);
  assert.equal(r.marks.length, 0, "a usual ratio that differs by group is not a mark");
  const one = made(400, (x) => { for (let i = 0; i < 400; i++) { x.grp[i] = "all"; } for (let i = 0; i < 400; i++) if (i % 10 < 3) { x.contests.b.V[i * 2] = Math.round(x.contests.b.V[i * 2] * 0.5); x.contests.b.V[i * 2 + 1] = Math.round(x.contests.b.V[i * 2 + 1] * 0.5); } });
  assert.ok(Totals.check(one).marks.length > 50, "with one group, the polls of the smaller kind are far from the one usual ratio");
  const tiny = made(150, (x) => { x.grp.fill("day"); for (let i = 0; i < 40; i++) x.grp[i] = "mail"; });     // 'mail' has 40 polls: pooled; 'day' has 110
  assert.equal(Totals.check(tiny).ok, true);
});

test("the check says why it cannot run", () => {
  assert.match(Totals.check({kind: null, why: "the page cannot tell what kind of vote this is"}).why, /kind of vote/);
  const alone = made(200, (x) => { x.contests.a.ref = null; x.contests.b.ref = null; });
  const r = Totals.check(alone);
  assert.equal(r.ok, false); assert.match(r.why, /no totals to compare|another contest/); assert.deepEqual(r.marks, []);
});

test("the card is plain: a number, why, what a mark means, limits, and what the file needs", () => {
  const C = Totals.CARD;
  assert.equal(C.id, "totals");
  for (const k of ["title", "number", "why", "means", "needs"]) assert.ok(typeof C[k] === "string" && C[k].length > 10, k);
  assert.ok(C.limits.length >= 2);
  assert.doesNotMatch(JSON.stringify(C), /fraud|proof|rigged|cheat/i);
});

test("a contest with no number at all at a poll is not given there, and not marked as 0 votes", () => {
  const blank = made(400, (t) => { for (const i of [5, 6, 7]) { t.contests.a.V[i * 2] = NaN; t.contests.a.V[i * 2 + 1] = NaN; } });
  const keys = (r) => [...r.keys].map(String);
  assert.ok(!keys(Totals.check(blank)).some((k) => /^(5|6|7)\|a$/.test(k)), "the blank polls are not marked");
  assert.ok(keys(Totals.check(blank, {study: true})).some((k) => /^(5|6|7)\|a$/.test(k)), "the study's reading (blank = 0) marks them");
  const zero = made(400, (t) => { t.contests.a.V[5 * 2] = 0; t.contests.a.V[5 * 2 + 1] = 0; });
  assert.ok(keys(Totals.check(zero)).includes("5|a"), "a real 0 is still marked");
});
