"""Nova Scotia, provincial general election of 26 November 2024, Elections Nova Scotia "Poll by Poll, all electoral districts" workbook
(42PGE_PollbyPoll_AllEDs_TurnOut_FINAL.xlsx; link found in the publisher's own front-end script, the results page being JavaScript only). arg: ca-ns-2024-11-26.
Layout: one sheet per electoral district (ED01..ED55); row 1 the district ("01 - Annapolis"), row 2 the header (Poll, Polling Location, Electors on Final List, Total Votes*,
 then one cell per candidate "Given FAMILY\\nParty", Rejected Ballots**, Declined Ballots), then one row per poll (numbered, plus WI, "WI Out-of-District", "CP Out-of-District", RO-CP ...), a blank row,
 a "Total" row, and Turnout / % rows. "Total Votes*" includes rejected and declined ballots (the file's own note).
Kind races. Style = municipality = the electoral district. Poll = district + poll label (row text as published).
Dropped (rule 1): the Total row (the publisher's own figure the reader adds up against), the Turnout, % of Valid Votes Cast and Elected rows, blank rows. No poll is dropped.
Options: one column per party label = the text after the line break in the candidate heading ("PC Party", "Liberal", "NSNDP", "Green Party"...) stripped; "Independent" / no party and any label shared
 by two candidates of a district go to "other candidates"; NaN where the district had no such candidate. Rejected and Declined are not options.
Type of poll: the label as published: a number -> "election day"; label starting WI -> "write-in"; label containing "Out-of-district" -> "out of district"; anything else -> "other special".
Blank cells: an empty candidate/rejected/declined cell in a poll row is read as 0 and counted in facts; the Electors cell is empty on special rows (not used).
Totals: (1) each sheet's poll rows added up against the sheet's own Total row, column by column (candidates, rejected, declined, Total Votes, Electors on the numbered rows);
 (2) per poll, candidates + rejected + declined against the file's Total Votes column. The Chief Electoral Officer's report was not fetched."""
import glob
import re
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

NO_PARTY = ("INDEPENDENT", "IND", "IND.", "")
OTHER = "other candidates"


def _type(lab):
    u = lab.upper()
    if re.fullmatch(r"\d+", lab):
        return "election day"
    if "OUT-OF-DIST" in u or "OUT OF DIST" in u:
        return "out of district"
    if u.startswith("WI"):
        return "write-in"
    return "other special"


def read(root, arg="ca-ns-2024-11-26"):
    arg = arg or "ca-ns-2024-11-26"
    wb = openpyxl.load_workbook(glob.glob(str(Path(root) / arg / "*.xlsx"))[0], data_only=True)
    ids, style, grp, rows = [], [], [], []
    t_reg, t_vot = [], []                                        # per poll: the row's own Electors on Final List and Total Votes cells (turnout key)
    order, shared, by_label = [], set(), Counter()
    n_cand = n_ind = blank = sheets_ok = poll_ok = 0; diffs = []; n_sheets = 0; elect_diff = []
    for sn in wb.sheetnames:
        R = [list(r) for r in wb[sn].iter_rows(values_only=True)]
        ed = next(str(x).strip() for x in R[0] if x)
        h = R[1]
        je = next(j for j, x in enumerate(h) if isinstance(x, str) and x.startswith("Electors"))
        jt = next(j for j, x in enumerate(h) if isinstance(x, str) and x.startswith("Total"))
        jr = next(j for j, x in enumerate(h) if isinstance(x, str) and x.startswith("Rejected"))
        jd = next(j for j, x in enumerate(h) if isinstance(x, str) and x.startswith("Declined"))
        cc = list(range(jt + 1, jr))
        labels = [(re.split(r"\s*\n\s*", str(h[j]).strip(), maxsplit=1) + [""])[1].strip() for j in cc]
        cols = [OTHER if lab.upper() in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab.upper() not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab.upper() in NO_PARTY for lab in labels)
        own = np.zeros(len(cc) + 3); own_el = 0; total = None; seen = set(); n_sheets += 1
        for r in R[2:]:
            lab = "" if r[0] is None else str(r[0]).strip()
            if str(r[1]).strip() == "Total":
                total = r; break
            if not lab:
                continue
            cells = [r[j] for j in cc] + [r[jr], r[jd]]
            blank += sum(x is None for x in cells)
            v = [x or 0 for x in cells]
            tv = r[jt] or 0
            poll_ok += (sum(v) == tv)
            pid = f"{ed}|{lab}"; assert pid not in seen, pid; seen.add(pid)
            d = {}
            for c, l2, x in zip(cols, labels, v[:len(cc)]):
                d[c] = d.get(c, 0) + x; by_label[l2] += x
            own += v + [tv]
            own_el += r[je] if isinstance(r[je], (int, float)) else 0
            t_vot.append(float(r[jt]) if isinstance(r[jt], (int, float)) else np.nan)
            t_reg.append(float(r[je]) if isinstance(r[je], (int, float)) and r[je] > 0 else np.nan)   # empty on special rows
            ids.append(pid); style.append(ed); grp.append(_type(lab)); rows.append(d)
        want = np.array([total[j] or 0 for j in cc] + [total[jr] or 0, total[jd] or 0, total[jt] or 0], float)
        ok = bool((own == want).all()); sheets_ok += ok
        if not ok:
            diffs.append((ed, [int(x) for x in own - want]))
        if own_el != (total[je] or 0):
            elect_diff.append((ed, int(own_el - (total[je] or 0))))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"sheets_read": n_sheets, "polls": n, "candidates": n_cand, "dropped": f"{n_sheets} Total rows (one per sheet)",
             "blank_cells_in_poll_rows_read_as_0": int(blank),
             "sheets_where_the_poll_rows_add_up_to_the_sheet's_own_Total_row_(candidates,_rejected,_declined,_Total_Votes)": f"{sheets_ok} of {n_sheets}",
             "differences (sheet, polls minus Total row)": diffs,
             "polls_where_candidates+rejected+declined_equal_Total_Votes": f"{poll_ok} of {n}",
             "sheets_where_Electors_on_the_numbered_polls_differ_from_the_Total_row_(special rows have no Electors)": len(elect_diff),
             "valid_votes": int(np.nansum(V)), "totals_by_label": {k: int(v) for k, v in by_label.items()},
             "types_of_poll": dict(Counter(grp)),
             "other_candidates": f"{n_ind} candidates with no party label; party labels shared by two candidates of a district: {sorted(shared)}"}
    return {"turnout": {"registered": np.array(t_reg, float), "voters": np.array(t_vot, float)}, "name": arg, "tested_on": "Nova Scotia, provincial general election, 26 November 2024, by poll", "kind": "races", "ids": ids, "muni": list(style), "grp": grp,
            "style": style, "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
