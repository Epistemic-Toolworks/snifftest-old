/* The check for four other kinds of vote: two rounds, several contests at one poll, party lists, two votes on one ballot.
   engine.js (questions that share two answers) is not touched and not used here.
   This follows study/engine.py step for step; tests/test_kinds_port.py proves the two mark the same counts.

   A count here is a pair: two options' votes at one poll (two candidates, two parties). Its share is the first number
   over the two together. The share is predicted from the rest of the poll in two ways, and both are always run:
     "named"  a fitted mix: weights fitted to the file, then a curve;
     "plain"  a plain mean of the same kind of inputs, then a curve.
   A count is marked when either one puts it 6 or more standard deviations from its prediction.
   Nothing here draws on screen and nothing reaches the network. Works in a browser (window.Kinds) and in Node. */
(function (root) {
"use strict";
const node = typeof module !== "undefined" && module.exports;
const Words = node ? require("./words.js") : root.Words;
const fin = Number.isFinite;
const MIN_N = 25, NEAR = 3, FAR = 6, MAIN = 0.05, INPUT = 0.02, MAXMAIN = 6, FLOOR = 5, EPS = 2.220446049250313e-16;
const GENERAL = ["rounds", "contests", "lists", "two_votes"], PREDS = ["named", "plain"];
const KIND_ORDER = ["swapped", "one_digit", "between_areas", "total_off", "same_numbers", "unexplained", "row"];
const SIZE_BINS = [[25, 99], [100, 299], [300, 999], [1000, Infinity]];
const key2 = (a, b) => a + "\u0000" + b;

// ---------- small numeric helpers (numpy's rules: linear quantiles, the mean of the two middle values)
function median(a) {
  const n = a.length;
  if (!n) return NaN;
  const s = Float64Array.from(a).sort();
  return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
}
function mad(r) {
  if (!r.length) return NaN;
  const m = median(r), d = new Float64Array(r.length);
  for (let i = 0; i < r.length; i++) d[i] = Math.abs(r[i] - m);
  return 1.4826 * median(d);
}
/* numpy's "linear" quantile, to the last bit: past halfway it counts back from the upper value, as numpy's _lerp does (the same
   rule as in engine.js). */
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
/* pandas.qcut(values, k, duplicates="drop", labels=False): the bin of each value. */
function qcut(values, k) {
  const s = Float64Array.from(values).sort(), edges = [];
  for (let q = 0; q <= k; q++) { const e = quantileSorted(s, qcutAt(q, k)); if (!edges.length || e > edges[edges.length - 1]) edges.push(e); }
  const out = new Int32Array(values.length);
  for (let i = 0; i < values.length; i++) {
    let lo = 0, hi = edges.length;                       // the first edge that is not below the value
    while (lo < hi) { const mid = (lo + hi) >> 1; if (edges[mid] < values[i]) lo = mid + 1; else hi = mid; }
    out[i] = Math.max(0, Math.min(lo, edges.length - 1) - 1);
  }
  return out;
}
/* Least squares with the smallest answer where columns say the same thing twice (numpy.linalg.lstsq, rcond=None).
   cols: p columns; y; w multiplies each row; rows: the rows to use. -> p weights. */
function lstsq(cols, y, w, rows) {
  const p = cols.length, m = rows ? rows.length : y.length, beta = new Float64Array(p);
  if (m < p || !p) return beta;
  const A = cols.map(() => new Float64Array(m)), b = new Float64Array(m);
  for (let r = 0; r < m; r++) { const i = rows ? rows[r] : r, wi = w ? w[i] : 1; b[r] = y[i] * wi; for (let j = 0; j < p; j++) A[j][r] = cols[j][i] * wi; }
  // Householder: A = Q R, b -> Q'b
  const diag = new Float64Array(p);
  for (let k = 0; k < p; k++) {
    const a = A[k];
    let s = 0;
    for (let r = k; r < m; r++) s += a[r] * a[r];
    const nrm = Math.sqrt(s);
    if (nrm === 0) { diag[k] = 0; continue; }
    const alpha = a[k] > 0 ? -nrm : nrm, v0 = a[k] - alpha, vv = s - a[k] * a[k] + v0 * v0;
    a[k] = v0;
    if (vv > 0) {
      for (let j = k + 1; j <= p; j++) {
        const x = j < p ? A[j] : b;
        let dot = 0;
        for (let r = k; r < m; r++) dot += a[r] * x[r];
        const f = 2 * dot / vv;
        for (let r = k; r < m; r++) x[r] -= f * a[r];
      }
    }
    diag[k] = alpha;
  }
  // R as columns, then a one-sided Jacobi SVD of it: R = U S V'
  const G = [], Vm = [];
  for (let j = 0; j < p; j++) { const g = new Float64Array(p); for (let i = 0; i < j; i++) g[i] = A[j][i]; g[j] = diag[j]; G.push(g); const v = new Float64Array(p); v[j] = 1; Vm.push(v); }
  for (let sweep = 0; sweep < 60; sweep++) {
    let moved = false;
    for (let i = 0; i < p - 1; i++) for (let j = i + 1; j < p; j++) {
      let al = 0, be = 0, ga = 0;
      for (let r = 0; r < p; r++) { al += G[i][r] * G[i][r]; be += G[j][r] * G[j][r]; ga += G[i][r] * G[j][r]; }
      if (ga === 0 || Math.abs(ga) <= 1e-15 * Math.sqrt(al * be)) continue;
      moved = true;
      const zeta = (be - al) / (2 * ga), tt = Math.sign(zeta || 1) / (Math.abs(zeta) + Math.sqrt(1 + zeta * zeta)), cs = 1 / Math.sqrt(1 + tt * tt), sn = cs * tt;
      for (let r = 0; r < p; r++) {
        const gi = G[i][r], gj = G[j][r]; G[i][r] = cs * gi - sn * gj; G[j][r] = sn * gi + cs * gj;
        const vi = Vm[i][r], vj = Vm[j][r]; Vm[i][r] = cs * vi - sn * vj; Vm[j][r] = sn * vi + cs * vj;
      }
    }
    if (!moved) break;
  }
  const sv = G.map((g) => Math.sqrt(g.reduce((t, x) => t + x * x, 0))), cut = EPS * Math.max(m, p) * Math.max(...sv);
  for (let j = 0; j < p; j++) {
    if (!(sv[j] > cut)) continue;
    let uc = 0;
    for (let r = 0; r < p; r++) uc += G[j][r] * b[r];
    const f = uc / (sv[j] * sv[j]);
    for (let r = 0; r < p; r++) beta[r] += Vm[j][r] * f;
  }
  return beta;
}
const polyval = (b, x) => (b[0] * x + b[1]) * x + b[2];
function polyfit2(x, y, w) {
  const n = x.length, x2 = new Float64Array(n), one = new Float64Array(n).fill(1);
  for (let i = 0; i < n; i++) x2[i] = x[i] * x[i];
  return lstsq([x2, x, one], y, w);
}
/* A curve of degree 2 with the worst misfits left out, twice. */
function robustFit(x, y, w) {
  let b = polyfit2(x, y, w);
  for (let round = 0; round < 2; round++) {
    const r = new Float64Array(x.length);
    for (let i = 0; i < x.length; i++) r[i] = y[i] - polyval(b, x[i]);
    const cut = 3 * mad(r), xs = [], ys = [], ws = [];
    for (let i = 0; i < x.length; i++) if (Math.abs(r[i]) < cut) { xs.push(x[i]); ys.push(y[i]); ws.push(w[i]); }
    if (xs.length < 10) break;
    b = polyfit2(Float64Array.from(xs), Float64Array.from(ys), Float64Array.from(ws));
  }
  return b;
}

// ---------- a kind: the polls, the contests, what each contest is predicted from, and the pairs to test
/* spec: {kind, n, style: [name for each poll], grp: [name for each poll], order: [contest names],
          contests: {name: {V: Float64Array(n * m), m, opts: [names], test, ref, srcs: {named: [mode, [source...]], plain: [...]}}}}
   A source is ["shares", contest], ["first", contest], ["pair", contest] or ["neither"]. NaN in V: not on the ballot there. */
function make(spec) {
  const K = Object.assign({}, spec, {main: new Map(), inp: new Map(), top2: new Map(), units: [], byCg: new Map()});
  const rowsOf = (list) => { const m = new Map(); for (let i = 0; i < K.n; i++) { if (!m.has(list[i])) m.set(list[i], []); m.get(list[i]).push(i); } return m; };
  const byStyle = rowsOf(K.style), byGrp = rowsOf(K.grp);
  for (const c of K.order) {
    const C = K.contests[c], m = C.m;
    for (const [s, rows] of byStyle) {
      const tot = new Float64Array(m), any = new Uint8Array(m);
      for (const i of rows) for (let j = 0; j < m; j++) { const v = C.V[i * m + j]; if (fin(v)) { tot[j] += v; any[j] = 1; } }
      const on = Array.from(tot, (x, j) => any[j] === 1 && x > 0), sum = Math.max(tot.reduce((a, x) => a + x, 0), 1), sh = on.map((o, j) => (o ? tot[j] / sum : 0));
      const order = sh.map((_, j) => j).sort((a, b) => sh[b] - sh[a] || a - b);
      let main = order.slice(0, MAXMAIN).filter((j) => sh[j] >= MAIN).sort((a, b) => a - b);
      if (m === 2) main = on.every(Boolean) ? [0, 1] : [];       // a two-way contest is one count, however small one side is
      K.main.set(key2(c, s), main);
      K.inp.set(key2(c, s), order.filter((j) => sh[j] >= INPUT).sort((a, b) => a - b));
      K.top2.set(key2(c, s), [order[0], order[1]]);
    }
  }
  for (const c of K.order) {
    if (!K.contests[c].test) continue;
    for (const [g, rows] of byGrp) {
      const s = K.style[rows[0]], main = K.main.get(key2(c, s)), idx = Int32Array.from(rows);
      for (let x = 0; x < main.length; x++) for (let y = x + 1; y < main.length; y++) {
        const u = K.units.length;
        K.units.push({c, s, g, A: main[x], B: main[y], idx});
        if (!K.byCg.has(key2(c, g))) K.byCg.set(key2(c, g), []);
        K.byCg.get(key2(c, g)).push(u);
      }
    }
  }
  return K;
}
function totals(K, V) {
  const T = {};
  for (const c of K.order) { const m = K.contests[c].m, t = new Float64Array(K.n); for (let i = 0; i < K.n; i++) { let s = 0; for (let j = 0; j < m; j++) { const v = V[c][i * m + j]; if (fin(v)) s += v; } t[i] = s; } T[c] = t; }
  return T;
}
/* The inputs for one pair at the polls idx: a list of columns. */
function feats(K, V, T, c, s, A, B, idx, srcs, masked) {
  const cols = [], len = idx.length;
  const sharesOf = (c2, o, den, dead) => {
    const m = K.contests[c2].m, M = o.map(() => new Float64Array(len)), rest = new Float64Array(len);
    for (let r = 0; r < len; r++) {
      const i = idx[r], d = den(i);
      if (dead(i)) { for (const col of M) col[r] = NaN; rest[r] = NaN; continue; }
      let sum = 0;
      for (let k = 0; k < o.length; k++) { const v = V[c2][i * m + o[k]] / d; M[k][r] = v; if (fin(v)) sum += v; }
      rest[r] = 1 - sum;
    }
    cols.push(...M, rest);
  };
  for (const src of srcs) {
    const k = src[0];
    if (k === "shares") {
      const c2 = src[1];
      sharesOf(c2, K.inp.get(key2(c2, s)), (i) => (T[c2][i] > 0 ? T[c2][i] : NaN), (i) => masked[c2][i] === 1 || !(T[c2][i] >= MIN_N));
    } else if (k === "first") {
      const c2 = src[1], m = K.contests[c2].m, col = new Float64Array(len);
      for (let r = 0; r < len; r++) { const i = idx[r]; col[r] = masked[c2][i] ? NaN : V[c2][i * m] / (T[c2][i] >= MIN_N ? T[c2][i] : NaN); }
      cols.push(col);
    } else if (k === "pair") {
      const c2 = src[1], names = K.contests[c2].opts, mine = K.contests[c].opts, m = K.contests[c2].m, ja = names.indexOf(mine[A]), jb = names.indexOf(mine[B]), col = new Float64Array(len).fill(NaN);
      if (ja >= 0 && jb >= 0) for (let r = 0; r < len; r++) { const i = idx[r], a = V[c2][i * m + ja], b = V[c2][i * m + jb]; col[r] = masked[c2][i] ? NaN : a / (a + b >= MIN_N ? a + b : NaN); }
      cols.push(col);
    } else if (k === "neither") {
      const m = K.contests[c].m, o = K.inp.get(key2(c, s)).filter((j) => j !== A && j !== B);
      const rest = (i) => T[c][i] - V[c][i * m + A] - V[c][i * m + B];
      sharesOf(c, o, (i) => (rest(i) >= MIN_N ? rest(i) : NaN), (i) => !(rest(i) >= MIN_N));
    }
  }
  return cols;
}
function colMedians(X) { return X.map((col) => { const v = []; for (const x of col) if (fin(x)) v.push(x); const m = median(v); return fin(m) ? m : 0; }); }
/* sh, n: the pair's share and ballots at each row (0 and 1 where the row is not usable). -> {pred, x, M} or null */
function fitUnit(sh, n, X, ok, fit, mode) {
  const len = sh.length, p = X.length, med = colMedians(X), x = new Float64Array(len).fill(NaN);
  let M;
  if (mode === "mean") {
    const sign = new Float64Array(p).fill(1);
    for (let j = 0; j < p; j++) {
      let cnt = 0, sx = 0, sy = 0, sxx = 0, sxy = 0;
      for (let r = 0; r < len; r++) if (ok[r] && fin(X[j][r])) { cnt++; sx += X[j][r]; sy += sh[r]; sxx += X[j][r] * X[j][r]; sxy += X[j][r] * sh[r]; }
      if (cnt >= 30 && sxx - sx * sx / cnt > 1e-18 * Math.max(1, sxx) && sxy - sx * sy / cnt < 0) sign[j] = -1;
    }
    for (let r = 0; r < len; r++) { let s = 0, c = 0; for (let j = 0; j < p; j++) if (fin(X[j][r])) { s += (X[j][r] - med[j]) * sign[j]; c++; } if (c) x[r] = s / c; }
    M = {mode, med, sign};
  } else {
    const Z = [new Float64Array(len).fill(1)], has = new Uint8Array(len), w = new Float64Array(len);
    for (let j = 0; j < p; j++) { const z = new Float64Array(len); for (let r = 0; r < len; r++) { if (fin(X[j][r])) { z[r] = X[j][r] - med[j]; has[r] = 1; } } Z.push(z); }
    let rows = [];
    for (let r = 0; r < len; r++) { w[r] = Math.sqrt(n[r]); if (fit[r] && has[r]) rows.push(r); }
    const dot = (beta, r) => { let s = 0; for (let j = 0; j <= p; j++) s += Z[j][r] * beta[j]; return s; };
    let beta = lstsq(Z, sh, w, rows);
    for (let round = 0; round < 2; round++) {
      const res = Float64Array.from(rows, (r) => sh[r] - dot(beta, r)), cut = 3 * mad(res), keep = rows.filter((_, k) => Math.abs(res[k]) < cut);
      if (keep.length < 20) break;
      beta = lstsq(Z, sh, w, keep);       // each round tests every fitted row again, as the study's code does
    }
    for (let r = 0; r < len; r++) if (has[r]) x[r] = dot(beta, r);
    M = {mode, med, beta};
  }
  const xs = [], ys = [], ws = [];
  for (let r = 0; r < len; r++) if (fit[r] && fin(x[r])) { xs.push(x[r]); ys.push(sh[r]); ws.push(Math.sqrt(n[r])); }
  if (xs.length < 30) return null;
  { let lo = Infinity, hi = -Infinity; for (const v of xs) { if (v < lo) lo = v; if (v > hi) hi = v; } if (!(hi > lo)) return null; }
  const b = robustFit(Float64Array.from(xs), Float64Array.from(ys), Float64Array.from(ws));
  const res = Float64Array.from(xs, (v, k) => ys[k] - polyval(b, v)), cut = 3 * mad(res), inl = xs.filter((_, k) => Math.abs(res[k]) < cut);
  const srt = Float64Array.from(inl.length >= 10 ? inl : xs).sort(), lo = quantileSorted(srt, 0.001), hi = quantileSorted(srt, 0.999);
  Object.assign(M, {b, lo, hi});
  const pred = new Float64Array(len);
  for (let r = 0; r < len; r++) pred[r] = fin(x[r]) ? polyval(b, Math.min(Math.max(x[r], lo), hi)) : NaN;
  return {pred, x, M};
}
function applyModel(M, X) {     // X: the columns for one row
  let x = NaN;
  if (M.mode === "mean") { let s = 0, c = 0; for (let j = 0; j < X.length; j++) if (fin(X[j][0])) { s += (X[j][0] - M.med[j]) * M.sign[j]; c++; } if (c) x = s / c; }
  else { let s = M.beta[0], any = false; for (let j = 0; j < X.length; j++) if (fin(X[j][0])) { s += (X[j][0] - M.med[j]) * M.beta[j + 1]; any = true; } if (any) x = s; }
  return fin(x) ? polyval(M.b, Math.min(Math.max(x, M.lo), M.hi)) : NaN;
}
/* variance = a2 * g + c * pq(1 - pq) / n, with g = 1 (form 1, the tool's) or (pq(1 - pq))^2 (form 2). -> [a2, c] */
function spreadFit(rows, form) {
  const N = rows.length, n = Float64Array.from(rows, (r) => r.n), v0 = Float64Array.from(rows, (r) => r.pq * (1 - r.pq)), resid = Float64Array.from(rows, (r) => r.resid);
  const nb = qcut(n, form === 1 ? Math.min(15, Math.max(3, Math.floor(N / 150))) : Math.min(8, Math.max(3, Math.floor(N / 400))));
  const pb = form === 1 ? null : qcut(v0, Math.min(5, Math.max(2, Math.floor(N / 2000))));
  const groups = new Map();
  for (let i = 0; i < N; i++) { const k = nb[i] * 100 + (pb ? pb[i] : 0); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(i); }
  const v = [], g = [], x = [], w = [];
  for (const k of [...groups.keys()].sort((a, b) => a - b)) {
    const ix = groups.get(k);
    if (ix.length < 20) continue;
    const s = mad(ix.map((i) => resid[i]));
    v.push(s * s); g.push(median(ix.map((i) => (form === 1 ? 1 : v0[i] * v0[i])))); x.push(median(ix.map((i) => v0[i] / n[i]))); w.push(ix.length);
  }
  if (v.length < 2) { const s = mad(resid); return [Math.max(s * s, 1e-8) / (form === 1 ? 1 : median(v0.map((t) => t * t))), 0]; }
  const sw = Float64Array.from(w, Math.sqrt);
  let [a2, c] = lstsq([Float64Array.from(g), Float64Array.from(x)], Float64Array.from(v), sw);
  if (a2 <= 0 || c <= 0) {
    const sum = (f) => w.reduce((t, wi, i) => t + wi * f(i), 0);
    if (a2 <= 0) { a2 = form === 1 ? 1e-8 : 1e-6; c = Math.max(sum((i) => v[i] * x[i]) / sum((i) => x[i] * x[i]), 0); }
    else { a2 = Math.max(sum((i) => v[i] * g[i]) / sum((i) => g[i] * g[i]), 1e-8); c = 0; }
  }
  return [a2, c];
}
/* One pass: fit every pair, score every count. -> {S: the scored counts, nL: counts of 25+ ballots by contest, fits, models, T} */
function onePass(K, V, pred, excl, masked, forms) {
  const T = totals(K, V), S = [], nL = {}, models = new Map();
  K.units.forEach((unit, u) => {
    const {c, s, A, B, idx} = unit, C = K.contests[c], m = C.m, len = idx.length;
    const a = new Float64Array(len), b = new Float64Array(len), n = new Float64Array(len), sh = new Float64Array(len), ok = new Uint8Array(len), fit = new Uint8Array(len);
    let oks = 0;
    for (let r = 0; r < len; r++) {
      a[r] = V[c][idx[r] * m + A]; b[r] = V[c][idx[r] * m + B];
      const t = a[r] + b[r];
      if (t >= MIN_N && fin(a[r] / t)) { ok[r] = 1; oks++; n[r] = t; sh[r] = a[r] / t; fit[r] = excl[u][r] ? 0 : 1; } else { n[r] = 1; sh[r] = 0; }
    }
    if (oks < 30) return;
    const [mode, srcs] = C.srcs[pred], F = fitUnit(sh, n, feats(K, V, T, c, s, A, B, idx, srcs, masked), ok, fit, mode);
    if (!F) return;
    models.set(u, F.M);
    let want = null;
    if (C.ref) {
      const ratio = [];
      for (let r = 0; r < len; r++) if (ok[r] && T[C.ref][idx[r]] > 0) ratio.push(T[c][idx[r]] / T[C.ref][idx[r]]);
      want = median(ratio);
    }
    for (let r = 0; r < len; r++) {
      if (!ok[r]) continue;
      nL[c] = (nL[c] || 0) + 1;
      const p = F.pred[r], i = idx[r];
      if (!fin(p) || Math.min(p, 1 - p) * n[r] < FLOOR) continue;
      const usual = want == null ? NaN : want * T[C.ref][i], totOk = want == null ? true : Math.abs(T[c][i] - usual) <= Math.max(8, 0.12 * usual);
      S.push({u, i, pos: r, c, A, B, a: a[r], b: b[r], n: n[r], share: sh[r], pred: p, x: F.x[r], totOk, usual, tot: T[c][i], resid: sh[r] - p, pq: Math.min(Math.max(p, 0.02), 0.98)});
    }
  });
  const fits = {}, byC = new Map();
  for (const r of S) { if (!byC.has(r.c)) byC.set(r.c, []); byC.get(r.c).push(r); }
  for (const [c, rows] of byC) {
    const f = forms[c] || 1, [a2, cf] = spreadFit(rows, f);
    fits[c] = [f, a2, cf];
    for (const r of rows) { const v = r.pq * (1 - r.pq); r.sd = Math.sqrt(a2 * (f === 1 ? 1 : v * v) + cf * v / r.n); r.z = r.resid / r.sd; }
  }
  return {S, nL, fits, models, T};
}
const sdAt = (fit, p, n) => { const pq = Math.min(Math.max(p, 0.02), 0.98), v = pq * (1 - pq); return Math.sqrt(fit[1] * (fit[0] === 1 ? 1 : v * v) + fit[2] * v / n); };
/* The whole check with one predictor. Marked counts are left out of the fits and of other counts' inputs, worst first.
   o.group false: far pairs are not gathered into single swaps (used while choosing the spread form). */
function run(K, V, pred, far, forms, o) {
  forms = forms || {};
  const excl = K.units.map((u) => new Uint8Array(u.idx.length)), masked = {}, canMask = {};
  for (const c of K.order) {
    masked[c] = new Uint8Array(K.n);
    canMask[c] = K.order.some((c1) => K.contests[c1].test && K.contests[c1].srcs[pred][1].some((src) => src[0] !== "neither" && src[1] === c));
  }
  let P, rounds = 0;
  for (let r = 0; r < 5; r++) {
    rounds = r + 1;
    P = onePass(K, V, pred, excl, masked, forms);
    if (r === 4) break;
    const worst = new Map();
    for (const row of P.S) if (Math.abs(row.z) >= far && !excl[row.u][row.pos]) { const w = worst.get(row.i); if (!w || Math.abs(row.z) > Math.abs(w.z)) worst.set(row.i, row); }
    if (!worst.size) break;
    for (const row of worst.values()) { excl[row.u][row.pos] = 1; if (canMask[row.c]) masked[row.c][row.i] = 1; }
  }
  for (const r of P.S) {
    r.far = Math.abs(r.z) >= far; r.d = ((1 - r.share) - r.pred) / r.sd; r.zrev = Math.abs(1 - 2 * r.pred) / r.sd;
    r.exfit = r.totOk && Math.abs(r.d) <= NEAR; r.seen = r.totOk && r.zrev >= far + NEAR; r.mark = false; r.swap = false;
  }
  const R = Object.assign(P, {far, rounds, pred, masked, leftOut: excl.reduce((t, e) => t + e.reduce((x, y) => x + y, 0), 0), events: new Map(), marks: 0});
  // Far pairs at one poll in one contest that a single swap explains count once in R.marks, as in the study. The page still marks
  // every one of them (r.mark): a mark means "check this against paper", and a missed error costs more than an extra mark.
  // r.swap: the pair whose swap explains the rest. r.side: a pair that the swap of another pair would bring back into line.
  const at = new Map();
  for (const r of R.S) if (r.far) { const k = key2(r.i, r.c); if (!at.has(k)) at.set(k, []); at.get(k).push(r); }
  for (const [k, d] of at) {
    const {i, c} = d[0], C = K.contests[c], m = C.m;
    for (const r of d) r.mark = true;
    if (m === 2 || (o && o.group === false)) {
      for (const r of d) if (r.exfit && m === 2 && !R.events.has(k)) { R.events.set(k, [r.A, r.B]); r.swap = true; }
      R.marks += d.length;
      continue;
    }
    let found = null;
    for (const cand of d.filter((r) => r.exfit).sort((p, q) => Math.abs(p.d) - Math.abs(q.d)).slice(0, 3)) {
      const swap = () => { const t = V[c][i * m + cand.A]; V[c][i * m + cand.A] = V[c][i * m + cand.B]; V[c][i * m + cand.B] = t; };
      swap();
      let still = false;
      for (const u of K.byCg.get(key2(c, K.grp[i])) || []) {
        const M = R.models.get(u);
        if (!M) continue;
        const unit = K.units[u], a = V[c][i * m + unit.A], b = V[c][i * m + unit.B];
        if (!(a + b >= MIN_N)) continue;
        const p = applyModel(M, feats(K, V, R.T, c, unit.s, unit.A, unit.B, [i], C.srcs[pred][1], masked));
        if (!fin(p) || Math.min(p, 1 - p) * (a + b) < FLOOR) continue;
        if (Math.abs(a / (a + b) - p) / sdAt(R.fits[c], p, a + b) >= far) { still = true; break; }
      }
      swap();
      if (!still) { found = cand; break; }
    }
    if (found) { R.events.set(k, [found.A, found.B]); found.swap = true; for (const r of d) if (r !== found) r.side = [found.A, found.B]; R.marks += 1; }
    else R.marks += d.length;
  }
  return R;
}
/* The spread of the standard scores in 5 bands of share by 5 bands of size, cells of 500 or more. */
function calibration(S) {
  const out = {}, byC = new Map();
  for (const r of S) { if (!byC.has(r.c)) byC.set(r.c, []); byC.get(r.c).push(r); }
  for (const [c, rows] of byC) {
    const pb = qcut(rows.map((r) => Math.min(r.pred, 1 - r.pred)), 5), nb = qcut(rows.map((r) => r.n), 5), cells = new Map();
    rows.forEach((r, i) => { const k = pb[i] * 10 + nb[i]; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(r.z); });
    out[c] = [...cells.keys()].sort((a, b) => a - b).filter((k) => cells.get(k).length >= 500).map((k) => mad(cells.get(k)));
  }
  return out;
}
const outside = (cells) => cells.filter((v) => !(v >= 0.80 && v <= 1.25)).length;
/* Keep the tool's spread form unless it has a cell outside 0.80 to 1.25 and the second form has fewer. -> forms by contest */
function chooseForms(K, V, pred, far) {
  const c1 = calibration(run(K, V, pred, far, {}, {group: false}).S), bad = Object.keys(c1).filter((c) => outside(c1[c])), forms = {};
  if (bad.length) {
    const c2 = calibration(run(K, V, pred, far, Object.fromEntries(bad.map((c) => [c, 2])), {group: false}).S);
    for (const c of bad) if (outside(c2[c] || []) < outside(c1[c])) forms[c] = 2;
  }
  return forms;
}
/* Both predictors, each with its own spread form. forms: reuse the forms of an earlier run (the planted-swap test does). */
function both(K, V, far, forms) {
  far = far || FAR;
  const out = {forms: forms || {}};
  for (const p of PREDS) { if (!forms) out.forms[p] = chooseForms(K, V, p, far); out[p] = run(K, V, p, far, out.forms[p]); }
  return out;
}

// ---------- from a reading (read.js) to a kind
const low = (s) => String(s == null ? "" : s).trim().toLowerCase();
const real = (reading) => reading.contests.filter((C) => C.options.length >= 2);
/* Which of the four kinds could this file be? */
function options(reading) {
  const cs = real(reading), many = cs.filter((C) => C.options.length > 2), two = cs.filter((C) => C.options.length === 2), out = [];
  if (!many.length) return out;
  if (cs.length === 2 && two.length === 1) { const names = new Set(many[0].options.map(low)); if (two[0].options.every((o) => names.has(low(o)))) out.push("rounds"); }
  if (cs.length === 2 && many.length === 2) { const names = new Set(many[0].options.map(low)); if (many[1].options.filter((o) => names.has(low(o))).length >= 2) out.push("two_votes"); }
  if (cs.length === 1) out.push("lists");
  if (cs.length >= 2) out.push("contests");
  return out;
}
const guess = (reading) => options(reading)[0] || null;
/* Types of poll with 150 or more polls keep their own curve; the rest share one. */
function typeGroups(list) {
  const n = new Map();
  for (const t of list) n.set(t, (n.get(t) || 0) + 1);
  return list.map((t) => (n.get(t) >= 150 ? t : "other types"));
}
/* Whether a file of lists (or of one race per district, which the page reads as lists) is fitted district by district. Before 21 Dec 2026
   only two-vote and multi-contest files were: a file of one race per district (Canada, France, Mexico) was fitted against one national
   curve, and a party's strongholds were marked (Canada 4,185 polls marked; fitted by riding, 657). Measured on 244 files the page reads as
   lists: marks 5,589 -> 5,156 and planted catches 2,130 -> 2,194 of 12,496. */
const FIT = {listsByDistrict: true};
function build(reading, kind) {
  const rows = [];
  reading.units.forEach((x, u) => { if (x.reported) rows.push(u); });
  const n = rows.length, cs = real(reading), contests = {}, order = [];
  const name = (C) => C.label;
  for (const C of cs) {
    const m = C.options.length, V = new Float64Array(n * m);
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) { const v = C.counts[rows[i] * m + j]; V[i * m + j] = fin(v) && v >= 0 && Number.isInteger(v) ? v : NaN; }
    contests[name(C)] = {V, m, opts: C.options.slice(), label: C.label};
    order.push(name(C));
  }
  const others = (c) => order.filter((x) => x !== c);
  if (kind === "rounds") {
    const r2 = order.find((c) => contests[c].m === 2), r1 = others(r2)[0];
    Object.assign(contests[r2], {test: true, ref: r1, srcs: {named: ["mix", [["shares", r1], ["pair", r1]]], plain: ["mean", [["shares", r1]]]}});
    order.splice(0, order.length, r2, r1);
  } else if (kind === "two_votes") {
    for (const c of order) { const o = others(c)[0]; Object.assign(contests[c], {test: true, ref: o, srcs: {named: ["mix", [["pair", o]]], plain: ["mean", [["shares", o]]]}}); }
  } else if (kind === "lists") {
    for (const c of order) Object.assign(contests[c], {test: true, srcs: {named: ["mix", [["neither"]]], plain: ["mean", [["neither"]]]}});
  } else {
    for (const c of order) {
      const srcs = others(c).map((o) => [contests[o].m === 2 ? "first" : "shares", o]), alike = others(c).find((o) => (contests[o].m === 2) === (contests[c].m === 2));
      Object.assign(contests[c], {test: true, ref: alike || others(c)[0], srcs: {named: ["mix", srcs], plain: ["mean", srcs]}});
    }
  }
  // Ballot styles: where candidates differ from district to district, each district is fitted apart. That is done when the file
  // names districts and at least half of the polls sit in districts of 50 polls or more.
  let style = new Array(n).fill("all");
  if ((kind === "two_votes" || kind === "contests" || (kind === "lists" && FIT.listsByDistrict)) && reading.facts.hasDistrict) {
    const d = rows.map((u) => reading.units[u].district || ""), size = new Map();
    for (const x of d) size.set(x, (size.get(x) || 0) + 1);
    if (d.filter((x) => size.get(x) >= 50).length >= n / 2) style = d;
  }
  const grp = style.some((s) => s !== "all") ? style : typeGroups(rows.map((u) => reading.units[u].type || "all"));
  const K = make({kind, n, style, grp, order, contests});
  K.rows = rows;
  K.V = Object.fromEntries(order.map((c) => [c, contests[c].V]));
  return K;
}
/* The table the screens read: one column for each pair that is tested, one row for each poll that has reported. */
function table(reading, kind) {
  const K = build(reading, kind), n = K.n, at = new Map(), questions = [], optionNames = [], pairs = [];
  K.unitPair = K.units.map((unit) => {
    const C = K.contests[unit.c], a = C.opts[unit.A], b = C.opts[unit.B], k = unit.c + "\u0000" + a + "\u0000" + b;
    if (!at.has(k)) { at.set(k, questions.length); questions.push(C.m === 2 ? C.label : Words.t("pair_label", {contest: C.label, a, b})); optionNames.push([a, b]); pairs.push({c: unit.c, a, b}); }
    return at.get(k);
  });
  const Q = questions.length, mk = () => new Float64Array(n * Q).fill(NaN), arr = mk(), o1 = mk(), o2 = mk(), valid = mk(), order = Array.from({length: n}, () => []);
  K.units.forEach((unit, u) => {
    const j = K.unitPair[u], C = K.contests[unit.c];
    for (const i of unit.idx) {
      const a = C.V[i * C.m + unit.A], b = C.V[i * C.m + unit.B];
      if (!fin(a) || !fin(b)) continue;
      const k = i * Q + j;
      o1[k] = a; o2[k] = b; valid[k] = a + b; arr[k] = a + b > 0 ? a / (a + b) : NaN; order[i].push(j);
    }
  });
  const X = K.rows.map((u) => reading.units[u]), typeNames = [...new Set(X.map((x) => x.type || "all"))], ti = new Map(typeNames.map((t, i) => [t, i]));
  let enough = 0;
  for (let i = 0; i < n; i++) { let any = false; for (let j = 0; j < Q; j++) if (valid[i * Q + j] >= MIN_N) any = true; if (any) enough++; }
  return {U: n, Q, units: X.map((x) => x.id), questions, names: X.map((x) => x.name || x.place || x.id), place: X.map((x) => x.place || x.id), typeNames, type: Int32Array.from(X.map((x) => ti.get(x.type || "all"))), nTypes: typeNames.length,
    lat: Float64Array.from(X.map((x) => x.lat)), lon: Float64Array.from(X.map((x) => x.lon)), arr, narr: valid.slice(), o1, o2, valid, order, labels: ["First option", "Second option"], optionNames, pairs,
    bad: 0, hasMap: X.some((x) => fin(x.lat) && fin(x.lon)), header: [], enough, dups: 0, unitOf: new Map(reading.units.map((x, i) => [x.id, i])), K, kind};
}

// ---------- the two predictors' results, joined into what the screens read
function adapt(T, B, far) {
  const K = T.K, Q = T.Q, recs = new Map();
  for (const p of PREDS) for (const r of B[p].S) { const k = r.i * Q + K.unitPair[r.u]; if (!recs.has(k)) recs.set(k, {}); recs.get(k)[p] = r; }
  const counts = [], at = new Map(), by = {both: 0, fitted: 0, mean: 0};
  let seen = 0;
  for (const [k, e] of recs) {
    const a = e.named, b = e.plain, ma = !!(a && a.mark), mb = !!(b && b.mark), r = ma ? a : mb ? b : a || b, marked = ma || mb;
    const found = !marked ? "" : r.swap || r.exfit ? "swapped" : !r.totOk && !r.side ? "total_off" : "unexplained";
    const can = !!((a && a.seen) || (b && b.seen));
    if (can) seen++;
    if (marked) by[ma && mb ? "both" : ma ? "fitted" : "mean"]++;
    at.set(k, counts.length);
    counts.push({i: counts.length, u: r.i, j: K.unitPair[r.u], a: r.a, b: r.b, n: r.n, share: r.share, pred: r.pred, x: r.x, sd: r.sd, z: r.z, grp: r.u, d: r.d, vmed: r.usual, tot: r.tot, totOk: r.totOk,
      far: marked, zrev: r.zrev, kind: found, found, fix: {}, row: false, side: marked && found === "unexplained" && r.side ? r.side.map((j) => K.contests[r.c].opts[j]) : null, general: true, by: !marked ? "" : ma && mb ? "both" : ma ? "fitted" : "mean", seen: can,
      farAny: !!((a && a.far) || (b && b.far)), swapAny: !!((a && a.swap) || (b && b.swap)), c: r.c, A: r.A, B: r.B, pos: r.pos, unit: r.u, scored: {named: !!a, plain: !!b}});
  }
  const marked = counts.filter((r) => r.far).sort((p, q) => Math.abs(q.z) - Math.abs(p.z)), kinds = {};
  for (const k of KIND_ORDER) kinds[k] = 0;
  for (const r of marked) kinds[r.kind]++;
  let spread = 0, miss = 0, cells = 0;
  const byJ = Array.from({length: Q}, () => []);
  for (const r of counts) byJ[r.j].push(r);
  for (const q of byJ) { if (!q.length) continue; spread += mad(q.map((r) => r.share)); miss += mad(q.map((r) => r.share - r.pred)); }
  const used = byJ.filter((q) => q.length).length || 1;
  spread /= used; miss /= used;
  for (let k = 0; k < T.valid.length; k++) if (T.valid[k] >= MIN_N) cells++;
  return {counts, marked, kinds, at,
    facts: {far, rounds: Math.max(B.named.rounds, B.plain.rounds), leftOut: Math.max(B.named.leftOut, B.plain.leftOut), rowPolls: 0, notChecked: Math.max(0, cells - counts.length), turned: [],
      fit: {spread: 100 * spread, miss: 100 * miss, ratio: miss > 0 ? spread / miss : null}},
    general: {kind: K.kind, by, seen, cells, forms: B.forms, marksNamed: B.named.marks, marksPlain: B.plain.marks, scoredNamed: B.named.S.length, scoredPlain: B.plain.S.length}};
}
/* The whole check on a table made by table(). */
function check(T, far) {
  far = far || FAR;
  return adapt(T, both(T.K, T.K.V, far), far);
}

// ---------- the planted-swap test, with both predictors
function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/* Swap the two numbers of counts picked at random (one to a poll, never a marked count, at most 300 and at most one in 200),
   run both predictors again from scratch, and see what comes back. o.only: plant in this contest only. o.k: how many at most.
   The tally has the shape Checks.plantedSum adds up; more is kept beside it for the study's own numbers. */
function plantedOne(T, R, seed, far, o) {
  far = far || FAR; o = o || {};
  const K = T.K, Q = T.Q, pool = R.counts.filter((r) => !r.far && r.scored.named && (!o.only || r.c === o.only));
  const k = Math.min(o.k || 300, Math.max(10, Math.floor(0.005 * pool.length)), pool.length), rand = rng(seed), idx = pool.map((_, i) => i);
  for (let i = idx.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)), t = idx[i]; idx[i] = idx[j]; idx[j] = t; }
  const V = Object.fromEntries(K.order.map((c) => [c, K.V[c].slice()])), picked = new Map(), polls = new Set();
  for (const ix of idx) {
    const r = pool[ix];
    if (picked.size >= k) break;
    if (polls.has(r.u)) continue;
    polls.add(r.u);
    const m = K.contests[r.c].m, t = V[r.c][r.u * m + r.A];
    V[r.c][r.u * m + r.A] = V[r.c][r.u * m + r.B]; V[r.c][r.u * m + r.B] = t;
    picked.set(r.u * Q + r.j, r);
  }
  const B2 = both(K, V, far, R.general.forms), X = adapt(T, B2, far);
  const bins = SIZE_BINS.map(() => ({planted: 0, caught: 0, swapped: 0}));
  const tot = {planted: 0, seen: 0, seenCaught: 0, seenSwapped: 0, unseen: 0, unseenCaught: 0, falseAlarms: 0, hidden: 0, bins,
    seenFar: 0, seenSwap: 0, seenNamed: 0, seenPlain: 0, otherContest: 0};
  const farPolls = new Map();
  for (const x of X.counts) if (x.farAny) { if (!farPolls.has(x.u)) farPolls.set(x.u, new Set()); farPolls.get(x.u).add(x.c); }
  const byKey = {named: new Map(), plain: new Map()};
  for (const p of PREDS) for (const s of B2[p].S) if (s.far) byKey[p].set(s.i * Q + K.unitPair[s.u], s);
  for (const [key, r] of picked) {
    const hit = X.at.has(key) ? X.counts[X.at.get(key)] : null, marked = !!(hit && hit.far), swap = !!(hit && hit.swapAny && hit.far);
    tot.planted++;
    if (r.seen) {
      tot.seen++;
      if (marked) tot.seenCaught++;
      if (swap) { tot.seenSwapped++; tot.seenSwap++; }
      if (hit && hit.farAny) tot.seenFar++;
      if (byKey.named.has(key)) tot.seenNamed++;
      if (byKey.plain.has(key)) tot.seenPlain++;
      const cs = farPolls.get(r.u);
      if (cs && [...cs].some((c) => c !== r.c)) tot.otherContest++;
    } else { tot.unseen++; if (marked) tot.unseenCaught++; }
    const bi = SIZE_BINS.findIndex(([lo, hi]) => r.n >= lo && r.n <= hi);
    if (bi >= 0) { bins[bi].planted++; if (marked) { bins[bi].caught++; if (swap) bins[bi].swapped++; } }
  }
  const before = new Set(R.marked.map((r) => r.u * Q + r.j));
  for (const x of X.marked) { const key = x.u * Q + x.j; if (!picked.has(key) && !before.has(key) && !polls.has(x.u)) tot.falseAlarms++; }
  for (const key of before) { const x = X.at.has(key) ? X.counts[X.at.get(key)] : null; if (!x || !x.far) tot.hidden++; }
  return tot;
}

const api = {FIT, GENERAL, PREDS, FAR, NEAR, MIN_N, SIZE_BINS, make, run, both, chooseForms, calibration, options, guess, build, table, adapt, check, plantedOne, lstsq, qcut, median, mad};
if (node) module.exports = api; else root.Kinds = api;
})(typeof window !== "undefined" ? window : globalThis);
