/* Reading a results file. SNIFFTEST reads one kind of file: the CSV of docs/INPUT.md, one row for each answer at each poll.
   Text goes in; a "reading" comes out: the polls and the contests. A file that breaks a rule of docs/INPUT.md is turned away with a
   Problem that names the rule, the columns and the first rows; nothing is guessed. Another layout is turned into this one by a
   bridge (bridges/), outside the page. Nothing here draws on screen and nothing reaches the network. Works in a browser
   (window.Read) and in Node. */
(function (root) {
"use strict";
const fin = Number.isFinite;
const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
const norm = (s) => clean(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[_\-./\\:()\[\]#]+/g, " ").replace(/\s+/g, " ").trim();
/* The two answers, affirmative first. The first of a pair that the file uses becomes "the first option". */
const PAIRS = [["yes", "no"], ["oui", "non"], ["ja", "nein"], ["ja", "nee"], ["tak", "nie"], ["si", "no"], ["sim", "nao"], ["igen", "nem"], ["for", "against"], ["pour", "contre"], ["agree", "disagree"],
  ["approve", "reject"], ["accept", "reject"], ["approved", "rejected"], ["apruebo", "rechazo"], ["in favour", "against"], ["in favor", "against"], ["in favour", "opposed"], ["in favor", "opposed"], ["support", "oppose"],
  ["pro", "contra"], ["pentru", "contra"], ["da", "nu"], ["da", "ne"], ["ano", "ne"], ["taip", "ne"], ["ja", "ne"], ["jah", "ei"], ["kylla", "ei"], ["ja", "nej"], ["voor", "tegen"], ["fur", "gegen"], ["dafur", "dagegen"],
  ["favor", "contra"], ["a favor", "en contra"], ["a favor", "contra"], ["favorevoli", "contrari"], ["evet", "hayir"], ["evet", "hayır"], ["y", "n"], ["repealed", "maintained"], ["levy yes", "levy no"], ["nai", "ochi"], ["ναι", "οχι"], ["за", "против"], ["да", "нет"], ["да", "не"], ["так", "ні"], ["tak", "ni"],
  ["za", "protiv"], ["za", "proti"], ["igen", "nem"], ["是", "否"], ["同意", "不同意"], ["찬성", "반대"], ["賛成", "反対"], ["oo", "hindi"], ["sea", "chan eil"], ["ta", "nil"],
  ["first", "second"], ["option1", "option2"], ["option 1", "option 2"], ["opt1", "opt2"]];
/* Answer words that say nothing about a question ("first", "option 1"): they count as answers only when they end a header ("Q1 first"),
   never when they start one, where they are part of a name ("first vote - CDU"). */
const GENERIC_WORDS = new Set(["first", "second", "option1", "option2", "option 1", "option 2", "opt1", "opt2"]);
const OPT_WORDS = [...new Set(PAIRS.flat())].sort((a, b) => b.length - a.length);
const FIRST_WORDS = new Set(PAIRS.map((p) => p[0])), SECOND_WORDS = new Set(PAIRS.map((p) => p[1]));

/* A file the page turns away: code is the rule broken (words.js has "err_" + code); info names the columns, rows and values. */
class Problem extends Error { constructor(code, info) { super(code); this.info = info || {}; } }

// ---------- the columns of docs/INPUT.md
const NEEDED = ["poll", "contest", "answer", "votes"];
const PER_POLL = ["poll_name", "type", "place", "area", "district", "ballot", "registered", "lat", "lon"];
const PER_CONTEST = ["voters", "valid", "rejected"];
const COLUMNS = NEEDED.concat(PER_POLL, PER_CONTEST, ["kind"]);
const WHOLE = new Set(["votes", "registered", "voters", "valid", "rejected"]), DEGREES = new Set(["lat", "lon"]);
const KINDS = ["questions", "lists", "races", "rounds", "two_votes", "contests"];
const SHOW = 5;      // rows named in a refusal

/* bytes -> text. UTF-8 only; a byte-order mark is dropped. */
function decode(bytes) {
  const b = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  if ((b[0] === 0xff && b[1] === 0xfe) || (b[0] === 0xfe && b[1] === 0xff)) throw new Problem("not_utf8", {row: 1, enc: "UTF-16"});
  try { const text = new TextDecoder("utf-8", {fatal: true}).decode(b); return text.charCodeAt(0) === 0xfeff ? text.slice(1) : text; }
  catch (e) {
    const loose = new TextDecoder("utf-8").decode(b), at = loose.indexOf("\ufffd");
    let row = 1; for (let i = 0; i < at; i++) if (loose.charCodeAt(i) === 10) row++;
    throw new Problem("not_utf8", {row});
  }
}

/* text -> rows, one at a time: each(cells, row) with row the file's line number where the row starts (the header is row 1).
   RFC 4180: comma, quoted cells may hold commas, quotation marks (doubled) and line breaks. A blank line is skipped. */
function eachRow(text, each) {
  const n = text.length;
  let i = 0, line = 1;
  while (i < n) {
    const start = line, cells = [];
    let cell = "", blank = true;
    for (;;) {
      if (i >= n) { cells.push(cell); break; }
      let ch = text[i];
      if (ch === '"' && cell === "") {
        i++; blank = false;
        for (;;) {
          if (i >= n) throw new Problem("open_quote", {rows: [start]});
          ch = text[i];
          if (ch === '"') { if (text[i + 1] === '"') { cell += '"'; i += 2; continue; } i++; break; }
          if (ch === "\n") line++;
          cell += ch; i++;
        }
        ch = text[i];
        if (i < n && ch !== "," && ch !== "\n" && ch !== "\r") throw new Problem("stray_quote", {rows: [start]});
        continue;
      }
      if (ch === ",") { cells.push(cell); cell = ""; blank = false; i++; continue; }
      if (ch === "\n" || ch === "\r") { cells.push(cell); i += ch === "\r" && text[i + 1] === "\n" ? 2 : 1; line++; break; }
      if (ch === '"') throw new Problem("stray_quote", {rows: [start]});
      if (ch !== " " && ch !== "\t") blank = false;
      cell += ch; i++;
    }
    if (blank && cells.length === 1 && cells[0].trim() === "") continue;
    each(cells, start);
  }
}

const wholeOf = (s) => (s === "" ? NaN : /^\d+$/.test(s) ? Number(s) : null);
const degreesOf = (s) => (s === "" ? NaN : /^-?\d+(\.\d+)?$/.test(s) ? Number(s) : null);

/* -> {units, contests, leftOut, sheetsLeftOut, sheetsRead, notReported, labels, facts, doubts, layout, columns, sure}
   units: [{id, name, place, type, district, area, ballot, lat, lon, electors, cast, rejected, row}]
   contests: [{label, options, two, why, counts: Float64Array(U * options), valid, rejected, cast: Float64Array(U)}] */
function read(text, name) {
  if (typeof text !== "string") text = decode(text);
  if (!text.trim()) throw new Problem("empty");
  // the header
  let head = null;
  const firstLine = text.slice(0, Math.max(0, text.indexOf("\n")) || text.length);
  const at = {}, problems = [], problem = (code, info) => {
    let p = problems.find((x) => x.code === code && x.key === info.key);
    if (!p) { p = {code, key: info.key, info: Object.assign({}, info, {rows: []})}; problems.push(p); }
    if (p.info.rows.length < SHOW) p.info.rows.push(info.row);
    p.n = (p.n || 0) + 1;
  };
  const units = [], uIndex = new Map(), contests = [], cIndex = new Map(), seen = new Map(), kinds = new Set();
  const cells = [], pc = [], sample = [];       // [u, c, o, votes]; [u, c, voters, rejected]; the first rows, as they are in the file
  let rows = 0;
  eachRow(text, (row, r) => {
    if (!head) {
      head = row.map((h) => h.trim().toLowerCase());
      if (head.length === 1 && /[;\t|]/.test(firstLine)) throw new Problem("not_commas", {sep: firstLine.includes(";") ? ";" : firstLine.includes("\t") ? "tab" : "|"});
      const blankCol = head.findIndex((h) => h === "");
      if (blankCol >= 0) throw new Problem("blank_column", {col: blankCol + 1});
      const twice = head.filter((h, k) => head.indexOf(h) !== k);
      if (twice.length) throw new Problem("repeat_column", {cols: [...new Set(twice)]});
      const unknown = head.filter((h) => !COLUMNS.includes(h));
      if (unknown.length) throw new Problem("unknown_columns", {cols: unknown});
      const missing = NEEDED.filter((h) => !head.includes(h));
      if (missing.length) throw new Problem("missing_columns", {cols: missing});
      head.forEach((h, k) => { at[h] = k; });
      return;
    }
    rows++;
    if (sample.length < 8) sample.push(row);
    if (row.length !== head.length) { problem("cell_count", {key: "", row: r, want: head.length, got: row.length}); return; }
    const get = (h) => (at[h] === undefined ? "" : row[at[h]].trim());
    const id = get("poll"), label = get("contest"), answer = get("answer");
    if (id === "") { problem("blank_cell", {key: "poll", col: "poll", row: r}); return; }
    if (label === "") { problem("blank_cell", {key: "contest", col: "contest", row: r}); return; }
    if (answer === "") { problem("blank_cell", {key: "answer", col: "answer", row: r}); return; }
    const val = {};
    for (const h of head) {
      if (!WHOLE.has(h) && !DEGREES.has(h)) continue;
      const v = (WHOLE.has(h) ? wholeOf : degreesOf)(get(h));
      if (v === null) { problem("not_number", {key: h, col: h, row: r, value: get(h).slice(0, 40)}); return; }
      val[h] = v;
    }
    if (at.kind !== undefined) kinds.add(get("kind"));
    // the poll, and its own columns, the same on every row of it
    let u = uIndex.get(id);
    const own = {name: get("poll_name"), type: get("type"), place: get("place"), area: get("area"), district: get("district"), ballot: get("ballot"),
      electors: at.registered === undefined ? NaN : val.registered, lat: at.lat === undefined ? NaN : val.lat, lon: at.lon === undefined ? NaN : val.lon};
    if (u === undefined) { u = units.length; uIndex.set(id, u); units.push(Object.assign({id, row: r}, own)); }
    else {
      const x = units[u];
      for (const [k, h] of [["name", "poll_name"], ["type", "type"], ["place", "place"], ["area", "area"], ["district", "district"], ["ballot", "ballot"], ["electors", "registered"], ["lat", "lat"], ["lon", "lon"]]) {
        if (at[h] === undefined) continue;
        const a = x[k], b = own[k];
        if (!(a === b || (typeof a === "number" && a !== a && b !== b))) { problem("poll_differs", {key: h, col: h, poll: id, row: r, first: x.row}); return; }
      }
    }
    // the contest and the answer
    let c = cIndex.get(label);
    if (c === undefined) { c = contests.length; cIndex.set(label, c); contests.push({label, options: [], optIndex: new Map()}); }
    const C = contests[c];
    let o = C.optIndex.get(answer);
    if (o === undefined) { o = C.options.length; C.optIndex.set(answer, o); C.options.push(answer); }
    const key = u + "\u0000" + c + "\u0000" + o;
    if (seen.has(key)) { problem("repeat_row", {key: "", row: r, first: seen.get(key)}); return; }
    seen.set(key, r);
    cells.push([u, c, o, val.votes]);
    if (at.voters !== undefined || at.valid !== undefined || at.rejected !== undefined) pc.push([u, c, r, {cast: at.voters === undefined ? NaN : val.voters, valid: at.valid === undefined ? NaN : val.valid, rejected: at.rejected === undefined ? NaN : val.rejected}]);
  });
  if (!head) throw new Problem("empty");
  if (problems.length) { const p = problems[0]; throw new Problem(p.code, Object.assign(p.info, {n: p.n})); }
  if (!rows) throw new Problem("no_rows");
  if (kinds.size > 1) throw new Problem("kind_differs", {values: [...kinds].slice(0, SHOW)});
  const declared = kinds.size ? [...kinds][0] : "";
  if (declared !== "" && !KINDS.includes(declared)) throw new Problem("unknown_kind", {values: [declared]});
  // contests as arrays
  const U = units.length;
  for (const C of contests) { const n = C.options.length; C.counts = new Float64Array(U * n).fill(NaN); C.valid = new Float64Array(U).fill(NaN); C.rejected = new Float64Array(U).fill(NaN); C.cast = new Float64Array(U).fill(NaN); }
  for (const [u, c, o, v] of cells) contests[c].counts[u * contests[c].options.length + o] = v;
  const pcSeen = new Map();
  const same = (x, y) => x === y || (x !== x && y !== y), colOf = {cast: "voters", valid: "valid", rejected: "rejected"};
  for (const [u, c, r, got] of pc) {
    const k = u + "\u0000" + c, C = contests[c];
    if (pcSeen.has(k)) {
      for (const f of ["cast", "valid", "rejected"]) if (!same(C[f][u], got[f])) throw new Problem("poll_differs", {col: colOf[f], poll: units[u].id, rows: [r], first: pcSeen.get(k)});
      continue;
    }
    pcSeen.set(k, r); C.cast[u] = got.cast; C.valid[u] = got.valid; C.rejected[u] = got.rejected;
  }
  // a poll's ballots cast and rejected, where every contest at it gives the same number
  for (let u = 0; u < U; u++) {
    // only where every contest at the poll gives the figure, and all give the same one: a contest with none of its own never borrows another's
    const at = (C) => { const n = C.options.length; for (let o = 0; o < n; o++) if (fin(C.counts[u * n + o])) return true; return false; };
    const one = (arr) => { let v = NaN; for (const C of contests) { if (!at(C)) continue; const x = C[arr][u]; if (!fin(x) || (fin(v) && v !== x)) return NaN; v = x; } return v; };
    units[u].cast = one("cast"); units[u].rejected = one("rejected");
    // the district shown on the cards and fitted by: the district, or else the ballot area (a riding)
    if (!units[u].district && units[u].ballot) units[u].district = units[u].ballot;
  }
  // which contests are a choice between two
  const kept = contests.filter((C) => C.options.length > 0);
  for (const C of kept) { C.two = C.options.length === 2; C.why = C.two ? "" : C.options.length === 1 ? "one_option" : "many_options"; delete C.optIndex; }
  // Yes/No questions with two-name races beside them (a ballot with two propositions and a race for attorney general): the question check
  // reads the questions; the races are still in the reading for the other checks.
  {
    const isQ = (C) => { const a = sideOf(C.options[0]), b = sideOf(C.options[1]); return a >= 0 && b >= 0 && a !== b; };
    const tw = kept.filter((C) => C.two), qs = tw.filter(isQ);
    if (qs.length && qs.length < tw.length) for (const C of tw) if (!isQ(C)) { C.two = false; C.why = "names_beside_questions"; }
  }
  // the same two answers on every question? then put them the same way round everywhere
  const two = kept.filter((C) => C.two);
  let labels = null;
  if (two.length) {
    const names = (C) => C.options.map(norm).sort().join("\u0000"), a = names(two[0]);
    if (two.every((C) => names(C) === a)) {
      let first = two[0].options[0], second = two[0].options[1];
      if (SECOND_WORDS.has(norm(first)) && FIRST_WORDS.has(norm(second))) [first, second] = [second, first];
      for (const C of two) if (norm(C.options[0]) !== norm(first)) { const n = C.counts.length / 2; for (let u = 0; u < n; u++) { const t = C.counts[u * 2]; C.counts[u * 2] = C.counts[u * 2 + 1]; C.counts[u * 2 + 1] = t; } C.options = [first, second]; }
      labels = [first, second];
    }
  }
  // polls with nothing in them yet
  const notReported = [];
  for (let u = 0; u < U; u++) {
    let any = false, sum = 0;
    for (const C of kept) { const n = C.options.length; for (let o = 0; o < n; o++) { const v = C.counts[u * n + o]; if (fin(v)) { any = true; sum += v; } } }
    units[u].reported = any && sum > 0;
    if (!units[u].reported) notReported.push({u, why: any ? "all_zero" : "blank"});
  }
  const doubts = [];
  if (!kept.length) doubts.push("no_contests");
  if (kept.some((C) => C.options.length === 1)) doubts.push("one_option");
  const totals = kept.map((C) => { const n = C.options.length, t = new Array(n).fill(0); for (let u = 0; u < U; u++) for (let o = 0; o < n; o++) { const v = C.counts[u * n + o]; if (fin(v)) t[o] += v; } return t; });
  const facts = {polls: U, pollRows: rows, contests: kept.length, twoWay: two.length, leftOut: 0, dupRows: 0, fracCells: 0, textCells: 0, negCells: 0, voteCells: cells.length, totals, strayQuotes: 0, extraCells: 0, totalNamed: [], parts: [], decimalSheets: 0,
    hasPlace: units.some((x) => x.place), hasType: new Set(units.map((x) => x.type)).size > 1, hasDistrict: units.some((x) => x.district), hasArea: units.some((x) => x.area), hasBallot: units.some((x) => x.ballot),
    hasPosition: units.some((x) => fin(x.lat) && fin(x.lon)), hasCast: kept.some((C) => C.cast.some(fin)), hasElectors: units.some((x) => fin(x.electors))};
  // the page's own word for a kind of vote: a race in each district is read as party lists, with its ballot areas (study.js fromReading)
  // races (one contest per district, several names in each) are checked as party lists, district by district; a file that says races but
  // whose contests all have two names is the page's "races", two-name contests, which it has not been tested on
  const asLists = declared === "races" && kept.some((C) => C.options.length > 2);
  const layout = {v: 2, shape: "spec", kind: declared === "races" ? (asLists ? "lists" : "races") : declared || null, declared: declared || null};
  return {units, contests: kept, leftOut: [], sheetsLeftOut: [], sheetsRead: [name || "results"], notReported, labels, facts, doubts, layout, columns: {head: head.slice(), sample}, sure: doubts.length === 0 && two.length >= 1};
}

/* The rows the check reads, from a reading: one for each two-way contest at each poll that has reported. */
function engineRows(reading) {
  const rows = [];
  reading.contests.forEach((C) => {
    if (!C.two) return;
    for (let u = 0; u < reading.units.length; u++) {
      const a = C.counts[u * 2], b = C.counts[u * 2 + 1];
      if (!fin(a) || !fin(b) || a < 0 || b < 0 || !Number.isInteger(a) || !Number.isInteger(b)) continue;
      const x = reading.units[u];
      // A voting place is its district and its name together: two halls with the same name in two districts are two places.
      const place = x.place && x.district ? x.district + "|" + x.place.toUpperCase() : x.place;
      rows.push({unit: x.id, name: x.name || x.place, place, type: x.type, lat: x.lat, lon: x.lon, q: C.label, o1: a, o2: b, valid: C.valid[u]});
    }
  });
  return rows;
}

/* Which side of a two-way question is this answer? 0 for Yes, For, Oui..., 1 for No, Against, Non..., -1 for a word the page does not know. */
const sideOf = (name) => { const n = norm(name); return FIRST_WORDS.has(n) ? 0 : SECOND_WORDS.has(n) ? 1 : -1; };

// every rule a file can break, as Problem codes: words.js has "err_" + each
const CODES = ["not_utf8", "open_quote", "stray_quote", "empty", "not_commas", "blank_column", "repeat_column", "unknown_columns", "missing_columns",
  "cell_count", "blank_cell", "not_number", "repeat_row", "no_rows", "kind_differs", "unknown_kind", "poll_differs"];
const api = {read, decode, eachRow, engineRows, sideOf, norm, clean, Problem, PAIRS, COLUMNS, NEEDED, KINDS, CODES};
if (typeof module !== "undefined" && module.exports) module.exports = api; else root.Read = api;
})(typeof window !== "undefined" ? window : globalThis);
