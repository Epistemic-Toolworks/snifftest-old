// The voters column (app/turnout.js), a port of study/turnout.py: parity with the study's marks, each kind of mark fires on a planted slip,
// the planted-slip catch rate against the study's stored figures, and the reading -> table adapter.
// The parity and catch-rate tests need the study's dumps (study/portdump_turnout.py); they are skipped when the folder is not there
// (set SNIFFTEST_DATA to the data root, or keep it beside the repository as snifftest-study-data).
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path");
const {ROOT, Read, specCsv} = require("./helpers.js");
const Turnout = require(path.join(ROOT, "app/turnout.js"));

// ---------- the study table from a dump / the fixture
function tableOf(d, V) {
  const contests = {};
  for (const [c, x] of Object.entries(d.contests)) {
    const m = x.opts.length, a = new Float64Array(d.n * m);
    const rows = V ? V[c] : x.V;
    for (let i = 0; i < d.n; i++) for (let o = 0; o < m; o++) { const v = rows[i][o]; a[i * m + o] = v === null ? NaN : v; }
    contests[c] = {opts: x.opts, m, V: a};
  }
  const pad = (s) => (Array.isArray(s) ? s : new Array(d.n).fill(s));
  return {n: d.n, kind: d.kind, ids: null, muni: null, grp: pad(d.grp), style: pad(d.style), contests, turnout: d.turnout};
}
const key = (i, c) => i + "\u0000" + c;
const setOf = (pairs) => new Set(pairs.map(([i, c]) => key(i, c)));
const KINDS = Turnout.KINDS;

// ---------- where the study's dumps are
function dataRoot() {
  if (process.env.SNIFFTEST_DATA) return process.env.SNIFFTEST_DATA;
  for (let d = ROOT, k = 0; k < 8; k++, d = path.dirname(d)) { const p = path.join(d, "snifftest-study-data"); if (fs.existsSync(p)) return p; }
  return null;
}
const DATA = dataRoot(), DUMPS = DATA && path.join(DATA, "_derived", "port_turnout");
const dumpFiles = DUMPS && fs.existsSync(DUMPS) ? fs.readdirSync(DUMPS).filter((f) => f.endsWith(".json")).sort() : [];
const skip = dumpFiles.length ? false : "the study's turnout dumps are not here (run study/portdump_turnout.py, or set SNIFFTEST_DATA)";
const dumps = {};
const dumpOf = (f) => dumps[f] || (dumps[f] = (() => { const d = JSON.parse(fs.readFileSync(path.join(DUMPS, f), "utf8")); d.n = d.polls; return d; })());

// A seed's table = the base table with each planted {i, c} row replaced by `row` (nulls are NaN)
function seedTable(d, s) {
  const V = {};
  for (const [c, x] of Object.entries(d.contests)) V[c] = x.V.slice();
  for (const p of s.planted) V[p.c][p.i] = p.row;
  return tableOf(d, V);
}

// ---------- (a) parity
test("parity: the marks on the base table and on every planted table equal the study's, by kind", {skip}, () => {
  const rep = [];
  let marks = 0, differ = 0;
  for (const f of dumpFiles) {
    const d = dumpOf(f), cases = [["base", tableOf(d), d.base], ...d.seeds.map((s) => ["seed " + s.seed, seedTable(d, s), s.marks])];
    for (const [label, T, py] of cases) {
      const js = Turnout.check(T);
      for (const k of KINDS) {
        const a = setOf(js.marks[k]), b = setOf(py[k]);
        marks += b.size;
        const only = [...a].filter((x) => !b.has(x)).length, miss = [...b].filter((x) => !a.has(x)).length;
        differ += only + miss;
        if (only || miss) rep.push(`${d.name} ${label} ${k}: JS only ${only}, study only ${miss}`);
      }
    }
  }
  console.log(`parity: ${dumpFiles.length} files, ${marks} study marks in all, ${differ} differences`);
  assert.deepEqual(rep, []);
});

