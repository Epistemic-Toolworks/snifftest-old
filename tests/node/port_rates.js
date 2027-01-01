// Planted-slip catch rates of the JavaScript checks on the study's dumps, against the study's own stored figures.
//   node tests/node/port_rates.js [notes-file.md]     prints the tables (markdown) and writes them to the file if one is given
// JS: the five seeds of a dump pooled. Study (5 seeds): the same planted slips, the study's own marks (the dump). Study (20 seeds): the sweep's stored figure for the file.
// The five seeds are the first five of the twenty, so the two samples overlap; a two-proportion z-score (pooled variance) treats them as independent, which only makes it
// larger-than-needed noise, never smaller: a cell that passes here passes a stricter test.
const fs = require("fs");
const H = require("./port_helpers.js");
const Rows = require("../../app/rows.js"), Totals = require("../../app/totals.js"), Study = H.Study;

function ratesOfFile(name) {
  const doc = H.loadDump(name), base = H.tableOfDump(doc), stored = H.loadStored(name);
  Study.ensureMain(base);
  const cells = {};     // kind -> {planted, js: {rule: k}, study5: {rule: k}}
  const bump = (kind) => cells[kind] || (cells[kind] = {planted: 0, js: {rows: 0, rows_strict: 0, totals: 0, gated: 0}, study5: {rows: 0, rows_strict: 0, totals: 0}});
  const marks = {base: {}, gated: 0, ungated: 0};
  const rb = Rows.check(base), ungated = Rows.check(base, {gate: false});
  for (const s of doc.seeds) {
    const t = H.tableOfSeed(base, s), r = Rows.check(t, {gate: false}), g = Rows.check(t), sets = Rows.studySets(r), gs = Rows.studySets(g, true), tot = Totals.check(t).keys;
    const want = {rows: H.setOfPairs(s.marks.rows), rows_strict: H.setOfPairs(s.marks.rows_strict), totals: H.setOfPairs(s.marks.totals)};
    for (const p of s.planted) {
      const c = bump(p.mistake), key = H.keyOf(p.i, p.c);
      c.planted++;
      c.js.rows += sets.rows.has(key); c.js.rows_strict += sets.rows_strict.has(key); c.js.totals += tot.has(key); c.js.gated += gs.rows.has(key);
      for (const k of ["rows", "rows_strict", "totals"]) c.study5[k] += want[k].has(key);
    }
  }
  const out = {name, kind: doc.kind, polls: doc.polls, cells, stored: stored && stored.planted_all_contests, storedReal: stored && stored.real_file,
    checked: rb.checked, marks: {ungated: Rows.studySets(ungated).rows.size, gated: Rows.studySets(rb, true).rows.size, dropped: rb.gate.dropped, gateOn: rb.gate.on}};
  return out;
}
function allRates() { return H.dumpNames().map(ratesOfFile); }

const pct = (k, n) => (n ? (100 * k / n).toFixed(0) + "%" : "-");
function tables(all) {
  const L = [];
  const pooled = {};
  L.push("## Planted-slip catch rate, per file and kind (JS, 5 seeds | study, same 5 seeds | study stored, 20 seeds)", "");
  for (const rule of ["rows", "rows_strict", "totals"]) {
    L.push(`### ${rule}`, "", "| file | " + H.KINDS.join(" | ") + " |", "|---|" + H.KINDS.map(() => "---").join("|") + "|");
    for (const f of all) {
      const cols = H.KINDS.map((k) => {
        const c = f.cells[k]; if (!c) return "-";
        const st = f.stored && f.stored[k] ? f.stored[k] : null;
        const p = (pooled[rule] = pooled[rule] || {}); const q = (p[k] = p[k] || {n: 0, js: 0, s5: 0, n20: 0, k20: 0});
        q.n += c.planted; q.js += c.js[rule]; q.s5 += c.study5[rule];
        if (st) { q.n20 += st.planted; q.k20 += Math.round(st[rule] * st.planted); }
        return `${pct(c.js[rule], c.planted)} / ${pct(c.study5[rule], c.planted)} / ${st ? pct(Math.round(st[rule] * st.planted), st.planted) : "-"}`;
      });
      L.push(`| ${f.name} | ${cols.join(" | ")} |`);
    }
    L.push("");
  }
  L.push("### Pooled over all 19 files (JS | study 5 seeds | study 20 seeds; z = JS against the 20-seed figure)", "", "| rule | kind | planted (5 seeds) | JS | study, 5 seeds | study, 20 seeds | z |", "|---|---|---|---|---|---|---|");
  const worst = [];
  for (const rule of ["rows", "rows_strict", "totals"]) for (const k of H.KINDS) {
    const q = pooled[rule][k]; if (!q || !q.n) continue;
    const z = H.zDiff(q.js, q.n, q.k20, q.n20); worst.push(Math.abs(z));
    L.push(`| ${rule} | ${k} | ${q.n} | ${pct(q.js, q.n)} | ${pct(q.s5, q.n)} | ${pct(q.k20, q.n20)} | ${z.toFixed(2)} |`);
  }
  L.push("");
  return {text: L.join("\n"), pooled, maxZ: Math.max(...worst)};
}
if (require.main === module) {
  const all = allRates(), t = tables(all);
  const R = ["", "## Candidate races: neighbour check, ungated (the study's own) and gated (a station is marked only if another station lies in its area)", "", "| file | polls | scored | marks ungated (per 10,000) | marks gated (per 10,000) | dropped | caught ungated | caught gated | study's gate record (20 seeds) |", "|---|---|---|---|---|---|---|---|---|"];
  for (const f of all.filter((x) => x.kind === "races")) {
    const tot = {planted: 0, un: 0, ga: 0}; for (const c of Object.values(f.cells)) { tot.planted += c.planted; tot.un += c.js.rows; tot.ga += c.js.gated; }
    const gs = H.loadGateStored(f.name); let sg = null; if (gs) { const t0 = Object.values(gs).reduce((a, o) => ({p: a.p + o.planted, b: a.b + o.before, a: a.a + o.after}), {p: 0, b: 0, a: 0}); sg = `${pct(t0.b, t0.p)} -> ${pct(t0.a, t0.p)}`; }
    R.push(`| ${f.name} | ${f.polls} | ${f.checked} | ${f.marks.ungated} (${(1e4 * f.marks.ungated / f.checked).toFixed(1)}) | ${f.marks.gated} (${(1e4 * f.marks.gated / f.checked).toFixed(1)}) | ${f.marks.dropped} | ${pct(tot.un, tot.planted)} | ${pct(tot.ga, tot.planted)} | ${sg} |`);
  }
  const out = t.text + R.join("\n") + "\n";
  console.log(out);
  if (process.argv[2]) fs.writeFileSync(process.argv[2], out);
}
module.exports = {ratesOfFile, allRates, tables};
