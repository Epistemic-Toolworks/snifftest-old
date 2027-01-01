"""Alabama Secretary of State, "2020 General Precinct Results" (election-data page of sos.alabama.gov), general election
2020-11-03. arg: the vote's folder name (us-al-2020-11-03).

File: "2020 General Precinct Results.zip" -> 67 Excel 97-2003 workbooks, one per county (2020-General-<County>.xls), one
sheet "Precinct Results" each. Rows = one contest and candidate (columns: contest title, party code, candidate), columns =
the county's voting places, each holding that place's votes. The .xls files are read with _xls.py (no xlrd).

Poll: county + the column heading as published (a voting place, or a county-wide "ABSENTEE" / "PROVISIONAL" column; some
counties publish several absentee columns, e.g. "BESSEMER ABSENTEE", "ABSENTEE 1"). Columns with an empty heading are not
polls (none occur). Every column is a poll of its own, absentee and provisional columns included (README long-ballot
section); nothing is merged. Type of poll: the file has no column for it, so the heading decides: a heading that contains
"ABSENTEE" is "absentee", one that contains "PROVISIONAL" is "provisional", all others "voting place".
Rows dropped: none are totals (the files have no total column or total row). Rows that are not options (rule 2) are not
read: "Registered Voters - Total", "Ballots Cast - Total", "Ballots Cast - Blank" (used for facts), "Over Votes",
"Under Votes", and "Write-In". STRAIGHT PARTY (the count of ballots marked straight-party; a ballot choice, not a
contest of candidates) is not read as a contest; its Democratic and Republican rows are used for facts only.
Contests: those present in all 67 county files = the statewide contests: President, US Senate, Supreme Court Place 1 and 2,
Civil Appeals Place 1 and 2, Criminal Appeals Place 1 and 2, President of the Public Service Commission, and the six
statewide amendments (Q: titles, options Yes / No). Congressional, Board of Education and judicial-circuit contests are
held in some counties only and are left out. Options = candidates as the file names them, in order of first appearance
(county files are read in alphabetical order). One county prints the three presidential tickets with both names, cut at
31 characters ("Joseph R. Biden Kamala D. Harri"); a name is matched to the same contest and party code and the same first
12 characters, and is called by the shortest spelling ("Joseph R. Biden"). Nothing else is altered.
A blank cell where a count belongs: a statewide contest row of a county is as long as that county's column list; blank cells
inside it are kept as NaN (not zero) and counted in facts["blank_cells_in_taken_contests"].
Municipality = county. Ballot style = "all". kind = "mixed". ref = the contest with the most valid votes in the file; for
that one, the second most.
facts: per county, the sum of "Ballots Cast - Total" over its polls, and the sums of the Democratic and Republican straight-
party rows, against the publisher's own "Total Ballots Cast - General Election - November 3, 2020" report (the PDF in the
folder; its table copied to derived_total_ballots_cast_by_county.csv, which also holds the report's own statewide total
line); and the sums of the absentee-typed polls against the report's absentee column."""
import csv
import importlib.util
import re
import zipfile
from pathlib import Path

import numpy as np


def _xls():
    spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


SKIP = ("REGISTERED VOTERS - TOTAL", "BALLOTS CAST - TOTAL", "BALLOTS CAST - BLANK", "STRAIGHT PARTY")
NOTOPT = {"over votes", "under votes", "write-in"}


def _num(x):
    return float(x) if isinstance(x, (int, float)) else None


