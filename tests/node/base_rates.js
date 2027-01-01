// Base rates of the tool on every source the study converts: each source's own bridge (study/readers/<reader>.py, run by
// study/portdump_all.py) writes the table; here it is written as the CSV the tool takes (docs/INPUT.md), saved in the work folder,
// read with the tool's own reader and run through every check the page runs. Two figures per file:
//   - as published: how many polls the tool marks on the real file (the base rate an office would see);
//   - planted: the study's planted slips (2 seeds), and how many the tool catches.
//   SNIFFTEST_DATA=<study data> node tests/node/base_rates.js [out.md] [--dumps=<folder>] [--work=<folder>] [--shards=2]
// Writes <out>.md and <out>.csv (one row per file). The results CSVs go to <work>/normalised/ (they name real polls) and each file's
// result to <work>/base_rates_files/; work is <data>/_derived unless named.
"use strict";
const fs = require("fs"), path = require("path"), cp = require("child_process");
const args = process.argv.slice(2), flag = (k, d) => { const a = args.find((x) => x.startsWith("--" + k + "=")); return a ? a.split("=").slice(1).join("=") : d; };
const H = require("./port_helpers.js");
if (!H.DATA) { console.log("set SNIFFTEST_DATA to the study data folder"); process.exit(0); }
const DUMPS = flag("dumps", path.join(H.DATA, "_derived", "port_all")), WORK = flag("work", path.join(H.DATA, "_derived")), NORM = path.join(WORK, "normalised");
const SHARDS = Number(flag("shards", 2)), SHARD = flag("shard", null), OUT = args.find((a) => !a.startsWith("--")) || "base-rates.md";
const IDS = ["shipped", "rows", "totals", "runs", "turnout"];

const loadDump = (f) => JSON.parse(fs.readFileSync(f, "utf8").replace(/(?<=[\[,:])-?(NaN|Infinity)(?=[,\]}])/g, "null"));
/* Cells a reader read as 0 only so that the study's planting could run (a party with no candidate in that district): the office left
   them blank, so the tool's CSV does too. A planted slip that put a number there keeps it. */
// The results file the tool reads (docs/INPUT.md), written from the bridge's table as bridges/spec_csv.py writes it: the kind of vote is
// in the file, so the page asks nothing.
const csvOf = (table, doc) => H.csvOfTable(table, {district: doc.district, doc});
function runTool(csv, name) {
  const L = require("./helpers.js"), Others = require("../../app/others.js"), Checks = require("../../app/checks.js");
  const o = L.load({bytes: Buffer.from(csv), name: name + ".csv"});
  const got = {shipped: new Set(o.R ? o.R.marked.map((r) => String(o.T.units[r.u])) : [])};
  // what each mark is: the shipped check's own kinds (swapped, digit, row, ...), and each other check's
  // kinds: marks of each kind; kindPolls: the polls with a mark of that kind (a pair of exchanged counts is one poll's row, or two rows)
  const kinds = {shipped: {}}, kindPolls = {shipped: {}};
  const add = (c, k, id) => { (kindPolls[c][k] || (kindPolls[c][k] = new Set())).add(String(id)); };
  for (const r of (o.R ? o.R.marked : [])) { const k = r.found || r.kind || "mark"; kinds.shipped[k] = (kinds.shipped[k] || 0) + 1; add("shipped", k, o.T.units[r.u]); }
  const res = Others.run(o.rd);
  for (const c of res.checks) {
    got[c.id] = new Set((c.marks || []).map((m) => String(m.id)));
    kinds[c.id] = {}; kindPolls[c.id] = {};
    for (const m of c.marks || []) { kinds[c.id][m.kind || "mark"] = (kinds[c.id][m.kind || "mark"] || 0) + 1; add(c.id, m.kind || "mark", m.id); }
  }
  for (const c of Object.keys(kindPolls)) for (const k of Object.keys(kindPolls[c])) kindPolls[c][k] = kindPolls[c][k].size;
  return {o, got, kinds, kindPolls, kind: Checks.ballotKind(o.rd), ran: res.checks.filter((c) => c.ran).map((c) => c.id)};
}
function oneFile(file) {
  const doc = loadDump(file), name = doc.name, base = H.tableOfDump(doc);
  const r = {name, kind: doc.kind, polls: doc.polls, contests: base.order.length, read: false};
  const csv = csvOf(base, doc);
  fs.mkdirSync(NORM, {recursive: true}); fs.writeFileSync(path.join(NORM, name + ".csv"), csv);
  let t;
  try { t = runTool(csv, name); } catch (e) { r.err = (String(e.message || e) + (e.info ? " " + JSON.stringify(e.info) : "")).slice(0, 300); return r; }       // a refusal names its rule, columns and rows
  r.read = true; r.toolPolls = t.o.rd.units.length; r.toolContests = t.o.rd.contests.length; r.toolKind = t.kind; r.ran = t.ran.join("|");
  r.verdict = t.o.v && (t.o.v.kind || t.o.v.state || "");
  // any: every check the page runs; core: the three the study's own "any" counted (the first check, rows, totals), for its side of the table
  const CORE = ["shipped", "rows", "totals"], any = new Set(), core = new Set();
  for (const k of IDS) { const s = t.got[k] || new Set(); r["m_" + k] = s.size; for (const x of s) { any.add(x); if (CORE.includes(k)) core.add(x); } }
  r.m_any = any.size; r.m_core = core.size; r.markKinds = t.kinds; r.kindPolls = t.kindPolls;
  // planted slips
  r.planted = {};
  for (const s of doc.seeds || []) {
    let g; try { g = runTool(csvOf(H.tableOfSeed(base, s), doc), name).got; } catch (e) { continue; }
    for (const p of s.planted) {
      const c = r.planted[p.mistake] || (r.planted[p.mistake] = {n: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, any: 0, core: 0});
      const id = String(doc.ids[p.i]); c.n++;
      let hit = false, hitCore = false; for (const k of IDS) if (g[k] && g[k].has(id)) { c[k]++; hit = true; if (["shipped", "rows", "totals"].includes(k)) hitCore = true; }
      c.any += hit; c.core += hitCore;
    }
  }
  return r;
}

