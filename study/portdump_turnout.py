"""Dump one file's table with its voters/registered columns, the study's turnout marks on it, and the study's planted slips with the turnout marks on each,
for the JavaScript port of the voters-column check (app/turnout.js) to be checked against.
  python3.13 -I portdump_turnout.py <reader> <data root> [reader argument] [--seeds=5] [--stored=<folder of the file's stored score>] [--out=<folder>]

Nothing here is a check and nothing frozen is edited. It loads turnout.py and sweep.py as they stand and calls their own functions.
The planting loop is the one of turnout.one (which replays sweep.main): same seeds, same draws, and the same set of polls
that may be planted in (polls that no earlier check marks in the file as published, pair checks included). With --stored, the plants it
replays are compared with the stored list (as turnout.one does) and the run stops if they differ.
For the base table and for each seed's planted table it writes the marks of all five kinds:
  cannot_votes, cannot_voters, votes_far, votes_far_race, voters_far
Output: <out>/<name>.json (default <data root>/_derived/port_turnout/). It names real polls, so it stays outside the repository.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


TO = _load("turnout", HERE / "turnout.py")
SW = TO.load("sweep", HERE / "sweep.py")
S, E = SW.S, SW.E
KINDS = ("cannot_votes", "cannot_voters", "votes_far", "votes_far_race", "voters_far")


def clean(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else (int(x) if float(x).is_integer() else float(x))
    if isinstance(x, np.integer):
        return int(x)
    return x


def row_list(r):
    return [clean(v) for v in r]


def col(x):
    return None if x is None else [clean(v) for v in np.asarray(x, float)]


def turnout_of(t):
    """The reader's turnout key as given (one pair for every contest, or one pair per contest), NaN -> null."""
    tn = t.get("turnout")
    if not tn:
        return None
    if "voters" in tn or "registered" in tn:
        return {k: col(tn.get(k)) for k in ("registered", "voters")}
    return {c: {k: col(d.get(k)) for k in ("registered", "voters")} for c, d in tn.items()}


def marks_of(M):
    return {k: sorted([int(i), c] for i, c in M[k]) for k in KINDS}


def dump(reader, root, arg, seeds, stored, out):
    root = Path(root)
    t = TO.load(f"reader_{reader}", HERE / "readers" / f"{reader}.py").read(root, arg)
    K, V0, muni = SW.build(t); name, kind = t["name"], t["kind"]; tn = TO.handed(t, K, V0)
    if not tn:
        print("no columns", name); sys.exit(3)
    pair_names, pair_run, _ = SW.pairs_for(K, V0, kind); check = SW.checker(K, muni, pair_names, pair_run)
    base, _ = check(V0)
    FREE = tuple(pair_names) + ("rows", "rows_loose", "totals")
    marked0 = {i for key in FREE for i, _ in base[key]}
    M0, _ = TO.marks(V0, tn, K, S, E)
    T0 = E.totals(K, V0); labels = sorted({S.label(c) for c in V0})
    free = np.array([i for i in range(K.n) if i not in marked0]); k = int(min(300, max(16, 0.01 * K.n)))
    doc = {"name": name, "kind": kind, "reader": reader, "polls": K.n,
           "grp": [str(x) for x in K.grp], "style": [str(x) for x in K.style],
           "contests": {c: {"opts": list(t["contests"][c]["opts"]), "V": [row_list(r) for r in V0[c]]} for c in V0},
           "turnout": turnout_of(t),
           "constants": {"FAR": S.FAR, "MIN_N": S.MIN_N, "MIN_DIFF": S.MIN_DIFF, "TOL": S.TOL, "RACE_MIN": TO.RACE_MIN, "GATE": TO.GATE},
           "base": marks_of(M0), "seeds": []}
    P0 = None
    if stored:
        P0 = pd.read_csv(stored / f"{name}_plants.csv.gz")
        tj = root / "_derived" / "turnout" / stored.name / f"{name}.json"       # the study's stored 20-seed turnout score of this file
        if tj.exists():
            doc["stored_turnout"] = json.loads(tj.read_text())
    for seed in range(1, seeds + 1):                       # turnout.one's loop, verbatim
        rng = np.random.default_rng(seed); V = {c: v.copy() for c, v in V0.items()}; planted = []
        for tt, i in enumerate(rng.permutation(free)[: 3 * k]):
            if len(planted) >= k:
                break
            lab = labels[int(rng.integers(len(labels)))]
            cs = [c for c in V0 if S.label(c) == lab and T0[c][i] >= SW.MIN_N]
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
            V[c][i] = v2; planted.append({"i": int(i), "c": c, "mistake": kd, "row": row_list(v2)})
        M, _ = TO.marks(V, tn, K, S, E)
        doc["seeds"].append({"seed": seed, "planted": planted, "marks": marks_of(M)})
    if P0 is not None:                                      # the replay must equal the stored list of plants (first `seeds` seeds)
        mine = [(s["seed"], p["i"], p["c"], p["mistake"]) for s in doc["seeds"] for p in s["planted"]]
        theirs = [tuple(r) for r in P0[P0.seed <= seeds][["seed", "i", "contest", "mistake"]].itertuples(index=False, name=None)]
        assert mine == theirs, "the replay of the planted mistakes differs from the stored list"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{name}.json"
    p.write_text(json.dumps(doc, separators=(",", ":")))
    return p, doc


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    reader, root = args[0], Path(args[1]); arg = args[2] if len(args) > 2 else None
    out = Path(opt["--out"]) if "--out" in opt else root / "_derived" / "port_turnout"
    p, doc = dump(reader, root, arg, int(opt.get("--seeds", 5)), Path(opt["--stored"]) if "--stored" in opt else None, out)
    print(p, doc["polls"], "polls;", {k: len(v) for k, v in doc["base"].items()}, "planted/seed", [len(s["planted"]) for s in doc["seeds"]])


if __name__ == "__main__":
    main()
