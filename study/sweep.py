"""The planted-mistake test and the checks, on any results file, through a reader.
  python -I sweep.py <reader> <data root> [reader argument] [--seeds=20] [--marks-only] [--compat] [--out=<folder>]

A reader (study/readers/<reader>.py) turns one published file into a table (see CONTRACT below). This file then
runs, on that table, exactly what slips.py runs on the five development files:
  pairs   the shipped check for this kind of file, unchanged:
            questions (3+ two-answer questions)  -> check.py, the command-line twin of the page
            rounds, lists, two votes             -> study/engine.py with the source recipes of study.py, both predictors
            anything else                        -> none (the page does not check such a file)
  rows    slips.rows_check / rows_marks, under both registered rules (looser; stricter = --low-max=0.1)
  totals  slips.totals_check
and plants the eight mistakes of slips.py with the same recipe (slips.mutate; seeds 1 to 20; min(300, max(16, 1%))
per run; one per poll; only in polls nothing marks in the file as it stands).

Nothing in slips.py, engine.py, study.py or check.py is changed: they are loaded by file and called. No cut-off is
set here. Two things differ from slips.main, both written in PREREGISTRATION.md before any unseen file was scored:
  1. both row rules are scored on the SAME planted mistakes (planted where the looser rule marks nothing), so the
     two columns differ by the rule alone and not by the draw;
  2. the spread form of the engine's check is chosen on the file itself by engine.choose_forms, as study.py does.
--compat runs a development file through slips.py's own loader and stored forms, to show this copy gives the same
numbers. Results go to <data root>/_derived/sweep/ (or --out), nothing into the repository.

CONTRACT: read(root, arg) -> dict with
  name       short id for file names                       tested_on  one line saying what the file is
  kind       "questions" | "rounds" | "lists" | "two_votes" | "races" | "mixed"
  ids        one unique id per poll (the lowest unit in the file; total and subtotal rows already dropped)
  muni       per poll: the smallest published area that groups polls (for the rows check)
  grp        per poll: the file's own type of poll (ordinary, advance, mail, abroad ...), or "all"
  style      per poll: the area inside which the same options are on the ballot, or "all"
  contests   {name: {"opts": [names], "V": polls x options (NaN = not on the ballot there), "ref": name or None}}
             rounds: "round2" (ref "round1") and "round1"; two_votes: two contests, each the other's ref;
             lists and races: one contest, no ref; questions and mixed: "Q..." contests have two options each,
             and the ref a reader gives is NOT used: set_refs below sets it, the same way for every file
  facts      anything worth keeping (rows in the file, rows dropped and why)
  place      optional, questions only: per poll, the building it was counted in
"""
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load(name, path=None):
    spec = importlib.util.spec_from_file_location(name, path or HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


S = load("slips"); St, E = S.St, S.E
C = load("check", HERE.parent / "check.py")
FAR, MIN_N = S.FAR, S.MIN_N
STRICT = 0.1
KINDS_OF_FILE = ("questions", "rounds", "lists", "two_votes", "races", "mixed")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ---------- table -> what the checks read ----------

def validate(t):
    n = len(t["ids"])
    assert t["kind"] in KINDS_OF_FILE, t["kind"]
    assert n >= 100, f"{n} polls: too few"
    assert len(set(t["ids"])) == n, "poll ids repeat"
    for k in ("muni", "grp", "style"):
        assert len(t[k]) == n, k
    for c, d in t["contests"].items():
        M = np.asarray(d["V"], float)
        assert M.shape == (n, len(d["opts"])), (c, M.shape)
        f = M[np.isfinite(M)]
        assert len(f) and (f >= 0).all() and (f == np.round(f)).all(), f"{c}: counts must be whole numbers, zero or more"
        assert not d.get("ref") or d["ref"] in t["contests"], (c, d.get("ref"))
    if t["kind"] == "questions":
        assert all(len(d["opts"]) == 2 for d in t["contests"].values())
    if t["kind"] == "rounds":
        assert set(t["contests"]) == {"round1", "round2"} and t["contests"]["round2"].get("ref") == "round1"
    if t["kind"] == "lists":
        assert len(t["contests"]) == 1
    if t["kind"] == "two_votes":
        assert len(t["contests"]) == 2
    if t["kind"] in ("rounds", "lists", "two_votes"):
        g = pd.DataFrame({"g": list(t["grp"]), "s": list(t["style"])}).drop_duplicates()
        g = g[g.g != "other types"]     # the pool of small types (study.py `types`) may lie across ballot styles
        assert not g.g.duplicated().any(), "a type of poll must lie inside one ballot style"


def set_refs(contests):
    """The reference contest of the total check, for files that are not two rounds or two votes.
    A question ("Q...") is set against the question with the most valid votes in the file; a contest for an office
    against the office contest with the most valid votes; the largest of its family against the second largest.
    A contest alone in its family is set against the largest contest of the other family; alone in the file: none."""
    tot = {c: float(np.nansum(d["V"])) for c, d in contests.items()}
    fam = lambda c: c.startswith("Q")
    out = {}
    for c in contests:
        mine = [o for o in contests if o != c and fam(o) == fam(c)] or [o for o in contests if o != c]
        out[c] = max(mine, key=lambda o: tot[o]) if mine else None       # ties: the first in the file's order
    return out


def build(t):
    """-> Kind, V, muni codes. The source recipes are those of study.py's loaders, by kind of file."""
    n, kind = len(t["ids"]), t["kind"]
    if kind in ("rounds", "lists", "two_votes"):    # a type under 150 polls joins "other types", for every file alike
        t = dict(t, grp=St.types(pd.Series([str(x) for x in t["grp"]])))
    validate(t)
    cs = {c: {"V": np.asarray(d["V"], float).copy(), "opts": list(d["opts"])} for c, d in t["contests"].items()}
    refs = set_refs(cs) if kind in ("questions", "mixed") else {c: d.get("ref") for c, d in t["contests"].items()}
    for c in cs:
        if refs.get(c):
            cs[c]["ref"] = refs[c]
    if kind == "rounds":
        cs["round2"].update(test=True, srcs={"plain": ("mean", [("shares", "round1")]), "named": ("mix", [("shares", "round1"), ("pair", "round1")])})
    elif kind == "lists":
        c = next(iter(cs)); cs[c].update(test=True, srcs={"plain": ("mean", [("neither",)]), "named": ("mix", [("neither",)])})
    elif kind == "two_votes":
        a, b = list(cs)
        for c, o in ((a, b), (b, a)):
            cs[c].update(test=True, srcs={"plain": ("mean", [("shares", o)]), "named": ("mix", [("pair", o)])})
    K = E.Kind(t["name"], n, np.asarray(list(t["style"]), object), np.asarray(list(t["grp"]), object), cs, tested_on=t["tested_on"])
    K.ids = [str(x) for x in t["ids"]]
    K.place = list(t["place"]) if t.get("place") is not None else None
    return K, {c: d["V"].copy() for c, d in cs.items()}, pd.factorize(pd.Series(list(t["muni"])).astype(str))[0]


# ---------- the shipped check, by kind of file ----------

def page_reads(V):
    """The page checks a questions file only with 3+ questions and 100+ polls that have 3+ questions of 25+ ballots."""
    big = sum((np.nansum(M, axis=1) >= MIN_N).astype(int) for M in V.values())
    return len(V) >= 3 and int((big >= 3).sum()) >= 100


def pairs_for(K, V0, kind, compat=None):
    """-> (names of the shipped check's predictors, function V -> {name: set of (poll, contest)}, facts)."""
    if kind == "questions":
        if not page_reads(V0):
            return [], (lambda V: {}), {"shipped_check": "none: the page needs 3 questions at 100 polls"}
        qs = list(V0); typ = np.asarray(K.grp, object)

        def run(V):
            parts = []
            for q in qs:
                ok = np.isfinite(V[q]).all(axis=1)
                d = pd.DataFrame({"unit": np.flatnonzero(ok), "q": q, "opt1": V[q][ok, 0], "opt2": V[q][ok, 1]})
                parts.append(d)
            u = pd.concat(parts, ignore_index=True)
            u["valid"] = u.opt1 + u.opt2
            u["unit_type"] = typ[u.unit.values]
            if K.place is not None:
                u["place"] = np.asarray(K.place, object)[u.unit.values]
            L, far, facts = C.run(u)
            F = L[L.far]
            return {"page": set(zip(F.unit.astype(int), F.q))}, len(L)
        try:
            run(V0)
        except Exception as e:      # the command-line check stops on a file it cannot fit: recorded, never hidden
            return [], (lambda V: ({}, 0)), {"shipped_check": f"none: check.py stopped on this file ({type(e).__name__}: {str(e)[:120]})"}
        return ["page"], run, {"shipped_check": "check.py (questions)"}
    if kind in ("rounds", "lists", "two_votes"):
        preds = ["named", "plain"]
        if compat is not None:
            forms = compat
        else:
            try:
                forms = {p: E.choose_forms(K, V0, p, FAR)[0] for p in preds}
            except Exception as e:
                return [], (lambda V: ({}, 0)), {"shipped_check": f"none: study/engine.py stopped on this file ({type(e).__name__}: {str(e)[:120]})"}

        def run(V):
            m, n = {}, 0
            for p in preds:
                R = E.run(K, V, p, FAR, forms[p], group=False)["S"]
                m[p] = set(zip(R.i[R.far], R.c[R.far])); n = len(R)
            return m, n
        return preds, run, {"shipped_check": "study/engine.py (" + kind + ")", "spread_forms": {p: {c: int(f) for c, f in forms[p].items()} for p in preds}}
    return [], (lambda V: ({}, 0)), {"shipped_check": "none: the page does not check this kind of file"}


def checker(K, muni, pair_names, pair_run):
    fails = {"shipped_check_stopped_on_planted_files": 0}

    def check(V):
        try:
            got = pair_run(V)
        except Exception:           # a planted file the shipped check cannot fit: it marks nothing there, and the run is counted
            fails["shipped_check_stopped_on_planted_files"] += 1
            got = ({p: set() for p in pair_names}, 0)
        m, npairs = got if isinstance(got, tuple) else (got, 0)
        m = dict(m); size = {p: (len(m[p]), npairs) for p in pair_names}
        try:
            R, score = S.rows_check(K, V, muni)
            S.LOW_MAX = 9e9; ex, empty, high = S.rows_marks(R, score)
            S.LOW_MAX = STRICT; _, empty_s, _ = S.rows_marks(R, score)
            nrows = R.groupby(["i", "c"]).ngroups if len(R) else 0
        except ValueError:      # a file with under 200 rows in every band cannot be read by the rows check
            ex, empty, high, empty_s, nrows = set(), set(), set(), set(), 0
        finally:
            S.LOW_MAX = 9e9
        m["rows"] = ex | empty; m["rows_loose"] = high | empty; m["rows_strict"] = ex | empty_s
        size["rows"] = (len(m["rows"]), nrows); size["rows_strict"] = (len(m["rows_strict"]), nrows); size["rows_loose"] = (len(m["rows_loose"]), nrows)
        size["rows_exchanged"], size["rows_low"], size["rows_low_strict"] = len(ex), len(empty), len(empty_s)
        Tt = S.totals_check(K, V)
        tm = Tt[Tt.far.astype(bool)]
        m["totals"] = set(zip(tm.i, tm.c)); size["totals"] = (len(tm), len(Tt))
        return m, size
    check.fails = fails
    return check


def real_marks(K, V, muni):
    out = []
    for tag, lm in (("looser", 9e9), ("stricter", STRICT)):
        S.LOW_MAX = lm
        try:
            M = S.real_marks(K, V, muni)
        except ValueError:
            S.LOW_MAX = 9e9
            Tt = S.totals_check(K, V)
            M = pd.DataFrame([{"id": K.ids[r.i], "contest": r.c, "check": "ballot total unlike the other contest", "number": r.T, "usual_here": round(r.want, 1)} for r in Tt[Tt.far.astype(bool)].itertuples()])
        S.LOW_MAX = 9e9
        if len(M):
            out.append(M.assign(rule=tag))
    if not out:
        return pd.DataFrame(columns=["id", "contest", "check", "rule"])
    M = pd.concat(out, ignore_index=True)
    keys = [c for c in ("id", "contest", "check", "row", "other_row") if c in M]
    M["rules"] = M.groupby(keys, dropna=False).rule.transform(lambda x: "both" if x.nunique() == 2 else x.iloc[0])
    return M[M.rule == "looser"].drop(columns="rule")


# ---------- the run ----------

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    reader, root = args[0], Path(args[1]); arg = args[2] if len(args) > 2 else None
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    seeds = int(opt.get("--seeds", 20)); compat = "--compat" in opt
    der = Path(opt["--out"]) if "--out" in opt else root / "_derived" / "sweep"; der.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    hashes = {"sweep.py": sha(HERE / "sweep.py"), "slips.py": sha(HERE / "slips.py"), "engine.py": sha(HERE / "engine.py"), "study.py": sha(HERE / "study.py"), "check.py": sha(HERE.parent / "check.py")}
    if compat:           # a development file, through slips.py's own loader and the stored spread forms
        K, V0, facts = St.LOAD[reader](root, arg)
        muni = pd.factorize(pd.Series(K.ids).str.rsplit("|", n=1).str[0])[0]
        prev = json.loads((HERE / "out" / f"{reader}.json").read_text())["predictors"]
        forms = {p: {c: 2 for c, v in prev[p]["calibration"].items() if v["form"] == 2} for p in ("named", "plain")}
        K.place = None
        name, kind = f"compat_{reader}", "rounds"
        pair_names, pair_run, pf = pairs_for(K, V0, kind, compat=forms)
    else:
        rd = load(f"reader_{reader}", HERE / "readers" / f"{reader}.py")
        hashes[f"readers/{reader}.py"] = sha(HERE / "readers" / f"{reader}.py")
        t = rd.read(root, arg)
        K, V0, muni = build(t)
        name, kind, facts = t["name"], t["kind"], t.get("facts", {})
        if "--marks-only" not in opt:
            pair_names, pair_run, pf = pairs_for(K, V0, kind)
    if "--marks-only" in opt:
        M = real_marks(K, V0, muni); M.to_csv(der / f"{name}_real_marks.csv", index=False)
        print(name, len(M), "lines;", M.check.value_counts().to_dict() if len(M) else {})
        return
    check = checker(K, muni, pair_names, pair_run)
    base, bsize = check(V0)
    CH = tuple(pair_names) + ("rows", "totals")
    FREE = tuple(pair_names) + ("rows", "rows_loose", "totals")          # as slips.main: any far row counts, matched or not
    marked0 = {i for key in FREE for i, _ in base[key]}
    polls = lambda keys, m=base: len({i for key in keys for i, _ in m[key]})
    T0 = E.totals(K, V0)
    nm = pd.Series(muni).value_counts()
    out = {"name": name, "kind": kind, "tested_on": K.tested_on, "polls": K.n, "seeds": seeds, "hashes": hashes, "facts": facts, **pf,
           "shape": {"contests": {c: {"options": int(V0[c].shape[1]), "polls_with_25": int((T0[c] >= MIN_N).sum()), "valid_votes": float(np.nansum(V0[c])), "ref": K.contests[c].get("ref")} for c in V0},
                     "municipalities": int(len(nm)), "polls_per_municipality_median": float(nm.median()), "polls_alone_in_their_municipality": int((nm == 1).sum()),
                     "types_of_poll": int(len(pd.unique(K.grp))), "ballot_styles": int(K.n_styles)},
           "cut_offs": {"far": FAR, "near": S.NEAR, "min_ballots": MIN_N, "min_difference": S.MIN_DIFF, "total_tolerance": S.TOL, "kappa": S.KAPPA, "strict_low_max": STRICT},
           "real_file": {k: {"marks": v[0], "checked": v[1], "per_10k": round(1e4 * v[0] / max(v[1], 1), 2)} for k, v in bsize.items() if isinstance(v, tuple)},
           "real_file_polls": {"shipped_check": polls(pair_names), "rows": polls(["rows"]), "rows_strict": polls(["rows_strict"]), "totals": polls(["totals"]),
                               "new_checks": polls(["rows", "totals"]), "new_checks_strict": polls(["rows_strict", "totals"]),
                               "any": polls(CH), "any_strict": polls(tuple(pair_names) + ("rows_strict", "totals"))}}
    out["real_file"]["rows"].update(exchanged=bsize["rows_exchanged"], low=bsize["rows_low"], low_strict=bsize["rows_low_strict"])
    print(name, "base", round(time.time() - t0), "s", out["real_file_polls"], flush=True)
    labels = sorted({S.label(c) for c in V0})
    free = np.array([i for i in range(K.n) if i not in marked0])
    k = int(min(300, max(16, 0.01 * K.n)))
    rows, elsewhere = [], {c: 0 for c in CH + ("rows_strict",)}
    for seed in range(1, seeds + 1):
        rng = np.random.default_rng(seed)
        V = {c: v.copy() for c, v in V0.items()}
        planted = []
        for tt, i in enumerate(rng.permutation(free)[: 3 * k]):
            if len(planted) >= k:
                break
            lab = labels[int(rng.integers(len(labels)))]
            cs = [c for c in V0 if S.label(c) == lab and T0[c][i] >= MIN_N]
            if not cs:
                continue
            c = cs[int(rng.integers(len(cs)))]
            main_ = K.main[c, K.style[i]]
            kinds = S.KINDS if V0[c].shape[1] > 2 else [x for x in S.KINDS if x not in ("wrong row", "shift")]
            for a in range(len(kinds)):
                kd = kinds[(tt + a) % len(kinds)]
                v2 = S.mutate(kd, V0[c][i], main_, rng)
                if v2 is not None:
                    break
            else:
                continue
            V[c][i] = v2
            planted.append((seed, int(i), c, lab, kd, float(T0[c][i]), float(np.nanmax(np.abs(v2 - V0[c][i])) / T0[c][i])))
        m, _ = check(V)
        pl = {p[1] for p in planted}
        at = {key: {i for i, _ in m[key]} for key in m}
        for key in elsewhere:
            elsewhere[key] += len({i for i, _ in m[key] - base[key]} - pl)
        for seed_, i, c, lab, kd, T, size in planted:
            f = {key: (i, c) in m[key] for key in m}
            pr = any(f[p] for p in pair_names); pr_at = any(i in at[p] for p in pair_names)
            rows.append({"seed": seed_, "i": i, "contest": c, "label": lab, "mistake": kd, "ballots": T, "size": size,
                         "pairs": pr, **{p: f[p] for p in pair_names}, "rows": f["rows"], "rows_strict": f["rows_strict"], "rows_loose": f["rows_loose"], "totals": f["totals"],
                         "any": pr or f["rows"] or f["totals"], "pairs_at_poll": pr_at,
                         "new_at_poll": i in at["rows"] or i in at["totals"], "new_strict_at_poll": i in at["rows_strict"] or i in at["totals"],
                         "any_at_poll": pr_at or i in at["rows"] or i in at["totals"], "any_strict_at_poll": pr_at or i in at["rows_strict"] or i in at["totals"]})
        print(name, "seed", seed, round(time.time() - t0), "s", len(planted), flush=True)
    P = pd.DataFrame(rows)
    flags = ["pairs"] + list(pair_names) + ["rows", "rows_strict", "rows_loose", "totals", "any", "pairs_at_poll", "new_at_poll", "new_strict_at_poll", "any_at_poll", "any_strict_at_poll"]
    out["planted"] = {}
    if len(P):
        for (lab, kd), d in P.groupby(["label", "mistake"]):
            out["planted"].setdefault(lab, {})[kd] = {"planted": len(d), **{f: round(float(d[f].mean()), 4) for f in flags}}
        out["planted_all_contests"] = {kd: {"planted": len(d), **{f: round(float(d[f].mean()), 4) for f in flags}} for kd, d in P.groupby("mistake")}
        out["by_size"] = {}
        bands = [(0, .01), (.01, .02), (.02, .05), (.05, .1), (.1, .2), (.2, 9e9)]
        for kd in ("part", "digit"):
            d = P[P.mistake == kd]
            out["by_size"][kd] = {f"{int(100 * lo)}-{int(100 * hi) if hi < 9 else ''}% of the valid votes": {"planted": int(((d["size"] >= lo) & (d["size"] < hi)).sum()),
                                  "pairs_at_poll": round(float(d.pairs_at_poll[(d["size"] >= lo) & (d["size"] < hi)].mean()), 4) if ((d["size"] >= lo) & (d["size"] < hi)).any() else None,
                                  "any_at_poll": round(float(d.any_at_poll[(d["size"] >= lo) & (d["size"] < hi)].mean()), 4) if ((d["size"] >= lo) & (d["size"] < hi)).any() else None} for lo, hi in bands}
        P.assign(id=[K.ids[i] for i in P.i]).to_csv(der / f"{name}_plants.csv.gz", index=False)
    out["planted_per_run"] = k; out["polls_free_to_plant_in"] = int(len(free)); out.update(check.fails)
    out["new_marked_polls_elsewhere_per_run"] = {key: round(v / seeds, 2) for key, v in elsewhere.items()}
    out["seconds"] = round(time.time() - t0)
    (der / f"{name}.json").write_text(json.dumps(out, indent=1, default=float))
    print("done", name, out["seconds"], "s")


if __name__ == "__main__":
    main()
