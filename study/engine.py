"""The check, carried over to contests with more than two options and to predictions from another contest.

A Kind holds, for n polls: `style` (ballot style of each poll), `grp` (the group a curve is fitted in), and contests.
A contest has V (polls x options, NaN where the option was not on the ballot), option names, and for each predictor a
list of sources to predict from:
  ("shares", c2)  shares of contest c2's options with 2%+ in the style, and the rest as "others"
  ("first", c2)   first option's share of a two-option contest
  ("pair", c2)    the same two options' share in contest c2
  ("neither",)    the other options' shares of the ballots that went to neither of the pair (same contest)
  ("extra", key)  a per-poll column
  ("muni",)       the same pair's share in the rest of the municipality
Predictor "plain" averages the inputs (turned round where they run against the count, centred on medians); the others
fit weights. Everything else follows baseline/engine/model.py: degree-2 robust curve weighted by sqrt(n), clamp,
measured spread, 6 standard deviations, worst-first leave-out, swap fits within 3.
"""
import itertools
import warnings

import numpy as np
import pandas as pd

MIN_N, NEAR, DEG = 25, 3.0, 2
MAIN, INPUT, MAXMAIN, FLOOR = 0.05, 0.02, 6, 5
BANDS = [(25, 99), (100, 249), (250, 499), (500, 999), (1000, 10**9)]
warnings.simplefilter("ignore", category=RuntimeWarning)
warnings.simplefilter("ignore", category=np.exceptions.RankWarning)
mad = lambda r: 1.4826 * np.median(np.abs(r - np.median(r))) if len(r) else np.nan


class Kind:
    def __init__(self, name, n, style, grp, contests, extra=None, muni=None, tested_on=""):
        self.name, self.n, self.style, self.grp, self.contests = name, n, np.asarray(style), np.asarray(grp), contests
        self.extra, self.muni, self.tested_on = extra or {}, muni, tested_on
        self.main, self.inp, self.top2 = {}, {}, {}
        self.n_styles = len(pd.unique(self.style))
        for c, C in contests.items():
            for s in pd.unique(self.style):
                m = self.style == s
                tot = np.nansum(C["V"][m], axis=0)
                on = np.isfinite(C["V"][m]).any(axis=0) & (tot > 0)
                sh = np.where(on, tot / max(tot.sum(), 1), 0)
                order = np.argsort(-sh)
                self.main[c, s] = sorted(int(j) for j in order[:MAXMAIN] if sh[j] >= MAIN)
                if C["V"].shape[1] == 2:      # a two-way contest is one count, however small one side is
                    self.main[c, s] = [0, 1] if on.all() else []
                self.inp[c, s] = sorted(int(j) for j in order if sh[j] >= INPUT)
                self.top2[c, s] = [int(order[0]), int(order[1])]
        self.units = []   # (contest, style, grp, A, B, rows)
        for c, C in contests.items():
            if not C.get("test"):
                continue
            for g in pd.unique(self.grp):
                idx = np.flatnonzero(self.grp == g)
                s = self.style[idx[0]]
                for A, B in itertools.combinations(self.main[c, s], 2):
                    self.units.append((c, s, g, A, B, idx))
        self.by_cg = {}
        for u, (c, s, g, A, B, idx) in enumerate(self.units):
            self.by_cg.setdefault((c, g), []).append(u)


def totals(K, V):
    return {c: np.nansum(V[c], axis=1) for c in V}


