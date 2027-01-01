"""Saskatchewan, provincial general election of 7 November 2011, Elections Saskatchewan Statement of Votes, "poll results" workbook
(statementofvotes-2011-pollresults.xlsx, Appendix VI "Vote Summary by Constituency Polling Division"). arg: ca-sk-2011-11-07.
Layout: one sheet per constituency (58); rows 1-3 titles, row 4 the header (Poll, Poll Name, Poll Name, Eligible Voters, one cell per candidate (name), Total Counted ("Totel Counted" on some sheets), Rejected),
 row 5 the party codes under the candidates (SP, NDP, GP, PC, L, ...) and "Ballots" under Rejected, then one row per poll (a number, or AP advance poll, MP mobile poll, H hospital, an empty code for the
 absentee row), then a "Totals" row, then Candidate Elected, Plurality, % Who Voted, % By Party rows.
Kind races. Style = municipality = the constituency (the sheet's name). Poll = constituency + Poll code + Poll Name (the first Poll Name column, as published; codes repeat across places).
Dropped (rule 1): the Totals row of each sheet (the publisher's own figure the reader adds up against), the elected, plurality and percentage rows; and a poll row the publisher marks as combined into another
 (Poll Name "COMBINED WITH POLL ...") whose counts are all 0 or blank (one row: Cypress Hills PF2). Every other row is kept.
Options: party label = the party code row under the candidate; a candidate with no code or "IND" and any code shared by two candidates of a constituency go to "other candidates"; NaN where the
 constituency had no candidate with that code. Rejected is not an option.
Type of poll: from the Poll code as published: digits, also with a letter for a split poll or two numbers reported together (12, 005A, 009C, 006/007) -> "election day"; AP -> "advance poll";
 MP + number -> "mobile poll"; H + number -> "hospital / institution"; empty (the ABSENTEE row) -> "absentee"; else (PF + number: hospitals, health centres, nursing homes, lodges) "other special".
 One Poll cell (Regina Dewdney, the ABSENTEE row) holds a web address instead of a code: it is read as an empty code, like the other 57 absentee rows, and counted in facts.
Blank cells: an empty candidate or rejected cell in a poll row is read as 0 and counted in facts.
Totals: (1) each sheet's poll rows added up against the sheet's Totals row (Eligible Voters, candidates, Total Counted, Rejected); (2) per poll, candidates against its Total Counted. The Statement of Votes PDF was not fetched."""
import glob
import re
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

NO_PARTY = ("", "IND", "IND.", "NONE")
OTHER = "other candidates"


def _type(code):
    c = code.upper()
    if not c:
        return "absentee"
    if re.fullmatch(r"\d+[A-Z]?(\s*/\s*\d+[A-Z]?)*", c):     # 12, 005A, 009C, 006/007: a numbered poll, split or reported with another
        return "election day"
    if c == "AP":
        return "advance poll"
    if re.fullmatch(r"MP\d*", c):
        return "mobile poll"
    if re.fullmatch(r"H\d*", c):
        return "hospital / institution"
    return "other special"                                    # PF1, PF2 ... (hospitals, health centres, nursing homes, lodges)


