"""Switzerland, National Council (Nationalratswahlen), party votes (Parteistimmen) by municipality, BFS PxWeb table
px-x-1702020000_105 ("Parteistimmen und Parteistaerke seit 1971: Bezirke und Gemeinden"). arg: folder name,
"ch-nat-2023-10-22" (default) or "ch-nat-2019-10-20".
Files in the folder: ch105_<year>.csv (the table as the publisher's API returned it: area, year, party, Parteistimmen;
latin-1; "..." = no value), meta105.json (the table's area codes, in the same order), ch104_<years>.csv (the
publisher's own canton totals of Parteistimmen, used in facts).
Column used: "Parteistimmen" = party votes. These are whole numbers of VOTES (each voter has as many votes as the canton
has seats), NOT voters; the "fiktive Waehlende" (fictional voters, not whole numbers) are not used.
Poll: one area row with a 4-digit code (a municipality, Gemeinde), plus the stand-alone units at 6-digit code 009xxx
("ZH-Ausland-CH", "ZH-Anderes", "BE-Anderes", ...: Swiss voters abroad / other votes counted outside any municipality;
no municipality sits under them). Dropped: the 6-digit rows that have municipalities listed under them
(">> Bezirk ...", ">> Wahlkreis ...", ">> Verwaltungskreis ...", ">> Kanton Uri": district totals), recognised by
code length 6 and not starting 009; counted in facts.
Options: the parties in the file's order (FDP, Mitte, SP, SVP, ... "Uebrige" = all other lists, kept: votes go to it).
"..." (party did not stand in the canton) is NaN. Style: the canton (parties differ by canton). Type of poll: the
canton for municipalities; "<canton> <unit name>" for the stand-alone 009 units (kept inside one style).
Municipality: the district (Bezirk/Wahlkreis/Verwaltungskreis) row's name; the unit itself for 009 units. Kind: lists. ref: None.
Canton of a municipality: the canton of the nearest preceding district row (code digits 3-4 of the 6-digit code).
facts: district rows dropped; the sum of municipality+unit rows per canton and party against the publisher's canton totals (ch104 file);
municipality sums against their district row."""
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"ch-nat-2023-10-22": ("2023", "Switzerland, National Council, 22 October 2023, party votes by municipality"),
         "ch-nat-2019-10-20": ("2019", "Switzerland, National Council, 20 October 2019, party votes by municipality")}
CANTON = ["", "ZH", "BE", "LU", "UR", "SZ", "OW", "NW", "GL", "ZG", "FR", "SO", "BS", "BL", "SH", "AR", "AI", "SG", "GR", "AG", "TG", "TI", "VD", "VS", "NE", "GE", "JU"]
FULL = ["Schweiz", "Zürich", "Bern / Berne", "Luzern", "Uri", "Schwyz", "Obwalden", "Nidwalden", "Glarus", "Zug", "Fribourg / Freiburg", "Solothurn", "Basel-Stadt",
        "Basel-Landschaft", "Schaffhausen", "Appenzell Ausserrhoden", "Appenzell Innerrhoden", "St. Gallen", "Graubünden / Grigioni / Grischun", "Aargau", "Thurgau",
        "Ticino", "Vaud", "Valais / Wallis", "Neuchâtel", "Genève", "Jura"]


