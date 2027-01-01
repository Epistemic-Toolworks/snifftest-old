"""Czechia, presidential elections, Czech Statistical Office open data (volby.cz). arg: "cz-nat-2023-01-13" or "cz-nat-2018-01-12".
Files: the round-2 data zip (member csv/pet1.csv, or pet1.csv in 2018), which holds BOTH rounds stacked (column KOLO = 1 or 2),
and vysledky_official.xml (candidate names and the publisher's totals). Delimiter ';', UTF-8, one row per precinct per round.
Poll = OKRES|OBEC|OKRSEK (the file has no precinct id column). Rows dropped: none (every row is TYP_FORM=1, a precinct).
Round-1 and round-2 rows are matched on that id; polls in only one round are dropped and counted in facts.
Options = candidates HLASY_01..HLASY_20 that appear in the official XML (the others are empty columns); named "NN Surname".
Round 2 = the two finalists (the candidates with HLASY_2KOLO in the XML), ref round1; round1 = all candidates, ref None.
Municipality = OBEC (municipality or city district code). Ballot style = "all" (one national ballot).
Type of poll = "all" (no type column; precincts abroad are OBEC 999997, kept as ordinary rows).
Kind: rounds. facts carries the sums compared with the XML (see VERIFY.txt)."""
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

ZIPS = {"cz-nat-2023-01-13": "PREZ2023_data_20230128_csv_kolo2.zip", "cz-nat-2018-01-12": "PREZ2018data20180127_csv_kolo2.zip"}
WHAT = {"cz-nat-2023-01-13": "Czechia, presidential, 13-14 and 27-28 January 2023, by precinct",
        "cz-nat-2018-01-12": "Czechia, presidential, 12-13 and 26-27 January 2018, by precinct"}


def read(root, arg="cz-nat-2023-01-13"):
    d = Path(root) / arg
    with zipfile.ZipFile(d / ZIPS[arg]) as z:
        m = [n for n in z.namelist() if n.endswith("pet1.csv") and not n.startswith("csv_od")][0]
        t = pd.read_csv(io.BytesIO(z.read(m)), sep=";", encoding="utf-8-sig")
    ns = {"p": "http://www.volby.cz/prezident/"}
    cr = ET.parse(d / "vysledky_official.xml").getroot().find("p:CR", ns)
    cand = {}
    for k in cr.findall("p:KANDIDAT", ns):
        a = k.attrib
        cand[int(a["PORADOVE_CISLO"])] = (f'{int(a["PORADOVE_CISLO"]):02d} {a["PRIJMENI"]}', "HLASY_2KOLO" in a,
                                          int(a["HLASY_1KOLO"]), int(a.get("HLASY_2KOLO", 0)))
    t["id"] = t.OKRES.astype(str) + "|" + t.OBEC.astype(str) + "|" + t.OKRSEK.astype(str)
    assert (t.TYP_FORM == 1).all()
    r1, r2 = t[t.KOLO == 1].set_index("id"), t[t.KOLO == 2].set_index("id")
    assert r1.index.is_unique and r2.index.is_unique
    ids = sorted(set(r1.index) & set(r2.index))
    r1, r2 = r1.loc[ids], r2.loc[ids]
    nums = sorted(cand)
    cols = [f"HLASY_{n:02d}" for n in nums]
    fin = [n for n in nums if cand[n][1]]
    other = [c for c in t.columns if c.startswith("HLASY_") and int(c[6:]) not in cand]
    n = len(ids)
    def V(df, ns_): return df[[f"HLASY_{k:02d}" for k in ns_]].values.astype(float)
    facts = {"rows_in_file": int(len(t)), "rows_round1": int((t.KOLO == 1).sum()), "rows_round2": int((t.KOLO == 2).sum()),
             "dropped_unmatched_polls": int(len(set(r1.index) ^ set(r2.index))), "dropped_total_rows": 0, "polls": n,
             "columns_not_in_xml_sum": float(t[other].sum().sum()) if other else 0.0,
             "valid_votes_round1": int(r1.PL_HL_CELK.sum()), "valid_votes_round2": int(r2.PL_HL_CELK.sum()),
             "electors_round1": int(r1.VOL_SEZNAM.sum()), "electors_round2": int(r2.VOL_SEZNAM.sum()),
             "candidate_sums_round1": {cand[k][0]: int(r1[f"HLASY_{k:02d}"].sum()) for k in nums},
             "candidate_sums_round2": {cand[k][0]: int(r2[f"HLASY_{k:02d}"].sum()) for k in fin},
             "official_round1": {cand[k][0]: cand[k][2] for k in nums}, "official_round2": {cand[k][0]: cand[k][3] for k in fin}}
    tn = {"turnout": {rd: {"registered": r.VOL_SEZNAM.to_numpy(float), "voters": r.ODEVZ_OBAL.to_numpy(float)}
                      for rd, r in (("round1", r1), ("round2", r2))}} if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(t.columns) else {}
    return {**tn, "name": arg, "tested_on": WHAT[arg], "kind": "rounds", "ids": ids, "muni": [i.split("|")[1] for i in ids],
            "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"round2": {"opts": [cand[k][0] for k in fin], "V": V(r2, fin), "ref": "round1"},
                         "round1": {"opts": [cand[k][0] for k in nums], "V": V(r1, nums), "ref": None}},
            "facts": facts}
