"""Latvia, Saeima election of 1 October 2022, by polling station (velesanu iecirknis). arg: folder name (lv-nat-2022-10-01).
Source: Centralā velēšanu komisija (CVK, Central Election Commission) open data on data.gov.lv, dataset "14. Saeimas vēlēšanas sv2022" (CC0).
Files read: departments.json (the area tree: 1 root "Centrs" Type 0, 5 electoral districts Type 1 (Rīga, Vidzeme, Latgale, Kurzeme, Zemgale), 44 municipalities/cities/abroad groups
Type 2, 1,055 polling stations Type 3; each with Id, ParentId, Name) and departmentresults.json (one entry per area, 1,105 in all, with Department and CandidateLists = per list
ValidMarkCount.Count, the votes for the list; the entry at Type 0 is the national result), candidatelists.json (per list the number of candidates in each district).
Poll = a Type 3 entry of departmentresults.json (id = Department.Code, the 9-digit station code). Dropped (totals): the 50 entries of Type 0, 1 and 2 (root, districts, municipalities).
Polling stations abroad are Type 3 stations under the Type 2 entry 'arzemes' (Ārzemes) and are kept as polls (district Rīga: the ballot for abroad is the Rīga district's).
Options = the 19 lists as the file orders them (Number 1..19), named by Name. Blank/invalid envelopes are not in the file as options (ValidEnvelopeCount, ValidMarkCount are
envelope counts, used only for checks). A list with no candidates in a district (candidatelists.json CandidateCountInRegions) is NaN at all polls of that district.
Municipality = the Type 2 parent (Name). Style = the electoral district (5; candidates differ by district). Type of poll: no column; with several styles README rule 5 sets the
type to the style (a style under 150 polls is "other types"). Kind = lists. ref = None.
facts: sums of polls compared with the national entry (Type 0), the 5 district entries and the 44 municipality entries of the same file."""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "lv-nat-2022-10-01"
    b = Path(root) / arg
    dr = json.load(open(b / "departmentresults.json"))
    cl = json.load(open(b / "candidatelists.json"))
    dp = {x["Id"]: x for x in json.load(open(b / "departments.json"))}
    by = {x["Department"]["Id"]: x for x in dr}
    lists = [(c["Id"], c["Name"]) for c in sorted(cl, key=lambda c: c["Number"])]
    lid = [i for i, _ in lists]
    opts = [n for _, n in lists]
    onb = {c["Id"]: {r["RegionId"] for r in c["CandidateCountInRegions"] if r["CandidateCount"] > 0} for c in cl}
    polls = [x for x in dr if x["Department"]["Type"] == 3]
    V = np.full((len(polls), len(lid)), np.nan)
    ids, muni, style = [], [], []
    for r, x in enumerate(polls):
        d = x["Department"]
        par = dp[d["ParentId"]]
        reg = dp[par["ParentId"]]
        ids.append(d["Code"]); muni.append(par["Name"]); style.append(reg["Name"])
        votes = {c["Id"]: c["ValidMarkCount"]["Count"] for c in x["CandidateLists"]}
        for j, i in enumerate(lid):
            if reg["Id"] in onb[i]:
                V[r, j] = votes.get(i, 0)
    stylearr = np.array(style)
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    root_e = by["root"]
    pub = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in root_e["CandidateLists"]}[i] for i in lid], float)
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, pub) if m != p}
    bad = {1: 0, 2: 0}
    for lvl in (1, 2):
        for e in dr:
            if e["Department"]["Type"] != lvl:
                continue
            sel = [r for r, x in enumerate(polls) if (dp[x["Department"]["ParentId"]]["ParentId"] if lvl == 1 else x["Department"]["ParentId"]) == e["Department"]["Id"]]
            pv = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in e["CandidateLists"]}.get(i, 0) for i in lid], float)
            if not np.array_equal(np.nansum(V[sel], axis=0), pv):
                bad[lvl] += 1
    facts = {"entries_in_file": len(dr), "polls": len(polls), "dropped_total_entries": len(dr) - len(polls),
             "options_sum": float(np.nansum(V)), "publisher_national_valid_marks": float(root_e["ValidMarkCount"]["Count"]),
             "lists_differing_from_national_entry": differ, "district_entries_not_matching": bad[1], "municipality_entries_not_matching": bad[2],
             "polls_abroad": int(sum(1 for m in muni if m == "Ārzemes")), "cells_not_on_ballot": int(np.isnan(V).sum())}
    voters = np.array([x.get("VotedVoterCount", {}).get("Count", np.nan) for x in polls], float)   # VotedVoterCount per station
    return {"turnout": {"voters": voters}, "name": arg, "tested_on": "Latvia, Saeima, 1 October 2022, by polling station (iecirknis)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": grp, "style": style, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