def read(root, arg=None):
    arg = arg or "ch-nat-2023-10-22"
    yr, what = FILES[arg]
    d = Path(root) / arg
    meta = json.load(open(d / "meta105.json", encoding="utf-8"))["variables"][0]
    codes, texts = meta["values"], meta["valueTexts"]
    t = pd.read_csv(d / f"ch105_{yr}.csv", encoding="latin-1", dtype=str)
    area, party, val = t.columns[0], "Partei", "Parteistimmen"
    first = list(dict.fromkeys(t[area]))
    assert len(first) == len(codes)
    # the file is latin-1 / the meta is utf-8: match by position, check by the plain ASCII part of the name
    fix = lambda s: "".join(ch for ch in s if ch.isascii())
    assert all(fix(a) == fix(b) for a, b in zip(first, texts)), "area order differs from meta"
    code_of = dict(zip(first, codes))
    w = t.assign(v=pd.to_numeric(t[val].where(t[val] != "..."), errors="coerce")).pivot(index=area, columns=party, values="v")
    parties = list(dict.fromkeys(t[party]))
    w = w.reindex(index=first, columns=parties)
    # keep only parties that have any value in this year
    live = [p for p in parties if w[p].notna().any()]
    w = w[live]
    cur = None; canton = []; dist = []; role = []
    for a in first:
        c = code_of[a]
        if len(c) == 6 and not c.startswith("009"):
            cur = int(c[2:4]); curname = a.replace(">> ", ""); role.append("district"); canton.append(cur); dist.append(curname)
        elif len(c) == 6:
            k = int(c[3:5]); role.append("unit"); canton.append(k); dist.append(a.replace(">> ", ""))
        else:
            role.append("muni"); canton.append(cur); dist.append(curname)
    role = np.array(role); canton = np.array(canton); dist = np.array(dist)
    empty = np.isnan(w.values.astype(float)).all(axis=1) | (np.nan_to_num(w.values.astype(float)).sum(axis=1) == 0)
    drop_empty = (role == "unit") & empty
    # The stand-alone 009 units (Swiss abroad, "Anderes") are not in the publisher's canton totals: the municipalities
    # alone equal those totals exactly. Rule 8 (sums equal the publisher's totals): the units are dropped and counted.
    units_out = (role == "unit") & ~drop_empty
    units_out_votes = float(np.nansum(w.values[units_out].astype(float)))
    keep = role == "muni"
    V = w.values[keep].astype(float)
    idx = [first[i] for i in np.where(keep)[0]]
    ids = [code_of[a] + "|" + a.replace("......", "") for a in idx]
    style = [CANTON[k] for k in canton[keep]]
    grp = [CANTON[k] if r == "muni" else CANTON[k] + " " + a.replace(">> ", "").split("-", 1)[-1] for k, r, a in zip(canton[keep], role[keep], idx)]
    muni = list(dist[keep])
    # checks against the publisher's canton totals
    f104 = [p for p in d.glob("ch104_*.csv")]
    facts = {"rows_in_file": int(len(t)), "areas": len(first), "district_rows_dropped": int((role == "district").sum()), "municipalities": int((role == "muni").sum()),
             "stand_alone_units_with_votes_dropped(not in the publisher's canton totals)": int(units_out.sum()), "votes_in_them": units_out_votes, "empty_stand_alone_units_dropped(no votes at all)": int(drop_empty.sum()), "valid_votes_polls": float(np.nansum(V)), "column_used": "Parteistimmen (whole numbers of votes)"}
    if f104:
        o = pd.read_csv(f104[0], encoding="latin-1", dtype=str)
        o = o[o["Jahr"] == yr]
        o["v"] = pd.to_numeric(o["Parteistimmen"].where(o["Parteistimmen"] != "..."), errors="coerce")
        bad = 0; cells = 0
        for k in range(1, 27):
            sel = (canton[keep] == k) & (role[keep] == "muni")
            for j, p in enumerate(live):
                r = o[(o["Kanton"].map(lambda s: fix(s) == fix(FULL[k]))) & (o["Partei"].map(fix) == fix(p))]
                ov = r["v"].iloc[0] if len(r) else np.nan
                mine = np.nansum(V[sel, j]) if np.isfinite(V[sel, j]).any() else np.nan
                cells += 1
                if not ((np.isnan(ov) and np.isnan(mine)) or ov == mine):
                    bad += 1
        facts["comparison"] = "sum of the 4-digit-code municipality rows per canton and party vs the publisher's canton Parteistimmen; the stand-alone Ausland units are NOT in the publisher's canton totals"; facts["canton_party_cells_compared"] = cells; facts["canton_party_cells_differing"] = bad
        facts["publisher_total_source"] = f104[0].name
    # municipality sums against district rows
    bd = 0; nd = 0
    Wv = w.values.astype(float)
    cur = None
    for i, r in enumerate(role):
        if r == "district":
            kids = [j for j in range(i + 1, len(role)) if role[j] == "muni"]
            kids = [j for j in kids if True]
            # children = consecutive muni rows after this row
            ch = []
            j = i + 1
            while j < len(role) and role[j] == "muni":
                ch.append(j); j += 1
            if ch:
                nd += 1
                a = np.nansum(Wv[ch], axis=0); b = np.nan_to_num(Wv[i])
                if not np.allclose(a, b): bd += 1
    facts["district_rows_with_children"] = nd; facts["district_rows_not_equal_children_sum"] = bd
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": live, "V": V, "ref": None}}, "facts": facts}