// ---------- (c) catch rate
test("catch rate: the planted-slip catch rate of the JavaScript equals the study's stored figure within binomial noise", {skip}, () => {
  const MISTAKES = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"], WHICH = ["cannot_votes", "votes_far", "new", "votes_far_race"];
  const sum = {};   // mistake -> key -> {n, x, e, v}
  for (const f of dumpFiles) {
    const d = dumpOf(f), T0 = Turnout.check(tableOf(d), {votesOnly: true}), base = {}, st = d.stored_turnout;
    for (const k of Turnout.VOTE_MARKS) base[k] = setOf(T0.marks[k]);
    const got = {};
    for (const s of d.seeds) {
      const R = Turnout.check(seedTable(d, s), {votesOnly: true}), at = {};
      for (const k of Turnout.VOTE_MARKS) { const m = setOf(R.marks[k]); at[k] = new Set([...m].filter((x) => !base[k].has(x))); }
      for (const p of s.planted) {
        const kk = key(p.i, p.c), g = got[p.mistake] || (got[p.mistake] = {n: 0, cannot_votes: 0, votes_far: 0, votes_far_race: 0, new: 0});
        g.n++; for (const k of Turnout.VOTE_MARKS) g[k] += at[k].has(kk) ? 1 : 0;
        g.new += at.cannot_votes.has(kk) || at.votes_far.has(kk) ? 1 : 0;
      }
    }
    for (const [mk, g] of Object.entries(got)) {
      const sp = st.planted[mk], t = sum[mk] || (sum[mk] = {});
      for (const w of WHICH) {
        const p = sp[w] / sp.planted, c = t[w] || (t[w] = {n: 0, x: 0, e: 0, v: 0});
        c.n += g.n; c.x += g[w]; c.e += g.n * p; c.v += g.n * p * (1 - p);
      }
    }
  }
  const pc = (a, b) => (b ? (100 * a / b).toFixed(0).padStart(3) : "  -");
  console.log("\ncatch rate, JavaScript on 5 seeds of each of " + dumpFiles.length + " files against the study's stored 20 seeds of the same files (in 100 planted)");
  console.log("mistake         planted | by cannot be      | by votes far      | either (new)      | votes far, race   |   z (either)");
  let zs = [];
  const tot = {n: 0, x: 0, e: 0, v: 0};
  for (const mk of MISTAKES) {
    const t = sum[mk]; if (!t) continue;
    const z = (c) => (c.v > 0 ? (c.x - c.e) / Math.sqrt(c.v) : 0);
    const cell = (c) => `${pc(c.x, c.n)} (study ${pc(c.e, c.n)})`.padEnd(17);
    console.log(`${mk.padEnd(14)} ${String(t.new.n).padStart(7)} | ${cell(t.cannot_votes)} | ${cell(t.votes_far)} | ${cell(t.new)} | ${cell(t.votes_far_race)} | ${z(t.new).toFixed(2).padStart(6)}`);
    for (const w of WHICH) zs.push([mk + " / " + w, z(t[w])]);
    tot.n += t.new.n; tot.x += t.new.x; tot.e += t.new.e; tot.v += t.new.v;
  }
  const zt = (tot.x - tot.e) / Math.sqrt(tot.v);
  console.log(`all kinds together: ${pc(tot.x, tot.n)} in 100 (study ${pc(tot.e, tot.n)}); z = ${zt.toFixed(2)}`);
  // How it is judged: the study's rate p over its 20 seeds is the expected rate; with n planted in the 5 seeds the count is binomial(n, p),
  // so z = (caught - n p) / sqrt(n p (1 - p)), summed over the files of a mistake. The 5 seeds are part of the 20, so z is if anything too wide.
  // Each (mistake, mark) is allowed |z| <= 4; the whole is allowed |z| <= 3.
  for (const [what, z] of zs) assert.ok(Math.abs(z) <= 4, `${what}: z = ${z.toFixed(2)}`);
  assert.ok(Math.abs(zt) <= 3, "all together z = " + zt.toFixed(2));
});

