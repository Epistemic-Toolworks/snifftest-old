// The practice vote in awkward shapes, and slips planted in it: each must come back as the same 600 polls with the same marks, or say plainly
// what the file's own numbers show. The files are written in the layout of docs/INPUT.md; how the reader treats a file that breaks its
// rules is tested in read.test.js.
//   node --test tests/node
const test = require("node:test"), assert = require("node:assert/strict");
const {ROOT, Checks, load, practice, planted, specCsv, practiceTable} = require("./helpers.js");

const T = practiceTable(), N = T.length;
const sig = (m) => [Number(String(m.unit).replace(/^(P|\d+-)/, "")), String(m.q).replace(/\D+/g, ""), m.kind].join("/");
const sigs = (x) => x.marks.map(sig).sort();
const base = sigs(load(practice));
const marked = new Set(planted().map(([poll]) => poll));
const quiet = T.map((p, i) => i).filter((i) => !marked.has(T[i].id));     // polls with no planted mistake
/* The polls as a results file: one row for each answer at each poll. more(p, j, [yes, no], k) gives the columns that go with a poll's
   contest (always the same names, so every row has the same columns); answers(j) names the two answers of contest j. */
const file = (polls, more, answers) => Buffer.from(specCsv([].concat(...polls.map((p, k) => [].concat(...p.q.map((c, j) => (answers ? answers(j) : ["Yes", "No"]).map((answer, o) =>
  Object.assign({poll: p.id, poll_name: p.name, contest: String(j + 1), answer, votes: c[o]}, more ? more(p, j, c, k) : {}))))))), "utf8");
const read = (polls, more, answers) => load({bytes: file(polls, more, answers), name: "x.csv"});

test("the practice vote written out as a results file reads as the file it came from", () => {
  const x = read(T);
  assert.equal(x.rd.units.length, N);
  assert.deepEqual(x.rd.doubts, []);
  assert.deepEqual(sigs(x), base);
});

test("the first polls listed have not reported: their rows are there with the votes blank, and the page counts them as waiting", () => {
  const out = new Set(quiet.slice(0, 3));
  const polls = T.map((p, i) => (out.has(i) ? Object.assign({}, p, {q: p.q.map(() => [NaN, NaN])}) : p));
  const x = read(polls);
  assert.equal(x.rd.units.length, N);
  assert.equal(x.rd.notReported.length, 3);
  assert.equal(x.rd.contests.length, 6);
});

// ---------- what the report says about a file

test("ballots cast (voters) and rejected ballots: the answers are checked against them, and the page says which poll does not add up", () => {
  const castOf = (p) => Math.max(...p.q.map(([a, b]) => a + b));
  // voters, the same at every contest of a poll: one poll's figure is 5 too low
  const i = quiet[20];
  const a = read(T, (p, j, c, k) => ({voters: castOf(p) - (k === i ? 5 : 0), registered: castOf(p) + 50}));
  assert.ok(a.rd.facts.hasCast && a.rd.facts.hasElectors);
  const sa = Checks.soundness(a.rd);
  assert.deepEqual(sa.items.map((it) => it.key), ["over_cast"]);
  assert.ok(sa.items[0].list.every((x) => x.unit === T[i].id));
  // no voters at all, and one poll with fewer registered than votes
  const b = read(T, (p, j, c, k) => ({registered: k === i ? 10 : castOf(p) + 50}));
  const sb = Checks.soundness(b.rd);
  assert.equal(sb.checkedCast, false);
  assert.deepEqual(sb.items.map((it) => it.key), ["over_electors_votes"]);
  assert.equal(sb.items[0].n, 6);
  // voters and rejected for each contest: one count's answers and rejected ballots add up to 7 less than the ballots cast
  const c = read(T, (p, j, [y, n], k) => ({voters: y + n + 2 + (k === i && j === 2 ? 7 : 0), rejected: 2}));
  assert.equal(c.rd.contests.length, 6);
  assert.ok(c.rd.facts.hasCast);
  const sc = Checks.soundness(c.rd);
  assert.deepEqual(sc.items.map((it) => [it.key, it.n]), [["sum_cast", 1]]);
  assert.equal(sc.items[0].list[0].unit, T[i].id);
  assert.ok(!sc.items[0].many, "one count that does not add up is one slip, not an unread column");
  assert.deepEqual(sigs(c), base);
  // ballots that are neither an answer nor rejected, with nothing to say so: most counts do not add up, and the page says a column is the likelier cause
  const o = read(T, (p, j, [y, n]) => ({voters: y + n + 5, rejected: 2}));
  const so = Checks.soundness(o.rd).items.find((it) => it.key === "sum_cast");
  assert.ok(so && so.many, "most counts not adding up should be marked as a likely unread column");
});

