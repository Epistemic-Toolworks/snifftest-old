"""City of Edmonton general elections of 2025, 2021 and 2017, the City's "Official Election Results (by Voting
Station)" from data.edmonton.ca (long format: one row per station x contest x candidate). arg: the data folder's
name (ca-ab-edmonton-2025-10-20, ca-ab-edmonton-2021-10-18 or ca-ab-edmonton-2017-10-16).
Poll (rule 1) = a voting station as published: its description (2021: station number + description; both unique).
  The file has no total or subtotal rows (rows dropped as totals: 0). The "Virtual" type holds the City's pooled
  stations (one advance-vote station per ward, "Institutional Vote", "Special Ballot" etc.): they are polls with
  their own type. Acclaimed contests (acclaimed = true/Yes) hold no votes and no station: they are not rows of any
  poll's mayor race.
Contest taken (README "More on mixed and long ballots"): the mayor race only, the one contest held at every
  station. 2021 and 2017 carry "Over Votes" and "Under Votes" rows among the candidates (not options, rule 2: set aside,
  their sums are in facts). LEFT OUT: councillor (one race per ward), Edmonton Public and Catholic school trustees (by ward group).
  Edmonton's files do not carry the 2021 senate or referendum votes (the City says those were run for Elections
  Alberta).
Options (rule 2): the mayor candidates as named, in the file's order (candidate_order). 2021 and 2017 give surname
  and first name in two columns; they are joined as "SURNAME, First". No blank/rejected column exists.
Municipality (rule 3): the mayor rows say "City Wide" (the contest's area). The smallest published area above the
  station is the ward of the same station's Councillor rows: if they name one ward, that ward; else (pooled stations serving several wards) "City Wide".
Ballot style "all". Type of poll = the file's own voting_station_type (Regular, Virtual).
Kind: lists (the mayor race alone). ref: None.
facts: the station sums per candidate are compared with the City's own results table (the "Edmonton Election:
  Results" / "Official Results" dataset, official_results_summary_*.csv in the same folder), all candidates."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "ca-ab-edmonton-2025-10-20": ("Edmonton, general election, 20 Oct 2025, mayor, by voting station", "official_results_by_voting_station_2025.csv",
                                  dict(contest="contest", ward="wardname", typ="voting_station_type", station="voting_station_descr", votes="votes", name="candidatename", order="candidate_order", acc="acclaimed"),
                                  "official_results_summary_2025.csv", dict(contest="contest", name="candidatename", votes="votes"), "Mayor"),
    "ca-ab-edmonton-2021-10-18": ("Edmonton, general election, 18 Oct 2021, mayor, by voting station", "official_results_by_voting_station_2021.csv",
                                  dict(contest="contest_name", ward="ward_name", typ="voting_station_type", station="voting_station_description", station2="voting_station_number", votes="votes_received", last="candidate_last_name", first="candidate_first_name", order="candidate_order", acc="acclaimed"),
                                  "official_results_summary_2021.csv", dict(contest="contest", name="candidatename", votes="votes"), "Mayor"),
    "ca-ab-edmonton-2017-10-16": ("Edmonton, general election, 16 Oct 2017, mayor, by voting station", "official_results_by_voting_station_2017.csv",
                                  dict(contest="contest_name", ward="ward_name", typ="voting_station_type", station="voting_station_description", votes="votes_received", last="candidate_last_name", first="candidate_first_name", order="candidate_order", acc="acclaimed", elig="eligible_voters_in_ward"),
                                  "official_results_summary_2017.csv", dict(contest="contest", name="candidate_name", votes="votes_received"), "Mayor"),
}


def _norm(s):
    return " ".join(str(s).upper().replace(",", " ").replace(".", " ").split())


def read(root, arg="ca-ab-edmonton-2025-10-20"):
    arg = arg or "ca-ab-edmonton-2025-10-20"
    what, fname, c, sfile, sc, mayor = FILES[arg]
    base = Path(root) / arg
    d = pd.read_csv(base / fname, dtype=str, keep_default_na=False)
    d["v"] = pd.to_numeric(d[c["votes"]]); assert d.v.notna().all()
    d["poll"] = d[c["station"]] if "station2" not in c else d[c["station2"]] + " | " + d[c["station"]]
    d["cand"] = d[c["name"]] if "name" in c else d[c["last"]] + ", " + d[c["first"]]
    m = d[d[c["contest"]] == mayor].copy()
    tally = m.cand.str.strip(" ,").str.lower().isin(["over votes", "under votes"])      # the file's own overvote / undervote rows: not options (rule 2)
    facts_ov = {"over_votes": int(m.v[tally & m.cand.str.lower().str.startswith("over")].sum()), "under_votes": int(m.v[tally & m.cand.str.lower().str.startswith("under")].sum())}
    m = m[~tally].copy(); m["o"] = pd.to_numeric(m[c["order"]])
    polls = m.drop_duplicates("poll"); ids = polls.poll.tolist(); pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    ordc = m.drop_duplicates("cand").sort_values("o"); opts = ordc.cand.tolist()
    assert not m.duplicated(["poll", "cand"]).any()
    M = np.full((n, len(opts)), np.nan); M[m.poll.map(pos).values, m.cand.map({o: i for i, o in enumerate(opts)}).values] = m.v.values
    # municipality: the ward named by the station's non-city-wide rows
    cc = d[d[c["contest"]] == "Councillor"].groupby("poll")[c["ward"]].agg(lambda s: sorted(set(s))).to_dict()
    muni = [cc[p][0] if p in cc and len(cc[p]) == 1 else "City Wide" for p in ids]
    # the publisher's own city-wide table
    s = pd.read_csv(base / sfile, dtype=str, keep_default_na=False); s = s[s[sc["contest"]] == mayor]
    s["v"] = pd.to_numeric(s[sc["votes"]]); pub = {_norm(k): int(v) for k, v in s.groupby(sc["name"]).v.sum().items()}
    mine = {_norm(o): int(np.nansum(M[:, i])) for i, o in enumerate(opts)}
    # 2021 summary names are "FIRST LAST"; match on the sorted words
    key = lambda x: " ".join(sorted(x.split()))
    pubk = {key(k): v for k, v in pub.items()}; minek = {key(k): v for k, v in mine.items()}
    diff = {k: (minek.get(k), pubk.get(k)) for k in set(pubk) | set(minek) if minek.get(k) != pubk.get(k)}
    facts = {"rows_in_file": int(len(d)), "stations_in_file": int(d.poll.nunique()), "polls_with_mayor": n, "rows_dropped_as_totals": 0,
             "mayor_valid_votes": int(np.nansum(M)), "candidates": len(opts), "over_under_rows_not_options": facts_ov, "candidates_compared_with_publisher": len(pubk),
             "candidate_totals_differing_from_publisher": diff, "sums_equal_publisher": not diff}
    out = {}
    if "elig" in c:   # 2017 only: the column varies by station (blank at pooled stations); 2021 repeats one city figure, 2025 gives a ward figure: not per row
        out["turnout"] = {"registered": pd.to_numeric(polls[c["elig"]].replace("", np.nan), errors="coerce").to_numpy(float)}
    return {**out, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": polls[c["typ"]].tolist(), "style": ["all"] * n,
            "contests": {"mayor": {"opts": opts, "V": M, "ref": None}}, "facts": facts}
