"""Hungary, European Parliament 9 June 2024, party-list votes by polling station (NVI "Korábbi választások feldolgozható adatai", 2024_EP.zip).
arg: "hu-nat-2024-06-09" (the folder name). Reads, inside 2024_EP.zip (member names in the DOS code page cp852), the two old Excel files with _xls.py:
  EP_2024_végleges_szavazóköri_eredmények.xls   one sheet per county or Budapest ("Paraméterek" first: the legend and the list names); one row per station
  EP_2024_végleges_ települési_eredmények.xls   one sheet per county; per settlement, and an "Összesen" row per county (the publisher's county total; used for the check only)
A poll: one station row; id = "Szavazókör az." (county-settlement-station-check digit, e.g. 01-001-001-5), unique. Rows dropped: empty rows at the end of a sheet (no station id), counted in facts.
There are no total rows in the station file. No vote cell is blank.
Options: the 11 lists (the legend numbers 1..11, in order, by the short names of the "Paraméterek" sheet; the two legend lines "0 Kiesett" are lists dropped before the election and have no column).
All 11 are on every ballot. Municipality: the settlement text of the row. Ballot style: "all". Type of poll: the column "Áll." is empty in every row; no type column: "all". Kind: lists, ref None.
`facts` compares, per county, the station sums of valid ballots (N) and each list with the "Összesen" row of the settlement file.
"""
import re
import zipfile
import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

TITLE = {"hu-nat-2024-06-09": "Hungary, European Parliament, 9 June 2024, list votes by polling station"}


def _member(z, word):
    for i in z.infolist():
        if word in i.filename.encode("cp437").decode("cp852"):
            return i
    raise KeyError(start)


def read(root, arg="hu-nat-2024-06-09"):
    z = zipfile.ZipFile(Path(root) / arg / "2024_EP.zip")
    st = _xls.sheets(z.read(_member(z, "szavaz")))
    se = _xls.sheets(z.read(_member(z, "telep")))
    par = st["Paraméterek"]
    k = [r[1] for r in par].index("Sorszám:")
    names = {}
    for r in par[k + 1:]:
        if r and r[1] and str(r[1]).isdigit() and int(r[1]) > 0 and r[2]:
            names[int(r[1])] = str(r[2]).strip()
    opts = [names[i] for i in sorted(names)]
    ids, muni, V, valid, cty = [], [], [], [], []
    reg_c, vot_c = [], []
    dropped = 0; rows_n = 0; blank = 0
    for sheet, rows in st.items():
        if sheet == "Paraméterek":
            continue
        hdr = rows[0]
        assert list(hdr[:10]) == ["Település", "Szavazókör az.", "Áll.", "AEP", "FEP", "O", "K", "L", "M", "N"], hdr[:10]
        assert [str(h) for h in hdr[10:]] == [str(i) for i in sorted(names)], (sheet, hdr[10:])
        for r in rows[1:]:
            rows_n += 1
            if not r or r[1] in (None, ""):
                dropped += 1
                continue
            ids.append(str(r[1])); muni.append(str(r[0])); cty.append(sheet)
            v = list(r[10:10 + len(opts)])
            blank += sum(x is None or x == "" for x in v)
            V.append([np.nan if (x is None or x == "") else float(x) for x in v])
            valid.append(float(r[9]) if r[9] not in (None, "") else np.nan)
            reg_c.append(float(r[3]) if r[3] not in (None, "") else np.nan); vot_c.append(float(r[4]) if r[4] not in (None, "") else np.nan)
    assert len(set(ids)) == len(ids), "poll ids repeat"
    V = np.array(V, float); valid = np.array(valid, float); cty = np.array(cty)
    diffs = {}; ncty = 0
    for sheet, rows in se.items():
        if sheet == "Paraméterek":
            continue
        tot = [r for r in rows if r and r[0] == "Összesen"][0]
        pub = [float(tot[9])] + [float(x) for x in tot[10:10 + len(opts)]]
        m = cty == sheet
        ncty += 1
        ours = [float(np.nansum(valid[m]))] + [float(np.nansum(V[m, j])) for j in range(V.shape[1])]
        for lab, a, b in zip(["valid"] + opts, ours, pub):
            if a != b:
                diffs[f"{sheet} / {lab}"] = a - b
    facts = {"rows_in_station_sheets": int(rows_n), "rows_dropped_empty": int(dropped), "polls": len(ids), "blank_vote_cells": int(blank),
             "valid_votes_file": float(np.nansum(valid)), "list_votes_sum": float(np.nansum(V)), "counties_compared_with_publisher_totals": ncty,
             "differences_from_publisher_county_totals": diffs, "list_sums_equal_publisher": not diffs}
    return {"turnout": {"registered": np.array(reg_c, float), "voters": np.array(vot_c, float)}, "name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"ep_list_vote": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
