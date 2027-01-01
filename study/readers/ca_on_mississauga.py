"""City of Mississauga, mayor, by polling location, from the City's open data (data.mississauga.ca; the CSVs are items of the City's
ArcGIS Online organisation, fetched from the ArcGIS REST "content/items/<id>/data" address that the portal's download button uses).
arg: the data folder's name: ca-on-mississauga-2024-06-10 (the mayoral by-election of 10 June 2024, "Municipal Election - 2024
By-Election Mayor Results (By Polling Location)", 201 polling locations) or ca-on-mississauga-2014-10-27 (general election, "2014 Mayor
Results (By Polling Location)", 416 polling locations). The portal holds no other Mississauga vote at polling level (checked: the
2018, 2022 and 2026 general elections are not on it).
Layout: first column "POLLING LOCATION" / "Polling Location" (label "NNNN W name": the City's poll number, the ward, the place; some
  places are listed per advance-voting day, "Day 3", "Day 4"), then one column per mayor candidate (name in the header). No total
  row, no blank/rejected column.
Poll (rule 1) = a row, id = the label as published (unique in both files). Rows dropped: none (the files have no total rows).
Options (rule 2): the candidates as named in the header, in the file's order. Municipality (rule 3) = the ward, the second token of the label.
Ballot style "all". Type of poll "all" (no type column). Kind lists. ref None.
Totals (rule 8): 2014: the City's own summary of the same vote, item "Municipal Election - 2014 Election Results Mayor and Council
  (Summary)" (the portal's feature service, saved as 2014_summary_mayor_and_council.json in the folder): the mayor rows' Votes per
  candidate against the sum of the polling locations; candidate names are matched ignoring dots and spaces. 2024: the portal holds no
  summary or total for the by-election; sums are not compared with any publisher figure."""
import csv
import json
import re
from pathlib import Path

import numpy as np

FILES = {
    "ca-on-mississauga-2024-06-10": ("Mississauga, mayoral by-election, 10 Jun 2024, mayor, by polling location", "Municipal_Election_-_2024_By-Election_Mayor_Results_(By_Polling_Location).csv"),
    "ca-on-mississauga-2014-10-27": ("Mississauga, general election, 27 Oct 2014, mayor, by polling location", "2014_Mayor_Results.csv"),
}


def read(root, arg="ca-on-mississauga-2024-06-10"):
    arg = arg or "ca-on-mississauga-2024-06-10"
    what, fname = FILES[arg]
    base = Path(root) / arg
    with open(base / fname, newline="", encoding="utf-8-sig") as f:
        R = list(csv.reader(f))
    h = [x.strip() for x in R[0]]; opts = h[1:]
    ids, muni, rows, blanks = [], [], [], 0
    for r in R[1:]:
        if not any(x.strip() for x in r): continue
        ids.append(r[0].strip()); parts = r[0].split(); muni.append(parts[1])
        v = []
        for x in r[1:]:
            if x.strip() == "": blanks += 1; v.append(0.0)
            else: v.append(float(x))
        rows.append(v)
    n = len(ids); assert len(set(ids)) == n
    M = np.array(rows, float); assert M.shape == (n, len(opts))
    facts = {"rows_in_file": n, "rows_dropped_as_totals": 0, "polls": n, "candidates": len(opts), "valid_votes": int(M.sum()), "blank_count_cells": blanks}
    if arg.endswith("2014-10-27"):
        d = json.load(open(base / "2014_summary_mayor_and_council.json"))
        norm = lambda s: re.sub(r"[\s.]", "", s).lower()
        pub = {norm(x["attributes"]["Candidate"]): int(x["attributes"]["Votes"]) for x in d["features"] if x["attributes"]["Position"] == "Mayor"}
        diff = {o: (int(M[:, k].sum()), pub.get(norm(o))) for k, o in enumerate(opts) if M[:, k].sum() != pub.get(norm(o))}
        facts["publisher_summary_mayor_rows"] = len(pub)
        facts["candidates_where_polls_differ_from_publisher_summary (ours, theirs)"] = diff
        facts["publisher_summary_candidates_not_in_poll_file"] = [k for k in pub if k not in {norm(o) for o in opts}]
    else:
        facts["publisher_totals"] = "none on the portal; sums not compared with any publisher figure"
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
