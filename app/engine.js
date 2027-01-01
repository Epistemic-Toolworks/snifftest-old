/* The check, in JavaScript, so it runs in a browser with nothing installed.
   It follows check.py step for step; tests/compare_engines.py proves the two mark the same counts.
   No network code. Works in a browser (window.Sniff) and in Node (module.exports). */
(function (root) {
"use strict";
const MIN_N = 25, NEAR = 3, MIN_GROUP = 150;
/* "Mixed with another poll" needs another poll at the same place at least this many standard deviations off the opposite way. */
const MIRROR = 4;
const fin = Number.isFinite;

// ---------- small numeric helpers
function median(a) {
  const n = a.length;
  if (!n) return NaN;
  const s = Float64Array.from(a).sort();
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
}
/* numpy's "linear" quantile, to the last bit: past halfway it counts back from the upper value, as numpy's _lerp does. */
/* The next number above p (numpy.nextafter(p, 1)), for 0 <= p < 1. */
function nextUp(p) {
  if (p === 0) return Number.MIN_VALUE;
  const f = new Float64Array([p]), b = new BigInt64Array(f.buffer); b[0] += 1n; return f[0];
}
/* The edges pandas.qcut(values, k) cuts at, as pandas 3 (pinned in requirements.txt) works them out: numpy.linspace(0, 1, k + 1),
   each one that k times it does not give back its whole number moved up to the next number, then numpy's quantile at each. */
function qcutAt(i, k) {
  if (i === k) return 1;
  const p = i * (1 / k);
  return k * p !== i ? nextUp(p) : p;
}
function quantileSorted(s, p) {
  const h = (s.length - 1) * p, lo = Math.floor(h);
  if (lo >= s.length - 1) return s[s.length - 1];
  const a = s[lo], b = s[lo + 1], d = b - a, t = h - lo;
  return t >= 0.5 ? b - d * (1 - t) : a + d * t;
}
const polyval = (b, x) => (b[0] * x + b[1]) * x + b[2];
// Weighted curve of degree 2 (weights multiply the residual, as numpy.polyfit does). -> [x^2, x, 1] coefficients.
function polyfit2(x, y, w) {
  const A = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
  for (let i = 0; i < x.length; i++) {
    const ww = w[i] * w[i], xi = x[i], x2 = xi * xi, yi = y[i];
    A[0][0] += ww * x2 * x2; A[0][1] += ww * x2 * xi; A[0][2] += ww * x2; A[0][3] += ww * x2 * yi;
    A[1][1] += ww * x2; A[1][2] += ww * xi; A[1][3] += ww * xi * yi;
    A[2][2] += ww; A[2][3] += ww * yi;
  }
  A[1][0] = A[0][1]; A[2][0] = A[0][2]; A[2][1] = A[1][2];
  for (let c = 0; c < 3; c++) {
    let p = c;
    for (let r = c + 1; r < 3; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
    [A[c], A[p]] = [A[p], A[c]];
    if (Math.abs(A[c][c]) < 1e-300) return [NaN, NaN, NaN];
    for (let r = 0; r < 3; r++) {
      if (r === c) continue;
      const f = A[r][c] / A[c][c];
      for (let k = c; k < 4; k++) A[r][k] -= f * A[c][k];
    }
  }
  return [A[0][3] / A[0][0], A[1][3] / A[1][1], A[2][3] / A[2][2]];
}
function robustFit(x, y, w) {
  let b = polyfit2(x, y, w);
  for (let round = 0; round < 2; round++) {   // drop the worst residuals so far counts don't bend the curve, refit
    const r = x.map((xi, i) => Math.abs(y[i] - polyval(b, xi)));
    const cut = 3 * (1.4826 * median(r));
    const xs = [], ys = [], ws = [];
    for (let i = 0; i < x.length; i++) if (r[i] < cut) { xs.push(x[i]); ys.push(y[i]); ws.push(w[i]); }
    b = polyfit2(xs, ys, ws);
  }
  return b;
}

// ---------- 1. predict
function predict(C, masked) {
  const {U, Q, arr, narr, type, nTypes} = C;
  const ap = Float64Array.from(arr), byq = Array.from({length: Q}, () => new Set());
  for (const k of masked) { ap[k] = NaN; byq[k % Q].add((k - (k % Q)) / Q); }
  const xs = [], preds = [], turned = [];
  for (let j = 0; j < Q; j++) {
    const sum = new Float64Array(U), cnt = new Int32Array(U), flips = [];
    for (let k = 0; k < Q; k++) {
      if (k === j) continue;
      let n = 0, sx = 0, sy = 0, sxx = 0, syy = 0, sxy = 0;
      for (let u = 0; u < U; u++) {
        const a = ap[u * Q + j], b = ap[u * Q + k];
        if (fin(a) && fin(b) && narr[u * Q + j] >= MIN_N) { n++; sx += a; sy += b; sxx += a * a; syy += b * b; sxy += a * b; }
      }
      const flip = n >= 30 && (sxy - sx * sy / n) / Math.sqrt((sxx - sx * sx / n) * (syy - sy * sy / n)) < 0;
      if (flip) flips.push(k);
      const col = [];
      for (let u = 0; u < U; u++) { const b = ap[u * Q + k]; if (fin(b)) col.push(flip ? 1 - b : b); }
      const med = median(col);
      for (let u = 0; u < U; u++) { const b = ap[u * Q + k]; if (fin(b)) { sum[u] += (flip ? 1 - b : b) - med; cnt[u]++; } }
    }
    const x = new Float64Array(U), pred = new Float64Array(U).fill(NaN);
    for (let u = 0; u < U; u++) x[u] = cnt[u] ? sum[u] / cnt[u] : NaN;
    const okAt = (u) => fin(arr[u * Q + j]) && fin(x[u]) && narr[u * Q + j] >= MIN_N;
    const splits = [null];
    if (nTypes > 1) {
      const per = new Int32Array(nTypes);
      for (let u = 0; u < U; u++) if (okAt(u)) per[type[u]]++;
      for (let t = 0; t < nTypes; t++) if (per[t] >= Math.max(MIN_GROUP, 30)) splits.push(t);
    }
    for (const t of splits) {
      const fx = [], fy = [], fw = [];
      let nOk = 0;
      for (let u = 0; u < U; u++) {
        if (t !== null && type[u] !== t) continue;
        if (!okAt(u)) continue;
        nOk++;
        if (!byq[j].has(u)) { fx.push(x[u]); fy.push(arr[u * Q + j]); fw.push(Math.sqrt(narr[u * Q + j])); }
      }
      if (nOk < 30) continue;
      const b = robustFit(fx, fy, fw);
      const r = fx.map((xi, i) => Math.abs(fy[i] - polyval(b, xi))), cut = 3 * (1.4826 * median(r));
      const inl = Float64Array.from(fx.filter((_, i) => r[i] < cut)).sort();
      const lo = quantileSorted(inl, 0.001), hi = quantileSorted(inl, 0.999);   // the range holding 99.8% of the polls the curve fits
      for (let u = 0; u < U; u++) {
        if (t !== null && type[u] !== t) continue;
        pred[u] = fin(x[u]) ? polyval(b, Math.min(Math.max(x[u], lo), hi)) : NaN;
      }
    }
    xs.push(x); preds.push(pred); turned.push(flips);
  }
  return {xs, preds, turned};
}

// ---------- 2. measure the spread
function qcutBins(values, k) {
  const s = Float64Array.from(values).sort(), edges = [];
  for (let i = 0; i <= k; i++) { const e = quantileSorted(s, qcutAt(i, k)); if (!edges.length || e !== edges[edges.length - 1]) edges.push(e); }
  return values.map((v) => {
    if (v === edges[0]) return 0;
    let c = 0;
    while (c < edges.length && edges[c] < v) c++;
    return c - 1;
  });
}
function spreadFit(rows, L) {
  const bins = qcutBins(rows.map((i) => L.n[i]), Math.min(15, Math.max(3, Math.floor(rows.length / 150))));
  const groups = new Map();
  rows.forEach((i, at) => { if (!groups.has(bins[at])) groups.set(bins[at], []); groups.get(bins[at]).push(i); });
  const v = [], xb = [], w = [];
  for (const key of [...groups.keys()].sort((a, b) => a - b)) {
    const g = groups.get(key), r = g.map((i) => L.resid[i]), m = median(r);
    v.push((1.4826 * median(r.map((e) => Math.abs(e - m)))) ** 2);
    xb.push(median(g.map((i) => L.pq[i] * (1 - L.pq[i]) / L.n[i])));
    w.push(g.length);
  }
  let S = 0, Sx = 0, Sxx = 0, Sv = 0, Sxv = 0;
  for (let i = 0; i < v.length; i++) { S += w[i]; Sx += w[i] * xb[i]; Sxx += w[i] * xb[i] * xb[i]; Sv += w[i] * v[i]; Sxv += w[i] * xb[i] * v[i]; }
  const avg = Sv / S, det = S * Sxx - Sx * Sx;
  let c0, c1;
  if (v.length >= 2 && Math.abs(det) > 1e-12 * S * Sxx) { c0 = (Sv * Sxx - Sx * Sxv) / det; c1 = (S * Sxv - Sx * Sv) / det; }
  else { const xm = Sx / S; c0 = avg / (1 + xm * xm); c1 = avg * xm / (1 + xm * xm); }   // one bin: the smallest solution, as numpy gives
  if (!fin(c0) || !fin(c1)) { c0 = avg; c1 = 0; }
  let a2 = Math.max(c0, 1e-6), c = Math.max(c1, 0);
  if (c0 <= 0 || c1 <= 0) {   // fall back to one free term at a time
    c = c0 <= 0 ? Math.max(Sxv / Sxx, 0) : 0;
    a2 = c1 <= 0 ? Math.max(avg, 1e-6) : 1e-6;
  }
  return [a2, c];
}
function spreadGroups(L, C) {
  const N = L.u.length, lab = (i) => "Q" + C.questions[L.j[i]];
  let g = new Array(N);
  for (let i = 0; i < N; i++) g[i] = lab(i) + " " + C.typeNames[C.type[L.u[i]]];
  const count = (arr) => { const m = new Map(); for (const k of arr) m.set(k, (m.get(k) || 0) + 1); return m; };
  let size = count(g);
  const small = g.map((k) => size.get(k) < MIN_GROUP);
  if (small.some(Boolean)) {
    for (let i = 0; i < N; i++) if (small[i]) g[i] = lab(i) + " other types";
    size = count(g);
    const still = g.map((k, i) => small[i] && size.get(k) < MIN_GROUP);
    if (still.some(Boolean)) {   // the small types together are still too few: they join the question's largest group
      const best = new Map();
      const big = new Map();
      for (let i = 0; i < N; i++) if (!small[i]) { const k = lab(i) + "\u0000" + g[i]; big.set(k, (big.get(k) || 0) + 1); }
      for (const [k, n] of big) { const [l, name] = k.split("\u0000"); if (!best.has(l) || n > best.get(l)[1]) best.set(l, [name, n]); }
      for (let i = 0; i < N; i++) if (still[i] && best.has(lab(i))) g[i] = best.get(lab(i))[0];
    }
  }
  return g;
}

// ---------- one pass: predictions, measured spread, standard scores
function score(C, masked) {
  const {U, Q, arr, narr} = C, P = predict(C, masked);
  const L = {u: [], j: [], share: [], n: [], o1: [], o2: [], x: [], pred: [], resid: [], pq: []};
  for (let j = 0; j < Q; j++) for (let u = 0; u < U; u++) {
    const k = u * Q + j, pred = P.preds[j][u], share = arr[k], n = narr[k];
    if (!(n >= MIN_N) || !fin(pred) || !fin(share)) continue;
    L.u.push(u); L.j.push(j); L.share.push(share); L.n.push(n); L.o1.push(C.o1[k]); L.o2.push(C.o2[k]); L.x.push(P.xs[j][u]); L.pred.push(pred);
    L.resid.push(share - pred); L.pq.push(Math.min(Math.max(pred, 0.02), 0.98));
  }
  const N = L.u.length;
  L.grp = spreadGroups(L, C);
  const members = new Map();
  for (let i = 0; i < N; i++) { if (!members.has(L.grp[i])) members.set(L.grp[i], []); members.get(L.grp[i]).push(i); }
  const fits = {};
  for (const [k, rows] of members) fits[k] = spreadFit(rows, L);
  L.sd = new Array(N); L.z = new Array(N);
  for (let i = 0; i < N; i++) {
    const [a2, c] = fits[L.grp[i]];
    L.sd[i] = Math.sqrt(a2 + c * L.pq[i] * (1 - L.pq[i]) / L.n[i]);
    L.z[i] = L.resid[i] / L.sd[i];
  }
  return {L, fits, turned: P.turned};
}

// ---------- 3. leave the far ones out, worst first, until the list stops changing
function iterate(C, far) {
  const masked = new Set(), limit = 4 * C.Q + 10;
  let S, rounds = 0;
  for (let i = 0; i <= limit; i++) {
    S = score(C, masked); rounds = i + 1;
    const L = S.L, worst = new Map();
    for (let r = 0; r < L.u.length; r++) {
      const az = Math.abs(L.z[r]), key = L.u[r] * C.Q + L.j[r];
      if (!(az >= far) || masked.has(key)) continue;
      if (!worst.has(L.u[r]) || az > worst.get(L.u[r])[0]) worst.set(L.u[r], [az, key]);
    }
    if (!worst.size || i === limit) break;
    for (const [, [, key]] of worst) masked.add(key);
  }
  return {...S, rounds, masked};
}

// ---------- 4. sort each far count by the fault that would explain it
function digitEdits(v) {
  const t = String(Math.trunc(v)), out = new Set();
  for (let i = 0; i < t.length; i++) {
    for (const d of "0123456789") if (d !== t[i]) out.add(t.slice(0, i) + d + t.slice(i + 1));
    if (t.length > 1) out.add(t.slice(0, i) + t.slice(i + 1));
  }
  for (let i = 0; i <= t.length; i++) for (const d of "0123456789") out.add(t.slice(0, i) + d + t.slice(i));
  const nums = new Set();
  for (const s of out) if (s && (s === "0" || s[0] !== "0")) nums.add(Number(s));
  nums.delete(Math.trunc(v));
  return [...nums].sort((a, b) => a - b);
}
function oneDigit(o1, o2, pred, target, sdOf) {
  if (!fin(target)) return null;
  let best = null;
  for (const [which, a, b] of [["first", o1, o2], ["second", o2, o1]]) {
    for (const e of digitEdits(a)) {
      const tot = e + b;
      if (tot < MIN_N || Math.abs(tot - target) > Math.max(3, 0.04 * target)) continue;
      const share = (which === "first" ? e : b) / tot, zz = Math.abs(share - pred) / sdOf(pred, tot);
      if (zz <= NEAR && (best === null || zz < best.z)) best = {which, from: a, to: e, z: zz};
    }
  }
  return best;
}

/* The whole check on one file. T is what read() returns.
   -> {counts: one object for each checked count, marked: the far ones farthest first, facts} */
function run(T, opts) {
  const far = (opts && opts.far) || 6;
  const C = T, {U, Q} = C;
  const S = iterate(C, far), L = S.L, N = L.u.length;
  const at = new Map();
  for (let i = 0; i < N; i++) at.set(L.u[i] * Q + L.j[i], i);
  // the poll's usual number of valid ballots: the median over its other questions
  const vmed = (u, j) => { const o = []; for (let k = 0; k < Q; k++) if (k !== j && fin(C.valid[u * Q + k])) o.push(C.valid[u * Q + k]); return median(o); };
  const R = [];
  for (let i = 0; i < N; i++) {
    const lean = 1 - 2 * L.pred[i], f = L.resid[i] / lean, vm = vmed(L.u[i], L.j[i]);
    R.push({i, u: L.u[i], j: L.j[i], a: L.o1[i], b: L.o2[i], n: L.n[i], share: L.share[i], pred: L.pred[i], x: L.x[i], sd: L.sd[i], z: L.z[i], grp: L.grp[i],
      d: (f - 1) * Math.abs(lean) / L.sd[i], vmed: vm, totOk: Math.abs(L.n[i] - vm) <= Math.max(8, 0.12 * vm), far: Math.abs(L.z[i]) >= far, zrev: Math.abs(lean) / L.sd[i], kind: "", fix: {}});
  }
  const farKeys = new Set(R.filter((r) => r.far).map((r) => r.u * Q + r.j));
  const placeUnits = new Map();
  for (let u = 0; u < U; u++) { if (!placeUnits.has(C.place[u])) placeUnits.set(C.place[u], []); placeUnits.get(C.place[u]).push(u); }
  for (const r of R) {
    if (!r.far) continue;
    const same = C.order[r.u].filter((k) => k !== r.j && C.o1[r.u * Q + k] === r.a && C.o2[r.u * Q + k] === r.b && !farKeys.has(r.u * Q + k));
    const sibs = placeUnits.get(C.place[r.u]).filter((x) => x !== r.u && at.has(x * Q + r.j));
    const own = r.a - r.pred * r.n;
    let oth = 0;
    for (const x of sibs) { const k = at.get(x * Q + r.j); oth += L.o1[k] - L.pred[k] * L.n[k]; }
    const offset = sibs.length && own ? -oth / own : 0;
    const mirrors = sibs.filter((x) => { const z = L.z[at.get(x * Q + r.j)]; return z * r.z < 0 && Math.abs(z) >= MIRROR; });
    const [a2, c] = S.fits[r.grp];
    const od = oneDigit(r.a, r.b, r.pred, r.vmed, (p, n) => { const q = Math.min(Math.max(p, 0.02), 0.98); return Math.sqrt(a2 + c * q * (1 - q) / n); });
    if (same.length) { r.kind = "same_numbers"; r.fix = {same_as: same[0]}; }
    else if (mirrors.length && offset >= 0.5 && offset <= 1.5) { r.kind = "between_areas"; r.fix = {other_areas: sibs.length, mirrors: mirrors.length}; }
    else if (r.totOk && Math.abs(r.d) <= NEAR) r.kind = "swapped";
    else if (od) { r.kind = "one_digit"; r.fix = {which: od.which, from: od.from, to: od.to}; }
    else if (!r.totOk) r.kind = "total_off";
    else r.kind = "unexplained";
  }
  // A poll with more than half its questions marked is set apart: the check cannot say which side of it is wrong.
  const nq = new Int32Array(U), nscored = new Int32Array(U), nfar = new Int32Array(U);
  for (let u = 0; u < U; u++) for (let j = 0; j < Q; j++) if (C.valid[u * Q + j] >= MIN_N && fin(C.arr[u * Q + j])) nq[u]++;
  for (const r of R) { nscored[r.u]++; if (r.far) nfar[r.u]++; }
  const rowPoll = new Uint8Array(U);
  let rowPolls = 0, notChecked = 0;
  for (let u = 0; u < U; u++) { notChecked += nq[u] - nscored[u]; if (nfar[u] + (nq[u] - nscored[u]) > nq[u] / 2 && nfar[u] > 0) { rowPoll[u] = 1; rowPolls++; } }
  for (const r of R) { r.row = !!rowPoll[r.u]; r.found = r.kind; if (r.far && r.row) r.kind = "row"; }
  const marked = R.filter((r) => r.far).sort((p, q) => Math.abs(q.z) - Math.abs(p.z));
  const kinds = {};
  for (const k of KIND_ORDER) kinds[k] = 0;
  for (const r of marked) kinds[r.kind]++;
  // how much the file gives the check to work with, in points, averaged over the questions
  const mad = (v) => { const m = median(v); return 1.4826 * median(v.map((e) => Math.abs(e - m))); };
  let spread = 0, miss = 0;
  for (let j = 0; j < Q; j++) { const q = R.filter((r) => r.j === j); spread += mad(q.map((r) => r.share)); miss += mad(q.map((r) => r.share - r.pred)); }
  spread /= Q; miss /= Q;
  return {counts: R, marked, kinds, at,
    facts: {far, rounds: S.rounds, leftOut: S.masked.size, rowPolls, notChecked, turned: S.turned, fit: {spread: 100 * spread, miss: 100 * miss, ratio: miss > 0 ? spread / miss : null}}};
}
const KIND_ORDER = ["swapped", "one_digit", "between_areas", "total_off", "same_numbers", "unexplained", "row"];

// ---------- reading a results file
class Problem extends Error {}
const LABELS = {yes: ["Yes", "No"], agree: ["Agree", "Disagree"], for: ["For", "Against"]};
/* The results file of docs/INPUT.md as text -> the table the check reads, through the page's own reader (read.js): each contest with
   exactly two answers is a question; a poll still to report, or an answer left off a poll's ballot, has no row here. */
function read(text) {
  const R = typeof module !== "undefined" && module.exports ? require("./read.js") : root.Read;
  const rd = R.read(text, "results.csv"), long = [];
  const two = rd.contests.filter((C) => C.options.length === 2);
  for (const C of two) for (let u = 0; u < rd.units.length; u++) {
    const x = rd.units[u], a = C.counts[2 * u], b = C.counts[2 * u + 1];
    if (!fin(a) || !fin(b)) continue;
    long.push({unit: x.id, name: x.name || "", place: x.place || "", type: x.type || "", lat: fin(x.lat) ? x.lat : NaN, lon: fin(x.lon) ? x.lon : NaN, q: C.label, o1: a, o2: b, valid: C.valid ? C.valid[u] : NaN});
  }
  const T = table(long, {header: rd.columns ? rd.columns.head : []});
  if (two.length) T.labels = two[0].options.slice();
  return T;
}

/* Rows already read ({unit, name, place, type, lat, lon, q, o1, o2, valid}) -> the table the check reads.
   o.soft: do not refuse a file that is too small or repeats a poll; say so in the table instead (dups, enough). */
function table(long, o) {
  o = o || {};
  const G = {firstWord: o.firstWord || ""}, header = o.header || [], soft = !!o.soft;
  let dups = 0;
  let rowsIn = long.filter((r) => r.unit !== "" && r.q !== "");
  const bad = rowsIn.filter((r) => !fin(r.o1) || !fin(r.o2) || r.o1 < 0 || r.o2 < 0).length;
  rowsIn = rowsIn.filter((r) => fin(r.o1) && fin(r.o2) && r.o1 >= 0 && r.o2 >= 0);
  for (const r of rowsIn) { if (!fin(r.valid)) r.valid = r.o1 + r.o2; if (r.type === "") r.type = "all"; if (r.place === "") r.place = r.unit; }
  const allInt = rowsIn.every((r) => /^\d+$/.test(r.q));
  const questions = [...new Set(rowsIn.map((r) => r.q))].sort(allInt ? (a, b) => Number(a) - Number(b) : (a, b) => (a < b ? -1 : a > b ? 1 : 0));
  if (allInt) { const short = new Map(questions.map((q) => [q, String(Number(q))])); for (const r of rowsIn) r.q = short.get(r.q); for (let i = 0; i < questions.length; i++) questions[i] = String(Number(questions[i])); }
  const Q = questions.length, qi = new Map(questions.map((q, i) => [q, i]));
  if (Q < 2 && !soft) throw new Problem(`This file has ${Q} question. The check compares each answer with the same poll's other answers, so it needs two or more questions.`);
  // polls with at least one share, in sorted order
  const has = new Set(rowsIn.filter((r) => r.o1 + r.o2 > 0).map((r) => r.unit));
  const units = [...has].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0)), ui = new Map(units.map((u, i) => [u, i])), U = units.length;
  const arr = new Float64Array(U * Q).fill(NaN), narr = new Float64Array(U * Q).fill(NaN), o1 = new Float64Array(U * Q).fill(NaN), o2 = new Float64Array(U * Q).fill(NaN), valid = new Float64Array(U * Q).fill(NaN);
  const names = new Array(U).fill(""), place = new Array(U).fill(""), typeOf = new Array(U).fill("all"), lat = new Float64Array(U).fill(NaN), lon = new Float64Array(U).fill(NaN), order = Array.from({length: U}, () => []), seen = new Uint8Array(U);
  for (const r of rowsIn) {
    if (!ui.has(r.unit)) continue;
    const u = ui.get(r.unit), j = qi.get(r.q), k = u * Q + j;
    if (fin(valid[k])) { if (soft) { dups++; continue; } throw new Problem(`Poll ${r.unit} has more than one row for question ${r.q}. Each poll needs one row for each question.`); }
    if (!seen[u]) { seen[u] = 1; names[u] = r.name || r.unit; place[u] = r.place; typeOf[u] = r.type; lat[u] = r.lat; lon[u] = r.lon; }
    o1[k] = r.o1; o2[k] = r.o2; valid[k] = r.valid; narr[k] = r.valid; order[u].push(j);
    arr[k] = r.o1 + r.o2 > 0 ? r.o1 / (r.o1 + r.o2) : NaN;
  }
  let enough = 0;
  // a poll the lines can be drawn through: three questions with enough ballots, or both questions where the file has only two
  const least = Math.min(3, Q);
  for (let u = 0; u < U; u++) { let n = 0; for (let j = 0; j < Q; j++) if (valid[u * Q + j] >= MIN_N) n++; if (n >= least) enough++; }
  if (enough < 100 && !soft) throw new Problem(`Only ${enough} polls have ${least} or more questions with ${MIN_N}+ valid ballots. The check needs at least 100 to draw its lines of best fit.`);
  const typeNames = [...new Set(typeOf)], ti = new Map(typeNames.map((t, i) => [t, i]));
  const fw = G.firstWord || "";
  return {U, Q, units, questions, names, place, typeNames, type: Int32Array.from(typeOf.map((t) => ti.get(t))), nTypes: typeNames.length, lat, lon, arr, narr, o1, o2, valid, order,
    labels: LABELS[fw] || ["First option", "Second option"], bad, hasMap: units.some((_, u) => fin(lat[u]) && fin(lon[u])), header, guess: o.guess || G, enough, least, dups};
}

const api = {run, read, table, Problem, KIND_ORDER, MIN_N, NEAR, median};
if (typeof module !== "undefined" && module.exports) module.exports = api; else root.Sniff = api;
})(typeof window !== "undefined" ? window : globalThis);
