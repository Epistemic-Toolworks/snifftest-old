"""Latvia, Saeima election of 6 October 2018 and European Parliament election of 8 June 2024, by polling station (velesanu iecirknis).
arg: folder name (lv-nat-2018-10-06, lv-nat-2024-06-08). Source: Centralā velēšanu komisija (CVK) open data on data.gov.lv, CC0 1.0 (portal's licence field).
(lv.py, not edited, reads only the 2022 layout.)
2018 (dataset "13.Saeimas vēlēšanas"): results.json = {"Results": [...]}, one entry per area: Location (Type 0 root "Centrs", 1 electoral district (5), 2 municipality/city/
abroad group (120), 3 polling station (1,078); Id, ParentId, Code, Name), ValidMarkCount, and CandidateLists = per list ValidMarkCount.Count (votes for the list).
candidatelists.json gives per list the districts it stood in (Regions = district Ids); a list not standing in a station's district is NaN there.
Poll = a Type 3 entry (id = Location.Code). Dropped (totals): the 126 entries of Type 0, 1, 2. Stations abroad are kept as polls (district Rīga, as in 2022).
Style = electoral district (5; lists differ by district). Type of poll: no column, so by README rule 5 the type is the style; a style under 150 polls is "other types".
2024 (dataset "epv2024"): allresults-20240614105815_fixed_all_departments.json = a tree (childs) Centrs(0) > district(1, 5) > municipality/abroad(2, 44) > polling station(3, 999),
every node with departmentStats (voted, envelopeGood, paperGood, partiesStats = per list paperGood = ballot papers for the list, i.e. the list's votes; the file also has
per-candidate marks, not read). Poll = a Type 3 node (id = DepartmentNumber; the 4-digit 1xxx numbers are stations abroad). Dropped (totals): the 50 nodes of Type 0, 1, 2.
One national ballot (16 lists): style "all", type "all". Municipality = the Type 2 parent.
Options = the lists in the file's order (2018: Number 1..16; 2024: npk 1..16). Blank and invalid envelopes are not options. Kind = lists. ref = None.
facts: sums over polls compared with the root node/entry (national) and with every district and municipality node/entry."""
import json
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg="lv-nat-2018-10-06"):
    return {"lv-nat-2018-10-06": _r2018, "lv-nat-2024-06-08": _r2024}[arg](Path(root) / arg, arg)


def _r2018(b, arg):
    R = json.load(open(b / "results.json"))["Results"]
    cl = sorted(json.load(open(b / "candidatelists.json"))["CandidateLists"], key=lambda c: c["Number"])
    loc = {x["Location"]["Id"]: x["Location"] for x in R}
    lid = [c["Id"] for c in cl]
    opts = [c["Name"] for c in cl]
    reg = {c["Id"]: set(c["Regions"]) for c in cl}
    polls = [x for x in R if x["Location"]["Type"] == 3]
    V = np.full((len(polls), len(lid)), np.nan)
    ids, muni, style = [], [], []
    for r, x in enumerate(polls):
        L = x["Location"]
        par = loc[L["ParentId"]]
        dist = loc[par["ParentId"]]
        ids.append(L["Code"]); muni.append(par["Name"]); style.append(dist["Name"])
        votes = {c["Id"]: c["ValidMarkCount"]["Count"] for c in x["CandidateLists"]}
        for j, i in enumerate(lid):
            if dist["Id"] in reg[i]:
                V[r, j] = votes.get(i, 0)
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    root_e = [x for x in R if x["Location"]["Type"] == 0][0]
    pub = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in root_e["CandidateLists"]}[i] for i in lid], float)
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, pub) if m != p}
    bad = {1: 0, 2: 0}
    for lvl in (1, 2):
        for e in R:
            if e["Location"]["Type"] != lvl:
                continue
            sel = [k for k, x in enumerate(polls) if (loc[loc[x["Location"]["ParentId"]]["ParentId"]]["Id"] if lvl == 1 else x["Location"]["ParentId"]) == e["Location"]["Id"]]
            pv = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in e["CandidateLists"]}.get(i, 0) for i in lid], float)
            if not np.array_equal(np.nansum(V[sel], axis=0), pv):
                bad[lvl] += 1
    ok_station = sum(1 for x in polls if sum(c["ValidMarkCount"]["Count"] for c in x["CandidateLists"]) != x["ValidMarkCount"]["Count"])
    facts = {"entries_in_file": len(R), "polls": len(polls), "dropped_total_entries": len(R) - len(polls), "options_sum": float(np.nansum(V)),
             "publisher_national_valid_marks": float(root_e["ValidMarkCount"]["Count"]), "lists_differing_from_national_entry": differ,
             "district_entries_not_matching": bad[1], "municipality_entries_not_matching": bad[2],
             "stations_whose_lists_do_not_add_to_ValidMarkCount": ok_station, "polls_abroad": int(sum(1 for m in muni if m == "Ārzemes")),
             "cells_not_on_ballot": int(np.isnan(V).sum())}
    voters = np.array([x.get("VotedVoterCount", {}).get("Count", np.nan) for x in polls], float)   # VotedVoterCount per station
    return {"turnout": {"voters": voters}, "name": arg, "tested_on": "Latvia, Saeima, 6 October 2018, by polling station (iecirknis)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": grp, "style": style, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}


