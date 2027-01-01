"""Czechia, regional councils (zastupitelstva kraju) 2008, 2012, 2016, 2020 and 2024, Czech Statistical Office open data (volby.cz, now volby.gov.cz), by precinct (okrsek).
arg: the data folder's name (FILES): cz-reg-2024-09-20, cz-reg-2020-10-02, cz-reg-2016-10-07, cz-reg-2012-10-12, cz-reg-2008-10-17.
Files: KZ2024data20240922_csv.zip (members csv/kzt6.csv one row per precinct, csv/kzt6p.csv one row per precinct x list; csv_od/ is the same cells
with commas) KZ2020_data_20201004a_csv.zip (the same two files, flat), or KZ2008/2012/2016_data_20230223_csv.zip (csv/ members; no TYP_FORM/OPRAVA/CHYBA columns, a KRAJ column); the code zip (kzcoco: municipality -> KRZAST, the region; kzciskr: region names;
Windows-1250); vysledky_official.xml (per region and list: the list's number KSTRANA, name, VSTRANA, votes; and CR/UCAST for the country).
Same layout as cz.py (2017-2025 Chamber): TYP_FORM / OPRAVA / CHYBA flags, ID_OKRSKY; the list column is KSTRANA (a drawn number, the same list keeps its
number in every region where it stands). The 13 regions each elect their own council (Prague has none), so there are 13 ballots.
Poll = precinct, id "<OBEC>|<OKRSEK>". Rows with TYP_FORM = 3 would be summary rows: there are none (kzt6 all 1, kzt6p all 2). The CHYBA (error) and OPRAVA
(corrected) flags are counted in facts and the rows kept as published.
Options = the lists by KSTRANA (national drawn number), named from the XML (first region where the list stands). Style = the region (KRZAST via kzcoco).
A list that stands in a region is on that region's ballot (the XML lists every list of the region), so a list absent from the XML for a region is NaN there;
a list on the ballot with no row at a precinct has 0. Type = the style (README rule 5). Municipality = OBEC. No precinct abroad.
Totals: facts compares polls, valid votes, and every list in every region with the XML (region x list) and the country's valid votes with CR/UCAST."""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (data zip, member prefix, code zip, what)
FILES = {"cz-reg-2016-10-07": ("KZ2016_data_20230223_csv.zip", "csv/", "KZ2016_cisel_20230223_csv.zip", "Czechia, regional councils, 7-8 October 2016, by precinct (okrsek)"),
         "cz-reg-2012-10-12": ("KZ2012_data_20230223_csv.zip", "csv/", "KZ2012_cisel_20230223_csv.zip", "Czechia, regional councils, 12-13 October 2012, by precinct (okrsek)"),
         "cz-reg-2008-10-17": ("KZ2008_data_20230223_csv.zip", "csv/", "KZ2008_cisel_20230223_csv.zip", "Czechia, regional councils, 17-18 October 2008, by precinct (okrsek)"),
         "cz-reg-2024-09-20": ("KZ2024data20240922_csv.zip", "csv/", "KZ2024ciselniky20240922_csv.zip", "Czechia, regional councils, 20-21 September 2024, by precinct (okrsek)"),
         "cz-reg-2020-10-02": ("KZ2020_data_20201004a_csv.zip", "", "KZ2020ciselniky20200918_csv.zip", "Czechia, regional councils, 2-3 October 2020, by precinct (okrsek)")}
LIST = r'<STRANA KSTRANA="(\d+)" NAZ_STR="([^"]*)" VSTRANA="\d+"[^>]*>\s*<HODNOTY_STRANA HLASY="(\d+)"'


def table(zp, member, enc="utf-8-sig"):
    with zipfile.ZipFile(zp) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding=enc, low_memory=False)


