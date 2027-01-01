"""City of London (Ontario) general elections, mayor, by poll, from the City's open data (opendata.london.ca; the workbooks are items
of the City's ArcGIS Online organisation, fetched from the ArcGIS REST "content/items/<id>/data" address that the portal's download
button uses). arg: the data folder's name: ca-on-london-2026-10-26 (2026_Election_Poll_by_Poll_Results.xlsx, sheet "Mayor"),
ca-on-london-2022-10-24 (Election_2022_Results_by_Poll_03_21_23.xlsx, sheet "Mayor"), ca-on-london-2014-10-27
(Election_2014_Poll_by_Poll.xlsx, sheet "Sheet1": every office stacked down one sheet, the MAYOR block is the first) or
ca-on-london-2010-10-25 (Election_2010_by_Poll.xlsx, sheet "Mayor").
Layouts. 2026 and 2022: a header row ("Poll Location" in 2026, "Tabulator" in 2022, title rows above it in 2022), the candidates,
  then "Overvotes", "Undervotes", "Total Ballots Cast"; one row per poll or tabulator, last row "Total". 2014: header row with "MAYOR"
  in column B, the candidates, "Total" (cells holding no votes are the text " - ", an accounting zero; read as 0 and counted in facts as
  dash_cells); poll rows "W-P NAME" (ward-poll), "ADV POLL n - ...", "WARD n - Vote by Mail"; between them "Ward NN Total" rows, "Advance
  Poll Total", "Vote by Mail Total", and the last row "Grand Total". 2010: row 2 holds the candidates' surnames (no header label for
  the first two columns), then rows "Ward NN | Poll NN | location name", "Ward NN Total" rows, a row "Total Unsorted Ballots" and "Grand Total".
Poll (rule 1) = a row that carries votes and is not a total or subtotal: the numbered polls (2026, 2022: "ward-poll" tabulator labels;
  2010: ward + poll number), the advance-vote locations ("ADV n - ..."), and the vote-by-mail rows. Id = the label as published
  (2010: "Ward NN|Poll NN"; 35 polls are published as two rows with the same ward and poll number, split by the voters' surnames
  "A-L" and "M-Z" in the third column: they stay two polls, id "Ward NN|Poll NN|A-L"). Dropped as totals: the "Total" / "Grand Total" row, the "Ward NN Total", "Advance Poll Total" and "Vote by Mail
  Total" subtotal rows. Counted in facts. 2010 "Total Unsorted Ballots" is not a subtotal (it holds ballots the City did not assign to a poll;
  the Grand Total is checked with and without it): it is kept as one poll, id "unsorted", type "unsorted".
Options (rule 2): the candidates as named in the header (2026/2022 "First LAST", 2014 same with trailing blanks stripped, 2010
  surnames only). Overvotes, Undervotes and "Total Ballots Cast" are not options (rule 2); their sums are in facts.
Municipality (rule 3) = the ward number in the label ("1-1 ..." -> "1"; 2014 "WARD n - Vote by Mail" -> n; 2010 the Ward column);
  advance locations and mail rows that serve any ward: "city". Ballot style "all". Type of poll: "election day", "advance" (ADV rows),
  "mail" (vote by mail) read from the labels; 2010 "all" (no type; "unsorted" for the one row); a type with under 150 polls is "other types".
Facts: the polls added up against the publisher's own Total/Grand Total row (every candidate, and over/undervotes/total ballots where the
  file has them) and, where present, each poll's own Total.
Kind: lists (the mayor race alone). ref None."""
import re
import warnings
from pathlib import Path

import numpy as np

