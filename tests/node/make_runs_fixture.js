// Makes the small committed fixture tests/corpus/port/runs.json: the study's planted runs of 3, 5 and 10 polls (zeroed; a short column pasted in) on the
// table of the committed es-pv-juntas fixture, with the runs the study's run check (study/runs.py) found on each planted table. Needs the study data; not part of the test run.
//   node tests/node/make_runs_fixture.js
// A case is one planting as the study did it: several sites at once (one municipality each); a site is one option over `length` polls in a row.
// The poll names of the table are the fixture's numbered ones, so a poll here is an index into that table.
const fs = require("fs"), path = require("path");
const H = require("./port_helpers.js");
const name = "es-pv-juntas-1991-05-26";
const dd = JSON.parse(fs.readFileSync(path.join(H.DATA, "_derived", "port_runs", name + ".json"), "utf8"));
const cases = dd.cases.filter((c) => c.draw === 0).map((c) => ({
  length: c.length, how: c.how,
  sites: c.sites.map((s) => ({c: s.c, j: s.j, polls: s.polls, new: s.new, e0: s.e0, low_by_construction: s.low_by_construction, study_hits: s.study_hits})),
  study_runs: c.runs.map((r) => ({c: r.c, j: r.j, polls: r.polls, short: r.short})), study_runs_strict: c.runs_strict.map((r) => ({c: r.c, j: r.j, polls: r.polls}))}));
const fx = {source: name, note: "made by tests/node/make_runs_fixture.js from study/portdump_runs.py; polls are indices into the table of tests/corpus/port/" + name + ".json",
  constants: dd.constants, base_runs: dd.base.runs.map((r) => ({c: r.c, j: r.j, polls: r.polls, short: r.short})), base_runs_strict: dd.base.runs_strict.map((r) => ({c: r.c, j: r.j, polls: r.polls})), cases};
const file = path.join(H.ROOT, "tests", "corpus", "port", "runs.json");
fs.writeFileSync(file, JSON.stringify(fx));
console.log(file, Math.round(fs.statSync(file).size / 1024) + " KB", cases.map((c) => c.length + c.how[0] + ":" + c.sites.length).join(" "));
