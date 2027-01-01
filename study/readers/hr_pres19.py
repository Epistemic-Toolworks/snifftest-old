"""Croatia, presidential election 22 Dec 2019 and run-off 5 Jan 2020, State Electoral Commission (izbori.hr) open data.
arg: "hr-nat-2019-12-22". File: rezultati.zip with rezultati_bm(1).csv (round 1) and rezultati_bm(2).csv (round 2); the .xlsx copies
are ignored. Delimiter ';', cp1250, one header row (no title line, unlike the 2024 file read by hr_pres.py), one row per polling
station (biracko mjesto, BM), 6,533 rows per round. Round 1 has a "(%)" column after every candidate (not options; they carry
text such as "0,28%"); round 2 has only the two finalists.
Poll = Zupanija | Oznaka Gr/Op/Dr | Grad/opcina/drzava | Rbr BM | Naziv BM (county, kind, municipality-or-country, station number,
station name; abroad rows have an empty county and the country in the municipality column). 6,532 ids are the same in both rounds; the 6,533rd station (a prison, Rbr BM 901, "LS 16, SPLIT") is filed under SPLIT in
round 1 and under SOLIN in round 2 and is joined on county, kind, Rbr BM, name and location, keeping its round-1 id (nothing is
unmatched, facts counts the join). Rows dropped: none (the files have no total or subtotal rows; the published totals are in the DIP reports
Izvjesce_o_rezultatima_I.kruga.pdf and Izvjesce_o_rezultatima_II.kruga.pdf, kept in the folder, and are compared in facts).
Options = the candidates as the file names them; round2 = the two finalists (Milanovic, Grabar-Kitarovic), ref round1; round1 = all
eleven candidates, ref None. Blank/invalid ballots (Nevazeci listici) are not options. Check: at every row the candidate columns
sum to Vazeci listici. Totals: round 1 equals the DIP report exactly (valid ballots,
electors and all eleven candidates). Round 2: valid ballots and electors equal the report, but the two finalists differ by 219 votes in
opposite directions (file: Milanovic 1,034,170, Grabar-Kitarovic 929,707; report dated 6 Jan 2020 08:41: 1,034,389 and 929,488); no
station's row has a cell that does not add to its valid ballots, so the difference is between the file and the report, not inside
a row; nothing is adjusted (facts gives the difference). Municipality = Grad/opcina/drzava. Ballot style = "all". Type of poll = "all" (no type column).
Kind: rounds."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OFFICIAL_R1 = {"ZORAN MILANOVIĆ": 562783, "KOLINDA GRABAR-KITAROVIĆ": 507628, "MIROSLAV ŠKORO": 465704, "MISLAV KOLAKUŠIĆ": 111916,
               "DARIO JURIČAN": 87883, "DALIJA OREŠKOVIĆ": 55163, "IVAN PERNAR": 44057, "KATARINA PEOVIĆ": 21387, "DEJAN KOVAČ": 18107,
               "ANTO ĐAPIĆ": 4001, "NEDJELJKO BABIĆ": 3014}
OFFICIAL_R2 = {"ZORAN MILANOVIĆ": 1034389, "KOLINDA GRABAR-KITAROVIĆ": 929488}
KEY = ["Županija", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM", "Naziv BM"]


def _load(z, name):
    t = pd.read_csv(io.BytesIO(z.read(name)), sep=";", encoding="cp1250", dtype=str)
    t["id"] = t[KEY[0]].fillna("") + "|" + t[KEY[1]] + "|" + t[KEY[2]] + "|" + t[KEY[3]] + "|" + t[KEY[4]]
    return t


def read(root, arg=None):
    arg = arg or "hr-nat-2019-12-22"
    with zipfile.ZipFile(Path(root) / arg / "rezultati.zip") as z:
        t1, t2 = _load(z, "rezultati_bm(1).csv"), _load(z, "rezultati_bm(2).csv")
    assert t1.id.is_unique and t2.id.is_unique
    # join on the publisher's own ids; one station (a prison, Rbr BM 901, "LS 16, SPLIT") is filed under SPLIT in round 1 and under
    # SOLIN in round 2: it is joined on county | kind | Rbr BM | Naziv BM | Lokacija BM and keeps its round-1 id
    t1["alt"] = t1[KEY[0]].fillna("") + "|" + t1[KEY[1]] + "|" + t1[KEY[3]] + "|" + t1[KEY[4]] + "|" + t1["Lokacija BM"].fillna("")
    t2["alt"] = t2[KEY[0]].fillna("") + "|" + t2[KEY[1]] + "|" + t2[KEY[3]] + "|" + t2[KEY[4]] + "|" + t2["Lokacija BM"].fillna("")
    only1, only2 = t1[~t1.id.isin(t2.id)], t2[~t2.id.isin(t1.id)]
    remap = {}
    for _, r in only2.iterrows():
        m1 = only1[only1.alt == r.alt]
        if len(m1) == 1 and (only2.alt == r.alt).sum() == 1:
            remap[r.id] = m1.id.iloc[0]
    t2["id"] = t2.id.replace(remap)
    assert t2.id.is_unique
    ids = sorted(set(t1.id) & set(t2.id))
    r1, r2 = t1.set_index("id").loc[ids], t2.set_index("id").loc[ids]
    c1 = [c for c in r1.columns[13:] if not c.startswith("(%)") and c not in ("id", "alt")]
    c2 = [c for c in r2.columns[13:] if not c.startswith("(%)") and c not in ("id", "alt")]
    V1 = r1[c1].astype(float).values
    V2 = r2[c2].astype(float).values
    assert (V1.sum(axis=1) == r1["Važeći listići"].astype(float).values).all()
    assert (V2.sum(axis=1) == r2["Važeći listići"].astype(float).values).all()
    muni = list(r1["Grad/općina/država"])
    facts = {"rows_round1": int(len(t1)), "rows_round2": int(len(t2)), "dropped_total_rows": 0,
             "dropped_unmatched_polls": int(len(set(t1.id) ^ set(t2.id))), "stations_joined_across_a_municipality_change": len(remap), "polls": len(ids),
             "valid_round1": int(r1["Važeći listići"].astype(float).sum()), "valid_round2": int(r2["Važeći listići"].astype(float).sum()),
             "electors_round1": int(r1["Ukupno birača"].astype(float).sum()), "electors_round2": int(r2["Ukupno birača"].astype(float).sum()),
             "official_valid_round1": 1881643, "official_valid_round2": 1963877,
             "official_electors_round1": 3719741, "official_electors_round2": 3734115,
             "candidate_sums_round1": {c: int(V1[:, i].sum()) for i, c in enumerate(c1)},
             "candidate_sums_round2": {c: int(V2[:, i].sum()) for i, c in enumerate(c2)},
             "round2_difference_file_minus_report": {c: int(V2[:, i].sum()) - OFFICIAL_R2[c] for i, c in enumerate(c2)},
             "official_round1": OFFICIAL_R1, "official_round2": OFFICIAL_R2,
             "round1_sums_equal_official": bool(all(int(V1[:, i].sum()) == OFFICIAL_R1[c] for i, c in enumerate(c1)) and set(c1) == set(OFFICIAL_R1)),
             "round2_sums_equal_official": bool(all(int(V2[:, i].sum()) == OFFICIAL_R2[c] for i, c in enumerate(c2)) and set(c2) == set(OFFICIAL_R2))}
    n = len(ids)
    tn = lambda r: {"registered": r["Ukupno birača"].astype(float).values, "voters": r["Glasovalo birača"].astype(float).values}
    return {"turnout": {"round1": tn(r1), "round2": tn(r2)}, "name": arg, "tested_on": "Croatia, presidential, 22 Dec 2019 and 5 Jan 2020, by polling station", "kind": "rounds",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": c2, "V": V2, "ref": "round1"}, "round1": {"opts": c1, "V": V1, "ref": None}},
            "facts": facts}