FILES = {
    "ca-on-london-2026-10-26": ("London (Ontario), general election, 26 Oct 2026, mayor, by poll", "2026_Election_Poll_by_Poll_Results.xlsx", "Mayor", "A"),
    "ca-on-london-2022-10-24": ("London (Ontario), general election, 24 Oct 2022, mayor, by poll", "Election_2022_Results_by_Poll_03_21_23.xlsx", "Mayor", "A"),
    "ca-on-london-2014-10-27": ("London (Ontario), general election, 27 Oct 2014, mayor, by poll", "Election_2014_Poll_by_Poll.xlsx", "Sheet1", "B"),
    "ca-on-london-2010-10-25": ("London (Ontario), general election, 25 Oct 2010, mayor, by poll", "Election_2010_by_Poll.xlsx", "Mayor", "C"),
}


def _rows(path, sheet):
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        return [list(r) for r in wb[sheet].iter_rows(values_only=True)]


def _num(x, counter):
    if x is None or (isinstance(x, str) and x.strip() in ("", "-")):
        counter["dash_or_blank"] += 1
        counter["dash_text"] = counter.get("dash_text", 0) + int(isinstance(x, str) and x.strip() == "-")
        counter["empty_or_spaces"] = counter.get("empty_or_spaces", 0) + int(x is None or (isinstance(x, str) and x.strip() == ""))
        return 0.0
    return float(x)


