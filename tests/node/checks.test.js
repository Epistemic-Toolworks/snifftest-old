// The file checks, the verdict, the planted-swap test, two-file compare (still in checks.js, no longer on a screen) and the words.
const test = require("node:test"), assert = require("node:assert/strict"), fs = require("fs"), path = require("path"), crypto = require("crypto");
const {ROOT, Read, Checks, Words, KINDS, load, corpus, practice, specCsv, practiceTable} = require("./helpers.js");

test("the fingerprint is real SHA-256", () => {
  for (const f of [practice, corpus("one_question.csv")]) { const b = fs.readFileSync(f); assert.equal(Checks.sha256(b), crypto.createHash("sha256").update(b).digest("hex")); }
  for (const n of [0, 1, 55, 56, 63, 64, 65, 1000]) { const b = Buffer.alloc(n, 7); assert.equal(Checks.sha256(b), crypto.createHash("sha256").update(b).digest("hex"), n + " bytes"); }
});

test("where a file's rate of marks sits among the other votes: a vote in the list is counted as the same, not as more or fewer", () => {
  const ref = {per10k: [0, 0, 1.5, 2.4, 27.21, 103.4]};
  const p = Checks.place(1e4 * 145 / 53296, ref);
  assert.deepEqual([p.below, p.same, p.above, p.events], [4, 1, 1, 6]);
  const q = Checks.place(5, ref);
  assert.deepEqual([q.below, q.same, q.above], [4, 0, 2]);
});

test("a kind of vote that has not been tested shows no marks", () => {
  // the practice vote with names the page does not know in place of Yes and No, different in each contest: six two-name races
  const names = fs.readFileSync(practice, "utf8").split("\n").map((l) => l.replace(/^([^,]*,(\d+)),Yes,/, "$1,Smith $2,").replace(/^([^,]*,(\d+)),No,/, "$1,Jones $2,")).join("\n");
  const races = load({bytes: Buffer.from(names), name: "races.csv"});
  assert.equal(races.v.kind, "races");
  assert.equal(races.v.level, "untested");
  assert.equal(races.v.marks, false);
  assert.equal(races.R, null);
  assert.deepEqual(races.v.why.map((w) => w.key), ["kind_untested"]);
  for (const [k, v] of Object.entries(KINDS.kinds)) assert.ok(["applies", "limits", "untested", "no"].includes(v.status), k);
});

test("answers that are only called first and second: the page asks what kind of vote it is", () => {
  const rows = [].concat(...practiceTable().map((p) => [].concat(...p.q.map((c, j) => ["first", "second"].map((answer, o) => ({poll: p.id, poll_name: p.name, contest: String(j + 1), answer, votes: c[o]}))))));
  const rd = load({bytes: Buffer.from(specCsv(rows)), name: "x.csv"}).rd;
  assert.equal(Checks.ballotKind(rd), "unknown");
  const v = Checks.verdict(rd, Checks.prepare(rd), null, KINDS);
  assert.equal(v.marks, false);
  assert.deepEqual(v.why.map((w) => w.key), ["kind_unknown"]);
});

test("the limits are counted, and add up", () => {
  const x = load(practice), n = x.v.numbers;
  assert.equal(n.counts, 3600);
  assert.equal(n.seen + n.unseen, n.counts);
  assert.equal(x.v.limits.find((l) => l.key === "near_even").n, n.unseen);
  assert.ok(x.v.limits.some((l) => l.key === "no_place"));
  const t = Checks.tails(x.R);
  assert.deepEqual(t.at, [3, 4, 5, 6]);
  assert.ok(t.n[0] >= t.n[1] && t.n[1] >= t.n[2] && t.n[2] >= t.n[3]);
  assert.equal(t.n[3], 7, "the count at 6 or more is the number of marks");
});

test("the planted-swap test gives the same answer every time, and never calls itself a hit rate for marks", () => {
  const x = load(practice), a = Checks.planted(x.T, x.R), b = Checks.planted(x.T, x.R);
  assert.deepEqual(a, b);
  assert.equal(a.runs, 3);
  assert.equal(a.seen + a.unseen, a.planted);
  assert.ok(a.seenCaught >= a.seen * 0.9, `caught ${a.seenCaught} of ${a.seen} where a swap can be seen`);
  assert.equal(a.bins.reduce((s, q) => s + q.planted, 0), a.planted);
});

