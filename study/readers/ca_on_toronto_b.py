"""City of Toronto, mayor, poll by poll, general elections of 2026, 2018, 2014, 2010, 2006 and 2003, from the City's open data
package "Elections - Official Results" (https://open.toronto.ca/dataset/election-results-official/). Same layout as
ca_on_toronto.py (2022 and the 2023 by-election), written as a new reader because that one names only its two votes and
reads only .xlsx; this one also reads the 2014 and 2010 files, which are Excel 97-2003 .xls (read with _xls.py, no xlrd).
arg: the data folder's name (ca-on-toronto-2026-10-26, -2018-10-22, -2014-10-27, -2010-10-25, -2006-11-13 or -2003-11-10).
Files read, each from its zip (the zip is kept as published): 2026 Poll_By_Poll_Mayor.xlsx, 2018
  2018_Toronto_Poll_By_Poll_Mayor.xlsx, 2014 MAYOR.xls, 2010 2010_Toronto_Poll_by_Poll_Mayor.xls, 2006 and 2003 the same name with the year (inside a folder of the zip).
Layout: one sheet per ward ("Ward 1" .. "Ward 25" in 2026, 2018 and 2022; "Ward1" .. "Ward44" in the 44-ward years 2014 and
  2010); a title row; a row "Subdivision" then the voting subdivision numbers across the columns, then "Total"; (2026 and 2018:
  a row "Mayor"); one row per candidate; a row "Ward N Totals" (2026, 2018: "City Ward N Totals"). Candidates down the rows,
  polls across the columns. The 2018 workbook has a first sheet "Notice" (the publisher's note of 30 Nov 2018 that the
  poll-by-poll counts of ten subdivisions were corrected: tabulators delivered to the wrong voting place in the right ward,
  no effect on any ward's results); the 2026 zip's Readme.txt says the same of ward 21 subdivisions 11 and 14. The files
  published are the corrected ones; nothing is changed here.
2006 and 2003: 2006 sheets with many subdivisions repeat a label column "Subdivision" in the middle of the header (skipped, not a
  poll; counted in facts as mid_sheet_label_columns_skipped); 2003 sheets are named "Mayor Ward N", the header's first cell is "Name",
  subdivision numbers are text, and there is no "Ward N Totals" row (the sums are checked against the candidate Total column only).
Poll (rule 1) = a voting subdivision within a ward: id "ward|subdivision". Dropped: the "Total" column of each sheet (the
  publisher's per-ward candidate totals) and the "Ward N Totals" row (the publisher's ward totals); the reader adds the polls
  up against both and says so in facts. Subdivisions 96 and up are the City's special polls of each ward (advance, mail-in,
  long-term care) and stay polls.
Options (rule 2): the candidates as named on the sheets, in order of first appearance across the ward sheets; NaN where a
  ward's sheet does not list the candidate (the mayor race is city-wide, so every ward lists all candidates in practice).
  No blank/rejected row exists.
Municipality = ward (sheet name). Ballot style "all" (one city-wide mayor race). Type of poll "all": there is no type column.
Blank cells inside the candidate x subdivision grid: counted in facts (blank_count_cells); read as 0 for the sums only.
Kind: lists (the mayor race alone). ref None."""
import io
import re
import warnings
import zipfile
import importlib.util
from pathlib import Path

import numpy as np

FILES = {
    "ca-on-toronto-2026-10-26": ("Toronto, general election, 26 Oct 2026, mayor, by voting subdivision", "2026-results.zip", "2026-results/Poll_By_Poll_Mayor.xlsx"),
    "ca-on-toronto-2018-10-22": ("Toronto, general election, 22 Oct 2018, mayor, by voting subdivision", "2018-results.zip", "2018_Toronto_Poll_By_Poll_Mayor.xlsx"),
    "ca-on-toronto-2014-10-27": ("Toronto, general election, 27 Oct 2014, mayor, by voting subdivision", "2014-results.zip", "MAYOR.xls"),
    "ca-on-toronto-2006-11-13": ("Toronto, general election, 13 Nov 2006, mayor, by voting subdivision", "2006-results.zip", "2006 Results/2006_Toronto_Poll_by_Poll_Mayor.xls"),
    "ca-on-toronto-2003-11-10": ("Toronto, general election, 10 Nov 2003, mayor, by voting subdivision", "2003-results.zip", "2003 Results/2003_Toronto_Poll_by_Poll_Mayor.xls"),
    "ca-on-toronto-2010-10-25": ("Toronto, general election, 25 Oct 2010, mayor, by voting subdivision", "2010-results.zip", "2010_Toronto_Poll_by_Poll_Mayor.xls"),
}


