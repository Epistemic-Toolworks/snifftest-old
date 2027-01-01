"""Victoria (Australia), state general election of 28 November 2026, Legislative Assembly, first preferences by voting centre
(Victorian Electoral Commission, one "Results by Voting Centre" .xls per district, linked from the election downloads page).
arg: au-vic-2026-11-28.  Kind: races (one seat per district, candidates differ by district).

Files in the folder: "<District> District-Results by Voting Centre.xls" (one per district; read with _xls.py). Each has a
banner (district, print date/time, enrolment, FORMAL VOTES, INFORMAL VOTES, TOTAL VOTES), a header row (one cell per candidate:
"SURNAME, Given" newline party newline; then "Informal Votes", "Total Votes Polled", "Latest Count"), the polling-place rows
(election day), "Total Ordinary Votes", the early voting rows (EVC / MEVC / Other Early Votes), "Total Early Votes", the
declaration rows (Absent, Postal Vote, ...), "Total Declaration Votes", "TOTAL ALL VOTE TYPES" and a percentage row.
The 8 region files (Legislative Council) hold only the line "This report isn't available" and were deleted; the Legislative
Council is not read.
Poll: one row of one district file that is not a total; id "<district>|<row label>". Rows dropped: the four total rows and the
percentage row of every file, and the Informal Votes and Total Votes Polled columns (not options / a total); counted in facts.
Type of poll from the block the row lies in: before "Total Ordinary Votes" = "ordinary"; before "Total Early Votes" = "early";
before "Total Declaration Votes" = the row's own label lower-cased (absent, postal vote, provisional ...). The declaration rows
are one per district: the lowest unit the file publishes for those ballots; they are not subtotals and stay as polls.
Options: one column per party as printed in the header; candidates with no party printed, and any party carried by two or more
candidates in a district, are summed in "other candidates" (last column). NaN where no candidate carried the party in the district.
Municipality = style = district.
facts: per district file, the sums of the poll rows (formal = candidate columns, informal, total) against the banner's FORMAL,
INFORMAL and TOTAL VOTES and against the file's own TOTAL ALL VOTE TYPES row; the counts of the "Latest Count" cells not
"Primary". THIS LOOKS LIKE A PARTIAL COUNT, NOT A FINAL ONE: the files carry a print time of 1 December 2026 (three days after
the vote) and the banners show totals of about 70% of enrolment in the first district (Albert Park 70.31%); facts gives the
whole-state ratio of banner total votes to enrolment. Declaration votes are only absent and postal rows. The downloads page
says "Districts with 2CP corrections - updated Monday 30 November". Whether the VEC later refreshed the files is not stated.
"""
import re
from pathlib import Path

import numpy as np



