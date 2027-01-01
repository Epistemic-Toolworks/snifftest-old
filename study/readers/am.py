"""Armenia, early National Assembly election 20 Jun 2021, Central Electoral Commission (elections.am) results workbook.
arg: "am-nat-2021-06-20". File: am_2021_parliamentary_results_by_precinct.xlsx (one sheet; the publisher's download
"/File/ElectionResult?electionId=27697"). Layout: row 1 title, row 2 "RA Central Electoral Commission", row 3 headers (Armenian),
then one row per precinct, then one last label row "Total of precincts" (Tegamaseri ynhanur) that has no numbers.
Columns: A TEC number (territorial electoral commission, 01..39), B precinct "TEC/n" (text), C..O the electoral-roll, coupon and
stamp counts (C electors on main roll, F total electors, G participants, O invalid ballots), P..AO one column per party or alliance
(26; names as published, Armenian script).
Poll = TEC | precinct ("01|1/1"); 2,008 rows, ids unique. Rows dropped: the 2 trailing rows (one blank, one label with no numbers).
Options = the 26 party/alliance columns in file order; invalid ballots (O) are not options. Municipality = the TEC (the only
area the file gives above the precinct). Ballot style = "all" (one national proportional ballot); type of poll = "all" (no type column).
Kind: lists, ref None. facts carries column sums; the file has no total row, so no comparison with the publisher's totals is
possible from the file itself (see VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "am-nat-2021-06-20"
    t = pd.read_excel(Path(root) / arg / "am_2021_parliamentary_results_by_precinct.xlsx", header=None, dtype=object)
    head = [str(x).strip() for x in t.iloc[2]]
    body = t.iloc[3:]
    is_poll = body[1].astype(str).str.match(r"^\d+/\d+$")
    dropped = int((~is_poll).sum())
    p = body[is_poll]
    ids = (p[0].astype(str) + "|" + p[1].astype(str)).tolist()
    assert len(set(ids)) == len(ids)
    # the party columns run from P to the end, except the commission's own last column, "Անճշտությունների գումարային չափը" (the total size
    # of inaccuracies, fixed 21 Dec 2026: it had been read as a 26th party)
    cols = [j for j in range(15, len(head)) if not head[j].startswith("Անճշտ")]
    opts = [head[j] for j in cols]
    V = p.iloc[:, cols].astype(float).values
    n = len(ids)
    facts = {"rows_in_sheet": int(len(t)), "header_rows": 3, "dropped_non_poll_rows": dropped, "polls": n,
             "party_columns": len(opts), "valid_votes_sum_of_parties": int(V.sum()),
             "electors_total_col_F": int(p[5].astype(float).sum()), "participants_col_G": int(p[6].astype(float).sum()),
             "invalid_col_O": int(p[14].astype(float).sum()),
             "polls_where_participants_minus_invalid_differs_from_party_sum": int(((p[6].astype(float) - p[14].astype(float)) != V.sum(1)).sum()),
             "party_sums": dict(zip(opts, map(int, V.sum(0)))), "official_totals_compared": False}
    tn = {"registered": pd.to_numeric(p[5], errors="coerce").to_numpy(float), "voters": pd.to_numeric(p[6], errors="coerce").to_numpy(float)}
    return {"turnout": tn, "name": arg, "tested_on": "Armenia, early parliamentary, 20 Jun 2021, by precinct", "kind": "lists", "ids": ids,
            "muni": [str(x) for x in p[0]], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
