"""Massachusetts, general election 2020-11-03, statewide contests by precinct (Elections Division / Secretary of the
Commonwealth, electionstats.state.ma.us "Download this Election ... including precincts" csv files). arg: us-ma-2020-11-03.

Files (inside the folder, names as the site gave them): President, U.S. Senate, Statewide Question 1, Statewide Question 2
(each "..._including_precincts.csv"). Columns: City/Town (or Locality), Ward, Pct, one column per candidate (or Yes, No),
"All Others" (office files), Blanks, Total Votes Cast.
Kind: mixed. Style "all", type of poll "all" (no column for it). Municipality = City/Town (Locality).
Poll: City/Town + Ward + Pct, the publisher's own keys, as the files give them; the files are joined on them. Wards are "-"
where a town has none. Every file has the same polls (2,173 precincts; checked, see facts).
Rows dropped: the row with City/Town "TOTALS" (the last row of each file) is the publisher's state total and is dropped; the
office files also have a second header row (party names, empty City/Town, Ward and Pct) which is dropped. Nothing else.
Options: the candidates printed on the ballot, as the file names them, in the file's order. "All Others" (write-in votes)
and Blanks are not options (rule 2). The U.S. Senate file also has a column "Shiva Ayyadurai": a write-in tally (the
publisher's candidate key on the election's own page, electionstats.state.ma.us/elections/view/140755, lists him as
"Write-In"; the csv's party row says "Republican", the party he ran for in the primary). It is not an option (rule 2, as
the other United States readers treat named write-ins): 17 towns report 0 in it (New Bedford and Medford among them), and
"All Others" is 0.73% of those towns' ballots against 0.19% elsewhere, so the column is not a full count of his votes.
Its sum is kept in facts. Questions Q1, Q2: options Yes, No; Blanks not an option.
Contests: all four are held at every precinct of the state (the files cover all 2,173 precincts).
Totals: each file's TOTALS row; facts holds the column sums of the precinct rows against it, per column.
ref: the contest with the most valid votes in the file; for that one the second (README rule 6)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd


# columns that are a named write-in tally, not a candidate on the ballot (see the docstring for the publisher's own words)
WRITE_IN = {"U.S. Senate": ["Shiva Ayyadurai"]}


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.strip(), errors="coerce")


def read(root, arg):
    offices = arg.endswith(":offices"); arg = arg.split(":")[0]      # ":offices": the two questions are left out (already scored from another project's table of this vote)
    d = Path(root) / arg
    files = {"President": sorted(d.glob("*President*including_precincts.csv"))[0],
             "U.S. Senate": sorted(d.glob("*U_S_Senate*including_precincts.csv"))[0],
             "Q1": sorted(d.glob("*Statewide_Question_1*including_precincts.csv"))[0],
             "Q2": sorted(d.glob("*Statewide_Question_2*including_precincts.csv"))[0]}
    if offices:
        files = {k: v for k, v in files.items() if not k.startswith("Q")}
    tabs, optcols, facts_c = {}, {}, {}
    for name, p in files.items():
        t = pd.read_csv(p, dtype=str, keep_default_na=False)
        t.columns = [c.strip() for c in t.columns]
        loc = t.columns[0]
        t = t.rename(columns={loc: "Locality"})
        rows = len(t)
        tot = t.Locality.str.strip().str.upper() == "TOTALS"
        hdr = (t.Locality.str.strip() == "") & (t.Ward.str.strip() == "") & (t.Pct.str.strip() == "")
        u = t[~tot & ~hdr].copy()
        u["poll"] = u.Locality + "|" + u.Ward + "|" + u.Pct
        assert not u.poll.duplicated().any(), p.name
        wi = WRITE_IN.get(name, [])
        assert all(c in u.columns for c in wi), (p.name, wi)
        cols = [c for c in u.columns if c not in ("Locality", "Ward", "Pct", "poll", "All Others", "Blanks", "Total Votes Cast") and c not in wi]
        num = [c for c in u.columns if c not in ("Locality", "Ward", "Pct", "poll")]
        for c in num:
            u[c] = _num(u[c])
        off = {c: int(_num(t.loc[tot, c]).sum()) for c in num}
        sums = {c: int(u[c].sum()) for c in num}
        blank_cells = int(u[num].isna().sum().sum())
        facts_c[name] = {"file": p.name, "rows_in_file": rows, "total_rows_dropped": int(tot.sum()), "party_header_rows_dropped": int(hdr.sum()),
                         "precinct_rows": int(len(u)), "blank_count_cells": blank_cells, "sums_equal_official": sums == off,
                         "write_in_candidate_columns_not_options": {c: {"votes": sums[c], "precincts_with_0": int((u[c] == 0).sum())} for c in wi},
                         "differences": {c: [sums[c], off[c]] for c in num if sums[c] != off[c]}}
        tabs[name] = u.set_index("poll"); optcols[name] = cols
    ids = list(tabs["President"].index)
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
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    muni = tabs["President"].reindex(ids)["Locality"].tolist()
    facts = {"polls": len(ids), "municipalities": len(set(muni)), "contests": facts_c,
             "sums_equal_official": all(v["sums_equal_official"] for v in facts_c.values()),
             "valid_votes_in_options": {k: int(v) for k, v in tv.items()}, "questions_left_out_offices_only": bool(offices)}
    return {"name": arg, "tested_on": "United States, Massachusetts, 2020-11-03: President, U.S. Senate" + ("" if offices else ", Questions 1 and 2") + ", by precinct",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids), "contests": contests, "facts": facts, "turnout": turnout}
