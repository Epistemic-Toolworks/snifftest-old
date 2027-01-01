"""Hungary, European Parliament 26 May 2019, party-list votes by polling station (NVI "Korábbi választások feldolgozható adatai", 2019_EP.zip).
arg: "hu-nat-2019-05-26" (the folder name). Reads, inside 2019_EP.zip (member names in the DOS code page cp852), 2019_EP/EP_2019_szavazóköri_eredmény.xlsx (20 sheets, one per county or Budapest; row 1 is the header,
then one row per station) and, for the check, 2019_EP/településeredmények_EP2019.xlsx (one sheet per county; each has a "Megye összesen" row, the publisher's county total). Read with openpyxl, cached values.
A poll: one station row. The station file has no station code, so the id is "<county>|<settlement>|<station number>" with the texts as printed ("Szavazóköri sorszám" is text, e.g. 001); checked unique.
Rows dropped: the last row of each sheet that has no county or settlement (a sum cell with a formula in one column, not a poll); counted in facts. There are no other total rows. No row is blank in a vote cell.
Options: the 9 lists in column order, names as printed after the number ("MSZP-PÁRBESZÉD", "MKKP", "JOBBIK", "FIDESZ", "MOMENTUM", "DK", "MI HAZÁNK", "MUNKÁSPÁRT", "LMP"); all are on every ballot.
Municipality: the settlement text (Budapest districts are separate). Ballot style: "all" (one national list). Type of poll: the file has no type column: "all". Kind: lists, ref None.
`facts` compares, per county, the station sums of valid ballots and of each list with the publisher's "Megye összesen" row of the settlement file.
"""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

TITLE = {"hu-nat-2019-05-26": "Hungary, European Parliament, 26 May 2019, list votes by polling station"}


def _member(z, start):
    for i in z.infolist():
        if i.filename.encode("cp437").decode("cp852").startswith(start):
            return i
    raise KeyError(start)


def read(root, arg="hu-nat-2019-05-26"):
    z = zipfile.ZipFile(Path(root) / arg / "2019_EP.zip")
    wb = openpyxl.load_workbook(io.BytesIO(z.read(_member(z, "2019_EP/EP_2019_szavaz"))), read_only=True, data_only=True)
    wt = openpyxl.load_workbook(io.BytesIO(z.read(_member(z, "2019_EP/telep"))), read_only=True, data_only=True)
    ids, muni, V, sh_county, valid_c = [], [], [], [], []
    reg_c, vot_c = [], []
    dropped = 0; total_rows = 0; opts = None; blank = 0
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = rows[0]
        o = [re.sub(r"^\s*\d+\s*\.\s*", "", str(h)).strip() for h in hdr[11:]]
        if opts is None:
            opts = o
        assert o == opts, (ws.title, o)
        for r in rows[1:]:
            total_rows += 1
            if r[1] is None or r[2] is None:
                dropped += 1
                continue
            ids.append(f"{r[1]}|{r[2].strip()}|{str(r[3]).strip()}")
            muni.append(r[2].strip())
            sh_county.append(str(r[1]).upper())
            vals = [None if v is None else float(v) for v in r[11:]]
            blank += sum(v is None for v in vals)
            V.append([np.nan if v is None else v for v in vals])
            valid_c.append(float(r[10]) if r[10] is not None else np.nan)
            reg_c.append(float(r[4]) if r[4] is not None else np.nan); vot_c.append(float(r[5]) if r[5] is not None else np.nan)
    assert len(set(ids)) == len(ids), "poll ids repeat"
    V = np.array(V, float); valid = np.array(valid_c, float); cty = np.array(sh_county)
    # publisher's county totals
    diffs = {}; ncty = 0
    for ws in wt.worksheets:
        if ws.title == "Paraméterek":
            continue
        rows = list(ws.iter_rows(values_only=True))
        tot = [r for r in rows if r[0] == "Megye összesen"][0]
        pv = [float(x) for x in tot[2:]]  # stations, processed %, A, E, O, K, M, N(valid), then 9 lists
        name = ws.title.upper()
        m = np.array([c.upper().replace("-", "").replace(" ", "")[:5] == name.replace("-", "").replace(" ", "")[:5] for c in cty])
        ncty += 1
        ours = [float(np.nansum(valid[m]))] + [float(np.nansum(V[m, j])) for j in range(V.shape[1])]
        pub = [pv[7]] + pv[8:]
        for lab, a, b in zip(["valid"] + opts, ours, pub):
            if a != b:
                diffs[f"{ws.title} / {lab}"] = a - b
    facts = {"rows_in_station_sheets": int(total_rows), "rows_dropped_no_county_or_settlement": int(dropped), "polls": len(ids), "blank_vote_cells": int(blank),
             "valid_votes_file": float(np.nansum(valid)), "list_votes_sum": float(np.nansum(V)), "counties_compared_with_publisher_totals": ncty,
             "differences_from_publisher_county_totals": diffs, "list_sums_equal_publisher": not diffs}
    return {"turnout": {"registered": np.array(reg_c, float), "voters": np.array(vot_c, float)}, "name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"ep_list_vote": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
