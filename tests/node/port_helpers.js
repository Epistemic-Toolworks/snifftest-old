// Shared by the port tests (study, rows, totals): the study's dumps, and what to do with them.
// A dump (study/portdump.py) holds one file's table, the study's marks and the study's planted slips, replayed by seed.
// It names real polls, so it lives outside the repository: $SNIFFTEST_DATA/_derived/port/<name>.port.json. The tests skip when it is not there.
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..", "..");
const Study = require(path.join(ROOT, "app/study.js"));

function dataRoot() {
  const tries = [process.env.SNIFFTEST_DATA, path.join(ROOT, "..", "snifftest-study-data")];
  for (let d = ROOT, k = 0; k < 6; k++, d = path.dirname(d)) tries.push(path.join(d, "snifftest-study-data"));
  return tries.find((d) => d && fs.existsSync(path.join(d, "_derived", "port"))) || null;
}
const DATA = dataRoot();
const dumpNames = () => (DATA ? fs.readdirSync(path.join(DATA, "_derived", "port")).filter((f) => f.endsWith(".port.json")).map((f) => f.replace(".port.json", "")).sort() : []);
// The dumps were written by Python's json, which writes a bare NaN in the turnout columns; JSON.parse needs null.
const loadDump = (name) => JSON.parse(fs.readFileSync(path.join(DATA, "_derived", "port", name + ".port.json"), "utf8").replace(/(?<=[\[,:])-?(NaN|Infinity)(?=[,\]}])/g, "null"));
const loadStored = (name) => {      // the study's own 20-seed figures for the file (sweep/<class>/<name>.json)
  const base = path.join(DATA, "_derived", "sweep");
  for (const cls of fs.readdirSync(base)) { const f = path.join(base, cls, name + ".json"); if (fs.existsSync(f) && fs.statSync(f).isFile()) return JSON.parse(fs.readFileSync(f, "utf8")); }
  return null;
};

/* A dump -> a study table. The dump's V rows are nested arrays with null for NaN. Contest order is the dump's. */
function tableOfDump(doc) {
  const order = Object.keys(doc.contests), contests = {}, n = doc.polls;
  for (const c of order) {
    const d = doc.contests[c], m = d.opts.length, V = new Float64Array(n * m);
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) { const x = d.V[i][j]; V[i * m + j] = x === null ? NaN : x; }
    contests[c] = {opts: d.opts.slice(), m, V, ref: d.ref || null};
  }
  return {n, kind: doc.kind, order, ids: doc.ids, muni: doc.muni, grp: doc.grp, style: doc.style, contests};
}
/* The table of one seed: each planted row replaces the base row. main stays the base table's (the study makes its Kind once, from the file as published). */
function tableOfSeed(base, seed) {
  const contests = {};
  for (const c of base.order) contests[c] = Object.assign({}, base.contests[c]);
  const copied = new Set();
  for (const p of seed.planted) {
    if (!copied.has(p.c)) { contests[p.c].V = base.contests[p.c].V.slice(); copied.add(p.c); }
    const m = contests[p.c].m;
    for (let j = 0; j < m; j++) contests[p.c].V[p.i * m + j] = p.row[j] === null ? NaN : p.row[j];
  }
  return Object.assign({}, base, {contests});
}
const keyOf = (i, c) => i + "|" + c;
const setOfPairs = (pairs) => new Set(pairs.map(([i, c]) => keyOf(i, c)));
function diff(a, b) { const only = (x, y) => [...x].filter((k) => !y.has(k)); return {onlyJs: only(a, b), onlyStudy: only(b, a)}; }

/* The 1-in-a-million noise rule: is the JS rate (k1 of n1) consistent with the study's (k2 of n2)? A two-proportion z with pooled variance. */
function zDiff(k1, n1, k2, n2) {
  const p = (k1 + k2) / (n1 + n2), se = Math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2));
  return se > 0 ? (k1 / n1 - k2 / n2) / se : 0;
}
const KINDS = ["swap", "part", "wrong row", "zero", "digit", "shift", "twice", "half missing"];

