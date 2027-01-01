"""North Carolina State Board of Elections, "results_pct" (ENRS results by county and precinct) for the general elections
of 2008, 2010, 2012, 2014, 2016 and the statewide primaries of 2016-03-15 and 2018-05-08. arg: the vote's folder name
(us-nc-2008-11-04, us-nc-2010-11-02, us-nc-2012-11-06, us-nc-2014-11-04, us-nc-2016-11-08, us-nc-2016-03-15,
us-nc-2018-05-08). (The general elections 2018 and 2026 and the primaries 2020 to 2026 have the layout us_nc.py reads,
with its "Real Precinct" column; the two primaries here have the 2014 / 2016 layout without it.)
In a primary every party's contest is its own contest, named by the file with the party in brackets, e.g. "US SENATE (REP)".

File: results_pct_<yyyymmdd>.zip -> one text file, one row per county, precinct, contest and choice, votes split by way
of voting and a total column. Three layouts, told apart by the header:
  2014-2018 (to 2018-05-08)   tab-delimited; County, Precinct, Contest Group ID, Contest Type, Contest Name, Choice, Total Votes,
               votes by Election Day / One Stop / Absentee by Mail / Provisional (no "Real Precinct" column);
  2010, 2012   comma-delimited; county, precinct, contest_type, contest, choice, "total votes", Election Day / One Stop /
               Absentee by Mail / Provisional;
  2008         comma-delimited as 2010 but the ways of voting are Election Day / Absentee / One Stop / Provisional.
This reader uses the total column ("Total Votes" / "total votes"); facts says on how many rows the ways of voting add up
to it. Encoding Windows-1252 (read as latin-1).

Poll: county + precinct label (the file's own string; the same label recurs in different counties). Each row is one
contest and choice at a poll, so nothing is added across rows. A poll that has no row of any statewide contest (2016:
UNION|???, one all-zero row of a district court contest) is kept and is NaN in every contest taken. The files have no column that says which precincts are
real. They contain, as the 2018 and later files do, county-wide rows for the ballots that cannot be sorted back to a
home precinct (one-stop / early voting, absentee by mail, provisional, transfer, curbside). These are polls of their own
(rule 1; README "long ballots"): not merged, not dropped. Type of poll: there is no column for it, so it is read off the
label, and only off a closed list of whole labels (after upper-casing, removing a trailing number or #number):
ABSENTEE, ABSENTEE BY MAIL, ABSENTEE MAIL, PROVISIONAL(S), ONE STOP, ONESTOP, TRANSFER(S), CURBSIDE,
CURBSIDE ELECTION DAY -> "administrative precinct"; every other label -> "real precinct". (A county that names such a
site otherwise, e.g. "OS BOE", "ABS/PROV/CURB 2", is typed "real precinct": the files do not say.) This is the reader's
reading of the labels, as the later files' Real Precinct column marks the same labels "N"; facts gives the counts.
Rows dropped: none as totals (no total or subtotal rows in the files). Rows not read: contests not held in all counties
(county, municipal, district and local contests), contests whose choices are not listed at every poll, "STRAIGHT PARTY"
(2008-2012: a mark for a party line, counted on top of the votes for offices, not a vote for an office or a measure; it
is named in facts), and write-in choices (a choice named "Write-in" in any capitalisation), which are not options (rule 2).
Contests taken: contest type S (state jurisdiction) held in all 100 counties, with the same choices at every poll that carries
it (in a general election every poll carries it; in a primary the polls of one party's ballots carry only that party's contests,
and the other parties' cells are NaN): president, US Senate, governor and the other Council of State offices, statewide judicial seats and statewide
constitutional amendments. A statewide contest with only For / Against is a question, named "Q: <title>", options
["For", "Against"]; the others are named as the file names them. Options = choices in order of first appearance.
Municipality = county. Ballot style "all". kind = "mixed". ref = the contest with most valid votes in the whole file; for
that one, the second.
Contest names that recur with different Contest Group IDs (2014, 2016) are kept apart by group id (the title is the
name, with the id appended only when two taken contests share a title).

TOTALS CHECK. NCSBE publishes no canvass or certified-totals document for these five elections that this study could
find (its Canvass PDFs on dl.ncsbe.gov start with the 2018 general election; the ENRS folder of each of these votes
holds the same precinct data, absentee and voter lists only). So facts cannot say the sums equal the publisher's totals.
What facts does say, from the file alone: on every row the ways of voting add up to the total column; every statewide
contest is held in all 100 counties; the sums per contest and per option. The folder holds no totals file."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ADMIN = re.compile(r"^(ABSENTEE( BY)?( MAIL)?|PROVISIONALS?|ONE ?STOP|TRANSFERS?|CURBSIDE( ELECTION DAY)?)$")


def _load(root, arg):
    d = Path(root) / arg
    z = sorted(d.glob("results_pct_*.zip"))[0]
    with zipfile.ZipFile(z) as zf:
        m = [n for n in zf.namelist() if n.lower().endswith(".txt")][0]
        raw = zf.read(m)
    tab = raw[:2000].count(b"\t") > raw[:2000].count(b",")        # 2014 onward: tab-delimited; 2008-2012: comma-delimited
    df = pd.read_csv(io.BytesIO(raw), sep="\t" if tab else ",", dtype=str, keep_default_na=False, encoding="latin-1", index_col=False)
    df.columns = [c.strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if not c.startswith("Unnamed")]]
    for c in df.columns:
        df[c] = df[c].str.strip()
    if tab:
        df = df.rename(columns={"County": "county", "Precinct": "precinct", "Contest Type": "contest_type", "Contest Name": "contest",
                                "Choice": "choice", "Total Votes": "total", "Contest Group ID": "gid"})
    else:
        df = df.rename(columns={"total votes": "total"})
        df["gid"] = df["contest"]
    df["v"] = pd.to_numeric(df["total"])
    return df, z.name, m


def _label_type(p):
    key = re.sub(r"\s*#?\d+$", "", p.upper().strip())
    return "administrative precinct" if ADMIN.match(key) else "real precinct"


def read(root, arg):
    df, zname, member = _load(root, arg)
    df["poll"] = df["county"] + "|" + df["precinct"]
    ids = list(pd.unique(df["poll"])); pos = {x: i for i, x in enumerate(ids)}; n = len(ids)
    df["pi"] = df["poll"].map(pos)
    first = df.drop_duplicates("poll").set_index("poll")
    muni = first["county"].reindex(ids).tolist()
    grp = [_label_type(p) for p in first["precinct"].reindex(ids)]
    ncounty = df["county"].nunique()
    stype = df[df["contest_type"] == "S"]
    s100 = set(stype.groupby("gid")["county"].nunique().loc[lambda s: s == ncounty].index)
    # A contest is taken if it is type S and is held in all counties. Where a poll does not carry it (a poll of one party's
    # ballots in a primary, e.g. MECKLENBURG|ABSENTEE BY MAIL REP; the 2016 general's UNION|???, one all-zero row of a
    # district court contest) the cell is NaN, "not on the ballot there". Its choices must be listed at every poll that carries it.
    held = s100
    carries = df[df["gid"].isin(s100)].groupby("gid")["poll"].nunique()
    in_every_poll = sorted(g for g in s100 if carries.get(g, 0) == n)
    with_stat = set(df.loc[df["gid"].isin(s100), "poll"])
    stub_polls = [p for p in ids if p not in with_stat]
    sub = df[df["gid"].isin(held) & (df["contest_type"] == "S")].copy()
    left_out = {}
    isw = sub["choice"].str.contains("write-in", case=False)
    wi = sub[isw]; sub = sub[~isw]
    contests, totals, left_gids = {}, {}, []
    titles = sub.drop_duplicates("gid").set_index("gid")["contest"]
    dup_titles = titles[titles.duplicated(keep=False)].index
    for gid, x in sub.groupby("gid", sort=False):
        title = x["contest"].iloc[0]
        if title.upper().startswith("STRAIGHT PARTY"):
            left_out[title] = "party-line mark, not a vote for an office or a measure"; left_gids.append(gid); continue
        opts = list(pd.unique(x["choice"]))
        if (x.groupby("choice")["poll"].nunique() < x["poll"].nunique()).any():
            left_out[title] = "choices not listed at every poll that carries the contest"; left_gids.append(gid); continue
        if x.duplicated(["poll", "choice"]).any():
            left_out[title] = "a choice repeats at a poll"; left_gids.append(gid); continue
        isq = set(opts) <= {"For", "Against"}
        if isq:
            opts = [o for o in ("For", "Against") if o in opts]
        name = ("Q: " + title) if isq else title
        if gid in dup_titles: name += f" [{gid}]"
        M = np.full((n, len(opts)), np.nan); oi = {o: j for j, o in enumerate(opts)}
        M[x["pi"].values, x["choice"].map(oi).values] = x["v"].values
        contests[name] = {"opts": opts, "V": M, "ref": None}; totals[name] = float(np.nansum(M))
    assert contests, f"{arg}: no contest taken"
    order = sorted(totals, key=lambda k: -totals[k])
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    ways = [c for c in ("Election Day", "One Stop", "Absentee by Mail", "Absentee / One Stop", "Provisional") if c in df.columns]
    off = int((df[ways].apply(pd.to_numeric).sum(axis=1) != df["v"]).sum())
    facts = {"file": f"{zname} / {member}", "rows_in_file": int(len(df)), "polls": n, "polls_without_any_row_of_a_contest_held_in_all_counties_NaN_everywhere": stub_polls, "counties": int(ncounty),
             "polls_typed_administrative_by_label": int(sum(g == "administrative precinct" for g in grp)),
             "polls_typed_real_by_label": int(sum(g == "real precinct" for g in grp)),
             "rows_dropped_as_totals": 0, "rows_not_read_not_type_S_in_all_counties": int((~(df["gid"].isin(held) & (df["contest_type"] == "S"))).sum()),
             "write_in_rows_not_options": int(len(wi)), "contests_taken": len(contests), "contests_left_out_among_candidates": left_out,
             "contests_type_S_in_all_counties": len(s100), "of_which_carried_by_every_poll": len(in_every_poll),
             "contests_taken_plus_left_out_equal_type_S_in_all_counties": len(contests) + sum(1 for _ in left_gids) == len(s100) - len(set(s100) - set(sub["gid"])),
             "ways_of_voting_columns": ways, "rows_where_ways_do_not_sum_to_total": off,
             "valid_votes_in_options": {k: int(v) for k, v in totals.items()},
             "one_option_contests": [k for k, v in contests.items() if len(v["opts"]) == 1],
             "publisher_totals": "none found: no canvass / certified totals document or file for this vote on dl.ncsbe.gov (Canvass PDFs begin with 2018); sums NOT compared with a publisher total"}
    # a race with one option has nothing to compare and the fixed engine cannot read it: left out here, listed in facts (19 Dec, PREREGISTRATION)
    _one = [k for k, c in contests.items() if len(c["opts"]) < 2]
    for k in _one:
        del contests[k]
    for c in contests.values():
        if c.get("ref") in _one:
            c["ref"] = next((k for k in contests if contests[k] is not c), None)
    facts["unopposed_races_left_out"] = _one
    return {"name": arg, "tested_on": f"North Carolina general election {arg[-10:]}: statewide contests, results_pct by county and precinct ({zname})",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
