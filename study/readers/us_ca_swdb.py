"""California statewide propositions by precinct: the Statewide Database's (UC Berkeley) "sov data by svprec" tables,
its rebuild of the counties' Statements of Vote. arg: the data folder's name, e.g. "us-ca-2004-11-02".
The folder holds one zip; the table inside is read in memory (the .dbf where the zip has one, else the .csv).

Poll = one precinct row. Poll id = SVPREC_KEY as published (county code + precinct name; built the same way for the
March 2002 file, which has no such column). A key that comes up again gets "#2", "#3", ... so ids stay unique (only
June 2006 needs it); the rows are not merged. Municipality = county code (COUNTY_COD or FIPS). Style "all".
Type of poll "all": no file has a column for it. TYPE, METHOD and ELECTION, where present, hold one value for the
whole file, and CITY (March 2002) is the first three characters of the precinct name. Absentee rows exist only as
precinct names (ABS101, a trailing A) and are left as the polls they are published as.
Questions = every proposition with both a Yes and a No column, in the file's column order (the 2003 recall question
is one); answers "yes" then "no" whichever column the file puts first. Candidate columns are not read.

Rows dropped (rule 1), recognised by the precinct name SVPREC, upper-cased:
  ends with TOT       county totals (CNTYTOT, SOVTOT) and district totals (AD.._TOT, CD.._TOT, SD.._TOT, BE.._TOT)
  contains SOV_       district subtotals (SOV_AD.., SOV_CD.., SOV_SD.., SOV_BE..)
  is NULL             a county's total, repeated (November 2004)
  starts with NO_DATA the publisher's placeholder for a county it had no results for; every number is asterisks
and any record the dbf itself flags as deleted ('*'; in these files they are all TOT rows).
Every other row stays as published: nothing is merged, corrected or re-labelled. That includes June 2006, where the
rows under county code 06045 are a second copy of the rows of counties 06001 to 06043 (22 county totals under one
code), so that file's sums stand well above the official ones.

facts: the Yes and No sum of every proposition ("sums"), the rows dropped by reason, and, where the file still
carries its SOVTOT rows (the publisher's own county totals), the poll sums minus those totals."""
import io
import re
import struct
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

PROP = re.compile(r"^(?:PR_?(\d+[A-Z]?)_?|(RECALL))(YES|NO|Y|N)$")      # PR40YES, PR46N, PR_60A_Y, RECALLY
KEEP = ("COUNTY_COD", "FIPS", "SVPREC_KEY", "SVPREC", "ELECTION", "TYPE", "METHOD", "TOTREG", "TOTVOTE")


def _dbf(b, want):
    """A dBase III table (bytes): its column names, the wanted columns as stripped strings, and which records are
    flagged deleted. Reads the fixed-width records only."""
    n, hlen, rlen = struct.unpack("<IHH", b[4:12])
    fields, off = [], 32
    while b[off] != 0x0D:
        fields.append((b[off:off + 11].split(b"\x00")[0].decode("ascii"), b[off + 16]))
        off += 32
    dt = np.dtype([("_flag", "S1")] + [(f, f"S{w}") for f, w in fields])
    assert dt.itemsize == rlen and hlen + n * rlen <= len(b), "dbf header does not match its records"
    a = np.frombuffer(b, dt, count=n, offset=hlen)
    T = pd.DataFrame({f: np.char.decode(np.char.strip(a[f]), "latin-1") for f, _ in fields if want(f)})
    return [f for f, _ in fields], T, a["_flag"] == b"*"


def _csv(b, want):
    cols = pd.read_csv(io.BytesIO(b), nrows=0, encoding="latin-1").columns.tolist()
    T = pd.read_csv(io.BytesIO(b), dtype=str, keep_default_na=False, encoding="latin-1", usecols=[c for c in cols if want(c)])
    return cols, T.apply(lambda s: s.str.strip()), np.zeros(len(T), bool)


