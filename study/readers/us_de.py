"""Delaware, general election 2020-11-03, the six statewide contests by election district (Department of Elections,
elections.delaware.gov/reports/GE2020.html, the office's own results page, data as of 11/11/2020 14:45:36). arg: us-de-2020-11-03.

The file is one web page (GE2020.html), not an export. It holds five views, each a run of <h3 class="contest-title"> headings
with tables below: "Statewide" (id statewide), "By District" (representative districts), "By Election District" (id
byelectiondist: one <h4> "Election District NN-NN" and one table per contest and district), "By County", "By County W/ Wilmington".
This reader reads the "By Election District" view for the lowest unit and the "Statewide" and "By County" views for the office's totals.
Columns of every table: Candidate, Party, Machine Votes, Absentee Votes, Total Votes, Percentage. Options take "Total Votes"
(Machine + Absentee; checked equal in every row, see facts). The page prints counts with thousands commas and no blank cells.

Kind: mixed. Contests: the six held statewide: President and Vice President (4 options), U.S. Senator (4), Representative in Congress (4),
Governor (4), Lieutenant Governor (2), Insurance Commissioner (2), in the page's order, candidates in the page's order (identical at every
district; checked). The state legislative, county and Wilmington contests are one district each and are not read.
Poll: one election district (439 of them, "Election District 01-01" ...), the page's own key. The page lists a contest at a district
only where it has a table there: Senate and Congress have no table at 3 districts and Governor, Lieutenant Governor and Insurance
Commissioner none at 6 (02-17, 02-18, 31-16, 31-17, 41-16, 41-17; their President tables hold 0 to 557 votes); at those polls the
contest is NaN (not published), never 0. Where a table is printed a 0 is the page's own 0.
Style "all", type of poll "all" (Machine and Absentee are two columns of one row, not two polls). Municipality (muni): the
representative district, the number before the dash in the district's key (the page's own "By District" view and the
"State Representative District n" tables list exactly the districts with that prefix; checked in facts).
Options are the candidates only (the page has no blank, spoiled or write-in line). No registered-voters or ballots-cast column per
district: the header gives one state figure only (509,241 of 739,570), so no "turnout" is handed over.
Totals: the "Statewide" view's table per contest, and the "By County" view (New Castle + Kent + Sussex, one table per contest, also checked to equal its own "State" column); facts holds the
district sums against both."""
import re
from pathlib import Path

import numpy as np

SIX = ["President and Vice President", "U.S. Senator", "Representative in Congress", "Governor", "Lieutenant Governor", "Insurance Commissioner"]
CONTEST = re.compile(r'(<h3 class="contest-title[^>]*>.*?</h3>)', re.S)


