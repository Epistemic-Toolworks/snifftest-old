"""City of Ottawa general elections, mayor, "Statement of Votes Cast" (official results, poll by poll) from the City's open data
(open.ottawa.ca; the workbooks are items of the City's ArcGIS Online organisation, fetched with the ArcGIS REST "content/items/<id>/data"
address that the portal's own download button uses). arg: the data folder's name: ca-on-ottawa-2026-10-26 (Statement_of_Votes_Cast_Final_2026_BIL.xlsx),
ca-on-ottawa-2022-10-24 (StatementOfVotesCast_Oct28_Final.xlsx), ca-on-ottawa-2018-10-22 (StatementofVotesCastOctober242018.xls, Excel
97-2003, read with _xls.py), ca-on-ottawa-2014-10-27 (statementofvotescastoct3014.xls).
Layout: the sheet "Mayor_Maire" (2026, 2022) or "Mayor"/"mayor" (2018, 2014). A header row ("Voting place / Bureau de vote", "Precinct /
  Circonscription" or "Precinct") and one row per voting place; columns: the place's label, then (2026, 2022, 2018) votes cast, registered
  electors (2026, 2022), undervotes, overvotes, the label again, then each candidate (name in the header; the count sits in the same
  column; every second column is an empty spacer), last column "Total votes". 2014 has no votes cast / undervote / overvote columns.
Poll (rule 1) = a row whose label contains a place code "WW-NNN - name" (ward, place number): ordinary election-day places, and the
  advance-vote places the City lists as their own rows ("Adv 01-001 - ...", "Adv 1 01-001 - ...", "Spc Adv 4 99-001 - ..."). Id = the
  label as published (with its place code); these are unique within each file. Dropped (not polls): the row(s) "City / Ville", "Ottawa"
  (empty headings), "Cumulative - Total: Ward / Quartier N" and "Cumulative - Total: Special Advance Voting" (2014 subtotals), the
  grand-total row ("City / Ville - Total", 2026 "Total") and footnotes. Counted in facts. The reader adds the polls up against the
  publisher's grand-total row (each candidate, the Total votes column, and where present votes cast, undervotes and overvotes) and against
  each poll's own Total votes cell.
Options (rule 2): the candidates as named (headers, trailing blanks/newline stripped), in the file's order. Undervotes (ballots with no
  mayor mark) and overvotes (spoiled by too many marks) are not options. No write-in column exists.
Municipality (rule 3) = the ward part of the place code ("01".."23"/"24"; "99" for the City's special advance places that serve any ward).
Ballot style "all" (one city-wide mayor race). Type of poll (rule 5): taken from the label's own prefix: "election day" (no prefix),
  "advance" ("Adv ..."), "special advance" ("Spc Adv ..."); the rows "99-00N - Elections Office (special mail-in ballot voting)"
  (2026: one, 2022: four) carry no prefix but name their own type: "special mail-in"; a type with under 150 polls is written "other types".
2022 note: the file's footnote says "Adv 2 13-013" poll-by-poll results are combined with "Adv 2 13-001" (quoted in facts). The row
  "Adv 2 13-013 - La Cité - La Résidence *" holds zeros only: a poll the publisher merged into another, dropped under rule 1 and named
  in facts (the workbook's Summary sheet shows its one ballot counted under Adv 2 13-001). No other row is touched.
Blank cells where a count belongs: counted in facts (blank_count_cells) and read as 0 for sums.
Kind: lists (the mayor race alone). ref None."""
import io
import re
import warnings
import importlib.util
from pathlib import Path

import numpy as np

FILES = {
    "ca-on-ottawa-2026-10-26": ("Ottawa, general election, 26 Oct 2026, mayor, by voting place", "Statement_of_Votes_Cast_Final_2026_BIL.xlsx", "Mayor_Maire"),
    "ca-on-ottawa-2022-10-24": ("Ottawa, general election, 24 Oct 2022, mayor, by voting place", "StatementOfVotesCast_Oct28_Final.xlsx", "Mayor_Maire"),
    "ca-on-ottawa-2018-10-22": ("Ottawa, general election, 22 Oct 2018, mayor, by voting place", "StatementofVotesCastOctober242018.xls", "Mayor"),
    "ca-on-ottawa-2014-10-27": ("Ottawa, general election, 27 Oct 2014, mayor, by voting place", "statementofvotescastoct3014.xls", "mayor"),
}
PLACE = re.compile(r"\b(\d\d)-(\d{3}) - ")
SKIP_HDR = ("precinct", "voting place", "votes cast", "times cast", "registered", "undervotes", "overvotes", "city")


def _rows(path, sheet):
    if str(path).endswith(".xls"):
        spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return m.sheets(path)[sheet]
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        return [list(r) for r in wb[sheet].iter_rows(values_only=True)]


