// Planted-slip catch rates of the PAGE: the study's planted tables written out as the CSV a person would drop on the page, read with the page's own reader,
// then the shipped check (before) and the shipped check with the other checks (after) run on it, exactly as the page runs them.
//   SNIFFTEST_DATA=<study data> node tests/node/page_rates.js [notes-file.md]
// A planted slip is caught when its poll is marked (any contest at that poll). The study's own "at poll" figures are counted the same way.
// The district column is the study's `muni`, written beside the polls; where the page's reader cannot take a file the way the study read it
// (two geography columns, contests the reader drops), the rate is lower than the study's: that gap is the figure this prints.
const fs = require("fs");
const H = require("./port_helpers.js"), L = require("./helpers.js"), Others = require("../../app/others.js");
if (!H.DATA) { console.log("set SNIFFTEST_DATA to the study data folder"); process.exit(0); }

const IDS = ["rows", "totals", "runs", "turnout"];      // the study's planted tables carry no voters or registered columns, so the voters column cannot fire here: it is measured on its own dumps (turnout.test.js)
function oneFile(name) {
  const doc = H.loadDump(name), base = H.tableOfDump(doc);
  const cells = {};
  const bump = (k) => cells[k] || (cells[k] = {planted: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, after: 0, afterNoVoters: 0});
  let readOk = true;
  for (const s of doc.seeds) {
    const t = H.tableOfSeed(base, s), csv = H.csvOfTable(t, {district: doc.district, doc});
    let rd, R, T;
    try { const o = L.load({bytes: Buffer.from(csv), name: name + ".csv"}); rd = o.rd; R = o.R; T = o.T; } catch (e) { readOk = false; continue; }
    const shipped = new Set(R ? R.marked.map((r) => String(T.units[r.u])) : []);
    const res = Others.run(rd), got = {};
    for (const c of res.checks) got[c.id] = new Set(c.marks.map((m) => String(m.id)));
    for (const p of s.planted) {
      const c = bump(p.mistake), id = String(doc.ids[p.i]);
      c.planted++;
      const sh = shipped.has(id), ot = IDS.map((k) => !!(got[k] && got[k].has(id)));
      c.shipped += sh; IDS.forEach((k, n) => { c[k] += ot[n]; });
      c.after += sh || ot.some(Boolean); c.afterNoVoters += sh || ot[0] || ot[1] || ot[2];
    }
  }
  return {name, kind: doc.kind, cells, readOk};
}
const names = H.dumpNames(), all = [];
for (const n of names) { const t0 = Date.now(); try { all.push(oneFile(n)); } catch (e) { console.error(n, e.message); } console.error(n, ((Date.now() - t0) / 1000).toFixed(1) + "s"); }

const pct = (k, n) => (n ? (100 * k / n).toFixed(0) + "%" : "-");
const out = [];
const pooled = {};
for (const f of all) for (const [k, c] of Object.entries(f.cells)) { const p = pooled[k] || (pooled[k] = {planted: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, after: 0, afterNoVoters: 0}); for (const x in p) p[x] += c[x]; }
out.push("## Planted-slip catch rate on the page (19 files, 5 seeds each, read with the page's own reader)", "",
  "Before = the shipped question-to-question check alone. After = the shipped check together with the neighbour, totals and runs checks (the voters column needs voters and registered columns the planted tables do not have). A slip counts as caught when its poll is marked.", "",
  "| slip | planted | before | neighbours | totals | runs | after |", "|---|---|---|---|---|---|---|");
let T = {planted: 0, shipped: 0, rows: 0, totals: 0, runs: 0, turnout: 0, after: 0, afterNoVoters: 0};
for (const k of H.KINDS) { const p = pooled[k]; if (!p) continue; for (const x in T) T[x] += p[x];
  out.push(`| ${k} | ${p.planted} | ${pct(p.shipped, p.planted)} | ${pct(p.rows, p.planted)} | ${pct(p.totals, p.planted)} | ${pct(p.runs, p.planted)} | ${pct(p.afterNoVoters, p.planted)} |`); }
out.push(`| **all kinds** | ${T.planted} | **${pct(T.shipped, T.planted)}** | ${pct(T.rows, T.planted)} | ${pct(T.totals, T.planted)} | ${pct(T.runs, T.planted)} | **${pct(T.afterNoVoters, T.planted)}** |`, "");
out.push("### Per file (before -> after, all kinds pooled)", "", "| file | kind | planted | before | after |", "|---|---|---|---|---|");
for (const f of all) { const p = {planted: 0, shipped: 0, afterNoVoters: 0}; for (const c of Object.values(f.cells)) for (const x in p) p[x] += c[x]; out.push(`| ${f.name} | ${f.kind} | ${p.planted} | ${pct(p.shipped, p.planted)} | ${pct(p.afterNoVoters, p.planted)} |`); }
const text = out.join("\n") + "\n";
console.log(text);
if (process.argv[2]) fs.writeFileSync(process.argv[2], text);
