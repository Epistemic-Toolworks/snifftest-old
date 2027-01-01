// The other checks (neighbours, totals, runs, voters column), run the way the page runs them: a results file -> the page's own reader -> Others.run.
// A made-up two-round vote is read as a clean file (nothing marked), then a slip of each kind is planted and the check that should see it must mark that poll.
const test = require("node:test"), assert = require("node:assert/strict");
const L = require("./helpers.js"), {load} = L;
const Others = require("../../app/others.js"), Words = require("../../app/words.js");

function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const NAMES = ["Avery", "Brook", "Chen", "Diaz", "Evans"], SHARE = [0.34, 0.26, 0.2, 0.12, 0.08];

/* 1,200 polls in 120 districts of 10; five names in round 1, two in round 2; registered electors and ballots cast at each poll. */
function made(seed) {
  const r = rng(seed), polls = [];
  for (let i = 0; i < 1200; i++) {
    const d = Math.floor(i / 10), tilt = 0.8 + 0.4 * ((d * 7919) % 100) / 100, electors = 700 + Math.floor(r() * 600), cast = Math.round(electors * (0.55 + 0.1 * r()));
    const shares = SHARE.map((s, k) => s * (k === 0 ? tilt : 2 - tilt) * (0.9 + 0.2 * r())), sum = shares.reduce((x, y) => x + y, 0);
    const r1 = shares.map((s) => Math.round(cast * 0.97 * s / sum));
    const v2 = Math.round(cast * 0.96), a2 = Math.round(v2 * (r1[0] + r1[2]) / r1.reduce((x, y) => x + y, 0));
    polls.push({id: String(1000 + i), district: "District " + String(d).padStart(3, "0"), type: i % 5 === 0 ? "Advance" : "Election day", electors, cast, r1, r2: [a2, v2 - a2]});
  }
  return polls;
}
/* The spec layout: one row for each answer at each poll; the ballots cast at the poll are the voters of both contests. */
function csv(polls, o) {
  o = o || {};
  const rows = [];
  for (const p of polls) {
    const poll = {poll: p.id, poll_name: "Poll " + p.id, type: p.type, registered: p.electors, kind: "rounds"};
    if (!o.noDistrict) poll.district = p.district;
    NAMES.forEach((n, k) => rows.push(Object.assign({contest: "Round 1", answer: n, votes: p.r1[k], voters: p.cast}, poll)));
    ["Avery", "Brook"].forEach((n, k) => rows.push(Object.assign({contest: "Round 2", answer: n, votes: p.r2[k], voters: p.cast}, poll)));
  }
  return L.specCsv(rows, ["poll", "poll_name", "type"].concat(o.noDistrict ? [] : ["district"], ["registered", "contest", "answer", "votes", "voters", "kind"]));
}
const read = (polls, o) => load({bytes: Buffer.from(csv(polls, o)), name: "made.csv"}).rd;
const byId = (res, check) => { const c = res.checks.find((x) => x.id === check); return new Set(c.marks.map((m) => m.id)); };
const copy = (polls) => polls.map((p) => Object.assign({}, p, {r1: p.r1.slice(), r2: p.r2.slice()}));

test("a made-up two-round file is read as two rounds, and the four checks all run", () => {
  const res = Others.run(read(made(1)));
  assert.equal(res.table.kind, "rounds");
  for (const id of ["rows", "totals", "runs", "turnout"]) assert.equal(res.checks.find((c) => c.id === id).ran, true, id + " ran");
});

test("the clean file is not marked by the voters column or by the runs check", () => {
  const res = Others.run(read(made(1)));
  assert.equal(res.checks.find((c) => c.id === "turnout").marks.length, 0);
  assert.equal(res.checks.find((c) => c.id === "runs").marks.length, 0);
});

test("neighbour check: one party's column keyed as zero at a poll marks that poll", () => {
  const polls = copy(made(2)); polls[500].r1[0] = 0;
  const res = Others.run(read(polls));
  assert.ok(byId(res, "rows").has("1500"), "poll 1500 is marked");
  const m = res.checks.find((c) => c.id === "rows").marks.find((x) => x.id === "1500");
  assert.match(m.text, /Avery has 0 votes/);
});

test("totals check: a sheet counted twice in round 2 marks that poll", () => {
  const polls = copy(made(3)); polls[300].r2 = polls[300].r2.map((x) => x * 2);
  const res = Others.run(read(polls));
  assert.ok(byId(res, "totals").has("1300"));
  assert.match(res.checks.find((c) => c.id === "totals").marks.find((x) => x.id === "1300").text, /valid votes/);
});

test("voters column: more votes than people who voted marks that poll, and the words say so", () => {
  const polls = copy(made(4)); polls[700].r2 = polls[700].r2.map((x) => x * 2);
  const res = Others.run(read(polls));
  const m = res.checks.find((c) => c.id === "turnout").marks.filter((x) => x.id === "1700");
  assert.ok(m.length, "poll 1700 is marked");
  assert.ok(m.some((x) => /valid votes, but only/.test(x.text)));
});

test("voters column: more people voted than are registered marks that poll", () => {
  const polls = copy(made(5)); polls[40].cast = polls[40].electors + 90;
  const res = Others.run(read(polls));
  assert.ok(res.checks.find((c) => c.id === "turnout").marks.some((x) => x.id === "1040" && /registered/.test(x.text)));
});

test("runs check: four polls in a row in one district with one party zeroed are all marked", () => {
  const polls = copy(made(6)); for (const k of [820, 821, 822, 823]) polls[k].r1[1] = 0;
  const res = Others.run(read(polls));
  const got = byId(res, "runs");
  for (const k of [820, 821, 822, 823]) assert.ok(got.has(String(1000 + k)), "poll " + (1000 + k) + " is in the run");
  assert.match(res.checks.find((c) => c.id === "runs").marks[0].text, /polls in a row/);
});

test("every check has a card with the parts the page shows, in plain words that accuse no one", () => {
  const res = Others.run(read(made(1)));
  for (const c of res.checks) {
    for (const k of ["title", "number", "why", "means", "needs"]) assert.ok(c.card[k] && c.card[k].length > 20, c.id + " " + k);
    assert.ok(c.card.limits.length >= 2, c.id + " limits");
    assert.doesNotMatch(JSON.stringify(c.card), /fraud|proof|rigged|cheat|steal|stole/i, c.id);
  }
});

test("a file with no district column: the neighbour check sets each poll against the polls listed next to it, says so, and still finds a slip", () => {
  const polls = copy(made(2)); polls[500].r1[0] = 0;
  const rd = read(polls, {noDistrict: true}), res = Others.run(rd);
  assert.equal(res.table.muniFrom, "order");
  const c = res.checks.find((x) => x.id === "rows");
  assert.equal(c.ran, true);
  assert.match(c.note, /listed next to it/);
  assert.ok(byId(res, "rows").has("1500"), "poll 1500 is marked");
  assert.equal(res.checks.find((x) => x.id === "runs").ran, true);
});

test("the CSV of the other checks has a row for every mark and says which check made it", () => {
  const polls = copy(made(2)); polls[500].r1[0] = 0; polls[300].r2 = polls[300].r2.map((x) => x * 2);
  const res = Others.run(read(polls)), out = Others.csv(res, {file: "made.csv", print: "abc", version: "x"});
  assert.equal(out.rows.length, res.checks.reduce((n, c) => n + c.marks.length, 0));
  assert.ok(out.rows.every((r) => r.length === out.cols.length));
  assert.ok(out.rows.some((r) => r[0] === res.checks[0].card.title));
});
