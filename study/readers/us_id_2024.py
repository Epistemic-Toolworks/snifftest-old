"""Idaho Secretary of State canvass portal, "Precinct Results" export, 2024 General search (new reader beside us_id, which is left as it is:
it reads a hard-coded 2020 file name). arg: "us-id-2024-11-05". The folder holds idaho_2024_general_precinct.csv (precinct level) and
idaho_2024_general_county.csv (the portal's own county-level export of the same search: the office's totals, used only to check).
Same layout as the 2020 file plus extra columns. The export also holds the 21 May 2024 primary; only election_type General (2024-11-05)
is read. Rows that are not candidates (is_pseudocandidate 1): Total Ballots Cast, Total Votes Cast, Blank Votes, Spoiled Votes, Overvotes,
Undervotes: not options. Poll = county (trailing space stripped) + precinct label; blank-county rows are polls of their own under
"(county blank)", as published (facts name how many repeat another row's votes in one county). Rows repeated exactly (same contest id,
candidate, county, precinct) are counted once; the number is in facts. Contests = office_name + district_name, options in order of first
appearance, a poll where the candidate is not listed is NaN; contests with fewer than two candidates are left out. Blank vote cell: NaN.
Turnout: "voters" = the President contest's Total Ballots Cast row for the poll (NaN where the poll has none); no registered figure in the file.
Facts: sums of each option over the polls against the county export's totals."""
from pathlib import Path

import numpy as np
import pandas as pd


