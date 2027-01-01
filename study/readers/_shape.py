"""One line of facts about the table a reader returns, and proof that sweep.py can build it. Scores nothing.
  python -I _shape.py <reader> <data root> [reader argument] [--out=<folder>]
Writes <out>/<reader>__<arg>.json: polls, municipalities, types, styles, contests with their sums and the
reference contest sweep.py will use, and whether the shipped check reads the file."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import sweep as W      # loads slips, engine, check; nothing is run on the file but validate and Kind


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    reader, root = args[0], Path(args[1]); arg = args[2] if len(args) > 2 else None
    out = {"reader": reader, "arg": arg, "ok": False}
    t0 = time.time()
    try:
        rd = W.load(f"reader_{reader}", HERE / f"{reader}.py")
        t = rd.read(root, arg)
        out["read_seconds"] = round(time.time() - t0, 1)
        K, V, muni = W.build(t)
        import hashlib
        h = hashlib.sha256()
        for part in (K.ids, list(muni), list(K.grp), list(K.style)):
            h.update("\x1f".join(str(x) for x in part).encode())
        for c in V:
            h.update(c.encode()); h.update("\x1f".join(str(o) for o in K.contests[c]["opts"]).encode()); h.update(np.ascontiguousarray(V[c]).tobytes())
        out["table_sha256"] = h.hexdigest()      # the table itself: if a reader is edited later, this shows the table did not move
        out["reader_sha256"] = W.sha(HERE / f"{reader}.py")
        nm = pd.Series(muni).value_counts()
        g = pd.Series(K.grp).value_counts()
        T = W.E.totals(K, V)
        out.update(ok=True, name=t["name"], kind=t["kind"], tested_on=t["tested_on"], polls=K.n,
                   municipalities=int(len(nm)), polls_alone=int((nm == 1).sum()), muni_median=float(nm.median()),
                   types={str(k): int(v) for k, v in g.head(8).items()}, n_types=int(len(g)), styles=int(K.n_styles),
                   contests={c: {"options": int(V[c].shape[1]), "valid": float(np.nansum(V[c])), "polls25": int((T[c] >= 25).sum()),
                                 "not_on_ballot_cells": int(np.isnan(V[c]).sum()), "ref": K.contests[c].get("ref"),
                                 "top": {str(K.contests[c]["opts"][j]): float(np.nansum(V[c][:, j])) for j in np.argsort(-np.nansum(V[c], axis=0))[:3]}} for c in V},
                   page_reads=bool(W.page_reads(V)) if t["kind"] == "questions" else None,
                   facts=json.dumps(t.get("facts", {}), default=str, ensure_ascii=False)[:1500])
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    out["seconds"] = round(time.time() - t0, 1)
    der = Path(opt.get("--out", root / "_derived" / "sweep" / "shape")); der.mkdir(parents=True, exist_ok=True)
    tag = (arg or "default").replace("/", "_").replace(":", "_")[-80:]
    (der / f"{reader}__{tag}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(reader, arg, "ok" if out["ok"] else out.get("error"), out["seconds"], "s")


if __name__ == "__main__":
    main()
