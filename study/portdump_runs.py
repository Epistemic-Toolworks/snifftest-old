"""Dump one file's runs of low rows (study/runs.py) and the study's planted runs with what the run check found on each, for the JavaScript
port (app/runs.js) to be checked against.
  python3.13 -I portdump_runs.py <data root> <name> [<name> ...] [--out=<folder>]

Nothing here is a check and nothing frozen is edited. It loads runs.py and sweep.py as they stand and calls runs.py's own functions;
the planting loop is runs.one(..., plant_too=True), step for step (seed 1, DRAWS = 2, lengths 3, 5, 10, the ways "zero" and "pasted"),
with what it throws away kept: the planted counts, the runs found, the labels. The sum of the cases is checked against the study's stored
score of the file ($DATA/_derived/runs/<class>/<name>.json) and the run stops if they differ.
The table is not written again: it is in the dump of study/portdump.py ($DATA/_derived/port/<name>.port.json); this file refers to it by name.
Polls are indices into that table's polls; options are indices into the contest's option list; the planted change is one column of one contest:
"new" is the count put in at each of the run's polls.
Output: <out>/<name>.json (default <data root>/_derived/port_runs/). It names real polls (by index), so it stays outside the repository.
"""
import csv
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


RN = _load("runs", HERE / "runs.py")
SW = _load("sweep", HERE / "sweep.py")


def num(x):
    x = float(x)
    return int(x) if x.is_integer() else x


def runs_of(G, labels):
    return [{"c": c, "j": int(j), "polls": [int(i) for i in polls], "v": [num(x) for x in v], "gaps": [num(x) for x in gaps], "short": num(s),
             "total_short_too": lab} for c, j, polls, v, gaps, s, lab in zip(G.c, G.j, G.polls, G.v, G.gaps, G.short, labels)]