test("the effect on the results: only counts that look swapped, and the totals are the file's own", () => {
  const x = load(practice), e = Checks.effect(x.T, x.R);
  assert.equal(e.swapped, 5);
  assert.equal(e.flips, 0);
  const q3 = e.questions[2];
  assert.equal(q3.swapped, 5);
  assert.equal(q3.after, q3.margin + q3.net);
  let yes = 0; for (const line of fs.readFileSync(practice, "utf8").trim().split("\n").slice(1)) { const [, contest, answer, votes] = line.trim().split(","); if (contest === "3" && answer === "Yes") yes += Number(votes); }
  assert.equal(q3.first, yes);
});

test("the file checks find what was put in the file", () => {
  assert.ok(Checks.soundness(load(practice).rd).clean);
  // ballots cast (the voters column) and rejected ballots: every poll adds up, then one poll's answers add up to 7 more than it
  const T = practiceTable(), i = 40;
  const rows = [].concat(...T.map((p, k) => [].concat(...p.q.map((c, j) => ["Yes", "No"].map((answer, o) => ({poll: p.id, contest: String(j + 1), answer, votes: c[o], voters: c[0] + c[1] + 2 + (k === i && j === 2 ? 7 : 0), rejected: 2}))))));
  const cast = Checks.soundness(load({bytes: Buffer.from(specCsv(rows)), name: "cast.csv"}).rd);
  assert.ok(cast.checkedCast, "a file with ballots cast has its answers checked against it");
  assert.deepEqual(cast.items.map((it) => [it.key, it.n]), [["sum_cast", 1]]);
  assert.equal(cast.items[0].list[0].unit, T[i].id);
  assert.ok(!cast.items[0].many, "one count that does not add up is one slip, not an unread column");
});

test("comparing two copies of the results lists every count that differs", () => {
  const a = load(practice).rd, b = load(practice).rd;
  assert.equal(Checks.compare(a, b).changed.length, 0);
  b.contests[0].counts[0] += 5;
  b.contests[2].counts[7] -= 1;
  const c = Checks.compare(a, b);
  assert.equal(c.changed.length, 2);
  assert.deepEqual(c.changed.map((x) => x.diff).sort((p, q) => p - q), [-1, 5]);
  assert.equal(Math.abs(c.changed[0].diff), 5, "largest change first");
  const part = Checks.compare(load(corpus("partial.csv")).rd, a);
  assert.equal(part.altered, 0, "numbers that were blank and are now filled are not changes");
  assert.ok(part.filled > 0);
});

// ---------- the words on screen
const SRC = ["ui", "probe", "explore", "report", "print", "map2d", "map3d"].map((n) => fs.readFileSync(path.join(ROOT, "app", n + ".js"), "utf8")).join("\n");
const W = Words.W;

test("every word the screens ask for exists", () => {
  const missing = new Set();
  for (const k of ["too_big"]) if (!W["err_" + k]) missing.add("err_" + k);
  for (const m of SRC.matchAll(/\bW\.([A-Za-z_][A-Za-z0-9_]*)/g)) if (!(m[1] in W)) missing.add(m[1]);
  for (const m of SRC.matchAll(/\bt[n]?\(\s*"([a-z_0-9]+)"\s*[,)]/g)) if (!(m[1] in W)) missing.add(m[1]);
  assert.deepEqual([...missing], []);
});

test("words that are looked up by a name made at run time exist for every such name", () => {
  const need = [];
  for (const k of ["swapped", "one_digit", "between_areas", "total_off", "same_numbers", "unexplained", "row"]) need.push("k_" + k);
  for (const k of ["no_contests", "one_option"]) need.push("doubt_" + k);
  for (const k of ["early", "no_two_way", "only_many_options", "few_questions", "few_polls", "general_few", "kind_unknown", "kind_untested", "kind_no", "fractions"]) need.push("not_" + k);      // the one reason under "Not checked"
  for (const k of ["swapped", "one_digit", "same_numbers", "total_off", "total_off_g", "between_areas", "unexplained", "row", "row_un", "side"]) need.push("ml_" + k);                         // the line that goes with a mark
  for (const k of ["district", "poll", "name", "question", "looks", "first_name", "first", "second_name", "second", "exp_first", "exp_second", "sd", "line", "far", "part", "file", "print", "version"]) need.push("csv_" + k);
  for (const k of ["question", "first_name", "first", "second_name", "second", "exp_first", "exp_second"]) need.push("csvn_" + k);                                                              // the same columns where the two sides are names
  for (const k of ["summary", "pictures", "map", "polls"]) need.push("sec_" + k);
  for (const k of ["near_even", "small", "not_checked", "row_polls", "no_place", "provisional", "weak_fit", "kind_limits"]) need.push("lim_" + k);
  for (const k of ["repeats", "fractions", "negative", "words", "gaps", "sum_valid", "sum_cast", "over_cast", "over_electors", "over_electors_votes", "all_zero"]) need.push("sound_" + k);
  for (const k of ["xls", "ods", "pdf", "geopackage", "geodatabase", "shp_alone", "zip", "bad_zip", "xml", "json", "topojson", "empty", "not_spec", "one_file"]) need.push("err_" + k);
  for (const k of require("../../app/read.js").CODES) need.push("err_" + k);                                                     // every rule of docs/INPUT.md a file can break
  assert.deepEqual(need.filter((k) => !(k in W)), []);
});

