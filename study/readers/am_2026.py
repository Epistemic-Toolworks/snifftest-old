"""Armenia, National Assembly election 7 Jun 2026, Central Electoral Commission (elections.am) results workbook.
arg: "am-nat-2026-06-07". Files in the folder: am_2026_parliamentary_results_by_precinct.xlsx (the publisher's download
"/File/ElectionResult?electionId=28826"; one sheet; row 1 title, row 2 "RA Central Electoral Commission", row 3 Armenian headers, then one
row per precinct, then one blank row and one label row "Total of precincts" with no numbers); am_2026_current_results_by_precinct_14-06-2026.xlsx
(the CEC's own "current results" sheet of 14 Jun 2026, res.elections.am; same layout, with one extra row "electronic voting" and a
real "Total" row: used only to check); protocol_14-06-2026.pdf (the CEC's protocol, a scanned page whose text does not extract; its
national totals, 2,506,826 on the roll and 1,476,769 participants, equal the Total row of the current-results sheet).
Columns of the main file: A TEC number (01..38), B precinct "TEC/n"; C..O electoral-roll, coupon and stamp counts (F total electors,
G participants, O invalid ballots); P..AG the 18 parties or alliances (names as published, Armenian script); AH "sum of inaccuracies"
(not a party, not an option, kept out).
Poll = TEC | precinct ("01|1/1"); 2,005 rows, ids unique. Rows dropped: the 2 trailing rows (one blank, one label with no numbers).
Options = the 18 party/alliance columns in file order; invalid ballots are not options. Municipality = the TEC (the only area the file
gives above the precinct). Ballot style = "all" (one national proportional ballot); type of poll = "all" (no type column).
Kind: lists, ref None. facts: column sums of the polls against the Total row of the current-results sheet: the two differ by exactly the
410-voter electronic-voting row, which the main download does not contain (it is a national row, not a precinct, so it is not a poll
here); the current-results sheet also lacks one precinct (3/31) that the main file has."""
from pathlib import Path

import numpy as np
import pandas as pd


def _polls(t):
    body = t.iloc[3:]
    return body[body[1].astype(str).str.match(r"^\d+/\d+$")]


def read(root, arg=None):
    arg = arg or "am-nat-2026-06-07"
    b = Path(root) / arg
    t = pd.read_excel(b / "am_2026_parliamentary_results_by_precinct.xlsx", header=None, dtype=object)
    head = [str(x).strip() for x in t.iloc[2]]
    p = _polls(t)
    dropped = len(t.iloc[3:]) - len(p)
    ids = (p[0].astype(str) + "|" + p[1].astype(str)).tolist()
    assert len(set(ids)) == len(ids)
    opts = head[15:33]
    V = p.iloc[:, 15:33].astype(float).values
    blank = int(np.isnan(V).sum())
    muni = p[0].astype(str).tolist()
    s = pd.read_excel(b / "am_2026_current_results_by_precinct_14-06-2026.xlsx", header=None, dtype=object)
    sp = s[s[1].astype(str).str.match(r"^\d+/\d+$")]
    tot_row = s[s[1].astype(str).str.strip() == "Ընդամենը"].iloc[0]
    ev_row = s[s[1].astype(str).str.contains("էլ")].iloc[0]
    tot = tot_row.iloc[15:33].astype(float).values
    ev = np.nan_to_num(ev_row.iloc[15:33].astype(float).values)
    mine = V.sum(axis=0)
    sp_keys = set(zip(sp[0].astype(int), sp[1]))
    my_keys = set(zip(p[0].astype(int), p[1]))
    facts = {"rows_in_file": len(t), "polls": len(ids), "rows_dropped": dropped,
             "dropped_rows_are": "1 blank row and the label row 'Total of precincts' (no numbers)",
             "blank_party_cells": blank, "party_votes_polls_sum": float(mine.sum()),
             "publisher_total_row_party_sum_current_results_sheet": float(tot.sum()),
             "publisher_electronic_voting_row_party_sum": float(ev.sum()),
             "polls_plus_electronic_minus_total_by_party": (mine + ev - tot).tolist(),
             "all_equal_after_adding_electronic_row": bool(np.all(mine + ev == tot)),
             "polls_in_main_file_not_in_current_results_sheet": sorted(f"{a:02d}|{c}" for a, c in my_keys - sp_keys),
             "polls_in_current_results_sheet_not_in_main_file": sorted(f"{a:02d}|{c}" for a, c in sp_keys - my_keys),
             "invalid_ballots_polls_sum": float(p.iloc[:, 14].astype(float).sum()),
             "inaccuracies_column_sum_left_out": float(p.iloc[:, 33].astype(float).sum())}
    tn = {"registered": pd.to_numeric(p[5], errors="coerce").to_numpy(float), "voters": pd.to_numeric(p[6], errors="coerce").to_numpy(float)}
    return {"turnout": tn, "name": arg, "tested_on": "Armenia, National Assembly, 7 June 2026, by precinct", "kind": "lists",
            "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
