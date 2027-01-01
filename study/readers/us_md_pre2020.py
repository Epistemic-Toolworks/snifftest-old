"""Maryland State Board of Elections, general-election precinct files of 2010, 2012, 2014, 2016, 2018. arg: the vote's
folder name: us-md-2010-11-02, us-md-2012-11-06, us-md-2014-11-04, us-md-2016-11-08, us-md-2018-11-06.
(The 2020, 2022 and 2024 files have another layout and are read by us_md.py.)

Files read (inside the folder): 2012-2018 All_By_Precinct_<y>_General.csv + All_Questions_Precinct_<y>.csv (one file for
the whole state); 2010 the 24 county files <County>_By_Precinct_2010_General.csv + <County>_Questions_Precinct_2010.csv
(no all-state file exists for 2010; the county of a row is the county of the file). Columns: County, Election District,
Election Precinct, Cong, Legs, Candidate Name, Party, Office Name, Office District, Winner, Write-In?, Election Night
Votes, Election Night Votes Against (questions: Question Number, How it Runs?, Winner, Election Night Votes, ... Against,
... (3rd option)). Encoding Windows-1252 (read as latin-1).
Official totals (for facts): the 24 county files <County>_County_<y>_General.csv and <County>_Questions_County_<y>.csv
(columns Early, Election Night, Absentees, Provisional, 2nd Absentees, Total).

WHAT THE PRECINCT FILE HOLDS. Before the 2020 general election Maryland published precinct results for the votes counted
at the precinct on election night only ("Election Night Votes"); early voting, absentee and provisional ballots are in
the county files only (the publisher's "Using Election Data Files" page, kept in the folder where it was fetched). So a
poll here is an election-day precinct count, and the precinct sums are NOT the state totals: they are the county files'
"Election Night Votes" column. facts says both comparisons: precinct sums against the county files' Election Night
column (should be equal) and against the county files' Total Votes column (differ by the early / absentee / provisional
votes, which have no precinct rows).

Kind: mixed. Style: "all". Type of poll: "all" (no column for it).
Poll: one precinct = County + Election District + Election Precinct (the code 000 in the third part is an ordinary
  precinct in many counties). Rows of a precinct are one per candidate; a candidate appearing twice at one precinct
  is summed (none known).
Rows dropped: none are totals (the precinct files hold no total rows). Rows with Write-In? = Y are not options (rule 2).
Contests taken: those held at every precinct in the file with the same candidates everywhere (statewide offices), and the
  State questions ("How it Runs?" = State). Offices at every precinct but with different candidates by district or county
  (Congress, legislature, Sheriff, ...) are left out; listed in facts["contests_left_out"]. A judge standing for
  continuance (Votes Against filled, For/Against only) is a two-option contest "Retention: <office>: <name>".
  Questions are Q<label>, options For (Election Night Votes), Against (... Against). A third-option column that is
  not blank anywhere is reported in facts and not read as an option.
Blank cells: an empty string in a vote column is read as 0 where the candidate row exists (the file writes the empty
  string for "no votes of that kind"; every candidate row of a precinct that held the contest carries a number in
  Election Night Votes). Candidate rows missing from a precinct leave NaN (not on the ballot there).
One-option contests: an unopposed statewide candidate (2010 Attorney General) is a contest with one option and is kept
  (the file lists the candidate and his count); facts["one_option_contests"] names them.
Municipality: the county (the smallest named area above the precinct).
ref: set by the sweep (the contest with most valid votes; for that one, the second).
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

COUNTY = {"01": "Allegany County", "02": "Anne Arundel County", "03": "Baltimore City", "04": "Baltimore County",
          "05": "Calvert County", "06": "Caroline County", "07": "Carroll County", "08": "Cecil County",
          "09": "Charles County", "10": "Dorchester County", "11": "Frederick County", "12": "Garrett County",
          "13": "Harford County", "14": "Howard County", "15": "Kent County", "16": "Montgomery County",
          "17": "Prince George's County", "18": "Queen Anne's County", "19": "St. Mary's County",
          "20": "Somerset County", "21": "Talbot County", "22": "Washington County", "23": "Wicomico County",
          "24": "Worcester County"}
VOTES = "Election Night Votes"
AGAINST = "Election Night Votes Against"
THIRD = "Election Night Votes (3rd option)"


def _load(p):
    d = pd.read_csv(p, dtype=str, encoding="latin-1", keep_default_na=False)
    d.columns = [c.strip() for c in d.columns]
    return d


def _num(s, null_nan=False):
    """Blank -> 0. The text #NULL# (published in the 2014 precinct files at 28 precincts, 096-099, on every non-write-in
    row) is a value the publisher does not give: NaN when null_nan, else (county comparison files only) 0."""
    v = pd.to_numeric(s.replace("", "0"), errors="coerce")
    bad = v.isna() & (s.str.strip() != "#NULL#")
    assert not bad.any(), f"unreadable vote cells: {s[bad].unique()[:5]}"
    return v if null_nan else v.fillna(0)


def _load_all(folder, y):
    """Candidate and question precinct tables, one each, for the whole state."""
    allc = folder / f"All_By_Precinct_{y}_General.csv"
    if allc.exists():
        q = next(p for p in folder.glob(f"*_Questions_Precinct_{y}.csv") if p.name.lower().startswith("all_"))
        return _load(allc), _load(q), [allc.name, q.name]
    cs, qs, names = [], [], []
    for p in sorted(folder.glob(f"*_By_Precinct_{y}_General.csv")):
        d = _load(p); names.append(p.name); cs.append(d)
    for p in sorted(folder.glob(f"*_Questions_Precinct_{y}.csv")):
        d = _load(p); names.append(p.name); qs.append(d)
    return pd.concat(cs, ignore_index=True), pd.concat(qs, ignore_index=True), names


def _county_files(folder, y):
    cs, qs = [], []
    for p in sorted(folder.glob(f"*_County_{y}_General.csv")):
        d = _load(p); d["_file"] = p.name; cs.append(d)
    for p in sorted(folder.glob(f"*_Questions_County_{y}.csv")):
        d = _load(p); d["_file"] = p.name; qs.append(d)
    return pd.concat(cs, ignore_index=True), pd.concat(qs, ignore_index=True)


def read(root, arg):
    folder = Path(root) / arg; y = arg.split("-")[2]
    d, q, used = _load_all(folder, y)
    # a county code column exists in the 2012-2018 files; in 2010 check below
    cc = "County" if "County" in d.columns else None
    assert cc, f"{arg}: no County column in the precinct file"
    qn = "Question Number"
    d["pid"] = d["County"] + "-" + d["Election District"] + "-" + d["Election Precinct"]
    q["pid"] = q["County"] + "-" + q["Election District"] + "-" + q["Election Precinct"]
    d["office"] = d["Office Name"].str.strip()
    ids = list(pd.unique(d.pid)); pos = {x: i for i, x in enumerate(ids)}; n = len(ids)
    d["for_v"] = _num(d[VOTES], True); d["ag_v"] = _num(d[AGAINST], True) if AGAINST in d else 0.0
    d.loc[d["for_v"].isna(), "ag_v"] = np.nan
    null_cells_cand = int((d[VOTES].str.strip() == "#NULL#").sum() - ((d[VOTES].str.strip() == "#NULL#") & d["Write-In?"].str.strip().str.upper().eq("Y")).sum())
    d["wi"] = d["Write-In?"].str.strip().str.upper().eq("Y")
    rows_in_file = int(len(d) + len(q))
    blank_vote_cells = int((d[VOTES] == "").sum())

    contests, left_out = {}, []
    dn = d[~d.wi]
    for office, g in dn.groupby("office", sort=False):
        if g.pid.nunique() < n:
            left_out.append(f"{office} (not at every precinct)"); continue
        if g["Office District"].nunique() > 1:
            left_out.append(f"{office} (several office districts)"); continue
        cands = list(pd.unique(g["Candidate Name"]))
        if any(g[g["Candidate Name"] == c].pid.nunique() < n for c in cands):
            left_out.append(f"{office} (candidates differ between precincts)"); continue
        ret = g.groupby("Candidate Name").ag_v.sum() > 0
        if ret.all():
            for c in cands:
                x = g[g["Candidate Name"] == c].drop_duplicates("pid")
                V = np.full((n, 2), np.nan); r = x.pid.map(pos).values
                V[r, 0] = x.for_v.values; V[r, 1] = x.ag_v.values
                contests[f"Retention: {office}: {c}"] = {"opts": ["For", "Against"], "V": V}
        elif not ret.any():
            V = np.full((n, len(cands)), np.nan)
            for j, c in enumerate(cands):
                x = g[g["Candidate Name"] == c].groupby("pid").for_v.sum(min_count=1)
                V[x.index.map(pos).values, j] = x.values
            contests[office] = {"opts": cands, "V": V}
        else:
            left_out.append(f"{office} (mixed for/against rows)")
    q["for_v"] = _num(q[VOTES], True); q["ag_v"] = _num(q[AGAINST], True)
    q.loc[q["for_v"].isna() | q["ag_v"].isna(), ["for_v", "ag_v"]] = np.nan
    null_cells_q = int(((q[VOTES].str.strip() == "#NULL#") | (q[AGAINST].str.strip() == "#NULL#")).sum())
    qs = q[q["How it Runs?"].str.strip().str.lower() == "state"]
    third = int((qs[THIRD] != "").sum()) if THIRD in qs else 0
    for lab, g in qs.groupby(qn, sort=False):
        g = g.drop_duplicates("pid"); V = np.full((n, 2), np.nan); r = g.pid.map(pos)
        ok = r.notna().values
        V[r[ok].astype(int).values, 0] = g.for_v.values[ok]; V[r[ok].astype(int).values, 1] = g.ag_v.values[ok]
        contests[f"Q{str(lab).lstrip('0') or '0'}"] = {"opts": ["For", "Against"], "V": V}
    left_out += [f"question {l} ({h})" for (l, h), _ in q[q["How it Runs?"].str.strip().str.lower() != "state"].groupby([qn, "How it Runs?"])]

    valid = {k: float(np.nansum(v["V"])) for k, v in contests.items()}
    top = sorted(valid, key=valid.get, reverse=True)
    for k in contests:
        contests[k]["ref"] = top[1] if k == top[0] else top[0]

    facts = {"files_read": used, "rows_in_file": rows_in_file, "candidate_rows": int(len(d)), "question_rows": int(len(q)), "polls": n,
             "rows_dropped": "none (no total rows in the precinct files); Write-In?=Y rows are not options",
             "write_in_rows_left_out": int(d.wi.sum()), "blank_vote_cells_in_candidate_rows_read_as_0": blank_vote_cells,
             "null_text_cells_read_as_NaN_not_0": {"candidate_rows_not_write_in": null_cells_cand, "question_rows": null_cells_q},
             "third_option_cells_not_blank_in_state_questions": third, "contests_left_out": sorted(set(left_out))[:60],
             "channel_in_precinct_file": VOTES + " only", "one_option_contests": [k for k, v in contests.items() if len(v["opts"]) == 1], "comparison": {}}
    try:
        facts["comparison"] = _compare(folder, y, contests, dn, qs)
    except Exception as e:
        facts["comparison"] = f"NOT COMPARED: {e}"
    cn = d.drop_duplicates("pid").set_index("pid").County.reindex(ids)
    # a race with one option has nothing to compare and the fixed engine cannot read it: left out here, listed in facts (19 Dec, PREREGISTRATION)
    _one = [k for k, c in contests.items() if len(c["opts"]) < 2]
    for k in _one:
        del contests[k]
    for c in contests.values():
        if c.get("ref") in _one:
            c["ref"] = next((k for k in contests if contests[k] is not c), None)
    facts["unopposed_races_left_out"] = _one
    return {"name": arg, "tested_on": f"Maryland general election {arg[-10:]}, election-night precinct counts, statewide contests and State questions",
            "kind": "mixed", "ids": ids, "muni": cn.map(COUNTY).fillna(cn).tolist(), "grp": ["all"] * n, "style": ["all"] * n,
            "contests": contests, "facts": facts}


def _compare(folder, y, contests, dn, qs):
    """Precinct sums against the publisher's county files: the Election Night column, then the Total Votes column."""
    c, qc = _county_files(folder, y)
    c["office"] = c["Office Name"].str.strip(); c = c[c["Write-In?"].str.strip().str.upper() != "Y"]
    for col in ("Election Night Votes", "Election Night Votes Against", "Total Votes", "Total Votes Against"):
        c[col] = _num(c[col]); qc[col] = _num(qc[col])
    qc = qc[qc["How it Runs?"].str.strip().str.lower() == "state"]
    out = {"county_files": int(c["_file"].nunique()), "question_county_files": int(qc["_file"].nunique()),
           "cells_compared": 0, "cells_differ_from_election_night_column": 0, "cells_differ_from_total_column": 0,
           "state_total_votes_in_options": 0.0, "precinct_votes_in_options": 0.0, "examples": []}
    for k, ct in contests.items():
        sums = np.nansum(ct["V"], axis=0)
        if k.startswith("Q"):
            lab = k[1:]
            g = qc[qc["Question Number"].str.lstrip("0") == lab]
            en = [g["Election Night Votes"].sum(), g["Election Night Votes Against"].sum()]
            tt = [g["Total Votes"].sum(), g["Total Votes Against"].sum()]
        elif k.startswith("Retention: "):
            _, office, cand = k.split(": ", 2)
            g = c[(c.office == office) & (c["Candidate Name"] == cand)]
            en = [g["Election Night Votes"].sum(), g["Election Night Votes Against"].sum()]
            tt = [g["Total Votes"].sum(), g["Total Votes Against"].sum()]
        else:
            g = c[c.office == k].groupby("Candidate Name")[["Election Night Votes", "Total Votes"]].sum()
            en = [g["Election Night Votes"].get(o, np.nan) for o in ct["opts"]]
            tt = [g["Total Votes"].get(o, np.nan) for o in ct["opts"]]
        for j, o in enumerate(ct["opts"]):
            out["cells_compared"] += 1
            out["precinct_votes_in_options"] += float(sums[j]); out["state_total_votes_in_options"] += float(tt[j]) if not np.isnan(tt[j]) else 0
            if not abs(sums[j] - en[j]) <= 0.5:
                out["cells_differ_from_election_night_column"] += 1
                if len(out["examples"]) < 12: out["examples"].append((k, o, float(sums[j]), float(en[j])))
            if not abs(sums[j] - tt[j]) <= 0.5:
                out["cells_differ_from_total_column"] += 1
    out["precinct_sums_equal_county_election_night_column"] = out["cells_differ_from_election_night_column"] == 0
    out["share_of_all_votes_in_the_precinct_file"] = round(out["precinct_votes_in_options"] / out["state_total_votes_in_options"], 4) if out["state_total_votes_in_options"] else None
    return out
