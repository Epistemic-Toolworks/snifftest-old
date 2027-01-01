"""Moldova, republican constitutional referendum 20 Oct 2024 (European integration of Moldova), Central Electoral Commission
(a.cec.md) results spreadsheet. arg: "md-nat-2024-10-20-ref". File: Rezultatele_referendumul_republican_constitutional_2024.xlsx
(sheet Foaie1, 14 columns; the link text on https://a.cec.md/rezultatele-referendumului-republican-constitutional-17041.html).
Same layout as the run-off file read by md_pres.py: row 0 the header, row 1 the national total ("Referendum republican
constituțional 2024", number of polling stations in col B), then for each circumscription a heading row ("NN - Circumscripţia
electorală ...", station count in col B, the circumscription's totals), a row with "DA" / "NU" in cols I-J and the rest empty, then its
polling stations. Circumscriptions 1..38 (3 absent): 1 Chisinau, 2 Balti, 4-35 raions, 36 UTA Gagauzia, 37 left-bank (Transnistria-side)
localities, 38 abroad.
Poll = circumscription number | Nr.sec. (polling station number; unique inside a circumscription): 2,219 polls. Rows dropped: the
national total row, the 37 circumscription heading rows and 37 DA/NU label rows (recognised by an empty Nr.sec. cell / heading text
"NN - Circum"; 74+1 = 75 rows); they are the publisher's own totals and are compared in facts. Options = DA (yes) and NU (no) in the
file's order; the count of invalid ballots (f) and the other columns are not options. Check: at every poll DA + NU = column h (valid
votes). One question: contest Q1, ref set by sweep. Municipality = column A "Localitatea" (sector, commune, village, or "sector
Secții exteritoriale" for abroad). Ballot style = "all"; type of poll = "all" (no type column; abroad and Transnistria-side stations are
circumscriptions 38 and 37, kept as ordinary rows). Kind: questions."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

F = "Rezultatele_referendumul_republican_constitutional_2024.xlsx"


def read(root, arg=None):
    arg = arg or "md-nat-2024-10-20-ref"
    t = pd.read_excel(Path(root) / arg / F, header=None, dtype=object)
    national = t.iloc[1]
    circ, rows, circ_tot = None, [], {}
    for i in range(2, len(t)):
        r = t.iloc[i]
        a = r[0]
        if isinstance(a, str) and re.match(r"^\d+ - Circum", a):
            circ = int(a.split(" - ")[0]); circ_tot[circ] = r.tolist(); continue
        if pd.notna(r[1]):
            rows.append([circ] + r.tolist())
    d = pd.DataFrame(rows)
    d["id"] = d[0].astype(str) + "|" + pd.to_numeric(d[2]).astype(int).astype(str)
    assert d.id.is_unique
    num = lambda c: pd.to_numeric(d[c + 1]).astype(float).values
    V = np.column_stack([num(9), num(10)])
    valid = num(11)
    assert (V.sum(axis=1) == valid).all()
    nat = [float(national[9]), float(national[10])]
    circ_ok = all(abs(float(circ_tot[c][9]) - V[(d[0] == c).values, 0].sum()) < 0.5 and abs(float(circ_tot[c][10]) - V[(d[0] == c).values, 1].sum()) < 0.5
                  for c in circ_tot)
    facts = {"polls": int(len(d)), "dropped_rows": "1 national total row + 37 circumscription heading rows + 37 DA/NU label rows",
             "dropped_total_rows": 75, "sum_DA": int(V[:, 0].sum()), "sum_NU": int(V[:, 1].sum()),
             "official_national_row_DA_NU": [int(nat[0]), int(nat[1])], "valid": int(valid.sum()),
             "official_valid": int(float(national[11])), "electors_main_lists": int(num(3).sum()),
             "official_electors_main_lists": int(float(national[3])), "voted": int(num(6).sum()), "official_voted": int(float(national[6])),
             "invalid": int(pd.to_numeric(d[9]).astype(float).sum()), "official_invalid": int(float(national[8])),
             "sums_equal_national_row": bool(np.allclose(V.sum(0), nat) and int(valid.sum()) == int(float(national[11]))),
             "every_circumscription_total_equals_sum_of_its_polls": bool(circ_ok)}
    n = len(d)
    tn = {"registered": num(3) + num(4), "voters": num(5)}   # a)+b) main + supplementary-list electors, c) electors who received ballots (d = valid + invalid in every row)
    return {"turnout": tn, "name": arg, "tested_on": "Moldova, republican constitutional referendum, 20 Oct 2024, by polling station", "kind": "questions",
            "ids": list(d.id), "muni": list(d[1].values), "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"Q1": {"opts": ["DA", "NU"], "V": V, "ref": None}}, "facts": facts}
