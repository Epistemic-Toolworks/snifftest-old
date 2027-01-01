"""Tasmania (Australia), House of Assembly state general elections (Hare-Clark, seven seats in each of five divisions),
first preferences by polling place (Tasmanian Electoral Commission, "First preferences by polling places" .xlsx).
arg: au-tas-2025-07-19 or au-tas-2024-03-23.  Kind: lists (several seats per division, each party stands several candidates,
and the options are the parties' totals, the same parties nearly everywhere; style = division). Corrected by the checker
from "races": README rule 6 keeps "races" for one seat per district, and there candidates sharing a label in a district
would all go to "other candidates". The numbers in the table did not change.

File: <year>-state-election-first-preferences-by-polling-places.xlsx, one sheet per division (Bass, Braddon, Clark, Franklin,
Lyons). Row 1 title, row 2 header (Candidates, then one column per polling place, then Total Ordinary Votes, the pre-poll
centres, postal / telephone, mobile, out of division, provisional, Total). Candidate rows are followed by a subtotal row for
their party or group (equal to the sum of the candidate rows since the previous subtotal), then at the bottom "Total Formal
Ballot Papers", "Informal Ballot Papers", "Total Ballot Papers".
Poll: one column of one division sheet that is not a total; id "<division>|<column header>". The columns "Total Ordinary Votes"
and "Total" are totals and are dropped (as are the bottom total rows), counted in facts. Municipality = style = division.
Type of poll: for "lists" a type must lie inside one ballot style (README rule 5), so the type is the division, and a type
under 150 polls is written "other types" (every division has under 150 polls, so every poll is "other types"). The way of
voting read from the column's place is kept in facts only (polls_by_way_of_voting): before "Total Ordinary Votes" = "ordinary";
after it: header containing "Pre-Poll" = "pre-poll", "Postal" = "postal", "Mobile" = "mobile", "Out of Division" = "out of
division", "Provisional" = "provisional". A place used by
voters of another division (e.g. "Kingston (Franklin)" on the Clark sheet) is a column of the sheet it appears on.
Options: one column per party, taken from the party subtotal rows (a subtotal is recognised as equal, in every column, to the
sum of the candidate rows before it); the file's "Group A", "Group B" ... (independent groups) and "ungrouped" subtotals, which
are not parties, are summed in "other candidates" (last column). NaN where the party stood no candidate in the division. No cell
in the files is blank (blank_cells in facts is 0).
facts: sums against the file's own totals: the Total column against the row sums of the poll columns, the Total Formal Ballot
Papers row against the sum of the party subtotals at every poll, and Total Ballot Papers against formal plus informal.
"""
from pathlib import Path

import numpy as np
import openpyxl

WHAT = {"au-tas-2025-07-19": "Tasmania, House of Assembly, 19 July 2025", "au-tas-2024-03-23": "Tasmania, House of Assembly, 23 March 2024"}


def _kind(h, before_total):
    if before_total:
        return "ordinary"
    for k, v in (("Pre-Poll", "pre-poll"), ("Postal", "postal"), ("Mobile", "mobile"), ("Out of Division", "out of division"), ("Provisional", "provisional")):
        if k in h:
            return v
    return "other"


def read(root, arg="au-tas-2025-07-19"):
    d = Path(root) / arg
    yr = arg.split("-")[2]
    wb = openpyxl.load_workbook(d / f"{yr}-state-election-first-preferences-by-polling-places.xlsx", read_only=True, data_only=True)
    ids, muni, grp = [], [], []
    tv = []
    per_div = {}
    labels_all = []
    blanks = 0; rowsum_bad = 0; total_cols = 0; formal_bad = 0; ballot_bad = 0; cand_rows = 0; party_rows = 0
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        div = ws.title
        head = rows[1]
        io = head.index("Total Ordinary Votes"); it = head.index("Total")
        pcols = [j for j in range(1, len(head)) if j not in (io, it)]
        blocks = []; pending = []; extra = {}
        for r in rows[2:]:
            lab = r[0]
            if lab is None:
                continue
            if lab in ("Total Formal Ballot Papers", "Informal Ballot Papers", "Total Ballot Papers"):
                extra[lab] = r
                continue
            v = np.array([np.nan if x is None else float(x) for x in r[1:]])
            blanks += int(np.isnan(v).sum())
            vv = np.nan_to_num(v)
            if pending and np.array_equal(vv, np.sum([np.nan_to_num(p) for p in pending], axis=0)):
                blocks.append((lab, vv)); party_rows += 1; pending = []
            else:
                pending.append(v); cand_rows += 1
        assert not pending, (div, "candidate rows not closed by a subtotal", len(pending))
        # file's own totals
        tf = np.nan_to_num(np.array([np.nan if x is None else float(x) for x in extra["Total Formal Ballot Papers"][1:]]))
        ti = np.nan_to_num(np.array([np.nan if x is None else float(x) for x in extra["Informal Ballot Papers"][1:]]))
        tt = np.nan_to_num(np.array([np.nan if x is None else float(x) for x in extra["Total Ballot Papers"][1:]]))
        B = np.array([b[1] for b in blocks])  # parties x columns(len(head)-1)
        formal_bad += int((B.sum(axis=0) != tf).sum()); ballot_bad += int((tf + ti != tt).sum())
        for k, (lab, v) in enumerate(blocks):
            rowsum_bad += int(v[[j - 1 for j in pcols]].sum() != v[it - 1])
        total_cols += 2
        for j in pcols:
            ids.append(f"{div}|{head[j]}"); muni.append(div); grp.append(_kind(head[j], j < io)); tv.append(tt[j - 1])   # the sheet's own "Total Ballot Papers" cell
        per_div[div] = {"blocks": blocks, "pcols": pcols}
        labels_all += [("other candidates" if (b[0].startswith("Group ") or b[0] == "ungrouped") else b[0]) for b in blocks]
    labs = [x for x in dict.fromkeys(labels_all) if x != "other candidates"] + (["other candidates"] if "other candidates" in labels_all else [])
    V = np.full((len(ids), len(labs)), np.nan)
    n = 0
    for div, info in per_div.items():
        cols = info["pcols"]
        for lab, v in info["blocks"]:
            L = "other candidates" if (lab.startswith("Group ") or lab == "ungrouped") else lab
            c = labs.index(L)
            x = v[[j - 1 for j in cols]]
            for k, j in enumerate(cols):
                V[n + k, c] = x[k] if np.isnan(V[n + k, c]) else V[n + k, c] + x[k]
        n += len(cols)
    way = grp      # the way of voting, read from the column's place in the sheet: kept in facts
    grp = [m if muni.count(m) >= 150 else "other types" for m in muni]      # lists: the type is the style; under 150 polls -> "other types"
    return {"turnout": {"voters": np.array(tv, dtype=float)}, "name": arg, "tested_on": WHAT[arg] + ", by polling place", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"first_preferences": {"opts": labs, "V": V, "ref": None}},
            "facts": {"polls": len(ids), "divisions": len(per_div), "total_columns_dropped": total_cols, "candidate_rows": cand_rows, "party_or_group_subtotal_rows": party_rows,
                      "blank_cells": blanks, "formal_votes_polls_sum": float(np.nansum(V)),
                      "party_rows_where_poll_columns_differ_from_Total_column": rowsum_bad,
                      "polls_where_party_subtotals_differ_from_Total_Formal_row_or_formal_plus_informal_from_total_ballots": formal_bad + ballot_bad,
                      "polls_by_way_of_voting": {t: way.count(t) for t in dict.fromkeys(way)},
                      "polls_by_division": {m: muni.count(m) for m in dict.fromkeys(muni)}}}
