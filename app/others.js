/* The other checks, run on one reading and put into plain lines: the neighbour check (rows.js), the totals check (totals.js),
   the voters column (turnout.js) and the run of low rows (runs.js, when the page has it). Each of them was built in the study
   (study/*.py) and carried here with its cut-offs; this file only sets them going on a reading, and words what they found.
   Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Others) and in Node.

     Others.run(reading) -> {table, checks: [check]}
     check: {id, card, ran: bool, why: "" (why it did not run), note: "" (a caution to show with it), checked: how many it looked at,
             marks: [{i, u, id, name, contest, label, text, strict}], polls: how many polls are marked, left: "" (a column left out and why)}
   A mark means: check this against the paper. It says nothing about why. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Words = node ? require("./words.js") : root.Words;
const Study = node ? require("./study.js") : root.Study;
const Rows = node ? require("./rows.js") : root.Rows;
const Totals = node ? require("./totals.js") : root.Totals;
const Turnout = node ? require("./turnout.js") : root.Turnout;
const Runs = node ? require("./runs.js") : root.Runs;
const {t} = Words;
const fin = Number.isFinite, fmt = (n) => Number(n).toLocaleString("en-CA"), round = (x) => fmt(Math.round(x));

const label = (c) => (/^\d+$/.test(c) ? t("more_question", {q: c}) : c);
const optOf = (table, c, j) => (table.contests[c] && table.contests[c].opts[j]) || "";

function result(card, extra) { return Object.assign({id: card.id, card, ran: false, why: "", note: "", checked: 0, marks: [], polls: 0, left: ""}, extra); }
function finish(r) { r.polls = new Set(r.marks.map((m) => m.i)).size; return r; }
/* extra.kind names what the mark is, for programs: exchanged, low, total, run, or the voters column's own four. */
function markOf(reading, table, i, contest, extra) {
  const u = table.units[i], x = reading.units[u] || {};
  return Object.assign({i, u, id: table.ids[i], name: x.name || x.place || "", contest, label: label(contest), strict: false, far: 0}, extra);
}

// ---------- the neighbour check
function neighbours(reading, table, ctx) {
  const two = Rows.twoAnswers(table), out = result(two ? Object.assign({}, Rows.CARD, {limits: Rows.TWO_LIMITS, needs: Rows.CARD.needs.replace(/^A contest with three or more options\. /, "")}) : Rows.CARD);
  if (table.kind === "races") out.note = Rows.RACES_NOTE;
  if (two) out.note = Rows.TWO_NOTE;
  const why = Rows.canRun(table);
  if (why) { out.why = why; return out; }
  const R = ctx.rows || (ctx.rows = Rows.check(table));
  if (!R.ok) { out.why = R.why || ""; return out; }
  out.ran = true; out.checked = R.checked;
  if (table.muniFrom === "order") out.note = (out.note ? out.note + " " : "") + t("more_rows_order");
  if (R.gate && R.gate.on && R.gate.dropped) out.note = (out.note ? out.note + " " : "") + t("more_rows_gate", {n: fmt(R.gate.dropped)});
  for (const m of R.marks) {
    const c = m.c;
    for (const e of m.exchanged || []) {
      out.marks.push(markOf(reading, table, m.i, c, {kind: "exchanged", strict: m.strict, far: Math.max(Math.abs(e.high.z), Math.abs(e.short.z)),
        text: t("more_rows_exchanged", {a: optOf(table, c, e.high.j), va: fmt(e.high.v), ea: round(e.high.e), b: optOf(table, c, e.short.j), vb: fmt(e.short.v), eb: round(e.short.e)})}));
    }
    for (const e of m.empty || []) {
      out.marks.push(markOf(reading, table, m.i, c, {kind: "low", strict: m.strict, far: Math.abs(e.z),
        text: t("more_rows_low", {a: optOf(table, c, e.j), v: fmt(e.v), e: round(e.e)})}));
    }
  }
  return finish(out);
}

// ---------- the totals check
function totalsOf(reading, table, ctx) {
  const out = result(Totals.CARD);
  const why = Totals.canRun(table);
  if (why) { out.why = why; return out; }
  const R = ctx.totals || (ctx.totals = Totals.check(table));
  if (!R.ok) { out.why = R.why || ""; return out; }
  out.ran = true; out.checked = R.checked;
  for (const m of R.marks) out.marks.push(markOf(reading, table, m.i, m.c, {kind: "total", far: Math.abs(m.z), text: t("more_totals", {T: fmt(m.T), want: round(m.want), ref: label(m.ref), refT: fmt(m.refTotal)})}));
  return finish(out);
}

