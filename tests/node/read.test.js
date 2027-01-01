// The reader: SNIFFTEST reads one kind of file, the CSV of docs/INPUT.md. A file that follows it comes back as its polls, contests and
// numbers, exactly; a file that breaks a rule is turned away with the rule, the columns and the first rows, and nothing is guessed.
//   node --test tests/node
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), zlib = require("zlib");
const {Read, Xlsx, load, specCsv, corpus, practice, planted} = require("./helpers.js");

const want = planted().map(([poll, q, mistake]) => [poll, q, {"swapped": "swapped", "one digit dropped": "one_digit", "same numbers as question 6": "same_numbers"}[mistake]].join("/")).sort();
const sigs = (x) => x.marks.map((m) => [m.unit, m.q, m.kind].join("/")).sort();
/* the Problem a text is turned away with: [code, info] */
const refused = (text) => { try { Read.read(text, "t.csv"); } catch (e) { assert.ok(e instanceof Read.Problem, String(e)); return [e.message, e.info]; } assert.fail("not turned away"); };
const rows = (n, f) => specCsv([].concat(...Array.from({length: n}, (_, i) => f(i))));

test("the practice file: every planted mistake is marked, each as the right kind, and nothing else", () => {
  const x = load(practice);
  assert.equal(x.rd.units.length, 600);
  assert.equal(x.rd.contests.length, 6);
  assert.deepEqual(x.rd.labels, ["Yes", "No"]);
  assert.equal(x.v.level, "limits", "a swap would show in only half of this file's counts, and the verdict says so");
  assert.equal(x.v.limits[0].key, "near_even");
  assert.deepEqual(sigs(x), want);
});

test("results that are still coming in: empty polls are counted as not reported, not as zeros", () => {
  const x = load(corpus("partial.csv"));
  assert.equal(x.rd.notReported.length, 240);
  assert.equal(x.v.provisional, 240);
  assert.ok(x.v.limits.some((l) => l.key === "provisional"));
  assert.equal(x.T.U, 360, "only polls with numbers go to the check");
});

test("a file in the layout is read exactly: polls and contests in the order they first appear, every per-poll column kept", () => {
  const text = "\ufeffPoll , contest,ANSWER,votes,poll_name,type,place,area,district,registered,voters,rejected,lat,lon\r\n" +
    '7,"Question 2, the long one",Yes,10,"Hall ""A""",Advance,School,Ward 1,North,900,30,2,53.5,-113.5\r\n' +
    '7,"Question 2, the long one",No,18,"Hall ""A""",Advance,School,Ward 1,North,900,30,2,53.5,-113.5\r\n' +
    "\r\n" +
    "3,Question 1,Yes,,Third,Election day,,Ward 2,North,,,,,\r\n" +
    "3,Question 1,No,0,Third,Election day,,Ward 2,North,,,,,\r\n" +
    '3,"Question 2, the long one",No,5,Third,Election day,,Ward 2,North,,4,,,\n';
  const rd = Read.read(new TextEncoder().encode(text), "t.csv");
  assert.deepEqual(rd.units.map((x) => x.id), ["7", "3"]);
  assert.deepEqual(rd.contests.map((C) => C.label), ["Question 2, the long one", "Question 1"]);
  const [q2, q1] = rd.contests, u7 = rd.units[0], u3 = rd.units[1];
  assert.deepEqual([u7.name, u7.type, u7.place, u7.area, u7.district, u7.electors, u7.lat, u7.lon], ['Hall "A"', "Advance", "School", "Ward 1", "North", 900, 53.5, -113.5]);
  assert.deepEqual([...q2.counts], [10, 18, NaN, 5], "a left-out row is the same as a blank");
  assert.deepEqual([...q1.counts], [NaN, NaN, NaN, 0], "a blank is not on the ballot; a 0 is on it with no votes");
  assert.deepEqual([q2.cast[0], q2.rejected[0], q2.cast[1], u7.cast], [30, 2, 4, 30]);
  assert.ok(Number.isNaN(u3.cast), "poll 3 gives ballots cast for question 2 only: question 1 does not borrow it, and the poll has no figure of its own");
  assert.ok(Number.isNaN(u3.electors));
  assert.deepEqual(rd.notReported, [], "poll 3 has a number above 0");
});

