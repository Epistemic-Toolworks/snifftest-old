"""New Brunswick, provincial general elections of 2024, 2020 and 2018, Elections New Brunswick "Results - Excel files .zip" (publisher's page
https://www.electionsnb.ca/content/enb/en/resources/publications/election-results.html): the zip holds two workbooks, "Results per Poll / Résultats par SdV"
(read here) and "Results per Tab / Résultats par Tab" (the same votes by tabulation machine, used for the totals check). arg: the data folder's name
(ca-nb-2024-10-21, ca-nb-2020-09-14, ca-nb-2018-09-24).
Layout of Results per Poll: one sheet; for each of the 49 electoral districts a block: a title row "MLA / Député, NN Name (Vote for / Voter pour 1)", a header row
  "Poll/SdV" then one cell per candidate "Given FAMILY - PARTY" (2024: "... - NBNDP / NPDNB"), then one row per polling division ("01-01", 2024 "P01-01"), a row
  "Undetermined/Indéterminée" and a row "Total".
Kind races. Style = municipality = the electoral district (the title row's number and name); no smaller area is published. Poll = district + polling division label.
Dropped (rule 1): the "Total" row of each block (the publisher's own figure the reader adds up against), the header and blank rows. The "Undetermined/Indéterminée" row is KEPT as a poll
  of its own (type "undetermined"): it is votes the publisher could not place in a division, not a total of other rows.
Options: party label = the text after " - " in the candidate cell, the part before "/" (so "NBNDP / NPDNB" is NBNDP); "IND" and any label two candidates of a district share are summed in
  "other candidates"; NaN where the district had no such candidate.
Type of poll: no column in the file: "all", except the Undetermined rows. Blank cells: none inside the candidate columns of a poll row (counted in facts).
Totals: (1) each block's polls added up against the block's own Total row; (2) the Results per Tab workbook's per-district Total row, candidate by candidate, against this table's
  district sums (two publications of the same votes). The publisher's Report of the Chief Electoral Officer (PDF) was not fetched."""
import glob
import io
import re
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"ca-nb-2024-10-21": "New Brunswick, provincial general election, 21 October 2024, by polling division",
         "ca-nb-2020-09-14": "New Brunswick, provincial general election, 14 September 2020, by polling division",
         "ca-nb-2018-09-24": "New Brunswick, provincial general election, 24 September 2018, by polling division"}
NO_PARTY = ("IND", "IND.", "INDEPENDENT")
OTHER = "other candidates"
TITLE = re.compile(r"^MLA / Député, (\d+) (.*?) \(Vote for")


def _blocks(ws, header_first):
    R = [list(r) for r in ws.iter_rows(values_only=True)]
    out = []; cur = None
    for r in R:
        a = r[0]
        if isinstance(a, str):
            m = TITLE.match(a.strip())
            if m:
                cur = {"no": m.group(1), "name": m.group(2).strip(), "head": None, "rows": [], "total": None}; out.append(cur); continue
            if cur is not None and a.strip().startswith(header_first):
                cur["head"] = r; continue
            if cur is not None and cur["head"] is not None and a.strip() == "Total":
                cur["total"] = r; continue
        if cur is not None and cur["head"] is not None and a is not None and cur["total"] is None:
            cur["rows"].append(r)
    return out


def read(root, arg="ca-nb-2024-10-21"):
    arg = arg or "ca-nb-2024-10-21"
    what = FILES[arg]
    z = zipfile.ZipFile(glob.glob(str(Path(root) / arg / "*.zip"))[0])
    mp = next(m for m in z.namelist() if "Poll" in m); mt = next(m for m in z.namelist() if "Tab" in m)
    ws = openpyxl.load_workbook(io.BytesIO(z.read(mp)), data_only=True).worksheets[0]
    blocks = _blocks(ws, "Poll/S")
    wt = openpyxl.load_workbook(io.BytesIO(z.read(mt)), data_only=True).worksheets[0]
    tab_tot = {}
    Rt = [list(r) for r in wt.iter_rows(values_only=True)]; cur = None
    for r in Rt:
        a = r[0]
        if isinstance(a, str):
            m = TITLE.match(a.strip())
            if m:
                cur = m.group(1); continue
            if cur and a.strip() == "Total":
                tab_tot[cur] = [x for x in r[1:] if isinstance(x, (int, float))]
    ids, style, grp, rows = [], [], [], []
    order, shared, by_label = [], set(), Counter()
    blocks_equal = tab_equal = n_cand = n_ind = blank = 0; diffs = []; tab_diffs = []; und_votes = 0
    for b in blocks:
        h = b["head"]
        cc = [j for j in range(1, len(h)) if isinstance(h[j], str) and " - " in h[j]]
        assert cc == list(range(1, 1 + len(cc))), (b["name"], cc)
        labels = [h[j].rsplit(" - ", 1)[1].split("/")[0].strip() for j in cc]
        cols = [OTHER if lab.upper() in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab.upper() not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab.upper() in NO_PARTY for lab in labels)
        own = np.zeros(len(cc)); seen = set(); ed = f"{b['no']} {b['name']}"
        for r in b["rows"]:
            lab = str(r[0]).strip()
            if not isinstance(r[1], (int, float)) and all(x is None for x in r[1:1 + len(cc)]):
                continue                                                  # a blank or stray row
            cells = r[1:1 + len(cc)]; blank += sum(x is None for x in cells)
            v = [x or 0 for x in cells]
            pid = f"{ed}|{lab}"; assert pid not in seen, pid; seen.add(pid)
            d = {}
            for c, l2, x in zip(cols, labels, v):
                d[c] = d.get(c, 0) + x; by_label[l2] += x
            own += v
            ids.append(pid); style.append(ed); grp.append("undetermined" if lab.startswith("Undetermined") else "all"); rows.append(d)
            if lab.startswith("Undetermined"):
                und_votes += sum(v)
        tot = np.array([x or 0 for x in b["total"][1:1 + len(cc)]], float)
        ok = bool((own == tot).all()); blocks_equal += ok
        if not ok:
            diffs.append((ed, [int(x) for x in own - tot]))
        tt = tab_tot.get(b["no"])
        if tt is not None and len(tt) >= len(cc) and [int(x) for x in tt[:len(cc)]] == [int(x) for x in own]:
            tab_equal += 1
        else:
            tab_diffs.append((ed, [int(x) for x in own], tt))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"districts": len(blocks), "polls": n, "candidates": n_cand, "dropped": f"{len(blocks)} Total rows (one per district)",
             "blank_candidate_cells_in_poll_rows": int(blank), "undetermined_rows_kept": int(sum(g == 'undetermined' for g in grp)), "votes_on_undetermined_rows": int(und_votes),
             "districts_where_the_poll_rows_add_up_to_the_block's_own_Total_row": f"{blocks_equal} of {len(blocks)}", "differences (district, polls minus Total row by candidate)": diffs,
             "districts_where_the_poll_rows_equal_the_Results_per_Tab_workbook's_district_Total_candidate_by_candidate": f"{tab_equal} of {len(blocks)}",
             "tab_workbook_differences (district, this table, tab total)": tab_diffs[:10],
             "valid_votes": int(np.nansum(V)), "totals_by_label": {k: int(v) for k, v in by_label.items()},
             "other_candidates": f"{n_ind} candidates labelled IND; party labels shared by two candidates of a district: {sorted(shared)}"}
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
