"""Dump one file's table, the study's marks on it, and the study's planted slips with the marks on each, for the JavaScript port to be checked against.
  python -I portdump.py <reader> <data root> [reader argument] [--seeds=5] [--out=<folder>]

Nothing here is a check. It loads sweep.py as it stands (frozen) and calls its own functions, then replays sweep.main's planting loop
(same seeds, same draws), so the planted slips are exactly the ones the study scored. For every seed it writes the cells that were
changed and the marks the study's rows and totals checks (rows, rows_strict, rows_loose, totals) put on the changed table.
The JavaScript of app/ reads this file, runs its own check on the same table and the same changes, and the marks must agree.

Output: <out>/<name>.port.json (default <data root>/_derived/port/). It names real polls, so it stays outside the repository.
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


SW = _load("sweep", HERE / "sweep.py")
S, E = SW.S, SW.E
MIN_N = S.MIN_N


def clean(x):
    """NaN -> None, numpy -> python, so the JSON is plain."""
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else (int(x) if float(x).is_integer() else float(x))
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def row_list(r):
    return [clean(v) for v in r]


def marks_of(m):
    return {k: sorted([int(i), c] for i, c in m[k]) for k in ("rows", "rows_strict", "rows_loose", "totals")}


def dump(reader, root, arg, seeds, out):
    rd = SW.load(f"reader_{reader}", HERE / "readers" / f"{reader}.py")
    t = rd.read(root, arg)
    K, V0, muni = SW.build(t)
    n = K.n
    check = SW.checker(K, muni, [], lambda V: ({}, 0))
    base, bsize = check(V0)
    T0 = E.totals(K, V0)
    marked0 = {i for key in ("rows", "rows_loose", "totals") for i, _ in base[key]}
    labels = sorted({S.label(c) for c in V0})
    free = np.array([i for i in range(n) if i not in marked0])
    k = int(min(300, max(16, 0.01 * n)))
    doc = {"name": t["name"], "kind": t["kind"], "tested_on": t["tested_on"], "polls": n,
           "ids": [str(x) for x in K.ids], "muni": [str(x) for x in t["muni"]], "grp": [str(x) for x in K.grp], "style": [str(x) for x in K.style],
           "contests": {c: dict({"opts": list(t["contests"][c]["opts"]), "ref": K.contests[c].get("ref"), "V": [row_list(r) for r in V0[c]]},
                             **({"cast": row_list(t["contests"][c]["cast"])} if t["contests"][c].get("cast") is not None else {})) for c in V0},
           "turnout": t.get("turnout"),
           "not_on_ballot": t.get("not_on_ballot"),
           "district": t.get("district"),     # the constituency, where the table's ballot style is one for the whole file     # cells the reader read as 0 for the study's planting, which the office left blank
           "constants": {"FAR": S.FAR, "NEAR": S.NEAR, "MIN_N": S.MIN_N, "MIN_DIFF": S.MIN_DIFF, "TOL": S.TOL, "KAPPA": S.KAPPA, "STRICT": SW.STRICT},
           "base": marks_of(base), "base_size": {k_: list(v) if isinstance(v, tuple) else v for k_, v in bsize.items()}, "seeds": []}
    for seed in range(1, seeds + 1):
        rng = np.random.default_rng(seed)
        V = {c: v.copy() for c, v in V0.items()}
        planted = []
        for tt, i in enumerate(rng.permutation(free)[: 3 * k]):       # sweep.main's loop, verbatim
            if len(planted) >= k:
                break
            lab = labels[int(rng.integers(len(labels)))]
            # (one change from sweep.main's loop: a row with a blank count is not planted in, since slips.py's digit slip cannot change
            #  a blank and stops; a file with blanks may draw different rows than sweep.main would)
            cs = [c for c in V0 if S.label(c) == lab and T0[c][i] >= MIN_N and np.isfinite(V0[c][i]).all()]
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
            planted.append({"i": int(i), "c": c, "label": lab, "mistake": kd, "row": row_list(v2), "ballots": float(T0[c][i])})
        m, _ = check(V)
        doc["seeds"].append({"seed": seed, "planted": planted, "marks": marks_of(m)})
    Path(out).mkdir(parents=True, exist_ok=True)
    p = Path(out) / f"{t['name']}.port.json"
    p.write_text(json.dumps(doc, separators=(",", ":"), default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    return p, doc


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    reader, root = args[0], Path(args[1]); arg = args[2] if len(args) > 2 else None
    out = Path(opt["--out"]) if "--out" in opt else root / "_derived" / "port"
    p, doc = dump(reader, root, arg, int(opt.get("--seeds", 5)), out)
    print(p, doc["polls"], "polls;", {k: len(v) for k, v in doc["base"].items()}, "planted/seed", [len(s["planted"]) for s in doc["seeds"]])


if __name__ == "__main__":
    main()
