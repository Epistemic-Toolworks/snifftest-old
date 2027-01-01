"""California statewide OFFICES by precinct: the Statewide Database's (UC Berkeley) "sov data by svprec" tables, its rebuild of
the counties' Statements of Vote (the same files us_ca_swdb.py reads for propositions). arg: the data folder's name,
e.g. us-ca-2024-11-05 (G24), us-ca-2024-03-05 (P24), us-ca-2022-11-08 (G22), us-ca-2022-06-07 (P22).
The folder holds one zip (the table inside is read in memory: the .csv, or the .dbf where the zip has one) and, as the
official totals, the Secretary of State's candidate file for the vote (csv-candidates.xlsx / csv-all-candidates.xlsx; for 2020-03-03 an old
.xls that needs the xlrd package, so there facts says "official_file": null and no comparison is made,
per county and candidate) saved beside it.

Poll = one precinct row, exactly as us_ca_swdb.py reads it: poll id = SVPREC_KEY (a key that comes up again gets "#2", "#3");
municipality = county code (COUNTY_COD, else FIPS); style "all"; type of poll "all" (no column for it). Rows dropped (rule 1),
recognised by the precinct name SVPREC upper-cased, the same four rules as us_ca_swdb.py: name ends with TOT (county and
district totals), contains SOV_ (district subtotals), is NULL, starts with NO_DATA; and any dbf record flagged deleted.
Every other row stays as published.

Contests = the statewide offices in the file, found by column name: columns <OFFICE><PARTY><NN> where OFFICE is one of
PRS (President), USS (US Senate, full term), USP (US Senate, partial term), GOV, LTG, SOS, CON (Controller), TRS (Treasurer),
ATG, INS, SPI (Superintendent of Public Instruction). District offices (ASS, SEN, CNG, BOE) are not statewide and are left out
(listed in facts). One option per column, in the file's column order, named by the column (the file carries party and a
sequence number, not candidate names: PRSDEM01 is the first Democratic candidate of the President contest, matched to a
name only through the Secretary of State's file, see facts). The President contest in a primary (election code starts with
"p") is one contest per party ("President (DEM)", ...): each party's primary is its own ballot. A contest whose columns
are all-zero at every poll is kept as published.
Withheld cells: the 2024 files hold the text *** in every vote column of some rows (4,748 of 51,299 rows in G24); the
publisher's value is withheld, so the cell is NaN (a value that exists but is not given), counted in facts. A comparison
with the official totals is therefore short by those votes.
Blank cells: a blank in a vote column of a kept row is read as 0 and counted in facts["blank_cells_read_as_0"].
Kind: mixed (several offices at the same polls).

facts: per contest, the file's column sums ("sums") and the Secretary of State's statewide candidate totals (sum of the 58
county rows of csv-*.xlsx, write-in candidates left out). The file's columns carry no names, so the comparison is of the
two sorted lists of totals per contest ("sorted_totals_equal"); zero totals are left out of both sides first."""
import importlib.util
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OFFICES = {"PRS": "President", "USS": "US Senate (full term)", "USP": "US Senate (partial term)", "GOV": "Governor",
           "LTG": "Lieutenant Governor", "SOS": "Secretary of State", "CON": "Controller", "TRS": "Treasurer",
           "ATG": "Attorney General", "INS": "Insurance Commissioner", "SPI": "Superintendent of Public Instruction"}
COL = re.compile(r"^(" + "|".join(OFFICES) + r")([A-Z]{3})(\d\d)$")
DISTRICT = re.compile(r"^(ASS|SEN|CNG|BOE)([A-Z]{3})(\d\d)$")
PARTY = {"DEM": "Democratic", "REP": "Republican", "AIP": "American Independent", "GRN": "Green", "LIB": "Libertarian", "PAF": "P and F"}
KEEP = ("COUNTY_COD", "FIPS", "SVPREC_KEY", "SVPREC", "ELECTION", "TYPE", "METHOD", "TOTREG", "TOTVOTE")
NAME = {"PRS": r"^President", "USS": r"^US Senate - (?!3|.*Partial)", "USP": r"Partial|^US Senate - 3", "GOV": r"^Governor$",
        "LTG": r"^Lieutenant Governor", "SOS": r"^Secretary of State", "CON": r"^Controller", "TRS": r"^Treasurer",
        "ATG": r"^Attorney General", "INS": r"^Insurance Commissioner", "SPI": r"^Superintendent"}