def read(root, arg="cz-reg-2024-09-20"):
    arg = arg or "cz-reg-2024-09-20"
    data, pre, codes, what = FILES[arg]
    d = Path(root) / arg
    a = table(d / data, pre + "kzt6.csv")
    p = table(d / data, pre + "kzt6p.csv")
    p = p[[c for c in ("ID_OKRSKY", "TYP_FORM", "OPRAVA", "CHYBA", "KSTRANA", "POC_HLASU") if c in p.columns]]
    has_flags = "TYP_FORM" in a.columns   # 2020 and 2024 carry TYP_FORM / OPRAVA / CHYBA; 2008-2016 have none of them
    if has_flags:
        assert (a.TYP_FORM == 1).all() and (p.TYP_FORM == 2).all()
    assert a.ID_OKRSKY.is_unique and not p.duplicated(["ID_OKRSKY", "KSTRANA"]).any()
    rows = {"kzt6": int(len(a)), "kzt6p": int(len(p))}
    n = len(a)
    co = table(d / codes, pre + "kzcoco.csv", "cp1250")
    assert co.OBEC.is_unique and a.OBEC.isin(co.OBEC).all()
    kr = table(d / codes, pre + "kzciskr.csv", "cp1250").set_index("KRZAST").NAZEVKRZ
    reg = a.OBEC.map(co.set_index("OBEC").KRZAST).astype(int)
    style = np.array([f"{r} {kr[r]}" for r in reg], dtype=object)
    x = (d / "vysledky_official.xml").read_text(encoding="utf-8")
    cr = x[x.index("<CR>"):]
    u = re.search(r'<UCAST OKRSKY_CELKEM="(\d+)"[^>]*PLATNE_HLASY="(\d+)"', cr)
    blocks = re.findall(r'<KRZAST CIS_KRZAST="(\d+)"[^>]*>(.*?)</KRZAST>', x, re.S)
    o_reg, names, ballot, o_valid_reg, o_polls_reg = {}, {}, set(), {}, {}
    for r, body in blocks:
        uu = re.search(r'<UCAST OKRSKY_CELKEM="(\d+)"[^>]*PLATNE_HLASY="(\d+)"', body)
        o_polls_reg[int(r)], o_valid_reg[int(r)] = int(uu.group(1)), int(uu.group(2))
        for k, nm, v in re.findall(LIST, body):
            o_reg[(int(r), int(k))] = int(v); ballot.add((int(r), int(k))); names.setdefault(int(k), html.unescape(nm))
    ks = sorted(names)
    w = p.pivot(index="ID_OKRSKY", columns="KSTRANA", values="POC_HLASU").reindex(a.ID_OKRSKY)
    extra = sorted(set(int(c) for c in w.columns) - set(ks))
    w = w.reindex(columns=ks).fillna(0)
    M = w.values.astype(float)
    off_ballot = np.array([[(int(r), k) not in ballot for k in ks] for r in reg])
    votes_off_ballot = float(np.nansum(M[off_ballot]))
    M[off_ballot] = np.nan
    cells = pd.DataFrame(M, columns=ks).groupby(reg.values).sum(min_count=1).stack().dropna()
    cells = {(int(r), int(k)): int(v) for (r, k), v in cells.items()}
    by_reg_valid = {int(r): int(v) for r, v in a.groupby(reg.values).PL_HL_CELK.sum().items()}
    by_reg_polls = {int(r): int(v) for r, v in a.groupby(reg.values).size().items()}
    # lists on the ballot but with no votes in the whole region (kept as 0, not NaN)
    zero_lists = sorted(k for (r, k), v in o_reg.items() if v == 0)
    facts = {"rows_in_file": rows, "total_rows_dropped": {"how": "none: no TYP_FORM = 3 rows (2008-2016 files have no TYP_FORM column at all)", "kzt6": 0, "kzt6p": 0}, "polls": n,
             "flags_kept_as_published": ({"precinct_rows_CHYBA": int((a.CHYBA == 1).sum()), "precinct_rows_OPRAVA": int((a.OPRAVA == 1).sum()),
                                          "list_rows_CHYBA": int((p.CHYBA == 1).sum()), "list_rows_OPRAVA": int((p.OPRAVA == 1).sum())} if has_flags else "no flag columns in this file"),
             "polls_with_no_list_rows": int((~a.ID_OKRSKY.isin(p.ID_OKRSKY)).sum()), "list_rows_with_no_precinct_row": int((~p.ID_OKRSKY.isin(a.ID_OKRSKY)).sum()),
             "lists_in_file_not_in_xml": extra, "votes_of_lists_not on the XML ballot of that region": votes_off_ballot,
             "regions": int(reg.nunique()), "region_list_pairs_on_the_ballot": len(ballot), "lists": len(ks),
             "valid_votes": int(np.nansum(M)), "valid_votes_precinct_totals": int(a.PL_HL_CELK.sum()),
             "official": {"source": "vysledky_official.xml", "polls": int(u.group(1)), "valid_votes": int(u.group(2)), "region_list_pairs": len(o_reg)},
             "equals_official": {"polls_country": n == int(u.group(1)), "polls_every_region": by_reg_polls == o_polls_reg,
                                 "valid_votes_country": int(np.nansum(M)) == int(a.PL_HL_CELK.sum()) == int(u.group(2)),
                                 "valid_votes_every_region": by_reg_valid == o_valid_reg, "votes_of_every_list_in_every_region": cells == o_reg}}
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": what, "kind": "lists", "ids": [f"{o}|{k}" for o, k in zip(a.OBEC, a.OKRSEK)], "muni": [str(o) for o in a.OBEC],
            "grp": list(style), "style": list(style), "contests": {"lists": {"opts": [f"{k:02d} {names[k]}" for k in ks], "V": M, "ref": None}}, "facts": facts}
