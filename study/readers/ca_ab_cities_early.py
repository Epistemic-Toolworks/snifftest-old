"""City of Calgary general election 21 Oct 2013 and City of Edmonton general elections 21 Oct 2013 and 18 Oct 2010, mayor, by voting
station, from the cities' open data portals (data.calgary.ca, data.edmonton.ca; public SODA CSV exports). The same kind of file as
ca_ab_calgary.py / ca_ab_edmonton.py (which name only their own votes), written as a new reader for the older votes.
arg: the data folder's name: ca-ab-calgary-2013-10-21, ca-ab-edmonton-2013-10-21 or ca-ab-edmonton-2010-10-18.
Calgary 2013 (official_results_by_station_2013.csv, dataset fhmw-xp86): long format ward, voting_station, voting_station_id, ballot_name,
  votes, office. Poll (rule 1) = the pair (ward, voting_station_id) holding a MAYOR row: 252 stations ("ward" 0 = the City's own label
  for 25 city-wide stations: advance, hospital, special). No total or subtotal rows exist. Type of poll "all" (no column).
  Municipality = ward as published. LEFT OUT: councillor and school-trustee rows.
  The publisher's own totals: official_results_citywide_2013.csv (dataset ibk8-8j45, a snapshot timed 2013-10-25 12:01): per-ward
  totals and the ward-0 row (city total, with the ward 0 city-wide stations), 9 mayor candidates. facts says by how much the stations
  differ (they differ in wards 6 and 13, see facts). Why: this station file is wrong at two stations (6|604 holds 1..9 in place of
  counts; 13|1307 has no row for two candidates, whose cells stay empty (NaN), named in facts). The City's Excel edition of the same
  table (item ukh2-ga25, not in the folder) holds the right figures and adds to the publisher's totals. Nothing is corrected here.
Edmonton 2013 (official_results_by_voting_station_2013.csv, dataset h9v5-2eis): long format, one row per station x contest x candidate;
  poll = voting_station_description (279 stations, all unique); mayor rows are the contest "Mayor" (ward_name "City Wide"); candidates
  as "SURNAME, First"; "Over Votes" and "Under Votes" rows are not options (rule 2: set aside, their sums in facts). Type of poll = the
  file's voting_station_type (Regular, City Wide, Institutional Mobile). Municipality = the ward named on the same station's
  Councillor rows (one ward), else "City Wide". Totals: official_results_summary_2013.csv (dataset b6ng-fzk2, "reported_at Monday,
  October 21, 2013 10:16 pm", 279 of 279 stations reporting): city totals per candidate.
Edmonton 2010 (official_results_2010.csv, dataset yznh-9n2u): long format; racename "Mayor"; poll = stationname (321 stations, unique);
  candidatename as given (first name first); "Over Votes"/"Under Votes" set aside as above. Type of poll = the file's own
  stationtypesortorder code, written "type 1", "type 2", "type 5", "type 9" (by the station names: 1 = numbered election-day stations,
  2 = ward "Advance Voting Station", 5 = "Voting Station 2xx" seniors/institutional stations, 9 = "City Wide Advance/Hospital/Special"
  rows; the meaning of the codes is read from the names, the file does not define them). Municipality = wardname of the same station's
  Councillor rows, else "City Wide" (one station, "Ward 3 Voting Station 201", holds Councillor rows of two wards, 3 and 7). No totals
  file exists in the City's portal for 2010: the sums are not compared with a publisher's totals here.
Options (rule 2): candidates in the file's order of first appearance. Ballot style "all". Kind lists. ref None."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "ca-ab-calgary-2013-10-21": ("Calgary, general election, 21 Oct 2013, mayor, by voting station", "official_results_by_station_2013.csv"),
    "ca-ab-edmonton-2013-10-21": ("Edmonton, general election, 21 Oct 2013, mayor, by voting station", "official_results_by_voting_station_2013.csv"),
    "ca-ab-edmonton-2010-10-18": ("Edmonton, general election, 18 Oct 2010, mayor, by voting station", "official_results_2010.csv"),
}


def _wide(m, opts):
    pos = {p: i for i, p in enumerate(pd.unique(m.poll))}
    M = np.full((len(pos), len(opts)), np.nan)
    assert not m.duplicated(["poll", "cand"]).any(), "a candidate repeats at one poll"
    M[m.poll.map(pos).values, m.cand.map({o: i for i, o in enumerate(opts)}).values] = m.v.values
    return list(pos), M


def read(root, arg="ca-ab-calgary-2013-10-21"):
    arg = arg or "ca-ab-calgary-2013-10-21"
    what, fname = FILES[arg]
    base = Path(root) / arg
    d = pd.read_csv(base / fname, dtype=str, keep_default_na=False)
    facts = {"rows_in_file": int(len(d)), "rows_dropped_as_totals": 0}
    if arg.startswith("ca-ab-calgary"):
        d["v"] = pd.to_numeric(d.votes); assert d.v.notna().all()
        m = d[d.office == "MAYOR"].copy(); m["poll"] = m.ward + "|" + m.voting_station_id; m["cand"] = m.ballot_name
        m["muni"] = m.ward; m["typ"] = "all"
        sets = {}
    else:
        if arg.endswith("2013-10-21"):
            d["v"] = pd.to_numeric(d.votes_received)
            d["cname"] = (d.candidate_last_name.str.strip() + ", " + d.candidate_first_name.str.strip()).str.strip(", ")
            m = d[d.contest_name.str.strip() == "Mayor"].copy(); m["poll"] = m.voting_station_description
            m["typ"] = m.voting_station_type; stn, ward = "voting_station_description", "ward_name"
            ctr = d[d.contest_name.str.strip() == "Councillor"]; cw = ctr.groupby(stn)[ward].agg(lambda s: sorted(set(s)))
        else:
            d["v"] = pd.to_numeric(d.votesreceived); d["cname"] = d.candidatename.str.strip()
            m = d[d.racename.str.strip() == "Mayor"].copy(); m["poll"] = m.stationname
            m["typ"] = "type " + m.stationtypesortorder; stn, ward = "stationname", "wardname"
            ctr = d[d.racename.str.strip() == "Councillor"]; cw = ctr.groupby(stn)[ward].agg(lambda s: sorted(set(s)))
        assert d.v.notna().all()
        m["cand"] = m.cname
        sets = {k: int(m[m.cand == k].v.sum()) for k in ("Over Votes", "Under Votes", "Over Votes, ", "Under Votes, ")}
        sets = {k.strip(", "): v for k, v in sets.items() if v}
        m = m[~m.cand.isin(["Over Votes", "Under Votes"])].copy()
        stationkey = m[stn] if arg.endswith("2013-10-21") else m[stn]
        m["muni"] = [cw.get(s, ["City Wide"])[0] if len(cw.get(s, [])) == 1 else "City Wide" for s in stationkey]
    polls = m.drop_duplicates("poll")
    opts = list(pd.unique(m.cand))
    ids, M = _wide(m, opts)
    pm = polls.set_index("poll"); n = len(ids)
    ecol = {"ca-ab-edmonton-2013-10-21": "eligible_voters_in_ward", "ca-ab-edmonton-2010-10-18": "eligiblevoters"}.get(arg)   # varies by station (blank at pooled ones); Calgary 2013 has none
    out = {"turnout": {"registered": pd.to_numeric(pm.loc[ids, ecol].replace("", np.nan), errors="coerce").to_numpy(float)}} if ecol else {}
    facts.update({"polls": n, "candidates": len(opts), "valid_votes": int(np.nansum(M)), "over_under_votes_set_aside": sets,
                  "other_contests_in_file_left_out": True})
    # a station with no row for a candidate: the cell stays empty (NaN), it is not read as 0; named here so that it is not silent
    facts["polls_with_no_row_for_a_candidate (cell left empty, not 0: the file publishes no number there)"] = {
        ids[i]: [opts[j] for j in np.where(np.isnan(M[i]))[0]] for i in np.where(np.isnan(M).any(axis=1))[0]}
    sums = pd.Series(np.nansum(M, axis=0), index=opts)
    if arg == "ca-ab-calgary-2013-10-21":
        c = pd.read_csv(base / "official_results_citywide_2013.csv", dtype=str, keep_default_na=False)
        c = c[c.office == "Mayor"].copy(); c["v"] = pd.to_numeric(c.total_votes)
        city = c[c.ward == "0"].set_index("candidate_name").v
        facts["publisher_city_row_ward0_vs_station_sums (candidate: stations, publisher)"] = {k: (int(sums[k]), int(city[k])) for k in opts if sums[k] != city[k]}
        byward = {}
        mw = m.groupby(["ward", "cand"]).v.sum()
        for w, g in c[c.ward != "0"].groupby("ward"):
            diff = {r.candidate_name: (int(mw.get((w, r.candidate_name), 0)), int(r.v)) for r in g.itertuples() if mw.get((w, r.candidate_name), 0) != r.v}
            if diff: byward[w] = diff
        facts["wards_where_stations_differ_from_publisher_ward_rows (candidate: stations, publisher)"] = byward
        facts["station_count_per_publisher_total_ward_stations_ok"] = bool(
            (m.drop_duplicates("poll").groupby("ward").size().to_dict() == {str(w): int(x) for w, x in c.drop_duplicates("ward").set_index("ward").total_ward_stations.items() if w != "0"} | {"0": 25}))
        facts["note"] = ("publisher rows give ward 0 (city-wide stations) as the city total; ward rows 1-14 add to the city total minus the "
                         "ward-0 stations; the city row is a snapshot of 2013-10-25 12:01")
        facts["why_the_sums_differ (checked 2026-12-19, not computed here)"] = (
            "this station file is wrong at two stations. Set beside the City's Excel edition of the same table (Open Calgary item "
            "ukh2-ga25, Election_Results_By_Station_For_Ward.xls, saved 2013-11-05, not in this folder) it is equal at 250 of 252 "
            "stations. 6|604: this file holds 1, 2, 3, 4, 8, 5, 6, 7, 9 (45 votes, what looks like a running number, not a count); "
            "the Excel edition holds 1,709 votes there (Nenshi 1,214, Lord 440). 13|1307: this file has no row for Nenshi (Excel "
            "1,327) or Heather (Excel 17). The Excel edition adds to the publisher's ward rows and city row exactly (262,577). "
            "Nothing is corrected here: the table is this file as published")
    elif arg == "ca-ab-edmonton-2013-10-21":
        s = pd.read_csv(base / "official_results_summary_2013.csv", dtype=str, keep_default_na=False)
        s = s[s.contest.str.strip() == "Mayor"].copy(); s["v"] = pd.to_numeric(s.votes_received)
        # candidate_name is "First SURNAME": map to "SURNAME, First"
        def flip(nm):
            parts = nm.split(); sur = [p for p in parts if p.isupper() and len(p) > 1]
            first = [p for p in parts if p not in sur]
            return f"{' '.join(sur)}, {' '.join(first)}"
        pub = {flip(r.candidate_name): int(r.v) for r in s.itertuples() if "Votes" not in r.candidate_name}
        facts["publisher_city_totals_vs_station_sums (candidate: stations, publisher)"] = {k: (int(sums[k]), pub.get(k)) for k in opts if sums[k] != pub.get(k)}
        facts["candidates_in_publisher_table_not_matched_to_a_station_column"] = [k for k in pub if k not in opts]
        facts["stations_reporting_per_summary"] = f"{s.reporting.iloc[0]} of {s.out_of.iloc[0]}"
    else:
        facts["publisher_totals"] = "none: the City's 2010 dataset holds station rows only; sums not compared with any publisher figure"
    return {**out, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": pm.loc[ids, "muni"].tolist(), "grp": pm.loc[ids, "typ"].tolist(),
            "style": ["all"] * n, "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
