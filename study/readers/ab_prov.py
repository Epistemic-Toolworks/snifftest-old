"""Alberta, provincial general election, Elections Alberta Statement of Vote workbook: one sheet per electoral
division, one row per voting location. arg: the data folder's name.
Poll = a voting-location row: sheet + Type + (the row's letter and) the location's name. An election-day location
  covers several voting areas; the workbook does not break it down further.
Dropped (rule 1): rows whose Type cell is empty. They are the sheet's subtotal, total and percentage rows (formulas
  under the location rows); the reader adds up the location rows itself and compares with the sheet's total row.
Options (kind races): one column per party label (the second line of a candidate's column heading). Candidates
  labelled IND, and any label two candidates share in one division, are summed in "other candidates".
  NaN where the division had no such candidate.
Style = municipality = electoral division (the sheet's name, "01" to "87"): no smaller area is published.
Type of poll = the workbook's own Type column, as published (Election Day, Advance, Mobile, Special Ballot)."""
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

FILES = {"ca-prov-2023-05-29": ("2023-Provincial-General-Election-Statement-of-Vote.xlsx", "Alberta, provincial general election, 29 May 2023, by voting location")}
# the Chief Electoral Officer's report, Table 28 (provincial totals by party), under the workbook's labels
OFFICIAL = {"ca-prov-2023-05-29": {"UCP": 928900, "NDP": 777404, "GPA": 13457, "IND": 12162, "AP": 12576, "TIP": 5045, "SM": 4664, "WLC": 4220, "LIB": 4259,
                                   "WIPA": 820, "APA": 701, "CP-A": 379, "REF": 132, "BPA": 106, "PAPA": 90}}
NO_PARTY = ("IND",)
OTHER = "other candidates"
TOTAL = "Total (All Voting Options)"


def read(root, arg="ca-prov-2023-05-29"):
    arg = arg or "ca-prov-2023-05-29"
    fname, what = FILES[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / fname, data_only=True)      # data_only: the values the formulas last gave
    ids, grp, style, rows = [], [], [], []
    regd, cast = [], []      # "Names on List" and "Total Ballots Cast" of each location row (NaN where not a number)
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    dropped, by_label, order, shared = Counter(), Counter(), [], set()
    rows_in_file = blank_cells = valid_column = sheets_equal = n_other = n_cand = 0
    for ws in wb.worksheets:
        R = [r for r in ws.iter_rows(values_only=True) if any(x is not None for x in r)]
        head = R[0]; assert head[0] == "Voting Location" and head[2] == "Type", (ws.title, head[:4])
        j = head.index("Names on List"); assert head[j + 1] == "Valid Ballots Cast", (ws.title, head[j:])
        jt = head.index("Total Ballots Cast")
        labels = [str(c).split("\n")[-1].strip() for c in head[4:j]]          # "Name\nPARTY"
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        n_other += sum(lab in NO_PARTY for lab in labels); n_cand += len(labels)
        rows_in_file += len(R) - 1
        own, total = np.zeros(len(labels)), None
        for r in R[1:]:
            letter, place, typ = r[0], r[1], r[2]
            if typ is None:                                                    # a subtotal, total or percentage row
                dropped[str(place)] += 1
                if place == TOTAL:
                    total = list(r[4:j])
                continue
            v = [x or 0 for x in r[4:j]]; blank_cells += sum(x is None for x in r[4:j])
            d = {}
            for c, lab, x in zip(cols, labels, v):
                d[c] = d.get(c, 0) + x; by_label[lab] += x
            own += v; valid_column += r[j + 1] or 0
            ids.append(f"{ws.title}|{typ}|{f'{letter} ' if letter else ''}{place}"); grp.append(str(typ)); style.append(ws.title); rows.append(d)
            regd.append(fl(r[j])); cast.append(fl(r[jt]))
        sheets_equal += total is not None and all(x is not None for x in total) and bool((own == np.array(total, float)).all())
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    V = pd.DataFrame(rows).reindex(columns=opts).to_numpy(float)              # NaN where the label is not on the division's ballot
    off = OFFICIAL.get(arg)
    facts = {"sheets": len(wb.worksheets), "rows_in_file": rows_in_file, "polls": len(ids),
             "dropped": {"how": "Type cell empty (the sheet's subtotal, total and percentage rows)", "rows": int(sum(dropped.values())), "by label": dict(dropped)},
             "blank_candidate_cells_in_location_rows (read as 0)": int(blank_cells),
             "valid_votes": int(np.nansum(V)), "valid_ballots_cast_column": int(valid_column),
             "divisions_where_the_location_rows_add_up_to_the_sheet's_own_total_row": f"{sheets_equal} of {len(wb.worksheets)}",
             "totals_by_label": {k: int(x) for k, x in by_label.items()},
             "candidates": n_cand,
             "other_candidates": f"{n_other} candidates labelled {' or '.join(NO_PARTY)}; party labels shared inside a division: {sorted(shared)}",
             "official": (f"{sum(int(by_label.get(k, -1)) == x for k, x in off.items())} of {len(off)} party totals equal the Chief Electoral Officer's report "
                          f"(Table 28); labels in the workbook that are not in the report: {sorted(set(by_label) - set(off))}") if off
                         else "no official totals recorded for this vote: compared only with the sheets' own total rows"}
    rg = np.array(regd, float); rg[rg <= 0] = np.nan       # mobile / special ballot rows carry no names on list
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(cast, float)}}
