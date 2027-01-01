"""Estonia, local council elections (kohaliku omavalitsuse volikogu valimised) of 17 October 2021 and 19 October 2025, by polling division (jaoskond).
arg: folder name (ee-muni-2021-10-17, ee-muni-2025-10-19). Source: State Electoral Office open data (opendata.valimised.ee, directories KOV_2021 / KOV_2025).
(ee.py and ee_b.py, not edited, read the Riigikogu and European Parliament files, which have another layout.)
Files read: DETAILED_RESULT_PARISH_<ehak>.xml (one per local government, namespace .../detailed-voting-result/municipality/kov/v1/; Tallinn is one file with 8 electoral
districts) and, for the publisher's own totals, RESULTS.xml (election-result/kov/v2: per local government the votes of every list, and statistics/votes = valid votes).
In a parish file: electionResult > districts > district (an electoral district inside the municipality; numbered) > voteDistributionByParties > party (a list: party, electoral
alliance or 'Üksikkandidaadid' = independent candidates as one option) > votesDistributionRow of cells: R = all votes of the list in the district, P = paper votes,
E = electronic votes, J<n> = paper votes in polling division n of the municipality, VPR = paper votes cast in divisions outside the district (published as one column per district).
R = P + E and P = sum of J + VPR (both checked, counted in facts). Candidate rows (personal votes) are ignored; the list row is the sum of its candidates.
Poll = one J column (id "<ehak>|J<n>"), one E column per district (id "<ehak>|<district>|E": e-votes, published per district not per division) and one VPR column per district
(id "<ehak>|<district>|VPR"). Dropped (totals): the R and P cells, the district's own total row (votesDistributionRow directly under district), the municipality's
partyVotesAndMandatesRows (H = list total; its \"Kokku\" row = all lists, checked against the sum). No rows are void or merged.
Options = the lists as named, in order of first appearance over the sorted files; NaN where a list has no row in that district (not on that ballot).
Municipality = the ehak code of the file (the file has no name). Style = municipality + electoral district ("<ehak>|<district>": the lists and candidates differ by district).
Type of poll: no column except the cell class (J, E, VPR); with many styles README rule 5 sets the type to the style (not pooled here; sweep.py pools types under 150 polls, as se_b.py).
Kind = lists. ref = None.
facts: sums over polls compared with H (list totals in each municipality file, partyVotesAndMandatesRows), validVotedCount, and RESULTS.xml (statistics votes and each list's votes
for the municipality)."""
import glob
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np


def _t(e):
    return re.sub(r"\{.*\}", "", e.tag)


def _kid(e, name):
    return [x for x in e if _t(x) == name][0]


def _row(r):
    return {c[0].text: int(c[1].text) for c in r}


