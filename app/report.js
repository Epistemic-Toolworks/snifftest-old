"use strict";
/* The words for one mark; the summary at the top of the page; the closed technical part at its foot;
   the CSV of every mark; and Print. */

const signed = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + fmt(Math.abs(n));

/* The two numbers expected for a count: its expected share of the ballots the count has in the file, and the rest. The same
   for every kind of mark, so the pair is where the tick stands on the count's bar on its card, and the card's "expected 71%"
   is the first of the two over their sum. (A count that looks one digit off used to get its pair on the total with the digit
   changed: two numbers the page shows nowhere, and more ballots than the file has. Its "if 4 were 40" numbers are in the
   line of the same row, as under the bar on the card.) */
function expectedOf(r) { const n = r.a + r.b, a = Math.round(r.pred * n); return {a, b: n - a}; }
/* The one line that goes with a mark: what it looks like, in the numbers the check holds for that kind and no others. */
function markLine(m) {
  const r = m.r, T = S.T;
  if (m.kind === "row") {
    // the rule in engine.js: questions far from expected, with the questions that could not be checked, are more than half of the poll's questions
    let q = 0, far = 0, scored = 0;
    for (let k = 0; k < T.Q; k++) { if (T.valid[m.u * T.Q + k] >= Sniff.MIN_N && Number.isFinite(T.arr[m.u * T.Q + k])) q++; const x = S.byPoll[m.u][k]; if (x) { scored++; if (x.far) far++; } }
    const un = Math.max(0, q - scored);
    return t(un ? "ml_row_un" : "ml_row", {far: fmt(far), q: fmt(q), un: fmt(un)});
  }
  if (r.general && r.side) return t("ml_side", {a: r.side[0], b: r.side[1]});
  const f = r.found;
  if (f === "swapped") return t("ml_swapped", {a: fmt(r.b), b: fmt(r.a)});
  if (f === "one_digit") return t("ml_one_digit", {from: fmt(r.fix.from), to: fmt(r.fix.to), a: fmt(r.fix.which === "first" ? r.fix.to : r.a), b: fmt(r.fix.which === "second" ? r.fix.to : r.b)});
  if (f === "same_numbers") return t("ml_same_numbers", {q: qshort(r.fix.same_as)});
  if (f === "total_off") return t(r.general ? "ml_total_off_g" : "ml_total_off", {n: fmt(r.general ? r.tot : r.n), usual: fmt(Math.round(r.vmed))});
  if (f === "between_areas") return t("ml_between_areas", {n: r.fix.other_areas, num: fmt(r.fix.other_areas)});
  const e = expectedOf(r);
  return t("ml_unexplained", {a: fmt(e.a), b: fmt(e.b)});
}

// ---------- the summary: the headline in one of three states that cannot be taken for one another, then the file at a glance
//            in pictures and numbers: would it change who wins, what was checked, the marks by kind and question, the totals as read
const markedPolls = () => S.nmark.filter(Boolean).length;
/* The number on a poll's card: its place among the marked polls, the furthest from expected first, starting at 1. The card, the
   pictures, the stepper, the CSV and the printed report all show this number. Nothing for a poll with no mark. */
const Sum_nums = new WeakMap();
function cardNumber(u) {
  const R = S.R;
  if (!R) return null;
  let m = Sum_nums.get(R);
  if (!m) { m = new Map(); for (const r of R.marked) if (!m.has(r.u)) m.set(r.u, m.size + 1); Sum_nums.set(R, m); }
  return m.get(u) || null;
}
/* Is this poll marked, within the page's filter? (The map's rings and the tiles' borders ask.) */
const sumOn = (u) => !!S.nmark[u] && (!S.filter || S.byPoll[u].some((r) => r && r.far && picOn(r)));
/* The polls to check within the page's filter, the furthest first: what the stepper walks and the cards show. With no filter
   that is card order (1, 2, 3…). Under a filter a poll stands where the furthest of its counts that the filter keeps puts it,
   which is the order of the list beside the pictures.
   -> [{u, j: the poll's furthest marked count that the filter keeps}] */
function sumList() {
  const f = S.filter, key = f ? f.kind + "|" + f.question : "";
  if (S.sumL && S.sumL.R === S.R && S.sumL.key === key) return S.sumL.list;
  const seen = new Set(), list = [];
  if (S.R) for (const r of S.R.marked) if (!seen.has(r.u) && picOn(r)) { seen.add(r.u); list.push({u: r.u, j: r.j}); }
  S.sumL = {R: S.R, key, list};
  return list;
}
/* A question's name where there is little room: in the bar, in the filter's chip and in the list of questions above the cards.
   For the other kinds of vote it is the pair's two names, as over the pair's column in the grid of marks, after the name of
   their contest where the file has pairs from more than one. */
