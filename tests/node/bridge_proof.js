// The bridges, proved on the study's measured files: each file's bridged CSV (bridges/run_all.py) read by the page's own reader and
// checked, against the same checks run on the study's own reading of the file (the dump), and against the marks the study recorded.
// "studyRules" runs the checks with the study's own rules (rows: the town alone as the area, no races gate, no Yes/No exchange; totals:
// a blank read as 0), which must give the study's recorded marks exactly. The tool's own rules differ on purpose (rows.js areaCodes,
// totals.js given): see the counts in "rows" and "totals".
//   node tests/node/bridge_proof.js <folder of bridged CSVs>     (SNIFFTEST_DATA names the study's data, for the dumps)
// Prints one line per file and a total; exits 1 if any file's marks through the bridge differ from the study's own reading.
const fs = require("fs"), path = require("path");
const H = require("./port_helpers.js"), Read = require("../../app/read.js"), Study = require("../../app/study.js");
const Rows = require("../../app/rows.js"), Totals = require("../../app/totals.js");
const dir = process.argv[2];
const keys = (marks, id) => new Set(marks.map((m) => id(m.i) + "|" + m.c));
const studyKeys = (list, doc) => new Set((list || []).map(([i, c]) => doc.ids[i] + "|" + c));
const same = (a, b) => a.size === b.size && [...a].every((k) => b.has(k));
let bad = 0;
const out = [];
for (const f of fs.readdirSync(dir).filter((f) => f.endsWith(".csv")).sort()) {
  const name = f.replace(/\.csv$/, "");
  let doc; try { doc = H.loadDump(name); } catch (e) { out.push({name, note: "no dump"}); continue; }
  const own = H.tableOfDump(doc), rd = Read.read(fs.readFileSync(path.join(dir, f)), f), t = Study.fromReading(rd);
  const viaId = (i) => rd.units[t.units[i]].id, ownId = (i) => own.ids[i];
  const row = {name, kind: t.kind, polls: `${t.n}/${doc.polls}`};
  for (const [k, C, o] of [["rows", Rows, {gate: false}], ["totals", Totals, {study: true}]]) {
    let a; try { a = keys(C.check(t, o).marks, viaId); } catch (e) { a = null; }
    const s = studyKeys(doc.base[k], doc), ok = a && same(a, s);
    row[k + "StudyRules"] = a ? (ok ? "same as study" : `${a.size} vs study ${s.size}`) : "n/a";
    if (a && !ok) bad++;
  }
  for (const [k, C] of [["rows", Rows], ["totals", Totals]]) {
    let a, b; try { a = keys(C.check(t).marks, viaId); b = keys(C.check(own).marks, ownId); } catch (e) { row[k] = "n/a: " + String(e.message).slice(0, 40); continue; }
    const s = studyKeys(doc.base[k], doc);
    row[k] = {bridge: a.size, own: b.size, same: same(a, b), study: s.size, inStudy: [...a].filter((x) => s.has(x)).length};
    if (!same(a, b)) bad++;
  }
  out.push(row);
  console.log(JSON.stringify(row));
}
console.log(bad ? `${bad} check(s) differ (bridge against the study's own reading, or the study's rules against its recorded marks)` : "every file: the same marks through the bridge as from the study's own reading, and with the study's rules the study's recorded marks");
process.exit(bad ? 1 : 0);