def _base():
    spec = importlib.util.spec_from_file_location("reader_us_ca_swdb_base", Path(__file__).resolve().parent / "us_ca_swdb.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _official(folder):
    xs = sorted(folder.glob("csv-*.xlsx")) or sorted(folder.glob("csv-*.xls"))
    if not xs:
        return None
    try:
        x = pd.read_excel(xs[0], dtype=str)
    except ImportError:          # an old .xls needs the xlrd package, which this environment does not have
        return None
    x["v"] = pd.to_numeric(x["Vote Total"], errors="coerce").fillna(0)
    return x[x["Write-in Flag"].fillna("N").str.upper() != "Y"], xs[0].name


def read(root, arg):
    folder = Path(root) / arg
    b = _base()
    zips = sorted(folder.glob("*.zip")); assert len(zips) == 1, f"{arg}: expected one zip, found {len(zips)}"
    with zipfile.ZipFile(zips[0]) as z:
        tables = [m for m in z.namelist() if m.lower().endswith((".dbf", ".csv"))]
        member = sorted(tables, key=lambda m: not m.lower().endswith(".dbf"))[0]
        raw = z.read(member)
    want = lambda c: c in KEEP or COL.match(c) is not None
    cols, T, deleted = (b._dbf if member.lower().endswith(".dbf") else b._csv)(raw, want)
    county = T["COUNTY_COD"] if "COUNTY_COD" in T else T["FIPS"]
    key = T["SVPREC_KEY"] if "SVPREC_KEY" in T else county + T["SVPREC"]
    name = T["SVPREC"].str.upper()
    why = np.select([name.str.endswith("TOT"), name.str.contains("SOV_", regex=False), name == "NULL", name.str.startswith("NO_DATA"), deleted],
                    ["name ends with TOT", "name contains SOV_", "name is NULL", "name starts with NO_DATA", "flagged deleted in the dbf, not a total by name"], default="")
    keep = why == ""
    P, k = T[keep], key[keep]
    nth = k.groupby(k).cumcount()
    ids = [x if i == 0 else f"{x}#{i + 1}" for x, i in zip(k, nth)]
    prim = str(P["ELECTION"].iloc[0]).lower().startswith("p") if "ELECTION" in P else arg[-5:-3] in ("02", "03", "06")
    groups = {}
    for c in cols:
        m = COL.match(c)
        if m:
            groups.setdefault(m.group(1), []).append((c, m.group(2)))
    contests, sums, blank, star = {}, {}, 0, 0
    for off, lst in groups.items():
        parts = {f"{OFFICES[off]} ({p})": [(c, q) for c, q in lst if q == p] for p in dict.fromkeys(q for _, q in lst)} if (off == "PRS" and prim) else {OFFICES[off]: lst}
        for nm, items in parts.items():
            cs = [c for c, _ in items]
            raw_cells = P[cs]
            blank += int((raw_cells == "").sum().sum())
            star += int((raw_cells == "***").sum().sum())
            M = raw_cells.apply(lambda s: pd.to_numeric(s.replace("", "0").replace("***", np.nan))).values.astype(float)
            contests[nm] = {"opts": cs, "V": M, "ref": None, "_office": off, "_party": items[0][1] if (off == "PRS" and prim) else None}
            sums[nm] = {c: int(np.nansum(M[:, j])) for j, c in enumerate(cs)}
    assert contests, f"{arg}: no statewide office columns"
    valid = {kk: float(np.nansum(v["V"])) for kk, v in contests.items()}
    order = sorted(valid, key=valid.get, reverse=True)
    for kk in contests:
        contests[kk]["ref"] = (order[1] if kk == order[0] else order[0]) if len(order) > 1 else None
    out = {kk: {"opts": v["opts"], "V": v["V"], "ref": v["ref"]} for kk, v in contests.items()}

    cmp_ = {}
    off = _official(folder)
    if off:
        x, xname = off
        for nm, v in contests.items():
            sel = x[x["Contest Name"].str.contains(NAME[v["_office"]], regex=True)]
            if v["_party"]:
                sel = x[x["Contest Name"] == "President " + PARTY[v["_party"]]]
            elif v["_office"] == "PRS" and not prim:
                sel = sel[sel["Contest Name"].str.fullmatch("President")]
            tot = sorted(int(t) for t in sel.groupby("Candidate Name")["v"].sum().values if t > 0)
            mine = sorted(int(t) for t in sums[nm].values() if t > 0)
            cmp_[nm] = {"file_columns_nonzero": len(mine), "official_candidates_nonzero": len(tot), "sorted_totals_equal": mine == tot,
                        "file_total": sum(mine), "official_total": sum(tot)}
    facts = {"file": f"{zips[0].name} / {member}", "rows_in_file": int(len(T)), "polls": len(ids), "counties_with_polls": int(county[keep].nunique()),
             "rows_dropped_by_reason": {r: int(v) for r, v in pd.Series(why[~keep]).value_counts().items()},
             "keys_repeated": int((nth > 0).sum()), "statewide_office_columns": {o: [c for c, _ in l] for o, l in groups.items()},
             "district_office_columns_left_out": sorted({m.group(1) for c in cols if (m := DISTRICT.match(c))} | {m.group(1) for c in T.columns if (m := DISTRICT.match(c))}),
             "blank_cells_read_as_0": blank, "cells_withheld_as_three_stars_read_as_NaN": star, "sums": sums, "official_file": off[1] if off else None,
             "comparison_with_secretary_of_state": cmp_,
             "all_contests_sorted_totals_equal": bool(cmp_) and all(c["sorted_totals_equal"] for c in cmp_.values())}
    # a race with one option has nothing to compare and the fixed engine cannot read it: left out here, listed in facts (19 Dec, PREREGISTRATION)
    _one = [k for k, c in out.items() if len(c["opts"]) < 2]
    for k in _one:
        del out[k]
    for c in out.values():
        if c.get("ref") in _one:
            c["ref"] = next((k for k in out if out[k] is not c), None)
    facts["unopposed_races_left_out"] = _one
    # turnout: the file's own TOTVOTE (ballots cast) cell per precinct row (withheld "***" -> NaN). Every statewide office
    # is voted by all voters, one choice each; a primary's President-by-party contest is a party ballot, so it gets no figure (named contests only).
    tcols = {k: pd.to_numeric(P[c].replace("***", np.nan), errors="coerce").to_numpy(float) for k, c in (("voters", "TOTVOTE"),) if c in P}   # TOTREG is not used: a precinct's mail row (own poll here) carries 0 registered, so it is not that poll's figure
    turnout = None
    if tcols:
        party = [k for k in out if contests[k]["_party"]]
        turnout = tcols if not party else ({k: dict(tcols) for k in out if k not in party} or None)
    return {"name": arg, "tested_on": f"United States, California, statewide offices, {arg[-10:]}, by precinct (Statewide Database svprec)",
            "kind": "mixed", "ids": ids, "muni": county[keep].tolist(), "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": out, "facts": facts, **({"turnout": turnout} if turnout else {})}
