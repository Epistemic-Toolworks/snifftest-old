"""France, constitutional referendum of 29 May 2005 (Treaty establishing a Constitution for Europe), Ministere de
l'Interieur results by bureau de vote (data.gouv.fr). arg: "fr-nat-2005-05-29" (file RF05_BVot.txt).

File: latin-1, ';' separated, CRLF, with a header block of "--" comment lines (the field list) that is skipped. LONG
layout: two rows per bureau, one for OUI and one for NON. Fields: 1 round number, 2 region code, 3 department code,
4 arrondissement, 5 legislative constituency, 6 canton, 7 commune code, 8 registered voters of the whole commune,
9 commune name, 10 bureau number, 11 registered, 12 voters, 13 abstentions, 14 valid, 15 answer (OUI or NON, sometimes
padded with spaces), 16 votes. A bureau number can itself contain a ';' (Caen: "01;1"), which makes those rows one field
longer: the reader takes the first 9 fields as the head, the last 6 as registered..votes, and joins what lies between as the
bureau number.
A poll = one bureau = (department code | commune code | bureau number). Rows dropped: none (no total rows exist; header
lines begin with "--"). Option answers: OUI first, NON second (file order); blank and invalid are not in the file at all.
Kind questions: one contest Q1, ref None. Municipality = commune (department code | commune code). Ballot style "all".
Type of poll = no column in the file, so by department code: ZZ = "abroad", other Z*, 97*, 98* = "overseas", else "mainland";
under 150 polls = "other types". facts holds the sums for the comparison in VERIFY.txt."""
from pathlib import Path

import numpy as np
import pandas as pd

WHAT = "France, referendum on the European constitution, 29 May 2005, by bureau de vote"


def read(root, arg="fr-nat-2005-05-29"):
    rows = []
    with open(Path(root) / arg / "RF05_BVot.txt", encoding="latin-1") as f:
        for line in f:
            if line.startswith("--") or not line.strip():
                continue
            p = line.rstrip("\r\n").split(";")
            head, tail = p[:9], p[-6:]
            rows.append((head[2], head[6], ";".join(p[9:-6]), head[8], *tail))
    t = pd.DataFrame(rows, columns=["dep", "com", "bv", "name", "ins", "vot", "abs", "exp", "ans", "voix"])
    t["ans"] = t.ans.str.strip()
    assert set(t.ans) == {"OUI", "NON"}, set(t.ans)
    for c in ("ins", "vot", "abs", "exp", "voix"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["id"] = t.dep + "|" + t.com + "|" + t.bv
    assert not t.duplicated(["id", "ans"]).any(), "a poll has the same answer twice"
    w = t.pivot(index="id", columns="ans", values="voix")[["OUI", "NON"]].reindex(t.id.drop_duplicates())
    one = t.drop_duplicates("id").set_index("id").reindex(w.index)
    dep = one.dep
    grp = np.where(dep == "ZZ", "abroad", np.where(dep.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    n = len(w)
    V = w.to_numpy(float)
    facts = {"rows_in_file": int(len(t)), "polls": int(n), "rows_dropped_as_totals": 0, "registered": float(one.ins.sum()), "voters": float(one.vot.sum()),
             "abstentions": float(one["abs"].sum()), "valid": float(one.exp.sum()), "oui": float(np.nansum(V[:, 0])), "non": float(np.nansum(V[:, 1])),
             "polls_where_oui_plus_non_differs_from_valid": int((np.nansum(V, axis=1) != one.exp.to_numpy()).sum()),
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": one.ins.to_numpy(float), "voters": one.vot.to_numpy(float)}, "name": arg, "tested_on": WHAT, "kind": "questions", "ids": list(w.index), "muni": [i.rsplit("|", 1)[0] for i in w.index], "grp": list(grp),
            "style": ["all"] * n, "contests": {"Q1": {"opts": ["OUI", "NON"], "V": V, "ref": None}}, "facts": facts}
