// The run check (app/runs.js) on the study's planted runs: JS catch rates against the study's stored figures.
//   node tests/node/runs_rates.js [notes-file.md]     prints the tables (markdown) and writes them to the file if one is given
// Data: study/portdump_runs.py wrote, for each of 15 files, the runs the study finds on the file as published and on each planted table (seed 1, two draws,
// runs of 3, 5 and 10 polls, put in as zeros or as a short column pasted in). The table is the study's port dump (or $DATA/_derived/port_runs/_tables/).
// JS replays each planted table from the dump, runs Runs.check and Rows.check, and scores a planted run exactly as study/runs.py `one` does.
// Study, same files: the study's own tally of those same plantings (the dump's stored_cells = $DATA/_derived/runs/<class>/<name>.json).
// Study, all files: that tally pooled over the 688 files that had planted runs (files in $DATA/_derived/runs/<class>/).
const fs = require("fs"), path = require("path");
const H = require("./port_helpers.js");
const Runs = require("../../app/runs.js"), Rows = require("../../app/rows.js"), Study = H.Study;

const BANDS = [[0, 10, "under 10"], [10, 25, "10 to 25"], [25, 50, "25 to 50"], [50, 100, "50 to 100"], [100, 9e18, "100 and more"]];
const bandOf = (e) => BANDS.find(([lo, hi]) => lo <= e && e < hi)[2];
const dir = () => path.join(H.DATA, "_derived", "port_runs");
const dumpNames = () => (H.DATA && fs.existsSync(dir()) ? fs.readdirSync(dir()).filter((f) => f.endsWith(".json")).map((f) => f.replace(".json", "")).sort() : []);
const loadRuns = (name) => JSON.parse(fs.readFileSync(path.join(dir(), name + ".json"), "utf8"));
/* The table of a port_runs dump: the study's port dump of the same name (the table is not written twice), or the one made for it in _tables/. */
function tableOf(name) {
  const own = path.join(dir(), "_tables", name + ".port.json");
  const doc = fs.existsSync(own) ? JSON.parse(fs.readFileSync(own, "utf8").replace(/(?<=[\[,:])-?(NaN|Infinity)(?=[,\]}])/g, "null")) : H.loadDump(name);
  const t = H.tableOfDump(doc); Study.ensureMain(t);
  return t;
}
/* The base table with the sites of a case put in: one column of one contest at the run's polls. */
function plant(base, sites) {
  const contests = {}, copied = new Set();
  for (const c of base.order) contests[c] = Object.assign({}, base.contests[c]);
  for (const s of sites) {
    if (!copied.has(s.c)) { contests[s.c].V = base.contests[s.c].V.slice(); copied.add(s.c); }
    const m = contests[s.c].m;
    s.polls.forEach((i, q) => { contests[s.c].V[i * m + s.j] = s.new[q]; });
  }
  return Object.assign({}, base, {contests});
}
const key3 = (i, c, j) => i + "|" + c + "|" + j;
/* study/runs.py rows_sets: the rows check's low rows (poll, contest, option) and its exchanged marks (poll, contest); strict = the stricter rule's. */
function rowSets(res, strict) {
  const R = res.R, low = new Set(), ex = (strict ? res.sets.stricter : res.sets.looser).exchanged;
  const max = strict ? Rows.LOW_STRICT : Rows.LOW_LOOSE;
  for (let r = 0; r < R.n; r++) if (R.z[r] <= -Rows.FAR && R.e[r] - R.v[r] >= Rows.MIN_DIFF && R.v[r] <= max * R.e[r]) low.add(key3(R.i[r], R.contests[R.c[r]], R.j[r]));
  return {low, ex};
}
const CHECKS = ["run", "run_strict", "rows", "rows_strict"];

