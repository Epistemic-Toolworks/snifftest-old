"""Two tests on real mistakes (PREREGISTRATION.md, fourth entry of 19 December 2026). Nothing here changes a check
or a cut-off: it builds a table with sweep.py, runs sweep.py's own checker on it, and reports.

  python -I real.py case <reader> <arg> <data root> <poll id> [<poll id> ...]
      A documented case in a file we hold as first published: does each check mark that poll, how far out does it
      stand, and how many other polls does the same check mark in the file.

  python -I real.py pair <first-count reader> <arg> <official reader> <arg> <data root> [--out=<folder>]
      A first count against the official count. The checks run on the first count alone; the official count is used
      afterwards to say which polls differed, by how much (sum over options of |A - B| as a share of B's valid
      votes) and in what way (exchanged, one count, zero, several).
Results go to <data root>/_derived/real/ (outside the repository: they name real polls)."""
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "readers"))
import sweep as W                                                                            # noqa: E402

E, S = W.E, W.S
BANDS = [(0, 0, "none"), (0, .02, "under 2 in 100"), (.02, .05, "2 to 5"), (.05, .10, "5 to 10"), (.10, .20, "10 to 20"), (.20, 9e9, "20 or more")]
CHECKS = ("named", "plain", "page", "rows", "rows_strict", "rows_loose", "totals")


def table(reader, arg, root):
    t = importlib.import_module(reader).read(root, arg)
    K, V, muni = W.build(t)
    return t, K, V, muni


def marks(K, V, muni, kind):
    names, run, facts = W.pairs_for(K, V, kind)
    m, size = W.checker(K, muni, names, run)(V)
    polls = {k: {int(i) for i, _ in v} for k, v in m.items()}
    return polls, {k: v for k, v in size.items()}, facts, names


def far_table(K, V, kind):
    """The shipped pairs check's own line for every poll (rounds, lists, two votes): how far out it stands."""
    out = {}
    if kind not in ("rounds", "lists", "two_votes"):
        return out
    for p in ("named", "plain"):
        forms = E.choose_forms(K, V, p, W.FAR)[0]
        out[p] = E.run(K, V, p, W.FAR, forms, group=False)["S"]
    return out


def case(reader, arg, root, ids):
    t, K, V, muni = table(reader, arg, root)
    polls, size, facts, names = marks(K, V, muni, t["kind"])
    R = far_table(K, V, t["kind"])
    res = {"file": t["name"], "tested_on": t["tested_on"], "kind": t["kind"], "polls": K.n, "shipped_check": facts.get("shipped_check"),
           "marked_polls_in_file": {k: len(v) for k, v in polls.items()}, "cases": []}
    for pid in ids:
        i = K.ids.index(pid)
        row = {"id": pid, "counts": {c: dict(zip(K.contests[c]["opts"], [None if not np.isfinite(x) else int(x) for x in V[c][i]])) for c in V},
               "marked_by": {k: i in v for k, v in polls.items()}}
        for p, S_ in R.items():
            r = S_[S_.i == i]
            zc = [c for c in S_.columns if c.lower() in ("z", "zrev", "far", "z_as", "z_sw", "score", "c")]
            row[f"{p}_lines"] = r[zc].round(2).to_dict("records")
            if "z" in S_.columns and len(r):
                az = S_.z.abs(); row[f"{p}_rank_by_size"] = f"{int((az > r.z.abs().max()).sum()) + 1} of {len(S_)}"
        res["cases"].append(row)
    return res


def kind_of(a, b):
    d = a != b
    nd = int(d.sum())
    if nd == 0:
        return "none"
    if nd == 2:
        j, k = np.flatnonzero(d)
        if a[j] == b[k] and a[k] == b[j]:
            return "exchanged"
    if nd == 1:
        j = int(np.flatnonzero(d)[0])
        return "zero" if (a[j] == 0 and b[j] >= 25) else "one count"
    if ((a == 0) & (b >= 25)).any():
        return "zero"
    return "several"


