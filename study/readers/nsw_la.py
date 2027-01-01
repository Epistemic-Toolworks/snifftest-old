"""New South Wales (Australia), state general elections, Legislative Assembly, first preferences by voting centre
(NSW Electoral Commission, Virtual Tally Room "State-wide FP Spreadsheet by Venue and Candidate", .xlsx).
arg: au-nsw-2023-03-25 or au-nsw-2019-03-23.  Kind: races (one seat per district, candidates differ by district).

File: "SGE <year> LA Final Votes.xlsx", sheets "Pivot" (the publisher's own totals by vote type) and "Data" (one row per
district x vote type x venue x candidate, plus one "Informal" row (candidate "zz-Informal") per venue). Read with openpyxl.
Poll: one (District, Vote Type, Venue/Declaration Name); id "<district>|<vote type>|<venue>". Vote types: PP voting centre
(election-day place), PR early voting centre, DI declared facility (counted for the district as one row, "Declared
Facility"), DV declaration votes counted for the district as one row each: Absent, Enrolment / Provision(al), Postal, and
in 2019 iVote. The DI and DV rows are not subtotals of the venue rows (they are other ballots) and are the lowest unit the
file publishes for them, so they stay as polls, with their own type; they are large (thousands of votes) and are one
per district. The only rows dropped are the "Informal" rows (not an option), counted in facts. No total rows exist in "Data".
Options: one column per Party Acronym; candidates with no acronym or the acronym IND (independents), and any acronym shared by two or
more candidates in one district are summed in "other candidates" (last column). NaN where no candidate carried the label in
the district; 0 where the candidate polled 0 at the venue.
Municipality = style = district (no area between venue and district). Type of poll = Vote Sub Type as published
(Voting Centre, Early Voting Centre, Declared Facility, Absent, Enrolment / Provision(al), Postal, iVote).
facts: sums by vote sub type (formal and informal) against the "Pivot" sheet in the same workbook (the publisher's own
totals; it is a pivot of the Data sheet, so this checks the reading, not independent figures).
"""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

WHAT = {"au-nsw-2023-03-25": "New South Wales, Legislative Assembly, 25 March 2023", "au-nsw-2019-03-23": "New South Wales, Legislative Assembly, 23 March 2019"}
K = ["District", "Vote Type", "Venue/Declaration Name"]


def read(root, arg="au-nsw-2023-03-25"):
    d = Path(root) / arg
    yr = arg.split("-")[2]
    wb = openpyxl.load_workbook(d / f"SGE {yr} LA Final Votes.xlsx", read_only=True, data_only=True)
    rows = list(wb["Data"].iter_rows(values_only=True))
    df = pd.DataFrame(rows[1:], columns=rows[0])
    piv = {}
    for r in wb["Pivot"].iter_rows(values_only=True):
        if r[0] is not None and r[1] is not None and r[0] not in ("DI", "DV", "PP", "PR", "Grand Total", "Row Labels", "Sum of Final FP Votes"):
            piv[r[0]] = (r[1], r[2])
    n_rows = len(df)
    inf = df[df["Formal/Informal"] == "Informal"]
    cand = df[df["Formal/Informal"] == "Formal"].copy()
    pa = cand["Party Acronym"].astype(object).where(cand["Party Acronym"].notna(), None)
    cnt = cand.assign(pa=pa).groupby(["District", "pa"], dropna=True)["Candidate Ballot Name"].transform("nunique")
    cand["lab"] = np.where(pa.isna() | (pa == "IND") | (cnt.reindex(cand.index).fillna(0) > 1), "other candidates", pa)
    cand["pid"] = cand["District"] + "|" + cand["Vote Type"] + "|" + cand["Venue/Declaration Name"]
    polls = df.drop_duplicates(K)[K + ["Vote Sub Type"]]
    polls = polls.assign(pid=polls["District"] + "|" + polls["Vote Type"] + "|" + polls["Venue/Declaration Name"])
    ids = polls.pid.tolist()
    labs = [x for x in dict.fromkeys(cand.lab) if x != "other candidates"] + (["other candidates"] if (cand.lab == "other candidates").any() else [])
    W = cand.pivot_table(index="pid", columns="lab", values="Final FP Votes", aggfunc="sum").reindex(index=ids, columns=labs)
    # check: sums by sub type against the publisher's Pivot sheet
    sub = df.groupby(["Vote Sub Type", "Formal/Informal"])["Final FP Votes"].sum()
    diffs = {}
    for s, (f, i) in piv.items():
        diffs[s] = (float(sub.get((s, "Formal"), 0) - f), float(sub.get((s, "Informal"), 0) - i))
    return {"name": arg, "tested_on": WHAT[arg] + ", by voting centre", "kind": "races", "ids": ids, "muni": polls.District.tolist(),
            "grp": polls["Vote Sub Type"].tolist(), "style": polls.District.tolist(),
            "contests": {"first_preferences": {"opts": labs, "V": W.values.astype(float), "ref": None}},
            "facts": {"rows_in_data_sheet": int(n_rows), "informal_rows_dropped": int(len(inf)), "polls": len(ids),
                      "formal_votes_polls_sum": float(cand["Final FP Votes"].sum()), "informal_votes": float(inf["Final FP Votes"].sum()),
                      "pivot_sheet_formal_total": float(sum(v[0] for v in piv.values())), "pivot_sheet_informal_total": float(sum(v[1] for v in piv.values())),
                      "sub_types_where_sum_differs_from_pivot_formal": int(sum(v[0] != 0 for v in diffs.values())),
                      "sub_types_where_sum_differs_from_pivot_informal": int(sum(v[1] != 0 for v in diffs.values())), "sub_types_compared": len(diffs),
                      "polls_by_type": polls["Vote Sub Type"].value_counts().to_dict(),
                      "declaration_rows": "absent, provisional, postal, iVote and declared-facility votes are one row per district in the file; kept as polls with their own type"}}
