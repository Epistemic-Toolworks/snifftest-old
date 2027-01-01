"""Massachusetts, general elections 2012, 2014, 2016, 2018 and 2022: statewide OFFICES by precinct (Elections Division /
Secretary of the Commonwealth, electionstats.state.ma.us "Download this Election ... including precincts" csv files).
arg: the folder's name: us-ma-2012-11-06, us-ma-2014-11-04, us-ma-2016-11-08, us-ma-2018-11-06, us-ma-2022-11-08.
It reads the layout of us_ma20.py (not edited; same rules, read its docstring), one file per office, named
"PD43+__<year>_<Office>_General_Election_including_precincts.csv": columns City/Town, Ward, Pct, one column per candidate (ticket),
"All Others", Blanks, "Total Votes Cast"; a second header row of party names (dropped, empty City/Town, Ward and Pct); a last
row "TOTALS" (the publisher's state total, dropped, and held against the precinct sums). Offices found in the folder: President
(2012, 2016), U.S. Senate (2012, 2014, 2018), Governor, Attorney General, Secretary of the Commonwealth, Treasurer, Auditor
(2014, 2018, 2022). The ballot questions of these votes are not in the folders (scored from another project's tables).
Poll = City/Town + Ward + Pct, the publisher's own keys (Ward is "-" where a town has none); every file has the same polls
(checked). Municipality = City/Town. Style "all"; type of poll "all" (no column). Options = the candidates or tickets as the file
names them, in the file's order ("Obama/ Biden" for a ticket). "All Others" (write-ins) and Blanks are not options (rule 2).
One column is a named write-in tally and is NOT an option: 2014 U.S. Senate "Brian R. Muello" (6 votes; the publisher's page labels him "(Write-In)"; listed in facts under named_write_in_columns_not_options). Otherwise the file's candidate columns are the candidates on the ballot (
2018's Shiva Ayyadurai is on the 2018 ballot as an independent and is an option; in the 2020 file he is a write-in).
Kind: mixed where the folder holds two or more offices, lists where it holds one (2016: President only).
Totals: each file's TOTALS row; facts holds the column sums of the precinct rows against it, per column, and says whether all
are equal. ref: the contest with the most valid votes in the file; for that one the second (README rule 6)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd


NAMED_WRITE_INS = {("us-ma-2014-11-04", "U.S. Senate", "Brian R. Muello")}


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def _office(p):
    m = re.search(r"__\d{4}_(.+)_General_Election_including_precincts\.csv$", p.name)
    assert m, p.name
    return m.group(1).replace("U_S_Senate", "U.S. Senate").replace("_", " ")


def read(root, arg):
    d = Path(root) / arg
    files = {_office(p): p for p in sorted(d.glob("*_General_Election_including_precincts.csv"))}
    assert files, arg
    tabs, optcols, facts_c = {}, {}, {}
    named_wi = {}
    for name, p in files.items():
        t = pd.read_csv(p, dtype=str, keep_default_na=False)
        t.columns = [c.strip() for c in t.columns]
        t = t.rename(columns={t.columns[0]: "Locality"})
        rows = len(t)
        tot = t.Locality.str.strip().str.upper() == "TOTALS"
        hdr = (t.Locality.str.strip() == "") & (t.Ward.str.strip() == "") & (t.Pct.str.strip() == "")
        u = t[~tot & ~hdr].copy()
        u["poll"] = u.Locality + "|" + u.Ward + "|" + u.Pct
        assert not u.poll.duplicated().any(), p.name
        # a candidate the publisher's own page labels "(Write-In)" is a write-in tally, not an option (rule 2):
        # 2014 U.S. Senate "Brian R. Muello" (6 votes; electionstats.state.ma.us shows him as "(Write-In)"; Wikipedia's write-in
        # total 3,078 = All Others 3,072 + his 6). Added by the checker, 19 Dec 2026.
        wi = [c for c in u.columns if (arg, name, c) in NAMED_WRITE_INS]
        cols = [c for c in u.columns if c not in ("Locality", "Ward", "Pct", "poll", "All Others", "Blanks", "Total Votes Cast") and c not in wi]
        named_wi[name] = {c: None for c in wi}
        num = [c for c in u.columns if c not in ("Locality", "Ward", "Pct", "poll")]
        for c in num:
            u[c] = _num(u[c])
        off = {c: int(_num(t.loc[tot, c]).sum()) for c in num}
        sums = {c: int(u[c].sum()) for c in num}
        for c in named_wi[name]:
            named_wi[name][c] = int(u[c].sum())
        facts_c[name] = {"named_write_in_columns_not_options": dict(named_wi[name]), "file": p.name, "rows_in_file": rows, "total_rows_dropped": int(tot.sum()), "party_header_rows_dropped": int(hdr.sum()),
                         "precinct_rows": int(len(u)), "blank_count_cells": int(u[num].isna().sum().sum()), "sums_equal_official": sums == off,
                         "official_totals_row": off, "differences": {c: [sums[c], off[c]] for c in num if sums[c] != off[c]}}
        tabs[name] = u.set_index("poll"); optcols[name] = cols
    first = next(iter(tabs))
    ids = list(tabs[first].index)
    for n_, u in tabs.items():
        assert set(u.index) == set(ids), n_
    contests, tv, turnout = {}, {}, {}
    for name, u in tabs.items():
        w = u.reindex(ids)
        contests[name] = {"opts": optcols[name], "V": w[optcols[name]].values.astype(float), "ref": None}
        turnout[name] = {"voters": w["Total Votes Cast"].to_numpy(float)}     # the file's own "Total Votes Cast" cell (candidates + All Others + Blanks); no registered-voters column
        tv[name] = float(np.nansum(contests[name]["V"]))
    order = sorted(tv, key=lambda k: -tv[k])
    for k in contests:
        contests[k]["ref"] = (order[1] if k == order[0] else order[0]) if len(order) > 1 else None
    muni = tabs[first].reindex(ids)["Locality"].tolist()
    facts = {"polls": len(ids), "municipalities": len(set(muni)), "contests": facts_c,
             "sums_equal_official": all(v["sums_equal_official"] for v in facts_c.values()),
             "valid_votes_in_options": {k: int(v) for k, v in tv.items()}}
    return {"name": arg, "tested_on": f"United States, Massachusetts, {arg[-10:]}: " + ", ".join(contests) + ", by precinct",
            "kind": "mixed" if len(contests) > 1 else "lists", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": contests, "facts": facts, "turnout": turnout}
