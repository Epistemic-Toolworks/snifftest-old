"""North Carolina State Board of Elections, "results_pct" for the statewide primary of 2008-05-06 (folder us-nc-2008-05-06,
results_pct_20080506.zip). arg: the folder's name, us-nc-2008-05-06.
This vote's file has a layout us_nc_early.py cannot read, so this reader brings the file into that reader's table and lets
that reader (not edited; loaded here) do everything else: poll = county + precinct label, type of poll read off the label,
municipality = county, ballot style "all", write-ins not options, ref = contest with most valid votes, and so on. Read its
docstring for all of it.
The layout: one TAB-delimited text file of 189,678 rows with NO header line; ten fields per row: county, date (05/06/2008),
precinct, contest (the party in the name, e.g. "US SENATE - DEM"), choice, party, three vote counts (the file does not name them;
they are the ways of voting), and the total. On every row the three counts add up to the total (facts counts exceptions).
The files of the other years have a "contest type" column (S = state). This one has none, so the reader takes the contests held
in all 100 counties (the same test the other years apply after the type): they are the statewide ones (President, US Senate,
Governor, the Council of State offices, the two statewide Court of Appeals seats); every other contest of the file is held in
fewer than 100 counties. facts of us_nc_early.py lists the counts.
TOTALS CHECK: none exists. NCSBE publishes no canvass for this primary on dl.ncsbe.gov (see us_nc_early.py); the folder holds no
totals file, so facts cannot say the sums equal the publisher's totals. What facts says is from the file alone: the three counts add
up to the total on every row, every taken contest is held in all 100 counties."""
import importlib.util
import io
import zipfile
from pathlib import Path

import pandas as pd

_spec = importlib.util.spec_from_file_location("reader_us_nc_early_base", Path(__file__).resolve().parent / "us_nc_early.py")
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)


def _load(root, arg):
    d = Path(root) / arg
    z = sorted(d.glob("results_pct_*.zip"))[0]
    with zipfile.ZipFile(z) as zf:
        m = [n for n in zf.namelist() if n.lower().endswith(".txt")][0]
        raw = zf.read(m)
    df = pd.read_csv(io.BytesIO(raw), sep="\t", header=None, dtype=str, keep_default_na=False, encoding="latin-1", index_col=False)
    assert df.shape[1] == 10, df.shape
    df.columns = ["county", "date", "precinct", "contest", "choice", "party", "Election Day", "One Stop", "Absentee by Mail", "total"]
    for c in df.columns:
        df[c] = df[c].str.strip()
    df["contest_type"] = "S"      # not published: every contest is a candidate here; the all-counties test does the work
    df["gid"] = df["contest"]
    df["v"] = pd.to_numeric(df["total"])
    for c in ("Election Day", "One Stop", "Absentee by Mail"):
        df[c] = pd.to_numeric(df[c])
    return df, z.name, m


_base._load = _load


def read(root, arg):
    t = _base.read(root, arg)
    f = t["facts"]
    f["ways_of_voting_columns"] = "three unnamed count columns in the file (header-less); named only inside the reader's check"
    f["note"] = "no contest-type column in this file: contests held in all 100 counties are taken (see docstring); no publisher totals exist for this vote"
    return t
