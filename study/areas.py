"""The area check: has a whole area's two columns been exchanged? (PREREGISTRATION.md, dated line of 19 December 2026.)
EXPLORATORY: written after test C1 showed that a whole county with Yes and No reversed draws no mark from the
poll-by-poll checks (each precinct is only a little out of line; all 834 lean the same way). Its definition and
cut-offs were fixed before it was run on anything but that one known case.

For each contest with two options, in a file with other contests and at least 10 areas of 10 or more usable polls:
  1. s = first option's share of the two, at polls with 25 or more votes on the contest.
  2. Second opinion: s predicted from the other contests' shares at the same poll (least squares, weighted by votes),
     fitted WITHOUT the area being looked at, so a reversed area cannot teach the fit its own reversal.
  3. For each area: r = how far the area's votes sit from the prediction (share points, weighted by votes), and
     r' = the same after exchanging the two columns.
  4. tau = the usual spread of r over areas (1.4826 x the median distance from the median).
  5. Mark the area on that contest when |r| >= 3 tau and |r'| <= 1.5 tau. Stricter rule: |r| >= 4 tau.

  python -I areas.py scan  <reader> <arg> <data root>
  python -I areas.py plant <reader> <arg> <data root> [--seeds=20]     one whole area reversed on one contest per run
  python -I areas.py all   <data root> [--tables=<folder>] [--seeds=20]  every file in sweep_files.csv the check can read
Results go to <data root>/_derived/areas/ (they name real places)."""
import csv
import importlib
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "readers"))

LOOSE, STRICT, BACK = 3.0, 4.0, 1.5
MIN_POLLS, MIN_AREAS, MIN_VOTES, RIDGE = 10, 10, 25, 1e-6
BANDS = [(0, .05, "under 5 points"), (.05, .10, "5 to 10"), (.10, .20, "10 to 20"), (.20, 9, "20 or more")]


def table(reader, arg, root):
    t = importlib.import_module(reader).read(root, arg)
    V = {c: np.asarray(d["V"], float) for c, d in t["contests"].items()}
    area = np.unique(np.asarray([str(x) for x in t["muni"]], object), return_inverse=True)
    return t, V, area[0], area[1]


def predictors(V, c, ok):
    """Shares from the other contests, usable at 90 in 100 of the contest's polls; at most four options a contest."""
    cols = []
    for d, Y in V.items():
        if d == c:
            continue
        tot = np.nansum(Y, axis=1); has = tot >= MIN_VOTES
        good = [j for j in range(Y.shape[1]) if (np.isfinite(Y[ok, j]) & has[ok]).mean() >= .9]
        good = sorted(good, key=lambda j: -np.nansum(Y[:, j]))[:4]
        if len(good) == Y.shape[1] and len(good) > 1:
            good = good[:-1]                                           # all options in: drop the smallest (they sum to one)
        for j in good:
            with np.errstate(invalid="ignore", divide="ignore"):
                cols.append(np.where(has, Y[:, j] / tot, np.nan))
    return np.column_stack(cols) if cols else np.zeros((len(ok), 0))


def contest(V, c, code, n_area):
    X = V[c]
    if X.shape[1] != 2:
        return None
    ok = np.isfinite(X).all(axis=1) & (X.sum(axis=1) >= MIN_VOTES)
    P = predictors(V, c, ok)
    if P.shape[1] == 0:
        return None
    ok &= np.isfinite(P).all(axis=1)
    n = X.sum(axis=1)[ok]; s = X[ok, 0] / n; g = code[ok]
    D = np.column_stack([np.ones(ok.sum()), P[ok]]); k = D.shape[1]
    polls = np.bincount(g, minlength=n_area)
    A = np.zeros((n_area, k, k)); b = np.zeros((n_area, k))
    Dw = D * n[:, None]
    for j in range(k):
        b[:, j] = np.bincount(g, Dw[:, j] * s, minlength=n_area)
        for m in range(k):
            A[:, j, m] = np.bincount(g, Dw[:, j] * D[:, m], minlength=n_area)
    At, bt = A.sum(axis=0), b.sum(axis=0)
    sn = np.bincount(g, n, minlength=n_area); ss = np.bincount(g, n * s, minlength=n_area)
    r = np.full(n_area, np.nan); r2 = np.full(n_area, np.nan)
    elig = np.flatnonzero(polls >= MIN_POLLS)
    if len(elig) < MIN_AREAS:
        return None
    order = np.argsort(g, kind="stable"); starts = np.searchsorted(g[order], np.arange(n_area + 1))
    for a in elig:
        beta = np.linalg.solve(At - A[a] + RIDGE * np.trace(At) / k * np.eye(k), bt - b[a])
        idx = order[starts[a]:starts[a + 1]]
        p = np.clip(D[idx] @ beta, .001, .999); sp = float((n[idx] * p).sum())
        r[a] = (ss[a] - sp) / sn[a]; r2[a] = (sn[a] - ss[a] - sp) / sn[a]
    med = np.nanmedian(r[elig]); tau = 1.4826 * np.nanmedian(np.abs(r[elig] - med))
    return {"elig": elig, "r": r, "r2": r2, "tau": float(tau), "polls": polls, "votes": sn, "share": np.divide(ss, sn, out=np.full(n_area, np.nan), where=sn > 0),
            "first": np.bincount(code[ok], X[ok, 0], minlength=n_area), "second": np.bincount(code[ok], X[ok, 1], minlength=n_area), "predictors": int(P.shape[1])}


