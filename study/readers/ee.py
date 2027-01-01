"""Estonia, Riigikogu election of 5 March 2023, by polling division (jaoskond), plus e-votes per municipality. arg: folder name (ee-nat-2023-03-05).
Source: the State Electoral Office's open data (opendata.valimised.ee, directory RK_2023). Files read: VOTING_RESULT_IN_PARISH_<ehak>.xml (86 files, one per
local government; Tallinn is split into its 8 city districts; XML namespace .../detailed-voting-result/municipality/ep_rk/v1/) and, for the publisher's own totals,
RESULTS.xml (national party votes, first <electionResult>), VOTING_RESULT_IN_COUNTIES.xml (12 electoral districts and the municipalities in each) and
POLLING_STATION_LOCATIONS_et.csv (municipality name -> electoral district).
In a parish file every <party> has a <votesDistributionRow> of cells: K = all votes of that party in the municipality, P = paper votes, E = electronic votes,
J1..Jn = paper votes in polling divisions 1..n of the municipality (P = sum of J, K = P + E). Party rows only; candidate rows (personal votes) are ignored.
Poll = one J cell column (id "<ehak>|J<n>", a polling division) or the E column (id "<ehak>|E": the municipality's electronic votes, which the publisher gives as one
unit per municipality, not by division). Dropped (totals): the K and P cells, and the totalRows ("Kehtivaid haali kokku", "Osalejaid kokku", "Valijaid kokku").
The parish files do not hold every vote: 23,096 valid votes sit only in VOTING_RESULT_IN_COUNTIES.xml, whose party rows (totalRow "Nimekiri kokku") give per electoral
district: "Ringkond kokku" (district total), one figure per municipality, "Valjaspoolt ringkonda haaled" (votes cast outside the district), "Haaled valisriigist"
(votes cast abroad) and "E-haaled" (all e-votes, memo). Three extra polls per district are added from it: "<district>|outside" and "<district>|abroad" (published
columns, taken as they are) and "<district>|abroad-e" = E-haaled minus the sum of the district's municipal E cells (e-votes of voters abroad; DERIVED by one
subtraction, equal to the publisher's 'Valisriigis elektrooniliselt' 824-type figure in the participation table; checked in facts). With them the polls add up to
the district totals ("Ringkond kokku") and the national totals. Type: outside / abroad / abroad-e polls are their own units (own id suffix).
Options = the 9 parties plus "Uksikkandidaadid" (independent candidates, as a list option; they are on the ballot in 59 municipalities' districts only), in the
file's order of first appearance; NaN where a party has no row in that municipality (not on that district's ballot; EUVP is in 61 of 86 files).
Municipality = the parish/city-district file (adminUnitName). Style = electoral district (valimisringkond, 12; lists differ by district), taken from the
municipality's row in POLLING_STATION_LOCATIONS (column 'Valimisringkond nr N'). Type of poll: the file's own letters are J (paper division) and E (electronic);
with several styles README rule 5 sets the type to the style, so grp = district (a district under 150 polls is "other types": all of them are, except maybe
Tallinn/Harju). The J/E distinction is kept in the id only. Kind = lists. ref = None.
facts: sums over polls compared with RESULTS.xml (national party votes) and with K, P (= sum of J), E per party and municipality."""
import csv
import glob
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd


def _t(e):
    return re.sub(r"\{.*\}", "", e.tag)


