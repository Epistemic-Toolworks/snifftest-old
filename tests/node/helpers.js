// Shared by the Node tests: reads a results file the way the page does, with the page's own code.
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..", "..");
const Read = require(path.join(ROOT, "app/read.js")), Sniff = require(path.join(ROOT, "app/engine.js")), Xlsx = require(path.join(ROOT, "app/xlsx.js"));
const Kinds = require(path.join(ROOT, "app/kinds.js"));
const Checks = require(path.join(ROOT, "app/checks.js")), Words = require(path.join(ROOT, "app/words.js"));
const KINDS = JSON.parse(fs.readFileSync(path.join(ROOT, "app/kinds.json"), "utf8"));
const SAMPLES = path.join(ROOT, "..", "snifftest-samples");

/* -> {rd (the reading), T (the check's table), R (the check's result, or null), v (the verdict), marks}
   file: a path, or {bytes, name}. o.kind: the kind of vote a person chose on the reading screen. */
function load(file, o) {
  o = o || {};
  const bytes = typeof file === "string" ? fs.readFileSync(file) : Buffer.from(file.bytes || file), name = typeof file === "string" ? path.basename(file) : file.name || "results.csv";
  const rd = Read.read(new Uint8Array(bytes), name);
  if (o.kind) { rd.layout.kind = o.kind === "races" ? "lists" : o.kind; rd.layout.declared = o.kind; }
  const T = Checks.prepare(rd);
  let v = Checks.verdict(rd, T, null, KINDS), R = null;
  if (v.marks) { R = Checks.run(T); v = Checks.verdict(rd, T, R, KINDS); }
  const marks = R ? R.marked.map((r) => ({unit: T.units[r.u], name: T.names[r.u], q: T.questions[r.j], kind: r.found || r.kind, a: r.a, b: r.b})) : [];
  return {rd, T, R, v, marks};
}
/* A results file in the layout of docs/INPUT.md, from [{poll, contest, answer, votes, ...}] rows (the columns of the first row). */
function specCsv(rows, cols) {
  cols = cols || Object.keys(rows[0]);
  const q = (x) => { const s = x == null || (typeof x === "number" && !Number.isFinite(x)) ? "" : String(x); return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  return [cols.join(",")].concat(rows.map((r) => cols.map((c) => q(r[c])).join(","))).join("\n") + "\n";
}
const corpus = (name) => path.join(ROOT, "tests", "corpus", name);
const practice = path.join(ROOT, "examples", "example_results.csv");
const planted = () => fs.readFileSync(path.join(ROOT, "examples", "planted.csv"), "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(","));


// ---------- made-up files for the tests
const zlib = require("zlib");
function zipOf(files) {
  const locals = [], central = []; let at = 0;
  for (const [name, raw0] of Object.entries(files)) {
    const raw = Buffer.from(raw0), data = zlib.deflateRawSync(raw), n = Buffer.from(name, "utf8"), h = Buffer.alloc(30), c = Buffer.alloc(46), crc = zlib.crc32(raw);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(20, 4); h.writeUInt16LE(8, 8); h.writeUInt32LE(crc, 14); h.writeUInt32LE(data.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(n.length, 26);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(20, 4); c.writeUInt16LE(20, 6); c.writeUInt16LE(8, 10); c.writeUInt32LE(crc, 16); c.writeUInt32LE(data.length, 20); c.writeUInt32LE(raw.length, 24); c.writeUInt16LE(n.length, 28); c.writeUInt32LE(at, 42);
    locals.push(h, n, data); central.push(c, n); at += 30 + n.length + data.length;
  }
  const cd = Buffer.concat(central), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(central.length / 2, 8); end.writeUInt16LE(central.length / 2, 10); end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(at, 16);
  return Buffer.concat([...locals, cd, end]);
}
/* A workbook from [{name, rows: [[cell]], hidden, merges: ["A1:A2"]}]: a number is written as a number, anything else as words.
   o.prefix writes every tag with that prefix; o.quote is the quotation mark around attributes. */
function xlsxOf(sheets, o) {
  o = o || {};
  const P = o.prefix ? o.prefix + ":" : "", q = o.quote || '"', esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const col = (i) => { let s = ""; for (i++; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + ((i - 1) % 26)) + s; return s; };
  const at = (k, v) => ` ${k}=${q}${v}${q}`;
  const files = {};
  files["xl/workbook.xml"] = `<?xml version="1.0"?><${P}workbook><${P}sheets>` + sheets.map((s, i) => `<${P}sheet${at("name", esc(s.name))}${at("sheetId", i + 1)}${s.hidden ? at("state", "hidden") : ""}${at("r:id", "rId" + (i + 1))}/>`).join("") + `</${P}sheets></${P}workbook>`;
  files["xl/_rels/workbook.xml.rels"] = `<?xml version="1.0"?><Relationships>` + sheets.map((s, i) => `<Relationship${at("Id", "rId" + (i + 1))}${at("Target", "worksheets/sheet" + (i + 1) + ".xml")}/>`).join("") + `</Relationships>`;
  sheets.forEach((s, i) => {
    const body = s.rows.map((row, r) => `<${P}row${at("r", r + 1)}>` + row.map((v, c) => v === "" || v == null ? "" : typeof v === "number"
      ? `<${P}c${at("r", col(c) + (r + 1))}><${P}v>${v}</${P}v></${P}c>` : `<${P}c${at("r", col(c) + (r + 1))}${at("t", "inlineStr")}><${P}is><${P}t>${esc(v)}</${P}t></${P}is></${P}c>`).join("") + `</${P}row>`).join("");
    files[`xl/worksheets/sheet${i + 1}.xml`] = `<?xml version="1.0"?><${P}worksheet><${P}sheetData>${body}</${P}sheetData>` + (s.merges ? `<${P}mergeCells>` + s.merges.map((m) => `<${P}mergeCell${at("ref", m)}/>`).join("") + `</${P}mergeCells>` : "") + `</${P}worksheet>`;
  });
  return zipOf(files);
}
/* The practice vote as a table: [{id, name, q: [[yes, no] for each of the six questions]}] */
function practiceTable() {
  const polls = [], at = new Map();
  for (const line of fs.readFileSync(practice, "utf8").trim().split(/\r?\n/).slice(1)) {
    const [id, q, answer, votes] = line.split(",");
    if (!at.has(id)) { at.set(id, polls.length); polls.push({id, name: "", q: []}); }
    const p = polls[at.get(id)], j = Number(q) - 1;
    p.q[j] = p.q[j] || [NaN, NaN]; p.q[j][answer === "Yes" ? 0 : 1] = Number(votes);
  }
  return polls;
}
/* The practice table back as a results file (questions numbered from 1, answers Yes and No). */
const practiceCsv = (polls, more) => specCsv([].concat(...polls.map((p) => [].concat(...p.q.map((c, j) => ["Yes", "No"].map((answer, o) => Object.assign({poll: p.id}, p.name ? {poll_name: p.name} : {}, {contest: String(j + 1), answer, votes: c[o]}, more ? more(p) : {})))))));
const sumOf = (polls) => polls[0].q.map((_, j) => [0, 1].map((o) => polls.reduce((n, p) => n + p.q[j][o], 0)));

module.exports = {ROOT, SAMPLES, Read, Sniff, Xlsx, Kinds, Checks, Words, KINDS, load, specCsv, corpus, practice, planted, zipOf, xlsxOf, practiceTable, practiceCsv, sumOf};
