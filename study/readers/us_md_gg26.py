"""Maryland State Board of Elections, 2026 general election (2026-11-03) precinct files. arg: us-md-2026-11-03.

The 2026 files have the layout of the 2022 and 2024 files read by us_md.py (GG26_AllPrecincts.csv,
GG26_AllPrecinctsQuestions.csv; official totals GG26_NNCountyResults.csv and GG26_NNQuestionResults.csv, NN = 01..24),
so this reader loads us_md.py from the same folder, adds the 2026 file names to its tables in memory (the file us_md.py
is not changed) and calls its read(). Everything in the us_md.py docstring applies: poll = county + election
district - precinct, early / election-night / mail-in / provisional channels summed into the precinct, Write-In?=Y rows
are not options, statewide offices and State questions only, facts["comparison"] = precinct sums against the sums of the
24 county files' "Total Votes" (and "Total Votes Against") columns.
"""
import importlib.util
from pathlib import Path


def read(root, arg):
    spec = importlib.util.spec_from_file_location("reader_us_md_base", Path(__file__).resolve().parent / "us_md.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.FILES["us-md-2026-11-03"] = ("GG26_AllPrecincts.csv", "GG26_AllPrecinctsQuestions.csv")
    m.PREFIX["us-md-2026-11-03"] = "GG26"
    return m.read(root, arg)
