"""Estonia, European Parliament election of 9 June 2024, by polling division (jaoskond), plus e-votes per municipality and votes from abroad. arg: folder name (ee-nat-2024-06-09).
Source: the State Electoral Office's open data (opendata.valimised.ee, directory EP_2024). (ee.py, not edited, reads the 2023 Riigikogu files; this one differs in having one national
electoral district and an extra national "abroad" column.) Files read: VOTING_RESULT_IN_PARISH_<ehak>.xml (86 files, one per local government; Tallinn split into 8 city districts;
namespace .../detailed-voting-result/municipality/ep_rk/v1/) and, for the publisher's own totals, VOTING_RESULT_IN_COUNTIES.xml (national table stateVotesDistributionByType:
per party "Hääli kokku", "Jaoskonna hääled" (paper), "E-hääled", "Hääled välisriigist" (abroad); and per county, per party, one figure per municipality) and RESULTS.xml (valid votes 367,975).
In a parish file every <party> (9 lists and "Üksikkandidaadid", independent candidates, as one option) has a votesDistributionRow: K = all votes in the municipality, P = paper votes,
E = electronic votes, J1..Jn = paper votes in divisions 1..n (P = sum of J, K = P + E). The estonian EP ballot is for persons; party rows are the sum of their candidates' votes; candidate rows are ignored.
Poll = one J column (id "<ehak>|J<n>", a polling division), the E column (id "<ehak>|E": the municipality's electronic votes, one unit per municipality) or the one national "abroad" column
(id "abroad": votes cast at polling stations abroad, published only as a national party row; 510 votes). Dropped (totals): the K and P cells and the totalRows ("Kehtivaid hääli kokku",
"Osalejaid kokku", "Valijaid kokku"), and the national total columns.
Options = the 10 as the file orders them by first appearance; a party with no row in a parish file would be NaN (not on that ballot), but all 10 are in every file (counted in facts).
Municipality = the parish/city-district file (adminUnitName). Style = "all" (one national constituency). Type of poll (grp) = the file's own cell letter class: "J" (paper division),
"E" (electronic), "abroad". Kind = lists. ref = None.
Left out and counted in facts: the e-votes (2,458) that are in the national E-hääled but in no municipality file.
facts: sums over polls compared with the national row (Hääli kokku, Jaoskonna hääled, E-hääled, Hääled välisriigist) and with K, P (= sum of J), E per party and municipality."""
import glob
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np


def _t(e):
    return re.sub(r"\{.*\}", "", e.tag)


def _row(party_or_row):
    return {c[0].text: int(c[1].text) for c in party_or_row}


