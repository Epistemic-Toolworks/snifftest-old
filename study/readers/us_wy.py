"""Wyoming Secretary of State, general election 2020-11-03, "2020 Wyoming General Election Results" (one PDF, 473 pages,
the official canvass book). arg: us-wy-2020-11-03.

File: 2020_Wyoming_General_Election_Results.pdf, read as text with poppler's `pdftotext -layout` (called once with a fixed
argument list, no shell). The book holds: a statewide summary by county (the publisher's own totals), then, for each of the
23 counties, "<County> County Official Precinct-by-Precinct Summary" pages: one table per contest, one row per precinct,
a "Total" row, columns = options, Write-Ins, Overvotes, Undervotes. Sublette County's pages are headed "Unofficial" in the
file (the others "Official"); they are read like the rest and flagged in facts.

Poll: county + the file's precinct label (labels such as 13-1 recur between counties). Rows dropped: the per-table "Total"
rows (recognised by the label "Total"; one per table) and the "Total Ballots Cast" tables (not a contest). A "-" cell in a
statewide contest would mean not on the ballot (NaN); none occurs. Write-Ins, Overvotes and Undervotes are not options
(rule 2). Type of poll: "all" (no column). Ballot style: "all". Municipality: the county.
Contests: those held at every poll: United States President, United States Senator, United States Representative
(at-large), Constitutional Amendment A (Q: For / Against) and the two Supreme Court retention questions (Q: Yes / No, one
per justice). Contests of districts (House, Senate, judges of a judicial district) are not held at every poll and are left
out. Option names are as the table headers print them (set in the reader from the statewide pages; the number of columns
is asserted). kind = "mixed". ref: the contest with most valid votes in the file; for that one, the second.
facts: per contest, the sum of the precinct rows against (a) each county's "Total" row in its own table and (b) the
publisher's statewide summary by county (the county line of the statewide summary page of the same contest). Result: all six
contests, all 23 counties, every column (options, write-ins, overvotes, undervotes) equal on both comparisons."""
import re
import subprocess
from pathlib import Path

import numpy as np

NAMES = {
    "United States President": ["Donald J. Trump and Michael R. Pence (R)", "Joseph R. Biden and Kamala D. Harris (D)",
                                'Jo Jorgensen and Jeremy "Spike" Cohen (L)', "Brock Pierce and Karla Ballard (I)"],
    "United States Senator": ["Cynthia M. Lummis (R)", "Merav Ben David (D)"],
    "United States Representative": ["Liz Cheney (R)", "Lynnette Grey Bull (D)", "Richard Brubaker (L)", "Jeff Haggit (CONST.)"],
}
ROW = re.compile(r"^(\S+(?: \S+)*?)\s{2,}((?:-|[\d,]+)(?:\s+(?:-|[\d,]+))+)\s*$")
HEAD = re.compile(r"^\s*(.*?) County (Official|Unofficial) Precinct-by-Precinct Summary")


def _num(s):
    return np.nan if s == "-" else float(s.replace(",", ""))


def _tables(text):
    """yield (kind, county, status, contest key, rows[(label, [numbers])]) for each page"""
    for page in text.split("\f"):
        ls = [l for l in page.split("\n") if l.strip()]
        if len(ls) < 4:
            continue
        m = HEAD.match(ls[0])
        stat = ls[0].strip().startswith("Statewide") and "Official Summary" in ls[0]
        if not m and not stat:
            continue
        title = ls[2].strip()
        if "Total Ballots" in title or "Total Ballots" in ls[1]:
            continue
        key = title
        if stat and title.startswith("Justice of the Supreme Court"):
            names = re.split(r"\s{2,}", ls[3].strip())
            rows = []
            for l in ls[4:]:
                r = ROW.match(l.strip())
                if r:
                    rows.append((r.group(1).strip(), [_num(x) for x in r.group(2).split()]))
            for j, nm in enumerate(names):
                yield "state", None, None, "Justice of the Supreme Court: " + nm, [(lab, v[4 * j:4 * j + 4]) for lab, v in rows]
            continue
        if title == "Justice of the Supreme Court":
            key = title + ": " + ls[3].strip()
        elif title == "Constitutional Amendment A":
            key = title
        rows = []
        for l in ls[3:]:
            r = ROW.match(l.strip())
            if r and not l.lstrip().startswith("Precinct"):
                rows.append((r.group(1).strip(), [_num(x) for x in r.group(2).split()]))
        yield ("state" if stat else "county"), (m.group(1) if m else None), (m.group(2) if m else None), key, rows


BALHEAD = re.compile(r"^\s*(.*?) County (?:Official|Unofficial) Precinct-by-Precinct Total Ballots Summary")
BALROW = re.compile(r"^(\S+(?: \S+)*?)\s{2,}([\d,]+)\s*$")


