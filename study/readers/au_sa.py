"""Australia, South Australia, House of Assembly general election 19 March 2022 (Electoral Commission SA results JSON), by polling place.
arg: the vote's folder name (default au-sa-2022-03-19).  Kind: mixed.

Files read (in the folder): HAChange_<date>_v0.json (votes per polling place and candidate; per district the office's own
"ordinaryVotes" per candidate) and HAStatic_<date>.json (candidate names and parties, type of each polling place, enrolment
per district only: no registered voters or voters per polling place, so no "turnout" is handed over).

Poll: one polling place = (district, polling place name); id "<district>|<name>" (names are unique inside a district in this file).
Every polling place row has formalVotes for every candidate of the district (0 written as 0, no blanks in this file) and an
informalVotes count (not an option, left out). No total rows exist in the polling place lists. Declaration votes (postal, early,
absent etc.) are not polling place rows; they are only district-level numbers in the file and are left out.

Contests:
 - first_preferences: one column per party id (partyId as published, order of first appearance, districts in file order).
   Candidates with party IND and any party id shared by two or more candidates inside one district are summed into
   "other candidates" (last column). NaN where no candidate carried that label in the district.
 - two_candidate: twoCandidatePref of the two candidates the file gives it for at every polling place ("first", "second" =
   in the order the candidates are listed).
 ref: each contest is the other's.
Municipality = style = the district. Type of poll = pollingPlaceType in the static file (Polling Booth, Host, Visiting 1,
Visiting 2, Mobile Poll Team; the site does not define them).
facts: per district the office's "ordinaryVotes" per candidate, set against the sum of formalVotes over its polling places.
"""
import json
from pathlib import Path

import numpy as np


def read(root, arg="au-sa-2022-03-19"):
    d = Path(root) / arg
    date = arg.replace("au-sa-", "")
    ch = json.load(open(d / f"HAChange_{date}_v0.json", encoding="utf-8"))
    st = json.load(open(d / f"HAStatic_{date}.json", encoding="utf-8"))
    sd = {x["districtName"]: x for x in st["districts"]}
    ids, muni, grp, rows, tcp = [], [], [], [], []
    labs = []
    diffs = 0; cells = 0; off_sum = 0.0; poll_sum = 0.0; informal = 0.0; n_pp = 0
    for dist in ch["districts"]:
        dn = dist["districtId"]; s = sd[dn]
        cands = s["candidates"]
        pc = {}
        for c in cands:
            pc[c["partyId"]] = pc.get(c["partyId"], 0) + 1
        lab = {c["candidateId"]: ("other candidates" if c["partyId"] == "IND" or pc[c["partyId"]] > 1 else c["partyId"]) for c in cands}
        for v in lab.values():
            if v != "other candidates" and v not in labs:
                labs.append(v)
        typ = {p["pollingPlaceName"]: p["pollingPlaceType"] for p in s["pollingPlaces"]}
        sums = {}
        for p in dist["pollingPlaces"]:
            ids.append(f"{dn}|{p['pollingPlaceName']}"); muni.append(dn); grp.append(typ.get(p["pollingPlaceName"], "unknown"))
            r = {}; t = []
            for q in p["pollingCandidates"]:
                v = q["formalVotes"]
                r[lab[q["candidateId"]]] = r.get(lab[q["candidateId"]], 0) + (np.nan if v is None else v) if lab[q["candidateId"]] in r else (np.nan if v is None else v)
                sums[q["candidateId"]] = sums.get(q["candidateId"], 0) + (v or 0)
                if q["twoCandidatePref"] is not None:
                    t.append(float(q["twoCandidatePref"]))
            rows.append(r); tcp.append(t + [np.nan] * (2 - len(t)) if len(t) <= 2 else t[:2])
            informal += p["informalVotes"] or 0; n_pp += 1
        for c in dist["candidates"]:
            cells += 1; off_sum += c["ordinaryVotes"]; poll_sum += sums.get(c["candidateId"], 0)
            diffs += sums.get(c["candidateId"], 0) != c["ordinaryVotes"]
    if any(r.get("other candidates") is not None for r in rows):
        labs = labs + ["other candidates"]
    W = np.array([[r.get(l, np.nan) for l in labs] for r in rows], dtype=float)
    T = np.array(tcp, dtype=float)
    return {"name": arg, "tested_on": "Australia, South Australia, House of Assembly, 19 March 2022, by polling place", "kind": "mixed",
            "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"first_preferences": {"opts": labs, "V": W, "ref": "two_candidate"},
                         "two_candidate": {"opts": ["first", "second"], "V": T, "ref": "first_preferences"}},
            "facts": {"polls": n_pp, "districts": len(ch["districts"]), "informal_votes_polls_sum": float(informal),
                      "first_pref_votes_polls_sum": float(poll_sum), "office_ordinary_votes_sum": float(off_sum),
                      "candidate_district_cells_differing_from_office": int(diffs), "of": int(cells),
                      "enrolment": "only per district, no turnout columns", "declaration_votes": "district-level only; left out"}}
