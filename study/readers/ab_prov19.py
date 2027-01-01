"""Alberta, provincial general election of 16 April 2019, Elections Alberta "Official Results, All Electoral
Divisions" workbook (2019PGEOfficialResultsAllEDs.xlsx): one sheet per electoral division (ED01 to ED87), one row per
polling place / voting area. arg: the data folder's name (ca-prov-2019-04-16).
Poll (rule 1) = a row whose first cell is a poll number and name ("1 - CANYON ESTATES SOUTH"; a merged pair is
  "14/15 - EVERGREEN/SMITH"; mobile, advance ("88 - ADVANCE - RETURNING OFFICE"), "998 - ADVANCE OUT OF ED" and
  "999 - SMP OUT OF ED" rows are polls too) and whose "NAMES ON LIST" cell is a number. Poll id = sheet + the
  number part of the label. Dropped (rule 1), recognised by the first cell: "Total (Regular, Mobile, Special)",
  "Total (Advance, Special Mobile)" (subtotals), "Total (All Polls)" (the division's total, the publisher's own
  figure the reader adds up against), "Valid Vote Count (%)" (percentages), and the "* Amended from ..." footnote.
Options (kind races): one column per party label (the last line of a candidate's column heading, "NAME\\nPARTY");
  candidates labelled IND and any label two candidates of one division share are summed in "other candidates";
  NaN where the division had no such candidate. Not options: the VALID column (sum of the candidates), S, D, R
  (spoiled, declined, rejected ballots) and VOTER TURNOUT.
Style = municipality = electoral division (the sheet's name; no smaller area is published). Type of poll = "all":
  the workbook has no type column (the type is only readable in the poll's name, and the reader does not parse names).
Kind: races. ref: None.
facts: per-sheet sums of the poll rows against the sheet's own "Total (All Polls)" row, and against the sum of the two
  subtotal rows; the provincial totals by party under the workbook's labels."""
import re
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"ca-prov-2019-04-16": ("2019PGEOfficialResultsAllEDs.xlsx", "Alberta, provincial general election, 16 Apr 2019, by polling place")}
NO_PARTY = ("IND",)
OTHER = "other candidates"


def read(root, arg="ca-prov-2019-04-16"):
    arg = arg or "ca-prov-2019-04-16"
    fname, what = FILES[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / fname, data_only=True, read_only=True)
    ids, grp, style, rows = [], [], [], []
    regd, vot = [], []      # "NAMES ON LIST" and VALID + D + R (valid, declined, rejected; the Total row's turnout figure matches this, spoiled ballots S are not cast) of each poll row
    fl = lambda x: float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else np.nan
    order, shared, by_label = [], set(), Counter()
    dropped = Counter(); rows_in_file = 0; sheets_equal = sheets_sub_equal = 0; diffs = []
    for ws in wb.worksheets:
        R = [r for r in ws.iter_rows(values_only=True) if any(x is not None for x in r)]
        head = [str(x) if x is not None else None for x in R[0]]
        assert head[0].startswith("POLL NUMBER") and head[1].startswith("NAMES"), (ws.title, head[:3])
        j = head.index("VALID"); assert head[j + 1:j + 4] == ["S", "D", "R"], (ws.title, head[j:])
        labels = [h.split("\n")[-1].strip() for h in head[2:j]]
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        k = len(labels); own = np.zeros(k); sub = []; total = None; seen = set()
        for r in R[1:]:
            a = r[0]; rows_in_file += 1
            if isinstance(a, str) and a.startswith("Total (All"):
                total = [x or 0 for x in r[2:2 + k]]; dropped["Total (All Polls)"] += 1; continue
            if isinstance(a, str) and a.startswith("Total ("):
                sub.append([x or 0 for x in r[2:2 + k]]); dropped[a] += 1; continue
            if a is None or not isinstance(r[1], (int, float)) or not re.match(r"^\d+(/\d+)*\*?\s*-", str(a)):
                dropped["other (percent row, footnote)"] += 1; continue
            num = re.sub(r"\s+", " ", str(a).split("-")[0]).strip(); name = re.sub(r"\s+", " ", str(a))
            pid = f"{ws.title}|{name}"
            assert pid not in seen, pid
            seen.add(pid)
            v = [x or 0 for x in r[2:2 + k]]
            d = {}
            for c, lab, x in zip(cols, labels, v):
                d[c] = d.get(c, 0) + x; by_label[lab] += x
            own += v
            ids.append(pid); grp.append("all"); style.append(ws.title); rows.append(d)
            regd.append(fl(r[1])); vot.append(fl(r[j]) + (r[j + 2] or 0) + (r[j + 3] or 0))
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
             "sheets_where_polls_sum_to_Total_All_Polls": int(sheets_equal), "sheets_where_polls_sum_to_two_subtotals": int(sheets_sub_equal),
             "sheets_differing": diffs, "labels_shared_by_two_candidates_in_a_division": sorted(shared),
             "provincial_totals_by_label_from_poll_rows": {k: int(v) for k, v in by_label.items()}}
    rg = np.array(regd, float); rg[rg <= 0] = np.nan       # advance / mobile / special rows carry 0 names on list
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(vot, float)}}
