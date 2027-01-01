"""A run of low rows: several polls in a row, in one municipality or district, where the same option is far below
what is usual there. Exploratory; not part of the fixed test; changes no frozen file. The rule and its tests were
written into <data root>/PREREGISTRATION.md (19 December 2026, 14:54; tests made fairer at 15:02 after two reviewers
tried to break them) before any result was read.

  python -I runs.py one     <reader> <data root> [reader arg] [--out=<folder>] [--plant]
  python -I runs.py sweep   <data root> [--only=wave2,wave3] [--jobs=5]
  python -I runs.py summary <data root>

Why: the rows check (slips.rows_check / rows_marks) judges each row alone: 6 spreads and 25 ballots. Several polls in
a row that are each well short of usual, and none of them that far, pass it (Manitoba 2003).

The rule, on the rows check's own numbers (count v, expected count e from the rest of the municipality, distance z):
  a row is LOW when z <= -3, e >= 10 and v <= LOW x e          (LOW = 0.2; stricter 0.1)
  a RUN is 3+ low rows of one option at polls that follow one another among the polls of one municipality (file order;
  polls of other municipalities listed in between do not count, polls the rows check does not read are stepped over, a
  poll where the row is read and not low ends the run), with a summed shortfall (e - v) of 50 ballots or more.
  Every poll of a run is marked. Same rule for every poll.
A pasted column and a run of polls that truly vote differently look the same inside one contest. Where the ballot has
a second contest (slips.totals_check), a run is also labelled "total short too" when the contest's ballot total at
the run's polls is short of what the second contest suggests by half the run's shortfall or more: a pasted column
takes ballots out of the total, a true vote does not. A mark means "check these polls against the office's own
totals", nothing more.

one:     the runs in one file as published. Counts on screen; the list with poll ids goes to --out (keep it outside
         the repository).
sweep:   for every line of sweep_files.csv in the classes asked for: the runs as published (cost) and planted runs.
         One json per file in <data root>/_derived/runs/<class>/; a file already done is skipped.
summary: pooled tables from those json files. No poll is named."""
import csv
import importlib.util
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
NEAR, MIN_E, RUN, MIN_SHORT, LOW, LOW_STRICT = 3.0, 10.0, 3, 50.0, 0.2, 0.1
LENGTHS, HOWS, DRAWS = (3, 5, 10), ("zero", "pasted"), 2
MAIN_SHARE, MAIN_E, ROOM = 0.15, 20.0, 3      # ROOM: a run is planted where the row is read at ROOM x its length or more
BANDS = ((0, 10, "under 10"), (10, 25, "10 to 25"), (25, 50, "25 to 50"), (50, 100, "50 to 100"), (100, 9e18, "100 and more"))
CHECKS = ("run", "run_strict", "rows", "rows_strict")
CLASSES = {"batch1": "unseen", "fetched": "unseen", "wave2": "unseen, second wave", "wave2b": "unseen, second wave",
           "wave3": "unseen, third round", "wave4": "unseen, fourth round"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m; spec.loader.exec_module(m)
    return m


def positions(R, muni):
    """R sorted, with m (municipality of the poll) and pos (the poll's place among the polls of that municipality
    where this row is read, in file order)."""
    if not len(R):
        return R.assign(m=[], pos=[])
    R = R.assign(m=muni[R.i.values.astype(int)]).sort_values(["c", "j", "m", "i"], kind="stable")
    R["pos"] = R.groupby(["c", "j", "m"], sort=False).cumcount()
    return R


def find_runs(R, frac):
    """R from positions(). -> DataFrame, one line per run: c, j, m, first (poll index), n, short, polls, v, gaps."""
    cols = ["c", "j", "m", "first", "n", "short", "polls", "v", "gaps"]
    L = R[(R.z <= -NEAR) & (R.e >= MIN_E) & (R.v <= frac * R.e)]
    if not len(L):
        return pd.DataFrame(columns=cols)
    new = (L.c != L.c.shift()) | (L.j != L.j.shift()) | (L.m != L.m.shift()) | (L.pos != L.pos.shift() + 1)
    L = L.assign(run=new.cumsum(), gap=L.e - L.v)
    G = L.groupby("run").agg(c=("c", "first"), j=("j", "first"), m=("m", "first"), first=("i", "first"), n=("i", "size"), short=("gap", "sum"),
                             polls=("i", list), v=("v", list), gaps=("gap", list))
    return G[(G.n >= RUN) & (G.short >= MIN_SHORT)].reset_index(drop=True)


def run_marks(G):
    return {(int(i), c, int(j)) for c, j, polls in zip(G.c, G.j, G.polls) for i in polls}


def rows_sets(S, R, score, strict=False):
    """The rows check as it is. -> exchanged marks (poll, contest; they name no option) and low rows (poll, contest, option)."""
    lowmax = LOW_STRICT if strict else 9e9
    S.LOW_MAX = lowmax
    try:
        ex, empty, _ = S.rows_marks(R, score)
    finally:
        S.LOW_MAX = 9e9
    lo = R[(R.z <= -S.FAR) & (R.e - R.v >= S.MIN_DIFF) & (R.v <= lowmax * R.e)]
    low = set(zip(lo.i.astype(int), lo.c, lo.j.astype(int)))
    assert {(i, c) for i, c, _ in low} == {(int(i), c) for i, c in empty}, "the low rows here are not the rows check's own"
    return {(int(i), c) for i, c in ex}, low


def total_labels(G, TC):
    """For each run: True = the contest's ballot total at the run's polls is short of what its reference contest
    suggests by half the run's shortfall or more; False = it is not; None = no reference contest at those polls."""
    if not len(G) or TC is None or not len(TC):
        return [None] * len(G)
    gap = {c: pd.Series((d.want - d["T"]).values, index=d.i.values) for c, d in TC.groupby("c")}
    out = []
    for c, polls, gaps in zip(G.c, G.polls, G.gaps):
        if c not in gap:
            out.append(None); continue
        g = gap[c].reindex(polls).values.astype(float); ok = np.isfinite(g)
        out.append(bool(g[ok].sum() >= 0.5 * np.asarray(gaps, float)[ok].sum()) if ok.any() else None)
    return out


def band(e):
    return next(name for lo, hi, name in BANDS if lo <= e < hi)


def candidates(R, length):
    """(c, j, m) where a run of this length can be planted: the option holds 15 in 100 or more of the municipality's
    votes in that contest, its middle expected count is 20 or more, and the row is read at 3 x length polls or more."""
    G = R.groupby(["c", "j", "m"], sort=False).agg(n=("i", "size"), v=("v", "sum"), e=("e", "median")).reset_index()
    G["share"] = G.v / G.groupby(["c", "m"]).v.transform("sum").replace(0, np.nan)
    return G[(G.share >= MAIN_SHARE) & (G.e >= MAIN_E) & (G.n >= ROOM * length)]


def sites(R, cand, taken, length, nmax, rng):
    """Where to plant: up to nmax municipalities with no run as published; in each one option and `length` polls in a
    row. -> list of (contest, option, municipality, poll indices, unplanted expected counts)."""
    cand = cand[~cand.m.isin(taken)]; out = []
    if not len(cand):
        return out
    for m in rng.permutation(cand.m.unique())[:nmax]:
        d = cand[cand.m == m]; r = d.iloc[int(rng.integers(len(d)))]
        rows = R[(R.c == r.c) & (R.j == r.j) & (R.m == m)]
        s = int(rng.integers(0, len(rows) - length + 1)); sel = rows.iloc[s:s + length]
        out.append((r.c, int(r.j), int(m), sel.i.values.astype(int), sel.e.values.astype(float)))
    return out


def apply(V, R, st, how):
    """-> planted copy of V and, for each site, the counts put in (None where "pasted" has no other option with votes)."""
    V1 = {c: M.copy() for c, M in V.items()}; news = []
    for c, j, m, polls, e0 in st:
        M = V[c]
        if how == "zero":
            new = np.zeros(len(polls))
        else:                                   # the smallest other option on the ballot there that has any votes in the municipality
            ii = R.i[(R.c == c) & (R.m == m)].unique().astype(int)
            tot = np.nansum(M[ii], axis=0); on = np.isfinite(M[polls]).all(0) & (tot > 0); on[j] = False
            if not on.any():
                news.append(None); continue
            new = M[polls, int(np.argmin(np.where(on, tot, np.inf)))].astype(float)
        V1[c][polls, j] = new; news.append(new)
    return V1, news


def table(reader, root, arg):
    sw = sys.modules.get("sweep") or load("sweep", HERE / "sweep.py")
    rd = load(f"reader_{reader}", HERE / "readers" / f"{reader}.py")
    t = rd.read(Path(root), arg)
    K, V, muni = sw.build(t)
    return sw.S, t, K, V, np.asarray(muni)


def published(G, labels, ex, low):
    by_poll = defaultdict(list)
    for i, c, j in run_marks(G):
        by_poll[i].append((i, c, j) in low or (i, c) in ex)
    lab = np.array([np.nan if x is None else float(x) for x in labels], float)
    return {"runs": int(len(G)), "polls": len(by_poll), "municipalities": int(G.m.nunique()) if len(G) else 0, "longest": int(G.n.max()) if len(G) else 0,
            "lengths": {k: int(((G.n >= a) & (G.n <= b)).sum()) for k, a, b in (("3", 3, 3), ("4 or 5", 4, 5), ("6 to 9", 6, 9), ("10 and more", 10, 10 ** 9))} if len(G) else {},
            "polls_not_marked_by_the_rows_check": sum(not any(x) for x in by_poll.values()),
            "runs_with_a_second_contest": int(np.isfinite(lab).sum()), "runs_total_short_too": int((lab == 1).sum()),
            "polls_in_runs_total_short_too": len({int(i) for p, x in zip(G.polls, lab) if x == 1 for i in p}),
            "polls_in_runs_total_not_short": len({int(i) for p, x in zip(G.polls, lab) if x == 0 for i in p})}


def one(reader, root, arg, out=None, plant_too=False, seed=1):
    S, t, K, V, muni = table(reader, root, arg)
    res = {"name": t["name"], "kind": t["kind"], "polls": len(K.ids), "municipalities": int(muni.max() + 1) if len(muni) else 0, "reader": reader, "arg": arg}
    try:
        R0, score = S.rows_check(K, V, muni)
    except ValueError:
        R0 = pd.DataFrame()
    if not len(R0):
        res["read"] = False
        return res, None, K
    R = positions(R0, muni)
    has_ref = {c for c, C in K.contests.items() if C.get("ref")}
    TC = S.totals_check(K, V) if has_ref else None
    res.update(read=True, polls_read=int(R.i.nunique()), rows_read=int(len(R)), contests_with_a_second_contest=len(has_ref))
    ex0, low0 = rows_sets(S, R0, score); ex0s, low0s = rows_sets(S, R0, score, strict=True)
    G0 = find_runs(R, LOW); G0s = find_runs(R, LOW_STRICT); lab0 = total_labels(G0, TC)
    res["published"] = {"ordinary": published(G0, lab0, ex0, low0), "stricter": published(G0s, total_labels(G0s, TC), ex0s, low0s),
                        "rows_check_polls": len({i for i, _ in ex0} | {i for i, _, _ in low0}), "rows_check_strict_polls": len({i for i, _ in ex0s} | {i for i, _, _ in low0s})}
    if plant_too:
        rng = np.random.default_rng(seed); taken = set(G0.m.unique()); nmax = max(1, min(20, int(R.m.nunique()) // 20))
        rm0, rm0s = run_marks(G0), run_marks(G0s); P = defaultdict(lambda: defaultdict(int))
        for length in LENGTHS:
            cand = candidates(R, length)
            for _ in range(DRAWS):
                st = sites(R, cand, taken, length, nmax, rng)
                for how in (HOWS if st else ()):
                    V1, news = apply(V, R, st, how)
                    if all(x is None for x in news):
                        continue
                    try:
                        R1, score1 = S.rows_check(K, V1, muni)
                    except ValueError:
                        continue
                    Rp = positions(R1, muni); G1, G1s = find_runs(Rp, LOW), find_runs(Rp, LOW_STRICT)
                    marks = {"run": run_marks(G1) - rm0, "run_strict": run_marks(G1s) - rm0s}
                    ex1, low1 = rows_sets(S, R1, score1); ex1s, low1s = rows_sets(S, R1, score1, strict=True)
                    lab1 = total_labels(G1, S.totals_check(K, V1)) if has_ref else [None] * len(G1)
                    for (c, j, m, polls, e0), new in zip(st, news):
                        if new is None:
                            continue
                        lowc = new <= LOW * e0; pl = [int(i) for i in polls]
                        cell = P[f"{length}|{how}|{band(float(np.median(e0)))}|{int(lowc.all())}"]
                        hit = {k: sum((i, c, j) in s for i in pl) for k, s in marks.items()}
                        hit["rows"] = sum(((i, c, j) in low1 and (i, c, j) not in low0) or ((i, c) in ex1 and (i, c) not in ex0) for i in pl)
                        hit["rows_strict"] = sum(((i, c, j) in low1s and (i, c, j) not in low0s) or ((i, c) in ex1s and (i, c) not in ex0s) for i in pl)
                        cell["runs"] += 1; cell["polls"] += length; cell["polls_low_by_construction"] += int(lowc.sum())
                        for k in CHECKS:
                            cell[k + "_any"] += int(hit[k] > 0); cell[k + "_half"] += int(2 * hit[k] >= length); cell[k + "_polls"] += int(hit[k])
                        cell["either_any"] += int(hit["run"] > 0 or hit["rows"] > 0)
                        if c in has_ref:
                            cell["with_a_second_contest"] += 1
                            if hit["run"] > 0:
                                labs = [x for x, gc, gj, gp in zip(lab1, G1.c, G1.j, G1.polls) if gc == c and int(gj) == j and set(pl) & {int(i) for i in gp}]
                                cell["caught_with_a_second_contest"] += 1; cell["caught_total_short_too"] += int(any(x is True for x in labs))
        res["planted"] = {k: dict(v) for k, v in P.items()}
    if out is not None and len(G0):
        out = Path(out); out.mkdir(parents=True, exist_ok=True)
        opts = {c: list(d["opts"]) for c, d in t["contests"].items()}
        G0.assign(first_id=[K.ids[i] for i in G0["first"]], last_id=[K.ids[p[-1]] for p in G0.polls], option=[str(opts[c][int(j)]) for c, j in zip(G0.c, G0.j)],
                  counts=[" ".join(str(int(x)) for x in v) for v in G0.v], short=G0.short.astype(float).round(0),
                  total_short_too=["" if x is None else ("yes" if x else "no") for x in lab0],
                  not_marked_by_rows_check=[sum(not ((int(i), c, int(j)) in low0 or (int(i), c) in ex0) for i in p) for c, j, p in zip(G0.c, G0.j, G0.polls)])[
            ["first_id", "last_id", "c", "option", "n", "short", "counts", "total_short_too", "not_marked_by_rows_check"]].to_csv(out / f"{t['name']}_runs.csv", index=False)
    return res, G0, K


def sweep(root, only, jobs):
    todo = []
    with open(HERE / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["class"] in CLASSES and (only is None or r["class"] in only) and "@PL2023REF" not in r["arg"]:
                tag = f"{r['reader']}__{r['arg'].split(':')[0]}".replace("/", "_"); out = root / "_derived" / "runs" / r["class"]
                if not (out / "_done" / f"{tag}.ok").exists():
                    todo.append((int(r["weight"] or 1), r["class"], r["reader"], r["arg"], tag, out))
    todo.sort(key=lambda x: -x[0]); print(len(todo), "to run", flush=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    running, failed, t0 = [], 0, time.time()
    while todo or running:
        for j in list(running):
            proc, tag, out, log = j
            if proc.poll() is None:
                continue
            running.remove(j)
            if proc.returncode == 0:
                (out / "_done" / f"{tag}.ok").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
            else:
                failed += 1; print("FAIL", tag, (log.read_text(errors="replace").strip().splitlines() or [""])[-1][:160], flush=True)
        while todo and len(running) < jobs:
            _, cls, reader, arg, tag, out = todo.pop(0)
            (out / "_done").mkdir(parents=True, exist_ok=True); (out / "_logs").mkdir(exist_ok=True); log = out / "_logs" / f"{tag}.log"
            cmd = [sys.executable, "-I", str(HERE / "runs.py"), "file", reader, str(root), arg, f"--json={out}", f"--out={out / '_lists'}"]
            running.append((subprocess.Popen(cmd, stdout=open(log, "w"), stderr=subprocess.STDOUT, env=env), tag, out, log))
        time.sleep(0.5)
    print("all done in", round(time.time() - t0), "s;", failed, "failed", flush=True)


def pct(a, b):
    return "–" if not b else f"{100 * a / b:.0f}"


def summary(root):
    rows = []
    for cls, group in CLASSES.items():
        for f in sorted((root / "_derived" / "runs" / cls).glob("*.json")):
            r = json.loads(f.read_text()); r["group"] = group; rows.append(r)
    F = pd.DataFrame(rows); print(len(F), "files;", int(F["read"].sum()), "read by the rows check;", int(F.polls.sum()), "polls in all")
    F = F[F["read"]].copy().reset_index(drop=True)

    def pub(d, tag, k):
        return np.array([x[tag][k] for x in d.published], float)

    def cost(d, title):
        n = d.polls_read.values.astype(float)
        print(f"\n=== {title}: {len(d)} files, {int(n.sum()):,} polls read")
        for tag in ("ordinary", "stricter"):
            runs, polls, nm = pub(d, tag, "runs"), pub(d, tag, "polls"), pub(d, tag, "polls_not_marked_by_the_rows_check")
            rate = 1e4 * polls / n; top = int(np.argmax(rate)); big = n >= 500
            print(f"  as published, {tag}: runs {int(runs.sum()):,} in {int((runs > 0).sum())} files; polls in runs {int(polls.sum()):,} = {1e4 * polls.sum() / n.sum():.1f} in 10,000; "
                  f"of them not marked by the rows check {int(nm.sum()):,}; middle file {np.median(rate):.1f}; three in four at or below {np.quantile(rate, .75):.1f}; "
                  f"highest {rate[top]:.0f} ({d.name.values[top]}, {int(n[top]):,} polls read); highest among files of 500+ polls {rate[big].max() if big.any() else 0:.0f}; files above 100: {int((rate > 100).sum())}")
            wr, st = pub(d, tag, "runs_with_a_second_contest"), pub(d, tag, "runs_total_short_too")
            print(f"     runs where the ballot has a second contest {int(wr.sum()):,}; of them total short too {int(st.sum()):,}; polls in runs with the total short too "
                  f"{int(pub(d, tag, 'polls_in_runs_total_short_too').sum()):,}, with the total not short {int(pub(d, tag, 'polls_in_runs_total_not_short').sum()):,}")
        L = defaultdict(int)
        for x in d.published:
            for k, v in x["ordinary"]["lengths"].items():
                L[k] += v
        rc = sum(x["rows_check_polls"] for x in d.published); rcs = sum(x["rows_check_strict_polls"] for x in d.published)
        print(f"     run lengths (ordinary): {dict(L)}; the rows check as it is marks {rc:,} polls = {1e4 * rc / n.sum():.1f} in 10,000 (stricter {rcs:,} = {1e4 * rcs / n.sum():.1f})")

    def pool(d):
        acc = defaultdict(lambda: defaultdict(int)); files = 0
        for P in (d.planted if "planted" in d else []):
            if isinstance(P, dict) and P:
                files += 1
                for k, cell in P.items():
                    for kk, v in cell.items():
                        acc[k][kk] += v
        return acc, files

    def pick(acc, length=None, how=None, bnd=None, lowc=None):
        tot = defaultdict(int)
        for k, cell in acc.items():
            a, h, b, c = k.split("|")
            if (length is None or int(a) == length) and (how is None or h == how) and (bnd is None or b == bnd) and (lowc is None or int(c) == lowc):
                for kk, v in cell.items():
                    tot[kk] += v
        return tot

    def line(s):
        return (f"{int(s['runs']):,} | {pct(s['polls_low_by_construction'], s['polls'])} | {pct(s['run_any'], s['runs'])} / {pct(s['run_half'], s['runs'])} | {pct(s['rows_any'], s['runs'])} / {pct(s['rows_half'], s['runs'])} | "
                f"{pct(s['either_any'], s['runs'])} | {pct(s['run_strict_any'], s['runs'])} / {pct(s['rows_strict_any'], s['runs'])} | {pct(s['run_polls'], s['polls'])} / {pct(s['rows_polls'], s['polls'])} |")

    def planted(d, title):
        acc, files = pool(d)
        if not acc:
            return
        print(f"\n--- planted runs, {title}: {files} files with at least one planted run")
        print("  | polls in a row | put in | runs planted | planted counts at most a fifth of usual, in 100 | run check: any / half the polls | rows check: any / half | either: any | stricter, any: run / rows | planted polls marked: run / rows |")
        for length in LENGTHS:
            for how in HOWS:
                print(f"  | {length} | {how} | " + line(pick(acc, length, how)))
        for how in HOWS:
            print(f"  | all | {how} | " + line(pick(acc, how=how)))
        print("  only the planted runs whose every count is at most a fifth of usual:")
        for how in HOWS:
            for length in LENGTHS:
                print(f"  | {length} | {how} | " + line(pick(acc, length, how, lowc=1)))
        print("  by the middle expected count of the run (zeros put in, all lengths):")
        for _, _, b in BANDS:
            s = pick(acc, how="zero", bnd=b)
            if s["runs"]:
                print(f"  | {b} | zero | " + line(s))
        s = pick(acc)
        print(f"  second contest on the ballot: planted runs {int(s['with_a_second_contest']):,}; caught by the run check {int(s['caught_with_a_second_contest']):,}; of those labelled total short too {int(s['caught_total_short_too']):,}")

    for g, d in list(F.groupby("group")) + [("all groups", F)]:
        cost(d, g); planted(d, g)
    print("\n=== cost by kind of file, all groups")
    for k, d in sorted(F.groupby("kind"), key=lambda x: -len(x[1])):
        cost(d, f"kind {k}")
    F.drop(columns=["published", "planted"], errors="ignore").assign(
        runs=pub(F, "ordinary", "runs"), run_polls=pub(F, "ordinary", "polls"), run_polls_strict=pub(F, "stricter", "polls"),
        runs_second_contest=pub(F, "ordinary", "runs_with_a_second_contest"), runs_total_short_too=pub(F, "ordinary", "runs_total_short_too"),
        per_10000=1e4 * pub(F, "ordinary", "polls") / F.polls_read.values).to_csv(root / "_derived" / "runs" / "files.csv", index=False)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    if args[0] == "one":
        res, G, K = one(args[1], args[2], args[3] if len(args) > 3 else None, out=opt.get("--out"), plant_too="--plant" in opt)
        print(json.dumps(res, indent=1))
    elif args[0] == "file":
        res, G, K = one(args[1], args[2], args[3] if len(args) > 3 else None, out=opt.get("--out"), plant_too=True)
        Path(opt["--json"]).mkdir(parents=True, exist_ok=True)
        (Path(opt["--json"]) / f"{res['name']}.json").write_text(json.dumps(res, indent=1)); print("done", res["name"])
    elif args[0] == "sweep":
        sweep(Path(args[1]), set(str(opt["--only"]).split(",")) if "--only" in opt else None, int(opt.get("--jobs", 5)))
    else:
        summary(Path(args[1]))
