"""New South Wales (Australia), state general elections, Legislative Council (one statewide ballot), votes by voting centre
(NSW Electoral Commission, Virtual Tally Room "State-wide FP Spreadsheet by Venue and Candidate", .xlsx).
arg: au-nsw-2023-03-25 or au-nsw-2019-03-23.  Kind: lists.

File: "SGE <year> LC Final Votes.xlsx", sheets "Pivot" (the publisher's own totals by district and vote sub type, grand total
row), "LC" (one row per district x vote type x venue) and "Glossary". Read with openpyxl.
Poll: one (District, Vote Type, Venue/Declaration Name); id "<district>|<vote type>|<venue>". Row types as in nsw_la.py: PP
voting centre, PR early voting centre, DI declared facility and DV absent / provisional / postal (/ iVote in 2019) which the
file gives as one row per district. No total rows and no rows dropped: every row of the LC sheet is a poll.
Options: the group columns A, B, C ... (above-the-line votes for each group, as published), then "below the line" (BTL, votes
for individual candidates, which the file does not split by candidate); together they equal the Formal column at every poll
(checked: 0 polls differ; Formal + Informal = Total at every poll). A group letter whose column is 0 at every poll in the
file is taken as a group not on the ballot and is left out as an option (the file has no list of groups); every other cell is as published.
Informal is not an option. One statewide ballot: style "all"; municipality = district; type of poll = Vote Sub Type, with
a type under 150 polls written "other types" (README rule 5).
facts: sums by district and vote sub type of the Total column against the Pivot sheet in the same workbook (a pivot of the
LC sheet: it checks the reading, not independent figures).
"""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

WHAT = {"au-nsw-2023-03-25": "New South Wales, Legislative Council, 25 March 2023", "au-nsw-2019-03-23": "New South Wales, Legislative Council, 23 March 2019"}
K = ["District", "Vote Type", "Venue/Declaration Name"]


def read(root, arg="au-nsw-2023-03-25"):
    d = Path(root) / arg
    yr = arg.split("-")[2]
    wb = openpyxl.load_workbook(d / f"SGE {yr} LC Final Votes.xlsx", read_only=True, data_only=True)
    rows = list(wb["LC"].iter_rows(values_only=True))
    df = pd.DataFrame(rows[1:], columns=rows[0])
    pv = list(wb["Pivot"].iter_rows(values_only=True))
    hi = next(i for i, r in enumerate(pv) if r[0] == "Row Labels")
    head = list(pv[hi])
    pvt = {r[0]: dict(zip(head[1:], r[1:])) for r in pv[hi + 1:] if r[0] is not None}
    grand = pvt.pop("Grand Total")
    g = [c for c in df.columns[4:] if len(c) == 1]
    ids = (df.District + "|" + df["Vote Type"] + "|" + df["Venue/Declaration Name"]).tolist()
    G = df[g].to_numpy(dtype=float).copy()
    absent = [i for i, c in enumerate(g) if G[:, i].sum() == 0]
    keep = [i for i in range(len(g)) if i not in absent]
    opts = [g[i] for i in keep] + ["below the line"]
    V = np.column_stack([G[:, keep], df.BTL.to_numpy(dtype=float)])
    typ = df["Vote Sub Type"].tolist()
    tc = pd.Series(typ).value_counts()
    grp = [t if tc[t] >= 150 else "other types" for t in typ]
    # publisher's pivot: Total by district and vote sub type
    t = df.groupby(["District", "Vote Sub Type"]).Total.sum()
    dt = df.groupby("District").Total.sum()
    nd = 0; nc = 0
    for dist, row in pvt.items():
        for sub, v in row.items():
            if v is None:
                continue
            nc += 1
            mine = dt.get(dist, np.nan) if sub == "Grand Total" else t.get((dist, sub), np.nan)
            if mine != v:
                nd += 1
    gt = df.groupby("Vote Sub Type").Total.sum()
    gdiff = sum(1 for sub, v in grand.items() if sub != "Grand Total" and v is not None and gt.get(sub, np.nan) != v)
    tv = pd.to_numeric(df["Total"], errors="coerce").to_numpy(float)     # the file's own Total cell per row; no registered figure in the file
    return {"turnout": {"voters": tv}, "name": arg + "-lc", "tested_on": WHAT[arg] + ", by voting centre", "kind": "lists", "ids": ids, "muni": df.District.tolist(),
            "grp": grp, "style": ["all"] * len(ids), "contests": {"votes": {"opts": opts, "V": V, "ref": None}},
            "facts": {"rows_in_LC_sheet": int(len(df)), "rows_dropped": 0, "polls": len(ids), "all_zero_group_columns_left_out": [g[i] for i in absent],
                      "formal_votes_polls_sum": float(df.Formal.sum()), "informal_votes": float(df.Informal.sum()), "below_the_line_votes": float(df.BTL.sum()),
                      "polls_where_groups_plus_btl_differ_from_formal": int((np.nansum(V, axis=1) != df.Formal.to_numpy()).sum()),
                      "polls_where_formal_plus_informal_differs_from_total": int((df.Formal + df.Informal != df.Total).sum()),
                      "pivot_total_all_votes": float(grand["Grand Total"]), "polls_total_all_votes": float(df.Total.sum()),
                      "pivot_cells_compared": nc, "pivot_cells_differing_from_sums": nd, "pivot_grand_total_row_cells_differing": gdiff,
                      "polls_by_type": pd.Series(typ).value_counts().to_dict(),
                      "declaration_rows": "absent, provisional, postal, iVote and declared-facility votes are one row per district in the file; type 'other types' here (under 150 polls each)"}}
