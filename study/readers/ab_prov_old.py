"""Alberta, provincial general elections of 23 April 2012 and 5 May 2015, Elections Alberta official results workbook: one sheet per
electoral division (87), one row per poll. arg: the data folder's name (ca-prov-2012-04-23: 2012PGEOfficialResults.xlsx; ca-prov-2015-05-05:
2015PGE-Official-Results.xlsx). Same rules as ab_prov19.py, for these two layouts:
 2012: sheet "01".."87"; header row POLL NUMBER | NAME OF POLL | NAMES ON LIST | one column per candidate ("FIRST\\nLAST\\nPARTY") | V S D R | % VOTER TURNOUT;
       the poll number is a number or text ("1A", "3/7" for two polls counted together); the division's total row has TOTAL in the name column and
       no number.
 2015: sheet "ED01".."ED87"; title row "Summary Of Results By Poll - <division>", header row Poll | (dash) | | NAMES ON LIST | candidates | V S D R | turnout;
       the poll number is in the first cell (number or text "17A", "39/40"), a dash in the second, the name in the third; subtotal rows
       "Total (Regular, Mobile, Special Ballot)" (or "... Regular, Special Ballot)") and "Total (Advance)", the division total "Total (All Polls)",
       and a percentage row "Vote Count (%)".
Poll (rule 1) = a row with a poll number and a name and a count in the NAMES ON LIST or candidate cells; poll id = sheet + the number text + the name
  (the number alone repeats nowhere inside a sheet, checked). Mobile, special ballot and advance polls are polls like the others. Dropped, recognised
  by the first cell (2015) or the name cell (2012): the subtotal rows, the division total row (the publisher's own figure the reader adds up
  against), the percentage row, the V/S/D/R legend row, the header rows and empty rows.
Options (kind races): one column per party label (the last word of a candidate's column heading; every label in both years is one word); candidates labelled IND and any label two
  candidates of one division share are summed in "other candidates"; NaN where the division had no such candidate. Not options: V (valid, the sum
  of the candidates), S, D, R (spoiled, declined, rejected ballots) and turnout.
Blank cells: a candidate cell left blank in a poll row is read as 0 (counted in facts); NAMES ON LIST blank on mobile / special rows is normal.
Style = municipality = electoral division (the sheet): no smaller area is published. Type of poll = "all": the workbook has no type column
  (the type is only readable in the poll's name, and the reader does not parse names). Kind races. ref None.
facts: per sheet, the poll rows added up against the sheet's own total row (and, for 2015, against the two subtotals); the provincial totals by label."""
import re
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"ca-prov-2012-04-23": ("2012PGEOfficialResults.xlsx", "Alberta, provincial general election, 23 Apr 2012, by poll", 2012),
         "ca-prov-2015-05-05": ("2015PGE-Official-Results.xlsx", "Alberta, provincial general election, 5 May 2015, by poll", 2015)}
NO_PARTY = ("IND",)
OTHER = "other candidates"