def read(root, arg=None):
    arg = arg or "us-id-2024-11-05"
    d = Path(root) / arg
    t = pd.read_csv(d / "idaho_2024_general_precinct.csv", dtype=str, keep_default_na=False)
    rows_all = len(t)
    g = t[t.election_type == "General"].copy()
    assert set(g.election_date) == {"2024-11-05 00:00:00"}, "general rows not all of 5 November 2024"
    rows_general = len(g)
    g["v"] = pd.to_numeric(g.votes.replace("", np.nan), errors="raise")
    g["county"] = g.parent_2_granular_division_name.str.strip()
    g["prec"] = g.granular_division_name.str.strip()
    g["contest"] = g.office_name.str.strip() + " " + g.district_name.str.strip()
    unresolved = sorted(g.loc[g.county == "", "prec"].unique())
    g.loc[g.county == "", "county"] = "(county blank)"
    g["poll"] = g.county + "|" + g.prec
    key = ["contest_id", "candidate_name", "county", "prec"]
    dup = g.duplicated(key, keep="first")
    assert not (g[g.duplicated(key, keep=False)].groupby(key).votes.nunique() > 1).any(), "a repeated row with another count"
    n_dup = int(dup.sum()); g = g[~dup]
    # blank-county polls whose label and votes equal a county's precinct, in the President contest
    pr = g[(g.office_name == "President") & (g.candidate_name == "Total Ballots Cast")]
    bl = pr[pr.county == "(county blank)"]; co = pr[pr.county != "(county blank)"]
    mm = bl.merge(co, on=["prec", "votes"], suffixes=("", "_c"))
    blank_repeat = {"blank_county_polls_president": int(len(bl)), "same_label_and_ballots_as_a_county_poll": int(len(mm)),
                    "by_county": mm.county_c.value_counts().to_dict()}
    cand = g[g.is_pseudocandidate == "0"]
    opts_all = cand.groupby("contest", sort=False).candidate_name.agg(lambda s: list(dict.fromkeys(s)))
    one = [c for c, o in opts_all.items() if len(o) < 2]
    keep = [c for c, o in opts_all.items() if len(o) >= 2]
    cand = cand[cand.contest.isin(keep)]
    assert not cand.duplicated(["contest", "candidate_name", "poll"]).any(), "a cell twice"
    ids = list(dict.fromkeys(cand.poll))
    n = len(ids)
    first = cand.drop_duplicates("poll").set_index("poll").reindex(ids)
    muni = first.county.tolist()
    grp = np.where(first.prec.str.contains("absentee", case=False), "absentee", "precinct").tolist()
    contests, sums = {}, {}
    for c in keep:
        o = opts_all[c]
        x = cand[cand.contest == c].pivot(index="poll", columns="candidate_name", values="v").reindex(ids)[o]
        contests[c] = {"opts": o, "V": x.values.astype(float), "ref": None}
        sums[c] = {a: int(x[a].sum()) for a in o}
    valid = {k: float(np.nansum(v["V"])) for k, v in contests.items()}
    order = sorted(valid, key=valid.get, reverse=True)
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    # official totals: the county export
    cty = pd.read_csv(d / "idaho_2024_general_county.csv", dtype=str, keep_default_na=False)
    cty = cty[(cty.election_type == "General") & (cty.is_pseudocandidate == "0")].copy()
    cty["contest"] = cty.office_name.str.strip() + " " + cty.district_name.str.strip()
    cty["v"] = pd.to_numeric(cty.votes.replace("", np.nan))
    off = cty.groupby(["contest", "candidate_name"]).v.sum()
    nb = np.array([x != "(county blank)" for x in muni])
    cnt = {"as_read": [0, 0, 0], "blank_county_polls_left_out": [0, 0, 0]}  # equal, differ, not in the county export
    bad = []
    for c in keep:
        for j, a in enumerate(contests[c]["opts"]):
            V = contests[c]["V"][:, j]
            for lab, s_ in (("as_read", float(np.nansum(V))), ("blank_county_polls_left_out", float(np.nansum(V[nb])))):
                if (c, a) not in off.index: cnt[lab][2] += 1
                elif int(off[(c, a)]) == int(s_): cnt[lab][0] += 1
                else:
                    cnt[lab][1] += 1
                    if lab == "as_read" and len(bad) < 6: bad.append((c, a, int(s_), int(off[(c, a)])))
    # voters = President Total Ballots Cast per poll
    tb = g[(g.office_name == "President") & (g.candidate_name == "Total Ballots Cast")].groupby("poll").v.sum()
    voters = tb.reindex(ids).values.astype(float)
    pcs = g[(g.office_name == "President") & (g.is_pseudocandidate == "0")].groupby("poll").v.sum().reindex(ids)
    # turnout is handed over only for contests where one vote is cast per voter: a contest whose median valid/voters over the polls
    # that carry it is above 1.05 (several seats per voter: soil-and-water supervisors, aldermen) or under 0.3 is left out and named
    reg = [float("nan")] * n; turnout = {}; left_out = []
    for c in keep:
        sv = np.nansum(contests[c]["V"], axis=1); m_ = np.isfinite(contests[c]["V"]).any(axis=1) & np.isfinite(voters) & (voters > 0)
        r_ = float(np.median(sv[m_] / voters[m_])) if m_.any() else float("nan")
        if r_ > 1.05 or r_ < 0.3 or not np.isfinite(r_): left_out.append(c)
        else: turnout[c] = {"registered": reg, "voters": voters.tolist()}
    facts = {"turnout_contests_handed_over": len(turnout), "turnout_contests_left_out_ratio_outside_0.3_to_1.05": left_out, "file": "idaho_2024_general_precinct.csv", "rows_in_file": int(rows_all), "rows_general": rows_general,
             "rows_primary_not_read": int(rows_all - rows_general), "repeated_rows_dropped": n_dup,
             "contests_taken": len(contests), "contests_left_out_fewer_than_two_candidates": len(one), "polls": n,
             "counties": int(len(set(muni))), "polls_blank_county": int(sum(1 for x in ids if x.startswith("(county blank)|"))),
             "blank_county_precinct_labels": unresolved, "blank_county_repeat_of_a_county_poll": blank_repeat,
             "blank_vote_cells": int(g.v.isna().sum()), "polls_by_type": {a: int(grp.count(a)) for a in set(grp)},
             "official_totals": "idaho_2024_general_county.csv (the portal's county export)",
             "option_sums_vs_county_export_[equal,differ,not_in_export]": cnt, "first_differences_as_read": bad,
             "president_total_ballots_cast_sum": int(np.nansum(voters)), "president_candidate_sum_sum": int(pcs.sum()),
             "polls_without_president_ballots_row": int(np.isnan(voters).sum())}
    return {"name": arg, "tested_on": "United States, Idaho, general election 2024-11-05, by precinct (May primary in the same export not read)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n, "contests": contests, "facts": facts,
            "turnout": turnout}
