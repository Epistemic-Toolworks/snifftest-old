"""Czechia, Chamber of Deputies 2006, 2010 and 2013, Czech Statistical Office open data (volby.cz, now volby.gov.cz), by precinct (okrsek).
arg: the data folder's name (FILES): cz-nat-2013-10-25, cz-nat-2010-05-28, cz-nat-2006-06-02.
Files: PS<year>_data_20230224_csv.zip (csv/pst4.csv one row per precinct, csv/pst4p.csv one row per precinct and list; csv/ is read, csv_od/ holds
the same cells with commas), PS<year>_cisel_20230224_csv.zip (code tables, Windows-1250: psvolkr = the 14 electoral regions and their KRAJ code),
vysledky_national_official.xml (the publisher's totals: country, and each region, per list).
Layout differs from cz.py (2017-2025): no TYP_FORM / OPRAVA / CHYBA columns, no total rows, ID_OKRSKY plus a KRAJ column (the administrative
kraj code) in both files; written as a new reader because cz.py needs those columns. Poll = precinct, id "<OBEC>|<OKRSEK>" (ID_OKRSKY is unique too).
Rows dropped: none (no summary rows exist in either file). Options = the lists in ballot order (KSTRANA, the drawn number, national), named from the XML.
A precinct with no row for a list has 0 there.
Style = the voting region (volebni kraj), via KRAJ -> VOLKRAJ in psvolkr. A list with no votes in a whole region was not on the ballot there (NaN), the
same reading as cz.py. Type = the style (README rule 5), regions with under 150 polls "other types". Municipality = OBEC (the city district in Prague and
other big cities); the abroad precincts (OBEC 999997, KRAJ 9900, embassies and consulates) stay as polls.
Abroad: the file gives KRAJ 9900 and no voting region for them. The publisher's regional totals include them, in one region only: Stredocesky (2) in 2013,
Jihocesky (3) in 2010 and 2006 (found by trying every region: exactly one makes all region x list sums equal the XML, see facts). They get that region
as style and type, and municipality "999997|<region>".
Totals: facts compares the sums with the XML: precincts, valid votes, every list nationally, every list in every region (all True for the three votes).
No row carries a void/merged marker, so nothing else is dropped."""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (data zip, code zip, region that the publisher's totals give the abroad precincts, what)
FILES = {"cz-nat-2013-10-25": ("PS2013_data_20230224_csv.zip", "PS2013_cisel_20230224_csv.zip", 2, "Czechia, Chamber of Deputies, 25-26 October 2013, by precinct (okrsek)"),
         "cz-nat-2010-05-28": ("PS2010_data_20230224_csv.zip", "PS2010_cisel_20230224_csv.zip", 3, "Czechia, Chamber of Deputies, 28-29 May 2010, by precinct (okrsek)"),
         "cz-nat-2006-06-02": ("PS2006_data_20230224_csv.zip", "PS2006_cisel_20230224_csv.zip", 3, "Czechia, Chamber of Deputies, 2-3 June 2006, by precinct (okrsek)")}
LIST = r'<STRANA KSTRANA="(\d+)" NAZ_STR="([^"]*)"[^>]*>\s*<HODNOTY_STRANA HLASY="(\d+)"'


def table(zp, member, enc="utf-8-sig"):
    with zipfile.ZipFile(zp) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding=enc, low_memory=False)


def official(path):
    x = Path(path).read_text(encoding="utf-8")
    cr = x[x.index("<CR>"):]
    u = re.search(r'<UCAST OKRSKY_CELKEM="(\d+)"[^>]*PLATNE_HLASY="(\d+)"', cr)
    nat = {int(k): (html.unescape(n), int(v)) for k, n, v in re.findall(LIST, cr)}
    reg = {(int(r), int(k)): int(v) for r, body in re.findall(r'<KRAJ CIS_KRAJ="(\d+)"(.*?)</KRAJ>', x, re.S) for k, _, v in re.findall(LIST, body)}
    return int(u.group(1)), int(u.group(2)), nat, reg


