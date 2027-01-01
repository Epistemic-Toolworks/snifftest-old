"""Washington State, statewide OFFICES by precinct (results.vote.wa.gov export): the candidate races that cover the whole
state (President, US Senator, Governor and the other statewide executive offices). arg: the data folder's name, e.g.
"us-wa-2024-11-05". The folder holds <yyyymmdd>_AllStatePrecincts.csv (one row per race x county x precinct x candidate) and
<yyyymmdd>_AllState.csv (the state's own line per race and candidate: the official totals). Same files as us_wa.py reads.

Contests = races listed in AllState.csv with JurisdictionName State Executive, Federal or United States, or Judicial with a
name starting "Supreme Court" (the statewide Supreme Court seats; every other Judicial race is a county or district court), whose lines are
not all answers (the two-answer measures are us_wa.py's) and whose name has no "District" in it (district races are not
statewide). Options = the candidates in the file's order, without the line "WRITE-IN" (many names pooled: not an option, rule 2;
its votes are counted in facts). Races with one candidate besides WRITE-IN (unopposed) are left out and named in facts["unopposed_races_left_out"].
Poll = CountyCode + PrecinctCode, as us_wa.py. Municipality = county code. Style "all". Type of poll: "Countywide" or
"Military" keep that name (the one row for a whole county or for military ballots), others "precinct".
Dropped (rule 1): rows with PrecinctName "Total" and PrecinctCode -1 (a county's total for one race and candidate); rows whose
PrecinctName ends "(*)" (a mark the export does not explain; its count is withheld, the cell is NaN, and facts counts them).
A poll with no row for a race is NaN there. Kind: mixed. ref = the contest with most votes; for that one, the second.
Totals: facts["sums_equal_official"] compares each candidate's sum over the kept rows with the AllState line;
facts["sums_minus_official"] gives the gap; the county Total rows are compared with AllState too."""
from pathlib import Path

import numpy as np
import pandas as pd

ANSWERS = {"APPROVED", "REJECTED", "YES", "NO", "REPEALED", "MAINTAINED", "FOR", "AGAINST"}
OWN_TYPE = {"countywide", "military"}
KEY = ["CountyCode", "PrecinctCode"]
JUR = {"state executive", "federal", "united states"}


def read(root, arg):
    d = Path(root) / arg
    (pp,) = sorted(d.glob("*_AllStatePrecincts.csv")); (sp,) = sorted(d.glob("*_AllState.csv"))
    st = pd.read_csv(sp, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    t = pd.read_csv(pp, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    st["Votes"] = st.Votes.astype("int64"); t["Votes"] = t.Votes.astype("int64")
    total = t.PrecinctCode == "-1"
    assert (t.PrecinctName[total] == "Total").all(), "a Total row not coded -1"
    lines = st.groupby("Race", sort=False).agg(c=("Candidate", list), j=("JurisdictionName", "first"))
    races = [r for r, x in lines.iterrows() if (x.j.strip().lower() in JUR or (x.j.strip().lower() == "judicial" and r.strip().lower().startswith("supreme court")))
             and not all(c.upper() in ANSWERS for c in x.c)
             and "district" not in r.lower() and r in set(t.Race)]
    assert races, f"{arg}: no statewide candidate race"
    m = t[t.Race.isin(races)]
    tot = m[m.PrecinctCode == "-1"]; p = m[m.PrecinctCode != "-1"]
    mark = p.PrecinctName.str.rstrip().str.endswith("(*)")
    kept = p[~mark & (p.Candidate.str.upper() != "WRITE-IN")].copy()
    kept["poll"] = kept.CountyCode + "|" + kept.PrecinctCode
    pollrows = p[~mark].copy(); pollrows["poll"] = pollrows.CountyCode + "|" + pollrows.PrecinctCode
    first = pollrows.drop_duplicates("poll").set_index("poll")
    ids = list(first.index); n = len(ids)
    nm = first.PrecinctName.str.strip()
    grp = np.where(nm.str.lower().isin(OWN_TYPE), nm, "precinct")
    contests, sums, official, wi = {}, {}, {}, {}
    short = {}
    for r in races:
        opts = [c for c in lines.loc[r, "c"] if c.upper() != "WRITE-IN"]
        w = kept[kept.Race == r].pivot(index="poll", columns="Candidate", values="Votes").reindex(ids)[opts]
        contests[r] = {"opts": opts, "V": w.values.astype(float), "ref": None}
        sums[r] = {a: int(w[a].sum()) for a in opts}
        off = st[st.Race == r].set_index("Candidate").Votes
        official[r] = {a: int(off[a]) for a in opts}
        wi[r] = {"state_line": int(off.get("WRITE-IN", 0)), "precinct_rows": int(p[(p.Race == r) & (p.Candidate.str.upper() == "WRITE-IN") & ~mark].Votes.sum())}
        tt = tot[tot.Race == r].groupby("Candidate").Votes.sum()
        short[r] = bool((tt.reindex(off.index) == off).all())
    # an unopposed race (one candidate besides WRITE-IN) is left out and named in facts (19 Dec, PREREGISTRATION)
    unopposed = [r for r, v in contests.items() if len(v["opts"]) < 2]
    for r in unopposed:
        del contests[r]
    valid = {k: float(np.nansum(v["V"])) for k, v in contests.items()}
    order = sorted(valid, key=valid.get, reverse=True)
    for k in contests:
        contests[k]["ref"] = (order[1] if k == order[0] else order[0]) if len(order) > 1 else None
    diff = {q: {a: sums[q][a] - official[q][a] for a in sums[q]} for q in sums}
    facts = {"files": [pp.name, sp.name], "rows_in_file": int(len(t)), "races_taken": list(contests), "unopposed_races_left_out": unopposed, "polls": n, "counties": int(first.CountyCode.nunique()),
             "total_rows_dropped": int(total.sum()), "marked_rows_dropped": {"rows": int(mark.sum()), "votes_in_them": int(p[mark].Votes.sum())},
             "polls_by_type": {str(a): int(v) for a, v in pd.Series(grp).value_counts().items()},
             "write_in_not_an_option": wi, "one_option_races": [],
             "sums": sums, "official": official, "official_source": f"{sp.name}", "sums_minus_official": diff, "sums_equal_official": sums == official,
             "county_total_rows_equal_official_by_race": short}
    ymd = pp.name[:8]
    return {"name": arg, "tested_on": f"United States, Washington, statewide offices, {ymd[:4]}-{ymd[4:6]}-{ymd[6:]}, by precinct", "kind": "mixed",
            "ids": ids, "muni": first.CountyCode.tolist(), "grp": grp.tolist(), "style": ["all"] * n, "contests": contests, "facts": facts}
