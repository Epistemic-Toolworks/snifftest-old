// The four other kinds of vote (app/kinds.js): two rounds, several contests at one poll, party lists, two votes on one ballot.
// Each is run on a made-up file with swaps planted in it (tools/make_kinds.py). tests/test_kinds_port.py sets the same code
// beside the study's Python on the same files.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path");
const H = require("./helpers.js"), {Kinds, Checks, Words} = H;
const KEY = JSON.parse(fs.readFileSync(H.corpus("kind_planted.json"), "utf8"));
const FILES = {rounds: "kind_rounds.csv", two_votes: "kind_two_votes.csv", lists: "kind_lists.csv", contests: "kind_contests.csv"};
const loaded = {};
const get = (kind) => loaded[kind] || (loaded[kind] = H.load(H.corpus(FILES[kind])));
const marksOf = (x) => x.R.marked.map((r) => ({poll: x.T.units[r.u], contest: x.T.pairs[r.j].c, pair: [x.T.pairs[r.j].a, x.T.pairs[r.j].b].sort().join("|"), kind: r.kind, by: r.by}));

for (const [kind, file] of Object.entries(FILES)) {
  test(`${kind}: the file is recognised, and every planted swap is marked, most of them as looking swapped`, () => {
    const x = get(kind), marks = marksOf(x);
    assert.equal(x.v.kind, kind);
    assert.equal(x.v.marks, true);
    assert.equal(x.v.level, "limits", "never a pass or a fail: these kinds always come with their limits");
    let swapped = 0;
    for (const [poll, a, b] of KEY[file]) {
      const [contest, first] = a.split(" - "), pair = [first, b.split(" - ")[1]].sort().join("|");
      // two votes on one ballot: the check can mark the wrong one of the two, so the same pair in the other vote counts
      const hit = marks.filter((m) => m.poll === poll && m.pair === pair && (kind === "two_votes" || m.contest === contest));
      assert.ok(hit.length, `${file}: the swap planted at ${poll} (${a}, ${b}) was not marked`);
      if (hit.some((m) => m.kind === "swapped")) swapped++;
    }
    assert.ok(swapped >= KEY[file].length * 0.75, `${file}: only ${swapped} of ${KEY[file].length} planted swaps were named as looking swapped`);
    assert.ok(marks.length < x.R.counts.length * 0.02, "the list stays short enough to read");
  });
}
test("two votes on one ballot: one planted swap is marked on the other vote, which is the limit the page states", () => {
  const marks = marksOf(get("two_votes")), wrong = KEY[FILES.two_votes].filter(([poll, a, b]) => { const [contest, first] = a.split(" - "), pair = [first, b.split(" - ")[1]].sort().join("|"); return !marks.some((m) => m.poll === poll && m.pair === pair && m.contest === contest); });
  assert.deepEqual(wrong.map((w) => w[0]), ["4-0038"]);
});
test("a count is marked if either prediction marks it, and the result says which", () => {
  for (const kind of Object.keys(FILES)) {
    const x = get(kind), K = x.T.K, B = Kinds.both(K, K.V, Kinds.FAR, x.R.general.forms);
    const far = new Set();
    for (const p of Kinds.PREDS) for (const r of B[p].S) if (r.far) far.add(r.i * x.T.Q + K.unitPair[r.u]);
    assert.deepEqual(new Set(x.R.marked.map((r) => r.u * x.T.Q + r.j)), far, kind + ": the marks are the two predictions' far counts put together");
    const by = x.R.general.by;
    assert.equal(by.both + by.fitted + by.mean, x.R.marked.length);
    for (const r of x.R.marked) assert.ok(["both", "fitted", "mean"].includes(r.by));
  }
  assert.ok(get("rounds").R.general.by.both >= 8);
});
test("the result has the shape the screens read", () => {
  for (const kind of Object.keys(FILES)) {
    const {T, R} = get(kind);
    assert.equal(T.questions.length, T.Q); assert.equal(T.optionNames.length, T.Q); assert.equal(T.units.length, T.U);
    assert.equal(T.arr.length, T.U * T.Q);
    for (const r of R.counts) {
      for (const k of ["u", "j", "a", "b", "n", "share", "pred", "sd", "z", "d", "zrev"]) assert.ok(Number.isFinite(r[k]), `${kind}: ${k} is not a number`);
      assert.equal(T.o1[r.u * T.Q + r.j], r.a); assert.equal(T.o2[r.u * T.Q + r.j], r.b);
      assert.equal(R.at.get(r.u * T.Q + r.j), r.i);
      if (r.far) assert.ok(H.Sniff.KIND_ORDER.includes(r.kind)); else assert.equal(r.kind, "");
    }
    assert.equal(Object.values(R.kinds).reduce((a, b) => a + b, 0), R.marked.length);
    assert.equal(Checks.tails(R).counts, R.counts.length);
    assert.equal(new Set(T.questions).size, T.Q, "each pair has its own name, which the review file relies on");
  }
  assert.deepEqual(get("rounds").T.questions, ["Round 2"]);
  assert.ok(get("lists").T.questions.includes("Council: Red and Blue"));
});
test("the planted-swap test: swaps that should stand out come back marked, on every kind", () => {
  for (const kind of Object.keys(FILES)) {
    const {T, R} = get(kind), P = Checks.plantedOne(T, R, 1);
    assert.ok(P.seen >= 5, kind + ": too few plants where a swap can be seen");
    // two votes on one ballot: a swap in one vote is sometimes marked on the other vote instead, so fewer come back on their own count
    assert.ok(P.seenCaught >= P.seen * (kind === "two_votes" ? 0.75 : 0.9), `${kind}: ${P.seenCaught} of ${P.seen} caught`);
    assert.equal(P.bins.reduce((n, b) => n + b.planted, 0), P.planted);
  }
});
test("which kind a file is: decided from its contests, and a person can say otherwise", () => {
  assert.deepEqual(Kinds.options(get("rounds").rd), ["rounds", "contests"]);
  assert.deepEqual(Kinds.options(get("two_votes").rd), ["two_votes", "contests"]);
  assert.deepEqual(Kinds.options(get("lists").rd), ["lists"]);
  assert.deepEqual(Kinds.options(get("contests").rd), ["contests"]);
  assert.equal(H.load(H.corpus(FILES.two_votes), {kind: "contests"}).v.kind, "contests");
  // a file of questions is none of these, and is checked exactly as before
  const q = H.load(H.practice);
  assert.deepEqual(Kinds.options(q.rd), []);
  assert.equal(q.v.kind, "questions"); assert.equal(q.T.K, undefined); assert.equal(q.marks.length, 7);
  // too few polls: said in plain words, with nothing marked
  const lines = fs.readFileSync(H.corpus(FILES.lists), "utf8").trim().split("\n"), keep = new Set(), few = [lines[0]];
  for (const l of lines.slice(1)) { const id = l.split(",")[0]; if (keep.size < 60 || keep.has(id)) { keep.add(id); few.push(l); } }
  assert.equal(keep.size, 60);
  const f = H.load({bytes: Buffer.from(few.join("\n") + "\n"), name: "few.csv"});
  assert.equal(f.v.kind, "lists"); assert.equal(f.v.marks, false); assert.deepEqual(f.v.why.map((w) => w.key), ["general_few"]);
});
test("the page's table of kinds gives rates and what a mark means, never a verdict", () => {
  for (const kind of Kinds.GENERAL) {
    const k = H.KINDS.kinds[kind];
    assert.ok(k && k.status === "limits" && k.rates.length >= 1, kind);
    for (const r of k.rates) for (const f of ["file", "caught", "planted_where_a_swap_can_be_seen", "caught_over_every_count", "planted_over_every_count", "testable_in_100", "marks_per_10000"]) assert.ok(r[f] != null, `${kind}: ${f}`);
    for (const key of ["kind_" + kind, "lim_kind_" + kind]) assert.ok(Words.W[key], key);
    assert.ok(!/does not apply|does not work|fail|pass/i.test(JSON.stringify(k)), kind + ": a verdict has crept in");
  }
  for (const key of Object.keys(Words.W)) if (key.endsWith("_g")) assert.ok(Words.W[key.slice(0, -2)], key + " stands in for a key that does not exist");
  const text = Object.entries(Words.W).filter(([k]) => /_g$|^lim_kind|^s_by|^s_side|^kind_|^read_kind|^lim_general|^fit_general/.test(k)).map(([, v]) => v).join(" ");
  assert.ok(!/fraud|suspicious|irregular|anomal|flagged|exchanged|does not apply|does not work/i.test(text));
});
test("the words change with the kind of vote, and change back", () => {
  const plain = Words.W.how_rate_h;
  Words.general(true); assert.match(Words.W.how_rate_h, /How long the list is/);
  Words.general(false); assert.equal(Words.W.how_rate_h, plain);
});
test("least squares gives the smallest answer where two columns say the same thing, as numpy does", () => {
  const x = Float64Array.from({length: 40}, (_, i) => i / 40), one = new Float64Array(40).fill(1), y = x.map((v) => 2 + 3 * v);
  const b = Kinds.lstsq([one, x, x], y);            // the same column twice: the weight is shared between the two
  assert.ok(Math.abs(b[0] - 2) < 1e-9 && Math.abs(b[1] - 1.5) < 1e-9 && Math.abs(b[2] - 1.5) < 1e-9, String(Array.from(b)));
  assert.deepEqual(Array.from(Kinds.qcut([1, 2, 3, 4, 5, 6, 7, 8], 4)), [0, 0, 1, 1, 2, 2, 3, 3]);
});
// ---------- found by opening real national files in the page (kept outside the repository): the reader and the report
const mixed = () => {
  // a made-up day with three Yes/No questions, a council with a seat for each of two districts, and a party called "... – Yes"
  const rows = [];
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const council = ["1|Avery", "1|Brook", "1|Chen – Party of Yes", "2|Diaz", "2|Evans", "2|Ford – Party of Yes"];
  for (let i = 0; i < 240; i++) {
    const d = i < 120 ? 1 : 2, n = 200 + Math.floor(rnd() * 300), lean = 0.3 + 0.4 * rnd(), cut = (p) => Math.round(n * Math.min(0.95, Math.max(0.05, p + 0.04 * (rnd() - 0.5))));
    const q = [cut(lean), cut(lean + 0.05), cut(1 - lean)], c = [cut(lean * 0.6), cut((1 - lean) * 0.6), 0]; c[2] = Math.max(1, n - c[0] - c[1]);
    const b = [cut(lean * 0.5), cut((1 - lean) * 0.5), 0]; b[2] = Math.max(1, n - b[0] - b[1]);
    const poll = `${d}-${i + 1}`, add = (contest, answer, votes) => rows.push({poll, district: "District " + d, contest, answer, votes});
    q.forEach((y, k) => { add("Question " + (k + 1), "Yes", y); add("Question " + (k + 1), "No", n - y); });
    council.forEach((a, k) => add("Council", a, (d === 1) === (k < 3) ? c[k % 3] : ""));
    ["Unity", "Forward", "Open"].forEach((a, k) => add("Board", a, b[k]));
  }
  return {bytes: Buffer.from(H.specCsv(rows)), name: "mixed.csv"};
};
test("questions and named contests in one file are both read, and a party whose name ends in an answer word is still a name", () => {
  const x = H.load(mixed());
  assert.deepEqual(x.rd.contests.map((c) => c.options.length).sort(), [2, 2, 2, 3, 6]);
  const council = x.rd.contests.find((c) => c.options.length === 6);
  assert.ok(council.options.some((o) => /Party of Yes$/.test(o)), "the party called “… – Yes” is a candidate, not a Yes answer: " + council.options.join("; "));
  assert.equal(x.v.kind, "questions", "left alone, the file is still read as a vote on its questions");
  const y = H.load(mixed(), {kind: "contests"});
  assert.equal(y.v.kind, "contests"); assert.equal(y.v.marks, true);
});
test("a blank beside numbers in a contest between many names is a name that is not on that ballot, not a missing number", () => {
  const x = H.load(mixed()), snd = Checks.soundness(x.rd);
  assert.equal(snd.notOn, 240, "one council contest at each poll has its other district's names blank");
  assert.ok(!snd.items.some((i) => i.key === "gaps"), JSON.stringify(snd.items.map((i) => i.key)));
});
test("who has the most votes with the swaps put right: each contest, in the whole file and in each district", () => {
  for (const kind of Object.keys(FILES)) {
    const x = get(kind), e = Checks.effectGeneral(x.T, x.R);
    assert.equal(e.flips, 0, kind); assert.ok(e.general.places >= 1); assert.ok(e.swapped >= 1, kind + ": swaps put right");
    assert.ok(e.swapped <= x.R.marked.filter((r) => r.kind === "swapped").length);
  }
  assert.equal(Checks.effectGeneral(get("two_votes").T, get("two_votes").R).general.districts, 6);
  // a made-up result that a swap decides: the leader changes, and the report says where
  const y = H.load(mixed(), {kind: "contests"}), K = y.T.K, c = K.order.find((k) => K.contests[k].m === 3 || K.contests[k].label === "Board"), C = K.contests[c], V = K.V[c];
  const sums = Array.from({length: C.m}, (_, j) => { let t = 0; for (let i = 0; i < K.n; i++) t += V[i * C.m + j]; return t; }), order = sums.map((_, j) => j).sort((p, q) => sums[q] - sums[p]);
  const lead = order[0], other = order[1], fake = {marked: []};
  for (let i = 0; i < K.n; i++) if (V[i * C.m + lead] > V[i * C.m + other]) fake.marked.push({c, u: i, A: Math.min(lead, other), B: Math.max(lead, other), kind: "swapped"});
  const e = Checks.effectGeneral(y.T, fake);
  assert.ok(e.flips >= 1 && e.general.where.some((w) => w.contest === C.label && w.before === C.opts[lead] && w.after === C.opts[other]), JSON.stringify(e.general.where.slice(0, 3)));
});
test("the marking line can be moved: a lower line marks at least as many counts, and what can be seen moves with it", () => {
  const x = H.load(H.practice), at = (far) => Checks.run(x.T, far).marked.length;
  assert.ok(at(4) >= at(6) && at(6) >= at(9), [at(4), at(6), at(9)].join(" "));
  const v4 = Checks.verdict(x.rd, x.T, Checks.run(x.T, 4), H.KINDS, 4), v9 = Checks.verdict(x.rd, x.T, Checks.run(x.T, 9), H.KINDS, 9);
  assert.ok(v4.numbers.seen >= v9.numbers.seen, "a swap needs to move a count further to be seen past a higher line");
});

test("candidate races: the party-list check is off by default (a file that says races); choosing party lists turns it on; the neighbour check still runs", () => {
  const Others = require("../../app/others.js");
  const races = H.load(H.corpus("kind_lists.csv"), {kind: "races"}), lists = H.load(H.corpus("kind_lists.csv"));
  assert.equal(races.v.level, "untested"); assert.equal(races.v.kind, "races"); assert.equal(races.R, null); assert.equal(races.marks.length, 0);
  assert.equal(lists.v.kind, "lists"); assert.ok(lists.R, "party lists are checked");
  const rows = Others.run(races.rd).checks.find((c) => c.id === "rows");
  assert.ok(rows && rows.ran, "the neighbour check runs on candidate races");
});