/* A table as the results file the page reads (docs/INPUT.md): one row for each answer at each poll, polls in the table's order.
   Header: poll,type,area,district,ballot,registered,voters,contest,answer,votes,kind, each only when present (poll, type, area, contest, answer, votes and kind always);
   area is the table's muni, type its grp; ballot only when the table has two or more styles; district only when extra.district has two or more values.
   The first poll writes every contest and option, blank votes too, so the page sees every option; the others only their figures. */
/* A study table as the results file of docs/INPUT.md, byte for byte as bridges/spec_csv.py writes it from the reader's table.
   extra.district: the poll's district (a dump's doc.district); extra.doc: the dump, for registered voters (doc.turnout), ballots cast
   (a contest's own cast, else doc.turnout.voters), and the cells the reader filled with 0 where no candidate stood (doc.not_on_ballot), written blank.
   Rows go poll by poll in the table's order; the first poll has a row for every contest and answer, blank or not, so that contests and
   answers first appear in the table's order; the other polls have a row for each count that is not blank. */
function csvOfTable(table, extra) {
  extra = extra || {};
  const doc = extra.doc || {}, q = (s) => { s = String(s); return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  const num = (v) => (v == null || !Number.isFinite(v) ? "" : String(v));
  const district = extra.district && new Set(extra.district).size >= 2 ? extra.district : null;
  const ballot = new Set(table.style).size >= 2 ? table.style : null;
  const tu = doc.turnout || null, registered = tu && tu.registered ? tu.registered : null;
  const castOf = (c) => (doc.contests && doc.contests[c] && doc.contests[c].cast) || null;
  const voters = (tu && tu.voters) || table.order.some(castOf);
  const blank = new Map();
  for (const [c, cells] of Object.entries(doc.not_on_ballot || {})) blank.set(c, new Set(cells.map(([i, k]) => i + "|" + k)));
  const kind = {mixed: "contests"}[table.kind] || table.kind;
  const head = ["poll", "type", "area"].concat(district ? ["district"] : [], ballot ? ["ballot"] : [], registered ? ["registered"] : [], voters ? ["voters"] : [], ["contest", "answer", "votes", "kind"]);
  const lines = [head.join(",")];
  for (let i = 0; i < table.n; i++) {
    const own = [table.ids[i], table.grp[i], table.muni[i]].concat(district ? [district[i]] : [], ballot ? [ballot[i]] : [], registered ? [num(registered[i])] : []);
    for (const c of table.order) {
      const C = table.contests[c], nob = blank.get(c), cast = castOf(c), vt = voters ? [num(cast ? cast[i] : tu && tu.voters ? tu.voters[i] : null)] : [];
      for (let j = 0; j < C.m; j++) {
        let v = C.V[i * C.m + j];
        if (v === 0 && nob && nob.has(i + "|" + j)) v = NaN;
        if (i > 0 && !(v === v)) continue;
        lines.push(own.concat(vt, [c, C.opts[j], num(v), kind]).map(q).join(","));
      }
    }
  }
  return lines.join("\n") + "\n";
}

const fixture = (name) => JSON.parse(fs.readFileSync(path.join(ROOT, "tests", "corpus", "port", name + ".json"), "utf8"));
const FIXTURES = ["ca-sk-2024-10-28", "es-pv-juntas-1991-05-26", "us-id-2018-11-06"];
/* The races gate's own record of the planted slips of a file, after the gate: {mistake: [caught, planted]} over its 20 seeds (study/races_gate.py). */
function loadGateStored(name) {
  const f = path.join(DATA, "_derived", "races_gate", "plants", name + "_plants_gate.csv");
  if (!fs.existsSync(f)) return null;
  const out = {};
  for (const line of fs.readFileSync(f, "utf8").trim().split("\n").slice(1)) {
    const p = line.split(","), n = p.length, mistake = p[n - 3], after = p[n - 1].trim() === "True", before = p[n - 2] === "True";
    const o = out[mistake] || (out[mistake] = {planted: 0, before: 0, after: 0});
    o.planted++; o.before += before; o.after += after;
  }
  return out;
}

module.exports = {fixture, FIXTURES, loadGateStored, ROOT, DATA, dumpNames, loadDump, loadStored, tableOfDump, tableOfSeed, keyOf, setOfPairs, diff, zDiff, KINDS, csvOfTable, Study};
