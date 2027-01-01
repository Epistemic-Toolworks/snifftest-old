"""The check: is each published count in line with the same poll's other answers?

A "count" is one question at one poll: two numbers, one for each option. The check needs a vote with three or more
two-option questions answered by the same voters at the same polls.

In order:
  1. Predict. Each question's first-option share at a poll is predicted from the poll's shares on the other
     questions: their mean, put through a line of best fit (a curve of degree 2) fitted over all polls, weighted by
     size, with the worst misfits left out of the fit. A question that runs against the one being predicted is turned
     round (1 - share) before averaging.
  2. Measure the spread. How far counts usually sit from their prediction is measured from the counts themselves, as
     variance = floor^2 + factor * p(1-p)/n: a floor between polls plus noise that shrinks as a poll gets bigger.
  3. Leave out the far ones. A count 6 or more standard deviations from its prediction is left out of the predictions
     for the poll's other questions and out of the fitted curves, one at a time, worst first, and steps 1 and 2 are
     repeated until the list stops changing.
  4. Sort each far count (an "anomaly") by the fault that would explain it, first match wins: same_numbers,
     between_areas, swapped, one_digit, total_off, unexplained.
  5. A poll with more than half its questions far is set apart as a "row" poll: the check predicts each count from
     the poll's other counts, so it cannot say which side of such a poll is wrong.

Counts with fewer than 25 valid ballots are not checked.

This file needs numpy and pandas and nothing else. It reads no files and opens no network connection.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_N = 25
FAR = 6.0    # measured spreads from the prediction
NEAR = 3.0   # a swap fits if the reversed share is within this many spreads of the prediction
MIRROR = 4.0 # mixed with another poll needs another poll at the place at least this many spreads off the opposite way
DEG = 2
FAR_KINDS = ["swapped", "one_digit", "between_areas", "total_off", "same_numbers", "unexplained"]
mad = lambda x: 1.4826 * np.median(np.abs(x - np.median(x)))


@dataclass(frozen=True)
class Profile:
    name: str
    predictors: dict | None = None
    align: bool = True
    curve_by_type: tuple = ()
    spread_label: dict | None = None
    min_group: int = 150
    leave_out: str = "worst_first"
    clamp: bool = True
    center: bool = False            # subtract each predictor's median before averaging
    share_from_options: bool = False  # share = first / (first + second), not first / valid
    strict_same: bool = False       # "same numbers" only when the matching count is itself in line
    row_rule: bool = False          # units with more than half their questions marked are set apart
    type_curves: bool = False       # every question's curve fitted per unit type, where a type has min_group units


GENERAL = Profile("general")
# The one rule this program runs.
RULE = Profile("general-v2", center=True, share_from_options=True, strict_same=True, row_rule=True, type_curves=True)


def wide(u):
    """Long rows (one per unit x question) -> share, valid, option 1, option 2 as unit x question tables, and unit facts.
    Needs columns unit, q, share, valid, opt1, opt2, unit_type; `place` is optional (units counted in one building)."""
    Q = sorted(u.q.unique())
    s = u.pivot_table(index="unit", columns="q", values="share", aggfunc="first")[Q]
    idx = s.index
    piv = lambda col: u.pivot_table(index="unit", columns="q", values=col, aggfunc="first").reindex(idx)[Q]
    n, o1, o2 = piv("valid"), piv("opt1"), piv("opt2")
    keep = [c for c in u.columns if c not in ("q", "share", "valid", "opt1", "opt2", "spoiled", "declined", "rejected")]
    meta = u.drop_duplicates("unit").set_index("unit")[[c for c in keep if c != "unit"]].loc[idx]
    if "place" not in meta:
        meta["place"] = meta.index
    return s, n, o1, o2, meta


def robust_fit(x, y, w):
    b = np.polyfit(x, y, DEG, w=w)
    for _ in range(2):  # drop the worst residuals so far counts don't bend the curve, refit
        r = y - np.polyval(b, x)
        keep = np.abs(r) < 3 * (1.4826 * np.median(np.abs(r)))
        b = np.polyfit(x[keep], y[keep], DEG, w=w[keep])
    return b


def predict(s, n, meta, P, masked=None, curves=None, turned=None):
    """-> {q: (x, pred)}: x is the mean of the unit's predictor questions. masked: set of (unit, q) left out of
    predictors and fits. curves, turned: filled, if given, with the fitted coefficients and with which predictors were
    turned round for each question."""
    Q = list(s.columns)
    col = {q: j for j, q in enumerate(Q)}
    arr = s.values.astype(float)
    narr = n.values.astype(float)
    arr_pred = arr.copy()
    pos = {k: i for i, k in enumerate(s.index)}
    by_q = {}
    for unit, q in masked or ():
        if unit in pos:
            arr_pred[pos[unit], col[q]] = np.nan
            by_q.setdefault(q, []).append(pos[unit])
    types = meta.unit_type.values
    type_names = list(pd.unique(types))
    out = {}
    for j, q in enumerate(Q):
        pj = [col[k] for k in (P.predictors[q] if P.predictors else [k for k in Q if k != q])]
        X = arr_pred[:, pj]
        if P.align:
            X = X.copy()
            flips = []
            for c, k in enumerate(pj):
                ok = np.isfinite(arr_pred[:, j]) & np.isfinite(X[:, c]) & (narr[:, j] >= MIN_N)
                if ok.sum() >= 30:
                    with np.errstate(all="ignore"):
                        r = np.corrcoef(arr_pred[ok, j], X[ok, c])[0, 1]
                    if r < 0:
                        X[:, c] = 1 - X[:, c]
                        flips.append(Q[k])
            if turned is not None:
                turned[q] = flips
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                if P.center:
                    X = X - np.nanmedian(X, axis=0)
                x = np.nanmean(X, axis=1)
        nq = narr[:, j]
        pred = np.full(len(x), np.nan)
        by_type = q in P.curve_by_type
        splits = [(t, types == t) for t in type_names] if by_type else [(None, np.ones(len(x), bool))]
        if P.type_curves and len(type_names) > 1:   # all units first, then each type large enough overwrites its own
            base_ok = np.isfinite(arr[:, j]) & np.isfinite(x) & (nq >= MIN_N)
            splits = [(None, np.ones(len(x), bool))] + [(t, types == t) for t in type_names if (base_ok & (types == t)).sum() >= max(P.min_group, 30)]
        for name, m in splits:
            ok = m & np.isfinite(arr[:, j]) & np.isfinite(x) & (nq >= MIN_N)
            if ok.sum() < 30:
                continue
            fit_ok = ok.copy()
            fit_ok[by_q.get(q, [])] = False
            b = robust_fit(x[fit_ok], arr[fit_ok, j], np.sqrt(nq[fit_ok]))
            if P.clamp:
                r = arr[fit_ok, j] - np.polyval(b, x[fit_ok])
                inl = x[fit_ok][np.abs(r) < 3 * (1.4826 * np.median(np.abs(r)))]
                lo, hi = np.quantile(inl, [0.001, 0.999])   # the range holding 99.8% of the units the curve fits
                pred[m] = np.polyval(b, np.clip(x[m], lo, hi))
            else:
                pred[m] = np.polyval(b, x[m])
            if curves is not None:
                if by_type or (P.type_curves and len(type_names) > 1):
                    curves.setdefault(q, {})[str(name)] = [float(c) for c in b]
                else:
                    curves[q] = [float(c) for c in b]
        out[q] = (x, pred)
    return out


def spread_model(L, by=("sgrp",)):
    """Fit var(resid) = a^2 + c * p(1-p)/n in each group, from robust spreads of bins of size. -> {group: (a2, c)}."""
    fits = {}
    for key, g in L.groupby(list(by)):
        g = g[np.isfinite(g.resid)]
        bins = pd.qcut(g.n, min(15, max(3, len(g) // 150)), duplicates="drop")
        rows = []
        for _, b in g.groupby(bins, observed=True):
            r = b.resid.values
            v = (1.4826 * np.median(np.abs(r - np.median(r)))) ** 2
            rows.append((v, np.median(b.pq * (1 - b.pq) / b.n), len(b)))
        v, xb, w = map(np.array, zip(*rows))
        A = np.c_[np.ones_like(xb), xb] * np.sqrt(w)[:, None]
        coef, *_ = np.linalg.lstsq(A, v * np.sqrt(w), rcond=None)
        if len(coef) < 2 or not np.all(np.isfinite(coef)):
            coef = np.array([float(np.average(v, weights=w)), 0.0])
        a2, c = max(coef[0], 1e-6), max(coef[1], 0.0)
        if coef[0] <= 0 or coef[1] <= 0:  # fall back to one free term at a time
            c = max(float((w * v * xb).sum() / (w * xb * xb).sum()), 0.0) if coef[0] <= 0 else 0.0
            a2 = max(float(np.average(v, weights=w)), 1e-6) if coef[1] <= 0 else 1e-6
        fits[key if isinstance(key, tuple) else (key,)] = (float(a2), float(c))
    return fits


def spread_groups(L, P):
    """The spread group of each scored count: its question's label and its unit type; small unit types share one."""
    lab = L.q.map(P.spread_label).astype(str) if P.spread_label else "Q" + L.q.astype(str)
    g = lab + " " + L.unit_type.astype(str)
    if P.min_group:
        size = g.map(g.value_counts())
        small = size < P.min_group
        if small.any():
            g = g.where(~small, lab + " other types")
            size = g.map(g.value_counts())
            still = (size < P.min_group) & small
            if still.any():   # the small types together are still too few: they join the question's largest group
                biggest = g[~small].groupby(lab[~small]).agg(lambda x: x.value_counts().index[0]) if (~small).any() else pd.Series(dtype=str)
                g = g.where(~still, lab.map(biggest).fillna(g))
    return g


