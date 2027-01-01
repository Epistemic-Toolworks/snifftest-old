"""Nova Scotia, provincial general election of 17 August 2021, Elections Nova Scotia "Poll by Poll, all electoral districts" workbook
(41PGE_PollbyPoll_AllEDs_TurnOut_FINAL.xlsx, https://electionsnovascotia.ca/files/GeneralElection_41st/, the same place and layout family as the 2024 file read by ca_ns.py). arg: ca-ns-2021-08-17.
Layout: one sheet per electoral district (ED01..ED55) on a wide grid with merged cells: the district's name in row 3 ("01-Annapolis"); a header row ("Poll", "Polling Location",
 "Electors on Final List", "Total Votes*", one cell per candidate with the NAME ONLY, "Rejected Ballots**", "Declined Ballots"); one row per poll (numbered "001"..., plus ADV1, ..., RO-CP, WI,
 "CP/WI Out-of-district"); a blank row; a "Total" row; Turnout, "% of Valid Votes Cast" and "Elected" rows. "Total Votes*" includes rejected and declined ballots (the file's own note).
 THE PARTY OF EACH CANDIDATE IS NOT IN THE FILE: the party appears only as a logo image on the sheets, in no cell (the "Elected:" cell names a party for the winner only, and is not used).
 This reader therefore reads WITHOUT PARTIES: each candidate's name is one option (a column), NaN at every poll outside the candidate's district; no label is shared between districts, and no
 "other candidates" column exists. Two options are never merged. The rows and total checks that compare a party across districts therefore see one column per candidate.
Kind races. Style = municipality = the electoral district. Poll = district + poll label (row text as published).
Dropped (rule 1): the Total row (the publisher's own figure the reader adds up against), the Turnout, % of Valid Votes Cast, Elected and footnote rows, blank rows. No poll is dropped.
Options: candidate names as printed (whitespace collapsed), in the order of the sheets and of the header row. Rejected and Declined are not options.
Type of poll: the label as published: a number -> "election day"; label starting WI, or CP/WI -> "write-in"; label containing "Out-of-district" -> "out of district"; anything else
 (ADV1.., RO-CP ...) -> "other special".
Blank cells: an empty candidate/rejected/declined cell in a poll row is read as 0 and counted in facts; the Electors cell is empty on special rows (not used).
Totals: (1) each sheet's poll rows added up against the sheet's own Total row, column by column (candidates, rejected, declined, Total Votes, Electors on the numbered rows);
 (2) per poll, candidates + rejected + declined against the file's Total Votes column. The Chief Electoral Officer's report was not fetched."""
import glob
import re
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl


def _type(lab):
    u = lab.upper()
    if re.fullmatch(r"\d+", lab):
        return "election day"
    if "OUT-OF-DIST" in u or "OUT OF DIST" in u:
        return "out of district"
    if u.startswith("WI") or u.startswith("CP/WI"):
        return "write-in"
    return "other special"


def _t(x):
    return "" if x is None else re.sub(r"\s+", " ", str(x)).strip()


def _n(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def read(root, arg="ca-ns-2021-08-17"):
    arg = arg or "ca-ns-2021-08-17"
    wb = openpyxl.load_workbook(glob.glob(str(Path(root) / arg / "*.xlsx"))[0], data_only=True)
    ids, style, grp, rows = [], [], [], []
    t_reg, t_vot = [], []                                        # per poll: the row's own Electors on Final List and Total Votes cells (turnout key)
    order = []
    n_cand = blank = sheets_ok = poll_ok = 0; diffs = []; n_sheets = 0; elect_diff = []; names_seen = Counter(); by_name = Counter()
    for sn in wb.sheetnames:
        R = [list(r) for r in wb[sn].iter_rows(values_only=True)]
        ed = next(_t(x) for r in R[:6] for x in r if _t(x))
        hi = next(i for i, r in enumerate(R) if _t(r[1]) == "Poll")
        h = R[hi]
        je = next(j for j, x in enumerate(h) if _t(x).startswith("Electors"))
        jt = next(j for j, x in enumerate(h) if _t(x).startswith("Total"))
        jr = next(j for j, x in enumerate(h) if _t(x).startswith("Rejected"))
        jd = next(j for j, x in enumerate(h) if _t(x).startswith("Declined"))
        jl = next(j for j, x in enumerate(h) if _t(x).startswith("Polling"))
        cc = [j for j in range(jt + 1, jr) if _t(h[j])]
        names = [_t(h[j]) for j in cc]
        order += [c for c in names if c not in order]
        n_cand += len(names)
        for c in names:
            names_seen[c] += 1
        own = np.zeros(len(cc) + 3); own_el = 0; total = None; seen = set(); n_sheets += 1
        for r in R[hi + 1:]:
            lab = _t(r[1]); loc = _t(r[jl])
            if loc.startswith("Total") and not lab:
                total = r; break
            if not lab:
                continue
            cells = [r[j] for j in cc] + [r[jr], r[jd]]
            blank += sum(_n(x) is None for x in cells)
            v = [_n(x) or 0 for x in cells]
            tv = _n(r[jt]) or 0
            poll_ok += (sum(v) == tv)
            pid = f"{ed}|{lab}"; assert pid not in seen, pid; seen.add(pid)
            d = dict(zip(names, v[:len(cc)]))
            for k, x in d.items():
                by_name[k] += x
            own += v + [tv]
            own_el += _n(r[je]) or 0
            t_vot.append(float(_n(r[jt])) if _n(r[jt]) is not None else np.nan)
            t_reg.append(float(_n(r[je])) if _n(r[je]) else np.nan)   # empty on special rows
            ids.append(pid); style.append(ed); grp.append(_type(lab)); rows.append(d)
        assert total is not None, sn
        want = np.array([_n(total[j]) or 0 for j in cc] + [_n(total[jr]) or 0, _n(total[jd]) or 0, _n(total[jt]) or 0], float)
        ok = bool((own == want).all()); sheets_ok += ok
        if not ok:
            diffs.append((ed, [int(x) for x in own - want]))
        if own_el != (_n(total[je]) or 0):
            elect_diff.append((ed, int(own_el - (_n(total[je]) or 0))))
    opts = list(order)
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"sheets_read": n_sheets, "polls": n, "candidates": n_cand, "options": len(opts), "dropped": f"{n_sheets} Total rows (one per sheet)",
             "READ_WITHOUT_PARTIES": "the file gives no party for any candidate (logos only); every candidate's name is its own option",
             "names_appearing_in_more_than_one_district": sorted(k for k, v in names_seen.items() if v > 1),
             "blank_cells_in_poll_rows_read_as_0": int(blank),
             "sheets_where_the_poll_rows_add_up_to_the_sheet's_own_Total_row_(candidates,_rejected,_declined,_Total_Votes)": f"{sheets_ok} of {n_sheets}",
             "differences (sheet, polls minus Total row)": diffs,
             "polls_where_candidates+rejected+declined_equal_Total_Votes": f"{poll_ok} of {n}",
             "sheets_where_Electors_on_the_numbered_polls_differ_from_the_Total_row_(special rows have no Electors)": len(elect_diff),
             "valid_votes": int(np.nansum(V)), "types_of_poll": dict(Counter(grp))}
    return {"turnout": {"registered": np.array(t_reg, float), "voters": np.array(t_vot, float)}, "name": arg, "tested_on": "Nova Scotia, provincial general election, 17 August 2021, by poll (candidates by name, no parties)", "kind": "races", "ids": ids,
            "muni": list(style), "grp": grp, "style": style, "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
