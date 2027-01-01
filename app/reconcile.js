/* Two copies of one set of results, set side by side, and every difference named.
   Ported from study/reconcile_sov.py (name_pair, name_seq, three, itself, and the "line up by name, then class" loop of main()).
   The study read two California PDFs as layout text; that reading is not part of the page. What is here is the part that
   names a difference, and it reads two page readings (Read.apply) in place of two PDFs: polls are matched by id, contests
   by label, answers by name (the same matching as Checks.compare, which is left as it is).

   For each poll's figures in one contest, and for each poll's whole row of figures, the two copies are called:
     same | exchanged | exchanged, nearly | one figure differs | both differ (two figures) | several differ | not compared | differs, not lined up
   plus one name the study never needed, because its rows were never blank: "blank in one copy".
   Rules are the study's, unchanged: name_pair for the two answers of one question, name_seq (Python's difflib matcher,
   ported below with its tie-breaks) for a row of any length.

   What the study measured with this: nothing was planted. The study set California's Statement of Vote against the
   Supplement to it for 31 elections (1998 to 2024) and named what it found. In November 2002 it found 30 of the 406 state-measure
   rows differing (27 both figures, 2 exchanged, 1 exchanged nearly; 28 of the 30 in whole counties), and in November 2006,
   3 of 754 (one figure each). Those are real differences between two documents of one office; whether each is a correction or a
   slip is not something the two documents can say. There is therefore no catch-rate table for this check: a catch rate needs
   planted slips and the study planted none here. The page's own planted test (tests/node/reconcile.test.js) shows only that a
   slip put into a copy is named, with the class it should have.

   Not on the page yet: `three` (who stands alone among a statement, a totals line and the districts added up) and `itself`
   (what the rest of a supplement's block says). The page's readings drop total rows (Read.markTotals) with only their text,
   not their numbers, and "polls that add up to the published totals" is another check; so nothing feeds these two. They are
   pure functions with tests, ready for a file whose totals are kept.
   Works in a browser (window.Reconcile) and in Node. Load after read.js. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Read = node ? require("./read.js") : root.Read;
const fin = Number.isFinite;

// ---------- Python's difflib.SequenceMatcher(None, a, b, autojunk=False), the parts name_seq uses
/* The longest block both rows share, the earliest in a and then the earliest in b among equals, found the way difflib finds it;
   then the blocks left and right of it, the same way. With nothing marked as junk, difflib's "extend the block" steps cannot add anything. */
function matchingBlocks(a, b) {
  const la = a.length, lb = b.length, b2j = new Map();
  for (let j = 0; j < lb; j++) { let l = b2j.get(b[j]); if (!l) b2j.set(b[j], l = []); l.push(j); }
  const longest = (alo, ahi, blo, bhi) => {
    let besti = alo, bestj = blo, bestsize = 0, j2len = new Map();
    for (let i = alo; i < ahi; i++) {
      const next = new Map(), js = b2j.get(a[i]);
      if (js) for (const j of js) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) || 0) + 1;
        next.set(j, k);
        if (k > bestsize) { besti = i - k + 1; bestj = j - k + 1; bestsize = k; }
      }
      j2len = next;
    }
    return [besti, bestj, bestsize];
  };
  const queue = [[0, la, 0, lb]], found = [];
  while (queue.length) {
    const [alo, ahi, blo, bhi] = queue.pop(), m = longest(alo, ahi, blo, bhi), [i, j, k] = m;
    if (k) {
      found.push(m);
      if (alo < i && blo < j) queue.push([alo, i, blo, j]);
      if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
    }
  }
  found.sort((p, q) => p[0] - q[0] || p[1] - q[1] || p[2] - q[2]);
  const out = [];
  let i1 = 0, j1 = 0, k1 = 0;
  for (const [i2, j2, k2] of found) {
    if (i1 + k1 === i2 && j1 + k1 === j2) k1 += k2;
    else { if (k1) out.push([i1, j1, k1]); i1 = i2; j1 = j2; k1 = k2; }
  }
  if (k1) out.push([i1, j1, k1]);
  out.push([la, lb, 0]);
  return out;
}
/* -> [[tag, i1, i2, j1, j2]] with tag "replace" | "delete" | "insert" | "equal" */
function opcodes(a, b) {
  const out = [];
  let i = 0, j = 0;
  for (const [ai, bj, size] of matchingBlocks(a, b)) {
    let tag = "";
    if (i < ai && j < bj) tag = "replace"; else if (i < ai) tag = "delete"; else if (j < bj) tag = "insert";
    if (tag) out.push([tag, i, ai, j, bj]);
    i = ai + size; j = bj + size;
    if (size) out.push(["equal", ai, i, bj, j]);
  }
  return out;
}
function ratio(a, b) {
  const t = a.length + b.length;
  if (!t) return 1;
  let m = 0;
  for (const x of matchingBlocks(a, b)) m += x[2];
  return 2 * m / t;
}