def score(s, n, o1, o2, meta, P, masked=None, curves=None, turned=None):
    """One pass: predictions, measured spread, standard scores. -> long table (25+ valid ballots), spread fits."""
    Pr = predict(s, n, meta, P, masked, curves, turned)
    parts = []
    for q in s.columns:
        x, pred = Pr[q]
        parts.append(pd.DataFrame({"unit": s.index, "q": q, "share": s[q].values, "n": n[q].values, "o1": o1[q].values, "o2": o2[q].values, "x": x, "pred": pred}))
    L = pd.concat(parts, ignore_index=True)
    L = L.merge(meta[["unit_type", "place"]], left_on="unit", right_index=True)
    L = L[(L.n >= MIN_N) & np.isfinite(L.pred) & np.isfinite(L.share)].copy()
    L["resid"] = L.share - L.pred
    L["pq"] = np.clip(L.pred, 0.02, 0.98)
    L["sgrp"] = spread_groups(L, P)
    fits = spread_model(L, by=("sgrp",))
    a2 = L.sgrp.map(lambda k: fits[(k,)][0]).values
    c = L.sgrp.map(lambda k: fits[(k,)][1]).values
    L["sd"] = np.sqrt(a2 + c * L.pq * (1 - L.pq) / L.n)
    L["z"] = L.resid / L.sd
    return L, fits


