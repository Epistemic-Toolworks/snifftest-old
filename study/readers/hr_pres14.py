"""Croatia, presidential election 28 Dec 2014 and run-off 11 Jan 2015, State Electoral Commission (izbori.hr) open-data archive.
arg: "hr-nat-2014-12-28". File: Rezultati.zip with 2014_Predsjednik/1_krug/..._rezultati.csv (round 1) and 2_krug/..._rezultati.csv
(round 2); the .xlsx copies are ignored. Delimiter ';', cp1250, one header row, one row per polling station (biracko mjesto):
6,350 rows in round 1 and 6,353 in round 2. Line breaks inside the header names appear in the CSV as ", " and are removed here (the
XLSX header shows the true names). Every candidate column is followed by a "(%)" column (text such as "45,08%"; not options).
Poll = Rbr.zupanije | Oznaka Gr/Op/Dr | Grad/opcina/drzava | Rbr BM | Naziv BM (abroad rows have an empty county and the country in the
municipality column). Rows dropped: none for being totals (the files have no total or subtotal rows); polls present in only one
round are dropped (counted in facts) because `rounds` needs polls matched by id.
Options = the candidates as the file names them: round1 = all four (Grabar-Kitarovic, Josipovic, Kujundzic, Sincic), ref None;
round2 = the two finalists (Josipovic, Grabar-Kitarovic), ref round1. Blank/invalid ballots (Nevazeci listici) are not options.
Check: at every row the candidate columns sum to Vazeci listici (asserted). Municipality = Grad/opcina/drzava. Ballot style "all".
Type of poll "all" (no type column). Kind: rounds.
Publisher's totals: the zip has no total rows or summary file, and the archive page is script-driven with no file link, so no
publisher national total could be set against the sums; facts gives the file's own sums only."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["Rbr.županije", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM", "Naziv BM"]
P = "2014_Predsjednik/{k}_krug/2014_Predsjednik_{k}_krug_rezultati_po_birackim_mjestima_rezultati.csv"


def _name(c):
    c = c.replace("-, ", "-").replace(" , ", " ").replace(", , ", ", ")
    return re.sub(r"\s+", " ", c).strip()


def _load(z, k):
    t = pd.read_csv(io.BytesIO(z.read(P.format(k=k))), sep=";", encoding="cp1250", dtype=str, keep_default_na=False)
    t.columns = [_name(c) for c in t.columns]
    t["id"] = t[KEY[0]] + "|" + t[KEY[1]] + "|" + t[KEY[2]] + "|" + t[KEY[3]] + "|" + t[KEY[4]]
    return t


def read(root, arg=None):
    arg = arg or "hr-nat-2014-12-28"
    with zipfile.ZipFile(Path(root) / arg / "Rezultati.zip") as z:
        t1, t2 = _load(z, 1), _load(z, 2)
    assert t1.id.is_unique and t2.id.is_unique
    ids = sorted(set(t1.id) & set(t2.id))
    r1, r2 = t1.set_index("id").loc[ids], t2.set_index("id").loc[ids]
    c1 = [c for c in r1.columns[13:] if not c.startswith("(%)")]
    c2 = [c for c in r2.columns[13:] if not c.startswith("(%)")]
    V1 = r1[c1].astype(float).values
    V2 = r2[c2].astype(float).values
    assert (V1.sum(axis=1) == r1["Važeći listići"].astype(float).values).all()
    assert (V2.sum(axis=1) == r2["Važeći listići"].astype(float).values).all()
    assert set(c2) <= set(c1)
    muni = list(r1["Grad/općina/država"])
    facts = {"rows_round1": int(len(t1)), "rows_round2": int(len(t2)), "dropped_total_rows": 0,
             "dropped_unmatched_polls": int(len(set(t1.id) ^ set(t2.id))), "polls": len(ids),
             "unmatched_in_round1_only": int(len(set(t1.id) - set(t2.id))), "unmatched_in_round2_only": int(len(set(t2.id) - set(t1.id))),
             "valid_round1": int(r1["Važeći listići"].astype(float).sum()), "valid_round2": int(r2["Važeći listići"].astype(float).sum()),
             "electors_round1": int(r1["Ukupno birača"].astype(float).sum()), "electors_round2": int(r2["Ukupno birača"].astype(float).sum()),
             "candidate_sums_round1": {c: int(V1[:, i].sum()) for i, c in enumerate(c1)},
             "candidate_sums_round2": {c: int(V2[:, i].sum()) for i, c in enumerate(c2)},
             "publisher_totals": "none in the zip and none reachable as a file (the archive page is script-driven); sums not set against a "
                                 "publisher total; row-level check only (candidates add to Vazeci listici in every row)"}
    n = len(ids)
    tn = lambda r: {"registered": r["Ukupno birača"].astype(float).values, "voters": r["Glasovalo birača"].astype(float).values}
    return {"turnout": {"round1": tn(r1), "round2": tn(r2)}, "name": arg, "tested_on": "Croatia, presidential, 28 Dec 2014 and 11 Jan 2015, by polling station", "kind": "rounds",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": c2, "V": V2, "ref": "round1"}, "round1": {"opts": c1, "V": V1, "ref": None}},
            "facts": facts}
