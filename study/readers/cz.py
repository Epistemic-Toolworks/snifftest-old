"""Czechia, Chamber of Deputies, Czech Statistical Office open data (volby.cz), by precinct (okrsek).
arg: the data folder's name (FILES). pst4.csv has one row per precinct, pst4p.csv one row per precinct and list
with votes; the zip holds both twice (csv/ with semicolons, csv_od/ with commas, the same cells): csv/ is read.
Poll = precinct, id "<obec code>|<precinct number>". Rows with TYP_FORM = 3 (the publisher's summary rows) are
dropped; the CHYBA (error) and OPRAVA (corrected) flags are counted in facts and the rows kept as published.
Options = the lists in ballot order (KSTRANA, the drawn number), named from the official results XML if one is
named in FILES. A precinct with no row for a list has 0 there.
Style = the voting region (volební kraj): lists are filed region by region and not every list stood in every
region. A list with no votes in a whole region was not on the ballot there (NaN), the same reading as study.py
load_de2025; for 2025 that gives exactly the lists the official XML shows region by region (checked in facts).
Type = the style (README rule 5: the file has no column for the type of poll, and there are several styles).
Municipality = OBEC as the file gives it (the city district in Prague and seven other cities).
Abroad: the precincts in psrzvo.csv (embassies and consulates, all under the made-up obec 999997) stay as
polls. psrzvo gives each the region whose lists it voted on (one region per area abroad, four in 2025), so
its style and type are that region, together with the region's home precincts, and its municipality is
"999997|<region>": the abroad precincts of one region, so that no municipality lies across two ballots."""
import html
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (results zip, code-table zip, official national results XML or None, what)
FILES = {"cz-nat-2025-10-03": ("PS2025data20251005_csv.zip", "PS2025ciselniky20251005_csv.zip", "vysledky_national_official.xml",
                               "Czechia, Chamber of Deputies, 3-4 October 2025, by precinct (okrsek)"),
         "cz-nat-2021-10-08": ("PS2021_data_20211010_csv.zip", "PS2021ciselniky20211006_csv.zip", "vysledky_national_official.xml",
                               "Czechia, Chamber of Deputies, 8-9 October 2021, by precinct (okrsek)"),
         "cz-nat-2017-10-20": ("PS2017data20171021_csv.zip", "PS2017ciselniky20170905_csv.zip", "vysledky_national_official.xml",
                               "Czechia, Chamber of Deputies, 20-21 October 2017, by precinct (okrsek)")}
LIST = r'<STRANA KSTRANA="(\d+)" NAZ_STR="([^"]*)"[^>]*>\s*<HODNOTY_STRANA HLASY="(\d+)"'


def table(zp, member, enc="utf-8-sig", **kw):
    """member is written "csv/<name>"; the 2017 zips are flat, so the member is found by its file name (never in csv_od/)."""
    with zipfile.ZipFile(zp) as z:
        base = member.split("/")[-1]
        found = [m for m in z.namelist() if m.split("/")[-1] == base and not m.startswith("csv_od/")]
        assert len(found) == 1, (member, found)
        return pd.read_csv(io.BytesIO(z.read(found[0])), sep=";", encoding=enc, low_memory=False, **kw)


def official(path):
    """-> precincts, valid votes, {list: (name, votes)} for the country, {(region, list): votes}. Read as text, no XML parser."""
    x = Path(path).read_text(encoding="utf-8")
    cr = x[x.index("<CR>"):]
    u = re.search(r'<UCAST OKRSKY_CELKEM="(\d+)"[^>]*PLATNE_HLASY="(\d+)"', cr)
    nat = {int(k): (html.unescape(n), int(v)) for k, n, v in re.findall(LIST, cr)}
    reg = {(int(r), int(k)): int(v) for r, body in re.findall(r'<KRAJ CIS_KRAJ="(\d+)"(.*?)</KRAJ>', x, re.S) for k, _, v in re.findall(LIST, body)}
    return int(u.group(1)), int(u.group(2)), nat, reg


