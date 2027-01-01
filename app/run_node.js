// Runs the browser's check from the command line, for tests:  node app/run_node.js results.csv
const fs = require("fs"), S = require("./engine.js");
const T = S.read(fs.readFileSync(process.argv[2], "utf8")), t0 = Date.now(), R = S.run(T);
process.stdout.write(JSON.stringify({ms: Date.now() - t0, counts: R.counts.length, kinds: R.kinds, fit: R.facts.fit, rowPolls: R.facts.rowPolls, notChecked: R.facts.notChecked,
  items: R.marked.map((r) => [T.units[r.u], T.questions[r.j], r.kind, r.found, Math.abs(r.z), r.pred, r.fix.same_as != null ? T.questions[r.fix.same_as] : (r.fix.to != null ? r.fix.to : null)])}));