// ---------- the names
const same2 = (x, y) => x.length === y.length && x.every((v, i) => v === y[i]);
/* a, b: the two figures (first answer, second answer) of one question in each copy. */
function namePair(a, b) {
  if (a[0] === b[0] && a[1] === b[1]) return "same";
  if (a[0] === b[1] && a[1] === b[0] && a[0] !== a[1]) return "exchanged";
  const gap = Math.abs(a[0] - a[1]);
  if (gap > 0 && Math.abs(a[0] - b[1]) + Math.abs(a[1] - b[0]) < 0.1 * gap && Math.abs(a[0] - b[0]) > 0.5 * gap) return "exchanged, nearly";   // each is close to the other's, and far from its own
  return (a[0] === b[0]) !== (a[1] === b[1]) ? "one figure differs" : "both differ";
}
/* a: the first copy's numbers for one row, b: the second copy's. -> {kind, diffs: [[a, b, position in b]]} */
function nameSeq(a, b) {
  if (same2(a, b)) return {kind: "same", diffs: []};
  const diffs = [];
  for (const [tag, i1, i2, j1, j2] of opcodes(a, b)) {
    if (tag !== "replace") continue;
    if (i2 - i1 !== j2 - j1) return {kind: "not compared", diffs: []};
    for (let k = 0; k < i2 - i1; k++) diffs.push([a[i1 + k], b[j1 + k], j1 + k]);
  }
  if (!diffs.length) {
    const sa = a.slice().sort((p, q) => p - q), sb = b.slice().sort((p, q) => p - q);
    if (same2(sa, sb)) return {kind: "exchanged", diffs: []};                                 // same numbers, different places
    return {kind: Math.min(a.length, b.length) >= 2 && ratio(a, b) > 0.8 ? "same" : "not compared", diffs: []};
  }
  if (diffs.length === 2 && diffs[0][0] === diffs[1][1] && diffs[0][1] === diffs[1][0]) return {kind: "exchanged", diffs};
  return {kind: diffs.length === 1 ? "one figure differs" : "several differ", diffs};
}
/* What main() does to a contest row after name_seq: a "not compared" row whose second-copy numbers are not all in the first copy's row
   is called "differs, not lined up" (read it by hand). */
function nameRow(a, b) {
  const r = nameSeq(a, b);
  if (r.kind === "not compared") { const sa = new Set(a); if (!b.every((x) => sa.has(x))) r.kind = "differs, not lined up"; }
  return r;
}
/* Who stands alone among the Statement (s), the Supplement's totals line (t) and its districts added up (p).
   Each is an array of figures (p may be null: no districts to add). */
function three(s, t, p) {
  if (p == null) return "no districts to add";
  const st = same2(s, t), sp = same2(s, p), tp = same2(t, p);
  if (st && tp) return "all agree";
  if (tp) return "statement alone";
  if (sp) return "totals line alone";
  return st ? "districts alone" : "all three differ";
}
/* pairs: [[statement figure, totals-line figure, column in the block]] for the figures that differ.
   blk: {unapp, multi, dist (or null), other: [row, ...]} the Supplement's own rows for that county. What do they say? */
function itself(pairs, blk) {
  if (blk == null) return "no block read";
  const extras = [blk.unapp.map((u, j) => u + blk.multi[j]), blk.unapp, blk.multi];
  for (const e of extras) {
    if (pairs.some(([, , j]) => e[j]) && pairs.every(([a, b, j]) => a === b + e[j])) return "its own extra rows make up the difference";
    if (blk.dist != null && pairs.some(([, , j]) => e[j]) && pairs.every(([a, , j]) => a === blk.dist[j] + e[j])) return "its own extra rows make up the difference";
  }
  if (blk.dist != null && pairs.every(([a, , j]) => a === blk.dist[j])) return "its districts add to the Statement's figure";
  if (blk.other && blk.other.length && pairs.every(([a, , j]) => blk.other.some((o) => o[j] === a))) return "another district line carries the Statement's figure";
  return "nothing in it carries the Statement's figure";
}

