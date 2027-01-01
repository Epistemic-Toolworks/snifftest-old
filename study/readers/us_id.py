"""Idaho Secretary of State canvass portal, "Precinct Results" export (canvass.sos.idaho.gov), 2020 search. arg: the data folder's
name, "us-id-2020-11-03". The folder holds idaho_2020_general_precinct.csv: one row per contest id x candidate x precinct, columns
contest_id, election_date, election_type, primary_party, office_name, district_name, candidate_name, is_pseudocandidate,
parent_2_granular_division_name (county), granular_division_name (precinct), votes.

The export named "General" also holds the two primaries of 2020 (10 March and 19 May); only rows with election_type General
(election_date 2020-11-03) are read here (facts count the rows left). The file has no ballot questions and no registered-voters figure.
The file repeats some rows exactly (the county spelled once with and once without a trailing space); each is counted once, the number is in facts.
Rows that are not candidates: candidate_name "Total Ballots Cast" and "Total Votes Cast" (is_pseudocandidate 1), one of each per
contest and precinct. In this file both equal the sum of that precinct's candidate cells in every contest, so they are not an
independent count of voters: no "turnout" is handed over (facts record the check). They are not options and are not polls.

Poll = county + precinct label (the same label recurs in counties; the file's own strings, county stripped of a trailing space).
Some rows leave the county cell blank (33 precinct labels in the general); they are polls of their own under the county name
"(county blank)", as published: no county is guessed. NOTE: in the presidential, Senate and House contests 27 of them carry exactly the same
votes as the precinct of that label in one county ("Bonneville"), where the sheriff and other county contests list those precincts under
that county and again with a blank county; whether these are the same precincts twice is not settled by the file (it states no
totals), so both are kept; facts name the 27. Municipality = county (blank group as above). Type of poll = "absentee" where the
precinct label contains "Absentee" (a poll of its own: not merged, not dropped), else "precinct". Style "all".
Contests = office_name + district_name (a district or county that the file splits into several contest ids by county is one contest
here: the options are the candidates in order of first appearance in the file, a poll in a county where that candidate is not listed is
NaN, not on its ballot). Contests with fewer than two candidates are left out and named in facts. Write-in names the file lists as
ordinary candidates stay options. A blank votes cell (46 in the general) is NaN. Kind: mixed; ref = the contest with the most votes,
and for that one the second. Totals: the file gives no office totals; facts["sums_vs_total_votes_cast_rows"] compares each contest's
option sums with the sum of its "Total Votes Cast" rows."""
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "us-id-2020-11-03"
    d = Path(root) / arg
    t = pd.read_csv(d / "idaho_2020_general_precinct.csv", dtype=str, keep_default_na=False)
    rows_all = len(t)
    g = t[t.election_type == "General"].copy()
    assert set(g.election_date) == {"2020-11-03 00:00:00"}, "the general rows are not all of 3 November 2020"
    rows_general = len(g)
    g["v"] = pd.to_numeric(g.votes.replace("", np.nan), errors="raise")
    g["county"] = g.parent_2_granular_division_name.str.strip()
    g["prec"] = g.granular_division_name.str.strip()
    unresolved = sorted(g.loc[g.county == "", "prec"].unique())
    g.loc[g.county == "", "county"] = "(county blank)"
    g["poll"] = g.county + "|" + g.prec
    # the file repeats some rows exactly (same contest id, candidate, county once its trailing space is stripped, precinct, votes):
    # counted once (rule 1), the number dropped is in facts
    key = ["contest_id", "candidate_name", "county", "prec"]
    dup = g.duplicated(key, keep="first")
    assert not (g[g.duplicated(key, keep=False)].groupby(key).votes.nunique() > 1).any(), "a repeated row with another count"
    n_dup = int(dup.sum()); g = g[~dup]
    cand = g[g.is_pseudocandidate == "0"]
    tv = g[g.candidate_name == "Total Votes Cast"]
    tb = g[g.candidate_name == "Total Ballots Cast"]
    cand = cand.assign(contest=cand.office_name + " " + cand.district_name)
    tv = tv.assign(contest=tv.office_name + " " + tv.district_name)
    opts_all = cand.groupby("contest", sort=False).candidate_name.agg(lambda s: list(dict.fromkeys(s)))
    one = [c for c, o in opts_all.items() if len(o) < 2]
    keep = [c for c, o in opts_all.items() if len(o) >= 2]
    cand = cand[cand.contest.isin(keep)]
    assert not cand.duplicated(["contest", "candidate_name", "poll"]).any(), "a cell twice"
    pollrows = cand.drop_duplicates("poll")
    ids = sorted(pollrows.poll.tolist(), key=lambda s: (s.split("|")[0], s.split("|")[1]))
    # order polls as first seen in the file
    ids = list(dict.fromkeys(cand.poll))
    n = len(ids)
    first = cand.drop_duplicates("poll").set_index("poll").reindex(ids)
    muni = first.county.tolist()
    grp = np.where(first.prec.str.contains("absentee", case=False), "absentee", "precinct").tolist()
    contests, sums, tvsum = {}, {}, {}
    for c in keep:
        o = opts_all[c]
        x = cand[cand.contest == c].pivot(index="poll", columns="candidate_name", values="v").reindex(ids)[o]
        # a poll with no row for the contest is NaN: pivot gives NaN; a blank cell stays NaN too
        contests[c] = {"opts": o, "V": x.values.astype(float), "ref": None}
        sums[c] = {a: int(x[a].sum()) for a in o}
        tvsum[c] = int(tv[tv.contest == c].v.sum())
    valid = {k: float(np.nansum(v["V"])) for k, v in contests.items()}
    order = sorted(valid, key=valid.get, reverse=True)
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    diff = {c: int(sum(sums[c].values()) - tvsum[c]) for c in sums}
    # Total Votes Cast / Total Ballots Cast against the candidate cells, poll by poll
    cs = cand.groupby(["contest", "poll"]).v.sum()
    tvp = tv.groupby(["contest", "poll"]).v.sum().reindex(cs.index)
    tb2 = tb.assign(contest=tb.office_name + " " + tb.district_name)
    tbp = tb2.groupby(["contest", "poll"]).v.sum().reindex(cs.index)
    facts = {"file": "idaho_2020_general_precinct.csv", "rows_in_file": int(rows_all), "rows_general": rows_general,
             "rows_primary_not_read": int(rows_all - rows_general), "repeated_rows_dropped": n_dup, "contest_ids_general": int(g.contest_id.nunique()),
             "contests_taken": len(contests), "contests_left_out_fewer_than_two_candidates": len(one), "polls": n,
             "counties": int(len(set(muni))), "polls_blank_county": int(sum(1 for x in ids if x.startswith("(county blank)|"))),
             "blank_county_precinct_labels": unresolved, "blank_vote_cells": int(g.v.isna().sum()),
             "polls_by_type": {a: int(grp.count(a)) for a in set(grp)},
             "official_totals_in_files": "none (no state or county totals; only per-precinct Total Votes Cast / Total Ballots Cast rows)",
             "sums_minus_total_votes_cast_rows": diff, "sums_equal_total_votes_cast_rows": all(v == 0 for v in diff.values()),
             "total_votes_cast_equals_candidate_sum_cells": f"{int((tvp == cs).sum())} of {len(cs)}",
             "total_ballots_cast_equals_total_votes_cast_cells": f"{int((tbp == tvp).sum())} of {len(cs)}"}
    return {"name": arg, "tested_on": "United States, Idaho, general election 2020-11-03, 123 contests by precinct (primaries in the same export not read)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts}