def sheets(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.sheets(path)


def _num(x):
    return None if x is None or isinstance(x, str) else float(x)


def read(root, arg="au-vic-2026-11-28"):
    d = Path(root) / arg
    files = sorted(p for p in d.glob("*District-Results by Voting Centre.xls"))
    recs = []   # (district, label, type, {party-or-cand: value}, informal, total)
    facts = {"files": len(files), "total_rows_dropped": 0, "polls": 0, "blank_count_cells": 0, "latest_count_not_primary": 0,
             "districts_where_polls_differ_from_banner_formal": 0, "districts_where_polls_differ_from_banner_informal": 0,
             "districts_where_polls_differ_from_banner_total": 0, "districts_where_polls_differ_from_total_all_vote_types_row": 0}
    labs_order = []
    per = []
    for f in files:
        rows = next(iter(sheets(f).values()))
        district = re.sub(r" District-Results by Voting Centre\.xls$", "", f.name)
        ban = {}
        for r in rows[:12]:
            if isinstance(r[1], str) and r[1].endswith(":") and len(r) > 2:
                ban[r[1]] = r[2]
        hi = next(i for i, r in enumerate(rows) if any(isinstance(x, str) and x.startswith("Informal Votes") for x in r))
        hr = rows[hi]
        ci = [j for j, x in enumerate(hr) if j >= 3 and isinstance(x, str) and not x.startswith(("Informal", "Total Votes", "Latest"))]
        jinf = next(j for j, x in enumerate(hr) if isinstance(x, str) and x.startswith("Informal"))
        jtot = next(j for j, x in enumerate(hr) if isinstance(x, str) and x.startswith("Total Votes"))
        jlc = next((j for j, x in enumerate(hr) if isinstance(x, str) and x.startswith("Latest")), None)
        cands = []
        for j in ci:
            parts = [p.strip() for p in hr[j].split("\n")]
            cands.append((parts[0], parts[1] if len(parts) > 1 else ""))
        cnt = {}
        for _, p in cands:
            cnt[p] = cnt.get(p, 0) + 1
        lab = [("other candidates" if (p == "" or cnt[p] > 1) else p) for _, p in cands]
        block = "ordinary"
        sums = np.zeros(len(ci) + 2); allrow = None
        for r in rows[hi + 1:]:
            L = r[1]
            if not isinstance(L, str) or L.strip() == "":
                continue
            if L.startswith(("Total Ordinary", "Total Early", "Total Declaration")):
                block = {"Total Ordinary": "early", "Total Early": "declaration", "Total Declaration": "done"}[next(k for k in ("Total Ordinary", "Total Early", "Total Declaration") if L.startswith(k))]
                facts["total_rows_dropped"] += 1
                continue
            if L.startswith("TOTAL ALL VOTE TYPES"):
                allrow = np.array([(_num(r[j]) or 0.0) for j in ci + [jinf, jtot]]); facts["total_rows_dropped"] += 1
                continue
            if L.startswith("Percentage"):
                facts["total_rows_dropped"] += 1
                continue
            vals = [_num(r[j]) for j in ci + [jinf, jtot]]
            facts["blank_count_cells"] += sum(v is None for v in vals)
            vals = [np.nan if v is None else v for v in vals]
            if jlc is not None and r[jlc] not in (None, "Primary"):
                facts["latest_count_not_primary"] += 1
            typ = "ordinary" if block == "ordinary" else ("early" if block == "early" else L.strip().lower())
            row = {}
            for k, (nm, p) in enumerate(cands):
                cur = row.get(lab[k], np.nan)
                row[lab[k]] = vals[k] if np.isnan(cur) else cur + vals[k]
            recs.append((district, f"{district}|{L.strip()}", typ, row))
            sums += np.nan_to_num(np.array(vals))
        facts["polls"] = len(recs)
        facts["enrolment_all_districts"] = facts.get("enrolment_all_districts", 0.0) + float(ban.get("ENROLMENT:", 0.0))
        facts["banner_total_votes_all_districts"] = facts.get("banner_total_votes_all_districts", 0.0) + float(ban.get("TOTAL VOTES:", 0.0))
        formal = sums[:len(ci)].sum()
        facts["districts_where_polls_differ_from_banner_formal"] += int(formal != ban.get("FORMAL VOTES:"))
        facts["districts_where_polls_differ_from_banner_informal"] += int(sums[-2] != ban.get("INFORMAL VOTES:"))
        facts["districts_where_polls_differ_from_banner_total"] += int(sums[-1] != ban.get("TOTAL VOTES:"))
        facts["districts_where_polls_differ_from_total_all_vote_types_row"] += int(allrow is None or not np.array_equal(allrow, sums))
        for l in lab:
            if l not in labs_order:
                labs_order.append(l)
    labs = [x for x in labs_order if x != "other candidates"] + (["other candidates"] if "other candidates" in labs_order else [])
    V = np.full((len(recs), len(labs)), np.nan)
    for i, (_, _, _, row) in enumerate(recs):
        for k, v in row.items():
            V[i, labs.index(k)] = v
    typ = [r[2] for r in recs]
    facts["polls_by_type"] = {t: typ.count(t) for t in dict.fromkeys(typ)}
    return {"name": arg, "tested_on": "Victoria, Legislative Assembly, 28 November 2026, by voting centre", "kind": "races", "ids": [r[1] for r in recs],
            "muni": [r[0] for r in recs], "grp": typ, "style": [r[0] for r in recs],
            "contests": {"first_preferences": {"opts": labs, "V": V, "ref": None}}, "facts": facts}