// ---------- words
const num = (n) => { const [i, f] = String(n).split("."); return i.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (f ? "." + f : ""); };
const signed = (d) => (d > 0 ? "+" : d < 0 ? "-" : "") + num(Math.abs(d));
const FIRST = "in the first file", SECOND = "in the second file";
function plainChange(kind, names, a, b, diffs) {
  const one = (d) => `${names[d[2]]}: ${num(d[0])} ${FIRST}, ${num(d[1])} ${SECOND} (${signed(d[1] - d[0])})`;
  switch (kind) {
    case "same": return same2(a, b) ? "The same in both files."
      : "The figures are not equal, but they match once a figure at one end is skipped, as when a column is added. Check against the paper.";
    case "exchanged":
      if (a.length === 2 && diffs.length === 2) return `The two figures are each other's: ${names[0]} ${num(a[0])} and ${names[1]} ${num(a[1])} ${FIRST}; ${names[0]} ${num(b[0])} and ${names[1]} ${num(b[1])} ${SECOND}.`;
      if (diffs.length === 2) return `${names[diffs[0][2]]} and ${names[diffs[1][2]]} hold each other's figures (${num(diffs[0][0])} and ${num(diffs[1][0])} ${FIRST}).`;
      return "The same numbers are in both files, in different places.";
    case "exchanged, nearly": return `Each figure is close to the other's and far from its own: ${names[0]} ${num(a[0])} ${FIRST}, ${num(b[0])} ${SECOND}; ${names[1]} ${num(a[1])} ${FIRST}, ${num(b[1])} ${SECOND}.`;
    case "one figure differs": return diffs.length ? one(diffs[0]) : `${names[0]} ${num(a[0])} ${FIRST}, ${num(b[0])} ${SECOND}; ${names[1]} ${num(a[1])} ${FIRST}, ${num(b[1])} ${SECOND}.`;
    case "both differ": return `Both figures differ: ${names[0]} ${num(a[0])} ${FIRST}, ${num(b[0])} ${SECOND}; ${names[1]} ${num(a[1])} ${FIRST}, ${num(b[1])} ${SECOND}.`;
    case "several differ": return diffs.slice(0, 3).map(one).join("; ") + (diffs.length > 3 ? `; and ${diffs.length - 3} more.` : ".");
    case "not compared": return "The two rows hold the same kind of numbers but do not line up, so they were not compared figure by figure. Check against the paper.";
    case "differs, not lined up": return "The rows do not line up, and the second file has numbers the first does not. Read them by hand against the paper.";
    default: return "";
  }
}

// ---------- matching the two copies: polls by id, contests by label, answers by name (as Checks.compare does)
function align(A, B) {
  const ua = new Map(A.units.map((x, i) => [x.id, i])), ub = new Map(B.units.map((x, i) => [x.id, i]));
  const cb = new Map(B.contests.map((c) => [Read.norm(c.label), c]));
  const onlyA = [], onlyB = [], contestsOnlyA = [], contestsOnlyB = [], renamed = [], namesDiffer = [], pairs = [], contests = [];
  for (const x of A.units) if (!ub.has(x.id)) onlyA.push({unit: x.id, name: x.name});
  for (const x of B.units) if (!ua.has(x.id)) onlyB.push({unit: x.id, name: x.name});
  for (const [id, u] of ua) { const v = ub.get(id); if (v != null) pairs.push([u, v]); }
  const seenB = new Set();
  for (const C of A.contests) {
    const D = cb.get(Read.norm(C.label));
    if (!D) { contestsOnlyA.push(C.label); continue; }
    seenB.add(D);
    const od = new Map(D.options.map((o, i) => [Read.norm(o), i]));
    if (C.options.some((name) => !od.has(Read.norm(name)))) {
      const sa = C.options.map(Read.sideOf), sb = D.options.map(Read.sideOf);
      const sides = C.options.length === 2 && D.options.length === 2 && sa[0] + sa[1] === 1 && sb[0] + sb[1] === 1;
      if (sides) { od.clear(); C.options.forEach((name, o) => od.set(Read.norm(name), sb.indexOf(sa[o]))); if (!renamed.length) renamed.push({a: C.options.slice(), b: sa.map((k) => D.options[sb.indexOf(k)])}); }
      else namesDiffer.push({contest: C.label, a: C.options.slice(), b: D.options.slice()});
    }
    const map = C.options.map((name) => { const p = od.get(Read.norm(name)); return p == null ? -1 : p; });   // an answer the other file does not have is said in words, not as emptied numbers
    contests.push({C, D, map, at: map.map((p, o) => o).filter((o) => map[o] >= 0)});
  }
  for (const D of B.contests) if (!seenB.has(D)) contestsOnlyB.push(D.label);
  return {pairs, contests, onlyA, onlyB, contestsOnlyA, contestsOnlyB, renamed, namesDiffer};
}

