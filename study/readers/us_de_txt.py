"""Delaware, general elections 2018-11-06 and 2016-11-08, the statewide contests by election district. Source: the office's
results-archive page (elections.delaware.gov/elections/election_archive.html) links "Results by Election District"
(stwres.txt, a fixed-width text report: one block per contest and representative district, a row per election district with
"Total", then Machine/Absentee/Total per candidate, and an "RD Tot" row) and the statewide view (data/election.txt, with
html/election.html the same). arg: us-de-2018-11-06 or us-de-2016-11-08.
New beside us_de and us_de_ev (not edited), which read the later HTML pages. Option = candidate (header name as the report prints it,
cut at 10 characters) in the report's column order, taking the candidate's TOTAL column (checked = machine + absentee in every row;
the row's "Total" checked = sum of candidate totals). The "RD Tot" rows are checked against the sum of their district rows and are not
polls. Contests: statewide offices (2018: US Senator, Representative in Congress, Attorney General, State Treasurer, Auditor of
Accounts; 2016: President, Representative in Congress, Governor, Lieutenant Governor, Insurance Commissioner). Poll = election
district; a contest absent at a district is NaN, never 0. Official totals = data/election.txt statewide view (machine + absentee
= total checked). muni = representative district. No registered voters or ballots cast per district: no "turnout"."""
import re
from pathlib import Path

import numpy as np

CONTESTS = {"2018": ["UNITED STATES SENATOR", "REPRESENTATIVE IN CONGRESS", "ATTORNEY GENERAL", "STATE TREASURER", "AUDITOR OF ACCOUNTS"],
            "2016": ["PRESIDENT", "REPRESENTATIVE IN CONGRESS", "GOVERNOR", "LIEUTENANT GOVERNOR", "INSURANCE COMMISSIONER"]}


def _n(s):
    return int(s.replace(",", ""))


def _blocks(t):
    lines = t.split("\n")
    out, i = [], 0
    while i < len(lines):
        if lines[i].startswith("District ") and i > 0:
            j = i - 1
            while j >= 0 and not lines[j].strip():
                j -= 1
            title = lines[j].strip()
            names = [x.strip() for x in re.split(r"\s{2,}", lines[i][len("District"):].strip())][1:]
            parties = [x.strip() for x in re.split(r"\s{2,}", lines[i + 1].strip())]
            k = i + 3
            rows, rd = [], None
            while k < len(lines) and lines[k].strip():
                f = lines[k].split()
                if f[0] == "RD":
                    rd = [_n(x) for x in f[2:]]
                elif f[0] == "Cand":
                    pass  # statewide candidate-total row, digits run together; official totals are read from election.txt instead
                elif re.match(r"\d\d-\d\d$", f[0]):
                    rows.append((f[0], [_n(x) for x in f[1:]]))  # wrapped-header blocks of other (non-statewide) contests are never read
                k += 1
            out.append((title, names, parties, rows, rd))
            i = k
        else:
            i += 1
    return out


def read(root, arg=None):
    arg = arg.split(":")[0]
    yr = arg.split("-")[2]
    SIX = CONTESTS[yr]
    d = Path(root) / arg
    B = _blocks((d / "stwres.txt").read_text(encoding="utf-8", errors="replace"))
    tabs, opts, bad_row, bad_tot, bad_rd, nblk = {}, {}, 0, 0, 0, 0
    for title, names, parties, rows, rd in B:
        if title not in SIX:
            continue
        nblk += 1
        nc = len(names)
        o = tuple(names)
        assert opts.setdefault(title, o) == o, (title, o, opts[title])
        assert not parties or len(parties) <= nc + 1
        sm = np.zeros(1 + 3 * nc, dtype=int)
        for ed, v in rows:
            assert len(v) == 1 + 3 * nc, (title, ed, v)
            assert ed not in tabs.setdefault(title, {}), (title, ed)
            tabs[title][ed] = [v[3 + 3 * j] for j in range(nc)]
            bad_row += sum(v[1 + 3 * j] + v[2 + 3 * j] != v[3 + 3 * j] for j in range(nc))
            bad_tot += v[0] != sum(v[3 + 3 * j] for j in range(nc))
            sm += v
        if rd is not None:
            bad_rd += int(any(sm[x] != rd[x] for x in range(len(rd))))
    ids = sorted(set().union(*[set(tabs[c]) for c in SIX]))
    contests, sums = {}, {}
    for c in SIX:
        V = np.full((len(ids), len(opts[c])), np.nan)
        for i, ed in enumerate(ids):
            if ed in tabs[c]:
                V[i] = tabs[c][ed]
        contests[c] = {"opts": list(opts[c]), "V": V, "ref": None}
        sums[c] = [int(np.nansum(V[:, j])) for j in range(V.shape[1])]
    # official statewide view
    off, cur = {}, None
    for ln in (d / "data_election.txt").read_text(encoding="utf-8", errors="replace").split("\n"):
        if "Districts Reported" in ln:
            cur = ln.split(";")[0].strip()
            off[cur] = []
        elif cur and ln.startswith("         ") and ln.count(";") >= 4:
            p = [x.strip() for x in ln.split(";")]
            if p[1].isdigit():
                assert int(p[1]) + int(p[2]) == int(p[3]), ln
                off[cur].append((p[0], int(p[3])))
    diffs = {}
    for c in SIX:
        ot = [v for _, v in off[c]]
        if sums[c] != ot:
            diffs[c] = {"sum_of_districts": sums[c], "statewide_view": ot}
    muni = ["Representative District " + e.split("-")[0] for e in ids]
    missing = {c: sorted(set(ids) - set(tabs[c])) for c in SIX if set(ids) - set(tabs[c])}
    facts = {"file": "stwres.txt", "polls": len(ids), "contest_blocks_read": nblk, "contests_read": SIX,
             "districts_without_a_table_count": {c: len(v) for c, v in missing.items()},
             "machine_plus_absentee_not_equal_total_cells": int(bad_row), "row_total_not_sum_of_candidates": int(bad_tot),
             "RD_Tot_rows_not_equal_sum": int(bad_rd),
             "official_totals_statewide_view": {c: off[c] for c in SIX}, "sums_equal_official": not diffs,
             "differences": diffs, "valid_votes_in_options": {c: int(np.nansum(contests[c]["V"])) for c in SIX}}
    return {"name": "us_de_txt_ge" + yr, "tested_on": "United States, Delaware, %s: %s, by election district" % (arg[6:], ", ".join(SIX)),
            "kind": "mixed", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": contests, "facts": facts}