def pair(ra, aa, rb, ab, root, out):
    ta, K, V, muni = table(ra, aa, root)
    polls, size, facts, names = marks(K, V, muni, ta["kind"])
    tb = importlib.import_module(rb).read(root, ab)
    c = next(iter(ta["contests"])); cb = next(iter(tb["contests"]))
    assert list(ta["contests"][c]["opts"]) == list(tb["contests"][cb]["opts"]), "the two tables' options differ"
    A = np.asarray(ta["contests"][c]["V"], float); B = np.asarray(tb["contests"][cb]["V"], float)
    ib = {x: j for j, x in enumerate(map(str, tb["ids"]))}
    rows = []
    for i, pid in enumerate(K.ids):
        j = ib.get(pid)
        if j is None:
            continue
        a, b = A[i], B[j]
        on = np.isfinite(b)                                   # options on the ballot per the official table
        if not (np.isfinite(a[on]).all() and np.isfinite(a).sum() == on.sum()):
            continue                                          # the first count lacks a number somewhere: not counted
        a, b = a[on], b[on]
        if a.sum() < 25 or b.sum() < 25:
            continue
        s = float(np.abs(a - b).sum() / b.sum())
        band = next(n for lo, hi, n in BANDS if (s == 0 and n == "none") or (s > 0 and n != "none" and lo <= s < hi))
        rows.append({"i": i, "id": pid, "valid_official": int(b.sum()), "size": round(s, 4), "band": band, "kind": kind_of(a, b),
                     "note": (ta.get("flags") or [""] * K.n)[i] or "", **{k: int(i in polls.get(k, ())) for k in CHECKS if k in polls}})
    P = pd.DataFrame(rows)
    ck = [k for k in CHECKS if k in P.columns]
    P["any"] = P[[k for k in ck if k != "rows_loose" and k != "rows_strict"]].max(axis=1)
    P["noted"] = P.note.astype(str).str.strip().ne("") & P.note.astype(str).str.strip().ne("-")
    cols = ck + ["any"]
    rate = lambda d: {"polls": int(len(d)), **{k: (round(float(d[k].mean()), 4) if len(d) else None) for k in cols}}
    order = [n for _, _, n in BANDS]
    res = {"first_count": ta["name"], "official": tb["name"], "tested_on": ta["tested_on"], "kind": ta["kind"], "shipped_check": facts.get("shipped_check"),
           "polls_in_first_count_table": K.n, "polls_counted": int(len(P)),
           "marked_polls_in_whole_first_count_table": {k: len(v) for k, v in polls.items()},
           "marks_per_10k_counted_polls": {k: round(1e4 * float(P[k].mean()), 1) for k in cols},
           "share_of_counted_polls_by_band": {n: round(float((P.band == n).mean()), 4) for n in order},
           "caught_by_band": {n: rate(P[P.band == n]) for n in order},
           "caught_by_kind_differences_of_10_in_100_or_more": {k: rate(P[(P.kind == k) & (P["size"] >= .10)]) for k in ("exchanged", "one count", "zero", "several")},
           "caught_by_kind_all_sizes": {k: rate(P[P.kind == k]) for k in ("exchanged", "one count", "zero", "several")},
           "of_marked_polls": {k: {"marked": int(P[k].sum()),
                                   "with_a_difference_of_2_in_100_or_more": round(float((P[P[k] == 1]["size"] >= .02).mean()), 4) if P[k].sum() else None,
                                   "with_a_difference_of_10_in_100_or_more": round(float((P[P[k] == 1]["size"] >= .10).mean()), 4) if P[k].sum() else None} for k in cols},
           "of_all_counted_polls": {"with_a_difference_of_2_in_100_or_more": round(float((P["size"] >= .02).mean()), 4),
                                    "with_a_difference_of_10_in_100_or_more": round(float((P["size"] >= .10).mean()), 4)},
           "by_publishers_own_note_differences_of_10_in_100_or_more": {
               "sheet carried a note": rate(P[(P["size"] >= .10) & P.noted]), "sheet carried no note": rate(P[(P["size"] >= .10) & ~P.noted])},
           "notes_seen": P.note.astype(str).value_counts().head(12).to_dict(),
           "hashes": {"real.py": W.sha(Path(__file__)), "sweep.py": W.sha(HERE / "sweep.py"), f"readers/{ra}.py": W.sha(HERE / "readers" / f"{ra}.py"),
                      f"readers/{rb}.py": W.sha(HERE / "readers" / f"{rb}.py")}}
    out.mkdir(parents=True, exist_ok=True)
    P.drop(columns=["i"]).to_csv(out / f"{ta['name']}_pair_polls.csv.gz", index=False)
    return res


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    if args[0] == "case":
        root = Path(args[3]); out = Path(opt.get("--out", root / "_derived" / "real")); out.mkdir(parents=True, exist_ok=True)
        res = case(args[1], args[2], root, args[4:])
        (out / f"case_{res['file']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    else:
        root = Path(args[5]); out = Path(opt.get("--out", root / "_derived" / "real"))
        res = pair(args[1], args[2], args[3], args[4], root, out)
        (out / f"pair_{res['first_count']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
