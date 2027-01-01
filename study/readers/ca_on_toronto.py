"""City of Toronto, mayor, poll by poll, from the City's open data "Elections - Official Results" (2022 general
election, 24 Oct 2022: 2022_Toronto_Poll_By_Poll_Mayor.xlsx read in memory from 2022-results.zip) and "Elections -
Official By-Election Results" (mayoral by-election of 26 Jun 2023: 2023_office_of_the_mayor.xlsx). arg: the data
folder's name (ca-on-toronto-2022-10-24 or ca-on-toronto-2023-06-26).
Layout: one sheet per ward ("Ward 1" .. "Ward 25"); row 1 "City Ward N <name>"; row 2 "Subdivision" then the voting
  subdivision numbers across the columns, then "Total"; row 3 "Mayor"; then one row per candidate (surname first);
  then "City Ward N Totals". Candidates run down the rows, polls across the columns.
Poll (rule 1) = a voting subdivision within a ward: id "ward|subdivision". Dropped: the "Total" column of each sheet
  (the publisher's per-ward candidate totals) and the "City Ward N Totals" row (the publisher's ward valid-vote total);
  the reader adds the polls up against both. Subdivisions 96 (long-term care and retirement residences, 2023 only), 97
  (mail-in), 98 and 99 (advance vote) are the City's special polls of each ward ("Read Me"/Readme) and stay polls.
Options (rule 2): the candidates as named on the sheet (alphabetical, as published); the union over the 25 ward
  sheets, NaN where a ward's sheet does not list the candidate. No blank/rejected row exists.
Municipality = ward (sheet name). The mayor's race is city-wide, so ballot style = "all". Type of poll = "all": the
  workbook has no type column (the special subdivisions are explained in a Read Me, not flagged per poll).
Kind: lists (the mayor race alone; 2022 had 31 candidates, the 2023 by-election 102). ref: None."""
import io
import re
import warnings
import zipfile
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"ca-on-toronto-2022-10-24": ("Toronto, general election, 24 Oct 2022, mayor, by voting subdivision", "2022-results.zip", "2022_Toronto_Poll_By_Poll_Mayor.xlsx"),
         "ca-on-toronto-2023-06-26": ("Toronto, mayoral by-election, 26 Jun 2023, by voting subdivision", "2023_office_of_the_mayor.xlsx", None)}


def read(root, arg="ca-on-toronto-2022-10-24"):
    arg = arg or "ca-on-toronto-2022-10-24"
    what, fname, member = FILES[arg]
    p = Path(root) / arg / fname
    src = io.BytesIO(zipfile.ZipFile(p).read(member)) if member else p
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    ward_sheets = [ws for ws in wb.worksheets if re.match(r"^Ward \d+$", ws.title)]
    ids, muni, cells = [], [], []
    opts = []; per_ward_total_ok = ward_totals_ok = 0; diffs = []; rows_dropped = {"Total columns": 0, "ward totals rows": 0}
    for ws in ward_sheets:
        R = [r for r in ws.iter_rows(values_only=True) if any(x is not None for x in r)]
        h = list(R[1]); assert h[0] == "Subdivision", (ws.title, h[:2])
        tcol = h.index("Total"); subs = h[1:tcol]; assert all(isinstance(s, (int, float)) for s in subs), ws.title
        cand = []; tot_row = None
        for r in R[3:]:
            if isinstance(r[0], str) and re.match(r"^City Ward \d+ Totals", r[0]):
                tot_row = r; rows_dropped["ward totals rows"] += 1; break
            cand.append(r)
        rows_dropped["Total columns"] += 1
        names = [str(r[0]).strip() for r in cand]
        for n in names:
            if n not in opts: opts.append(n)
        A = np.array([[x or 0 for x in r[1:tcol]] for r in cand], float)          # candidates x subdivisions
        pub_cand = np.array([r[tcol] or 0 for r in cand], float)
        ok_c = bool((A.sum(axis=1) == pub_cand).all())
        ok_w = bool((A.sum(axis=0) == np.array([x or 0 for x in tot_row[1:tcol]], float)).all()) and A.sum() == (tot_row[tcol] or 0)
        per_ward_total_ok += ok_c; ward_totals_ok += ok_w
        if not (ok_c and ok_w): diffs.append((ws.title, ok_c, ok_w))
        for k, s in enumerate(subs):
            ids.append(f"{ws.title.split()[1]}|{int(s)}"); muni.append(ws.title); cells.append((names, A[:, k]))
    n = len(ids); M = np.full((n, len(opts)), np.nan); pos = {o: i for i, o in enumerate(opts)}
    for i, (names, col) in enumerate(cells):
        for nm, v in zip(names, col):
            M[i, pos[nm]] = v
    facts = {"wards": len(ward_sheets), "polls": n, "rows_dropped_as_totals": rows_dropped, "candidates": len(opts),
             "wards_where_polls_sum_to_candidate_Total_column": int(per_ward_total_ok), "wards_where_polls_sum_to_ward_Totals_row": int(ward_totals_ok),
             "wards_differing": diffs, "valid_votes": int(np.nansum(M))}
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
