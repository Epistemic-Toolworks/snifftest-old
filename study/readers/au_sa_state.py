"""Australia, South Australia, State general election (Electoral Commission SA results JSON), by polling place.
arg: the vote's folder name: au-sa-2026-03-21.  Kind: mixed.

Files read (in the folder): HAChange_<date>_v0.json (votes by polling place and candidate, per district) and
HAStatic_<date>.json (candidate names and party, enrolment per district).

Poll: one polling place = (district, polling place name); id "<district>|<name>". 753 places in 47 districts, all booth
types kept: PB ordinary booth, PP early voting centre, S1/S2/S3 shared booths (visitor/host), P1/P2 shared early voting
centres, MT mobile team. Declaration votes (postal, absent, etc.) are district-level lists beside the places, not rows,
and are left out. The informal count per place is not an option and is dropped.

Contests:
 - first_preferences: one column per party id of the static file (options in order of first appearance, districts in
   file order). Candidates of no listed party id shared by two or more candidates inside one district, and any id
   containing "IND", are summed in "other candidates" (last column). NaN where no candidate carried that label in the
   district. A count of 0 is a count of 0 (the file gives numbers for every candidate at every place).
 - two_candidate: the two-candidate-preferred count: "first" and "second" = the two candidates carrying a
   twoCandidatePref value at the place, in ballot-position order. Every place has exactly two.
Municipality = style = the district. Group = pollingPlaceTypeIdName.
Registered voters: only per district (HAStatic districtEnrolled), not per place: no "turnout" handed over.
facts: sums over the places equal the district's own "ordinaryVotes" per candidate (388 candidate-district cells), and
the two-candidate-preferred sums are set against the places' own formal-vote sums only through the contest itself.
"""
import json
from pathlib import Path

import numpy as np

WHAT = {"au-sa-2026-03-21": "Australia, South Australia, State general election, 21 March 2026",
        "au-sa-2022-03-19": "Australia, South Australia, State general election, 19 March 2022"}


def read(root, arg="au-sa-2026-03-21"):
    d = Path(root) / arg
    date = arg.split("-", 2)[2]
    ch = json.load(open(d / f"HAChange_{date}_v0.json", encoding="utf-8"))
    st = json.load(open(d / f"HAStatic_{date}.json", encoding="utf-8"))
    sdist = {x["districtName"]: x for x in st["districts"]}
    ids, muni, grp, rows, tcp = [], [], [], [], []
    informal = 0
    cell_bad = cell_n = 0
    for dist in ch["districts"]:
        name = dist["districtId"]
        party = {c["candidateId"]: c["partyId"] for c in sdist[name]["candidates"]}
        cnt = {}
        for p in party.values():
            cnt[p] = cnt.get(p, 0) + 1
        lab = {cid: ("other candidates" if ("IND" in p.upper() or cnt[p] > 1) else p) for cid, p in party.items()}
        sums = {}
        # 2026 names the type in the results file; 2022 only in the static file, as "pollingPlaceType"
        stype = {x["pollingPlaceName"]: x.get("pollingPlaceType") for x in sdist[name].get("pollingPlaces", [])}
        order = {c["candidateId"]: k for k, c in enumerate(sdist[name]["candidates"])}   # 2022 gives no ballot position: the static file's order
        for pl in dist["pollingPlaces"]:
            kind_ = pl.get("pollingPlaceTypeIdName") or stype.get(pl["pollingPlaceName"]) or "unknown"
            ids.append(f"{name}|{pl['pollingPlaceName']}"); muni.append(name); grp.append(kind_)
            informal += pl["informalVotes"] or 0
            r = {}
            two = []
            for q in sorted(pl["pollingCandidates"], key=lambda q: q.get("ballotPaperPosition", order.get(q["candidateId"], 0))):
                v = q["formalVotes"]
                l = lab[q["candidateId"]]
                if v is not None:
                    r[l] = r.get(l, 0) + v
                sums[q["candidateId"]] = sums.get(q["candidateId"], 0) + (v or 0)
                if q["twoCandidatePref"] is not None:
                    two.append(q["twoCandidatePref"])
            rows.append(r)
            tcp.append(two[:2] + [np.nan] * (2 - len(two[:2])))
        for c in dist["candidates"]:
            cell_n += 1
            cell_bad += int(sums.get(c["candidateId"], 0) != c["ordinaryVotes"])
    labs = []
    for r in rows:
        for l in r:
            if l not in labs:
                labs.append(l)
    if "other candidates" in labs:
        labs = [l for l in labs if l != "other candidates"] + ["other candidates"]
    W = np.array([[r.get(l, np.nan) for l in labs] for r in rows], float)
    T = np.array(tcp, float)
    ord_sum = sum(c["ordinaryVotes"] for x in ch["districts"] for c in x["candidates"])
    n = len(ids)
    return {"name": arg, "tested_on": WHAT[arg] + ", by polling place", "kind": "mixed", "ids": ids, "muni": muni,
            "grp": grp, "style": muni,
            "contests": {"first_preferences": {"opts": labs, "V": W, "ref": "two_candidate"},
                         "two_candidate": {"opts": ["first", "second"], "V": T, "ref": "first_preferences"}},
            "facts": {"polls": n, "districts": len(ch["districts"]), "informal_votes_polls_sum": float(informal),
                      "first_pref_votes_polls_sum": float(np.nansum(W)), "office_ordinary_votes_sum": float(ord_sum),
                      "candidate_district_cells": cell_n, "cells_differing_from_office_ordinary_votes": cell_bad,
                      "declaration_votes": "district-level lists, not rows; left out",
                      "registered": "only per district; not handed over"}}