def _xls():
    spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def _sheets(blob, member):
    if member.endswith(".xlsx"):
        import openpyxl
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wb = openpyxl.load_workbook(io.BytesIO(blob), data_only=True, read_only=True)
            return {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets if re.match(r"^(Mayor )?Ward ?\d+$", ws.title)}
    s = _xls().sheets(blob)
    return {k: v for k, v in s.items() if re.match(r"^(Mayor )?Ward ?\d+$", k)}


def read(root, arg="ca-on-toronto-2026-10-26"):
    arg = arg or "ca-on-toronto-2026-10-26"
    what, zname, member = FILES[arg]
    blob = zipfile.ZipFile(Path(root) / arg / zname).read(member)
    sheets = _sheets(blob, member)
    num = lambda s: int(re.search(r"(\d+)$", s).group(1))
    ids, muni, cells = [], [], []
    opts = []; cand_ok = ward_ok = 0; diffs = []; blanks = 0; label_cols = 0; dropped = {"Total columns": 0, "ward totals rows": 0}
    for title in sorted(sheets, key=num):
        R = [r for r in sheets[title] if any(x is not None and x != "" for x in r)]
        hi = next(i for i, r in enumerate(R) if r[0] in ("Subdivision", "Name"))
        h = R[hi]; tcol = h.index("Total")
        keep = [j for j in range(1, tcol) if h[j] not in ("Subdivision", "Name")]      # 2006: a second label column mid-sheet
        for j in range(1, tcol):
            if j not in keep: label_cols += 1
        subs = [h[j] for j in keep]
        for j in range(1, tcol):
            if j not in keep: assert all(r[j] in (None, r[0]) or isinstance(r[j], str) for r in R[hi + 1:]), title
        subs = [float(x) for x in subs]
        cand = []; tot_row = None
        for r in R[hi + 1:]:
            if isinstance(r[0], str) and re.match(r"^(City )?Ward ?\d+ Totals", r[0]):
                tot_row = r; dropped["ward totals rows"] += 1; break
            if all(x is None for x in r[1:tcol + 1]):        # the "Mayor" label row
                continue
            cand.append(r)
        dropped["Total columns"] += 1
        names = [str(r[0]).strip() for r in cand]
        for nm in names:
            if nm not in opts: opts.append(nm)
        blanks += sum(1 for r in cand for j in keep if r[j] is None)
        A = np.array([[r[j] or 0 for j in keep] for r in cand], float)
        pub_cand = np.array([r[tcol] or 0 for r in cand], float)
        ok_c = bool((A.sum(axis=1) == pub_cand).all())
        if tot_row is None:                                  # 2003: no totals row
            ok_w = None
        else:
            ok_w = bool((A.sum(axis=0) == np.array([tot_row[j] or 0 for j in keep], float)).all()) and A.sum() == (tot_row[tcol] or 0)
        cand_ok += ok_c; ward_ok += bool(ok_w)
        if not (ok_c and ok_w is not False): diffs.append((title, ok_c, ok_w))
        for k, s in enumerate(subs):
            ids.append(f"{num(title)}|{int(s)}"); muni.append(f"Ward {num(title)}"); cells.append((names, A[:, k]))
    n = len(ids); assert len(set(ids)) == n
    M = np.full((n, len(opts)), np.nan); pos = {o: i for i, o in enumerate(opts)}
    for i, (names, col) in enumerate(cells):
        for nm, v in zip(names, col):
            M[i, pos[nm]] = v
    facts = {"wards": len(sheets), "polls": n, "rows_dropped_as_totals": dropped, "candidates": len(opts), "blank_count_cells": int(blanks),
             "wards_where_polls_sum_to_candidate_Total_column": int(cand_ok), "wards_where_polls_sum_to_ward_Totals_row": int(ward_ok),
             "wards_differing": diffs, "mid_sheet_label_columns_skipped": label_cols, "valid_votes": int(np.nansum(M))}
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