def feats(K, V, T, c, s, A, B, idx, srcs, masked, msum=None):
    cols = []
    for src in srcs:
        k = src[0]
        if k == "shares":
            c2 = src[1]; o = K.inp[c2, s]
            M = V[c2][np.ix_(idx, o)] / np.where(T[c2][idx] > 0, T[c2][idx], np.nan)[:, None]
            M = np.c_[M, 1 - np.nansum(M, axis=1)]
            M[masked[c2][idx] | ~(T[c2][idx] >= MIN_N)] = np.nan
        elif k == "first":
            c2 = src[1]
            M = (V[c2][idx, 0] / np.where(T[c2][idx] >= MIN_N, T[c2][idx], np.nan))[:, None].copy()
            M[masked[c2][idx]] = np.nan
        elif k == "pair":
            c2 = src[1]; names = K.contests[c2]["opts"]; mine = K.contests[c]["opts"]
            if mine[A] in names and mine[B] in names:
                a, b = V[c2][idx, names.index(mine[A])], V[c2][idx, names.index(mine[B])]
                M = (a / np.where(a + b >= MIN_N, a + b, np.nan))[:, None]
                M[masked[c2][idx]] = np.nan
            else:
                M = np.full((len(idx), 1), np.nan)
        elif k == "neither":
            o = [j for j in K.inp[c, s] if j not in (A, B)]
            rest = T[c][idx] - V[c][idx, A] - V[c][idx, B]
            M = V[c][np.ix_(idx, o)] / np.where(rest >= MIN_N, rest, np.nan)[:, None]
            M = np.c_[M, 1 - np.nansum(M, axis=1)]
            M[~(rest >= MIN_N)] = np.nan
        elif k == "extra":
            M = K.extra[src[1]][idx][:, None]
        elif k == "muni":
            sa, sb = msum[c][K.muni[idx], A] - V[c][idx, A], msum[c][K.muni[idx], B] - V[c][idx, B]
            M = (sa / np.where(sa + sb >= 4 * MIN_N, sa + sb, np.nan))[:, None]
        cols.append(M)
    return np.concatenate(cols, axis=1)


def robust_fit(x, y, w):
    b = np.polyfit(x, y, DEG, w=w)
    for _ in range(2):
        r = y - np.polyval(b, x)
        keep = np.abs(r) < 3 * mad(r)
        if keep.sum() < 10:
            break
        b = np.polyfit(x[keep], y[keep], DEG, w=w[keep])
    return b


def fit_unit(sh, n, X, ok, fit, mode):
    """-> pred for every row, model (for rescoring one row later)."""
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    if mode == "mean":
        flips = np.zeros(X.shape[1], bool)
        for j in range(X.shape[1]):
            m = ok & np.isfinite(X[:, j])
            if m.sum() >= 30 and np.nanstd(X[m, j]) > 0:
                flips[j] = np.corrcoef(sh[m], X[m, j])[0, 1] < 0
        sign = np.where(flips, -1.0, 1.0)
        x = np.nanmean((X - med) * sign, axis=1)
        M = {"mode": mode, "med": med, "sign": sign}
    else:
        Z = np.c_[np.ones(len(X)), np.where(np.isfinite(X), X, med) - med]
        has = np.isfinite(X).any(axis=1)
        m = fit & has
        w = np.sqrt(n[m])
        beta = np.linalg.lstsq(Z[m] * w[:, None], sh[m] * w, rcond=None)[0]
        for _ in range(2):
            r = sh[m] - Z[m] @ beta
            keep = np.abs(r) < 3 * mad(r)
            if keep.sum() < 20:
                break
            beta = np.linalg.lstsq(Z[m][keep] * w[keep, None], sh[m][keep] * w[keep], rcond=None)[0]
        x = np.where(has, Z @ beta, np.nan)
        M = {"mode": mode, "med": med, "beta": beta}
    m = fit & np.isfinite(x)
    if m.sum() < 30 or np.nanstd(x[m]) == 0:
        return np.full(len(sh), np.nan), None
    b = robust_fit(x[m], sh[m], np.sqrt(n[m]))
    r = sh[m] - np.polyval(b, x[m])
    inl = x[m][np.abs(r) < 3 * mad(r)]
    lo, hi = np.quantile(inl if len(inl) >= 10 else x[m], [0.001, 0.999])
    M.update(b=b, lo=lo, hi=hi)
    return np.polyval(b, np.clip(x, lo, hi)), M


def apply_model(M, X):
    if M["mode"] == "mean":
        x = np.nanmean((X - M["med"]) * M["sign"], axis=1)
    else:
        Z = np.c_[np.ones(len(X)), np.where(np.isfinite(X), X, M["med"]) - M["med"]]
        x = np.where(np.isfinite(X).any(axis=1), Z @ M["beta"], np.nan)
    return np.polyval(M["b"], np.clip(x, M["lo"], M["hi"]))