def read(root, arg="ca-prov-2015-05-05"):
    arg = arg or "ca-prov-2015-05-05"
    fname, what, yr = FILES[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / fname, data_only=True, read_only=True)
    ids, style, rows = [], [], []
    regd, vot = [], []      # "NAMES ON LIST" and V + D + R (valid, declined, rejected; the Total row's turnout matches this, spoiled S are not cast) of each poll row
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    order, shared, by_label = [], set(), Counter()
    dropped = Counter(); rows_in_file = blank = sheets_equal = sheets_sub_equal = n_cand = n_ind = 0; diffs = []
    for ws in wb.worksheets:
        R = [r for r in ws.iter_rows(values_only=True) if any(x is not None for x in r)]
        if yr == 2015:
            hi = next(i for i, r in enumerate(R) if r[0] == "Poll"); off = 3     # candidates start after poll, dash, name, names-on-list
            ncol0 = 3
        else:
            hi = next(i for i, r in enumerate(R) if str(r[0]).replace("\n", " ").strip().startswith("POLL") and "NUMBER" in str(r[0]).upper()); ncol0 = 2
        head = [str(x) if x is not None else None for x in R[hi]]
        j = head.index("V"); assert head[j + 1:j + 4] == ["S", "D", "R"], (ws.title, head[j:])
        c0 = ncol0 + 1                                                       # first candidate column
        assert head[ncol0].replace("\n", " ").upper().startswith("NAMES"), (ws.title, head)
        labels = [h.split("\n")[-1].split()[-1] for h in head[c0:j]]     # a few 2012 headings have the name and party on one line: the party is the last word
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab in NO_PARTY for lab in labels)
        k = len(labels); own = np.zeros(k); sub = []; total = None; seen = set(); sid = ws.title
        for r in R[hi + 1:]:
            rows_in_file += 1
            a = r[0]
            if yr == 2015:
                label = str(a).strip() if a is not None else ""
                if label.startswith("Total (All"):
                    total = [x or 0 for x in r[c0:c0 + k]]; dropped["Total (All Polls)"] += 1; continue
                if label.startswith("Total ("):
                    sub.append([x or 0 for x in r[c0:c0 + k]]); dropped[label] += 1; continue
                if r[1] != "-" or a is None:
                    dropped["other (percent row, footnote)"] += 1; continue
                num, name = str(a).strip(), re.sub(r"\s+", " ", str(r[2] or "")).strip()
            else:
                nm = r[1]
                if a is None and isinstance(nm, str) and nm.strip().upper() == "TOTAL":
                    total = [x or 0 for x in r[c0:c0 + k]]; dropped["TOTAL"] += 1; continue
                if a is None or nm is None:
                    dropped["other (legend row, blank)"] += 1; continue
                num, name = (str(int(a)) if isinstance(a, float) and a == int(a) else str(a)).strip(), re.sub(r"\s+", " ", str(nm)).strip()
            pid = f"{sid}|{num}|{name}"
            assert pid not in seen, pid
            seen.add(pid)
            cells = r[c0:c0 + k]; blank += sum(x is None for x in cells)
            v = [x or 0 for x in cells]
            d = {}
            for c, lab, x in zip(cols, labels, v):
                d[c] = d.get(c, 0) + x; by_label[lab] += x
            own += v
            ids.append(pid); style.append(sid); rows.append(d)
            regd.append(fl(r[ncol0])); vot.append(fl(r[j]) + (r[j + 2] or 0) + (r[j + 3] or 0))
        sheets_equal += total is not None and bool((own == np.array(total, float)).all())
        sheets_sub_equal += bool(sub) and bool((own == np.sum(sub, axis=0)).all())
        if total is None or not (own == np.array(total, float)).all():
            diffs.append((ws.title, [int(x) for x in own - np.array(total if total else [0] * k, float)]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"rows_in_file": rows_in_file, "rows_dropped": dict(dropped), "polls": n, "sheets": len(wb.worksheets),
             "sheets_where_polls_sum_to_the_sheet's_total_row": f"{int(sheets_equal)} of {len(wb.worksheets)}",
             "sheets_where_polls_sum_to_the_two_subtotals": (f"{int(sheets_sub_equal)} of {len(wb.worksheets)}" if yr == 2015 else "no subtotal rows in the 2012 layout"),
             "sheets_differing (sheet, polls minus total, by candidate column)": diffs,
             "blank_candidate_cells_read_as_0": int(blank), "candidates": n_cand,
             "other_candidates": f"{n_ind} candidates labelled {' or '.join(NO_PARTY)}; party labels shared by two candidates of a division: {sorted(shared)}",
             "valid_votes": int(np.nansum(V)),
             "provincial_totals_by_label_from_poll_rows": {k_: int(v) for k_, v in by_label.items()},
             "official": "the sheets' own total rows only; the Chief Electoral Officer's report PDF for the year (2012PGErpt.pdf / 2015-General-Election-Report-FINAL.pdf) was not fetched"}
    rg = np.array(regd, float); rg[rg <= 0] = np.nan       # mobile / special rows carry no names on list
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": ["all"] * n, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(vot, float)}}