def read(root, arg="ee-nat-2024-06-09"):
    b = Path(root) / arg
    order, recs, part = [], [], {}
    k_bad = p_bad = 0
    missing = 0
    for fn in sorted(glob.glob(str(b / "VOTING_RESULT_IN_PARISH_*.xml"))):
        rt = ET.parse(fn).getroot()
        vr = [x for x in rt.iter() if _t(x) == "votingResult"][0]
        name = [x.text for x in vr if _t(x) == "adminUnitName"][0]
        ehak = [x.text for x in vr if _t(x) == "ehakCode"][0]
        cells = {}
        for p in [x for x in vr.iter() if _t(x) == "party"]:
            pn = [x.text for x in p if _t(x) == "partyName"][0]
            if pn not in order:
                order.append(pn)
            row = [x for x in p if _t(x) == "votesDistributionRow"][0]
            cells[pn] = _row(row)
        missing += len(order) - len(cells) if False else 0
        for pn, c in cells.items():
            js = sum(v for k, v in c.items() if re.fullmatch(r"J\d+", k))
            if c["P"] != js:
                p_bad += 1
            if c["K"] != c["P"] + c.get("E", 0):
                k_bad += 1
        cols = [c for c in next(iter(cells.values())) if c == "E" or re.fullmatch(r"J\d+", c)]
        for tr in [x for x in vr.iter() if _t(x) == "totalRow"]:   # "Osalejaid kokku (kehtivad + kehtetud)" = participants, valid + invalid, per J / E column
            if [y.text for y in tr if _t(y) == "rowName"][0].startswith("Osalejaid"):
                for cc in [y for y in tr if _t(y) == "votesDistributionRow"][0]:
                    part[f"{ehak}|{cc[0].text}"] = int(cc[1].text)
        for c in cols:
            recs.append((f"{ehak}|{c}", name, "E" if c == "E" else "J", {pn: cc.get(c) for pn, cc in cells.items()}))
    col = {n: i for i, n in enumerate(order)}
    V = np.full((len(recs), len(order)), np.nan)
    for r, rec in enumerate(recs):
        for pn, v in rec[3].items():
            if v is not None:
                V[r, col[pn]] = v
    n_parish_polls = len(recs)
    cr = ET.parse(b / "VOTING_RESULT_IN_COUNTIES.xml").getroot()
    sv = [x for x in cr.iter() if _t(x) == "stateVotesDistributionByType"][0]
    nat = {}
    for p in [x for x in [y for y in sv if _t(y) == "stateVotesDistributionByParties"][0] if _t(x) == "party"]:
        pn = [x.text for x in p if _t(x) == "partyName"][0]
        tr = [x for x in p if _t(x) == "totalRow"][0]
        nat[pn] = {c[0].text: int(c[1].text) for c in [y for y in tr if _t(y) == "votesDistributionRow"][0]}
    abroad = np.full(len(order), np.nan)
    for pn, d in nat.items():
        abroad[col[pn]] = d["Hääled välisriigist"]
    V = np.vstack([V, abroad])
    recs.append(("abroad", "abroad (national column)", "abroad", {}))
    ids = [r[0] for r in recs]
    muni = [r[1] for r in recs]
    grp = [r[2] if r[2] != "abroad" else "abroad" for r in recs]
    n = len(recs)
    mine = dict(zip(order, np.nansum(V, axis=0)))
    differ_total = {k: (float(mine[k]), d["Hääli kokku"]) for k, d in nat.items() if mine[k] != d["Hääli kokku"]}
    paper = {k: float(np.nansum(V[[i for i, r in enumerate(recs) if r[2] == "J"], col[k]])) for k in order}
    differ_paper = {k: (paper[k], d["Jaoskonna hääled"]) for k, d in nat.items() if paper[k] != d["Jaoskonna hääled"]}
    ev = {k: float(np.nansum(V[[i for i, r in enumerate(recs) if r[2] == "E"], col[k]])) for k in order}
    differ_e = {k: (ev[k], d["E-hääled"]) for k, d in nat.items() if ev[k] != d["E-hääled"]}
    res = ET.parse(b / "RESULTS.xml").getroot()
    valid = int([x for x in res.iter() if _t(x) == "votes"][0].text)
    facts = {"parish_files": len(glob.glob(str(b / "VOTING_RESULT_IN_PARISH_*.xml"))), "polls": n, "paper_division_polls": sum(r[2] == "J" for r in recs),
             "e_vote_polls": sum(r[2] == "E" for r in recs), "abroad_polls": 1, "options_sum": float(np.nansum(V)), "publisher_valid_votes_RESULTS_xml": float(valid),
             "options_differing_from_national_Hääli_kokku": differ_total, "options_differing_from_national_paper_column": differ_paper,
             "options_differing_from_national_E_column": differ_e, "party_rows_where_P_not_sum_of_J": p_bad, "party_rows_where_K_not_P_plus_E": k_bad,
             "cells_not_on_ballot": int(np.isnan(V).sum()),
             "e_votes_in_national_row_but_in_no_municipality_file": float(sum(d["E-hääled"] for d in nat.values()) - sum(ev.values())),
             "gap_to_national_valid_votes": float(valid - np.nansum(V)),
             "note": "the whole gap to the publisher's valid votes is e-votes that no parish file carries (national E-hääled minus the sum of the municipal E cells; e-votes of voters abroad); "
                     "not added as a poll because it is a remainder worked out by subtraction, not a unit the publisher gives (same treatment as ee.py's 'abroad-e')"}
    voters = np.array([part.get(i, np.nan) for i in ids], float)   # NaN for the national "abroad" column
    return {"turnout": {"voters": voters}, "name": arg, "tested_on": "Estonia, European Parliament, 9 June 2024, by polling division (jaoskond), e-votes per municipality, votes abroad", "kind": "lists",
            "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}
