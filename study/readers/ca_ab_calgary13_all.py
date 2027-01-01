"""City of Calgary general election, 21 October 2013, ALL offices (mayor, councillor, public school trustee, separate school trustee),
by voting station, from the City's open data portal (data.calgary.ca, dataset fhmw-xp86, public SODA CSV export). Same file as
ca_ab_cities_early.py reads for the mayor only; this reader reads the whole ballot. Table name "ca-ab-calgary-2013-10-21-all".
arg: "ca-ab-calgary-2013-10-21" (the data folder's name; the default) or the same with the suffix ":zero".
File: long format ward, voting_station, voting_station_id, ballot_name, votes, office. No total or subtotal rows exist: nothing is dropped.
Poll (rule 1) = the pair (ward, voting_station_id), named "ward|station id" as in ca_ab_cities_early.py. Ward 0 is the City's own label for
the city-wide stations. Municipality = the ward as published. Kind mixed (several offices at the same polls).
Contests (one per office, as the file names it): mayor, councillor, public trustee, separate trustee. Options = the candidates as named,
in the file's order of first appearance. Councillor candidates differ by ward and the trustee candidates by ward group; a ward group is
always a set of whole wards, so the ballot style is the ward. A cell is NaN where the candidate was not on the ballot in that ward, and
NaN for a whole contest at a station that has no row at all for that contest (the station did not hold it; the file lists the contests
each station held by giving them rows). Type of poll (rule 5): the file has no column for it; a type must lie inside one ballot style,
so the type is the style (the ward), as study.py does for Germany and Poland 2023.
A candidate on the ballot in the station's ward, at a station that holds the contest, with no row in the file: in the default variant the
cell stays empty (NaN: the file publishes no number there, as in ca_ab_cities_early.py); with the arg suffix ":zero" it is 0. facts says
which variant was read and lists those cells.
A contest with only one candidate everywhere it is held (acclaimed) would be left out and named in facts; facts says what was found.
Nothing is corrected here: the table is the file as published."""
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "ca-ab-calgary-2013-10-21"
FNAME = "official_results_by_station_2013.csv"
OFFICES = [("MAYOR", "mayor"), ("COUNCILLOR", "councillor"), ("PUBLIC SCHOOL TRUSTEE", "public trustee"),
           ("SEPARATE SCHOOL TRUSTEE", "separate trustee")]


def read(root, arg=None):
    arg = arg or FOLDER
    folder, _, variant = arg.partition(":")
    assert folder == FOLDER and variant in ("", "zero"), arg
    zero = variant == "zero"
    d = pd.read_csv(Path(root) / folder / FNAME, dtype=str, keep_default_na=False)
    d["v"] = pd.to_numeric(d.votes); assert d.v.notna().all()
    d["poll"] = d.ward + "|" + d.voting_station_id
    assert not d.duplicated(["poll", "office", "ballot_name"]).any(), "a candidate repeats at one station"
    assert set(d.office) == {o for o, _ in OFFICES}, set(d.office)
    ids = list(pd.unique(d.poll)); pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    ward_of = d.drop_duplicates("poll").set_index("poll").ward
    wards = [str(w) for w in ward_of.loc[ids]]
    facts = {"rows_in_file": int(len(d)), "rows_dropped_as_totals": 0, "polls": n,
             "variant": "zero: a candidate on the ballot with no row at a station that holds the contest is read as 0" if zero else
                        "as published: such a cell is left empty (NaN)",
             "rows_per_office": {o: int((d.office == o).sum()) for o, _ in OFFICES},
             "votes_per_office_independent_sum": {o: int(d[d.office == o].v.sum()) for o, _ in OFFICES}}
    contests, left_out, absent = {}, {}, {}
    for office, cname in OFFICES:
        x = d[d.office == office]
        per_ward = x.groupby("ward").ballot_name.nunique()
        if per_ward.max() <= 1:
            left_out[cname] = "one candidate everywhere it is held"
            continue
        if (per_ward <= 1).any():
            left_out[cname + " (wards with one candidate, kept)"] = sorted(per_ward[per_ward <= 1].index.tolist())
        opts = list(pd.unique(x.ballot_name)); oi = {o: j for j, o in enumerate(opts)}
        M = np.full((n, len(opts)), np.nan)
        on_ballot = x.groupby("ward").ballot_name.agg(lambda s: set(s)).to_dict()
        held = set(x.poll)
        for p in held:
            i = pos[p]
            for c in on_ballot[wards[i]]:
                M[i, oi[c]] = 0.0 if zero else np.nan
        M_has = np.zeros_like(M, dtype=bool)
        M[x.poll.map(pos).values, x.ballot_name.map(oi).values] = x.v.values
        M_has[x.poll.map(pos).values, x.ballot_name.map(oi).values] = True
        miss = {}
        for p in held:
            i = pos[p]
            lack = [c for c in on_ballot[wards[i]] if not M_has[i, oi[c]]]
            if lack: miss[p] = lack
        absent[cname] = miss
        contests[cname] = {"opts": opts, "V": M, "ref": None}
    facts["unopposed_races_left_out"] = left_out
    facts["stations_with_no_row_for_a_candidate_on_the_ballot_in_their_ward (contest: station: candidates)"] = absent
    facts["stations_per_number_of_contests_held"] = {int(k): int(v) for k, v in
        d.groupby("poll").office.nunique().value_counts().sort_index().items()}
    facts["sum_of_all_cells_vs_independent_sum_of_file"] = (
        int(sum(np.nansum(c["V"]) for c in contests.values())), int(d[d.office.isin([o for o, c in OFFICES if c in contests])].v.sum()))
    return {"name": FOLDER + "-all", "tested_on": "Calgary, general election, 21 Oct 2013, mayor, councillor and both school trustee contests, by voting station",
            "kind": "mixed", "ids": ids, "muni": wards, "grp": wards, "style": wards, "contests": contests, "facts": facts}