def read(root, arg="ee-muni-2025-10-19"):
    b = Path(root) / arg
    order, recs, bounds = [], [], {}
    p_bad = r_bad = h_bad = valid_bad = 0
    n_files = 0
    nd = 0
    for fn in sorted(glob.glob(str(b / "DETAILED_RESULT_PARISH_*.xml"))):
        n_files += 1
        ehak = re.search(r"PARISH_(\d+)\.xml", fn).group(1)
        rt = ET.parse(fn).getroot()
        er = [x for x in rt.iter() if _t(x) == "electionResult"][0]
        H = {}
        for r in _kid(er, "partyVotesAndMandatesRows"):
            nm = _kid(r, "name").text
            for c in _kid(r, "votesAndMandatesRows"):
                if c[0].text == "H":
                    H[nm] = int(c[1].text)
        kokku = H.pop("Kokku", None)
        S = {}
        for d in _kid(er, "districts"):
            nd += 1
            dn = _kid(d, "districtNumber").text
            cells = {}
            for p in _kid(_kid(d, "voteDistributionByParties"), "party") if False else _kid(d, "voteDistributionByParties"):
                pn = _kid(p, "name").text
                if pn not in order:
                    order.append(pn)
                row = _row(_kid(p, "votesDistributionRow"))
                cells[pn] = row
                js = sum(v for k, v in row.items() if re.fullmatch(r"J\d+", k)) + row.get("VPR", 0)
                if js != row["P"]:
                    p_bad += 1
                if row["R"] != row["P"] + row["E"]:
                    r_bad += 1
                S[pn] = S.get(pn, 0) + row["R"]
            cols = list(next(iter(cells.values())))
            for c in cols:
                if re.fullmatch(r"J\d+", c):
                    rid, typ = f"{ehak}|{c}", "J"
                elif c in ("E", "VPR"):
                    rid, typ = f"{ehak}|{dn}|{c}", c
                else:
                    continue
                recs.append((rid, ehak, f"{ehak}|{dn}", typ, {pn: cc.get(c) for pn, cc in cells.items()}))
        if S != H or kokku != sum(S.values()):
            h_bad += 1
        vv = int(_kid(er, "validVotedCount").text)
        bounds[ehak] = (S, vv)
        if vv != sum(S.values()):
            valid_bad += 1
    col = {n: i for i, n in enumerate(order)}
    V = np.full((len(recs), len(order)), np.nan)
    for r, rec in enumerate(recs):
        for pn, v in rec[4].items():
            if v is not None:
                V[r, col[pn]] = v
    ids = [r[0] for r in recs]
    muni = [r[1] for r in recs]
    style = [r[2] for r in recs]
    grp = list(style)   # type = style (rule 5); sweep.py pools types under 150 polls into "other types", so every type here lies inside one style
    # publisher's RESULTS.xml, per municipality
    res = ET.parse(b / "RESULTS.xml").getroot()
    mine_m = {}
    mm = np.array(muni)
    for m in set(muni):
        sel = mm == m
        mine_m[m] = dict(zip(order, np.nansum(V[sel], axis=0)))
    stat_bad, party_bad, units_cmp, parties_cmp, no_unit = [], 0, 0, 0, []
    for u in [x for x in res.iter() if _t(x) == "resultsInAdminUnit"]:
        code = _kid(_kid(u, "adminUnit"), "code").text
        if code not in mine_m:
            continue
        units_cmp += 1
        sv = int(_kid(_kid(u, "statistics"), "votes").text)
        if sv != sum(mine_m[code].values()):
            stat_bad.append((code, sv, sum(mine_m[code].values())))
        vm = _kid(u, "votesAndMandates")
        for e in vm:
            if _t(e) in ("party", "electionCoalition", "independentCandidates"):
                nm = [x.text for x in e if _t(x) == "name"]
                nm = nm[0] if nm else "Üksikkandidaadid"
                v = int(_kid(e, "votes").text)
                parties_cmp += 1
                if mine_m[code].get(nm) != v:
                    party_bad += 1
    facts = {"parish_files": n_files, "electoral_districts": nd, "polls": len(ids), "j_polls": sum(r[3] == "J" for r in recs),
             "e_polls_per_district": sum(r[3] == "E" for r in recs), "vpr_polls_per_district": sum(r[3] == "VPR" for r in recs),
             "options": len(order), "options_sum": float(np.nansum(V)), "cells_not_on_ballot": int(np.isnan(V).sum()),
             "list_rows_where_P_not_sum_of_J_plus_VPR": p_bad, "list_rows_where_R_not_P_plus_E": r_bad,
             "municipalities_where_polls_differ_from_H_list_totals": h_bad,
             "municipalities_where_validVotedCount_differs_from_sum_of_lists": valid_bad,
             "RESULTS_xml_units_compared": units_cmp, "RESULTS_xml_units_with_different_valid_votes": stat_bad,
             "RESULTS_xml_list_figures_compared": parties_cmp, "RESULTS_xml_list_figures_differing": party_bad,
             "rows_dropped": "R and P cells, district total row, H list totals; no polls dropped",
             "unopposed_races_left_out": []}
    return {"name": arg, "tested_on": "Estonia, local councils, " + arg[-10:] + ", by polling division (jaoskond), e-votes and out-of-district votes per electoral district",
            "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style, "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}