def read(root, arg="cz-nat-2025-10-03"):
    arg = arg or "cz-nat-2025-10-03"
    data, codes, xml, what = FILES[arg]
    d = Path(root) / arg
    a = table(d / data, "csv/pst4.csv", usecols=["ID_OKRSKY", "TYP_FORM", "OPRAVA", "CHYBA", "OBEC", "OKRSEK", "PL_HL_CELK", "VOL_SEZNAM", "ODEVZ_OBAL"])
    p = table(d / data, "csv/pst4p.csv", usecols=["ID_OKRSKY", "TYP_FORM", "OPRAVA", "CHYBA", "KSTRANA", "POC_HLASU"])
    rows = {"pst4": int(len(a)), "pst4p": int(len(p))}
    a, p = a[a.TYP_FORM != 3].reset_index(drop=True), p[p.TYP_FORM != 3]
    n = len(a)

    key = pd.MultiIndex.from_frame(a[["OBEC", "OKRSEK"]])
    rz = table(d / codes, "csv/psrzvo.csv", "cp1250").set_index(["OBEC", "OKRSEK"])            # precincts abroad (2025: -> their region)
    co = table(d / codes, "csv/pscoco.csv", "cp1250").drop_duplicates("OBEC").set_index("OBEC").VOLKRAJ   # obec -> region
    abroad = key.isin(rz.index)
    reg = pd.Series(rz.VOLKRAJ.reindex(key).values if "VOLKRAJ" in rz else np.nan, index=a.index).fillna(a.OBEC.map(co))
    assert reg.notna().all(), "a precinct has no region in the code tables"
    reg = reg.astype(int)
    kraj = table(d / codes, "csv/psvolkr.csv", "cp1250").set_index("VOLKRAJ").NAZVOLKRAJ
    style = np.array([f"{r} {kraj[r]}" for r in reg], dtype=object)
    per = pd.Series(style).value_counts()
    grp = [s if per[s] >= 150 else "other types" for s in style]
    muni = [f"{o}|{r}" if ab else str(o) for o, r, ab in zip(a.OBEC, reg, abroad)]

    w = p.pivot(index="ID_OKRSKY", columns="KSTRANA", values="POC_HLASU").reindex(a.ID_OKRSKY)
    ks = [int(k) for k in w.columns]
    M = w.fillna(0).values.astype(float)
    for s in pd.unique(style):       # a list with no votes in the whole region was not on the ballot there
        m = style == s
        M[np.ix_(m, M[m].sum(axis=0) == 0)] = np.nan
    cells = pd.DataFrame(M, columns=ks).groupby(reg.values).sum(min_count=1).stack().dropna()
    cells = {(int(r), int(k)): int(v) for (r, k), v in cells.items()}
    by_list = {k: int(v) for k, v in zip(ks, np.nansum(M, axis=0))}

    facts = {"rows_in_file": rows, "total_rows_dropped": {"how": "TYP_FORM = 3", "pst4": rows["pst4"] - n, "pst4p": rows["pst4p"] - int(len(p))},
             "polls": n, "polls_abroad": int(abroad.sum()), "polls_abroad_by_region": {str(k): int(v) for k, v in pd.Series(style[abroad]).value_counts().items()},
             "flags_kept_as_published": {"precinct_rows_CHYBA": int((a.CHYBA == 1).sum()), "precinct_rows_OPRAVA": int((a.OPRAVA == 1).sum()),
                                         "list_rows_CHYBA": int((p.CHYBA == 1).sum()), "list_rows_OPRAVA": int((p.OPRAVA == 1).sum()),
                                         "precincts_with_a_list_row_OPRAVA": int(p[p.OPRAVA == 1].ID_OKRSKY.nunique())},
             "polls_with_no_list_rows": int((~a.ID_OKRSKY.isin(p.ID_OKRSKY)).sum()), "list_rows_with_no_precinct_row": int((~p.ID_OKRSKY.isin(a.ID_OKRSKY)).sum()),
             "valid_votes": int(np.nansum(M)), "valid_votes_precinct_totals": int(a.PL_HL_CELK.sum()), "lists_with_votes": len(ks),
             "regions": int(reg.nunique()), "lists_in_every_region": int(np.isfinite(M).all(axis=0).sum()),
             "region_list_pairs_on_the_ballot": len(cells), "region_list_pairs_not_on_the_ballot": int(reg.nunique()) * len(ks) - len(cells)}
    names = {}
    if xml:
        o_polls, o_valid, o_nat, o_reg = official(d / xml)
        names = {k: v[0] for k, v in o_nat.items()}
        facts["official"] = {"source": xml, "polls": o_polls, "valid_votes": o_valid, "lists": len(o_nat), "region_list_pairs": len(o_reg)}
        facts["equals_official"] = {"polls": n == o_polls, "valid_votes": facts["valid_votes"] == o_valid == facts["valid_votes_precinct_totals"],
                                    "votes_of_every_list": by_list == {k: v[1] for k, v in o_nat.items()},
                                    "votes_of_every_list_in_every_region": cells == o_reg}
    else:
        facts["official"] = "no official totals file is named for this folder: sums not compared"
    tn = {}
    if {"VOL_SEZNAM", "ODEVZ_OBAL"} <= set(a.columns):   # the file's own electors-on-the-list and envelopes-in-the-box cells, per precinct
        tn = {"turnout": {"registered": a.VOL_SEZNAM.to_numpy(float), "voters": a.ODEVZ_OBAL.to_numpy(float)}}
    return {**tn, "name": arg, "tested_on": what, "kind": "lists", "ids": [f"{o}|{k}" for o, k in zip(a.OBEC, a.OKRSEK)], "muni": muni, "grp": grp,
            "style": list(style), "contests": {"lists": {"opts": [names.get(k, f"list {k}") for k in ks], "V": M, "ref": None}}, "facts": facts}