def marks(V, code, n_area):
    out, checked, info = {"loose": set(), "strict": set()}, 0, {}
    for c in V:
        R = contest(V, c, code, n_area)
        if R is None or not R["tau"] > 0:
            continue
        info[c] = R; checked += len(R["elig"])
        for a in R["elig"]:
            if abs(R["r2"][a]) <= BACK * R["tau"]:
                if abs(R["r"][a]) >= LOOSE * R["tau"]:
                    out["loose"].add((int(a), c))
                if abs(R["r"][a]) >= STRICT * R["tau"]:
                    out["strict"].add((int(a), c))
    return out, checked, info


def scan(reader, arg, root):
    t, V, labels, code = table(reader, arg, root)
    m, checked, info = marks(V, code, len(labels))
    res = {"file": t["name"], "kind": t["kind"], "polls": len(t["ids"]), "areas": int(len(labels)), "contests_read": list(info), "area_contests_checked": int(checked),
           "marked": {k: len(v) for k, v in m.items()}, "tau_share_points": {c: round(100 * R["tau"], 2) for c, R in info.items()}, "marks": []}
    labs = t.get("facts", {}).get("question_labels") if isinstance(t.get("facts"), dict) else None
    for a, c in sorted(m["loose"], key=lambda x: -abs(info[x[1]]["r"][x[0]] / info[x[1]]["tau"])):
        R = info[c]
        res["marks"].append({"area": str(labels[a]), "contest": c, "label": (labs[list(V).index(c)] if labs and len(labs) == len(V) else c), "strict": (a, c) in m["strict"],
                             "polls": int(R["polls"][a]), "first": int(R["first"][a]), "second": int(R["second"][a]),
                             "away_in_tau": round(float(R["r"][a] / R["tau"]), 1), "after_exchange_in_tau": round(float(R["r2"][a] / R["tau"]), 1),
                             "away_share_points": round(100 * float(R["r"][a]), 1)})
    return res, (t, V, labels, code, m, info)


def plant(reader, arg, root, seeds):
    res, (t, V, labels, code, m0, info) = scan(reader, arg, root)
    cand = [(int(a), c) for c, R in info.items() for a in R["elig"]]
    out = {"file": res["file"], "kind": res["kind"], "area_contests_checked": len(cand), "marked_in_the_file_as_published": res["marked"], "runs": seeds,
           "caught": {n: {"planted": 0, "loose": 0, "strict": 0} for _, _, n in BANDS}, "other_marks_added_per_run": {"loose": 0.0, "strict": 0.0}}
    if not cand:
        return out
    for seed in range(1, seeds + 1):
        rng = np.random.default_rng(seed); a, c = cand[rng.integers(len(cand))]
        V2 = {k: v.copy() for k, v in V.items()}; rows = code == a
        V2[c][rows] = V2[c][rows][:, ::-1]
        m, _, _ = marks(V2, code, len(labels))
        margin = abs(2 * info[c]["share"][a] - 1) / 2                      # how far the area sits from an even split (share points / 100)
        band = next(n for lo, hi, n in BANDS if lo <= margin < hi)
        out["caught"][band]["planted"] += 1
        for k in ("loose", "strict"):
            out["caught"][band][k] += int((a, c) in m[k])
            out["other_marks_added_per_run"][k] += len(m[k] - m0[k] - {(a, c)}) / seeds
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    seeds = int(opt.get("--seeds", 20))
    if args[0] in ("scan", "plant"):
        root = Path(args[3]); dst = root / "_derived" / "areas"; dst.mkdir(parents=True, exist_ok=True)
        res = scan(args[1], args[2], root)[0] if args[0] == "scan" else plant(args[1], args[2], root, seeds)
        (dst / f"{args[0]}_{res['file']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
        print(json.dumps(res, indent=1, ensure_ascii=False, default=str)); return
    root = Path(args[1]); dst = root / "_derived" / "areas"; dst.mkdir(parents=True, exist_ok=True)
    for row in csv.DictReader(open(HERE / "sweep_files.csv")):
        if row["class"] not in ("batch1", "fetched"):
            continue
        t0 = time.time()
        try:
            res, _ = scan(row["reader"], row["arg"], root)
            if not res["contests_read"]:
                print("skip", row["arg"], "(no two-option contest with a second opinion and enough areas)"); continue
            (dst / f"scan_{res['file']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
            pl = plant(row["reader"], row["arg"], root, seeds)
            (dst / f"plant_{res['file']}.json").write_text(json.dumps(pl, indent=1, ensure_ascii=False, default=str))
            print("ok  ", res["file"], res["kind"], "checked", res["area_contests_checked"], "marked", res["marked"], f"{time.time() - t0:.0f} s", flush=True)
        except Exception as e:                                               # a file the check cannot read is reported, not hidden
            print("FAIL", row["arg"], type(e).__name__, str(e)[:200], flush=True)


if __name__ == "__main__":
    main()
