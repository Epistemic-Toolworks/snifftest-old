"""Czechia, European Parliament 2004, 2009, 2014 and 2019, Czech Statistical Office open data (volby.cz, now volby.gov.cz), by precinct (okrsek).
arg: the data folder's name (FILES): cz-nat-2019-05-24, cz-nat-2014-05-23, cz-nat-2009-06-05, cz-nat-2004-06-11.
Files: EP2019data20190526_csv.zip (flat: ept2.csv one row per precinct, ept2p.csv one row per precinct x party) or EP2014 / EP2009 / EP2004_data_2023022*_csv.zip
(csv/ept2.csv, csv/ept2p.csv; csv_od/ is the same cells with commas); ';'-delimited, UTF-8. vysledky_national_official.xml (party names and the publisher's totals).
Same as cz_ep.py (2024) except the zip names and members: 2019 has TYP_FORM/OPRAVA/CHYBA columns like 2024, 2014 has none of them (and a KRAJ column).
Poll = ID_OKRSKY (unique per precinct), id "<OBEC>|<OKRSEK>" is also unique. Rows dropped: none (2019: ept2 all TYP_FORM=1, ept2p all TYP_FORM=2;
2014: the files have no summary rows). OPRAVA / CHYBA flags (2019) are counted in facts and the rows kept as published. No precinct abroad (EP voters
abroad do not vote in these years: no OBEC 999997).
Options = parties on the ballot (ESTRANA), votes = POC_HLASU (party votes; the HLASY_xx columns are preference votes and are not read), named "NN name"
from the official XML. A party with no row at a precinct gets 0 (one national list ballot).
Municipality = OBEC. Ballot style "all". Type of poll "all" (no type column). Kind: lists. ref None.
Totals: facts compares the sums with the XML's CR element: precinct count, valid votes, every party's votes."""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"cz-nat-2009-06-05": ("EP2009_data_20230223_csv.zip", "csv/", "Czechia, European Parliament, 5-6 June 2009, by precinct (okrsek)"),
         "cz-nat-2004-06-11": ("EP2004_data_20230223_csv.zip", "csv/", "Czechia, European Parliament, 11-12 June 2004, by precinct (okrsek)"),
         "cz-nat-2019-05-24": ("EP2019data20190526_csv.zip", "", "Czechia, European Parliament, 24-25 May 2019, by precinct (okrsek)"),
         "cz-nat-2014-05-23": ("EP2014_data_20230223_csv.zip", "csv/", "Czechia, European Parliament, 23-24 May 2014, by precinct (okrsek)")}
PARTY = r'<STRANA ESTRANA="(\d+)" NAZ_STR="([^"]*)"[^>]*>\s*<HLASY_STRANA\s+ESTRANA="\d+"\s+HLASY="(\d+)"'


def read(root, arg="cz-nat-2019-05-24"):
    arg = arg or "cz-nat-2019-05-24"
    data, pre, what = FILES[arg]
    d = Path(root) / arg
    with zipfile.ZipFile(d / data) as z:
        a = pd.read_csv(io.BytesIO(z.read(pre + "ept2.csv")), sep=";", encoding="utf-8-sig", low_memory=False)
        p = pd.read_csv(io.BytesIO(z.read(pre + "ept2p.csv")), sep=";", encoding="utf-8-sig", low_memory=False)
    p = p[[c for c in ("ID_OKRSKY", "TYP_FORM", "OPRAVA", "CHYBA", "ESTRANA", "POC_HLASU") if c in p.columns]]
    has_type = "TYP_FORM" in a.columns
    if has_type:
        assert (a.TYP_FORM == 1).all() and (p.TYP_FORM == 2).all()
    assert a.ID_OKRSKY.is_unique and not p.duplicated(["ID_OKRSKY", "ESTRANA"]).any()
    x = (d / "vysledky_national_official.xml").read_text(encoding="utf-8")
    cr = x[x.index("<CR>"):]
    u = re.search(r'<UCAST OKRSKY_CELKEM="(\d+)"[^>]*ZAPSANI_VOLICI="(\d+)"[^>]*PLATNE_HLASY="(\d+)"', cr)
    off = {int(k): (html.unescape(n), int(v)) for k, n, v in re.findall(PARTY, cr)}
    parties = sorted(off)
    w = p.pivot(index="ID_OKRSKY", columns="ESTRANA", values="POC_HLASU").reindex(a.ID_OKRSKY.values)
    extra = sorted(set(int(c) for c in w.columns) - set(parties))
    w = w.reindex(columns=parties).fillna(0)
    n = len(a)
    ids = [f"{o}|{k}" for o, k in zip(a.OBEC, a.OKRSEK)]
    sums = {k: int(w[k].sum()) for k in parties}
    flags = {}
    if has_type:
        flags = {"precinct_rows_CHYBA": int((a.CHYBA == 1).sum()), "precinct_rows_OPRAVA": int((a.OPRAVA == 1).sum()),
                 "party_rows_CHYBA": int((p.CHYBA == 1).sum()), "party_rows_OPRAVA": int((p.OPRAVA == 1).sum())}
    facts = {"rows_ept2": int(len(a)), "rows_ept2p": int(len(p)), "dropped_total_rows": 0, "polls": n, "flags_kept_as_published": flags,
             "polls_with_no_party_rows": int((~a.ID_OKRSKY.isin(p.ID_OKRSKY)).sum()), "parties_in_ept2p_not_in_xml": extra,
             "valid_votes_precinct_totals": int(a.PL_HL_CELK.sum()), "party_vote_sum": int(w.values.sum()), "electors": int(a.VOL_SEZNAM.sum()),
             "official": {"source": "vysledky_national_official.xml, CR element", "polls": int(u.group(1)), "electors": int(u.group(2)), "valid_votes": int(u.group(3)), "parties": len(off)},
             "equals_official": {"polls": n == int(u.group(1)), "electors": int(a.VOL_SEZNAM.sum()) == int(u.group(2)),
                                 "valid_votes": int(a.PL_HL_CELK.sum()) == int(w.values.sum()) == int(u.group(3)),
                                 "votes_of_every_party": sums == {k: v[1] for k, v in off.items()}}}
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": [str(o) for o in a.OBEC.values], "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": [f"{k:02d} {off[k][0]}" for k in parties], "V": w.values.astype(float), "ref": None}}, "facts": facts}