function ratesOfFile(name) {
  const dd = loadRuns(name), base = tableOfDump(name), rb = Rows.check(base, {gate: false}), b = Runs.check(base, {rows: rb});
  const rs0 = rowSets(rb, false), rs0s = rowSets(rb, true), cells = {};
  const cell = (k) => cells[k] || (cells[k] = {});
  const add = (c, k, v) => { c[k] = (c[k] || 0) + v; };
  const diffs = [];
  for (const cs of dd.cases) {
    const t = plant(base, cs.sites), r1 = Rows.check(t, {gate: false}), res = Runs.check(t, {rows: r1}), rs1 = rowSets(r1, false), rs1s = rowSets(r1, true);
    const marks = {run: new Set([...res.sets.run].filter((k) => !b.sets.run.has(k))), run_strict: new Set([...res.sets.run_strict].filter((k) => !b.sets.run_strict.has(k)))};
    for (const s of cs.sites) {
      const e0 = s.e0, lowc = s.new.map((v, q) => v <= Runs.LOW * e0[q]), polls = s.polls, L = cs.length;
      const med = Study.median(Float64Array.from(e0)), c = cell(`${L}|${cs.how}|${bandOf(med)}|${lowc.every(Boolean) ? 1 : 0}`);
      const hit = {};
      for (const k of ["run", "run_strict"]) hit[k] = polls.filter((i) => marks[k].has(key3(i, s.c, s.j))).length;
      hit.rows = polls.filter((i) => (rs1.low.has(key3(i, s.c, s.j)) && !rs0.low.has(key3(i, s.c, s.j))) || (rs1.ex.has(i + "|" + s.c) && !rs0.ex.has(i + "|" + s.c))).length;
      hit.rows_strict = polls.filter((i) => (rs1s.low.has(key3(i, s.c, s.j)) && !rs0s.low.has(key3(i, s.c, s.j))) || (rs1s.ex.has(i + "|" + s.c) && !rs0s.ex.has(i + "|" + s.c))).length;
      for (const k of CHECKS) if (hit[k] !== s.study_hits[k]) diffs.push({name, L, how: cs.how, c: s.c, j: s.j, k, js: hit[k], study: s.study_hits[k]});
      add(c, "runs", 1); add(c, "polls", L); add(c, "polls_low_by_construction", lowc.filter(Boolean).length);
      for (const k of CHECKS) { add(c, k + "_any", +(hit[k] > 0)); add(c, k + "_half", +(2 * hit[k] >= L)); add(c, k + "_polls", hit[k]); }
      add(c, "either_any", +(hit.run > 0 || hit.rows > 0));
      if (base.contests[s.c].ref) {          // the study's has_ref: the contest has a second contest on the ballot
        add(c, "with_a_second_contest", 1);
        if (hit.run > 0) {
          const labs = res.runs.filter((r) => r.c === s.c && r.j === s.j && r.polls.some((i) => polls.includes(i))).map((r) => r.totalShort);
          add(c, "caught_with_a_second_contest", 1); add(c, "caught_total_short_too", +labs.some((x) => x === true));
        }
      }
    }
  }
  return {name, kind: dd.kind, polls: dd.polls, cells, stored: dd.stored_cells, diffs, base: {runs: b.runs.length, polls: b.pollsMarked, pollsRead: b.pollsRead, studyPollsRead: dd.polls_read, strictPolls: new Set([...b.sets.run_strict].map((k) => +k.split("|")[0])).size}};
}
const tableOfDump = tableOf;
const allRates = () => dumpNames().map(ratesOfFile);

/* The study's stored tally pooled over every file of every class. -> {files, cells} */
function storedAll() {
  const base = path.join(H.DATA, "_derived", "runs"), cells = {}, cost = [];
  let files = 0;
  for (const cls of fs.readdirSync(base)) {
    const d = path.join(base, cls);
    if (!fs.statSync(d).isDirectory()) continue;
    for (const f of fs.readdirSync(d)) {
      if (!f.endsWith(".json")) continue;
      const r = JSON.parse(fs.readFileSync(path.join(d, f), "utf8"));
      if (!r.read) continue;
      cost.push({name: r.name, kind: r.kind, polls: r.polls, pollsRead: r.polls_read, ordinary: r.published.ordinary, stricter: r.published.stricter, rows: r.published.rows_check_polls});
      if (!r.planted || !Object.keys(r.planted).length) continue;
      files++;
      for (const [k, cell] of Object.entries(r.planted)) { const c = cells[k] || (cells[k] = {}); for (const [kk, v] of Object.entries(cell)) c[kk] = (c[kk] || 0) + v; }
    }
  }
  return {files, cells, cost};
}
const sumCells = (cells, pick) => {
  const t = {};
  for (const [k, c] of Object.entries(cells)) { const [L, how, band, lowc] = k.split("|"); if (pick(+L, how, band, +lowc)) for (const [kk, v] of Object.entries(c)) t[kk] = (t[kk] || 0) + v; }
  return t;
};
const pct = (a, b) => (b ? (100 * a / b).toFixed(0) + "%" : "-");