def spread_fit(resid, n, pq, form):
    """var = a2*g + c*pq(1-pq)/n, g = 1 (form 1, the tool's) or (pq(1-pq))^2 (form 2). -> (a2, c)"""
    v0 = pq * (1 - pq)
    d = pd.DataFrame({"r": resid, "x": v0 / n, "g": 1.0 if form == 1 else v0 ** 2})
    nb = pd.qcut(n, min(15, max(3, len(d) // 150)) if form == 1 else min(8, max(3, len(d) // 400)), duplicates="drop", labels=False)
    key = [nb] if form == 1 else [nb, pd.qcut(v0, min(5, max(2, len(d) // 2000)), duplicates="drop", labels=False)]
    rows = [(mad(b.r.values) ** 2, b.g.median(), b.x.median(), len(b)) for _, b in d.groupby(key) if len(b) >= 20]
    if len(rows) < 2:
        return float(max(mad(resid) ** 2, 1e-8)) / (1 if form == 1 else float(np.median(v0 ** 2))), 0.0
    v, g, x, w = map(np.array, zip(*rows))
    sw = np.sqrt(w)
    coef = np.linalg.lstsq(np.c_[g, x] * sw[:, None], v * sw, rcond=None)[0]
    a2, c = coef
    if a2 <= 0 or c <= 0:
        if a2 <= 0:
            a2, c = 1e-8 if form == 1 else 1e-6, max(float((w * v * x).sum() / (w * x * x).sum()), 0.0)
        else:
            a2, c = max(float((w * v * g).sum() / (w * g * g).sum()), 1e-8), 0.0
    return float(a2), float(c)


def one_pass(K, V, pred, excl, masked, forms, sim=None, keep_models=False):
    T = totals(K, V)
    msum = None
    if K.muni is not None:
        msum = {c: np.array([np.bincount(K.muni, weights=np.nan_to_num(V[c][:, j]), minlength=K.muni.max() + 1) for j in range(V[c].shape[1])]).T for c in V if K.contests[c].get("test")}
    parts, models = [], {}
    for u, (c, s, g, A, B, idx) in enumerate(K.units):
        C = K.contests[c]
        a, b = V[c][idx, A], V[c][idx, B]
        if sim is not None and u in sim:
            pos, sa, sb = sim[u]
            a, b = a.copy(), b.copy(); a[pos], b[pos] = sa, sb
        n = a + b
        sh = a / np.where(n > 0, n, np.nan)
        ok = (n >= MIN_N) & np.isfinite(sh)
        if ok.sum() < 30:
            continue
        mode, srcs = C["srcs"][pred]
        X = feats(K, V, T, c, s, A, B, idx, srcs, masked, msum)
        fit = ok & ~excl[u]
        p, M = fit_unit(np.where(ok, sh, 0.0), np.where(ok, n, 1.0), X, ok, fit, mode)
        if M is None:
            continue
        if keep_models:
            models[u] = M
        ref = C.get("ref")
        if ref:
            ratio = T[c][idx] / np.where(T[ref][idx] > 0, T[ref][idx], np.nan)
            want = np.nanmedian(ratio[ok]) * T[ref][idx]
            tot_ok = np.abs(T[c][idx] - want) <= np.maximum(8, 0.12 * want)
        else:
            tot_ok = np.ones(len(idx), bool)
        m = ok
        parts.append(np.c_[np.full(m.sum(), u), idx[m], np.flatnonzero(m), a[m], b[m], p[m], tot_ok[m]])
    cols = ["u", "i", "pos", "a", "b", "pred", "tot_ok"]
    L = pd.DataFrame(np.concatenate(parts), columns=cols)
    L[["u", "i", "pos"]] = L[["u", "i", "pos"]].astype(int)
    L["tot_ok"] = L.tot_ok.astype(bool)
    L["c"] = [K.units[u][0] for u in L.u]
    L["n"] = L.a + L.b
    L["share"] = L.a / L.n
    L["nopred"] = ~np.isfinite(L.pred)
    L["floor"] = np.minimum(L.pred, 1 - L.pred) * L.n < FLOOR
    S = L[~L.nopred & ~L.floor].copy()
    S["resid"] = S.share - S.pred
    S["pq"] = np.clip(S.pred, 0.02, 0.98)
    S["a2"], S["cf"], S["g"] = 0.0, 0.0, 1.0
    fits = {}
    for c, d in S.groupby("c"):
        f = forms.get(c, 1)
        a2, cf = spread_fit(d.resid.values, d.n.values, d.pq.values, f)
        fits[c] = (f, a2, cf)
        S.loc[d.index, "a2"], S.loc[d.index, "cf"] = a2, cf
        if f == 2:
            S.loc[d.index, "g"] = (d.pq * (1 - d.pq)) ** 2
    S["sd"] = np.sqrt(S.a2 * S.g + S.cf * S.pq * (1 - S.pq) / S.n)
    S["z"] = S.resid / S.sd
    return L, S, fits, models, T, msum


def run(K, V, pred="named", far=6.0, forms=None, sim=None, rounds=5, group=True):
    """The whole check. -> dict with S (scored counts), L (all counts of 25+), marks, fits."""
    forms = forms or {}
    excl = {u: np.zeros(len(K.units[u][5]), bool) for u in range(len(K.units))}
    masked = {c: np.zeros(K.n, bool) for c in V}
    can_mask = {c: any(src[0] in ("shares", "first", "pair") and src[1] == c for C in K.contests.values() if C.get("test") for src in C["srcs"][pred][1]) for c in V}
    for r in range(rounds):
        last = r == rounds - 1
        L, S, fits, models, T, msum = one_pass(K, V, pred, excl, masked, forms, sim, keep_models=True)
        F = S[S.z.abs() >= far]
        new = F[~np.array([excl[u][p] for u, p in zip(F.u, F.pos)], bool)] if len(F) else F
        if new.empty or last:
            break
        worst = new.loc[new.z.abs().groupby(new.i).idxmax()]
        for u, p, i, c in zip(worst.u, worst.pos, worst.i, worst.c):
            excl[u][p] = True
            if can_mask[c]:
                masked[c][i] = True
    S["far"] = S.z.abs() >= far
    S["d"] = ((1 - S.share) - S.pred) / S.sd
    S["zrev"] = (1 - 2 * S.pred).abs() / S.sd
    S["exfit"] = S.tot_ok & (S.d.abs() <= NEAR)
    S["seen"] = S.tot_ok & (S.zrev >= far + NEAR)
    S["A"] = [K.units[u][3] for u in S.u]
    S["B"] = [K.units[u][4] for u in S.u]
    out = {"L": L, "S": S, "fits": fits, "far": far, "rounds": r + 1}
    # Events: far pairs at one poll in one contest that a single swap explains count once.
    events, marks = {}, 0
    Fg = S[S.far]
    for (i, c), d in Fg.groupby(["i", "c"]):
        if K.contests[c]["V"].shape[1] == 2 or sim is not None or not group:
            ev = [(int(r_.A), int(r_.B)) for r_ in d.itertuples() if r_.exfit]
            if K.contests[c]["V"].shape[1] == 2 and ev:
                events[i, c] = ev[0]
            marks += len(d)
            continue
        found = None
        for r_ in d[d.exfit].assign(ad=lambda x: x.d.abs()).sort_values("ad").head(3).itertuples():
            A, B = int(r_.A), int(r_.B)
            V[c][i, [A, B]] = V[c][i, [B, A]]
            T1 = {k: (T[k] if k != c else None) for k in T}
            still = False
            for u in K.by_cg[c, K.grp[i]]:
                if u not in models:
                    continue
                _, s, g, A2, B2, idx = K.units[u]
                a, b = V[c][i, A2], V[c][i, B2]
                if not (a + b >= MIN_N):
                    continue
                one = np.array([i])
                X = feats(K, V, T, c, s, A2, B2, one, K.contests[c]["srcs"][pred][1], masked, msum)
                p = float(apply_model(models[u], X)[0])
                if not np.isfinite(p) or min(p, 1 - p) * (a + b) < FLOOR:
                    continue
                f, a2, cf = fits[c]
                pq = min(max(p, 0.02), 0.98)
                sd = np.sqrt(a2 * (1 if f == 1 else (pq * (1 - pq)) ** 2) + cf * pq * (1 - pq) / (a + b))
                if abs(a / (a + b) - p) / sd >= far:
                    still = True
                    break
            V[c][i, [A, B]] = V[c][i, [B, A]]
            if not still:
                found = (A, B)
                break
        if found:
            events[i, c] = found
            marks += 1
        else:
            marks += len(d)
    out["events"], out["marks"] = events, marks
    return out


def calibration(S):
    """Robust spread of z in 5 share bands x 5 size bands, cells of 500+. -> {contest: [cell values]}"""
    res = {}
    for c, d in S.groupby("c"):
        pb = pd.qcut(np.minimum(d.pred, 1 - d.pred), 5, duplicates="drop", labels=False)
        nb = pd.qcut(d.n, 5, duplicates="drop", labels=False)
        res[c] = [round(float(mad(b.z.values)), 3) for _, b in d.groupby([pb, nb]) if len(b) >= 500]
    return res


def outside(cells):
    return sum(1 for v in cells if not 0.80 <= v <= 1.25)


def choose_forms(K, V, pred, far=6.0):
    """Problem 4: keep the tool's spread form unless it has a cell outside 0.80-1.25 and the second form has fewer."""
    r1 = run(K, V, pred, far, group=False)
    c1 = calibration(r1["S"])
    bad = [c for c, cells in c1.items() if outside(cells)]
    forms, note = {}, {c: {"form": 1, "cells": c1[c]} for c in c1}
    if bad:
        r2 = run(K, V, pred, far, forms={c: 2 for c in bad}, group=False)
        c2 = calibration(r2["S"])
        for c in bad:
            if outside(c2.get(c, [])) < outside(c1[c]):
                forms[c] = 2
                note[c] = {"form": 2, "cells": c2[c], "form1_cells": c1[c]}
    return forms, note


def simulate(K, V, base, pred, forms, seed, far=6.0):
    """A made-up file: every scored count redrawn from the fitted model (its own ballots, no errors), then the whole check."""
    rng = np.random.default_rng(seed)
    S = base["S"]
    p = np.clip(S.pred.values, 0.001, 0.999)
    n = S.n.values.astype(int)
    vb = (S.a2 * S.g + (S.cf - 1) * S.pq * (1 - S.pq) / S.n).values / np.maximum(1 - 1 / n, 0.5)
    vb = np.clip(vb, 0, 0.95 * p * (1 - p))
    nu = np.where(vb > 0, p * (1 - p) / np.maximum(vb, 1e-12) - 1, np.inf)
    pi = np.where(np.isfinite(nu), rng.beta(np.maximum(p * np.minimum(nu, 1e9), 1e-6), np.maximum((1 - p) * np.minimum(nu, 1e9), 1e-6)), p)
    a = rng.binomial(n, pi).astype(float)
    sim = {u: (d.pos.values, a[d["_k"].values], (n - a)[d["_k"].values]) for u, d in S.assign(_k=np.arange(len(S))).groupby("u")}
    return run(K, V, pred, far, forms, sim=sim)


def band(n):
    for lo, hi in BANDS:
        if lo <= n <= hi:
            return f"{lo}-{hi}" if hi < 10**8 else f"{lo}+"
    return "under 25"


def plant(K, V0, base, preds, forms, seeds=range(1, 11), far=6.0, only=None):
    """Swap two numbers at random counts, rerun everything, see what is said. Plants are drawn from the first
    predictor's scored, unmarked counts (only: a set of contests to plant in). -> {pred: tallies}"""
    S0 = {p: base[p]["S"].set_index(["u", "i"]) for p in preds}
    pool = base[preds[0]]["S"]
    pool = pool[~pool.far & (pool.c.isin(only) if only else True)]
    k = int(min(300, max(10, 0.005 * len(pool))))
    T = {p: {"planted": 0, "seen": 0, "caught_seen": 0, "marked_seen": 0, "unseen": 0, "caught_unseen": 0, "new_marks_elsewhere": 0, "hidden": 0,
             "other_contest_marked": 0, "by_band": {}, "by_contest": {}, "by_pair": {}} for p in preds}
    for seed in seeds:
        rng = np.random.default_rng(seed)
        pick = pool.iloc[rng.permutation(len(pool))].drop_duplicates("i").head(k)
        V = {c: v.copy() for c, v in V0.items()}
        for r in pick.itertuples():
            V[r.c][r.i, [r.A, r.B]] = V[r.c][r.i, [r.B, r.A]]
        planted_polls = set(pick.i)
        for p in preds:
            R = run(K, V, p, far, forms[p])
            S1 = R["S"]
            far1 = S1[S1.far]
            fk = set(zip(far1.u, far1.i))
            far_ic = set(zip(far1.i, far1.c))
            t = T[p]
            for r in pick.itertuples():
                if (r.u, r.i) not in S0[p].index:
                    continue
                b0 = S0[p].loc[(r.u, r.i)]
                if b0.far:
                    continue
                seen = bool(b0.seen)
                caught = R["events"].get((r.i, r.c)) == (r.A, r.B)
                marked = (r.u, r.i) in fk
                t["planted"] += 1
                t["seen" if seen else "unseen"] += 1
                t["caught_seen" if seen else "caught_unseen"] += caught
                if seen:
                    t["marked_seen"] += marked
                    pair_name = K.contests[r.c]["opts"][r.A][:14] + " v " + K.contests[r.c]["opts"][r.B][:14] if K.n_styles == 1 else "largest two" if {r.A, r.B} == set(K.top2[r.c, K.style[r.i]]) else "other pairs"
                    for key, name in ((band(r.n), "by_band"), (r.c, "by_contest"), (pair_name, "by_pair")):
                        bb = t[name].setdefault(key, [0, 0]); bb[0] += 1; bb[1] += caught
                    t["other_contest_marked"] += any((r.i, c2) in far_ic for c2 in V if c2 != r.c)
            f0 = base[p]["S"]; f0 = f0[f0.far]
            k0 = set(zip(f0.u, f0.i))
            t["new_marks_elsewhere"] += sum(1 for (u, i) in fk - k0 if i not in planted_polls)
            t["hidden"] += len(k0 - fk)
    for p in preds:
        t = T[p]
        t["catch_rate_seen"] = round(t["caught_seen"] / max(t["seen"], 1), 4)
        t["marked_rate_seen"] = round(t["marked_seen"] / max(t["seen"], 1), 4)
        t["other_contest_marked_rate"] = round(t["other_contest_marked"] / max(t["seen"], 1), 4)
        t["by_band"] = {k_: {"plants": v[0], "caught": v[1], "rate": round(v[1] / v[0], 4)} for k_, v in sorted(t["by_band"].items(), key=lambda kv: int(kv[0].split("-")[0].rstrip("+")))}
        t["by_pair"] = {k_: {"plants": v[0], "caught": v[1], "rate": round(v[1] / v[0], 4)} for k_, v in t["by_pair"].items()}
        t["by_contest"] = {k_: {"plants": v[0], "caught": v[1], "rate": round(v[1] / v[0], 4)} for k_, v in t["by_contest"].items()}
    return T


def ordinary_tail(az, far=6.0):
    edges = np.arange(3, 5.51, 0.5); cnt = np.histogram(az, edges)[0]
    if (cnt <= 0).any():
        return None
    slope, icpt = np.polyfit(edges[:-1] + 0.25, np.log(cnt), 1)
    ps, pi = np.polyfit(np.log(edges[:-1] + 0.25), np.log(cnt), 1)
    if slope >= 0:
        return None
    vals = [float(np.exp(icpt + slope * (far + 0.25)) / (1 - np.exp(slope * 0.5))), float(np.exp(pi + ps * np.log(np.arange(far, 200, 0.5) + 0.25)).sum())]
    return [round(min(vals), 1), round(max(vals), 1)]


def describe(K, R, contests=None):
    """The comparable numbers of one run, over the given contests (default: all tested)."""
    L, S = R["L"], R["S"]
    if contests:
        L, S = L[L.c.isin(contests)], S[S.c.isin(contests)]
    far = S[S.far]
    ev = {k: v for k, v in R["events"].items() if not contests or k[1] in contests}
    marks = sum(1 if (i, c) in ev and K.contests[c]["V"].shape[1] > 2 else len(d) for (i, c), d in far.groupby(["i", "c"]))
    az = S.z.abs().values
    tail = {f"{lo}-{lo+1}": int(((az >= lo) & (az < lo + 1)).sum()) for lo in (3, 4, 5)}
    tail["6+"] = int((az >= 6).sum())
    n = len(L)
    return {"counts_25plus": n, "lost_nothing_to_predict_from": int(L.nopred.sum()), "lost_tiny_option": int((L.floor & ~L.nopred).sum()),
            "scored": len(S), "lost_total_not_usual": int((~S.tot_ok).sum()), "lost_too_close_to_even": int((S.tot_ok & ~S.seen).sum()),
            "can_be_seen": int(S.seen.sum()), "share_can_be_seen": round(float(S.seen.sum() / max(n, 1)), 4),
            "far_pairs": len(far), "marks": int(marks), "marks_per_10k": round(1e4 * marks / max(len(S), 1), 2),
            "far_pairs_per_10k": round(1e4 * len(far) / max(len(S), 1), 2),
            "exchange_events": len(ev), "marked_polls": int(far.i.nunique()), "polls": int(S.i.nunique()),
            "marked_polls_per_10k": round(1e4 * far.i.nunique() / max(S.i.nunique(), 1), 2),
            "tail": tail, "ordinary_6plus": ordinary_tail(az), "robust_spread_of_z": round(float(mad(S.z.values)), 3),
            "median_sd_points": round(100 * float(S.sd.median()), 2), "spread_fits": {c: R["fits"][c] for c in R["fits"] if not contests or c in contests}}
