"""City of Brampton general election of 22 Oct 2018, mayor, by voting location, from the City's open data (geohub.brampton.ca, item
"Elections 2018 - Candidate Votes", ArcGIS item id ba6c43b7c6814f3a8b2f5ad1c52a160b). The item is a public feature service
(https://services3.arcgis.com/rl7ACuZkiFsmDA2g/arcgis/rest/services/2018_Election_Results/FeatureServer/0), the data the portal itself
publishes under the item (there is no file download button on it); read in five pages of 2,000 rows (brampton_2018_page_<offset>.json,
JSON as the service returned them, ordered by FID). arg: the data folder's name (ca-on-brampton-2018-10-22).
Layout: long format, one row per voting location x contest x candidate: Office, Candidate_Name, Voting_Location_ID, Voting_Location_Name,
  Number_of_Votes, FID. 8,362 rows in all, 1,183 of them in the Office "Mayor"; no total rows.
Poll (rule 1) = a Voting_Location_ID with a Mayor row (169; the id and the id+name pair are one-to-one). The ID's own prefix tells advance
  locations ("AV..": AVC, AVD, AVE, AVG, AVJ, AVS) from election-day locations ("VD...": VD0.., VD1..). Dropped as totals: none.
  LEFT OUT: the other contests (councillors by ward pair, regional councillors, school trustees): their candidates differ by ward.
Options (rule 2): the mayor candidates as named, in the order of first appearance in the file. No blank/rejected row exists.
Municipality (rule 3): the file has no area between a voting location and the city: "Brampton". Ballot style "all". Type of poll = "advance"
  or "election day" from the ID prefix; a type with under 150 polls is written "other types" (rule 5).
This is a small table (169 locations). The publisher's own totals for the vote are not in the data (the item points to a PDF on brampton.ca,
  which was not fetched): sums are not compared with any publisher figure.
Kind lists. ref None."""
import json
from pathlib import Path

import numpy as np


def read(root, arg="ca-on-brampton-2018-10-22"):
    arg = arg or "ca-on-brampton-2018-10-22"
    base = Path(root) / arg
    rows = []
    for p in sorted(base.glob("brampton_2018_page_*.json"), key=lambda q: int(q.stem.rsplit("_", 1)[1])):
        rows += [f["attributes"] for f in json.load(open(p))["features"]]
    mayor = [r for r in rows if r["Office"].strip() == "Mayor"]
    ids = list(dict.fromkeys(r["Voting_Location_ID"].strip() for r in mayor)); pos = {p: i for i, p in enumerate(ids)}
    opts = list(dict.fromkeys(r["Candidate_Name"].strip() for r in mayor)); cp = {o: i for i, o in enumerate(opts)}
    n = len(ids); M = np.full((n, len(opts)), np.nan); nulls = 0
    for r in mayor:
        i, j = pos[r["Voting_Location_ID"].strip()], cp[r["Candidate_Name"].strip()]
        assert np.isnan(M[i, j]), "a candidate repeats at one location"
        if r["Number_of_Votes"] is None: nulls += 1
        M[i, j] = r["Number_of_Votes"] or 0
    typ = ["advance" if p.startswith("AV") else "election day" for p in ids]
    tc = {t: typ.count(t) for t in set(typ)}
    grp = [t if tc[t] >= 150 else "other types" for t in typ]
    facts = {"rows_in_file": len(rows), "mayor_rows": len(mayor), "rows_dropped_as_totals": 0, "polls": n, "candidates": len(opts),
             "valid_votes": int(np.nansum(M)), "blank_count_cells": nulls, "cells_not_on_ballot": int(np.isnan(M).sum()), "polls_by_type": tc,
             "offices_in_file": len({r["Office"] for r in rows}), "publisher_totals": "none in the data; sums not compared with any publisher figure"}
    return {"name": arg, "tested_on": "Brampton, general election, 22 Oct 2018, mayor, by voting location", "kind": "lists", "ids": ids,
            "muni": ["Brampton"] * n, "grp": grp, "style": ["all"] * n, "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
