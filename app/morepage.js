"use strict";
/* The section "More checks": the checks the study built beside the question-to-question check (others.js runs them), each
   with a card that says which number it looks at and why, the polls it marked, and a button for a CSV of them; and the
   two-versions comparison (reconcile.js), which needs a second copy of the results. Drawn like every other section: SECTIONS.more. */

/* The checks, run once for the reading on screen. */
function moreResults() {
  if (!S.reading) return null;
  if (!S.more || S.more.reading !== S.reading) S.more = {reading: S.reading, res: Others.run(S.reading), shown: {}, two: null};
  return S.more;
}
const moreCount = () => { const m = moreResults(); return m ? m.res.checks.reduce((n, c) => n + c.polls, 0) : 0; };

function moreMarksTable(c) {
  const m = moreResults(), shown = m.shown[c.id] || 25, part = c.marks.slice(0, shown), left = c.marks.length - part.length;
  const tab = el("table", {class: "mini more-table"}, el("thead", {}, el("tr", {}, ...[W.more_th_poll, W.more_th_contest, W.more_th_what].map((h) => el("th", {style: "text-align:left"}, h)))),
    el("tbody", {}, ...part.map((x) => el("tr", {}, el("td", {style: "text-align:left"}, x.name && x.name !== x.id ? x.id + " · " + x.name : x.id), el("td", {style: "text-align:left"}, x.label),
      el("td", {style: "text-align:left"}, x.text)))));
  return [tab, left > 0 ? el("p", {class: "actions"}, el("button", {class: "small", onclick: () => { m.shown[c.id] = shown + 50; Page.draw("more"); }}, t("more_show", {n: fmt(Math.min(50, left))}))) : null];
}

function moreCard(c) {
  const card = c.card;
  const head = c.left ? c.left : !c.ran ? W.more_head_not : c.polls ? t("more_head_marks", {n: c.polls, of: fmt(c.checked)}) : t("more_head_none", {of: fmt(c.checked)});
  return el("div", {class: "more-card", id: "more-" + c.id},
    el("h3", {}, card.title),
    el("p", {}, el("b", {}, W.more_num + ": "), card.number),
    el("p", {}, el("b", {}, W.more_why + ": "), card.why),
    el("p", {class: c.ran && c.polls && !c.left ? "" : "note"}, el("b", {}, head), !c.ran && c.why ? " " + c.why : ""),
    c.note ? el("p", {class: "note"}, c.note) : null,
    c.ran && c.polls && !c.left ? [el("p", {class: "note"}, card.means), ...moreMarksTable(c)] : null,
    el("details", {class: "more"}, el("summary", {}, W.more_limits), el("ul", {}, ...card.limits.map((x) => el("li", {}, x))), el("p", {class: "note"}, el("b", {}, W.more_needs + ": "), card.needs)));
}

// ---------- two versions
function moreTwoPart() {
  const m = moreResults(), two = m.two;
  const pick = el("input", {type: "file", id: "more-two-file", hidden: true, accept: ".csv,.tsv,.txt,.xlsx,.xlsm", onchange: (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) moreReadTwo(f); }});
  const out = [el("h3", {}, W.more_two_h), el("p", {}, W.more_two_intro), el("p", {class: "actions"}, el("button", {id: "more-two-btn", onclick: () => pick.click()}, W.more_two_btn), pick)];
  if (!two) return out;
  if (two.err) return [...out, el("p", {class: "err"}, t("more_two_err", {message: two.err}))];
  const R = two.R, n = R.rows.length;
  out.push(el("p", {}, el("b", {}, two.name + ": "), n ? t("more_two_head", {n: fmt(n), polls: tn("poll", R.polls.length)}) : W.more_two_none));
  if (R.onlyA.length || R.onlyB.length) out.push(el("p", {class: "note"}, t("more_two_only", {a: fmt(R.onlyA.length), b: fmt(R.onlyB.length)})));
  if (R.contestsOnlyA.length || R.contestsOnlyB.length) out.push(el("p", {class: "note"}, t("more_two_contests", {list: [...R.contestsOnlyA, ...R.contestsOnlyB].join(", ")})));
  if (n) {
    const shown = two.shown || 25, part = R.rows.slice(0, shown), left = n - part.length, L = (xs) => xs.map(fmt).join(" · ");
    out.push(el("table", {class: "mini more-table"}, el("thead", {}, el("tr", {}, ...[W.more_two_th_poll, W.more_two_th_contest, W.more_two_th_kind, W.more_two_th_a, W.more_two_th_b].map((h) => el("th", {style: "text-align:left"}, h)))),
      el("tbody", {}, ...part.map((x) => el("tr", {}, el("td", {style: "text-align:left"}, x.name && x.name !== x.unit ? x.unit + " · " + x.name : x.unit), el("td", {style: "text-align:left"}, /^\d+$/.test(x.contest) ? t("more_question", {q: x.contest}) : x.contest),
        el("td", {style: "text-align:left"}, x.plain || x.kind), el("td", {style: "text-align:left"}, L(x.a)), el("td", {style: "text-align:left"}, L(x.b)))))));
    if (left > 0) out.push(el("p", {class: "actions"}, el("button", {class: "small", onclick: () => { two.shown = shown + 50; Page.draw("more"); }}, t("more_show", {n: fmt(Math.min(50, left))}))));
    out.push(el("details", {class: "more"}, el("summary", {}, W.more_limits), el("ul", {}, ...Reconcile.CARD.limits.map((x) => el("li", {}, x)))));
  }
  return out;
}
/* Read the second copy with the page's own reader and set it beside the one on screen. */
function moreReadTwo(file) {
  const m = moreResults();
  busy(W.more_two_busy);
  const fr = new FileReader();
  fr.onload = () => setTimeout(() => {
    try {
      if (!/\.csv$/i.test(file.name)) throw new Read.Problem("not_spec");
      m.two = {name: file.name, R: Reconcile.compare(S.reading, Read.read(new Uint8Array(fr.result), file.name)), shown: 25};
    } catch (e) { m.two = {name: file.name, err: refusal(e, file.name)}; }
    busy(null);
    Page.draw("more");
  }, 30);
  fr.onerror = () => { busy(null); m.two = {name: file.name, err: String(fr.error)}; Page.draw("more"); };
  fr.readAsArrayBuffer(file);
}

function moreCsv() {
  const m = moreResults(), {cols, rows} = Others.csv(m.res, {file: S.src.name, print: S.practice ? "" : S.src.fingerprint, version: VERSION});
  if (rows.length) saveFile(baseName() + "_other_checks.csv", toCSV(cols, rows));
}

SECTIONS.more = {
  name: () => W.sec_more,
  has: () => !!S.reading && !!S.T,
  reserve: () => 300,
  draw(host) {
    const m = moreResults();
    add(host, el("h2", {id: "more-h"}, W.sec_more), el("p", {class: "note"}, W.more_intro),
      el("div", {class: "more-cards"}, ...m.res.checks.map(moreCard)),
      m.res.checks.some((c) => c.marks.length) ? el("p", {class: "actions"}, el("button", {id: "more-csv", onclick: moreCsv}, W.more_btn_csv)) : null,
      el("div", {class: "more-two"}, ...moreTwoPart()));
  },
};