function tables(all, sall) {
  const L = [], LENGTHS = [3, 5, 10], HOWS = ["zero", "pasted"], worst = [];
  const pooledJs = {}, pooledSame = {};
  for (const f of all) for (const [k, c] of Object.entries(f.cells)) for (const [kk, v] of Object.entries(c)) pooledJs[k] = Object.assign(pooledJs[k] || {}, {[kk]: ((pooledJs[k] || {})[kk] || 0) + v});
  for (const f of all) for (const [k, c] of Object.entries(f.stored)) for (const [kk, v] of Object.entries(c)) pooledSame[k] = Object.assign(pooledSame[k] || {}, {[kk]: ((pooledSame[k] || {})[kk] || 0) + v});
  L.push(`## Planted runs: share with at least one planted poll newly marked, by run length and way (JS | study on the same ${all.length} files | study on all ${sall.files} files with planted runs)`, "",
    "| polls in a row | put in | runs planted (JS files) | run check: JS | same files | all files | z (JS vs all files) | rows check as it is: JS | same files | all files | either: JS | all files | stricter run: JS | all files | planted polls marked: JS | all files |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|");
  const row = (label1, label2, pick) => {
    const j = sumCells(pooledJs, pick), s = sumCells(pooledSame, pick), a = sumCells(sall.cells, pick);
    if (!j.runs) return;
    const z = H.zDiff(j.run_any, j.runs, a.run_any, a.runs); worst.push(Math.abs(z));
    L.push(`| ${label1} | ${label2} | ${j.runs} | ${pct(j.run_any, j.runs)} | ${pct(s.run_any, s.runs)} | ${pct(a.run_any, a.runs)} | ${z.toFixed(2)} | ${pct(j.rows_any, j.runs)} | ${pct(s.rows_any, s.runs)} | ${pct(a.rows_any, a.runs)} | ${pct(j.either_any, j.runs)} | ${pct(a.either_any, a.runs)} | ${pct(j.run_strict_any, j.runs)} | ${pct(a.run_strict_any, a.runs)} | ${pct(j.run_polls, j.polls)} | ${pct(a.run_polls, a.polls)} |`);
  };
  for (const len of LENGTHS) for (const how of HOWS) row(len, how, (l, h) => l === len && h === how);
  for (const how of HOWS) row("all", how, (l, h) => h === how);
  row("all", "both", () => true);
  L.push("", "### By the middle usual count of the run (zeros put in, all lengths)", "", "| middle expected count | runs planted | run check: JS | all files | z | rows check: JS | all files |", "|---|---|---|---|---|---|---|");
  for (const [, , b] of BANDS) {
    const pick = (l, h, band) => h === "zero" && band === b, j = sumCells(pooledJs, pick), a = sumCells(sall.cells, pick);
    if (j.runs) { const z = H.zDiff(j.run_any, j.runs, a.run_any, a.runs); L.push(`| ${b} | ${j.runs} | ${pct(j.run_any, j.runs)} | ${pct(a.run_any, a.runs)} | ${z.toFixed(2)} | ${pct(j.rows_any, j.runs)} | ${pct(a.rows_any, a.runs)} |`); }
  }
  L.push("", "### Per file (run check, any planted poll newly marked: JS | study, same plantings)", "", "| file | runs planted | JS | study | runs as published (JS | study) | polls in runs per 10,000 polls read (JS) |", "|---|---|---|---|---|---|");
  for (const f of all) {
    const j = sumCells(f.cells, () => true), s = sumCells(f.stored, () => true);
    L.push(`| ${f.name} | ${j.runs} | ${pct(j.run_any, j.runs)} | ${pct(s.run_any, s.runs)} | ${f.base.runs} | ${f.base.pollsRead ? (1e4 * f.base.polls / f.base.pollsRead).toFixed(1) : "-"} |`);
  }
  return {text: L.join("\n") + "\n", maxZ: Math.max(...worst), pooledJs, pooledSame};
}

