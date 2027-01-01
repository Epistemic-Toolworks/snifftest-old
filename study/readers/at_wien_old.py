"""Austria, City of Vienna (Wien), results by Sprengel (polling district), Stadt Wien open government data (data.gv.at / wien.gv.at), the older csv layout of 2019 and 2020.
arg: the data folder's name (FILES): at-vie-2020-10-11 (Gemeinderatswahl, 11 October 2020), at-vie-2019-09-29 (Nationalratswahl 2019, Vienna only), at-vie-2019-05-26 (Europawahl 2019,
Vienna only). Same publisher as at_wien.py, a different layout (hence a new reader).
Files: gr201_99999999_9999_spr.csv / nr191_spr.csv / eu191_spr.csv (windows-1252, ";"-separated, column names padded with blanks, a trailing empty column; one row per Sprengel: NUTS1-3,
DISTRICT_CODE, T = hierarchy type (4 = Sprengel in every row), WV, WK = Wahlkreis, BZ = Bezirk (9x = the Erfassungsbezirk of absentee-card ballots of Wahlkreis x), SPR = Sprengel number,
WBER electors, ABG. ballots cast, UNG. invalid, then one column per list); and gr201_..._wvb.csv / nr191_wvb.csv / eu191_wvb.csv (the publisher's own totals: T = 1 the city, T = 2 each Wahlkreis).
Kind: lists. Options = the list columns as named (abbreviations as the file gives them: SPOE, FPOE, GRUE, OEVP, ...), in the file's order. Not options: WBER, ABG., UNG.
Poll = one row of the Sprengel file (T = 4). Rows with SPR = 0 (and, in the National Council and European files, BZ 9x) are counting units for absentee-card ballots, with no electors of their
own: polls with their own type "absentee ballots". Rows dropped: none (the Sprengel file has no total rows; the totals are in the other file). Id = "<DISTRICT_CODE>|<BZ>|<SPR>" (checked unique).
Municipality: the Bezirk (DISTRICT_CODE). Ballot style: Gemeinderatswahl: the Wahlkreis (lists WIFF and PRO stand in some only; a list with 0 votes at every poll of a Wahlkreis is NaN there);
other votes: "all". Type of poll: Gemeinderatswahl: the style (README rule 5); other votes: "Sprengel" or "absentee ballots", a type under 150 polls "other types".
Totals: the publisher's wvb file; facts compares the sums of the polls with the city row and each Wahlkreis row (every list, electors, ballots cast, invalid ballots)."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"at-vie-2020-10-11": ("gr201_99999999_9999_spr.csv", "gr201_99999999_9999_wvb.csv", "Austria, Vienna, municipal council (Gemeinderat), 11 October 2020, by Sprengel", True),
         "at-vie-2019-09-29": ("nr191_spr.csv", "nr191_wvb.csv", "Austria, Vienna part of the National Council election, 29 September 2019, by Sprengel", False),
         "at-vie-2019-05-26": ("eu191_spr.csv", "eu191_wvb.csv", "Austria, Vienna part of the European Parliament election, 26 May 2019, by Sprengel", False)}


def load(p):
    d = pd.read_csv(p, sep=";", encoding="cp1252", dtype=str)
    d.columns = [c.strip() for c in d.columns]
    d = d.loc[:, [c for c in d.columns if c and not c.startswith("Unnamed")]]
    for c in d.columns:
        if c != "Status":
            d[c] = pd.to_numeric(d[c].str.strip(), errors="coerce") if c not in ("NUTS1", "NUTS2", "NUTS3") else d[c]
    return d


def read(root, arg="at-vie-2020-10-11"):
    arg = arg or "at-vie-2020-10-11"
    sp, wv, what, by_wk = FILES[arg]
    d, t = load(Path(root) / arg / sp), load(Path(root) / arg / wv)
    rows_in_file = len(d)
    assert (d["T"] == 4).all()
    opts = list(d.columns[list(d.columns).index("UNG.") + 1:])
    assert "Status" not in opts
    n = len(d)
    V = d[opts].values.astype(float)
    blank = int(np.isnan(V).sum())
    assert blank == 0, "blank cell"
    ids = [f"{int(a)}|{int(b)}|{int(c)}" for a, b, c in zip(d.DISTRICT_CODE.fillna(0), d.BZ, d.SPR)]
    assert len(set(ids)) == n, "poll ids repeat"
    absentee = ((d.SPR == 0) | (d.BZ >= 90)).values
    unit = np.where(absentee, "absentee ballots", "Sprengel")
    wk = d.WK.astype(int).values
    muni = [str(int(x)) if x == x else "none" for x in d.DISTRICT_CODE]
    nan_pairs = 0
    if by_wk:
        for k in set(wk):
            m = wk == k
            z = V[m].sum(axis=0) == 0
            V[np.ix_(m, z)] = np.nan
            nan_pairs += int(z.sum())
        style = [f"Wahlkreis {k:02d}" for k in wk]
        grp = list(style)
    else:
        style = ["all"] * n
        u = pd.Series(unit).value_counts()
        grp = [x if u[x] >= 150 else "other types" for x in unit]
    diffs = {}
    def check(label, mask, row):
        out = {}
        for o, g in zip(opts, np.nansum(V[mask], axis=0)):
            if g != row[o]:
                out[o] = (int(g), int(row[o]))
        for c in ("WBER", "ABG.", "UNG."):
            g = float(d.loc[mask, c].sum())
            if g != row[c]:
                out[c] = (int(g), int(row[c]))
        if out:
            diffs[label] = out
    t1 = t[t["T"] == 1]; assert len(t1) == 1
    check("city", np.ones(n, bool), t1.iloc[0])
    t2 = t[t["T"] == 2]
    for _, r in t2.iterrows():
        check(f"WK {int(r.WK)}", wk == int(r.WK), r)
    facts = {"rows_in_file": rows_in_file, "total_rows_dropped": {"how": "none: the Sprengel file holds only T = 4 rows; totals are in the _wvb file", "count": 0},
             "polls": n, "polls_by_unit_type": {k: int(v) for k, v in pd.Series(unit).value_counts().items()}, "wahlkreise": int(len(set(wk))),
             "blank_cells": blank, "list_wahlkreis_pairs_read_as_NaN": nan_pairs, "valid_votes": float(np.nansum(V)),
             "publisher_city_row_valid_votes": float(t1.iloc[0][opts].sum()),
             "sums_differ_from_publisher_total_rows": diffs, "equals_publisher": {"every_total_row_every_list": not diffs, "total_rows_checked": int(len(t))}}
    # the file's own WBER (electors) and ABG. (ballots cast); the absentee-card units state 0 electors: no figure
    reg = d["WBER"].to_numpy(float); reg = np.where(reg > 0, reg, np.nan)
    return {"turnout": {"registered": reg, "voters": d["ABG."].to_numpy(float)}, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