def read(root, arg="ca-on-ottawa-2026-10-26"):
    arg = arg or "ca-on-ottawa-2026-10-26"
    what, fname, sheet = FILES[arg]
    R = _rows(Path(root) / arg / fname, sheet)
    hi = next(i for i, r in enumerate(R) if isinstance(r[0], str) and r[0].split(" /")[0].strip().lower() in ("precinct", "voting place"))
    h = R[hi]
    tcol = next(j for j, x in enumerate(h) if isinstance(x, str) and x.strip().lower().startswith("total votes"))
    clean = lambda s: re.sub(r"\s+", " ", str(s)).strip()
    cols = [(j, clean(x)) for j, x in enumerate(h) if 0 < j < tcol and isinstance(x, str) and not clean(x).lower().startswith(SKIP_HDR)]
    named = {clean(x).lower().split(" /")[0].split("\n")[0]: j for j, x in enumerate(h[:tcol]) if isinstance(x, str)}
    extra = {k: next((j for j, x in enumerate(h[:tcol]) if isinstance(x, str) and clean(x).lower().startswith(k)), None)
             for k in ("votes cast", "times cast", "undervotes", "overvotes")}
    ids, muni, typ, rows, dropped = [], [], [], [], []
    blanks = 0; poll_total_ok = 0
    # the file's own "Votes cast" / "Times cast" cell (ballots cast), per kept row; NaN where not a number. The "Registered electors" cell is NOT
    # returned: it sits on the election-day place only (advance / special places carry 0), so the electors of a place vote partly at other rows
    # (turnout against it has its middle at 0.29-0.33) and retirement residences have more voters than electors on the list (7 in 100 rows in 2022).
    jcast = extra["votes cast"] if extra["votes cast"] is not None else extra["times cast"]
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    cast = []
    # rule 1: a row the publisher marks "*" under a footnote saying its results are combined with another place's, and that holds
    # no votes itself, is a poll merged into another: dropped, named in facts (2022: "Adv 2 13-013 - La Cité - La Résidence *")
    combined_note = any(isinstance(r[0], str) and r[0].lstrip().startswith("*") and "combined with" in r[0].lower() for r in R[hi + 1:])
    merged = []
    for r in R[hi + 1:]:
        lab = r[0]
        if isinstance(lab, str) and PLACE.search(lab):
            lab = lab.strip(); m = PLACE.search(lab)
            if combined_note and lab.endswith("*") and all(r[j] in (None, "", 0) for j, _ in cols) and r[tcol] in (None, "", 0):
                merged.append(lab); continue
            ids.append(lab); muni.append(m.group(1))
            pre = lab[:m.start()].strip().lower()
            typ.append("special advance" if pre.startswith("spc adv") else "advance" if pre.startswith("adv") else
                       "special mail-in" if "mail-in" in lab.lower() else "election day")
            vals = []
            for j, _ in cols:
                if r[j] in (None, ""): blanks += 1; vals.append(0.0)
                else: vals.append(float(r[j]))
            rows.append(vals)
            cast.append(fl(r[jcast]) if jcast is not None else np.nan)
            poll_total_ok += int(r[tcol] not in (None, "") and sum(vals) == float(r[tcol]))
        else:
            dropped.append(r)
    n = len(ids); assert len(set(ids)) == n, "poll labels repeat"
    M = np.array(rows, float); opts = [c for _, c in cols]
    grand = [r for r in dropped if isinstance(r[0], str) and r[0].strip() in ("City / Ville - Total", "Total")]
    assert len(grand) == 1, [r[0] for r in dropped]
    g = grand[0]
    gv = np.array([float(g[j]) for j, _ in cols])
    cand_diff = {o: (int(M[:, k].sum()), int(gv[k])) for k, o in enumerate(opts) if M[:, k].sum() != gv[k]}
    chk = {"Total votes column": (int(M.sum()), int(float(g[tcol])))}
    for key, j in extra.items():
        if j is None: continue
        pub = float(g[j] or 0)
        # sum of the polls' own cells in that column
        s = 0.0
        for r in R[hi + 1:]:
            if isinstance(r[0], str) and PLACE.search(r[0]): s += float(r[j] or 0)
        chk[key] = (int(s), int(pub))
    notes = [str(r[0]) for r in dropped if isinstance(r[0], str) and r[0].startswith("*")]
    kinds = {}
    for r in dropped:
        k = "footnote" if isinstance(r[0], str) and r[0].startswith("*") else (str(r[0]).split(":")[0].strip() if r[0] is not None else "blank")
        k = re.sub(r"\d+", "N", k); kinds[k] = kinds.get(k, 0) + 1
    tc = {}
    for t in typ: tc[t] = tc.get(t, 0) + 1
    grp = [t if tc[t] >= 150 else "other types" for t in typ]
    facts = {"rows_in_sheet_below_header": len(R) - hi - 1, "polls": n, "rows_dropped_as_not_polls": kinds, "candidates": len(opts),
             "polls_whose_candidates_sum_to_own_Total_votes_cell": poll_total_ok,
             "sum_of_polls_vs_publisher_grand_total_row (ours, theirs)": chk, "candidates_where_polls_differ_from_grand_total": cand_diff,
             "blank_count_cells": int(blanks), "footnotes": notes, "valid_votes": int(M.sum()), "polls_by_type": tc,
             "rows_dropped_as_merged_into_another_poll (publisher's * footnote, no votes in the row)": merged}
    out = {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n,
           "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
    if jcast is not None: out["turnout"] = {"voters": np.array(cast, float)}
    return out