def iterate(s, n, o1, o2, meta, P, far=FAR, rounds=6, curves=None, turned=None):
    """Score, leave far counts out of predictors and fits, rescore; until the list is stable.
    -> long table, spread fits, rounds used, the set of (unit, q) left out."""
    masked = set()
    if P.leave_out == "all":
        for i in range(rounds):
            if curves is not None:
                curves.clear()
            L, fits = score(s, n, o1, o2, meta, P, masked, curves, turned)
            new = {(r.unit, r.q) for r in L[L.z.abs() >= far].itertuples()}
            if new == masked:
                break
            masked = new
        return L, fits, i + 1, masked
    # Worst first: a count once left out stays out, so this always ends. Every count, left out or not, is still scored
    # against the others in the last pass, and only those far in that pass are listed.
    limit = 4 * len(s.columns) + 10
    for i in range(limit + 1):
        if curves is not None:
            curves.clear()
        L, fits = score(s, n, o1, o2, meta, P, masked, curves, turned)
        F = L[L.z.abs() >= far]
        new = F[[k not in masked for k in zip(F.unit, F.q)]]
        if new.empty or i == limit:
            break
        worst = new.loc[new.z.abs().groupby(new.unit).idxmax()]
        masked |= set(zip(worst.unit, worst.q))
    return L, fits, i + 1, masked