def _r2024(b, arg):
    t = json.load(open(b / "allresults-20240614105815_fixed_all_departments.json"))
    nodes = []

    def walk(n, par, dist):
        nodes.append((n, par, dist))
        for c in n.get("childs", []):
            walk(c, n if n["DepartmentType"] == 2 else par, n if n["DepartmentType"] == 1 else dist)
    walk(t, None, None)
    polls = [(n, p, d) for n, p, d in nodes if n["DepartmentType"] == 3]
    names = [p["name"] for p in t["departmentStats"]["partiesStats"]]
    npk = [p["npk"] for p in t["departmentStats"]["partiesStats"]]
    V = np.full((len(polls), len(npk)), np.nan)
    ids, muni = [], []
    for r, (n, p, d) in enumerate(polls):
        ids.append(str(n["DepartmentNumber"])); muni.append(p["Name"] if p else "?")
        v = {q["npk"]: q["paperGood"] for q in n["departmentStats"]["partiesStats"]}
        for j, k in enumerate(npk):
            V[r, j] = v.get(k, np.nan)
    pub = np.array([p["paperGood"] for p in t["departmentStats"]["partiesStats"]], float)
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(q)) for o, m, q in zip(names, mine, pub) if m != q}
    bad = 0
    for n, p, d in nodes:
        if n["DepartmentType"] in (1, 2):
            sel = [k for k, (x, px, dx) in enumerate(polls) if (dx is n if n["DepartmentType"] == 1 else px is n)]
            pv = np.array([q["paperGood"] for q in n["departmentStats"]["partiesStats"]], float)
            if not np.array_equal(np.nansum(V[sel], axis=0), pv):
                bad += 1
    facts = {"nodes_in_file": len(nodes), "polls": len(polls), "dropped_total_nodes": len(nodes) - len(polls), "options_sum": float(np.nansum(V)),
             "publisher_national_paperGood": float(t["departmentStats"]["paperGood"]), "lists_differing_from_national_node": differ,
             "district_or_municipality_nodes_not_matching": bad,
             "stations_whose_lists_do_not_add_to_paperGood": sum(1 for n, p, d in polls if sum(q["paperGood"] for q in n["departmentStats"]["partiesStats"]) != n["departmentStats"]["paperGood"]),
             "polls_abroad": int(sum(1 for m in muni if m == "Ārzemes")), "polls_with_no_municipality_parent": int(sum(1 for m in muni if m == "?"))}
    n = len(polls)
    voters = np.array([(n["departmentStats"].get("voted") if n["departmentStats"].get("voted") is not None else np.nan) for n, p, d in polls], float)   # departmentStats.voted per station
    return {"turnout": {"voters": voters}, "name": arg, "tested_on": "Latvia, European Parliament, 8 June 2024, by polling station (iecirknis)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": ["all"] * n, "style": ["all"] * n, "contests": {"lists": {"opts": names, "V": V, "ref": None}}, "facts": facts}
