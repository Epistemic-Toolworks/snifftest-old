"""Delaware, general elections 2022-11-08 and 2024-11-05, the statewide contests by election district (Department of Elections,
elections.delaware.gov/reports/GE2022.html and GE2024.html, the office's own results pages, linked from its results-archive page).
arg: us-de-2022-11-08 or us-de-2024-11-05.

New beside us_de (not edited): the pages now carry an "Early Voting Votes" column (Candidate, Party, Machine, Absentee, Early Voting,
Total, Percentage), the section divs have id before class, and the 2022 page's header cells differ. Reuses us_de's _txt, _n, _rows,
_by_contest. Reads the "By Election District" view (one <h4> "Election District NN-NN" and one table per contest and district);
the office's totals are the "Statewide" view and the "By County" view (New Castle + Kent + Sussex). Option = candidate, taking
"Total Votes" (checked equal to Machine + Absentee + Early Voting in every row, see facts).
Contests: 2022 four statewide (Representative in Congress, Attorney General, Auditor of Accounts, State Treasurer); 2024 six
(President and Vice President, U.S. Senator, U.S. Representative In Congress, Governor, Lieutenant Governor, Insurance Commissioner).
Single-district contests (state legislature, county councils) are not read. Poll = election district (the page's key); a contest
without a table at a district is NaN, never 0. Style and type of poll "all" (the three columns are one row). muni = the
representative district (number before the dash). No registered-voters or ballots-cast per district on the page: no "turnout"."""
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from us_de import _txt, _n, _rows, _by_contest  # noqa: E402

CONTESTS = {"2022": ["Representative in Congress", "Attorney General", "Auditor of Accounts", "State Treasurer"],
            "2024": ["President and Vice President", "U.S. Senator", "U.S. Representative In Congress", "Governor",
                     "Lieutenant Governor", "Insurance Commissioner"]}


def _secs(t):
    ids = {m.group(1): m.start() for m in re.finditer(r'<div id="([^"]+)" class="filtered table-responsive"', t)}
    o = sorted(ids.items(), key=lambda kv: kv[1])
    return {k: t[p:(o[i + 1][1] if i + 1 < len(o) else len(t))] for i, (k, p) in enumerate(o)}


def read(root, arg=None):
    arg = arg.split(":")[0]
    yr = arg.split("-")[2]
    SIX = CONTESTS[yr]
    t = (Path(root) / arg / ("GE%s.html" % yr)).read_text(encoding="utf-8", errors="replace")
    S = _secs(t)
    assert {"statewide", "byrepdist", "byelectiondist", "bycounty"} <= set(S), list(S)
    ed_c, st_c, co_c = _by_contest(S["byelectiondist"]), _by_contest(S["statewide"]), _by_contest(S["bycounty"])
    tabs, bad_sum, orders = {}, 0, {}
    for c in SIX:
        d = {}
        for ed, body in re.findall(r"<h4[^>]*>(.*?)</h4>\s*<table.*?<tbody>(.*?)</tbody>", ed_c[c], re.S):
            ed = _txt(ed)
            assert ed not in d, (c, ed)
            rows = _rows(body)
            for r in rows:
                assert len(r) == 7, r
                bad_sum += _n(r[2]) + _n(r[3]) + _n(r[4]) != _n(r[5])
            d[ed] = {r[0]: _n(r[5]) for r in rows}
            orders.setdefault(c, set()).add(tuple(r[0] for r in rows))
        tabs[c] = d
        assert len(orders[c]) == 1, (c, len(orders[c]))
    opts = {c: list(next(iter(orders[c]))) for c in SIX}
    ids = sorted(set().union(*[set(tabs[c]) for c in SIX]))
    contests, sums, off_state, off_county, diffs = {}, {}, {}, {}, {}
    for c in SIX:
        V = np.full((len(ids), len(opts[c])), np.nan)
        for i, ed in enumerate(ids):
            if ed in tabs[c]:
                V[i] = [tabs[c][ed][o] for o in opts[c]]
        contests[c] = {"opts": opts[c], "V": V, "ref": None}
        sums[c] = {o: int(np.nansum(V[:, j])) for j, o in enumerate(opts[c])}
        st = {}
        for r in _rows(re.search(r"<tbody>(.*?)</tbody>", st_c[c], re.S).group(1)):
            assert len(r) == 7, r
            st[r[0]] = _n(r[5])
        off_state[c] = st
        cs = {}
        for r in _rows(re.search(r"<tbody>(.*?)</tbody>", co_c[c], re.S).group(1)):
            assert len(r) == 7, r
            assert _n(r[2]) + _n(r[3]) + _n(r[4]) == _n(r[5]), r
            cs[r[0]] = _n(r[5])
        off_county[c] = cs
        diffs[c] = {o: [sums[c][o], st.get(o), cs.get(o)] for o in opts[c] if not (sums[c][o] == st.get(o) == cs.get(o))}
    bad_id = [e for e in ids if not re.match(r"Election District \d\d-\d\d$", e)]
    assert not bad_id, bad_id
    muni = ["Representative District " + re.match(r"Election District (\d\d)-", e).group(1) for e in ids]
    missing = {c: sorted(set(ids) - set(tabs[c])) for c in SIX if set(ids) - set(tabs[c])}
    facts = {"file": "GE%s.html" % yr, "polls": len(ids), "contests_read": SIX,
             "districts_without_a_table": missing, "rows_dropped": 0,
             "machine_plus_absentee_plus_early_not_equal_total_rows": int(bad_sum),
             "official_totals": {"statewide_view": off_state, "by_county_view_summed": off_county},
             "sums_equal_official": all(not v for v in diffs.values()),
             "differences_[sum_of_districts, statewide_view, counties_summed]": {c: v for c, v in diffs.items() if v},
             "valid_votes_in_options": {c: int(np.nansum(contests[c]["V"])) for c in SIX}}
    return {"name": "us_de_ge" + yr, "tested_on": "United States, Delaware, %s: %s, by election district" % (arg[6:], ", ".join(SIX)),
            "kind": "mixed", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": contests, "facts": facts}
