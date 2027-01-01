"""Czechia, European Parliament 2024, Czech Statistical Office open data (volby.cz). arg: "cz-nat-2024-06-07".
Files: EP2024data20240609_csv.zip members csv/ept2.csv (one row per precinct) and csv/ept2p.csv (one row per precinct x party),
';'-delimited, UTF-8; vysledky_national_official.xml (party names and the publisher's totals).
Same layout as the Chamber of Deputies files except: file names ept2/ept2p (not pst4/pst4p) and the party column is ESTRANA (not KSTRANA).
Poll = ID_OKRSKY (unique per precinct). Rows dropped: none (ept2 all TYP_FORM=1, ept2p all TYP_FORM=2; no total rows).
Options = parties on the ballot (ESTRANA 1..), votes = POC_HLASU (party votes; the HLASY_xx columns are preference votes and are not read),
named "NN name" with the name from the official XML. A party with no row at a precinct gets 0 (one national list, all parties everywhere).
Municipality = OBEC. Ballot style "all". Type of poll "all" (no type column). Kind: lists. ref None.
facts carries the sums compared with the XML (VERIFY.txt)."""
import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg="cz-nat-2024-06-07"):
    d = Path(root) / arg
    with zipfile.ZipFile(d / "EP2024data20240609_csv.zip") as z:
        a = pd.read_csv(io.BytesIO(z.read("csv/ept2.csv")), sep=";", encoding="utf-8-sig")
        p = pd.read_csv(io.BytesIO(z.read("csv/ept2p.csv")), sep=";", encoding="utf-8-sig", usecols=["ID_OKRSKY", "TYP_FORM", "ESTRANA", "POC_HLASU"])
    assert (a.TYP_FORM == 1).all() and (p.TYP_FORM == 2).all() and a.ID_OKRSKY.is_unique
    root_x = ET.parse(d / "vysledky_national_official.xml").getroot()
    ns = {"e": "http://www.volby.cz/ep/"}
    cr = root_x.find("e:CR", ns)
    names = {int(s.attrib["ESTRANA"]): s.attrib["NAZ_STR"] for s in cr.findall("e:STRANA", ns)}
    off = {int(s.attrib["ESTRANA"]): int(s.find("e:HLASY_STRANA", ns).attrib["HLASY"]) for s in cr.findall("e:STRANA", ns)}
    w = p.pivot_table(index="ID_OKRSKY", columns="ESTRANA", values="POC_HLASU", aggfunc="sum").reindex(a.ID_OKRSKY.values).fillna(0)
    parties = sorted(names)
    w = w.reindex(columns=parties).fillna(0)
    ids = [str(i) for i in a.ID_OKRSKY.values]
    n = len(ids)
    sums = {names[k]: int(w[k].sum()) for k in parties}
    facts = {"rows_ept2": int(len(a)), "rows_ept2p": int(len(p)), "dropped_total_rows": 0, "polls": n,
             "parties_in_ept2p_not_in_xml": sorted(set(p.ESTRANA) - set(parties)),
             "valid_votes": int(a.PL_HL_CELK.sum()), "party_vote_sum": int(w.values.sum()), "electors": int(a.VOL_SEZNAM.sum()),
             "party_sums": sums, "official_party_sums": {names[k]: off[k] for k in parties}}
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": "Czechia, European Parliament, 7-8 June 2024, by precinct", "kind": "lists", "ids": ids,
            "muni": [str(x) for x in a.OBEC.values], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": [f"{k:02d} {names[k]}" for k in parties], "V": w.values.astype(float), "ref": None}},
            "facts": facts}