// ---------- the two copies side by side
/* -> {rows, polls, counts, pollCounts, compared, onlyA, onlyB, contestsOnlyA, contestsOnlyB, renamed, namesDiffer}
   rows: one for each poll and contest that is not the same, in the first file's order:
         {unit, name, contest, kind, plain, scope, options: [names], a: [figures], b: [figures], diffs: [{option, a, b}], blanks: [{option, a, b}]}
   polls: one for each poll that is not the same in every contest, named on its whole row of figures (every contest's figures, end to end):
         {unit, name, kind, plain, scope, contests: how many differ, of: how many compared, a, b, where: [{contest, option}]}
   counts / pollCounts: how many (poll, contest) rows / polls got each name, "same" included.
   scope (the study's rule for measures, "whole county"): a poll that differs in at least max(2, 60%) of the contests compared is "whole poll";
         otherwise "this row only".
   Figures blank in one file: a number the second file has emptied is a difference ("blank in one copy"); a blank the second file has filled
   in is not one, as in Checks.compare ("numbers that were blank and are now filled are not changes"); both are listed in the row's blanks. */
function compare(A, B) {
  const m = align(A, B), out = {rows: [], polls: [], counts: {}, pollCounts: {}, compared: {polls: m.pairs.length, contests: m.contests.length, rows: 0}};
  for (const k of ["onlyA", "onlyB", "contestsOnlyA", "contestsOnlyB", "renamed", "namesDiffer"]) out[k] = m[k];
  const bump = (o, k) => { o[k] = (o[k] || 0) + 1; };
  const cells = m.contests, nq = cells.length;
  for (const [u, v] of m.pairs) {
    // a quick look: for each contest, 0 = nothing there, 1 = the same, 2 = a difference
    const status = new Uint8Array(nq);
    let any = false, seenAny = false;
    for (let k = 0; k < nq; k++) {
      const {C, D, map, at} = cells[k], n = C.options.length, w = D.options.length;
      let diff = false, seen = false;
      for (const o of at) {
        const a = C.counts[u * n + o], b = D.counts[v * w + map[o]];
        if (a === b) { if (fin(a)) seen = true; continue; }
        if (fin(a)) { seen = true; diff = true; break; }       // different, or emptied
        if (fin(b)) seen = true;                                // filled in: not a difference
      }
      status[k] = diff ? 2 : seen ? 1 : 0;
      if (diff) any = true;
      if (seen) seenAny = true;
    }
    if (!any) {
      for (let k = 0; k < nq; k++) if (status[k] === 1) { out.compared.rows++; bump(out.counts, "same"); }
      if (seenAny) bump(out.pollCounts, "same");
      continue;
    }
    // this poll has a difference: name each contest's row, then the poll's whole row
    const flatA = [], flatB = [], flatAt = [], rowsHere = [];
    for (let k = 0; k < nq; k++) {
      const {C, D, map, at} = cells[k], n = C.options.length, w = D.options.length;
      const a = [], b = [], names = [], blanks = [];
      for (const o of at) {
        const x = C.counts[u * n + o], y = D.counts[v * w + map[o]];
        if (fin(x) && fin(y)) { a.push(x); b.push(y); names.push(C.options[o]); flatA.push(x); flatB.push(y); flatAt.push({contest: C.label, option: C.options[o]}); }
        else if (fin(x) || fin(y)) blanks.push({option: C.options[o], a: fin(x) ? x : null, b: fin(y) ? y : null});
      }
      if (status[k] === 1) { out.compared.rows++; bump(out.counts, "same"); continue; }
      if (status[k] === 0) continue;
      let kind, diffs;
      if (!a.length) { kind = "blank in one copy"; diffs = []; }
      else if (a.length === 2 && at.length === 2 && !blanks.length) {
        kind = namePair(a, b);
        diffs = kind === "exchanged" ? [[a[0], b[0], 0], [a[1], b[1], 1]] : kind === "one figure differs" || kind === "both differ" ? [0, 1].filter((z) => a[z] !== b[z]).map((z) => [a[z], b[z], z]) : [];
      } else { const r = nameRow(a, b); kind = r.kind; diffs = r.diffs; }
      if (kind === "same" && same2(a, b)) kind = "blank in one copy";        // the figures that are there agree; one the second file has emptied is what differs
      // (a row the study's rule calls "same" while its figures are not equal stays "same", is listed, and says so in words: see plainChange)
      const plain = ((kind === "blank in one copy" ? "" : plainChange(kind, names, a, b, diffs) + " ") + (blanks.length ? blankWords(blanks) : "")).trim();
      out.compared.rows++; bump(out.counts, kind);
      rowsHere.push({unit: A.units[u].id, name: A.units[u].name, contest: C.label, kind, plain, scope: "", options: names, a, b,
        diffs: diffs.map((d) => ({option: names[d[2]], a: d[0], b: d[1]})), blanks});
    }
    const whole = rowsHere.length >= Math.max(2, 0.6 * nq);
    for (const r of rowsHere) r.scope = whole ? "whole poll" : "this row only";
    out.rows.push(...rowsHere);
    // the poll's whole row: one contest's figures only is that contest's row; more is named as one long row, as the study names a county's row
    let pk, pd = [], names = flatAt.map((x) => (nq > 1 ? x.contest + ": " : "") + x.option);
    if (rowsHere.length === 1 && rowsHere[0].a.length === flatA.length) { pk = rowsHere[0].kind; pd = rowsHere[0].diffs.map((d) => [d.a, d.b, rowsHere[0].options.indexOf(d.option)]); }
    else if (flatA.length) { const r = nameRow(flatA, flatB); pk = r.kind; pd = r.diffs; }
    else pk = "blank in one copy";
    if (pk === "same" && same2(flatA, flatB)) pk = "blank in one copy";
    bump(out.pollCounts, pk);
    const many = rowsHere.length > 1, plain = pk === "blank in one copy" ? rowsHere.map((r) => r.plain).join(" ")
      : many ? `Differs in ${rowsHere.length} of ${nq} contests. Read as one row of figures, end to end, it is named "${pk}".` : plainChange(pk, names, flatA, flatB, pd);
    out.polls.push({unit: A.units[u].id, name: A.units[u].name, kind: pk, plain,
      scope: whole ? "whole poll" : "this row only", contests: rowsHere.length, of: nq, a: flatA, b: flatB, where: flatAt});
  }
  return out;
}
function blankWords(blanks) {
  const e = blanks.filter((x) => x.b === null), f = blanks.filter((x) => x.a === null);
  return (e.length ? `${e.length === 1 ? "One figure is" : e.length + " figures are"} blank in the second file (${e.slice(0, 3).map((x) => x.option + " " + num(x.a)).join(", ")} ${FIRST}). ` : "")
    + (f.length ? `${f.length === 1 ? "One figure is" : f.length + " figures are"} blank in the first file and filled in the second.` : "");
}

const CARD = {
  id: "reconcile",
  title: "Two copies of the same results, side by side",
  number: "A poll's row of figures in one file against the same poll's row in the other file.",
  why: "Two versions of one count should agree. A difference is either a correction or a slip, and only the paper says which.",
  means: "Check these two rows against the paper. The mark names how they differ: the figures swapped places, one figure differs, several differ, or the rows do not line up.",
  limits: [
    "It cannot say which copy is right. It only names the difference.",
    "A poll, contest or answer found in only one file is listed, not compared.",
    "It needs two copies of the same results, with the same poll numbers and the same question names."
  ],
  needs: "Two files of the same vote, read the same way, with matching poll numbers and question names."
};

const api = {compare, align, namePair, nameSeq, nameRow, three, itself, opcodes, matchingBlocks, ratio, plainChange, CARD};
if (node) module.exports = api; else root.Reconcile = api;
})(typeof window !== "undefined" ? window : globalThis);
