"""Moldova, consultative republican referendum 24 Feb 2019 (two questions: Q1 reduce Parliament to 61 seats, Q2 recall of deputies), Central
Electoral Commission (a.cec.md) results workbooks. arg: "md-nat-2019-02-24-ref". Files: Rezultate_Referendum_Intrebarea_1.xlsx and
Rezultate_Referendum_Intrebarea_2.xlsx (links on https://a.cec.md/rezultate-referendum-excel-4299.html). Each workbook has a sheet "TOTAL"
(one row per uninominal circumscription 1..51 and a final "Total" row; 13 columns: number, name, a)..j), PRO, CONTRA) and one sheet per
circumscription named "1".."51": rows 0-3 title and headers (the title names the circumscription), then one row per polling station
(col A station number, then a)..j), g1 PRO, g2 CONTRA) and a final "Total" row. Circumscriptions 47-51 are the left-bank, "east of RM",
"west of RM" (abroad) and "USA, Canada" units.
Poll = circumscription (sheet) number | Nr. sectiei: 2,141 polls, the same in both workbooks (checked), ids unique. Rows dropped: per
sheet the "Total" row (51 rows per question) and the 4 title/header rows; the TOTAL sheet is not read as polls (it is the publisher's own
totals and is compared in facts). Options = PRO and CONTRA (g1, g2) in the file's order; invalid ballots (f) are not options. Check: at
every poll PRO + CONTRA = h (valid ballots). Q1 is Intrebarea 1, Q2 is Intrebarea 2 (the file's order). Municipality = the circumscription
as the TOTAL sheet names it (the files have no area between the station and the circumscription). Ballot style "all"; type of poll "all"
(no type column). Kind: questions (two, at the same polls). facts: each circumscription's "Total" row equals the sum of its polls, and the
TOTAL sheet's row for the circumscription and its final national row equal them as well (see facts)."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = ["Rezultate_Referendum_Intrebarea_1.xlsx", "Rezultate_Referendum_Intrebarea_2.xlsx"]


def _q(path):
    x = pd.ExcelFile(path)
    tot = pd.read_excel(x, "TOTAL", header=None, dtype=object)
    circ_names = {int(r[0]): str(r[1]).strip() for _, r in tot.iloc[4:-1].iterrows()}
    nat = [float(v) for v in tot.iloc[-1, 2:13]]
    ids, vals, muni = [], [], []
    sheet_total_ok = True
    tot_row_ok = True
    for c in range(1, 52):
        t = pd.read_excel(x, str(c), header=None, dtype=object)
        assert str(t.iloc[-1, 0]) == "Total"
        st = t.iloc[4:-1]
        v = st.iloc[:, 1:12].astype(float).values
        sheet_total_ok &= bool(np.allclose(v.sum(axis=0), t.iloc[-1, 1:12].astype(float).values))
        trow = tot[tot[0] == c].iloc[0, 2:13].astype(float).values
        tot_row_ok &= bool(np.allclose(v.sum(axis=0), trow))
        for k, row in zip(st.iloc[:, 0], v):
            ids.append(f"{c}|{int(k)}"); vals.append(row); muni.append(circ_names[c])
    return ids, np.array(vals), muni, nat, sheet_total_ok, tot_row_ok


def read(root, arg=None):
    arg = arg or "md-nat-2019-02-24-ref"
    res = [_q(Path(root) / arg / f) for f in FILES]
    ids = res[0][0]
    assert ids == res[1][0] and len(set(ids)) == len(ids), "station lists differ or repeat"
    contests, facts = {}, {"polls": len(ids), "dropped_rows": "per sheet: 4 title/header rows and the Total row (51 sheets); the TOTAL sheet is not read as polls",
                           "dropped_total_rows": 51}
    tno = {}
    for q, (_, M, _, nat, sheet_ok, tot_ok) in enumerate(res, 1):
        V = M[:, 9:11]                       # g1 PRO, g2 CONTRA (the 11 value columns are a,b,c,d,e,f,h,i,j,g1,g2)
        valid = M[:, 6]
        assert (V.sum(axis=1) == valid).all(), (q, "PRO + CONTRA differ from h")
        tno[f"Q{q}"] = {"registered": M[:, 0] + M[:, 1], "voters": M[:, 2]}   # a)+b) main plus supplementary list electors, c) voters who received ballots (d) = valid + invalid in every row, so not used)
        contests[f"Q{q}"] = {"opts": ["PRO", "CONTRA"], "V": V, "ref": None}
        facts[f"Q{q}"] = {"sum_PRO": int(V[:, 0].sum()), "sum_CONTRA": int(V[:, 1].sum()), "official_national_row_PRO_CONTRA": [int(nat[9]), int(nat[10])],
                          "valid": int(valid.sum()), "official_valid": int(nat[6]), "electors_basic_lists": int(M[:, 0].sum()), "official_electors_basic_lists": int(nat[0]),
                          "sums_equal_national_row": bool(np.allclose(M.sum(axis=0), nat)),
                          "every_sheet_total_row_equals_sum_of_its_polls": sheet_ok, "every_TOTAL_sheet_row_equals_sum_of_its_polls": tot_ok,
                          "difference_polls_minus_national_row_by_column": {i: int(d) for i, d in enumerate(M.sum(axis=0) - np.array(nat)) if d}}
    n = len(ids)
    return {"turnout": tno, "name": arg, "tested_on": "Moldova, consultative referendum, 24 Feb 2019 (two questions), by polling station", "kind": "questions",
            "ids": ids, "muni": res[0][2], "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts}