def where(name):
    with open(HERE / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r["arg"].split(":")[0] == name and r["class"] in RN.CLASSES:
                return r["class"], r["reader"], r["arg"]
    raise SystemExit("not in sweep_files.csv: " + name)


def dump(root, name, out):
    cls, reader, arg = where(name)
    S, t, K, V, muni = RN.table(reader, root, arg)
    R0, score = S.rows_check(K, V, muni)
    R = RN.positions(R0, muni)
    has_ref = {c for c, C in K.contests.items() if C.get("ref")}
    TC = S.totals_check(K, V) if has_ref else None
    ex0, low0 = RN.rows_sets(S, R0, score); ex0s, low0s = RN.rows_sets(S, R0, score, strict=True)
    G0, G0s = RN.find_runs(R, RN.LOW), RN.find_runs(R, RN.LOW_STRICT)
    doc = {"name": t["name"], "kind": t["kind"], "reader": reader, "arg": arg, "polls": len(K.ids), "polls_read": int(R.i.nunique()), "rows_read": int(len(R)),
           "port": f"_derived/port/{t['name']}.port.json",
           "constants": {"NEAR": RN.NEAR, "MIN_E": RN.MIN_E, "RUN": RN.RUN, "MIN_SHORT": RN.MIN_SHORT, "LOW": RN.LOW, "LOW_STRICT": RN.LOW_STRICT, "FAR": S.FAR, "MIN_DIFF": S.MIN_DIFF,
                         "LENGTHS": list(RN.LENGTHS), "HOWS": list(RN.HOWS), "DRAWS": RN.DRAWS, "MAIN_SHARE": RN.MAIN_SHARE, "MAIN_E": RN.MAIN_E, "ROOM": RN.ROOM},
           "base": {"runs": runs_of(G0, RN.total_labels(G0, TC)), "runs_strict": runs_of(G0s, RN.total_labels(G0s, TC)),
                    "rows_polls": len({i for i, _ in ex0} | {i for i, _, _ in low0}), "rows_strict_polls": len({i for i, _ in ex0s} | {i for i, _, _ in low0s})},
           "cases": []}
    rng = np.random.default_rng(1); taken = set(G0.m.unique()); nmax = max(1, min(20, int(R.m.nunique()) // 20))
    rm0, rm0s = RN.run_marks(G0), RN.run_marks(G0s)
    P = defaultdict(lambda: defaultdict(int))                    # the study's own tally, to compare with the stored score
    for length in RN.LENGTHS:
        cand = RN.candidates(R, length)
        for draw in range(RN.DRAWS):
            st = RN.sites(R, cand, taken, length, nmax, rng)
            for how in (RN.HOWS if st else ()):
                V1, news = RN.apply(V, R, st, how)
                if all(x is None for x in news):
                    continue
                try:
                    R1, score1 = S.rows_check(K, V1, muni)
                except ValueError:
                    continue
                Rp = RN.positions(R1, muni); G1, G1s = RN.find_runs(Rp, RN.LOW), RN.find_runs(Rp, RN.LOW_STRICT)
                marks = {"run": RN.run_marks(G1) - rm0, "run_strict": RN.run_marks(G1s) - rm0s}
                ex1, low1 = RN.rows_sets(S, R1, score1); ex1s, low1s = RN.rows_sets(S, R1, score1, strict=True)
                lab1 = RN.total_labels(G1, S.totals_check(K, V1)) if has_ref else [None] * len(G1)
                case = {"length": length, "how": how, "draw": draw, "sites": [], "runs": runs_of(G1, lab1), "runs_strict": runs_of(G1s, [None] * len(G1s))}
                for (c, j, m, polls, e0), new in zip(st, news):
                    if new is None:
                        continue
                    lowc = new <= RN.LOW * e0; pl = [int(i) for i in polls]
                    cell = P[f"{length}|{how}|{RN.band(float(np.median(e0)))}|{int(lowc.all())}"]
                    hit = {k: sum((i, c, j) in s for i in pl) for k, s in marks.items()}
                    hit["rows"] = sum(((i, c, j) in low1 and (i, c, j) not in low0) or ((i, c) in ex1 and (i, c) not in ex0) for i in pl)
                    hit["rows_strict"] = sum(((i, c, j) in low1s and (i, c, j) not in low0s) or ((i, c) in ex1s and (i, c) not in ex0s) for i in pl)
                    cell["runs"] += 1; cell["polls"] += length; cell["polls_low_by_construction"] += int(lowc.sum())
                    for k in RN.CHECKS:
                        cell[k + "_any"] += int(hit[k] > 0); cell[k + "_half"] += int(2 * hit[k] >= length); cell[k + "_polls"] += int(hit[k])
                    cell["either_any"] += int(hit["run"] > 0 or hit["rows"] > 0)
                    if c in has_ref:
                        cell["with_a_second_contest"] += 1
                        if hit["run"] > 0:
                            labs = [x for x, gc, gj, gp in zip(lab1, G1.c, G1.j, G1.polls) if gc == c and int(gj) == j and set(pl) & {int(i) for i in gp}]
                            cell["caught_with_a_second_contest"] += 1; cell["caught_total_short_too"] += int(any(x is True for x in labs))
                    case["sites"].append({"c": c, "j": int(j), "polls": pl, "e0": [num(x) for x in e0], "new": [num(x) for x in new], "band": RN.band(float(np.median(e0))),
                                          "low_by_construction": int(lowc.all()), "study_hits": {k: int(v) for k, v in hit.items()}})
                doc["cases"].append(case)
    mine = {k: dict(v) for k, v in P.items()}
    stored = Path(root) / "_derived" / "runs" / cls / f"{t['name']}.json"
    theirs = json.loads(stored.read_text())["planted"]
    assert mine == theirs, "the replay of the planted runs differs from the stored score of " + name
    doc["stored_cells"] = theirs
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{t['name']}.json"
    p.write_text(json.dumps(doc, separators=(",", ":")))
    return p, doc


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    root = Path(args[0]); out = Path(opt["--out"]) if "--out" in opt else root / "_derived" / "port_runs"
    for name in args[1:]:
        p, d = dump(root, name, out)
        print(name, "runs as published", len(d["base"]["runs"]), "strict", len(d["base"]["runs_strict"]), "cases", len(d["cases"]), "->", p, flush=True)


if __name__ == "__main__":
    main()