test("catch rate: the kinds the check does not catch are not caught (the total does not change)", {skip}, () => {
  let n = 0, caught = 0;
  for (const f of dumpFiles) {
    const d = dumpOf(f), base = setOf(Turnout.check(tableOf(d), {votesOnly: true}).marks.votes_far.concat(Turnout.check(tableOf(d), {votesOnly: true}).marks.cannot_votes));
    for (const s of d.seeds) {
      const R = Turnout.check(seedTable(d, s), {votesOnly: true}), m = setOf(R.marks.votes_far.concat(R.marks.cannot_votes));
      for (const p of s.planted) if (["swap", "wrong row", "shift", "part"].includes(p.mistake)) { n++; if (m.has(key(p.i, p.c)) && !base.has(key(p.i, p.c))) caught++; }
    }
  }
  console.log(`swap, wrong row, shift, part: ${caught} of ${n} planted caught by the voters column`);
  assert.equal(caught, 0);
});

// ---------- (b) each mark fires on a planted slip
const FIX = JSON.parse(fs.readFileSync(path.join(ROOT, "tests", "corpus", "port", "turnout_md19.json"), "utf8"));
const fixTable = () => tableOf(FIX);
const cloneV = (T) => { const o = Object.assign({}, T, {contests: {}, turnout: JSON.parse(JSON.stringify(T.turnout))}); for (const [c, x] of Object.entries(T.contests)) o.contests[c] = Object.assign({}, x, {V: x.V.slice()}); return o; };

/* Stations where a slip can be told: not marked at all in the table as it stands, a good number of voters, votes well above half the voters,
   a larger option that is more than 55 in 100 of the votes. The first 20, in file order. */
function chosen(T0, base) {
  const out = [], tv = T0.turnout.Q1.voters;
  const marked = new Set(KINDS.flatMap((k) => base.marks[k].map(([i]) => i)));
  for (let i = 0; i < T0.n && out.length < 20; i++) {
    const a = T0.contests.Q1.V[i * 2], b = T0.contests.Q1.V[i * 2 + 1], v = a + b;
    if (!marked.has(i) && tv[i] >= 300 && v >= 0.65 * tv[i] && Math.max(a, b) >= 0.55 * v && Math.max(a, b) >= 100) out.push(i);
  }
  return out;
}
const slip = {
  "twice": (V, i) => { V[i * 2] *= 2; V[i * 2 + 1] *= 2; },
  "digit": (V, i) => { const o = V[i * 2] >= V[i * 2 + 1] ? 0 : 1; V[i * 2 + o] = V[i * 2 + o] * 10 + 1; },        // a digit added to the larger count
  "half missing": (V, i) => { V[i * 2] = Math.floor(V[i * 2] / 2); V[i * 2 + 1] = Math.floor(V[i * 2 + 1] / 2); },
  "zero": (V, i) => { const o = V[i * 2] >= V[i * 2 + 1] ? 0 : 1; V[i * 2 + o] = 0; }                              // a zero where the larger count belongs
};

test("fixture: the table as it stands has no mark at the stations the slips are planted in", () => {
  const T0 = fixTable(), base = Turnout.check(T0), pick = chosen(T0, base);
  assert.equal(pick.length, 20);
  for (const k of KINDS) for (const [i] of base.marks[k]) assert.ok(!pick.includes(i));
  assert.equal(base.gate.leftOut, false);
  assert.deepEqual(base.against, {Q1: "voters", Q2: "voters"});
  assert.equal(base.marks.cannot_votes.length, 0);
});