def _txt(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()


def _n(x):
    return int(x.replace(",", "").strip())


def _rows(body):
    out = []
    for r in re.findall(r"<tr>(.*?)</tr>", body, re.S):
        c = [_txt(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        if c:
            out.append(c)
    return out


def _sections(t):
    ids = {m.group(1): m.start() for m in re.finditer(r'<div class="filtered table-responsive" id="([^"]+)"', t)}
    order = sorted(ids.items(), key=lambda kv: kv[1])
    return {k: t[p:(order[i + 1][1] if i + 1 < len(order) else len(t))] for i, (k, p) in enumerate(order)}


def _by_contest(sec):
    parts = CONTEST.split(sec)
    return {_txt(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}


def read(root, arg=None):
    arg = (arg or "us-de-2020-11-03").split(":")[0]
    t = (Path(root) / arg / "GE2020.html").read_text(encoding="utf-8", errors="replace")
    S = _sections(t)
    assert {"statewide", "byrepdist", "byelectiondist", "bycounty"} <= set(S), list(S)
    ed_c, st_c, co_c = _by_contest(S["byelectiondist"]), _by_contest(S["statewide"]), _by_contest(S["bycounty"])
    tabs, opts, bad_sum, orders = {}, {}, 0, {}
    for c in SIX:
        d = {}
        for ed, body in re.findall(r"<h4[^>]*>(.*?)</h4>\s*<table.*?<tbody>(.*?)</tbody>", ed_c[c], re.S):
            ed = _txt(ed)
            assert ed not in d, (c, ed)
            rows = _rows(body)
            for r in rows:
                bad_sum += _n(r[2]) + _n(r[3]) != _n(r[4])
            d[ed] = {r[0]: _n(r[4]) for r in rows}
            orders.setdefault(c, set()).add(tuple(r[0] for r in rows))
        tabs[c] = d
        assert len(orders[c]) == 1, c               # one candidate list, one order, at every district
        opts[c] = list(next(iter(orders[c])))
    ids = list(tabs[SIX[0]])                          # President: every district has a table
    for c in SIX:
        assert set(tabs[c]) <= set(ids), c
    contests, sums, off_state, off_county, diffs = {}, {}, {}, {}, {}
    for c in SIX:
        V = np.full((len(ids), len(opts[c])), np.nan)
        for i, ed in enumerate(ids):
            if ed in tabs[c]:
                V[i] = [tabs[c][ed][o] for o in opts[c]]
        contests[c] = {"opts": opts[c], "V": V, "ref": None}
        sums[c] = {o: int(np.nansum(V[:, j])) for j, o in enumerate(opts[c])}
        # the office's totals: Statewide view
        st = {r[0]: _n(r[4]) for r in _rows(re.search(r"<tbody>(.*?)</tbody>", st_c[c], re.S).group(1))}
        off_state[c] = st
        # By County view: each county has its own <h4> and table; sum over counties
        cs = {}
        for r in _rows(re.search(r"<tbody>(.*?)</tbody>", co_c[c], re.S).group(1)):
            assert len(r) == 7, r                   # Candidate, Party, New Castle, Kent, Sussex, State, Percentage
            assert _n(r[2]) + _n(r[3]) + _n(r[4]) == _n(r[5]), r
            cs[r[0]] = _n(r[2]) + _n(r[3]) + _n(r[4])
        off_county[c] = cs
        diffs[c] = {o: [sums[c][o], st.get(o), cs.get(o)] for o in opts[c] if not (sums[c][o] == st.get(o) == cs.get(o))}
    rd = [re.match(r"Election District (\d\d)-\d\d$", e).group(1) for e in ids]
    # the representative-district tables list exactly the districts with that prefix
    rep = {}
    for k, body in _by_contest(S["byelectiondist"]).items():
        m = re.match(r"State Representative District (\d+)$", k)
        if m:
            eds = [_txt(e) for e in re.findall(r"<h4[^>]*>(.*?)</h4>", body, re.S)]
            rep[int(m.group(1))] = eds
    rd_ok = all(all(re.match(r"Election District %02d-\d\d$" % n, e) for e in eds) for n, eds in rep.items())
    rd_cover = sum(len(v) for v in rep.values())
    muni = ["Representative District " + x for x in rd]
    missing = {c: sorted(set(ids) - set(tabs[c])) for c in SIX if set(ids) - set(tabs[c])}
    facts = {"file": "GE2020.html", "polls": len(ids), "contests_read": SIX,
             "districts_without_a_table": missing, "rows_dropped": 0,
             "machine_plus_absentee_not_equal_total_rows": int(bad_sum),
             "representative_districts": len(set(rd)), "rep_district_tables_prefix_matches_key": bool(rd_ok),
             "rep_district_tables_election_districts": int(rd_cover),
             "official_totals": {"statewide_view": off_state, "by_county_view_summed": off_county},
             "sums_equal_official": all(not v for v in diffs.values()),
             "differences_[sum_of_districts, statewide_view, counties_summed]": {c: v for c, v in diffs.items() if v},
             "valid_votes_in_options": {c: int(np.nansum(contests[c]["V"])) for c in SIX},
             "header_summary_not_per_row": "509,241 of 739,570 registered voters (68.86%), 439 of 439 precincts reporting"}
    return {"name": "us_de_ge2020", "tested_on": "United States, Delaware, 2020-11-03: President, U.S. Senator, Representative in Congress, Governor, Lieutenant Governor, Insurance Commissioner, by election district",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids), "contests": contests, "facts": facts}