test("the page never calls a mark fraud, suspicious or irregular, and keeps to its own few words", () => {
  // what is filled in at run time ({median}, {first}) is a name in the code, not a word on screen
  const all = Object.values(W).flat().join("\n").replace(/\{\w+\}/g, "").toLowerCase();
  for (const bad of ["fraud", "suspicious", "irregular", "rigged", "tamper", "anomal", "flagged", "exchanged", "put right", "corrected", "fixed", "error", "predict", "suggest", "reported", "another kind", "out of line", "median", "robust", "outlier"])
    assert.ok(!new RegExp("\\b" + bad).test(all), bad);
});

test("the removed screens left no words behind", () => {
  const gone = Object.keys(W).filter((k) => /^(list_|st_|sheet_|sheets_|close_|files_|poll_|nav_|rep_since|level_|fit_|err_review|err_layout)/.test(k) && !/^sheet_out_/.test(k));
  assert.deepEqual(gone, []);
});

test("one and many: one second, one place, one file are not given a plural", () => {
  assert.match(Words.t("busy_checking_away", {n: 1, s: "1"}), /1 second so far/);
  assert.match(Words.t("busy_checking_away", {n: 61, s: "61"}), /61 seconds so far/);
  assert.match(Words.t("rev_first_places", {n: 1, num: "1"}), /^Looked at 1 place:/);
  assert.match(Words.t("rev_first_places", {n: 12, num: "12"}), /^Looked at 12 places:/);
  assert.match(Words.t("rev_first_note", {n: 1, num: "1"}), /^The 1 count that looks swapped was/);
  assert.match(Words.t("note_old_file", {n: 1, file: "“a.csv”"}), /^“a.csv” was left out/);
  assert.match(Words.t("note_old_file", {n: 2, file: "“a.csv”, “b.json”"}), /^“a.csv”, “b.json” were left out/);
});

test("the closed part at the foot names no file of the project, no abbreviation and no rule version", () => {
  for (const k of ["rev_rule", "rev_rule_g", "rev_seen", "rev_rounds", "rev_tool"]) assert.ok(!/study\/|engine\.py|\bMAD\b|Rule version|\{rule\}/.test(W[k]), k);
  assert.ok(!/RULE\b/.test(SRC.replace(/\bRULEC\b/g, "")), "the rule's version name is not put on screen");
});

test("every file of the screens is JavaScript that parses", () => {
  // the other tests read these files as text, and the build only pastes them in: a slip of the pen would show first in a browser
  const vm = require("vm");
  for (const n of ["ui", "probe", "explore", "report", "print", "map2d", "map3d"]) assert.doesNotThrow(() => new vm.Script(fs.readFileSync(path.join(ROOT, "app", n + ".js"), "utf8"), {filename: n + ".js"}), n);
});

test("a poll's own sentences use no name that is only explained in the closed part", () => {
  // the sentences that said which of the two ways of working out what is expected marks a count went with the poll's own sentences
  // (the cards took their place); what is left of them is the closed part's own line, which must stay in plain words
  assert.ok(!/fitted mix|plain mean/i.test(W.lim_kind_both), "lim_kind_both");
  for (const k of ["tiles_part", "tiles_part_plain", "tiles_all", "tiles_fewer"]) assert.ok(k in W, k);       // chosen at run time: the tiles held to a screen
});

test("fill-in words: every {gap} in a sentence is filled by the screens that use it", () => {
  assert.equal(Words.t("head_counts", {n: 3, num: "3", of: 9}).includes("{"), false);
  assert.equal(Words.tn("poll", 1), "1 poll");
  assert.equal(Words.tn("poll", 5449), "5,449 polls");
});