def finish(L, u):
    """Adds distance from an exact reversal (d), the unit's usual number of valid ballots (vmed), whether this count's
    total is in line with it (tot_ok), the far mark, and how far a reversal would move the count (zrev)."""
    L["lean"] = 1 - 2 * L.pred
    L["f"] = L.resid / L.lean                         # 0 = as predicted, 1 = exactly reversed
    L["d"] = (L.f - 1) * L.lean.abs() / L.sd          # spreads from an exact reversal (negative = short of it)
    vm = u.pivot_table(index="unit", columns="q", values="valid", aggfunc="first")
    vmed = {}
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            for q in vm.columns:
                rest = vm.drop(columns=q).values
                vmed[q] = pd.Series(np.nanmedian(rest, axis=1) if rest.shape[1] else np.full(len(vm), np.nan), index=vm.index)
    L["vmed"] = [float(vmed[q][unit]) for unit, q in zip(L.unit, L.q)]
    L["tot_ok"] = (L.n - L.vmed).abs() <= np.maximum(8, 0.12 * L.vmed)
    L["far"] = L.z.abs() >= FAR
    L["zrev"] = L.lean.abs() / L.sd


def digit_edits(v):
    """Every number one keystroke from v: one digit changed, dropped or added."""
    t = str(int(v)); out = set()
    for i in range(len(t)):
        for d in "0123456789":
            if d != t[i]: out.add(t[:i] + d + t[i + 1:])
        if len(t) > 1: out.add(t[:i] + t[i + 1:])
    for i in range(len(t) + 1):
        for d in "0123456789": out.add(t[:i] + d + t[i:])
    return sorted({int(x) for x in out if x and (x == "0" or x[0] != "0")} - {int(v)})


def one_digit(o1, o2, pred, target_total, fit):
    """A one-keystroke change to either number that restores both the unit's usual total and its predicted share.
    -> (which number, as published, as it would be, spreads from the prediction) or None."""
    best = None
    if not np.isfinite(target_total):
        return None
    for which, a, b in (("first", o1, o2), ("second", o2, o1)):
        for e in digit_edits(a):
            tot = e + b
            if tot < MIN_N or abs(tot - target_total) > max(3, 0.04 * target_total):
                continue
            share = (e if which == "first" else b) / tot
            zz = abs(share - pred) / fit(share_pred=pred, n=tot)
            if zz <= NEAR and (best is None or zz < best[3]):
                best = (which, int(a), int(e), zz)
    return best


