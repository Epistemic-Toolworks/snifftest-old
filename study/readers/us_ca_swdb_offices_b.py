"""California statewide OFFICES by precinct, Statewide Database (UC Berkeley) "sov data by svprec" table, with the Secretary of
State's official county totals in the OLD Excel format (.xls). Same reading as us_ca_swdb_offices.py (not edited; this file
loads it and replaces only its function _official): same poll (one svprec row, total rows dropped by the four name rules),
same options (one column per candidate, in the file's order), same contests (the statewide offices), same blanks and
withheld cells. Read that docstring for them.
arg: the data folder's name, e.g. us-ca-2018-11-06 (folder holds one svprec zip and the Secretary of State's file
csv-candidates.xls beside it).
What differs: the official file is "csv-candidates.xls" (the Secretary of State's Statement of Vote export: one row per county
and candidate, 58 counties plus a "State Totals" row; columns CONTEST_NAME, CANDIDATE_NAME, WRITE_IN_FLAG, VOTE_TOTAL). It is an
OLD .xls (the stream is called WORKBOOK in capitals), read with the study's _xls.py through a wrapper that also accepts that
name; no xlrd is needed. facts["comparison_with_secretary_of_state"] compares, per contest, the sorted non-zero column sums of the
precinct file with the sorted non-zero statewide candidate totals (sum of the 58 county rows, write-in candidates left out);
the file's columns carry no candidate names, only party and a sequence number, so a sorted comparison is what the data allow.
facts["state_totals_row_equals_sum_of_counties"] says whether the file's own "State Totals" rows equal the sum of its county rows."""
import importlib.util
from pathlib import Path

import pandas as pd

_here = Path(__file__).resolve().parent


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, _here / fname)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


_xls = _load("reader_xls_for_ca_b", "_xls.py")
_orig_stream = _xls._ole_stream
_xls._ole_stream = lambda d, want=("Workbook", "Book", "WORKBOOK"): _orig_stream(d, want)
_base = _load("reader_us_ca_swdb_offices_base", "us_ca_swdb_offices.py")
_orig_official = _base._official
_state_rows = {}


def _official(folder):
    xs = sorted(Path(folder).glob("csv-candidates.xls"))
    if not xs:
        return _orig_official(folder)
    rows = list(_xls.sheets(xs[0].read_bytes()).values())[0]
    x = pd.DataFrame(rows[1:], columns=rows[0]).rename(columns={
        "CONTEST_NAME": "Contest Name", "CANDIDATE_NAME": "Candidate Name", "WRITE_IN_FLAG": "Write-in Flag"})
    x["v"] = pd.to_numeric(x["VOTE_TOTAL"], errors="coerce").fillna(0)
    st = x[x["COUNTY_NAME"] == "State Totals"]
    co = x[x["COUNTY_NAME"] != "State Totals"]
    a = st.groupby(["Contest Name", "Candidate Name"])["v"].sum()
    b = co.groupby(["Contest Name", "Candidate Name"])["v"].sum()
    _state_rows["equal"] = bool(len(a) and a.sort_index().equals(b.reindex(a.index).sort_index()))
    _state_rows["counties"] = int(co["COUNTY_NAME"].nunique())
    return co[co["Write-in Flag"].fillna("N").str.upper() != "Y"], xs[0].name


_base._official = _official


def read(root, arg):
    t = _base.read(root, arg)
    t["facts"]["state_totals_row_equals_sum_of_counties"] = _state_rows.get("equal")
    t["facts"]["official_county_rows_counties"] = _state_rows.get("counties")
    return t