for (const [mk, need, kinds] of [["twice", 20, ["cannot_votes", "votes_far"]], ["digit", 20, ["cannot_votes", "votes_far"]], ["half missing", 19, ["votes_far", "votes_far_race"]], ["zero", 19, ["votes_far"]]]) {
  test(`fixture: a planted "${mk}" is marked at its station (${kinds.join(" or ")})`, () => {
    const T0 = fixTable(), pick = chosen(T0, Turnout.check(T0)), T = cloneV(T0);
    for (const i of pick) slip[mk](T.contests.Q1.V, i);
    const R = Turnout.check(T), hit = pick.filter((i) => kinds.some((k) => R.marks[k].some(([j, c]) => j === i && c === "Q1")));
    console.log(`  ${mk}: ${hit.length} of ${pick.length} marked`);
    assert.ok(hit.length >= need, `${hit.length} of ${pick.length}`);
    if (mk === "twice" || mk === "digit") for (const i of pick) assert.ok(R.marks.cannot_votes.some(([j, c]) => j === i && c === "Q1"), "more votes than voters at station " + i);
    if (mk === "half missing") for (const i of pick) assert.ok(!R.marks.cannot_votes.some(([j]) => j === i));
  });
}

test('fixture: "voters far" and "cannot be" on the columns themselves', () => {
  const T0 = fixTable(), pick = chosen(T0, Turnout.check(T0)), T = cloneV(T0), tv = T.turnout.Q1.voters, tr = T.turnout.Q1.registered;
  const half = pick.slice(0, 10), over = pick.slice(10);
  for (const i of half) tv[i] = 0;                              // nobody voted, where hundreds are registered: far from the usual turnout
  for (const i of over) tv[i] = tr[i] + 7;                      // more voters than registered
  const R = Turnout.check(T);
  for (const i of half) assert.ok(R.marks.voters_far.some(([j, c]) => j === i && c === "Q1"), "voters far at " + i);
  for (const i of over) assert.ok(R.marks.cannot_voters.some(([j, c]) => j === i && c === "Q1"), "cannot be (voters) at " + i);
  for (const i of half) assert.ok(R.marks.cannot_votes.some(([j, c]) => j === i && c === "Q1"), "more votes than voters at " + i);
});

test("fixture: what the check does not see. Exchanged counts, a count moved to another line, part of one pile moved: the total is the same, so the marks are the same", () => {
  const T0 = fixTable(), base = Turnout.check(T0), pick = chosen(T0, base), T = cloneV(T0), V = T.contests.Q1.V;
  for (const i of pick) { const t = V[i * 2]; V[i * 2] = V[i * 2 + 1]; V[i * 2 + 1] = t; }                                      // swap
  for (const i of pick.slice(0, 10)) { const mv = Math.floor(V[i * 2] / 5); V[i * 2] -= mv; V[i * 2 + 1] += mv; }                 // part of one pile for the other side
  const R = Turnout.check(T);
  for (const k of KINDS) assert.deepEqual(setOf(R.marks[k]), setOf(base.marks[k]), k);
});

test("the gate: a file where more than 1 station in 20 has more votes than voters is left out and listed", () => {
  const T0 = fixTable(), T = cloneV(T0), V = T.contests.Q1.V, tv = T.turnout.Q1.voters;
  const base = Turnout.check(T0);
  assert.ok(base.gate.share < Turnout.GATE);
  for (let i = 0; i < T.n; i += 10) tv[i] = Math.floor(V[i * 2] / 3);      // one station in 10: voters well under the votes
  const R = Turnout.check(T);
  assert.ok(R.gate.share > Turnout.GATE && R.gate.leftOut, "share " + R.gate.share);
  assert.ok(R.gate.over > 0.05 * R.gate.read);
});