test("the kind column says the kind of vote; races are party lists in the page's words, with the ballot areas the file names", () => {
  const race = (ballot) => rows(120, (i) => ["Avery", "Brook", "Chen"].map((answer, k) => Object.assign({poll: "p" + i}, ballot ? {ballot: "Riding " + (i % 4)} : {}, {contest: "Member", answer: answer + (i % 4), votes: 50 + ((i * 7 + k * 13) % 40), kind: "races"})));
  const x = load({bytes: Buffer.from(race(true)), name: "r.csv"});
  assert.equal(x.rd.layout.declared, "races");
  assert.equal(x.rd.units[5].district, "Riding 1", "with no district column, the ballot area is the district on the cards");
  const fromReading = require("../../app/study.js").fromReading, t = fromReading(x.rd);
  assert.equal(t.kind, "races");
  assert.equal(new Set(t.style).size, 4, "the ballot areas are the file's own");
  // without a ballot column, every poll has the same names on its ballot: nothing is worked out from the candidates
  assert.equal(new Set(fromReading(load({bytes: Buffer.from(race(false)), name: "r.csv"}).rd).style).size, 1);
});

test("every rule of the layout: a file that breaks one is turned away with the rule, the columns and the first rows", () => {
  const ok = "poll,contest,answer,votes\n1,Q,Yes,5\n1,Q,No,4\n";
  assert.deepEqual(refused("poll,contest,answer,votes,registerd\n1,Q,Yes,5,9\n")[1].cols, ["registerd"], "a misspelt column is turned away, not left out");
  assert.deepEqual(refused("poll,contest,answer\n1,Q,Yes\n")[1].cols, ["votes"]);
  assert.deepEqual(refused("poll,contest,answer,votes,votes\n")[1].cols, ["votes"]);
  assert.equal(refused("poll,,answer,votes\n")[1].col, 2);
  assert.equal(refused("poll;contest;answer;votes\n1;Q;Yes;5\n")[0], "not_commas");
  assert.equal(refused("poll\tcontest\tanswer\tvotes\n")[1].sep, "tab");
  const n = refused(ok + "2,Q,Yes,1.5\n2,Q,No,2 566\n3,Q,Yes,-1\n3,Q,No,45%\n");
  assert.deepEqual([n[0], n[1].col, n[1].rows, n[1].n], ["not_number", "votes", [4, 5, 6, 7], 4], "decimals, spaces, minus signs and percentages are not counts");
  assert.deepEqual(refused(ok + "1,Q,Yes,6\n")[1].rows, [4]);
  assert.equal(refused(ok + "1,Q,Yes,6\n")[0], "repeat_row");
  const d = refused("poll,contest,answer,votes,area\n1,Q,Yes,5,Ward 1\n1,Q,No,4,Ward 2\n");
  assert.deepEqual([d[0], d[1].col, d[1].poll, d[1].rows, d[1].first], ["poll_differs", "area", "1", [3], 2]);
  assert.equal(refused("poll,contest,answer,votes,voters\n1,Q,Yes,5,9\n1,Q,No,4,10\n")[1].col, "voters");
  assert.equal(refused("poll,contest,answer,votes,valid\n1,Q,Yes,5,9\n1,Q,No,4,10\n")[1].col, "valid");
  assert.deepEqual(refused(ok + "2,Q,Yes\n")[1].rows, [4]);
  assert.equal(refused(ok + "2,Q,Yes\n")[0], "cell_count");
  assert.deepEqual(refused(ok + ",Q,Yes,1\n")[1].col, "poll");
  assert.deepEqual(refused(ok + "2,,Yes,1\n")[1].col, "contest");
  assert.deepEqual(refused("poll,contest,answer,votes,kind\n1,Q,Yes,5,questions\n1,Q,No,4,lists\n")[1].values, ["questions", "lists"]);
  assert.equal(refused("poll,contest,answer,votes,kind\n1,Q,Yes,5,referendum\n")[0], "unknown_kind");
  assert.equal(refused('poll,contest,answer,votes\n1,"Q,Yes,5\n')[0], "open_quote");
  assert.equal(refused('poll,contest,answer,votes\n1,Q "A",Yes,5\n')[0], "stray_quote");
  assert.equal(refused("")[0], "empty");
  assert.equal(refused("poll,contest,answer,votes\n")[0], "no_rows");
  assert.deepEqual(refused(new Uint8Array([...Buffer.from("poll,contest,answer,votes\n1,Q,"), 0x4e, 0xe9, 0x6e, ...Buffer.from(",5\n")]))[1], {row: 2}, "a Windows-1252 é is not UTF-8");
  assert.equal(refused(new Uint8Array([0xff, 0xfe, 0x70, 0]))[1].enc, "UTF-16");
  // a refusal names at most five rows, and says how many there are
  const many = refused(ok + Array.from({length: 9}, (_, i) => `${i + 2},Q,Yes,x\n`).join(""));
  assert.deepEqual([many[1].rows.length, many[1].n], [5, 9]);
});

