"""City of Ottawa general election of 25 October 2010, mayor, "Elections 2010 results poll by poll" from the City's open data (open.ottawa.ca; ArcGIS Online item
a777b47502a246f79f51daa41c7a542d, file elections2010resultspollbypoll.xlsx, fetched with the ArcGIS REST "content/items/<id>/data" address the portal's download button uses,
as ca_on_ottawa.py does for 2014-2026). arg: ca-on-ottawa-2010-10-25.
Layout: 23 sheets "Ward-1" .. "Ward-23". Each sheet stacks blocks, one per contest (Mayor first, then the councillor, then the school boards); a block is a header row
(contest, "Reg. Voters", "Total Votes", then one cell per candidate), one row per voting place (name only, no place code; the advance-vote places of retirement homes,
hospitals and apartment buildings are listed among them with " - Adv..." in the name and 0 registered voters), then three subtotal rows "Polling", "Adv Vote", "Total",
then an empty row. Only the Mayor block (the first block of each sheet) is read: one city-wide race, so kind "lists", ref None.
Poll (rule 1) = one voting-place row of a Mayor block. Dropped (the publisher's subtotals): the rows "Polling" / "Total Polling" (election-day places), "Adv Vote" (the advance
places; its "Reg. Voters" cell holds twice the electors, a publisher's artefact), "Total" (= Polling + Adv Vote). 68 such rows in all (3 per ward; Ward-2 has no \"Polling\" row). Nothing else is dropped.
The City's own item description says these are not the official results ("please refer to ottawa.ca for official results"); the file is the only poll-level source found,
and the old official-results page was not fetched.
Id = ward sheet + row number in the sheet + place name as published (names repeat inside a ward, so the row number keeps the id unique).
Options (rule 2): the candidates of the Mayor header, in the file's order, joined across wards by name (the ward sheets lead with the same order; where a ward's header stops
before the last candidate, the cell is absent: read as 0 and counted in facts, because the ballot is the same in every ward). "Total Votes" and "Reg. Voters" are not options.
There is no undervote, overvote, rejected or write-in column in the file.
Municipality (rule 3) = the ward ("01".."23"; the file has no area between the place and the ward). Ballot style "all".
Type of poll (rule 5): the place's own label: "election day" for a place whose name has no "Adv"; "advance 1" / "advance 2" for the places the publisher names "... - Adv 1" /
"... - Adv 2" (two advance-vote rounds; "advance" for the one place with "Adv" and no number); a type with under 150 polls is written "other types" (so both advance
types become "other types" here).
Totals (rule 8): the file has no city-wide total and no summary sheet. The reader adds all place rows of each ward against that sheet's own "Total" row (each candidate and
Total Votes; facts name every difference), checks the publisher's own "Polling" + "Adv Vote" rows against its "Total" row, and every poll's candidates against its own
"Total Votes" cell. The publisher's split between "Polling" and "Adv Vote" does not follow the places' labels (its "Adv Vote" is smaller than the sum of the "Adv 1" and "Adv 2"
places in most wards), so that split is not reproduced; the gap is in facts. The sums are NOT compared with a published city total (none in the file)."""
import re
import warnings
from pathlib import Path

import numpy as np

FILE = "elections2010resultspollbypoll.xlsx"
SUBS = ("polling", "total polling", "adv vote", "total")
ADV = re.compile(r"\badv", re.I)
ADV_N = re.compile(r"\badv\w*\.?\s*(\d)\s*\)?\s*$", re.I)