test("a figure given for one side only; no figure at all", () => {
  const T = cloneV(fixTable());
  T.turnout = {registered: T.turnout.Q1.registered, voters: null};                          // registered only: votes are set against the registered
  const R = Turnout.check(T);
  assert.deepEqual(R.against, {Q1: "registered", Q2: "registered"});
  assert.equal(Turnout.check(Object.assign({}, T, {turnout: {voters: null, registered: null}})), null);
  assert.equal(Turnout.check(Object.assign({}, T, {turnout: null})), null);
});

test("numpy's rules: even median, the spread, groups under 100 polls pooled, a spread never under 0.005", () => {
  assert.equal(Turnout.median([3, 1, 2, 10]), 2.5);
  assert.ok(Math.abs(Turnout.mad([1, 2, 3, 4, 100]) - 1.4826 * 1) < 1e-12);
  // one big type (120 polls) and one small (30): the small type is read with the pooled bucket, the big on its own
  const n = 150, T = new Float64Array(n), ref = new Float64Array(n), grp = [];
  for (let i = 0; i < n; i++) { ref[i] = 100 + i; T[i] = Math.round(0.9 * ref[i]); grp.push(i < 120 ? "ordinary" : "mail"); }
  T[3] = 40;                                                                                  // one station far below the usual
  const g = {c: Int32Array.from(grp.map((x) => (x === "ordinary" ? 0 : 1))), names: ["ordinary", "mail"]};
  const a = Turnout.against(T, ref, g, null);
  const far = [...a.i].filter((_, j) => a.far[j]);
  assert.deepEqual(far, [3]);
});

// ---------- the adapter: a page reading -> the table's turnout field
const readingOf = (csv) => Read.read(csv, "x.csv");
/* n polls of two questions ("1" and "2", Yes and No), through the results file of docs/INPUT.md. f(i, rnd) gives {el, cast, q: [[yes, no], [yes, no]]};
   o.registered / o.voters: which of the two columns are written (voters: "all" on every row, or "1" on the rows of question 1 only); edit(i, row) changes a row. */
function specOf(n, f, o) {
  let s = 12345; const rnd = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
  o = Object.assign({registered: true, voters: "all", questions: 2}, o);
  const rows = [];
  for (let i = 1; i <= n; i++) {
    const g = f(i, rnd);
    g.q.slice(0, o.questions).forEach((c, j) => ["Yes", "No"].forEach((answer, k) => {
      const r = {poll: `P${i}`, poll_name: `Poll ${i}`, contest: String(j + 1), answer, votes: c[k]};
      if (o.registered) r.registered = g.el;
      if (o.voters === "all" || (o.voters === "1" && j === 0)) r.voters = g.cast;
      rows.push(r);
    }));
  }
  const cols = ["poll", "poll_name"].concat(o.registered ? ["registered"] : [], o.voters ? ["voters"] : [], ["contest", "answer", "votes"]);
  return specCsv(rows, cols);
}
const tableOfReading = (rd) => ({n: rd.units.length, kind: "questions", grp: rd.units.map(() => "all"), style: rd.units.map(() => "all"),
  contests: Object.fromEntries(rd.contests.map((C) => [C.label, {opts: C.options, m: C.options.length, V: C.counts}])), turnout: Turnout.fromReading(rd)});
const generate = (i, rnd) => { const el = Math.round(200 + rnd() * 600), cast = Math.round(el * (0.5 + 0.2 * rnd())), v = Math.round(cast * 0.95), a = Math.round(v * (0.3 + 0.4 * rnd())), c = Math.round(v * (0.4 + 0.2 * rnd())); return {el, cast, q: [[a, v - a], [c, v - c]]}; };

