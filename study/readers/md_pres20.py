"""Moldova, presidential election 1 Nov 2020 and run-off 15 Nov 2020, Central Electoral Commission (a.cec.md) results spreadsheets.
arg: "md-nat-2020-11-01". Files: Alegeri_Prezidentiale_2020_Tur_I.xlsx (round 1, sheet T1, 20 columns) and
Alegeri_Prezidentiale_2020_Tur_II.xlsx (round 2, sheet T2, 14 columns), download links on https://a.cec.md/rezultate-alegeri-turul-1-8249.html
and https://a.cec.md/rezultate-alegeri-turul-ii-8248.html. Layout (different from md_pres.py's 2024 files): rows 0-1 empty, row 2 the
column headers, row 3 empty, row 4 the national total ("Alegeri Prezidentiale 2020 (Turul n)", number of polling stations 2,143 in col B),
then blank rows; per circumscription a heading row ("NN - Circumscriptia electorala ...", station count in col B, empty station name,
the circumscription's totals) followed by its stations (col A locality/sector, col B station number, col C station name/place).
Circumscriptions 1..38 (3 absent): 1 Chisinau, 2 Balti, 4-35 raions, 36 Gagauzia, 37 left-bank localities, 38 abroad.
Poll = circumscription number | Nr. sectiei (unique inside a circumscription): 2,143 in each round, the same ids in both rounds
(unmatched: 0). Rows dropped: the national total row, the 37 circumscription heading rows (empty station name; the publisher's own
totals, compared in facts) and 74 empty rows. Options = the candidates as the header names them (name and party in one cell,
whitespace collapsed); invalid ballots (f) are not options. round2 = the two finalists (Sandu Maia, Dodon Igor), ref round1; round1 = all
8 candidates, ref None. Check: at every poll the candidates sum to the total valid votes. Municipality = column A (sector, commune,
village or "sector Sectii exteritoriale" for abroad). Ballot style = "all"; type of poll = "all" (no type column). Kind: rounds."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

F1, F2 = "Alegeri_Prezidentiale_2020_Tur_I.xlsx", "Alegeri_Prezidentiale_2020_Tur_II.xlsx"


def _clean(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def _load(path):
    t = pd.read_excel(path, header=None, dtype=object)
    head = [_clean(x) for x in t.iloc[2]]
    vcol = next(i for i, h in enumerate(head) if h.startswith("Numărul total de voturi valabil"))
    cand = list(range(9, vcol))
    national = t.iloc[4]
    circ, rows, circ_tot = None, [], {}
    for i in range(5, len(t)):
        r = t.iloc[i]
        a = r[0]
        if isinstance(a, str) and re.match(r"^\d+ - Circum", a):
            circ = int(a.split(" - ")[0]); circ_tot[circ] = r.tolist(); continue
        if pd.notna(r[2]):
            rows.append([circ] + r.tolist())
    d = pd.DataFrame(rows)
    d["id"] = d[0].astype(str) + "|" + pd.to_numeric(d[2]).astype(int).astype(str)
    num = lambda c: pd.to_numeric(d[c + 1]).astype(float).values
    V = np.column_stack([num(c) for c in cand])
    assert (V.sum(axis=1) == num(vcol)).all()
    return {"d": d, "names": [head[c] for c in cand], "V": V, "valid": num(vcol), "national": national.tolist(), "circ_tot": circ_tot, "electors": num(3), "voted": num(6),
            "cand_cols": cand, "vcol": vcol, "circ": d[0].values, "rows": len(t)}


def read(root, arg=None):
    arg = arg or "md-nat-2020-11-01"
    p = Path(root) / arg
    a, b = _load(p / F1), _load(p / F2)
    assert a["d"].id.is_unique and b["d"].id.is_unique
    ids = sorted(set(a["d"].id) & set(b["d"].id))
    ia = a["d"].reset_index(drop=True).reset_index().set_index("id").loc[ids, "index"].values
    ib = b["d"].reset_index(drop=True).reset_index().set_index("id").loc[ids, "index"].values
    V1, V2 = a["V"][ia], b["V"][ib]
    muni = [_clean(x) for x in a["d"][1].values[ia]]
    assert all(n in a["names"] for n in b["names"])    # the two finalists carry the same names in both rounds; round 2 keeps its own order
    nat1 = [float(a["national"][c]) for c in a["cand_cols"]]
    nat2 = [float(b["national"][c]) for c in b["cand_cols"]]

    def circ_ok(x, V):
        return all(np.allclose([float(x["circ_tot"][c][k]) for k in x["cand_cols"]], V[x["circ"] == c].sum(axis=0)) for c in x["circ_tot"])
    facts = {"polls_round1": int(len(a["d"])), "polls_round2": int(len(b["d"])), "polls": len(ids),
             "dropped_unmatched_polls": int(len(set(a["d"].id) ^ set(b["d"].id))),
             "dropped_rows": "1 national total row + 37 circumscription heading rows + 74 empty rows per file",
             "candidate_sums_round1": dict(zip(a["names"], map(int, V1.sum(0)))), "candidate_sums_round2": dict(zip(b["names"], map(int, V2.sum(0)))),
             "official_national_row_round1": dict(zip(a["names"], map(int, nat1))), "official_national_row_round2": dict(zip(b["names"], map(int, nat2))),
             "valid_round1": int(a["valid"][ia].sum()), "valid_round2": int(b["valid"][ib].sum()),
             "official_valid_round1": int(float(a["national"][a["vcol"]])), "official_valid_round2": int(float(b["national"][b["vcol"]])),
             "sums_equal_national_row": bool(np.allclose(V1.sum(0), nat1) and np.allclose(V2.sum(0), nat2)),
             "every_circumscription_total_equals_sum_of_its_polls": bool(circ_ok(a, a["V"]) and circ_ok(b, b["V"]))}
    n = len(ids)
    col = lambda x, c, i: pd.to_numeric(x["d"][c + 1]).astype(float).values[i]   # a file column by position (header row 2)
    # registered = base list (col 3) + supplementary lists (col 4); voters = col 5, "voters who received ballots" (the file's "participated" col 6 equals valid + invalid at every row)
    tn = {"round1": {"registered": col(a, 3, ia) + col(a, 4, ia), "voters": col(a, 5, ia)},
          "round2": {"registered": col(b, 3, ib) + col(b, 4, ib), "voters": col(b, 5, ib)}}
    return {"turnout": tn, "name": arg, "tested_on": "Moldova, presidential, 1 Nov and 15 Nov 2020, by polling station", "kind": "rounds",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": b["names"], "V": V2, "ref": "round1"},
                         "round1": {"opts": a["names"], "V": V1, "ref": None}},
            "facts": facts}