def read(root, arg):
    zips = sorted((Path(root) / arg).glob("*.zip"))
    assert len(zips) == 1, f"{arg}: expected one zip, found {len(zips)}"
    with zipfile.ZipFile(zips[0]) as z:
        tables = [m for m in z.namelist() if m.lower().endswith((".dbf", ".csv"))]
        member = sorted(tables, key=lambda m: not m.lower().endswith(".dbf"))[0]
        b = z.read(member)
    cols, T, deleted = (_dbf if member.lower().endswith(".dbf") else _csv)(b, lambda c: c in KEEP or PROP.match(c) is not None)

    found = {}                                                          # label -> {"Y": column, "N": column}, in column order
    for c in cols:
        m = PROP.match(c)
        if m:
            found.setdefault(f"Prop {m.group(1)}" if m.group(1) else "Recall", {})[m.group(3)[0]] = c
    qs = [(lab, yn["Y"], yn["N"]) for lab, yn in found.items() if len(yn) == 2]
    assert qs, f"{arg}: no proposition with a Yes and a No column"

    county = T["COUNTY_COD"] if "COUNTY_COD" in T else T["FIPS"]
    key = T["SVPREC_KEY"] if "SVPREC_KEY" in T else county + T["SVPREC"]
    name = T["SVPREC"].str.upper()
    total = name.str.endswith("TOT") | name.str.contains("SOV_", regex=False) | (name == "NULL")
    why = np.select([name.str.endswith("TOT"), name.str.contains("SOV_", regex=False), name == "NULL", name.str.startswith("NO_DATA"), deleted],
                    ["name ends with TOT", "name contains SOV_", "name is NULL", "name starts with NO_DATA", "flagged deleted in the dbf, not a total by name"], default="")
    keep = why == ""
    P, k = T[keep], key[keep]
    nth = k.groupby(k).cumcount()
    ids = [x if i == 0 else f"{x}#{i + 1}" for x, i in zip(k, nth)]

    contests, sums = {}, {}
    for i, (lab, y, n) in enumerate(qs):
        M = np.column_stack([pd.to_numeric(P[y]), pd.to_numeric(P[n])]).astype(float)
        assert np.isfinite(M).all(), f"{arg}: {lab} has a blank cell in a precinct row"
        contests[f"Q{i + 1}"] = {"opts": ["yes", "no"], "V": M, "ref": None if len(qs) == 1 else ("Q2" if i == 0 else "Q1")}
        sums[lab] = {"yes": int(M[:, 0].sum()), "no": int(M[:, 1].sum())}

    dropped = pd.Series(why[~keep]).value_counts().to_dict()
    facts = {"file": f"{zips[0].name} / {member}", "rows_in_file": int(len(T)), "polls": len(ids), "counties_with_polls": int(county[keep].nunique()),
             "total_like_rows_dropped": int(total.sum()), "no_data_rows_dropped": int(dropped.get("name starts with NO_DATA", 0)),
             "rows_dropped_by_reason": {r: int(v) for r, v in dropped.items()},
             "records_flagged_deleted_in_dbf": int(deleted.sum()), "of_which_total_like_by_name": int((deleted & total).sum()),
             "question_labels": [lab for lab, _, _ in qs], "question_columns": {lab: [y, n] for lab, y, n in qs}, "sums": sums,
             "keys_repeated": int((nth > 0).sum()), "polls_with_blank_precinct_name": int((P["SVPREC"] == "").sum()),
             "file_wide_columns": {c: sorted(P[c].unique().tolist()) for c in ("ELECTION", "TYPE", "METHOD") if c in P}}
    turnout = {c: pd.to_numeric(P[c], errors="coerce").to_numpy(float) for c in ("TOTVOTE",) if c in P}      # the file's own ballots-cast (TOTVOTE) cell, per precinct row. TOTREG is not used: a precinct's mail row is a poll of its own here and carries 0 registered
    S = T[(name == "SOVTOT") & ~deleted]                                # the publisher's own county totals, where the file still carries them
    if len(S):
        per = county[S.index].value_counts()
        facts["sovtot_rows"] = {"rows": int(len(S)), "county_codes": int(len(per)), "county_codes_with_several": {c: int(v) for c, v in per[per > 1].items()},
                                "poll_sums_minus_sovtot_sums": {lab: {"yes": sums[lab]["yes"] - int(pd.to_numeric(S[y]).sum()), "no": sums[lab]["no"] - int(pd.to_numeric(S[n]).sum())}
                                                                for lab, y, n in qs}}
    d = date.fromisoformat(arg[-10:])
    return {"name": arg, "tested_on": f"United States, California, statewide propositions, {d.day} {d:%B %Y}, by precinct (Statewide Database svprec)",
            "kind": "questions", "ids": ids, "muni": county[keep].tolist(), "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": contests, "facts": facts,
            **({"turnout": {"voters": turnout["TOTVOTE"]}} if "TOTVOTE" in turnout else {})}