def read(root, arg):
    d = Path(root) / arg
    zp = sorted(d.glob("*Precinct Results*.zip"))[0]
    xls = _xls()
    ids, muni, grp = [], [], []
    rows = []            # (poll index, contest, optkey, optname, value)
    reg = {}; ballots = {}; sp = {}; bl = {}
    counties = []
    with zipfile.ZipFile(zp) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(".xls"))
        for n in names:
            county = re.sub(r"^2020-General-|\.xls$", "", n, flags=re.I)
            counties.append(county)
            sh = list(xls.sheets(z.read(n)).values())
            assert len(sh) == 1
            v = sh[0]
            head = [("" if c is None else str(c).strip()) for c in v[0]]
            cols = [i for i in range(3, len(head)) if head[i]]
            base = len(ids)
            for i in cols:
                pid = f"{county}|{head[i]}"
                ids.append(pid); muni.append(county)
                u = head[i].upper()
                grp.append("absentee" if "ABSENTEE" in u else "provisional" if "PROVISIONAL" in u else "voting place")
            pos = {i: base + k for k, i in enumerate(cols)}
            for r in v[1:]:
                title = str(r[0]).strip(); party = str(r[1]).strip(); cand = str(r[2]).strip()
                if title == "STRAIGHT PARTY":
                    key = ("sp", county, party)
                    sp[key] = sum(_num(r[i]) or 0 for i in cols if i < len(r))
                    continue
                if title in SKIP:
                    tgt = {"REGISTERED VOTERS - TOTAL": reg, "BALLOTS CAST - TOTAL": ballots, "BALLOTS CAST - BLANK": bl}[title]
                    for i in cols:
                        tgt[pos[i]] = _num(r[i]) if i < len(r) else None
                    continue
                if cand.lower() in NOTOPT:
                    continue
                for i in cols:
                    rows.append((pos[i], title, party, cand, _num(r[i]) if i < len(r) else None, county))
    nP = len(ids)
    assert len(set(ids)) == nP, "poll ids repeat"
    # statewide contests = held in all counties
    held = {}
    for p, t, party, c, val, county in rows:
        held.setdefault(t, set()).add(county)
    taken = [t for t in dict.fromkeys(r[1] for r in rows) if len(held[t]) == len(counties)]
    # option naming: same contest, party code and first 12 characters -> shortest spelling
    canon = {}
    for p, t, party, c, val, county in rows:
        if t in taken:
            k = (t, party, c[:12])
            if k not in canon or len(c) < len(canon[k]):
                canon[k] = c
    contests = {}; totals = {}; blank = 0
    optorder = {}
    for p, t, party, c, val, county in rows:
        if t not in taken:
            continue
        o = canon[(t, party, c[:12])]
        optorder.setdefault(t, {}).setdefault((party, c[:12]), o)
    for t in taken:
        okeys = list(optorder[t]); opts = [optorder[t][k] for k in okeys]
        isq = set(opts) <= {"Yes", "No"}
        if isq:
            opts = [o for o in ("Yes", "No") if o in opts]
        name = ("Q: " + t.title()) if isq else t
        contests[t] = {"name": name, "opts": opts, "okeys": okeys, "V": np.full((nP, len(opts)), np.nan)}
    for p, t, party, c, val, county in rows:
        if t not in taken:
            continue
        ct = contests[t]
        o = canon[(t, party, c[:12])]
        j = ct["opts"].index(o)
        if val is None:
            blank += 1
        else:
            ct["V"][p, j] = val
    out = {}
    unopposed = [contests[t]["name"] for t in taken if len(contests[t]["opts"]) < 2]   # a race with one option has nothing to compare and the fixed engine cannot read it: left out, listed in facts (19 Dec, PREREGISTRATION)
    for t in taken:
        if len(contests[t]["opts"]) < 2:
            continue
        ct = contests[t]; out[ct["name"]] = {"opts": ct["opts"], "V": ct["V"], "ref": None}
        totals[ct["name"]] = float(np.nansum(ct["V"]))
    order = sorted(totals, key=lambda k: -totals[k])
    for k in out:
        out[k]["ref"] = order[1] if k == order[0] else order[0]
    # facts: against the publisher's total-ballots-cast report
    facts = {"polls": nP, "counties": len(counties), "rows_dropped_as_totals": 0, "contests_taken": len(out), "unopposed_races_left_out": unopposed,
             "blank_cells_in_taken_contests": int(blank),
             "polls_by_type": {g: grp.count(g) for g in sorted(set(grp))},
             "valid_votes_in_options": {k: int(v) for k, v in totals.items()}}
    cp = d / "derived_total_ballots_cast_by_county.csv"
    if cp.exists():
        pub = {}
        with open(cp, newline="") as f:
            for r in csv.DictReader(f):
                pub[r["county"]] = {k: int(v) for k, v in r.items() if k != "county"}
        stat = pub.pop("Total")
        pub = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in pub.items()}   # "St. Clair" in the report, "StClair" in the file name
        cm = np.array(muni)
        B = np.array([np.nan if ballots.get(i) is None else ballots[i] for i in range(nP)])
        ab = np.array(grp) == "absentee"
        diff = {}; dsp = {}; dab = {}
        for c in counties:
            m = cm == c
            p = pub.get(re.sub(r"[^a-z]", "", c.lower()))
            if p is None:
                diff[c] = "county missing in report"; continue
            s = int(np.nansum(B[m]))
            if s != p["total_ballots"]:
                diff[c] = [s, p["total_ballots"]]
            sd = int(sp.get(("sp", c, "DEM"), 0)); sr = int(sp.get(("sp", c, "REP"), 0))
            if (sd, sr) != (p["straight_dem"], p["straight_rep"]):
                dsp[c] = [[sd, sr], [p["straight_dem"], p["straight_rep"]]]
            sa = int(np.nansum(B[m & ab]))
            if sa != p["absentee_ballots"]:
                dab[c] = [sa, p["absentee_ballots"]]
        facts["report_total_line"] = stat
        facts["sum_ballots_cast_total_all_polls"] = int(np.nansum(B))
        facts["counties_in_report"] = len(pub)
        facts["counties_ballots_cast_total_differ_from_report"] = diff
        facts["counties_straight_party_differ_from_report"] = dsp
        facts["counties_absentee_ballots_differ_from_report"] = dab
    return {"name": arg, "tested_on": "Alabama general election 2020-11-03: statewide contests, precinct results by county (Secretary of State)",
            "kind": "mixed", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * nP, "contests": out, "facts": facts,
            "turnout": {"registered": np.array([np.nan if reg.get(i) is None else reg[i] for i in range(nP)], float),      # the file's rows "Registered Voters - Total" and "Ballots Cast - Total"
                        "voters": np.array([np.nan if ballots.get(i) is None else ballots[i] for i in range(nP)], float)}}
