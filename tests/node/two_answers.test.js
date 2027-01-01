// Votes on one or two questions. With two, the question-to-question check sets each against the other and marks the whole poll.
// With one or two, the neighbour check also looks for a poll whose Yes and No look exchanged against the polls in its area.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs");
const {load, corpus, specCsv} = require("./helpers.js");
const Others = require("../../app/others.js"), Rows = require("../../app/rows.js");

function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const normal = (r) => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
/* A made-up vote: 60 towns of 10 polls, each town leaning Yes by its own amount; swap: the poll whose Yes and No change places. */
function vote(questions, swap) {
  const r = rng(7), rows = [];
  for (let m = 0; m < 60; m++) {
    const lean = 0.62 + 0.2 * r();
    for (let k = 0; k < 10; k++) {
      const id = `T${m}-P${k}`;
      for (let q = 1; q <= questions; q++) {
        const n = 400 + Math.floor(300 * r()), p = Math.min(0.97, Math.max(0.03, lean + (q - 1) * 0.03 + 0.02 * normal(r)));
        let yes = Math.round(n * p), no = n - yes;
        if (id === swap && q === 1) [yes, no] = [no, yes];
        rows.push({poll: id, area: `Town ${m}`, contest: String(q), answer: "Yes", votes: yes}, {poll: id, area: `Town ${m}`, contest: String(q), answer: "No", votes: no});
      }
    }
  }
  return specCsv(rows);
}
const rowsOf = (x) => Others.run(x.rd).checks.find((c) => c.id === "rows");

test("a file with two questions is checked: each question against the other, a mark is the whole poll", () => {
  const x = load(corpus("two_questions.csv"));
  assert.equal(x.v.level, "limits");
  assert.equal(x.v.limits[0].key, "two_questions");
  assert.ok(x.R.marked.length > 0);
  for (const r of x.R.marked) assert.equal(r.kind, "row", "a mark on a two-question file names the whole poll");
  const y = load({bytes: Buffer.from(vote(2, "T12-P4")), name: "two.csv"});
  assert.ok(y.R.marked.some((r) => y.T.units[r.u] === "T12-P4"), "the poll whose first question was swapped is marked");
});

test("a file with one question is still turned away by the question-to-question check, and says why", () => {
  const text = fs.readFileSync(corpus("two_questions.csv"), "utf8").split(/\r?\n/).filter((l, i) => i === 0 || /^[^,]*,1,/.test(l)).join("\n");
  assert.deepEqual(load({bytes: Buffer.from(text), name: "one.csv"}).v.why.map((w) => w.key), ["few_questions"]);
});

test("one question: the neighbour check marks a poll whose Yes and No look exchanged, and nothing on the same file without it", () => {
  const swapped = load({bytes: Buffer.from(vote(1, "T30-P2")), name: "one.csv"}), plain = load({bytes: Buffer.from(vote(1, null)), name: "one.csv"});
  const a = rowsOf(swapped), b = rowsOf(plain);
  assert.ok(a.ran, a.why); assert.ok(b.ran, b.why);
  assert.equal(a.note, Rows.TWO_NOTE);
  assert.deepEqual(a.card.limits, Rows.TWO_LIMITS);
  assert.deepEqual(a.marks.map((m) => m.id), ["T30-P2"]);
  assert.match(a.marks[0].text, /in each other's place/);
  assert.deepEqual(b.marks, []);
  const runs = Others.run(swapped.rd).checks.find((c) => c.id === "runs");
  assert.equal(runs.ran, false, "the runs check stays on contests with three or more options");
});

test("two questions: the neighbour check also looks for an exchange; three questions leave it to the question-to-question check", () => {
  const two = rowsOf(load({bytes: Buffer.from(vote(2, "T5-P9")), name: "two.csv"}));
  assert.deepEqual(two.marks.map((m) => [m.id, m.contest]), [["T5-P9", "1"]]);
  const three = rowsOf(load({bytes: Buffer.from(vote(3, "T5-P9")), name: "three.csv"}));
  assert.equal(three.ran, false);
  assert.match(three.why, /three or more options/);
});
