"""North Carolina State Board of Elections, "results_pct" (ENRS results by county and precinct), general elections
2020-11-03, 2022-11-08, 2024-11-05. arg: the vote's folder name (us-nc-2020-11-03, us-nc-2022-11-08, us-nc-2024-11-05).

File: results_pct_<yyyymmdd>.zip -> one tab-delimited text file, one row per county, precinct, contest and choice, with the
votes split by way of voting (election day, one stop / early voting, absentee by mail, provisional) and a "Total Votes"
column. This reader uses "Total Votes" (the four ways of voting add up to it on every row).

Poll: county + precinct label (the file's own precinct string; the same label recurs in different counties). Each row of
the file for a poll is one contest and choice, so nothing needs adding across rows. The file has two kinds of precinct,
marked in its "Real Precinct" column: Y = a real precinct, N = an administrative precinct. Administrative precincts are
the places where ballots are counted that cannot be sorted back to the voter's home precinct: county-wide one-stop /
early-voting sites, absentee by mail ("ABSENTEE"), "PROVISIONAL", "TRANSFER" and the like. They are polls of their own
(rule 1 and the README's long-ballot section): not merged into real precincts and not dropped. Type of poll = that
column, published as "real precinct" / "administrative precinct". Real precincts also carry early, mail and provisional
votes in their own rows, as the file sorts them back; these are all inside their "Total Votes".
Rows dropped: none as totals (the file has no total or subtotal rows); the only rows not read are those of contests that
are not held at every poll (county, municipal, district and local contests), and write-in choices (any choice whose name
contains "Write-In": "Write-In (Miscellaneous)" and named write-ins), which are not options (rule 2). Every statewide
contest lists every candidate at every poll, with zeros, so no cell is NaN.
Contests: those present at every poll of the file (they are exactly the contests of contest type S that all 100
counties hold: president, US Senate, governor and the other Council of State offices, statewide judicial seats, and the
2024 constitutional amendment). Statewide contests with only For/Against as choices are questions, named "Q: <title>"
with opts ["For", "Against"]; the rest are named as the file names them. Options = the candidates as the file names them,
in order of first appearance in the file (the file is not sorted by ballot order). Municipality = county.
Ballot style = "all". kind = "mixed". ref = the contest with the most valid votes in the whole file; for that contest,
the contest with the second most (README rule 6).
Statistical noise: NCSBE's layout for the separate "results_precinct_sort" files says noise is purposely added to some
vote totals there; this reader does not use those files, and the layout for results_pct says nothing of noise. Against the
certified statewide totals, 2022 adds up exactly; 2020 and 2024 differ by a few votes per candidate (see VERIFY.txt).
facts: the sums of this file against NCSBE's published certified totals "certified_totals.csv" (made from the
by-contest PDF in the folder): per contest, the sum of all choices including write-ins, and per candidate."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def _load(root, arg):
    d = Path(root) / arg
    z = sorted(d.glob("results_pct_*.zip"))[0]
    with zipfile.ZipFile(z) as zf:
        m = [n for n in zf.namelist() if n.lower().endswith(".txt")][0]
        raw = zf.read(m)
    df = pd.read_csv(io.BytesIO(raw), sep="\t", dtype=str, keep_default_na=False, encoding="latin-1", index_col=False)
    df.columns = [c.strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if not c.startswith("Unnamed")]]
    for c in df.columns:
        df[c] = df[c].str.strip()
    df["v"] = pd.to_numeric(df["Total Votes"])
    return df, z.name, m, d


def read(root, arg):
    df, zname, member, d = _load(root, arg)
    df["poll"] = df["County"] + "|" + df["Precinct"]
    ids = list(pd.unique(df["poll"])); pos = {x: i for i, x in enumerate(ids)}; n = len(ids)
    df["pi"] = df["poll"].map(pos)
    first = df.drop_duplicates("poll").set_index("poll")
    muni = first["County"].reindex(ids).tolist()
    real = df.groupby("poll")["Real Precinct"].nunique()
    grp = first["Real Precinct"].reindex(ids).map({"Y": "real precinct", "N": "administrative precinct"}).fillna("unknown").tolist()
    cover = df.groupby("Contest Group ID")["poll"].nunique()
    held = cover[cover == n].index
    cty = df[df["Contest Type"] == "S"].groupby("Contest Group ID")["County"].nunique()
    s100 = set(cty[cty == df["County"].nunique()].index)
    sub = df[df["Contest Group ID"].isin(held)].copy()
    isw = sub["Choice"].str.contains("write-in", case=False)
    wi = sub[isw]; sub = sub[~isw]
    contests = {}; totals = {}; keys = {}
    for gid, x in sub.groupby("Contest Group ID", sort=False):
        title = x["Contest Name"].iloc[0]
        opts = list(pd.unique(x["Choice"]))
        isq = set(opts) <= {"For", "Against"}
        if isq:
            opts = [o for o in ("For", "Against") if o in opts]
        name = ("Q: " + title) if isq else title
        M = np.full((n, len(opts)), np.nan)
        oi = {o: j for j, o in enumerate(opts)}
        M[x["pi"].values, x["Choice"].map(oi).values] = x["v"].values
        contests[name] = {"opts": opts, "V": M, "ref": None}
        totals[name] = np.nansum(M); keys[name] = (gid, title)
    order = sorted(totals, key=lambda k: -totals[k])
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    # facts: compare with the certified totals file
    facts = {"rows_in_file": int(len(df)), "polls": n, "counties": int(df["County"].nunique()),
             "real_precincts": int(sum(g == "real precinct" for g in grp)), "administrative_precincts": int(sum(g == "administrative precinct" for g in grp)),
             "rows_dropped_as_totals": 0, "rows_not_read_not_held_at_every_poll": int((~df["Contest Group ID"].isin(held)).sum()),
             "write_in_rows_not_options": int(len(wi)), "contests_taken": len(contests),
             "taken_equal_statewide_type_S_in_all_counties": set(held) == s100,
             "precincts_with_mixed_real_flag": int((real > 1).sum()),
             "rows_where_methods_do_not_sum_to_total": None,
             "valid_votes_in_options": {k: int(v) for k, v in totals.items()}}
    vm = [c for c in ("Election Day", "One Stop", "Early Voting", "Absentee by Mail", "Provisional") if c in df.columns]
    facts["rows_where_methods_do_not_sum_to_total"] = int((df[vm].apply(pd.to_numeric).sum(axis=1) != df["v"]).sum())
    cp = d / "certified_totals.csv"
    if cp.exists():
        c = pd.read_csv(cp, dtype={"contest": str, "choice": str})
        c["contest"] = c["contest"].str.strip(); c["choice"] = c["choice"].str.strip()
        allv = df[df["Contest Group ID"].isin(held)].groupby("Contest Name")["v"].sum()
        cs = c.groupby("contest")["total_votes"].sum()
        cmp_ = pd.DataFrame({"file": allv, "cert": cs.reindex(allv.index)})
        facts["contest_sums_vs_certified"] = {"contests": len(cmp_), "exact": int((cmp_.file == cmp_.cert).sum()),
                                             "differ": {k: [int(r.file), None if pd.isna(r.cert) else int(r.cert)] for k, r in cmp_[cmp_.file != cmp_.cert].iterrows()}}
        cand = df[df["Contest Group ID"].isin(held)].groupby(["Contest Name", "Choice"])["v"].sum().reset_index()
        m = cand.merge(c, left_on=["Contest Name", "Choice"], right_on=["contest", "choice"], how="left")
        m = m[m["total_votes"].notna()]
        facts["candidate_sums_vs_certified"] = {"matched_by_name": int(len(m)), "exact": int((m.v == m.total_votes).sum()),
                                               "differ": {f"{r['Contest Name']} / {r['Choice']}": [int(r.v), int(r.total_votes)] for _, r in m[m.v != m.total_votes].iterrows()}}
    return {"name": arg, "tested_on": f"North Carolina general election {arg[-10:]}: statewide contests, results_pct by county and precinct ({zname})",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