/* The cost: polls in runs per 10,000 polls the neighbour check reads, in the files as published, from the study's stored figures. */
function costText(sall) {
  const C = sall.cost, n = C.reduce((t, x) => t + x.pollsRead, 0), L = [];
  const rate = (x, tag) => 1e4 * x[tag].polls / x.pollsRead, q = (a, p) => { const s = a.slice().sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * (s.length - 1)))]; };
  L.push(`## Cost: polls marked as published, per 10,000 polls the neighbour check reads (study's stored figures, ${C.length} files, ${n.toLocaleString("en")} polls read)`, "",
    "| setting | runs | polls in runs | per 10,000 | middle file | three in four at or below | files above 100 | highest (polls read) | polls the rows check does not mark |", "|---|---|---|---|---|---|---|---|---|");
  for (const [tag, label] of [["ordinary", "ordinary (a fifth of usual)"], ["stricter", "stricter (a tenth)"]]) {
    const rates = C.map((x) => rate(x, tag)), top = C.reduce((b, x) => (rate(x, tag) > rate(b, tag) ? x : b), C[0]);
    const runs = C.reduce((t, x) => t + x[tag].runs, 0), polls = C.reduce((t, x) => t + x[tag].polls, 0), nm = C.reduce((t, x) => t + x[tag].polls_not_marked_by_the_rows_check, 0);
    L.push(`| ${label} | ${runs.toLocaleString("en")} | ${polls.toLocaleString("en")} | ${(1e4 * polls / n).toFixed(1)} | ${q(rates, 0.5).toFixed(1)} | ${q(rates, 0.75).toFixed(1)} | ${rates.filter((x) => x > 100).length} | ${rate(top, tag).toFixed(0)} (${top.pollsRead.toLocaleString("en")}) | ${nm.toLocaleString("en")} |`);
  }
  const rc = C.reduce((t, x) => t + x.rows, 0);
  L.push("", `The neighbour check as it is marks ${rc.toLocaleString("en")} polls = ${(1e4 * rc / n).toFixed(1)} per 10,000 in the same files.`, "", "| kind of file | files | polls read | ordinary, per 10,000 | stricter, per 10,000 |", "|---|---|---|---|---|");
  const kinds = {};
  for (const x of C) { const k = kinds[x.kind] || (kinds[x.kind] = {f: 0, n: 0, o: 0, s: 0}); k.f++; k.n += x.pollsRead; k.o += x.ordinary.polls; k.s += x.stricter.polls; }
  for (const [k, v] of Object.entries(kinds).sort((a, b) => b[1].n - a[1].n)) L.push(`| ${k} | ${v.f} | ${v.n.toLocaleString("en")} | ${(1e4 * v.o / v.n).toFixed(1)} | ${(1e4 * v.s / v.n).toFixed(1)} |`);
  const lens = {};
  for (const x of C) for (const [k, v] of Object.entries(x.ordinary.lengths || {})) lens[k] = (lens[k] || 0) + v;
  L.push("", "Runs as published by length: " + Object.entries(lens).map(([k, v]) => `${k} polls: ${v.toLocaleString("en")}`).join("; "));
  return {text: L.join("\n") + "\n", n, ordinary: 1e4 * C.reduce((t, x) => t + x.ordinary.polls, 0) / n, stricter: 1e4 * C.reduce((t, x) => t + x.stricter.polls, 0) / n};
}

if (require.main === module) {
  const all = allRates(), sall = storedAll(), t = tables(all, sall), c = costText(sall);
  const out = t.text + "\n" + c.text;
  console.log(out);
  if (process.argv[2]) fs.writeFileSync(process.argv[2], out);
}
module.exports = {ratesOfFile, allRates, storedAll, tables, costText, tableOf, plant, loadRuns, dumpNames, key3, bandOf};
