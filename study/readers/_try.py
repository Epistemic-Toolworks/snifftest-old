"""Load a reader and print the shape of its table. Scores nothing.
  python -I _try.py <reader> <data root> [arg]"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
KINDS = ("questions", "rounds", "lists", "two_votes", "races", "mixed")


def main():
    name, root = sys.argv[1], Path(sys.argv[2]); arg = sys.argv[3] if len(sys.argv) > 3 else None
    spec = importlib.util.spec_from_file_location(f"reader_{name}", HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    t = m.read(root, arg)
    n = len(t["ids"])
    assert t["kind"] in KINDS, t["kind"]
    assert len(set(t["ids"])) == n, "poll ids repeat"
    print(t["name"], "|", t["tested_on"], "|", t["kind"], "|", n, "polls")
    for k in ("muni", "grp", "style"):
        s = pd.Series(list(t[k])).astype(str); assert len(s) == n, k
        vc = s.value_counts()
        print(f"  {k}: {len(vc)} values; polls per value median {vc.median():.0f}; values with one poll {(vc == 1).sum()}; top {dict(vc.head(4))}")
    g = pd.DataFrame({"g": list(t["grp"]), "s": list(t["style"])}).astype(str).drop_duplicates()
    print("  every type of poll inside one style:", not g.g.duplicated().any())
    for c, d in t["contests"].items():
        M = np.asarray(d["V"], float); assert M.shape == (n, len(d["opts"])), (c, M.shape)
        f = M[np.isfinite(M)]
        assert (f >= 0).all() and (f == np.round(f)).all(), f"{c}: not whole numbers of zero or more"
        tot = np.nansum(M, axis=0); T = np.nansum(M, axis=1)
        top = sorted(zip(tot, d["opts"]), reverse=True)[:8]
        print(f"  contest {c}: {M.shape[1]} options, ref {d.get('ref')}, valid votes {int(tot.sum()):,}, polls with 25+ {(T >= 25).sum()}, median poll {np.median(T[T > 0]) if (T > 0).any() else 0:.0f}, "
              f"cells not on the ballot {int((~np.isfinite(M)).sum())}")
        print("    largest options:", ", ".join(f"{o} {int(v):,}" for v, o in top))
    print("  facts:", t.get("facts"))


if __name__ == "__main__":
    main()