def classify(L, u, meta, fits, strict_same=False):
    """Sorts every far count by kind. -> the far rows with `kind` and `fix`."""
    far = L[L.far].copy()
    far_keys = set(zip(far.unit, far.q))
    fitmap = {k[0]: v for k, v in fits.items()}

    def sd_for(row):
        a2, c = fitmap[row.sgrp]
        return lambda share_pred, n: np.sqrt(a2 + c * np.clip(share_pred, .02, .98) * (1 - np.clip(share_pred, .02, .98)) / n)

    pair = u.set_index(["unit", "q"])[["opt1", "opt2"]]
    place_units = meta.groupby("place").apply(lambda d: list(d.index), include_groups=False)
    Lk = L.set_index(["unit", "q"])
    kinds, fixes = [], []
    for r in far.itertuples():
        mine = pair.loc[r.unit]
        same = [q for q in mine.index if q != r.q and mine.loc[q, "opt1"] == r.o1 and mine.loc[q, "opt2"] == r.o2 and r.n >= MIN_N]
        if strict_same:
            same = [q for q in same if (r.unit, q) not in far_keys]
        sibs = [x for x in place_units[r.place] if x != r.unit and (x, r.q) in Lk.index]
        own = r.o1 - r.pred * r.n
        oth = sum(Lk.loc[(x, r.q), "o1"] - Lk.loc[(x, r.q), "pred"] * Lk.loc[(x, r.q), "n"] for x in sibs)
        offset = -oth / own if sibs and own else 0.0
        mirrors = [x for x in sibs if Lk.loc[(x, r.q), "z"] * r.z < 0 and abs(Lk.loc[(x, r.q), "z"]) >= MIRROR]
        od = one_digit(r.o1, r.o2, r.pred, r.vmed, sd_for(r))
        if same:
            k, fix = "same_numbers", {"same_as": same[0]}
        elif mirrors and 0.5 <= offset <= 1.5:
            k, fix = "between_areas", {"other_areas": len(sibs), "offset": round(float(offset), 2), "mirrors": len(mirrors)}
        elif r.tot_ok and abs(r.d) <= NEAR:
            k, fix = "swapped", {}
        elif od:
            k, fix = "one_digit", {"which": od[0], "from": od[1], "to": od[2]}
        elif not r.tot_ok:
            k, fix = "total_off", {}
        else:
            k, fix = "unexplained", {}
        kinds.append(k); fixes.append(fix)
    far["kind"], far["fix"] = kinds, fixes
    return far


def run(u, P=RULE):
    """The whole check on one vote. u: long rows (unit, q, opt1, opt2, valid, unit_type[, place]).
    -> L (every scored count, with kind, at_risk and first_ahead), far rows, facts about the run."""
    u = u.copy()
    if P.share_from_options:
        tot = u.opt1 + u.opt2
        u["share"] = u.opt1 / tot.where(tot > 0)
    elif "share" not in u:
        u["share"] = u.opt1 / u.valid.where(u.valid > 0)
    s, n, o1, o2, meta = wide(u)
    curves, turned = {}, {}
    L, fits, rounds, masked = iterate(s, n, o1, o2, meta, P, curves=curves, turned=turned)
    finish(L, u)
    far = classify(L, u, meta, fits, P.strict_same)
    L["kind"] = ""
    L.loc[far.index, "kind"] = far.kind
    # Row units: more than half of the unit's questions are far or have nothing left to be predicted from.
    big = u[(u.valid >= MIN_N) & u.share.notna()]
    nq = big.groupby("unit").size()
    nscored = L.groupby("unit").size().reindex(nq.index).fillna(0)
    nfar = L[L.far].groupby("unit").size().reindex(nq.index).fillna(0)
    marked = nfar + (nq - nscored)
    rows = set(nq.index[(marked > nq / 2) & (nfar > 0)]) if P.row_rule else set()
    L["row"] = L.unit.isin(rows)
    far["row"] = far.unit.isin(rows)
    L["exch"] = (L.kind == "swapped") & ~L.row
    # Where a swap could be seen: usual valid ballots, a reversal of at least FAR + NEAR spreads, and the count is
    # either swapped or not far at all (a far count of another kind is in neither side of a rate).
    L["at_risk"] = L.tot_ok & (L.zrev >= FAR + NEAR) & (L.exch | ~L.far) & ~L.row
    L["first_ahead"] = L.pred > 0.5
    scored = set(zip(L.unit, L.q))
    big = u[(u.valid >= MIN_N) & u.share.notna()]
    facts = {"profile": P.name, "rounds": rounds, "left_out": len(masked), "row_units": len(rows),
             "row_far_counts": int(far.row.sum()),
             "not_scorable": int(sum((a, b) not in scored for a, b in zip(big.unit, big.q))), "fits": {k[0]: v for k, v in fits.items()}, "curves": curves, "turned": turned,
             "units": int(len(s)), "questions": [int(q) if isinstance(q, (int, np.integer)) else q for q in s.columns]}
    return L, far, facts