test("two copies of the results: a count is one question at one poll, and Yes and No against Oui and Non are the same answers", () => {
  const full = load(practice).rd;
  const night = read(T.map((p, k) => (k < 300 ? p : Object.assign({}, p, {q: p.q.map(() => [NaN, NaN])})))).rd;
  const c1 = Checks.compare(night, read(T).rd);
  assert.equal(c1.alteredCounts, 0);
  assert.equal(c1.filledCounts, 300 * 6);
  assert.equal(c1.filled, 300 * 6 * 2);
  const i = quiet[30], swapped = T.map((p, k) => (k === i ? Object.assign({}, p, {q: p.q.map((c, j) => (j === 1 ? [c[1], c[0]] : c))}) : p));       // question 2's two numbers swapped at one poll
  const c2 = Checks.compare(read(T).rd, read(swapped).rd);
  assert.equal(c2.alteredCounts, T[i].q[1][0] === T[i].q[1][1] ? 0 : 1);
  const fr = read(T, null, () => ["Oui", "Non"]).rd;
  assert.deepEqual(fr.labels, ["Oui", "Non"]);
  const c3 = Checks.compare(read(T).rd, fr);
  assert.equal(c3.altered, 0);
  assert.equal(c3.same, N * 12);
  assert.deepEqual(c3.renamed, [{a: ["Yes", "No"], b: ["Oui", "Non"]}]);
  // answers that are not the same two: said in words, not listed as every number emptied
  const names = load({bytes: file(T, null, () => ["Smith", "Jones"]), name: "names.csv"}, {kind: "races"}).rd;
  const c4 = Checks.compare(full, names);
  assert.equal(c4.changed.length, 0);
  assert.equal(c4.namesDiffer.length + c4.contestsOnlyA.length, 6);
});

test("too early to check: the verdict carries how many polls are in, how many are needed and how many are waiting", () => {
  const x = read(T.map((p, k) => (k < 80 ? p : Object.assign({}, p, {q: p.q.map(() => [NaN, NaN])}))));
  assert.equal(x.v.level, "early");
  assert.deepEqual(x.v.why, [{key: "early", n: 80, need: 100, reported: 80, waiting: 520}]);
  assert.equal(Checks.soundness(x.rd).waiting, 520);
});

// The CSV the page saves is written by a few lines of ui.js, which is code for the browser: those lines are lifted out and run here.
const csvLines = require("fs").readFileSync(require("path").join(ROOT, "app/ui.js"), "utf8").split("\n").filter((l) => /^const (csvSafe|csvCell|toCSV) = /.test(l));
const {csvSafe, toCSV} = new Function(csvLines.join("\n") + "\nreturn {csvSafe, csvCell, toCSV};")();
/* A saved CSV read back into rows of cells, split on sep outside quotation marks (the mark at the start is dropped). */
function grid(text, sep) {
  const rows = [[""]]; let q = false;
  for (let i = text.charCodeAt(0) === 0xfeff ? 1 : 0; i < text.length; i++) {
    const ch = text[i], row = rows[rows.length - 1];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { row[row.length - 1] += '"'; i++; } else q = false; } else row[row.length - 1] += ch; }
    else if (ch === '"') q = true;
    else if (ch === sep) row.push("");
    else if (ch === "\r") continue;
    else if (ch === "\n") rows.push([""]);
    else row[row.length - 1] += ch;
  }
  return rows.filter((r) => r.length > 1 || r[0] !== "");
}

test("the CSV of marks: a poll name cannot start a formula, whichever character the spreadsheet splits on", () => {
  assert.equal(csvLines.length, 3, "csvSafe, csvCell and toCSV are each one line of ui.js");
  const name = "Hall;=cmd|' /C calc'!A0;", note = "see\t=1+1";
  for (const sep of [",", ";"]) {
    const csv = toCSV(["Poll", "Poll name", "What to check", "First"], [["=P001", name, note, -12], ["+1", "@x", "-y", 7.5]], sep);
    assert.ok(csv.startsWith("\ufeff"), "the mark that tells Excel the file is UTF-8");
    assert.ok(csv.endsWith("\r\n") && csv.split("\r\n").length === 4, "Windows line ends");
    for (const line of csv.slice(1).split("\r\n").slice(1, 3)) for (const split of [";", "\t", ","]) for (const cell of line.split(split))
      assert.ok(!/^[=+@]/.test(cell.replace(/^"/, "")), `split on ${JSON.stringify(split)}, a cell starts a formula: ${cell}`);
    const back = grid(csv, sep);
    assert.equal(back[1][1], "Hall;'=cmd|' /C calc'!A0;", "and the name reads back in one cell, whole but for the guard mark in front of the =");
    assert.equal(String(back[1][3]), "-12", "a plain negative number stays a number");
  }
  assert.equal(csvSafe("-y"), "'-y");
  assert.equal(csvSafe("-3.5"), "-3.5");
  assert.equal(csvSafe(null), "");
});
