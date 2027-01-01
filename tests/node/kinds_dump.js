// Prints what kinds.js makes of one results file, for tests/test_kinds_port.py to set beside study/engine.py:
//   node tests/node/kinds_dump.js tests/corpus/kind_lists.csv
// -> {kind, spec: the polls, contests and sources exactly as kinds.js built them, named: {...}, plain: {...}}
const H = require("./helpers.js");
const x = H.load(process.argv[2]), K = x.T.K, B = H.Kinds.both(K, K.V, H.Kinds.FAR);
const out = {kind: K.kind, spec: {n: K.n, style: K.style, grp: K.grp, order: K.order,
  contests: Object.fromEntries(K.order.map((c) => { const C = K.contests[c]; return [c, {m: C.m, opts: C.opts, test: !!C.test, ref: C.ref || null, srcs: C.srcs || null, V: Array.from(C.V, (v) => (Number.isFinite(v) ? v : null))}]; }))}};
for (const p of H.Kinds.PREDS) {
  const R = B[p];
  out[p] = {forms: B.forms[p], scored: R.S.length, marks: R.marks, rounds: R.rounds,
    far: R.S.filter((r) => r.far).map((r) => [r.c, r.i, r.A, r.B]), z: R.S.map((r) => [r.c, r.i, r.A, r.B, r.z]),
    events: [...R.events].map(([k, v]) => { const [i, c] = k.split("\u0000"); return [c, Number(i), v[0], v[1]]; })};
}
process.stdout.write(JSON.stringify(out));