def read(root, arg="ca-sk-2011-11-07"):
    arg = arg or "ca-sk-2011-11-07"
    wb = openpyxl.load_workbook(glob.glob(str(Path(root) / arg / "*.xlsx"))[0], data_only=True)
    ids, style, grp, rows = [], [], [], []
    elig, cnt_ok = [], []      # the poll row's own "Eligible Voters" cell, and its "Total Counted" (valid total) + "Rejected" cells (NaN where a cell is not a number)
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    order, shared, by_label = [], set(), Counter()
    n_cand = n_ind = blank = sheets_ok = poll_ok = n_polls_chk = url_codes = combined = 0; diffs = []
    for sn in wb.sheetnames:
        R = [list(r) for r in wb[sn].iter_rows(values_only=True)]
        h, pc = R[3], R[4]
        jc = next(j for j, x in enumerate(h) if isinstance(x, str) and re.match(r"^\s*tot[ae]l counted", x, re.I))
        jr = jc + 1
        cc = list(range(4, jc))
        labels = [("" if pc[j] is None else str(pc[j]).strip()) for j in cc]
        cols = [OTHER if lab.upper() in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab.upper() not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab.upper() in NO_PARTY for lab in labels)
        ti = next(i for i, r in enumerate(R[5:], 5) if any(isinstance(x, str) and re.match(r"^\s*totals?\b", x, re.I) for x in r[:3]))
        own = np.zeros(len(cc) + 3); seen = set()
        for r in R[5:ti]:
            if all(x is None for x in r):
                continue
            code = "" if r[0] is None else str(r[0]).strip()
            if code.lower().startswith("http"):      # Regina Dewdney: the ABSENTEE row's Poll cell holds a web address (the publisher's slip); the other 57 absentee rows have an empty code
                code = ""; url_codes += 1
            name = str(r[1]).strip() if r[1] is not None else ""
            cells = [r[j] for j in cc] + [r[jr]]
            if "COMBINED WITH" in name.upper() and not any(cells) and not r[jc]:      # Cypress Hills PF2, Poll Name "COMBINED WITH POLL 48", every count 0
                combined += 1
                continue
            blank += sum(x is None for x in cells)
            v = [x or 0 for x in cells]
            tc = r[jc] or 0
            n_polls_chk += 1; poll_ok += (sum(v[:-1]) == tc)
            pid = f"{sn}|{code}|{name}"
            k = 1
            while pid in seen:
                k += 1; pid = f"{sn}|{code}|{name}|{k}"
            seen.add(pid)
            d = {}
            for c, l2, x in zip(cols, labels, v[:len(cc)]):
                d[c] = d.get(c, 0) + x; by_label[l2] += x
            own = own + np.array(v + [tc, r[3] if isinstance(r[3], (int, float)) else 0], float)
            ids.append(pid); style.append(sn); grp.append(_type(code)); rows.append(d)
            elig.append(fl(r[3])); cnt_ok.append(fl(r[jc]) + fl(r[jr]))
        T = R[ti]
        want = np.array([(T[j] or 0) for j in cc] + [T[jr] or 0, T[jc] or 0, T[3] or 0], float)
        ok = bool((own == want).all()); sheets_ok += ok
        if not ok:
            diffs.append((sn, [int(x) for x in own - want]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"sheets_read": len(wb.sheetnames), "polls": n, "candidates": n_cand, "dropped": f"{len(wb.sheetnames)} Totals rows (one per sheet); {combined} poll rows named 'COMBINED WITH ...' with every count 0",
             "blank_cells_in_poll_rows_read_as_0": int(blank), "poll_codes_that_are_a_web_address_read_as_an_empty_code": url_codes,
             "sheets_where_the_poll_rows_add_up_to_the_sheet's_Totals_row_(candidates,_rejected,_Total_Counted,_Eligible_Voters)": f"{sheets_ok} of {len(wb.sheetnames)}",
             "differences (sheet, polls minus Totals row by [candidates..., rejected, total counted, eligible])": diffs[:12],
             "polls_where_candidates_equal_Total_Counted": f"{poll_ok} of {n_polls_chk}",
             "valid_votes": int(np.nansum(V)), "totals_by_label": {k: int(v) for k, v in by_label.items()}, "types_of_poll": dict(Counter(grp)),
             "other_candidates": f"{n_ind} candidates with no party code; codes shared by two candidates of a constituency: {sorted(shared)}"}
    rg = np.array(elig, float); rg[rg <= 0] = np.nan       # absentee / special rows carry no electors
    return {"name": arg, "tested_on": "Saskatchewan, provincial general election, 7 November 2011, by poll", "kind": "races", "ids": ids, "muni": list(style), "grp": grp,
            "style": style, "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(cnt_ok, float)}}