test("every refusal has its sentence on the page, and every sentence fills in", () => {
  const {W, t} = require("../../app/words.js");
  const codes = ["not_spec", "one_file", "not_utf8", "not_commas", "blank_column", "repeat_column", "unknown_columns", "missing_columns", "cell_count", "blank_cell", "not_number", "poll_differs", "repeat_row", "kind_differs", "unknown_kind", "open_quote", "stray_quote", "no_rows", "empty"];
  const vars = {file: "f.csv", cols: "“a”", col: "votes", rows: "4, 5", n: "2", poll: "1", first: "2", value: "x", values: "“a”", sep: "tabs", want: "4", got: "3", enc: "UTF-16", row: "2"};
  for (const c of codes) { assert.equal(typeof W["err_" + c], "string", "err_" + c); assert.ok(!/\{\w+\}/.test(t("err_" + c, vars)), "err_" + c + " fills in"); }
});

test("a stated valid total that the answers do not add up to is a problem in the file itself", () => {
  const polls = require("./helpers.js").practiceTable(), Checks = require("../../app/checks.js");
  const csv = require("./helpers.js").practiceCsv(polls, (p) => ({valid: p.id === "P007" ? 1 : ""}));
  // the valid column is per poll and contest: give each of P007's six contests its own stated total, one of them 10 too many
  const rows = csv.trim().split("\n"), head = rows[0].split(","), vi = head.indexOf("valid"), ci = head.indexOf("contest");
  const out = [rows[0]].concat(rows.slice(1).map((line) => { const c = line.split(","); if (c[0] === "P007") { const q = polls.find((p) => p.id === "P007").q[Number(c[ci]) - 1]; c[vi] = String(q[0] + q[1] + (c[ci] === "2" ? 10 : 0)); } return c.join(","); }));
  const rd = Read.read(out.join("\n") + "\n", "v.csv");
  assert.equal(rd.contests[1].valid[6], polls[6].q[1][0] + polls[6].q[1][1] + 10);
  const s = Checks.soundness(rd), item = s.items.find((x) => x.key === "sum_valid");
  assert.ok(item, JSON.stringify(s.items.map((x) => x.key)));
  assert.equal(item.n, 1);
});

test("the unzipper agrees with a standard one", () => {
  const src = Buffer.from(fs.readFileSync(practice));
  for (const level of [0, 1, 6, 9]) assert.ok(Buffer.from(Xlsx.inflate(zlib.deflateRawSync(src, {level}), src.length)).equals(src), "level " + level);
  assert.throws(() => Xlsx.inflate(Buffer.from([0x07, 0xff, 0xff]), 10));
});

test("what kind of file is this? A map is taken; anything but a results CSV is told what the page reads", () => {
  const b = (...x) => Buffer.from(x);
  assert.equal(Xlsx.kind(b(0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1), "old.xls"), "xls");
  assert.equal(Xlsx.kind(Buffer.from("%PDF-1.7\n"), "results.pdf"), "pdf");
  assert.equal(Xlsx.kind(Buffer.from("SQLite format 3\u0000"), "areas.gpkg"), "geopackage");
  assert.equal(Xlsx.kind(b(0, 0, 0x27, 0x0a, 0, 0, 0, 0), "areas.shp"), "shp_alone");
  assert.equal(Xlsx.kind(Buffer.from('{"type":"FeatureCollection","features":[]}'), "areas.geojson"), "geojson");
  assert.equal(Xlsx.kind(Buffer.from("poll,contest,answer,votes\n"), "r.csv"), "text");
});
