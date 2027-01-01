"""Latvia, European Parliament election of 25 May 2019 and 12th Saeima election of 4 October 2014, by polling station (velesanu iecirknis).
arg: folder name (lv-nat-2019-05-25, lv-nat-2014-10-04). Source: Centralā vēlēšanu komisija (CVK) open data on data.gov.lv, CC0 1.0 (the portal's licence field).
(lv_b.py, not edited, reads the 2018 Saeima and 2024 EP files; lv.py the 2022 one.)
2019 (dataset "EIROPAS PARLAMENTA VĒLĒŠANAS 2019"): results.json = a list of areas: Location (Type 0 root, 1 district, 2 municipality/abroad group (120), 3 polling station (1,000);
Id, ParentId, Code, Name), ValidMarkCount, CandidateLists = per list ValidMarkCount.Count (votes for the list); candidatelists.json gives the lists (Number 1..n) and locations.json the
area list (not read). Poll = a Type 3 entry (id = Location.Code). Dropped (totals): the 126 entries of Type 0, 1, 2. One national ballot: style "all", type "all". A list with no
entry at a station is 0 (national ballot; counted in facts). Stations abroad are polls (their municipality is "Ārzemes" if so named in the file).
2014 (dataset "2014. gada 12.Saeimas vēlēšanu rezultāti un vēlētāju aktivitāte"): rezults.xml. PamatTabulas holds the base tables: Regioni (5 electoral districts), PilsetasUnNovadi
(120: cities, municipalities, "Ārzemes" = abroad), Iecirkni (1,054 polling stations: IecID, PilsNovID, Nr), Saraksti (13 lists) and Kandidati (each candidate's list and district, RegID).
PartijasIecirknos holds one PartIecirkni per station and list (DerVelZimes = valid marks for the list at that station); a list with no entry at a station that is in a district where it
has candidates is 0 (counted in facts), a list with no candidate in the district is NaN there (not on the ballot). Poll = an Iecirknis of PamatTabulas (id = IecID). Dropped (totals): Valsts
(national), Regioni, PartijasRegionos, PartijasPilsNov (the publisher's totals, used in facts only). Style = electoral district (lists differ by district). Type of poll: no column, so by
README rule 5 the type is the style (not pooled here; sweep.py pools types under 150 polls). Municipality = the PilsetasUnNovadi name.
Options = the lists in the file's order (2019: Number; 2014: Saraksti order). Blank and invalid envelopes are not options. Kind = lists. ref = None.
facts: sums over polls compared with the national row (Valsts / root entry) and with every district and municipality row."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np


def read(root, arg="lv-nat-2019-05-25"):
    return {"lv-nat-2019-05-25": _r2019, "lv-nat-2014-10-04": _r2014}[arg](Path(root) / arg, arg)


def _r2019(b, arg):
    R = json.load(open(b / "results.json"))
    cl = sorted(json.load(open(b / "candidatelists.json")), key=lambda c: c["Number"])
    lid = [c["Id"] for c in cl]
    opts = [c["Name"] for c in cl]
    loc = {x["Location"]["Id"]: x["Location"] for x in R}
    polls = [x for x in R if x["Location"]["Type"] == 3]
    V = np.zeros((len(polls), len(lid)))
    ids, muni, absent = [], [], 0
    for r, x in enumerate(polls):
        ids.append(x["Location"]["Code"])
        muni.append(loc[x["Location"]["ParentId"]]["Name"])
        v = {c["Id"]: c["ValidMarkCount"]["Count"] for c in x["CandidateLists"]}
        for j, i in enumerate(lid):
            if i in v:
                V[r, j] = v[i]
            else:
                absent += 1
    root_e = [x for x in R if x["Location"]["Type"] == 0][0]
    pub = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in root_e["CandidateLists"]}[i] for i in lid], float)
    mine = V.sum(axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, pub) if m != p}
    bad = {1: 0, 2: 0}
    parent = {x["Location"]["Id"]: x["Location"].get("ParentId") for x in R}
    for lvl in (1, 2):
        for e in R:
            if e["Location"]["Type"] != lvl:
                continue
            eid = e["Location"]["Id"]
            sel = [k for k, x in enumerate(polls) if (parent[parent[x["Location"]["Id"]]] if lvl == 1 else parent[x["Location"]["Id"]]) == eid]
            pv = np.array([{c["Id"]: c["ValidMarkCount"]["Count"] for c in e["CandidateLists"]}.get(i, 0) for i in lid], float)
            if not np.array_equal(V[sel].sum(axis=0), pv):
                bad[lvl] += 1
    n = len(polls)
    facts = {"entries_in_file": len(R), "polls": n, "dropped_total_entries": len(R) - n, "options_sum": float(V.sum()),
             "publisher_national_valid_marks": float(root_e["ValidMarkCount"]["Count"]), "lists_differing_from_national_entry": differ,
             "district_entries_not_matching": bad[1], "municipality_entries_not_matching": bad[2],
             "stations_whose_lists_do_not_add_to_ValidMarkCount": sum(1 for x in polls if sum(c["ValidMarkCount"]["Count"] for c in x["CandidateLists"]) != x["ValidMarkCount"]["Count"]),
             "list_cells_with_no_entry_read_as_0": absent, "polls_abroad": int(sum(1 for m in muni if m == "Ārzemes")), "unopposed_races_left_out": []}
    voters = np.array([x.get("VotedVoterCount", {}).get("Count", np.nan) for x in polls], float)   # VotedVoterCount per station
    registered = np.array([x["Location"].get("VoterCount", np.nan) for x in polls], float)   # Location.VoterCount per station
    return {"turnout": {"registered": registered, "voters": voters}, "name": arg, "tested_on": "Latvia, European Parliament, 25 May 2019, by polling station (iecirknis)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": ["all"] * n, "style": ["all"] * n, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}


def _r2014(b, arg):
    rt = ET.parse(b / "rezults.xml").getroot()
    pt = rt.find("PamatTabulas")
    reg = {e.get("RegID"): e.get("Nosaukums") for e in pt.find("Regioni")}
    pn = {e.get("PilsNovID"): (e.get("Nosaukums"), e.get("RegID")) for e in pt.find("PilsetasUnNovadi")}
    lists = [(e.get("SarID"), e.get("Nosaukums")) for e in pt.find("Saraksti")]
    sid = [s for s, _ in lists]
    opts = [nm for _, nm in lists]
    stand = {s: set() for s in sid}
    for k in pt.find("Kandidati"):
        stand[k.get("SarID")].add(k.get("RegID"))
    st = list(pt.find("Iecirkni"))
    row = {e.get("IecID"): r for r, e in enumerate(st)}
    V = np.full((len(st), len(sid)), np.nan)
    ids = [e.get("IecID") for e in st]
    muni = [pn[e.get("PilsNovID")][0] for e in st]
    style = [reg[pn[e.get("PilsNovID")][1]] for e in st]
    sreg = [pn[e.get("PilsNovID")][1] for e in st]
    for r in range(len(st)):
        for j, s in enumerate(sid):
            if sreg[r] in stand[s]:
                V[r, j] = 0.0
    on_ballot = int((~np.isnan(V)).sum())
    col = {s: j for j, s in enumerate(sid)}
    off_ballot = 0
    for e in rt.find("PartijasIecirknos"):
        r, j = row[e.get("IecID")], col[e.get("SarID")]
        if np.isnan(V[r, j]):
            off_ballot += 1
            V[r, j] = 0.0
        V[r, j] = float(e.get("DerVelZimes"))
    valsts = rt.find("Valsts")
    pub = np.array([float({e.get("SarID"): e.get("Zimes") for e in valsts.findall("Saraksts")}[s]) for s in sid])
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, pub) if m != p}
    bad_reg = bad_pn = 0
    sty = np.array(sreg)
    for e in rt.find("PartijasRegionos"):
        sel = sty == e.get("RegID")
        if np.nansum(V[sel, col[e.get("SarID")]]) != float(e.get("DerVelZimes")):
            bad_reg += 1
    pnid = np.array([e.get("PilsNovID") for e in st])
    for e in rt.find("PartijasPilsNov"):
        sel = pnid == e.get("PilsNovID")
        if np.nansum(V[sel, col[e.get("SarID")]]) != float(e.get("DerVelZimes")):
            bad_pn += 1
    n = len(st)
    facts = {"polling_stations": n, "polls": n, "options": len(opts), "options_sum": float(np.nansum(V)),
             "publisher_national_Valsts_DerVelZimes": float(valsts.get("DerVelZimes")), "lists_differing_from_Valsts_Zimes": differ,
             "PartijasRegionos_rows_not_matching": bad_reg, "PartijasPilsNov_rows_not_matching": bad_pn,
             "PartIecirkni_entries_for_a_list_with_no_candidate_in_the_district": off_ballot, "cells_on_ballot_with_no_entry_read_as_0": on_ballot - len(rt.find("PartijasIecirknos")) + off_ballot,
             "cells_not_on_ballot": int(np.isnan(V).sum()), "polls_abroad": int(sum(1 for m in muni if m == "Ārzemes")), "unopposed_races_left_out": []}
    return {"name": arg, "tested_on": "Latvia, 12th Saeima, 4 October 2014, by polling station (iecirknis)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": list(style), "style": style, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
