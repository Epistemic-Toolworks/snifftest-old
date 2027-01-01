// Makes the small committed fixtures of tests/corpus/port/ from three of the study's dumps (needs the study data; not part of the test run).
//   node tests/node/make_port_fixtures.js
// Each fixture holds the dump's base table, the five seeds' planted rows, and the study's marks on each. Poll ids, areas, styles and poll types
// are replaced by numbered names; the checks compare names only for equality, so the marks are the same.
const fs = require("fs"), path = require("path");
const H = require("./port_helpers.js");
const out = path.join(H.ROOT, "tests", "corpus", "port");
fs.mkdirSync(out, {recursive: true});
const label = (list, prefix) => { const at = new Map(); return list.map((x) => { if (!at.has(x)) at.set(x, prefix + (at.size + 1)); return at.get(x); }); };
for (const name of ["ca-sk-2024-10-28", "es-pv-juntas-1991-05-26", "us-id-2018-11-06"]) {
  const doc = H.loadDump(name);
  const fx = {source: name, note: "made by tests/node/make_port_fixtures.js from the study's dump; names replaced by numbers", kind: doc.kind, polls: doc.polls,
    ids: doc.ids.map((_, i) => "p" + (i + 1)), muni: label(doc.muni, "area"), grp: label(doc.grp, "type"), style: label(doc.style, "style"),
    contests: Object.fromEntries(Object.entries(doc.contests).map(([c, d]) => [c, {opts: d.opts, ref: d.ref, V: d.V}])),
    base: doc.base, seeds: doc.seeds.map((s) => ({seed: s.seed, planted: s.planted, marks: s.marks}))};
  const file = path.join(out, name + ".json");
  fs.writeFileSync(file, JSON.stringify(fx));
  console.log(file, Math.round(fs.statSync(file).size / 1024) + " KB");
}
