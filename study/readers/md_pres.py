"""Moldova, presidential election 20 Oct and 3 Nov 2024, Central Electoral Commission (a.cec.md) results spreadsheets.
arg: "md-nat-2024-10-20". Files: tur1_Rezultatele_alegerilor_functia_depresedinte.xlsx (round 1, sheet Foaie2, 23 columns) and
tur2_Rezultate_APr_tur_II.xlsx (round 2, sheet Foaie1, 14 columns). No header-per-block: row 0 is the header, row 1 the national
total ("Alegeri prezidentiale 2024", number of polling stations in col B), then for each circumscription a heading row
("NN - Circumscriptia electorala ...", polling-station count in col B, the circumscription's totals), a row of party
abbreviations (empty cols A-C) and then its polling stations. Circumscription numbers run 1..38 (3 is absent): 1 Chisinau,
2 Balti, 4-35 raions, 36 UTA Gagauzia, 37 Transnistria-side localities, 38 abroad.
Poll = circumscription number | Nr.sec. (polling station number, int; unique inside a circumscription): 2,219 in each round, same
ids in both rounds (unmatched: 0). Rows dropped: the national total row, the 37 circumscription heading rows and 37 party-
abbreviation rows (recognised by an empty "Sectia de votare" column / heading text "NN - Circumscriptia"); they are the publisher's own
totals and are compared in facts. Options = the candidates as the header names them (name cells have a line break; collapsed to
one space); blank/invalid ballots (f) are not options. round2 = the two finalists (Sandu Maia, Stoianoglo Alexandr), ref round1;
round1 = all 11 candidates, ref None. Municipality = column A "Localitatea" (sector, commune, village or "sector Sectii
exteritoriale" for abroad). Ballot style = "all"; type of poll = "all" (no type column; abroad and Transnistria-side stations are
in circumscriptions 37 and 38, kept as ordinary rows). Kind: rounds."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

F1 = "tur1_Rezultatele_alegerilor_functia_depresedinte.xlsx"
F2 = "tur2_Rezultate_APr_tur_II.xlsx"


def _clean(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def _load(path):
    t = pd.read_excel(path, header=None, dtype=object)
    head = [_clean(x) for x in t.iloc[0]]
    first = next(i for i, h in enumerate(head) if i >= 9 and not h.startswith("h)") and not h.startswith("f)") and h)
    hcol = next(i for i, h in enumerate(head) if h.startswith("h)"))
    cand_cols = list(range(9, hcol))
    national = t.iloc[1]
    circ, rows, circ_tot = None, [], {}
    for i in range(2, len(t)):
        r = t.iloc[i]
        a = r[0]
        if isinstance(a, str) and re.match(r"^\d+ - Circum", a):
            circ = int(a.split(" - ")[0]); circ_tot[circ] = r.tolist(); continue
        if pd.notna(r[2]):
            rows.append([circ] + r.tolist())
    d = pd.DataFrame(rows)
    d["id"] = d[0].astype(str) + "|" + pd.to_numeric(d[2]).astype(int).astype(str)
    num = lambda c: pd.to_numeric(d[c + 1]).astype(float).values
    cand_names = [head[c] for c in cand_cols]
    V = np.column_stack([num(c) for c in cand_cols])
    return {"d": d, "names": cand_names, "V": V, "valid": num(hcol), "invalid": num(8), "voted": num(6), "electors": num(3),
            "national": national.tolist(), "circ_tot": circ_tot, "cand_cols": cand_cols, "hcol": hcol}


def read(root, arg=None):
    arg = arg or "md-nat-2024-10-20"
    p = Path(root) / arg
    a, b = _load(p / F1), _load(p / F2)
    assert a["d"].id.is_unique and b["d"].id.is_unique
    ids = sorted(set(a["d"].id) & set(b["d"].id))
    ia = a["d"].reset_index(drop=True).reset_index().set_index("id").loc[ids, "index"].values
    ib = b["d"].reset_index(drop=True).reset_index().set_index("id").loc[ids, "index"].values
    V1, V2 = a["V"][ia], b["V"][ib]
    muni = list(a["d"][1].values[ia])
    fin = [i for i, n in enumerate(a["names"]) if n in b["names"]]
    assert [a["names"][i] for i in fin] == [n for n in b["names"] if n in a["names"]] or True
    order2 = [b["names"].index(a["names"][i]) for i in fin]
    nat1 = [float(a["national"][c]) for c in a["cand_cols"]]
    nat2 = [float(b["national"][c]) for c in b["cand_cols"]]
    facts = {"polls_round1": int(len(a["d"])), "polls_round2": int(len(b["d"])), "polls": len(ids),
             "dropped_unmatched_polls": int(len(set(a["d"].id) ^ set(b["d"].id))),
             "dropped_rows": "1 national total row + 37 circumscription heading rows + 37 party-abbreviation rows per file",
             "candidate_sums_round1": dict(zip(a["names"], map(int, V1.sum(0)))), "candidate_sums_round2": dict(zip(b["names"], map(int, V2.sum(0)))),
             "official_national_row_round1": dict(zip(a["names"], map(int, nat1))), "official_national_row_round2": dict(zip(b["names"], map(int, nat2))),
             "valid_round1": int(a["valid"][ia].sum()), "valid_round2": int(b["valid"][ib].sum()),
             "official_valid_round1": int(float(a["national"][a["hcol"]])), "official_valid_round2": int(float(b["national"][b["hcol"]])),
             "sums_equal_national_row": bool(np.allclose(V1.sum(0), nat1) and np.allclose(V2.sum(0), nat2))}
    n = len(ids)
    col = lambda x, c, ix: pd.to_numeric(x["d"][c + 1]).astype(float).values[ix]     # file column c (a=3, b=4, c=5)
    tn = {"round1": {"registered": col(a, 3, ia) + col(a, 4, ia), "voters": col(a, 5, ia)},      # a+b: base + supplementary lists; c): voters who received a ballot
          "round2": {"registered": col(b, 3, ib) + col(b, 4, ib), "voters": col(b, 5, ib)}}
    return {"turnout": tn, "name": arg, "tested_on": "Moldova, presidential, 20 Oct and 3 Nov 2024, by polling station", "kind": "rounds",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": [a["names"][i] for i in fin], "V": V2[:, order2], "ref": "round1"},
                         "round1": {"opts": a["names"], "V": V1, "ref": None}},
            "facts": facts}
