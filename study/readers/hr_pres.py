"""Croatia, presidential election 29 Dec 2024 and run-off 12 Jan 2025, State Electoral Commission (izbori.hr) open data.
arg: "hr-nat-2024-12-29". File: Rezultati.zip with rezultati_1krug.csv and rezultati_2krug.csv (the .xlsx copies are ignored).
Delimiter ';', UTF-8 with BOM, a title line first (skipped), one row per polling station (biracko mjesto, BM), 6,755 rows per round.
Poll = Zupanija | Oznaka Gr/Op/Dr | Grad/opcina/drzava | Rbr BM (county, kind, municipality-or-country, station number; abroad rows have
county "inozemstvo" and the country in the municipality column). Rows dropped: none (the file has no total or subtotal rows; the
published totals are in the Odluka PDFs and are compared in facts). Same 6,755 ids in both rounds, so nothing unmatched.
Options = the candidates as the file names them (the "(%)" columns are not options); round2 = the two finalists, ref round1;
round1 = all eight candidates, ref None. Blank/invalid ballots (Nevazeci listici) are not options.
Municipality = Grad/opcina/drzava (the municipality or, abroad, the country). Ballot style = "all". Type of poll = "all"
(no type column). Kind: rounds."""
import zipfile
import io
from pathlib import Path

import numpy as np
import pandas as pd

OFFICIAL_R1 = {"ZORAN MILANOVIĆ": 797938, "DRAGAN PRIMORAC": 314663, "MARIJA SELAK RASPUDIĆ": 150435, "IVANA KEKIN": 144533,
               "TOMISLAV JONJIĆ": 82787, "MIRO BULJ": 62127, "BRANKA LOZO": 39321, "NIKO TOKIĆ KARTELO": 14409}
OFFICIAL_R2 = {"ZORAN MILANOVIĆ": 1122859, "DRAGAN PRIMORAC": 380752}
KEY = ["Županija", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM"]
FIX = ["Ukupno birača", "Glasovalo birača", "Glasovalo birača (po listićima)", "Važeći listići", "Nevažeći listići"]


def _load(z, name):
    t = pd.read_csv(io.BytesIO(z.read(name)), sep=";", encoding="utf-8-sig", skiprows=1, dtype=str)
    t["id"] = t[KEY[0]] + "|" + t[KEY[1]] + "|" + t[KEY[2]] + "|" + t[KEY[3]]
    return t


def read(root, arg=None):
    arg = arg or "hr-nat-2024-12-29"
    with zipfile.ZipFile(Path(root) / arg / "Rezultati.zip") as z:
        t1, t2 = _load(z, "rezultati_1krug.csv"), _load(z, "rezultati_2krug.csv")
    assert t1.id.is_unique and t2.id.is_unique
    ids = sorted(set(t1.id) & set(t2.id))
    r1, r2 = t1.set_index("id").loc[ids], t2.set_index("id").loc[ids]
    c1 = [c for c in r1.columns[13:] if not c.startswith("(%)")]
    c2 = [c for c in r2.columns[13:] if not c.startswith("(%)")]
    V1 = r1[c1].astype(float).values
    V2 = r2[c2].astype(float).values
    muni = list(r1["Grad/općina/država"])
    facts = {"rows_round1": int(len(t1)), "rows_round2": int(len(t2)), "dropped_total_rows": 0,
             "dropped_unmatched_polls": int(len(set(t1.id) ^ set(t2.id))), "polls": len(ids),
             "valid_round1": int(r1["Važeći listići"].astype(float).sum()), "valid_round2": int(r2["Važeći listići"].astype(float).sum()),
             "electors_round1": int(r1["Ukupno birača"].astype(float).sum()), "voted_round1": int(r1["Glasovalo birača"].astype(float).sum()),
             "official_valid_round1": 1606213, "official_valid_round2": 1503611,
             "official_electors_round1": 3531622, "official_electors_round2": 3533441,
             "candidate_sums_round1": {c: int(V1[:, i].sum()) for i, c in enumerate(c1)},
             "candidate_sums_round2": {c: int(V2[:, i].sum()) for i, c in enumerate(c2)},
             "official_round1": OFFICIAL_R1, "official_round2": OFFICIAL_R2,
             "round1_sums_equal_official": all(int(V1[:, i].sum()) == OFFICIAL_R1[c] for i, c in enumerate(c1)),
             "round2_sums_equal_official": all(int(V2[:, i].sum()) == OFFICIAL_R2[c] for i, c in enumerate(c2))}
    n = len(ids)
    tn = lambda r: {"registered": r["Ukupno birača"].astype(float).values, "voters": r["Glasovalo birača"].astype(float).values}
    return {"turnout": {"round1": tn(r1), "round2": tn(r2)}, "name": arg, "tested_on": "Croatia, presidential, 29 Dec 2024 and 12 Jan 2025, by polling station", "kind": "rounds",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": c2, "V": V2, "ref": "round1"}, "round1": {"opts": c1, "V": V1, "ref": None}},
            "facts": facts}