def read(root, arg="cz-nat-2013-10-25"):
    arg = arg or "cz-nat-2013-10-25"
    data, codes, abroad_region, what = FILES[arg]
    d = Path(root) / arg
    a = table(d / data, "csv/pst4.csv")
    p = table(d / data, "csv/pst4p.csv", )
    p = p[["ID_OKRSKY", "KSTRANA", "POC_HLASU"]]
    rows = {"pst4": int(len(a)), "pst4p": int(len(p))}
    assert a.ID_OKRSKY.is_unique and not p.duplicated(["ID_OKRSKY", "KSTRANA"]).any()
    n = len(a)
    vk = table(d / codes, "csv/psvolkr.csv", "cp1250").set_index("KRAJ")
    kraj = vk.NAZVOLKRAJ
    abroad = (a.OBEC == 999997).values
    reg = a.KRAJ.map(vk.VOLKRAJ)
    assert reg[~abroad].notna().all() and reg[abroad].isna().all()
    reg = reg.fillna(abroad_region).astype(int)
    nm = dict(zip(vk.VOLKRAJ, vk.NAZVOLKRAJ))
    style = np.array([f"{r} {nm[r]}" for r in reg], dtype=object)
    per = pd.Series(style).value_counts()
    grp = [s if per[s] >= 150 else "other types" for s in style]
    muni = [f"{o}|{r}" if ab else str(o) for o, r, ab in zip(a.OBEC, reg, abroad)]

    w = p.pivot(index="ID_OKRSKY", columns="KSTRANA", values="POC_HLASU").reindex(a.ID_OKRSKY)
    ks = [int(k) for k in w.columns]
    M = w.fillna(0).values.astype(float)
    for s in pd.unique(style):
        m = style == s
        M[np.ix_(m, M[m].sum(axis=0) == 0)] = np.nan
    cells = pd.DataFrame(M, columns=ks).groupby(reg.values).sum(min_count=1).stack().dropna()
    cells = {(int(r), int(k)): int(v) for (r, k), v in cells.items()}
    by_list = {k: int(v) for k, v in zip(ks, np.nansum(M, axis=0))}
    o_polls, o_valid, o_nat, o_reg = official(d / "vysledky_national_official.xml")
    facts = {"rows_in_file": rows, "total_rows_dropped": {"how": "none: no summary rows and no TYP_FORM column in these files", "pst4": 0, "pst4p": 0},
             "polls": n, "polls_abroad": int(abroad.sum()), "abroad_valid_votes": int(a.PL_HL_CELK[abroad].sum()),
             "abroad_region_used": f"{abroad_region} {nm[abroad_region]} (the one region for which every region x list sum equals the XML)",
             "polls_with_no_list_rows": int((~a.ID_OKRSKY.isin(p.ID_OKRSKY)).sum()), "list_rows_with_no_precinct_row": int((~p.ID_OKRSKY.isin(a.ID_OKRSKY)).sum()),
             "valid_votes": int(np.nansum(M)), "valid_votes_precinct_totals": int(a.PL_HL_CELK.sum()), "lists_with_votes": len(ks),
             "regions": int(reg.nunique()), "region_list_pairs_on_the_ballot": len(cells),
             "official": {"source": "vysledky_national_official.xml", "polls": o_polls, "valid_votes": o_valid, "lists": len(o_nat), "region_list_pairs": len(o_reg)},
             "equals_official": {"polls": n == o_polls, "valid_votes": (int(np.nansum(M)) == o_valid == int(a.PL_HL_CELK.sum())),
                                 "votes_of_every_list": by_list == {k: v[1] for k, v in o_nat.items()},
                                 "votes_of_every_list_in_every_region": cells == o_reg}}
    names = {k: v[0] for k, v in o_nat.items()}
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": what, "kind": "lists", "ids": [f"{o}|{k}" for o, k in zip(a.OBEC, a.OKRSEK)], "muni": muni, "grp": grp,
            "style": list(style), "contests": {"lists": {"opts": [names.get(k, f"list {k}") for k in ks], "V": M, "ref": None}}, "facts": facts}