def _ballots(text):
    """{(county, precinct label): the file's own Total Ballots Cast cell} from the per-county "Total Ballots Summary" pages"""
    out = {}
    for page in text.split("\f"):
        ls = [l for l in page.split("\n") if l.strip()]
        m = BALHEAD.match(ls[0]) if ls else None
        if not m:
            continue
        for l in ls[1:]:
            r = BALROW.match(l.strip())
            if r and r.group(1) != "Total" and not l.lstrip().startswith("Precinct"):
                out[(m.group(1), r.group(1))] = float(r.group(2).replace(",", ""))
    return out


def read(root, arg):
    d = Path(root) / arg
    pdf = d / "2020_Wyoming_General_Election_Results.pdf"
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    prec = {}      # key -> {(county, label): numbers}
    ctot = {}      # key -> {county: Total row}
    stw = {}       # key -> {county: row from statewide page}
    status = {}
    for kind, county, st, key, rows in _tables(text):
        if kind == "state":
            for lab, v in rows:
                stw.setdefault(key, {})[lab] = v
            continue
        status[county] = st
        for lab, v in rows:
            if lab == "Total":
                ctot.setdefault(key, {}).setdefault(county, [0.0] * len(v))
                ctot[key][county] = [a + (0 if np.isnan(b) else b) for a, b in zip(ctot[key][county], v)]
            else:
                prec.setdefault(key, {})[(county, lab)] = v
    keys = [k for k in prec if k in NAMES or k.startswith("Justice of the Supreme Court") or k == "Constitutional Amendment A"]
    polls = [set(prec[k]) for k in keys]
    allp = set().union(*polls)
    held = [k for k in keys if set(prec[k]) == allp]
    ids = sorted(allp, key=lambda x: (x[0], x[1]))
    pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    contests = {}; facts_c = {}
    for k in held:
        width = len(next(iter(prec[k].values())))
        if k in NAMES:
            opts = NAMES[k]; assert width == len(opts) + 3, (k, width)
            name = k
        elif k == "Constitutional Amendment A":
            opts = ["For", "Against"]; assert width == 4; name = "Q: " + k
        else:
            opts = ["Yes", "No"]; assert width == 4; name = "Q: Retain " + k.split(": ", 1)[1]
        V = np.full((n, len(opts)), np.nan)
        for p, v in prec[k].items():
            V[pos[p], :] = v[:len(opts)]
        contests[name] = {"opts": opts, "V": V, "ref": None}
        # facts: precinct sums against county Total rows and the statewide page
        diff_ct = {}; diff_sw = {}
        for c in sorted({p[0] for p in prec[k]}):
            s = np.nansum([v for (cc, _), v in prec[k].items() if cc == c], axis=0) if False else \
                np.sum([np.nan_to_num(np.array(v)) for (cc, _), v in prec[k].items() if cc == c], axis=0)
            t = np.array(ctot.get(k, {}).get(c, [np.nan] * width))
            if not np.array_equal(s, t):
                diff_ct[c] = {"precinct_sum": s.tolist(), "total_row": t.tolist()}
            sw = stw.get(k, {}).get(c)
            if sw is None or not np.array_equal(s, np.array(sw)):
                diff_sw[c] = {"precinct_sum": s.tolist(), "statewide_page": sw}
        facts_c[name] = {"counties_where_precinct_sum_differs_from_county_total_row": diff_ct,
                         "counties_where_precinct_sum_differs_from_statewide_page": diff_sw}
    tot = {k: np.nansum(v["V"]) for k, v in contests.items()}
    order = sorted(tot, key=lambda k: -tot[k])
    for k in contests:
        contests[k]["ref"] = order[1] if k == order[0] else order[0]
    facts = {"polls": n, "counties": len({p[0] for p in ids}), "contests_taken": list(contests),
             "contests_not_at_every_poll_left_out": int(len([k for k in prec if k not in held])),
             "counties_headed_Unofficial_in_file": sorted(c for c, s in status.items() if s == "Unofficial"),
             "per_contest_sums_check": facts_c}
    bal = _ballots(text)
    out_turnout = {"voters": np.array([bal.get(p, np.nan) for p in ids], float)} if bal and any(p in bal for p in ids) else None
    res = {"name": arg, "tested_on": "Wyoming general election 2020-11-03: statewide contests, precinct-by-precinct summaries in the canvass book PDF",
            "kind": "mixed", "ids": [f"{c}|{p}" for c, p in ids], "muni": [c for c, _ in ids], "grp": ["all"] * n,
            "style": ["all"] * n, "contests": contests, "facts": facts}
    if out_turnout is not None:
        res["turnout"] = out_turnout
    return res
