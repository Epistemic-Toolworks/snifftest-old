"""Australia, Western Australia, Legislative Assembly (State general elections), by polling place. Source: the Western
Australian Electoral Commission's own public JSON replies, one saved reply per district (<CODE>.json, 59 districts).
arg: the vote's folder name: au-wa-2025-03-08 (default) or au-wa-2021-03-13.  Kind: races.

Files read (in the folder): <CODE>.json for each district: "resultsPollingPlace" (one row per place: BREAKDOWN_GROUP,
BREAKDOWN_NAME, one string column per candidate named "<SURNAME> - <PARTY>", "Informal", "Total Votes"),
"resultsCandidates" (the office's own first-preference total per candidate and the ballot order) and "toptotals"
(enrolment of the district, formal and informal votes the office states).

Poll: one polling place = (district, name); id "<CODE>|<name>". Rows with BREAKDOWN_GROUP "Polling Places" only (this includes
early voting centres where the office lists them there, and the mobile team). Rows with group "Count Centre" (absent, postal /
early votes by post, early votes in person in 2021, provisional) are district-level declaration counts, not stations, and are
left out. The office's candidate columns stay in ballot order; the candidate columns are matched to resultsCandidates by
position (checked: every candidate's sum over all rows equals the office's own total). Cell strings are read as whole numbers;
no candidate cell is blank in either file. Informal is not an option and is dropped (blank at 5 rows in 2025, 15 place rows in
2021).

Contest: first_preferences: one column per party code (PARTY_AFFILIATION as published, order of first appearance, districts in
file order). Candidates with no party code, with IND, and any code shared by two or more candidates inside one district are
summed in "other candidates" (last column). NaN where no candidate carried that label in the district.
No two-candidate-preferred by place is published (only district totals), so there is one contest and no ref.
Municipality = style = the district. Type of poll = "ordinary" for every place (the replies carry no type).
turnout: "voters" = the office's own "Total Votes" at each place (formal plus informal); the replies give no registered voters
per place, only per district, so no "registered" is handed over.
facts: sums over ALL rows of each candidate against the office's resultsCandidates total (cells differing), the districts'
formal votes in toptotals against the sum of resultsCandidates, and the share of formal votes in count-centre rows left out.
"""
import json
from pathlib import Path

import numpy as np

WHAT = {"au-wa-2025-03-08": "Australia, Western Australia, Legislative Assembly, State general election 8 March 2025, by polling place",
        "au-wa-2021-03-13": "Australia, Western Australia, Legislative Assembly, State general election 13 March 2021, by polling place"}
META = ("BREAKDOWN_NAME", "BREAKDOWN_GROUP", "Informal", "Total Votes")


def _i(x):
    return np.nan if x is None or x == "" else float(int(x))


def read(root, arg="au-wa-2025-03-08"):
    d = Path(root) / arg
    ids, muni, grp, rows, voters = [], [], [], [], []
    labs = []
    cells = diff = 0
    off_formal = cand_sum = cc_formal = poll_formal = 0
    ndist = 0
    for p in sorted(d.glob("???.json")):
        j = json.load(open(p, encoding="utf-8"))
        code = j["toptotals"]["ELECTORATE_CODE"]; ndist += 1
        cands = sorted(j["resultsCandidates"], key=lambda c: c["Ballot_Paper_Order"])
        pr = j["resultsPollingPlace"]
        names = [k for k in pr[0] if k not in META]
        assert len(names) == len(cands), (p.name, len(names), len(cands))
        cnt = {}
        for c in cands:
            cnt[c["PARTY_AFFILIATION"]] = cnt.get(c["PARTY_AFFILIATION"], 0) + 1
        lab = []
        for c in cands:
            a = c["PARTY_AFFILIATION"]
            lab.append("other candidates" if a in ("", "IND") or cnt[a] > 1 else a)
        for l in lab:
            if l != "other candidates" and l not in labs:
                labs.append(l)
        off_formal += j["toptotals"]["FORMAL_LAST_PUBLISHED_NUMBER_ENTERED"]
        cand_sum += sum(c["Votes_Counted"] for c in cands)
        for c, nm in zip(cands, names):
            cells += 1
            diff += sum(int(r[nm]) for r in pr) != c["Votes_Counted"]
        for r in pr:
            f = sum(int(r[nm]) for nm in names)
            if r["BREAKDOWN_GROUP"] != "Polling Places":
                cc_formal += f; continue
            poll_formal += f
            ids.append(f"{code}|{r['BREAKDOWN_NAME']}"); muni.append(code); grp.append("ordinary")
            o = {}
            for l, nm in zip(lab, names):
                o[l] = o.get(l, 0) + int(r[nm])
            rows.append(o); voters.append(_i(r["Total Votes"]))
    if any("other candidates" in r for r in rows):
        labs = labs + ["other candidates"]
    W = np.array([[r.get(l, np.nan) for l in labs] for r in rows], dtype=float)
    return {"name": arg, "tested_on": WHAT[arg], "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"first_preferences": {"opts": labs, "V": W, "ref": None}},
            "turnout": {"voters": voters},
            "facts": {"polls": len(ids), "districts": ndist, "candidate_district_cells": cells, "cells_differing_from_office_total": int(diff),
                      "sum_resultsCandidates": int(cand_sum), "toptotals_formal_sum": int(off_formal),
                      "formal_in_polling_place_rows": int(poll_formal), "formal_in_count_centre_rows_left_out": int(cc_formal)}}