// ---------- the voters column
function voters(reading, table, ctx) {
  const out = result(Turnout.CARD);
  const tn = Turnout.fromReading(reading, {rows: table.units});
  if (!tn) { out.why = t("more_turn_needs"); return out; }
  const R = Turnout.check(Object.assign({}, table, {turnout: tn}));
  if (!R) { out.why = t("more_turn_needs"); return out; }
  out.ran = true; out.checked = R.readPolls;
  if (R.gate.leftOut) { out.left = t("more_turn_gate", {n: fmt(R.gate.over), of: fmt(R.gate.read)}); return out; }
  const seen = new Set();
  for (const l of R.lines) {
    if (!Turnout.PRIMARY.includes(l.mark)) continue;
    const key = l.mark + "|" + l.i + "|" + l.contest;
    if (seen.has(key)) continue;
    seen.add(key);
    const against = R.against[l.contest] || "voters";
    const text = l.mark === "cannot_votes" ? t("more_turn_cannot_votes", {votes: fmt(l.votes), of: against === "voters" ? t("more_turn_voted") : t("more_turn_registered"), n: fmt(against === "voters" ? l.voters : l.registered)})
      : l.mark === "cannot_voters" ? t("more_turn_cannot_voters", {voters: fmt(l.voters), registered: fmt(l.registered)})
      : l.mark === "votes_far" ? t("more_turn_votes_far", {votes: fmt(l.votes), of: against === "voters" ? t("more_turn_voted") : t("more_turn_registered"), n: fmt(against === "voters" ? l.voters : l.registered), want: round(l.expected)})
      : t("more_turn_voters_far", {voters: fmt(l.voters), registered: fmt(l.registered), want: round(l.expected)});
    out.marks.push(markOf(reading, table, l.i, l.contest, {kind: l.mark, far: fin(l.z) ? Math.abs(l.z) : Infinity, text}));
  }
  return finish(out);
}

// ---------- the run of low rows
function runsOf(reading, table, ctx) {
  const out = result(Runs.CARD);
  const why = Runs.canRun(table);
  if (why) { out.why = why; return out; }
  if (!ctx.rows) ctx.rows = Rows.check(table);
  if (!ctx.totals && !Totals.canRun(table)) ctx.totals = Totals.check(table);
  const R = Runs.check(table, {rows: ctx.rows, totals: ctx.totals});
  if (!R.ok) { out.why = R.why || ""; return out; }
  out.ran = true; out.checked = R.pollsRead;
  for (const m of R.marks) {
    const run = R.runs[m.run], k = run.polls.indexOf(m.i);
    out.marks.push(markOf(reading, table, m.i, m.c, {kind: "run", strict: m.strict, far: m.short,
      text: t("more_runs", {a: m.option, n: m.n, v: fmt(run.v[k]), e: round(run.e[k])}) + (m.totalShort === true ? " " + t("more_runs_total") : "")}));
  }
  return finish(out);
}

/* Furthest first; the marks with no distance (a count that cannot be) come first of all. */
function order(marks) { return marks.map((m, k) => [m, k]).sort((p, q) => (q[0].far - p[0].far) || (p[1] - q[1])).map((p) => p[0]); }

function run(reading) {
  const out = {table: null, checks: []};
  let table;
  try { table = Study.fromReading(reading); } catch (e) { table = {kind: null, why: e.message}; }
  out.table = table;
  const cards = [[Rows, neighbours], [Totals, totalsOf], [Runs, runsOf], [Turnout, voters]], ctx = {};
  for (const [mod, f] of cards) {
    let r;
    if (!table.kind) r = result(mod.CARD, {why: table.why || t("more_no_kind")});
    else { try { r = f(reading, table, ctx); } catch (e) { r = result(mod.CARD, {why: t("more_error", {message: e.message})}); } }
    r.marks = order(r.marks);
    out.checks.push(r);
  }
  return out;
}

/* Every mark of every check, as rows for a CSV. */
function csv(results, ctx) {
  const cols = [t("more_csv_check"), t("more_csv_poll"), t("more_csv_name"), t("more_csv_contest"), t("more_csv_what"), t("more_csv_file"), t("more_csv_print"), t("more_csv_version")];
  const rows = [];
  for (const c of results.checks) for (const m of c.marks) rows.push([c.card.title, m.id, m.name, m.label, m.text, ctx.file, ctx.print, ctx.version]);
  return {cols, rows};
}

const api = {run, csv, neighbours, totalsOf, voters};
if (node) module.exports = api; else root.Others = api;
})(typeof window !== "undefined" ? window : globalThis);