const sumQWords = (j, n) => { const T = S.T; if (!T.K) return qshort(j); const lone = T.pairs.every((p) => p.c === T.pairs[0].c); return (lone ? "" : T.K.contests[T.pairs[j].c].label + ": ") + picCut(optName(j, 0), n || 19) + W.sum_and + picCut(optName(j, 1), n || 19); };
/* What the page's filter keeps, in the page's own words: "Looks swapped · Q3". */
const sumFilterWords = () => { const f = S.filter; return f ? [f.kind ? W["k_" + f.kind] : null, f.question != null ? sumQWords(f.question) : null].filter(Boolean).join(" · ") : ""; };
/* A click on the grid of marks: that cell, row or column becomes the page's filter; a second click on it shows every mark again. */
function sumPick(kind, q) { const f = S.filter; Page.setFilter(f && f.kind === kind && f.question === q ? null : {kind, question: q}); }
/* The stepper: the next poll (d = 1) or the one before (d = -1), the furthest first, within the filter. */
function sumStep(d) {
  const L = sumList(), i = L.findIndex((p) => p.u === S.pin), k = i < 0 ? (d > 0 ? 0 : L.length - 1) : Math.max(0, Math.min(L.length - 1, i + d));
  if (L.length && k !== i) Page.setFocus(L[k].u, L[k].j, {scroll: true});
}
/* The grid of marks shows which of its cells, rows or columns is the page's filter. */
function sumGridPaint() {
  const f = S.filter;
  for (const b of document.querySelectorAll(".sum-grid button")) {
    const on = !!f && (b.dataset.kind || null) === f.kind && (b.dataset.q != null ? Number(b.dataset.q) : null) === f.question;
    b.classList.toggle("on", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  }
}
/* The stepper and the filter, in the bar: the way to the poll before and the next one (card order, within the filter), the poll
   in focus with the number on its card, a way to let it go; and, while the page shows only some of the marks, which ones. */
function sumBar() {
  const slot = $("bar-focus");
  if (!slot) return;
  const on = S.view === "page" && !!S.T, L = on ? sumList() : [], u = on && S.pin >= 0 && S.pin < S.T.U ? S.pin : -1, had = slot.contains(document.activeElement) ? document.activeElement.id : "";
  slot.hidden = !(on && (S.marks.length || u >= 0));
  slot.replaceChildren();
  if (!slot.hidden) {
    const i = L.findIndex((p) => p.u === u), num = u >= 0 ? cardNumber(u) : null, j = u >= 0 ? picQOf(u) : -1, r = j >= 0 ? S.byPoll[u][j] : null, step = el("div", {class: "sum-step"});
    if (L.length) add(step, el("button", {class: "small", id: "step-prev", disabled: i === 0, onclick: () => sumStep(-1)}, "‹ " + W.sum_prev),
      el("span", {class: "sum-at", id: "step-at"}, i >= 0 ? t("sum_step", {i: fmt(i + 1), n: fmt(L.length)}) : tn("head_polls", L.length)),
      el("button", {class: "small", id: "step-next", disabled: i === L.length - 1, onclick: () => sumStep(1)}, W.sum_next + " ›"));
    if (u >= 0) add(step, el("button", {class: "sum-who", id: "step-open", title: W.map_open, onclick: () => openPoll(u, j >= 0 ? j : null)}, num != null ? el("span", {class: "card-num"}, num) : null, el("b", {}, S.T.names[u]), r && r.far ? el("span", {class: "id"}, sumQWords(j) + " · " + W["k_" + r.kind]) : null),
      el("button", {class: "small sum-x", id: "step-clear", "aria-label": W.sum_step_clear, title: W.sum_step_clear, onclick: () => Page.setFocus(-1)}, "✕"));
    add(slot, el("div", {class: "sum-focus"}, step, S.filter ? el("div", {class: "sum-chip", id: "filter-chip"}, W.sum_showing + " ", el("b", {}, sumFilterWords()),
      el("button", {class: "link", id: "filter-clear", onclick: () => Page.setFilter(null)}, W.sum_show_all)) : null));
    // the keyboard stays on the button that was pressed (or, where that one has reached its end, on the other)
    const b = had && $(had) && !$(had).disabled ? $(had) : had === "step-next" ? $("step-prev") : had === "step-prev" ? $("step-next") : null;
    if (b) b.focus({preventScroll: true});
  }
  setBarHeight();
}
/* After a step: where the cards are what is on screen, the card of the poll in focus is kept in sight. */
function sumSee(u) {
  const box = $("cards"), c = box && u >= 0 ? box.querySelector(`.card[data-u="${u}"]`) : null, mid = window.innerHeight / 2;
  const at = (name) => { const h = Page.host(name); if (!h || h.hidden) return false; const r = h.getBoundingClientRect(); return r.top < mid && r.bottom > mid; };
  if (c) { const r = box.getBoundingClientRect(); if (r.top < mid && r.bottom > mid) return c.scrollIntoView({block: "nearest"}); }
  // A step always shows its poll. Where the window shows neither the map, nor the cards, nor the card beside the pictures (the
  // top of the page, or its foot), the pictures are brought up, with the poll's card beside them.
  if (u < 0 || !Page.has("pictures") || at("map") || at("polls") || sumCardSeen()) return;
  const h = Page.host("pictures"), top = h ? h.getBoundingClientRect().top : 0;
  if (h && !(at("pictures") && top <= barHeight() + 12)) Page.go("pictures");
}
/* Can the card beside the pictures be seen: its top, with the poll's name, and all of it or a good part of a tall one? Then that
   is the card of the poll in focus, and no second one is put beside the pointer. What is in sight is what is left of the card
   inside the window, under the bar, and inside every box that cuts it off (the column it stands in scrolls by itself); and
   nothing may lie over it (the map over the whole screen, a poll open over the page). */
function sumCardSeen() {
  const box = $("pic-focus"), c = box ? box.firstElementChild : null;
  if (!c || !box.offsetParent || S.mapBig) return false;
  const r = c.getBoundingClientRect();
  let top = Math.max(r.top, barHeight()), bottom = Math.min(r.bottom, window.innerHeight), left = Math.max(r.left, 0), right = Math.min(r.right, window.innerWidth);
  for (let p = c.parentElement; p && p !== document.body; p = p.parentElement) {
    const s = getComputedStyle(p);
    if (s.overflowX === "visible" && s.overflowY === "visible") continue;
    const q = p.getBoundingClientRect();
    top = Math.max(top, q.top); bottom = Math.min(bottom, q.bottom); left = Math.max(left, q.left); right = Math.min(right, q.right);
  }
  if (r.top < top - 6 || bottom - top < Math.min(r.height, 140) || right - left < 0.6 * r.width) return false;
  const over = document.elementFromPoint((left + right) / 2, top + Math.min(40, (bottom - top) / 2));
  return !!over && c.contains(over);
}
/* Left and right step the poll in focus, wherever the page is, unless something that uses those keys itself has the keyboard
   (a box to type in, a list, a slider, a picture or the map) or a poll is open over the page. */
function sumKeys(e) {
  if ((e.key !== "ArrowLeft" && e.key !== "ArrowRight") || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || S.view !== "page" || !S.marks.length) return;
  const a = e.target;
  if ((a && (/^(INPUT|SELECT|TEXTAREA|CANVAS)$/.test(a.tagName) || a.isContentEditable)) || document.querySelector("dialog[open]")) return;
  e.preventDefault();
  sumStep(e.key === "ArrowRight" ? 1 : -1);
}
if (typeof document !== "undefined") document.addEventListener("keydown", sumKeys);

/* "Would it change who wins?" What each total would be if every count that looks swapped were swapped (S.effect; no other
   kind of mark is in it). One line, with no count of its own: the grid of marks holds the counts. And a drawn row for a question
   whose share crosses 50% or goes more than a quarter of the way there: where it is in the file, an arrow to where it would
   be, and a rule at 50% with its name on it. */
/* into: where the answer in words goes (the box of the headline, on the page); without it the answer leads this part. -> the part, or null where it holds nothing */
function sumWins(into) {
  const E = S.effect, n = E ? E.swapped : 0;
  if (!n) return null;
  const box = el("div", {class: "sum-win"}), p1 = (x) => (100 * x).toFixed(1) + "%";
  if (S.T.K) {      // elections: who has the most votes in each contest, over the whole file and in each district it names
    const w = E.general.where;
    add(into || box, el("p", {class: "sum-winline"}, el("b", {}, W.sum_win_h), " ", w.length ? t("sum_win_el_yes", {n: w.length, num: fmt(w.length)}) : W.sum_win_no, " ", w.length ? W.sum_win_el_other : W.sum_win_el_same));
    add(box,
      ...w.slice(0, 3).map((x) => el("p", {class: "sum-flip"}, x.contest + " · " + (x.district || W.rev_first_whole) + ": ", el("b", {}, x.before + " → " + x.after))),
      w.length > 3 ? el("p", {class: "note"}, t("sum_win_more", {n: fmt(w.length - 3)})) : null);
    return box.firstChild ? box : null;
  }
  const qs = E.questions.filter((q) => q.swapped && q.first + q.second > 0).map((q) => { const all = q.first + q.second, from = q.first / all, to = (q.first + q.net / 2) / all; return {j: q.j, flips: q.flips, from, to, move: Math.abs(to - from)}; }).sort((a, b) => b.move - a.move);
  if (!qs.length) return null;
  const flips = qs.filter((x) => x.flips), drawn = qs.filter((x) => x.flips || x.move > 0.25 * Math.abs(x.from - 0.5)).slice(0, 3);
  add(into || box, el("p", {class: "sum-winline"}, el("b", {}, W.sum_win_h), " ", flips.length ? t("sum_win_yes", {list: flips.map((x) => qshort(x.j)).join(", ")}) : W.sum_win_no));
  // every row is centred on 50% and on one scale, which reaches a little past the dot that sits furthest from 50%; the rule at 50% is drawn over the arrow and under the dot
  const span = 1.4 * Math.max(0.002, ...drawn.map((x) => Math.max(Math.abs(x.from - 0.5), Math.abs(x.to - 0.5))));
  drawn.forEach((x, i) => {
    const at = (s) => 50 + 50 * (s - 0.5) / span, lo = at(Math.min(x.from, x.to)), hi = at(Math.max(x.from, x.to));
    add(box, el("div", {class: "sum-move" + (i ? "" : " sum-move1"), "data-q": S.T.questions[x.j]}, el("span", {class: "sum-move-q", title: qname(x.j)}, qshort(x.j)),
      el("span", {class: "sum-track"}, el("i", {class: "sum-arrow" + (x.to < x.from ? " sum-back" : ""), style: `left:${lo.toFixed(1)}%;width:${(hi - lo).toFixed(1)}%`}), el("i", {class: "sum-mid"}), el("i", {class: "sum-now", style: `left:${at(x.from).toFixed(1)}%`}), i ? null : el("i", {class: "sum-midname"}, pct(0.5))),
      el("span", {class: "sum-move-n"}, p1(x.from) + " → " + p1(x.to))));
  });
  if (drawn.length) add(box, el("p", {class: "sum-movekey"}, el("span", {}, el("i", {class: "sum-now"}), W.pic_col_file), el("span", {}, el("i", {class: "sum-arrow"}), W.card_swapped_row)));
  return box.firstChild ? box : null;
}
/* "What was checked": every count in the file in one bar, the checked ones first, then (after a gap) the ones that were not.
   The heading gives the number checked, which is the headline's "out of N checked", and where some were not, out of how many.
   A segment too thin to see is written under the bar, not drawn. */
function sumChecked() {
  const n = S.verdict.numbers;
  if (!n) return null;
  const parts = [["seen", n.seen, W.sum_chk_seen], ["unseen", n.unseen, W.sum_chk_unseen, W.sum_chk_unseen_why], ["small", n.small, W.sum_chk_small], ["not", n.notChecked, W.sum_chk_not]].filter((p) => p[1] > 0), all = parts.reduce((s, p) => s + p[1], 0), done = n.seen + n.unseen;
  if (!all) return null;
  const off = (k) => (k === "small" || k === "not" ? " sum-off" : "");
  return el("div", {class: "sum-chk"}, el("h3", {}, W.sum_chk_h, " · ", done < all ? t("sum_chk_of", {n: fmt(done), all: fmt(all)}) : tn("count", all)),
    el("div", {class: "sum-bar", "aria-hidden": "true"}, ...parts.filter((p) => p[1] / all >= 0.01).map(([k, x]) => el("i", {class: "sum-" + k + off(k), style: `flex-grow:${x}`}))),
    el("ul", {class: "sum-key"}, ...parts.map(([k, x, words, why]) => el("li", {"data-part": k}, el("i", {class: "sum-sw sum-" + k}), el("span", {}, words, " ", el("b", {}, fmt(x)), why ? " (" + why + ")" : null)))));
}
/* The marks, by what they look like (down) and by question (across): the number in each cell on a grey bar that grows from the
   cell's left edge and is scaled to the largest cell, totals in bold. At most 10 questions have a column: all of them where the file has no more than that, otherwise the 10
   (8 where the names are long) with the most marks; the rest share one column. live: a cell, a row's name and a column's name each set the page's filter. */
function sumGrid(live) {
  const {T, R} = S, kinds = KINDS.filter((k) => R.kinds[k]), per = new Map(), cell = new Map(), all = R.marked.length;
  for (const r of R.marked) { per.set(r.j, (per.get(r.j) || 0) + 1); const k = r.kind + "|" + r.j; cell.set(k, (cell.get(k) || 0) + 1); }
  // names too long to sit side by side ("superior court …"), or more than 4 pairs of names, are written up the page, and fewer of them get a column
  const longest = Math.max(0, ...(T.Q <= 10 ? [...Array(T.Q).keys()] : [...per.keys()]).map((j) => qshort(j).length)), nCols = Math.min(10, T.Q <= 10 ? T.Q : per.size);
  const tall = T.K ? per.size > 4 : longest > 6 && longest * nCols > 44, most10 = tall ? 8 : 10;
  const cols = (T.Q <= 10 ? [...Array(T.Q).keys()] : [...per.keys()].sort((a, b) => per.get(b) - per.get(a) || a - b).slice(0, most10)).sort((a, b) => a - b), shown = new Set(cols);
  const restOf = (k) => R.marked.reduce((s, r) => s + (!shown.has(r.j) && (!k || r.kind === k) ? 1 : 0), 0), rest = restOf(), restQ = [...per.keys()].filter((j) => !shown.has(j)).length;
  const most = Math.max(1, ...cell.values(), ...(rest ? kinds.map(restOf) : [])), wide = (x) => `--w:${(100 * x / most).toFixed(1)}%`;
  const hit = (cls, kind, q, title, style, ...kids) => (live ? el("button", {class: cls, "data-kind": kind, "data-q": q, title, style, "aria-pressed": "false", onclick: () => sumPick(kind, q)}, ...kids) : el("span", {class: cls, style}, ...kids));
  const colName = (j) => (T.K ? (tall ? el("span", {}, picCut(optName(j, 0), 19), el("br"), picCut(optName(j, 1), 19)) : [el("span", {}, picCut(optName(j, 0), 28)), el("span", {}, picCut(optName(j, 1), 28))]) : el("span", {}, picCut(qshort(j), tall ? 34 : 22)));
  // contests whose names begin differently ("Candidate vote: ", "Party vote: ") each stand over their own columns
  const runs = [];
  if (picHead().two) for (const j of cols) { const s = qshort(j), h = s.slice(0, s.indexOf(": ")); if (runs.length && runs[runs.length - 1][0] === h) runs[runs.length - 1][1]++; else runs.push([h, 1]); }
  // the grid is as wide as the room it has, every question's column the same width, so the bars in the cells can be told apart;
  // a question with no mark has a column and a name, and nothing to click
  const grid = el("table", {class: "sum-grid" + (T.K ? " sum-pairs" : "") + (tall ? " sum-tall" : ""), style: `--sum-cols:${cols.length + (rest ? 1 : 0)}`},
    el("colgroup", {}, el("col", {class: "sum-c0"}), ...cols.map(() => el("col", {class: "sum-cq"})), rest ? el("col", {class: "sum-cq"}) : null, el("col", {class: "sum-ct"})),
    el("thead", {}, runs.length > 1 ? el("tr", {class: "sum-over"}, el("td", {}), ...runs.map(([h, n]) => el("th", {scope: "colgroup", colspan: n, title: h}, el("span", {}, h))), el("td", {colspan: rest ? 2 : 1})) : null, el("tr", {}, el("td", {}), ...cols.map((j) => el("th", {scope: "col", title: qname(j)}, per.get(j) ? hit("sum-col", null, j, qname(j), null, colName(j)) : el("span", {class: "sum-col"}, colName(j)))), rest ? el("th", {scope: "col", class: "sum-rest"}, t("sum_other_q", {n: restQ, num: fmt(restQ)})) : null, el("th", {scope: "col", class: "sum-tt"}, W.sum_total))),
    el("tbody", {}, ...kinds.map((k) => el("tr", {"data-kind": k, onclick: live ? (e) => { if (!e.target.closest("button")) sumPick(k, null); } : null}, el("th", {scope: "row"}, hit("sum-row", k, null, W["kt_" + k] || null, null, el("i", {class: "card-ring" + (k === "swapped" ? " card-full" : "")}), W["k_" + k])),
      ...cols.map((j) => { const x = cell.get(k + "|" + j) || 0; return el("td", {}, x ? hit("sum-cell", k, j, W["k_" + k] + " · " + qname(j), wide(x), fmt(x)) : null); }),
      rest ? el("td", {class: "sum-rest"}, restOf(k) ? el("span", {class: "sum-cell", style: wide(restOf(k))}, fmt(restOf(k))) : null) : null, el("td", {class: "sum-tt"}, fmt(R.kinds[k]))))),
    el("tfoot", {}, el("tr", {}, el("th", {scope: "row"}, W.sum_total), ...cols.map((j) => el("td", {}, per.get(j) ? fmt(per.get(j)) : null)), rest ? el("td", {class: "sum-rest"}, fmt(rest)) : null, el("td", {class: "sum-tt"}, fmt(all)))));
  grid._view = {kinds, cols, rest, all, cells: [...cell.values()].reduce((s, x) => s + x, 0)};
  /* Does the grid hold what the check holds? Its cells, with the column the other questions share, add up to every mark. */
  grid._check = () => { const bad = [], sum = [...grid.querySelectorAll("tbody .sum-cell")].reduce((s, b) => s + Number(b.textContent.replace(/\D/g, "")), 0); if (sum !== all) bad.push(`marks ${all}, in the cells ${sum}`); return bad; };
  return el("div", {class: "sum-marks"}, el("h3", {}, W.sum_grid_h), live ? el("p", {class: "sum-hint onscreen"}, W.sum_grid_hint) : null, el("div", {class: "wide"}, grid));
}
/* "Totals as read": what the reader added up for each question over the polls it read (the same sums as under "How it was read"),
   for a person to hold against their own. Questions: one two-colour bar each, the first answer on the left as on every card,
   12 at most. Elections: each contest's names with their votes, the most votes first. */
function sumTotals(live) {
  const moreWords = (n) => t(live ? "sum_tot_more" : "sum_tot_more_paper", {n, num: fmt(n)});      // paper has no "How it was read" to send the reader to
  const rd = S.reading, tot = rd.facts.totals, two = S.T.K ? [] : rd.contests.map((C, i) => ({C, t: tot[i]})).filter((x) => x.C.two), box = el("div", {class: "sum-tot"}, el("h3", {}, W.sum_tot_h));
  if (two.length) {
    const part = two.slice(0, 12), short = (C) => (isNumQ(C.label) ? t("q_short", {q: C.label}) : C.label), rows = [];
    let ends = "", nw = 1, lw = 1;
    for (const {C, t: x} of part) {
      if (C.options.join("\u0000") !== ends) { ends = C.options.join("\u0000"); rows.push(el("div", {class: "card-row card-endsrow"}, el("span", {class: "card-ends"}, el("span", {class: "card-e1", title: C.options[0]}, el("i", {class: "card-sw card-f"}), el("b", {}, C.options[0])), el("span", {class: "card-e2", title: C.options[1]}, el("b", {}, C.options[1]), el("i", {class: "card-sw card-s"}))))); }
      const row = barRow(short(C), x[0], x[1], {title: qnameOf(C.label)});
      row.dataset.q = C.label; rows.push(row);
      nw = Math.max(nw, cardLen(x[0]), cardLen(x[1])); lw = Math.max(lw, short(C).length);
    }
    add(box, el("div", {class: "card-rows", style: `--card-lw:calc(${Math.min(lw, 20) + 0.5}ch + 0.4rem);--card-nw:calc(${nw}ch + 0.4rem)`}, rows),
      two.length > part.length ? el("p", {class: "note"}, moreWords(two.length - part.length)) : null);
    return box;
  }
  const list = rd.contests.map((C, i) => ({C, t: tot[i]})).filter((x) => x.t && x.t.some((n) => n > 0)), part = list.slice(0, 3), each = part.length > 1 ? 4 : 8;
  if (!list.length) return null;
  for (const {C, t: x} of part) {
    const order = x.map((n, k) => [n, C.options[k]]).sort((a, b) => b[0] - a[0]), top = Math.max(1, order[0][0]), cut = order.length === each + 1 ? each + 1 : each;      // never "and 1 more name": that one is shown
    add(box, list.length > 1 ? el("p", {class: "sum-contest"}, C.label) : null, el("div", {class: "sum-names", "data-contest": C.label}, ...order.slice(0, cut).map(([n, name]) => [el("span", {class: "sum-name", title: name}, name), el("span", {class: "sum-nbar"}, el("i", {style: `width:${(100 * n / top).toFixed(1)}%`})), el("b", {}, fmt(n))])),
      order.length > cut ? el("p", {class: "note"}, t("sum_tot_names", {n: order.length - cut, num: fmt(order.length - cut)})) : null);
  }
  if (list.length > part.length) add(box, el("p", {class: "note"}, moreWords(list.length - part.length)));
  return box;
}
/* Problems in the file itself (numbers that do not add up, empty polls, the same poll twice), each with its count; the rows
   behind a count open under it on the page and are listed, a few, on paper. -> the part, or null where the file has none */
function sumSound(live) {
  const snd = S.sound;
  if (!snd || snd.clean) return null;
  const detail = (it, x) => (it.key === "gaps" ? t("sound_detail_gap", {poll: x.name || x.unit, q: qnameOf(x.contest)}) : it.key === "over_electors" ? t("sound_detail_poll", {poll: x.name || x.unit, sum: fmt(x.sum), stated: fmt(x.stated)}) : x.contest != null ? t("sound_detail", {poll: x.name || x.unit, q: qnameOf(x.contest), sum: fmt(x.sum), stated: fmt(x.stated)}) : (x.name || x.unit) + (x.unit && !namedBy(x.name, x.unit) ? " (" + String(x.unit).split("|").join(" · ") + ")" : ""));
  return el("section", {class: "sum-sound", id: live ? "sound" : null}, el("h3", {}, W.sound_h),
    el("table", {class: "soundlist"}, el("tbody", {}, ...snd.items.map((it) => el("tr", {"data-sound": it.key}, el("td", {class: "num"}, el("b", {}, fmt(it.n))), el("td", {}, W["sound_" + it.key][it.n === 1 ? 0 : 1],
      live && it.list.length ? el("details", {}, el("summary", {}, W.read_show_rows), el("ul", {}, ...it.list.slice(0, 60).map((x) => el("li", {}, detail(it, x))), it.n > 60 ? el("li", {}, t("sound_more", {n: fmt(it.n - 60)})) : null))
        : it.list.length ? el("ul", {class: "soundpaper"}, ...it.list.slice(0, 8).map((x) => el("li", {}, detail(it, x))), it.n > 8 ? el("li", {}, t("sound_more", {n: fmt(it.n - 8)})) : null) : null))))),
    live && snd.items.some((it) => it.list.length) ? el("p", {class: "onscreen"}, el("button", {class: "small", id: "sound-save", onclick: () => saveFile(baseName() + "_file_problems.csv", toCSV([W.sound_h, W.csv_poll, W.csv_name, W.csv_question, W.sound_col_sum, W.sound_col_stated],
      snd.items.flatMap((it) => it.list.map((x) => [W["sound_" + it.key][1], x.unit || "", x.name || "", x.contest != null ? qnameOf(x.contest) : "", x.sum != null ? x.sum : "", x.stated != null ? x.stated : ""]))))}, W.sound_save)) : null);
}
SECTIONS.summary = {
  name: () => W.sec_summary,
  /* Draws into any host. Only the copy on the page (the host #sec-summary) carries ids and things to click; a copy drawn anywhere
     else (the printed report's) is the same numbers and pictures, standing still. */
  draw(host) {
    const v = S.verdict, R = S.R, marks = S.marks, state = !v.marks || !R ? "not" : marks.length ? "marks" : "none", live = host.id === "sec-summary", id = (name) => (live ? name : null);
    const head = el("div", {class: "headline", id: id("headline"), "data-state": state});
    if (partWords()) add(head, el("p", {class: "provisional", id: id("head-part")}, partWords()));
    // "out of N checked": N is the counts the check gave a distance to at this marking line (S.R.counts), not every number in the file
    if (state !== "not") add(head, el("p", {class: "big"}, el("b", {id: id("head-n")}, tn("head_polls", state === "marks" ? markedPolls() : 0)), " ", el("span", {class: "small", id: id("head-counts")}, t("head_counts", {n: marks.length, num: fmt(marks.length), of: fmt(R.counts.length)}))),
      el("p", {id: id("head-means")}, state === "marks" ? W.mark_means : W.head_none));
    else {
      const w = v.why[0];
      add(head, el("p", {class: "big"}, el("b", {id: id("head-n")}, W.head_not)), el("p", {id: id("head-why")}, w ? t("not_" + w.key, {n: fmt(w.n || 0), need: w.need, least: w.least || 3, waiting: fmt(w.waiting || 0)}) : W.not_kind_untested));
    }
    { const nb = v.numbers, allN = nb ? nb.seen + nb.unseen + nb.small + nb.notChecked : 0;
      if (state !== "not" && nb && allN && nb.seen < 0.25 * allN) add(head, el("p", {id: id("head-blind")}, el("b", {}, t("head_blind", {seen: fmt(nb.seen), all: fmt(allN)})))); }
    if (farWords() && state !== "not") add(head, el("p", {id: id("far-note")}, el("b", {}, farWords())));
    // the other checks (morepage.js) are run once the headline is on screen; their count goes in under it when they have one
    if (live && typeof Others !== "undefined") { const slot = el("p", {id: "head-more", hidden: true}); add(head, slot);
      setTimeout(() => { try { const n = moreCount(); if (n && slot.isConnected) { slot.replaceChildren(el("a", {href: "#sec-more", onclick: (e) => { e.preventDefault(); Page.go("more"); }}, t("more_head_line", {n, num: fmt(n)}))); slot.hidden = false; } } catch (e) { console.error(e); } }, 0); }
    // On the page the summary is the headline and the grid of marks, so the pictures start on the first screen; the totals, what
    // was checked and the file's own problems are the section "The file", further down. Paper has them all here.
    const left = el("div", {class: "sum-left"}, head, state !== "not" ? [sumWins(live ? head : null), live ? null : sumChecked()] : null), right = el("div", {class: "sum-right"}, state === "marks" ? sumGrid(live) : null, live && state === "marks" ? null : sumTotals(live));
    if (!live) add(left, sumSound(false));
    add(host, el("h2", {class: "sr"}, W.sec_summary), el("div", {class: "sum" + (right.firstChild ? "" : " sum-one")}, left, right.firstChild ? right : null));
    if (live) sumGridPaint();
  },
};

// ---------- the file itself: its totals as read, how much of it was checked, and its own problems
SECTIONS.file = {
  name: () => W.sec_file,
  has: () => (!!S.verdict.marks && !!S.R) || !!(S.sound && !S.sound.clean),
  reserve: () => 60 + Math.max(60 + 22 * Math.min(12, S.reading.contests.length), S.sound && !S.sound.clean ? 60 + 48 * S.sound.items.length : 0, 150),
  draw(host) {
    const state = !S.verdict.marks || !S.R ? "not" : S.marks.length ? "marks" : "none";
    add(host, el("h2", {}, W.sec_file), el("div", {class: "sum sum-file"}, state === "marks" ? sumTotals(true) : null, state !== "not" ? sumChecked() : null, sumSound(true)));
  },
};

// ---------- at the foot of the page, closed: how the check works, in numbers
SECTIONS.how = {
  draw(host) {
    const v = S.verdict, T = S.T, R = S.R, marks = S.marks, general = !!(T && T.K), snd = S.sound;
    const box = el("details", {class: "how", id: "how"}, el("summary", {}, W.how_h));
    box.open = !!S.howOpen;
    box.addEventListener("toggle", () => { S.howOpen = box.open; });
    if (R) {
      add(box, el("p", {}, t("rev_rule", {far: FAR})), el("p", {}, t("rev_seen", {seen: FAR + Sniff.NEAR, far: FAR, near: Sniff.NEAR})), el("p", {}, t("rev_rounds", {rounds: R.facts.rounds, left: fmt(R.facts.leftOut)})));
      if (FAR !== Checks.FAR) add(box, el("p", {id: "how-far"}, el("b", {}, t("rep_far", {far: FAR, usual: Checks.FAR}))));
      // this file beside other published votes: how long the list of marks is, not a score
      if (marks.length) {
        // two questions: every mark is a whole poll, and the published votes it would be set beside all have three or more, so the rate stands alone
        const two = !general && T.Q === 2, rowMarks = two ? 0 : marks.filter((m) => m.kind === "row").length, rate = 1e4 * (marks.length - rowMarks) / R.counts.length, P = Checks.place(rate, S.reference), one = (x) => (x >= 10 ? Math.round(x) : Math.round(x * 10) / 10);
        add(box, el("h3", {}, W.how_rate_h), general || two ? el("p", {id: "rate"}, t("rep_rate_g", {rate: one(rate)}))
          : el("p", {id: "rate"}, t("rep_rate", {rate: one(rate), events: P.events, below: P.below, above: P.above, median: one(P.median)}) + (P.same ? " " + t("rep_rate_same", {n: P.same}) : "") + " " + W.rep_rate_note + (rowMarks ? " " + t("rep_rate_rows", {n: fmt(rowMarks)}) : "")),
          !general && !two ? el("p", {id: "rev-rate"}, t("rev_rate", {events: S.reference.per10k.length, median: Checks.place(0, S.reference).median.toFixed(1)})) : null);
      }
      add(box, el("h3", {}, W.rev_tails_h), el("table", {class: "flat narrow", id: "tails"}, el("thead", {}, el("tr", {}, el("th", {}, W.rev_tails_col_a), el("th", {class: "r"}, W.rev_tails_col_b), el("th", {class: "r"}, W.rev_tails_col_c))),
          el("tbody", {}, ...S.tails.at.map((a, i) => el("tr", {}, el("td", {}, t("rev_tails_row", {at: a})), el("td", {class: "r"}, fmt(S.tails.n[i])), el("td", {class: "r"}, S.tails.per10k[i].toFixed(1)))))),
        el("p", {class: "note"}, W.rev_tails_note + (marks.some((m) => m.kind === "row") ? " " + W.rev_tails_rows : "")));
      // the planted-swap test
      const plant = el("div", {id: "planted"}, el("h3", {}, W.rev_plant_h), el("p", {}, t("rev_plant_what", {runs: Checks.PLANT_SEEDS.length})));
      if (!S.planted) add(plant, el("button", {id: "run-planted", onclick: () => runPlanted(() => { S.howOpen = true; redraw(["how"]); })}, W.rev_plant_run));
      else {
        const P = S.planted, share = (a, b) => (b ? Math.round(100 * a / b) + "%" : "–");
        add(plant, el("p", {id: "planted-all"}, el("b", {}, t("rev_plant_all", {caught: fmt(P.seenCaught + P.unseenCaught), n: fmt(P.planted), pct: share(P.seenCaught + P.unseenCaught, P.planted), exch: fmt(P.bins.reduce((s, b) => s + b.swapped, 0))}))),
          el("p", {id: "planted-seen"}, t("rev_plant_seen", {caught: fmt(P.seenCaught), n: fmt(P.seen), pct: share(P.seenCaught, P.seen)}), " ", t("rev_plant_unseen", {caught: fmt(P.unseenCaught), n: fmt(P.unseen)})),
          el("table", {class: "flat narrow"}, el("thead", {}, el("tr", {}, el("th", {}, W.rev_plant_col_a), el("th", {class: "r"}, W.rev_plant_col_b), el("th", {class: "r"}, W.rev_plant_col_c))),
            el("tbody", {}, ...P.bins.filter((b) => b.planted).map((b) => el("tr", {}, el("td", {}, b.hi == null || !Number.isFinite(b.hi) ? t("rev_plant_size_top", {lo: fmt(b.lo)}) : t("rev_plant_size", {lo: b.lo, hi: b.hi})), el("td", {class: "r"}, fmt(b.planted)), el("td", {class: "r"}, `${fmt(b.caught)} (${share(b.caught, b.planted)})`))))),
          el("p", {class: "note"}, t("rev_plant_side", {alarms: fmt(P.falseAlarms), hidden: fmt(P.hidden)})));
      }
      add(plant, el("p", {}, el("b", {}, W.rev_plant_not)));
      add(box, plant);
      // what the counts that look swapped could add up to
      if (S.effect.swapped && general) add(box, el("h3", {}, W.rev_effect_h), S.effect.flips ? el("div", {class: "wide"}, el("table", {class: "flat", id: "effect"},
        el("thead", {}, el("tr", {}, el("th", {}, W.rev_first_contest), el("th", {}, W.rev_first_district), el("th", {}, W.rev_first_now), el("th", {class: "r"}, W.rev_first_lead), el("th", {}, W.rev_first_then), el("th", {class: "r"}, W.rev_first_lead))),
        el("tbody", {}, ...S.effect.general.where.slice(0, 200).map((x) => el("tr", {class: "flips"}, el("td", {}, x.contest), el("td", {}, x.district || W.rev_first_whole), el("td", {}, x.before), el("td", {class: "r"}, fmt(x.lead)), el("td", {}, x.after), el("td", {class: "r"}, fmt(x.leadAfter))))))) : null,
        el("p", {class: "note", id: "effect-note"}, t("rev_first_places", {n: S.effect.general.places, num: fmt(S.effect.general.places)}), " ", t("rev_first_note", {n: S.effect.swapped, num: fmt(S.effect.swapped)})));
      else if (S.effect.swapped) add(box, el("h3", {}, W.rev_effect_h), el("div", {class: "wide"}, el("table", {class: "flat", id: "effect"},
        el("thead", {}, el("tr", {}, el("th", {}, W.rev_effect_col_q), el("th", {class: "r"}, W.rev_effect_col_margin), el("th", {class: "r"}, W.rev_effect_col_n), el("th", {class: "r"}, W.rev_effect_col_net), el("th", {class: "r"}, W.rev_effect_col_after))),
        el("tbody", {}, ...S.effect.questions.map((q) => el("tr", {class: q.flips ? "flips" : ""}, el("td", {}, qname(q.j)), el("td", {class: "r"}, signed(q.margin)), el("td", {class: "r"}, fmt(q.swapped)), el("td", {class: "r"}, q.swapped ? signed(q.net) : "–"), el("td", {class: "r"}, signed(q.after))))))),
        el("p", {class: "note", id: "effect-note"}, t("rev_effect_note", {first: FIRST(), second: SECOND()})));
    }
    // what the check can and cannot see in this file
    const limits = v.limits.map((l) => el("li", {"data-limit": l.key}, t("lim_" + l.key, Object.assign({}, l, {n: fmt(l.n || 0), of: fmt(l.of || 0), seen: fmt(l.seen || 0), min: l.min, spread: l.spread != null ? l.spread.toFixed(1) : "", miss: l.miss != null ? l.miss.toFixed(1) : ""}))));
    add(box, el("h3", {}, W.how_limits_h), el("ul", {class: "limits", id: "limits"}, ...limits, el("li", {}, W.rep_not_2), el("li", {}, W.rep_not_4),
      snd && snd.notOn ? el("li", {id: "sound-not-on"}, t("sound_not_on", {n: fmt(snd.notOn)})) : null,
      snd && !snd.checkedCast ? el("li", {id: "sound-not-checked"}, snd.checkedElectors ? W.sound_not_checked_electors : W.sound_not_checked) : null));
    add(box, el("h3", {}, W.rev_file_h), el("p", {class: "mono"}, S.practice ? t("stamp_practice", {version: VERSION}) : t("rev_file", {file: S.src.name, when: S.src.readAt, print: S.src.fingerprint, rows: fmt(S.src.rows)})), el("p", {class: "note"}, t("rev_tool", {version: VERSION, built: BUILT, build: BUILD})));
    add(host, box);
  },
};

// ---------- the CSV: one row for each marked count, card by card (1, 2, 2, 3…), whatever the page is showing
const CSV_COLS = ["num", "district", "poll", "name", "question", "looks", "first_name", "first", "second_name", "second", "exp_first", "exp_second", "sd", "line", "far", "part", "file", "print", "version"];
/* -> {cols, rows}: the headings and the rows of the CSV. The first cell of a row is the number on the poll's card. */
function csvMarks() {
  const dec = decimalMark(), num = (x) => String(x).replace(".", dec);
  // the headings say what the cells hold: questions with the same two answers, or (races, and the four other kinds of vote)
  // contests between two names, where "question" and "answer" would be the wrong words
  const names = !!S.T.K || !S.reading.labels;
  return {cols: CSV_COLS.map((k) => W[names && W["csvn_" + k] ? "csvn_" + k : "csv_" + k]), rows: S.marks.slice().sort((p, q) => cardNumber(p.u) - cardNumber(q.u)).map((m) => {      // a stable sort: inside a card the furthest count stays first
    const e = expectedOf(m.r);
    return [cardNumber(m.u), [m.district, m.districtName].filter(Boolean).join(" · "), m.unit, m.name, qname(m.j), m.kindWords, optName(m.j, 0), m.a, optName(m.j, 1), m.b, e.a, e.b, num(zText(m.z)), markLine(m), num(FAR), partWords(), S.src.name, S.practice ? "" : S.src.fingerprint, VERSION];
  })};
}
function downloadCSV() {
  if (!S.marks.length) return;
  const {cols, rows} = csvMarks();
  saveFile(baseName() + "_marked.csv", toCSV(cols, rows));
}

// ---------- print: a separate, light copy of the report, built for paper and taken away afterwards (print.js)
function printReport() { Print_.go(); }
