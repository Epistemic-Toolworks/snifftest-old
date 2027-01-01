"""A questions file in the referendum project's standard table (one row per poll and question:
unit, unit_type, q, opt1, opt2[, place]). arg: the path of the .parquet file.
Poll = unit. Type of poll = unit_type as published. Options = the two answers (opt1, opt2). Questions in the
file's own order; Q1's reference is the second question, every other question's reference is the first.
No municipality is read: every contest has two options, so the rows check does not read the file.
Electors at each poll, where the table has them, become the turnout's registered column. The table's own `valid` is the two
answers added (in all but one vote), so it is not carried. Swiss federal votes: the ballots cast for each question at each
commune are taken from the raw download beside the table (raw/baseline/<vote>/<date>/communes.json), each question matched
to the download's by its Yes and No counts; a question that does not match is left without them."""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg):
    p = Path(arg); u = pd.read_parquet(p)
    u = u[u.opt1.notna() & u.opt2.notna()]
    qs = sorted(u.q.unique(), key=lambda q: (len(str(q)), str(q)) if not isinstance(q, (int, np.integer)) else (0, int(q)))
    ids = list(pd.unique(u.unit)); pos = {x: i for i, x in enumerate(ids)}
    first = u.drop_duplicates("unit").set_index("unit")
    contests = {}
    names = [f"Q{k}" for k in range(1, len(qs) + 1)]
    for k, q in enumerate(qs):
        d = u[u.q == q].drop_duplicates("unit")
        M = np.full((len(ids), 2), np.nan)
        r = d.unit.map(pos).values
        M[r, 0], M[r, 1] = d.opt1.values, d.opt2.values
        contests[names[k]] = {"opts": ["first", "second"], "V": M, "ref": (names[1] if k == 0 else names[0]) if len(qs) > 1 else None}
    for k, (name, cast) in enumerate(zip(names, _swiss_cast(p, ids, contests, names))):
        if cast is not None:
            contests[name]["cast"] = cast
    t = {"name": p.stem, "tested_on": f"{p.stem}: {len(qs)} questions at {len(ids)} polls", "kind": "questions", "ids": [str(x) for x in ids],
         "muni": ["all"] * len(ids), "grp": first.unit_type.reindex(ids).fillna("unknown").astype(str).tolist(), "style": ["all"] * len(ids),
         "contests": contests, "facts": {"rows_in_file": int(len(u)), "question_labels": [str(q) for q in qs]}}
    if "place" in u:
        t["place"] = first.place.reindex(ids).astype(str).tolist()
    if "electors" in u:
        reg = pd.to_numeric(first.electors.reindex(ids), errors="coerce").to_numpy(float)
        if np.isfinite(reg).mean() > 0.9:
            t["turnout"] = {"registered": reg}
    return t


def _swiss_cast(p, ids, contests, names):
    """Ballots cast for each question at each commune, from the raw Swiss download; None for a question not matched."""
    out = [None] * len(names)
    raw = sorted((p.parents[2] / "raw" / "baseline" / p.stem).glob("*/communes.json")) if p.stem.startswith("ch-") else []
    if not raw:
        return out
    doc = json.loads(raw[-1].read_text(encoding="utf-8"))
    pos = {x: i for i, x in enumerate(ids)}
    found = []
    for v in doc["schweiz"]["vorlagen"]:
        ja, nein, cast = (np.full(len(ids), np.nan) for _ in range(3))
        for kt in v.get("kantone", []):
            for g in kt.get("gemeinden", []):
                i = pos.get(str(g.get("geoLevelnummer")))
                r = g.get("resultat") or {}
                if i is None:
                    continue
                for arr, key in ((ja, "jaStimmenAbsolut"), (nein, "neinStimmenAbsolut"), (cast, "eingelegteStimmzettel")):
                    if r.get(key) is not None:
                        arr[i] = r[key]
        found.append((ja, nein, cast))
    for k, name in enumerate(names):
        M = contests[name]["V"]
        for ja, nein, cast in found:
            ok = np.isfinite(M[:, 0]) & np.isfinite(ja)
            if ok.sum() > 0.9 * np.isfinite(M[:, 0]).sum() and (M[ok, 0] == ja[ok]).all() and (M[ok, 1] == nein[ok]).all():
                out[k] = cast
                break
    return out
