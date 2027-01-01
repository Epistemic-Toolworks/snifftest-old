"""Pennsylvania Department of State, general election 2020-11-03, "Precinct Election Returns" bulk file
(ElectionReturns_2020_General_PrecinctReturns.txt; layout in ElectionReturns_2020_General_ReadMeFile.txt; the file's own
readme says "Data Extracted: October 6, 2021 ... Record Count: 179,507"). arg: us-pa-2020-11-03.

File: comma-delimited, quoted, ISO-8859-1, no header row, one row per precinct and candidate (or Yes/No for a question),
37 fields in the readme's order. Used: county code (3rd), precinct code (4th), office code (9th), party code (10th),
candidate number (11th), last, first, middle name and suffix (12th-15th), vote total (16th), municipality name (23rd).
Poll: county code + precinct code (9,187 of them). Each row is one candidate at one precinct, so nothing is added across
rows (checked: no repeated county, precinct, office, candidate). The file has no total rows and no write-in rows (none
dropped). The file carries no column for way of voting or type of poll: "all" (mail and provisional ballots are inside
each precinct's counts as the counties reported them). Ballot style: "all". Municipality: county code + the file's MCD Code (28th field; minor civil division = the municipality; the file's "Municipality Name"
field often holds the precinct's own name, e.g. "Baldwin D 1", so it is not used).
Contests: those held at every poll: USP (President), ATT (Attorney General), TRE (State Treasurer), AUD (Auditor General).
USC (Congress), STS (State Senate) and STH (State House) are district contests and are left out. Options: the candidates as
named (first middle last suffix, party), in the file's order. Every cell is a count, no cell is blank. kind = "mixed".
ref: the contest with most valid votes in the file; for that one, the second.
facts: the file's candidate sums against the Department's certified figures for President as the Department states them on
its page "Fact-Checking PA-related Election Claims" (certificate of ascertainment, 24 Nov 2020; saved in the folder as
fact_checking_page.html): Biden 3,458,229, Trump 3,377,674, Jorgensen 79,380 (6,915,283 in all). The file does NOT equal
them: it is 886 votes lower for Biden, 1,646 higher for Trump, 1 higher for Jorgensen (761 more in all). The file was
extracted in October 2021, after certification; the publisher gives no reason for the differences. Nothing is adjusted."""
import csv
import re
from pathlib import Path

import numpy as np


def read(root, arg):
    d = Path(root) / arg
    with open(d / "ElectionReturns_2020_General_PrecinctReturns.txt", encoding="latin-1", newline="") as f:
        rows = [r for r in csv.reader(f) if r]
    assert all(len(r) == 37 for r in rows)
    statewide = ("USP", "ATT", "TRE", "AUD")
    pid = [r[2].zfill(2) + "|" + r[3].zfill(4) for r in rows]
    ids = list(dict.fromkeys(pid)); pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    muni = {}
    for r, p in zip(rows, pid):
        muni.setdefault(p, r[2].zfill(2) + "|" + r[28])
    seen = set(); contests = {}
    by = {}
    for r, p in zip(rows, pid):
        k = (p, r[8], r[10]); assert k not in seen, k; seen.add(k)
        by.setdefault(r[8], []).append((p, r))
    names = {"USP": "President", "ATT": "Attorney General", "TRE": "State Treasurer", "AUD": "Auditor General"}
    held = [c for c in statewide if len({p for p, _ in by[c]}) == n]
    for c in held:
        opts = []; label = {}
        for p, r in by[c]:
            if r[10] not in label:
                nm = " ".join(x.strip() for x in (r[12], r[13], r[11], r[14]) if x.strip()).title()
                label[r[10]] = f"{nm} ({r[9]})"; opts.append(r[10])
        oi = {o: j for j, o in enumerate(opts)}
        M = np.full((n, len(opts)), np.nan)
        for p, r in by[c]:
            M[pos[p], oi[r[10]]] = int(r[15])
        contests[names[c]] = {"opts": [label[o] for o in opts], "V": M, "ref": None}
    tot = {k: np.nansum(v["V"]) for k, v in contests.items()}
    order = sorted(tot, key=lambda k: -tot[k])
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    fs = {}
    for p, r in by["USP"]:
        fs[r[11]] = fs.get(r[11], 0) + int(r[15])
    cert = {}
    try:
        txt = re.sub(r"<[^>]*>", " ", (d / "fact_checking_page.html").read_text(errors="ignore"))
        m = re.search(r"Biden/Harris:\s*([\d,]+)\s+Trump/Pence:\s*([\d,]+)\s+Jorgensen/Cohen:\s*([\d,]+)", txt)
        cert = {"BIDEN": int(m.group(1).replace(",", "")), "TRUMP": int(m.group(2).replace(",", "")), "JORGENSEN": int(m.group(3).replace(",", ""))}
    except Exception:
        pass
    facts = {"rows_in_file": len(rows), "polls": n, "counties": len({p[:2] for p in ids}), "rows_dropped": 0,
             "contests_taken": list(contests), "rows_not_read_district_contests": int(sum(len(v) for k, v in by.items() if k not in held)),
             "president_file_sums": fs, "president_certified_per_department_page": cert,
             "president_file_minus_certified": {k: fs.get(k, 0) - v for k, v in cert.items()},
             "file_total_president": sum(fs.values()), "certified_total_president_per_page": 6915283}
    return {"name": arg, "tested_on": "Pennsylvania general election 2020-11-03: statewide offices, precinct returns file (extracted Oct 2021)",
            "kind": "mixed", "ids": ids, "muni": [muni[p] for p in ids], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": contests, "facts": facts}