def read(root, arg="ca-on-london-2026-10-26"):
    arg = arg or "ca-on-london-2026-10-26"
    what, fname, sheet, lay = FILES[arg]
    R = _rows(Path(root) / arg / fname, sheet)
    cnt = {"dash_or_blank": 0}
    clean = lambda s: re.sub(r"\s+", " ", str(s)).strip()
    ids, muni, typ, rows, extra, dropped = [], [], [], [], [], []
    cast = []     # layout A: the sheet's own "Total Ballots Cast" cell, NaN where it is not a number
    if lay == "A":
        hi = next(i for i, r in enumerate(R) if r[0] in ("Poll Location", "Tabulator"))
        h = R[hi]; oc = h.index("Overvotes"); cols = list(range(1, oc))
        opts = [clean(h[j]) for j in cols]; ucol = h.index("Undervotes"); tcol = h.index("Total Ballots Cast")
        tot = None
        for r in R[hi + 1:]:
            if r[0] is None: continue
            lab = str(r[0]).strip()
            if lab == "Total": tot = r; dropped.append(lab); continue
            ids.append(lab); m = re.match(r"^(\d+)-", lab); muni.append(m.group(1) if m else "city")
            typ.append("advance" if lab.upper().startswith("ADV") else "mail" if lab.lower().startswith("vote by mail") else "election day")
            rows.append([_num(r[j], cnt) for j in cols]); extra.append([_num(r[oc], cnt), _num(r[ucol], cnt), _num(r[tcol], cnt)])
            cast.append(float(r[tcol]) if isinstance(r[tcol], (int, float)) else np.nan)
        tot_extra = [float(tot[oc]), float(tot[ucol]), float(tot[tcol])]; tot_c = [float(tot[j]) for j in cols]
        poll_total_ok = sum(1 for v, e in zip(rows, extra) if sum(v) + e[0] + e[1] == e[2])
    elif lay == "B":
        hi = next(i for i, r in enumerate(R) if r[1] == "MAYOR")
        h = R[hi]; tcol = h.index("Total ") if "Total " in h else next(j for j, x in enumerate(h) if isinstance(x, str) and x.strip() == "Total")
        cols = list(range(2, tcol)); opts = [clean(h[j]) for j in cols]; tot = None; poll_total_ok = 0
        for r in R[hi + 1:]:
            lab = r[1]
            if lab is None or (isinstance(lab, str) and not lab.strip()):
                if all(x is None for x in r):
                    continue
            lab = str(lab).strip()
            if lab == "Grand Total": tot = r; dropped.append(lab); break
            if re.match(r"^Ward \d+ Total$", lab, re.I) or lab in ("Advance Poll Total", "Vote by Mail Total") or lab.endswith(" Total"):
                dropped.append(lab); continue
            ids.append(lab); m = re.match(r"^(\d+)-", lab) or re.match(r"^WARD (\d+) - ", lab)
            muni.append(m.group(1) if m else "city")
            typ.append("advance" if lab.upper().startswith("ADV POLL") else "mail" if "vote by mail" in lab.lower() else "election day")
            v = [_num(r[j], cnt) for j in cols]; rows.append(v)
            poll_total_ok += int(sum(v) == _num(r[tcol], {"dash_or_blank": 0}))
        tot_c = [float(tot[j]) for j in cols]; tot_extra = []; extra = []
    else:
        hi = 1; h = R[hi]; cols = [j for j in range(3, len(h)) if h[j] is not None]
        from collections import Counter
        rep = Counter((r[0], r[1]) for r in R[hi + 2:] if r[0] and str(r[0]).startswith("Ward ") and r[1] and str(r[1]).startswith("Poll"))
        opts = [clean(h[j]) for j in cols]; grand = None; unsorted = None; ward_tot = []; poll_total_ok = None
        for r in R[hi + 2:]:
            if r[0] and str(r[0]).startswith("Ward ") and r[1] and str(r[1]).startswith("Poll"):
                ids.append(f"{str(r[0]).strip()}|{str(r[1]).strip()}" + (f"|{str(r[2]).strip()}" if rep[(r[0], r[1])] > 1 else "")); muni.append(str(int(re.search(r"\d+", r[0]).group()))); typ.append("all")
                rows.append([_num(r[j], cnt) for j in cols])
            elif r[2] is not None and str(r[2]).strip() == "Grand Total": grand = r; dropped.append("Grand Total")
            elif r[2] is not None and str(r[2]).strip().endswith(" Total"): ward_tot.append(r); dropped.append(str(r[2]).strip())
            elif r[0] is not None and str(r[0]).strip() == "Total Unsorted Ballots": unsorted = r
        if unsorted is not None:
            ids.append("unsorted"); muni.append("city"); typ.append("unsorted"); rows.append([_num(unsorted[j], cnt) for j in cols])
        tot_c = [float(grand[j]) for j in cols]; tot_extra = []; extra = []
    n = len(ids); assert len(set(ids)) == n, "poll labels repeat"
    M = np.array(rows, float)
    diff = {o: (int(M[:, k].sum()), int(tot_c[k])) for k, o in enumerate(opts) if M[:, k].sum() != tot_c[k]}
    facts = {"polls": n, "candidates": len(opts), "valid_votes": int(M.sum()), "rows_dropped_as_totals": len(dropped), "dropped_labels_sample": dropped[:4] + dropped[-3:],
             "candidates_where_polls_differ_from_publisher_total_row (ours, theirs)": diff, "dash_or_blank_cells_read_as_zero": dict(cnt),
             "polls_whose_own_total_equals_sum_of_cells": poll_total_ok}
    if extra:
        E = np.array(extra, float)
        facts["overvotes_undervotes_total_ballots_polls_vs_total_row"] = [(int(E[:, k].sum()), int(tot_extra[k])) for k in range(3)]
    if lay == "C":
        wt = np.array([[float(r[j] or 0) for j in cols] for r in ward_tot], float)
        facts["ward_total_rows_sum_vs_grand_total (by candidate, first 15)"] = [int(x) for x in wt.sum(axis=0)[:15]], [int(x) for x in tot_c[:15]]
        facts["grand_total_equals_ward_totals_plus_unsorted"] = bool(((wt.sum(axis=0) + np.array([float(unsorted[j] or 0) for j in cols])) == np.array(tot_c)).all()) if unsorted is not None else None
    tc = {}
    for t in typ: tc[t] = tc.get(t, 0) + 1
    grp = [t if tc[t] >= 150 or t == "all" else "other types" for t in typ]
    facts["polls_by_type"] = tc
    out = {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n,
           "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
    if lay == "A": out["turnout"] = {"voters": np.array(cast, float)}      # "Total Ballots Cast" (candidates + overvotes + undervotes); no electors figure in the file
    return out