def read(root, arg=None):
    arg = arg or "ee-nat-2023-03-05"
    b = Path(root) / arg
    dist = {}
    with open(b / "POLLING_STATION_LOCATIONS_et.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            m = re.search(r"nr (\d+)", r["Valimisringkond"])
            if m:
                dist[r["KOV või linnaosa"].strip()] = m.group(1)
    order, recs, part = [], [], {}
    k_bad = p_bad = 0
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
            cells[pn] = {c[0].text: int(c[1].text) for c in row}
        for pn, c in cells.items():
            js = sum(v for k, v in c.items() if re.fullmatch(r"J\d+", k))
            if c["P"] != js:
                p_bad += 1
            if c["K"] != c["P"] + c.get("E", 0):
                k_bad += 1
        cols = list(next(iter(cells.values())))
        cols = [c for c in cols if c == "E" or re.fullmatch(r"J\d+", c)]
        for tr in [x for x in vr.iter() if _t(x) == "totalRow"]:   # "Osalejaid kokku (kehtivad + kehtetud)" = participants, valid + invalid, per J / E column
            if [y.text for y in tr if _t(y) == "rowName"][0].startswith("Osalejaid"):
                for cc in [y for y in tr if _t(y) == "votesDistributionRow"][0]:
                    part[f"{ehak}|{cc[0].text}"] = int(cc[1].text)
        for c in cols:
            recs.append((f"{ehak}|{c}", name, ehak, c, {pn: cc.get(c) for pn, cc in cells.items()}))
    V = np.full((len(recs), len(order)), np.nan)
    col = {n: i for i, n in enumerate(order)}
    for r, rec in enumerate(recs):
        for pn, v in rec[4].items():
            if v is not None:
                V[r, col[pn]] = v
    nodist = sorted({r[1] for r in recs if r[1] not in dist})
    style = ["Valimisringkond " + dist.get(r[1], "?") for r in recs]
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    # district-level residual polls from VOTING_RESULT_IN_COUNTIES.xml
    cr = ET.parse(b / "VOTING_RESULT_IN_COUNTIES.xml").getroot()
    ex_bad = 0
    for d in [x for x in cr.iter() if _t(x) == "district"]:
        dn = [x for x in d if _t(x) == "districtNumber"][0].text
        munis = [r for r in {(r[1], r[2]) for r in recs} if dist.get(r[0]) == dn]
        sty = "Valimisringkond " + dn
        vp = [x for x in d if _t(x) == "votesDistributionByParties"][0]
        extra = {"outside": {}, "abroad": {}, "abroad-e": {}}
        for pa in vp:
            pn = [x.text for x in pa if _t(x) == "partyName"][0]
            tr = [x for x in pa.iter() if _t(x) == "totalRow" and [y for y in x if _t(y) == "rowName"][0].text == "Nimekiri kokku"][0]
            cells = {c[0].text: int(c[1].text) for c in [y for y in tr if _t(y) == "votesDistributionRow"][0]}
            if pn not in col:
                order.append(pn); col[pn] = len(order) - 1
                V = np.hstack([V, np.full((V.shape[0], 1), np.nan)])
            esum = sum(v for r in recs if r[3] == "E" and dist.get(r[1]) == dn for pn2, v in r[4].items() if pn2 == pn and v is not None)
            ksum = sum(v for r in recs if dist.get(r[1]) == dn for pn2, v in r[4].items() if pn2 == pn and v is not None)
            extra["outside"][pn] = cells["Väljaspoolt ringkonda hääled"]
            extra["abroad"][pn] = cells["Hääled välisriigist"]
            extra["abroad-e"][pn] = cells["E-hääled"] - esum
            if cells["Ringkond kokku"] != ksum + sum(extra[k][pn] for k in extra):
                ex_bad += 1
        left_out_e = left_out_e + sum(extra["abroad-e"].values()) if "left_out_e" in dir() else sum(extra["abroad-e"].values())
        for k, dd in extra.items():
            if k == "abroad-e":      # a remainder worked out by subtraction, not a unit the publisher gives: left out and counted
                continue
            row = np.full(V.shape[1], np.nan)
            for pn, v in dd.items():
                row[col[pn]] = v
            V = np.vstack([V, row])
            recs.append((f"d{dn}|{k}", f"district {dn} ({k})", "d" + dn, k, {}))
            dist["district %s (%s)" % (dn, k)] = dn
    style = ["Valimisringkond " + dist.get(r[1], "?") for r in recs]
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    res = ET.parse(b / "RESULTS.xml").getroot()
    ner = [x for x in res.iter() if _t(x) == "electionResult"][0]
    pub = {}
    for p in [x for x in ner.iter() if _t(x) == "party"][:9]:
        pub[p[0].text] = int(p[2].text)
    ind = [x for x in ner.iter() if _t(x) == "independentCandidates"]
    if ind:
        pub["Üksikkandidaadid"] = int(ind[0][0].text)
    nat_valid = int([x for x in ner.iter() if _t(x) == "votes"][0].text)
    mine = dict(zip(order, np.nansum(V, axis=0)))
    differ = {k: (float(mine.get(k, 0)), v) for k, v in pub.items() if mine.get(k) != v}
    ng = sum(1 for r in recs if r[3] == "E")
    ne = sum(1 for r in recs if r[3] in ("outside", "abroad", "abroad-e"))
    facts = {"parish_files": len({r[2] for r in recs if not r[2].startswith("d")}), "polls": len(recs), "paper_division_polls": len(recs) - ng - ne, "e_vote_polls": ng,
             "options_sum": float(np.nansum(V)), "publisher_valid_votes_RESULTS_xml": float(nat_valid),
             "options_differing_from_RESULTS_xml": differ, "party_rows_where_P_not_sum_of_J": p_bad, "party_rows_where_K_not_P_plus_E": k_bad,
             "municipalities_without_district_in_locations_csv": nodist, "extra_district_polls": ne,
             "e_votes_from_abroad_left_out(not published as a unit; district e-votes minus municipal e-vote cells)": float(left_out_e),
             "district_party_rows_where_total_not_equal_municipalities_plus_extras": ex_bad}
    voters = np.array([part.get(r[0], np.nan) for r in recs], float)   # NaN for the district-level outside / abroad polls
    return {"turnout": {"voters": voters}, "name": arg, "tested_on": "Estonia, Riigikogu, 5 March 2023, by polling division (jaoskond) and municipal e-vote unit", "kind": "lists",
            "ids": [r[0] for r in recs], "muni": [r[1] for r in recs], "grp": grp, "style": style,
            "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}