def _clean(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def read(root, arg="ca-on-ottawa-2010-10-25"):
    arg = arg or "ca-on-ottawa-2010-10-25"
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(Path(root) / arg / FILE, data_only=True, read_only=True)
        sheets = {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
    order = sorted(sheets, key=lambda t: int(t.split("-")[1]))
    assert len(order) == 23, order
    opts = []
    parsed = []
    no_polling_row = []
    for t in order:
        R = sheets[t]
        h = R[0]
        names = [(j, _clean(x)) for j, x in enumerate(h) if j >= 3 and x not in (None, "")]
        for _, n in names:
            if n not in opts: opts.append(n)
        av = next(i for i in range(1, len(R)) if isinstance(R[i][0], str) and _clean(R[i][0]).lower() == "adv vote")
        assert _clean(R[av + 1][0]).lower() == "total", t
        has_polling = _clean(R[av - 1][0]).lower() in ("polling", "total polling")
        if not has_polling: no_polling_row.append(t)
        end = av - 1 if has_polling else av          # first subtotal row of the Mayor block
        parsed.append((t, names, R, end, has_polling))
    ids, muni, typ, rows = [], [], [], []
    regd, tvot = [], []      # the place row's own "Reg. Voters" and "Total Votes" cells (NaN where not a number)
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    blanks_missing_col = {}; blanks_cell = 0; str_cells = 0
    poll_total_ok = 0; poll_total_bad = []
    ward_diffs = []; pub_split_bad = []; split_gap = {}
    for t, names, R, end, has_polling in parsed:
        w = "%02d" % int(t.split("-")[1])
        col_of = {n: j for j, n in names}
        wr, wt, wa = [], [], []
        for i in range(1, end):
            r = R[i]
            if r[0] is None or _clean(r[0]) == "":
                assert all(x in (None, "") for x in r), (t, i)
                continue
            vals = []
            for n in opts:
                j = col_of.get(n)
                if j is None:
                    blanks_missing_col[n] = blanks_missing_col.get(n, 0) + 1; vals.append(0.0); continue
                x = r[j] if j < len(r) else None
                if x in (None, ""): blanks_cell += 1; vals.append(0.0)
                elif isinstance(x, str): str_cells += 1; vals.append(float(x.replace(",", "")))
                else: vals.append(float(x))
            tv = r[2]
            regd.append(fl(r[1])); tvot.append(fl(tv))
            ok = tv not in (None, "") and sum(vals) == float(tv)
            poll_total_ok += int(ok)
            if not ok: poll_total_bad.append((t, i, _clean(r[0]), sum(vals), tv))
            name = _clean(r[0])
            ids.append(f"{t} r{i + 1} {name}"); muni.append(w)
            m = ADV_N.search(name)
            typ.append("election day" if not ADV.search(name) else ("advance " + m.group(1)) if m else "advance")
            rows.append(vals)
            (wa if ADV.search(name) else wr).append((vals, float(tv or 0)))
        # compare with the sheet's own Total row (and its Polling + Adv Vote rows with that Total row)
        trow = R[end + (2 if has_polling else 1)]
        pubT = [float(trow[col_of[n]]) if n in col_of and trow[col_of[n]] not in (None, "") else 0.0 for n in opts]
        ours = np.sum([v for v, _ in wr + wa], axis=0)
        d = [(opts[k], int(ours[k]), int(pubT[k])) for k in range(len(opts)) if ours[k] != pubT[k]]
        tvd = (int(sum(x for _, x in wr + wa)), int(float(trow[2] or 0)))
        if d or tvd[0] != tvd[1]: ward_diffs.append((t, "Total", d[:6], tvd))
        if has_polling:
            prow, arow = R[end], R[end + 1]
            if any(float(prow[col_of[n]] or 0) + float(arow[col_of[n]] or 0) != pubT[k] for k, n in enumerate(opts) if n in col_of) or float(prow[2] or 0) + float(arow[2] or 0) != float(trow[2] or 0):
                pub_split_bad.append(t)
        # how far the publisher's election-day / advance split is from the place labels (informational)
        split_gap[t] = (int(sum(x for _, x in wr)), int(float(R[end][2] or 0)) if has_polling else None)
    n = len(ids); assert len(set(ids)) == n
    M = np.array(rows, float)
    tc = {}
    for x in typ: tc[x] = tc.get(x, 0) + 1
    grp = [x if tc[x] >= 150 else "other types" for x in typ]
    facts = {"sheets": len(order), "polls": n, "candidates": len(opts),
             "dropped": "the subtotal rows 'Polling' / 'Total Polling' (22 of 23 sheets; Ward-2's Mayor block has none), 'Adv Vote' and 'Total' of each sheet's Mayor block: 68 rows (the later blocks are not read)",
             "polls_by_type": tc,
             "polls_whose_candidates_sum_to_own_Total_Votes_cell": poll_total_ok, "polls_where_they_differ": poll_total_bad[:10],
             "blank_cells_in_place_rows_read_as_0": blanks_cell, "text_cells_read_as_numbers": str_cells,
             "candidate_columns_absent_from_a_ward_header_read_as_0 (candidate: place rows)": blanks_missing_col,
             "ward_Total_row_vs_sum_of_all_place_rows (differences: sheet, row, [(candidate, ours, theirs)], (Total Votes ours, theirs))": ward_diffs,
             "wards_where_the_publishers_Polling_plus_Adv_Vote_rows_differ_from_its_Total_row": pub_split_bad,
             "publisher_Polling_row_vs_our_sum_of_rows_without_Adv_in_the_name (Total Votes; the split between Polling and Adv Vote follows no label the file gives, so it is not reproduced)": split_gap,
             "wards_whose_Mayor_block_has_no_Polling_row ": no_polling_row,
             "wards_whose_Total_row_equals_our_sums": 23 - len({d[0] for d in ward_diffs}),
             "valid_votes": int(M.sum()), "city_wide_total_in_file": "none; no comparison with a published city total",
             "publisher_caveat": "item description: 'these should not be considered official results'"}
    rg = np.array(regd, float); rg[rg <= 0] = np.nan       # the advance-vote places carry 0 registered voters: no figure for that row
    return {"name": arg, "tested_on": "Ottawa, general election, 25 Oct 2010, mayor, by voting place (23 ward sheets)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": grp, "style": ["all"] * n, "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(tvot, float)}}
