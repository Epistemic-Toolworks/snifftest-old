"""A documented case that covers a whole group of polls (PREREGISTRATION.md, test C of 19 December 2026).
Nothing here changes a check or a cut-off: it builds the table with sweep.py, runs sweep.py's own checker, and counts
marks by municipality on one contest.

  python -I real_group.py <reader> <arg> <data root> <contest> [<municipality> ...]
For the contest: by municipality, the polls with 25 or more valid votes, how many of them each check marked on that
contest, and the municipality's summed counts. For the municipalities named: the share marked, and the share of the
file's marks on that contest that fall in them. Results go to <data root>/_derived/real/ (they name real places)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "readers"))
import real                                                                                   # noqa: E402

W = real.W


def main():
    reader, arg, root, contest = sys.argv[1:5]; named = sys.argv[5:]
    t, K, V, muni = real.table(reader, arg, root)
    names, run, facts = W.pairs_for(K, V, t["kind"])
    m, size = W.checker(K, muni, names, run)(V)
    X = np.asarray(V[contest], float); ok = np.isfinite(X).all(axis=1) & (np.nansum(X, axis=1) >= 25)
    opts = list(K.contests[contest]["opts"])
    d = pd.DataFrame({"muni": np.asarray(t["muni"], object).astype(str), "ok": ok})          # the reader's own labels (sweep.py turns them into numbers)
    for j, o in enumerate(opts):
        d[o] = np.nan_to_num(X[:, j])
    checks = [k for k in real.CHECKS if k in m]
    for k in checks:
        hit = np.zeros(K.n, bool); hit[[i for i, c in m[k] if c == contest]] = True; d[k] = hit & ok
    d["any"] = d[[k for k in checks if k not in ("rows_loose", "rows_strict")]].any(axis=1)
    g = d[d.ok].groupby("muni"); T = g[opts].sum(); T["polls"] = g.size()
    for k in checks + ["any"]:
        T[k] = g[k].sum()
    T["share_any"] = (T["any"] / T.polls).round(4)
    tot = {k: int(d[k].sum()) for k in checks + ["any"]}
    res = {"file": t["name"], "contest": contest, "options": opts, "polls_with_25_or_more": int(ok.sum()), "shipped_check": facts.get("shipped_check"),
           "marks_on_this_contest": tot, "marks_per_10k": {k: round(1e4 * v / max(int(ok.sum()), 1), 1) for k, v in tot.items()},
           "named": {}, "top_by_share_marked": T.sort_values("share_any", ascending=False).head(10).reset_index().to_dict("records")}
    for n in named:
        r = T.loc[n]
        res["named"][n] = {"polls": int(r.polls), "counts": {o: int(r[o]) for o in opts}, "marked": {k: int(r[k]) for k in checks + ["any"]},
                           "share_marked": {k: round(float(r[k] / r.polls), 4) for k in checks + ["any"]},
                           "share_of_the_files_marks_on_this_contest": {k: (round(float(r[k] / tot[k]), 4) if tot[k] else None) for k in checks + ["any"]}}
    out = Path(root) / "_derived" / "real"; out.mkdir(parents=True, exist_ok=True)
    (out / f"group_{t['name']}_{contest}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(res, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