// required as a module (by a measurement script), it runs nothing: only `node tests/node/base_rates.js` starts a run
if (require.main !== module) module.exports = {csvOf, runTool, loadDump, oneFile};
else if (SHARD != null) {
  const files = fs.readdirSync(DUMPS).filter((f) => f.endsWith(".port.json")).sort().filter((_, i) => i % SHARDS === Number(SHARD));
  // each file's result is kept as it is done, so a stopped run starts again where it stopped
  const DONE = path.join(NORM, "..", "base_rates_files"); fs.mkdirSync(DONE, {recursive: true});
  for (const f of files) {
    const keep = path.join(DONE, f.replace(".port.json", ".json"));
    if (fs.existsSync(keep)) continue;
    let r; try { r = oneFile(path.join(DUMPS, f)); } catch (e) { r = {name: f.replace(".port.json", ""), err: "crash: " + String(e.message).slice(0, 100)}; }
    fs.writeFileSync(keep, JSON.stringify(r));
  }
  process.exit(0);
}

else {
fs.mkdirSync(NORM, {recursive: true});
let left = SHARDS;
for (let i = 0; i < SHARDS; i++) {
  const p = cp.spawn(process.execPath, ["--max-old-space-size=6000", __filename, OUT, "--dumps=" + DUMPS, "--work=" + WORK, "--shards=" + SHARDS, "--shard=" + i], {stdio: "inherit", env: process.env});
  p.on("exit", () => { if (--left === 0) report(); });
}
function report() {
  const rows = [];
  const DONE = path.join(NORM, "..", "base_rates_files");
  for (const f of fs.readdirSync(DONE)) if (f.endsWith(".json")) rows.push(JSON.parse(fs.readFileSync(path.join(DONE, f), "utf8")));
  rows.sort((a, b) => (a.name < b.name ? -1 : 1));
  const ok = rows.filter((r) => r.read), same = ok.filter((r) => r.toolPolls >= 0.98 * r.polls && r.toolPolls <= 1.02 * r.polls && r.toolContests === r.contests);
  const per10k = (m, n) => (n ? (1e4 * m / n).toFixed(0) : "-"), pct = (k, n) => (n ? (100 * k / n).toFixed(0) + "%" : "-");
  const med = (xs) => { const s = xs.slice().sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : 0; };
  const L = [];
  L.push("# The tool on every converted source", "",
    `${rows.length} sources converted by their own bridge and written in the tool's CSV format. The tool read ${ok.length}; ${same.length} with the same polls (within 2 in 100) and the same contests as the bridge.`, "");
  L.push("## As published: how often the tool marks a poll", "", "Marks per 10,000 polls, pooled over the files of each kind; \"median file\" is the middle file's share of polls marked by any check.", "",
    "| kind | files | polls | shipped | neighbours | totals | runs | voters | any check | median file |", "|---|---|---|---|---|---|---|---|---|---|");
  const kinds = [...new Set(ok.map((r) => r.kind))].sort().concat(["all"]);
  for (const k of kinds) {
    const g = ok.filter((r) => k === "all" || r.kind === k), P = g.reduce((s, r) => s + r.toolPolls, 0), S = (f) => g.reduce((s, r) => s + (r[f] || 0), 0);
    L.push(`| ${k === "all" ? "**all**" : k} | ${g.length} | ${P} | ${per10k(S("m_shipped"), P)} | ${per10k(S("m_rows"), P)} | ${per10k(S("m_totals"), P)} | ${per10k(S("m_runs"), P)} | ${per10k(S("m_turnout"), P)} | **${per10k(S("m_any"), P)}** | ${per10k(med(g.map((r) => r.m_any / Math.max(1, r.toolPolls))), 1)} |`);
  }
  L.push("", "## Planted slips: how many the tool catches", "", "| slip | planted | shipped | neighbours | totals | runs | voters | any check |", "|---|---|---|---|---|---|---|---|");
  const pool = {};
  for (const r of ok) for (const [k, c] of Object.entries(r.planted || {})) { const p = pool[k] || (pool[k] = {n: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, any: 0}); for (const x in c) p[x] += c[x]; }
  const T = {n: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, any: 0};
  for (const k of H.KINDS) { const p = pool[k]; if (!p) continue; for (const x in T) T[x] += p[x]; L.push(`| ${k} | ${p.n} | ${pct(p.shipped, p.n)} | ${pct(p.rows, p.n)} | ${pct(p.totals, p.n)} | ${pct(p.runs, p.n)} | ${pct(p.turnout, p.n)} | ${pct(p.any, p.n)} |`); }
  L.push(`| **all** | ${T.n} | ${pct(T.shipped, T.n)} | ${pct(T.rows, T.n)} | ${pct(T.totals, T.n)} | ${pct(T.runs, T.n)} | ${pct(T.turnout, T.n)} | **${pct(T.any, T.n)}** |`, "");
  L.push("## Planted slips caught, by kind of vote", "", "| kind | files | planted | shipped | any check |", "|---|---|---|---|---|");
  for (const k of kinds) { const g = ok.filter((r) => k === "all" || r.kind === k); let n = 0, s = 0, a = 0; for (const r of g) for (const c of Object.values(r.planted || {})) { n += c.n; s += c.shipped; a += c.any; } L.push(`| ${k} | ${g.length} | ${n} | ${pct(s, n)} | ${pct(a, n)} |`); }
  const bad = rows.filter((r) => !r.read || !same.includes(r));
  L.push("", `## Not read the same as the bridge (${bad.length})`, "", "| file | kind | polls | tool polls | contests | tool contests | error |", "|---|---|---|---|---|---|---|");
  for (const r of bad) L.push(`| ${r.name} | ${r.kind || ""} | ${r.polls || ""} | ${r.toolPolls == null ? "" : r.toolPolls} | ${r.contests || ""} | ${r.toolContests == null ? "" : r.toolContests} | ${r.err || ""} |`);
  fs.writeFileSync(OUT, L.join("\n") + "\n");
  const cols = ["name", "kind", "polls", "contests", "read", "toolPolls", "toolContests", "toolKind", "ran", "m_shipped", "m_rows", "m_totals", "m_runs", "m_turnout", "m_any", "err"];
  fs.writeFileSync(OUT.replace(/\.md$/, "") + ".csv", [cols.join(",")].concat(rows.map((r) => cols.map((c) => { const v = r[c] == null ? "" : String(r[c]); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(","))).join("\n") + "\n");
  console.log(L.slice(0, 30).join("\n"));
}
}