test("fromReading: electors are the registered, ballots cast are the voters, and the check finds the two things that cannot be", () => {
  const made = [];
  // poll 5: more voters than registered; poll 7: more votes than voters
  const gen = (i, rnd) => {
    const g = generate(i, rnd); made.push(Object.assign({}, g, {q: g.q.map((c) => c.slice())}));
    if (i === 5) g.cast = g.el + 20;
    if (i === 7) g.q[0][0] = g.cast + 50;
    return g;
  };
  const rd = readingOf(specOf(300, gen)), t = Turnout.fromReading(rd);
  // the voters column is given for each question, so the figures come for each question
  assert.deepEqual(Object.keys(t), ["1", "2"]);
  for (const k of ["1", "2"]) { assert.equal(t[k].registered.length, 300); assert.equal(t[k].voters[0], made[0].cast); assert.equal(t[k].registered[0], made[0].el); }
  const R = Turnout.check(tableOfReading(rd));
  assert.deepEqual(R.against, {"1": "voters", "2": "voters"});
  assert.ok(R.marks.cannot_voters.some(([i]) => i === 4), "poll 5: more voters than registered");
  assert.ok(R.marks.cannot_votes.some(([i, c]) => i === 6 && c === "1"), "poll 7: more votes than voters");
  assert.equal(R.marks.cannot_votes.length, 1);
  assert.equal(R.gate.leftOut, false);
});

test("fromReading: only one of the two figures, neither, a figure for one question, a blank, a register of 0", () => {
  let t = Turnout.fromReading(readingOf(specOf(120, generate, {voters: null})));
  assert.equal(t.voters, null); assert.equal(t.registered.length, 120);
  t = Turnout.fromReading(readingOf(specOf(120, generate, {registered: false})));
  assert.deepEqual(Object.keys(t), ["1", "2"]);
  for (const k of ["1", "2"]) { assert.equal(t[k].registered, null); assert.equal(t[k].voters.length, 120); }
  assert.equal(Turnout.fromReading(readingOf(specOf(120, generate, {registered: false, voters: null}))), null);
  // one question with its own voters beside its answers: a pair for that question, and the register for the other
  t = Turnout.fromReading(readingOf(specOf(120, generate, {voters: "1"})));
  assert.deepEqual(Object.keys(t), ["1", "2"]);
  assert.equal(t["1"].voters.length, 120); assert.equal(t["2"].registered.length, 120);
  // the page asked for some units only: the rows option
  t = Turnout.fromReading(readingOf(specOf(120, generate)), {rows: [2, 0]});
  assert.equal(t["1"].voters.length, 2);
  // a unit with no figure is null, not zero
  const rd2 = readingOf(specOf(50, (i, rnd) => { const g = generate(i, rnd); if (i === 3) g.cast = ""; return g; }, {questions: 1}));
  t = Turnout.fromReading(rd2);
  assert.equal(t["1"].voters[2], null); assert.ok(t["1"].voters[3] > 0);
  // a register of 0 (a station with no list of its own: abroad, special, postal) is read as not given, so it is never marked for it
  const rd3 = readingOf(specOf(150, (i, rnd) => { const g = generate(i, rnd); if (i === 4) g.el = 0; return g; }, {questions: 1}));
  t = Turnout.fromReading(rd3);
  assert.equal(t["1"].registered[3], null); assert.ok(t["1"].registered[4] > 0);
});

// The old test asserted this for a question with its own "ballots cast" column beside its answers. In the one-file layout, fromReading gives question 2 the
// poll's figure from question 1 (the poll's `cast` is the figure every contest that gives one agrees on), so a question the file gives no voters for borrows another's.
test("fromReading: a question with no voters of its own has none (it does not borrow the figure of another question)", () => {
  const t = Turnout.fromReading(readingOf(specOf(120, generate, {voters: "1"})));
  assert.equal(t["2"].voters, null);
});

test("the card is short and has every part", () => {
  const C = Turnout.CARD;
  assert.equal(C.id, "turnout");
  for (const k of ["title", "number", "why", "means", "needs"]) assert.ok(typeof C[k] === "string" && C[k].length > 10 && C[k].length < 400, k);
  assert.ok(Array.isArray(C.limits) && C.limits.length >= 3);
  assert.ok(!/fraud|proof|rigged|cheat/i.test(JSON.stringify(C)));
});
