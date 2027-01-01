"""Hong Kong, Registration and Electoral Office results by counting station (点票站; each is a polling place), the publisher's own open-data
CSV files on elections.gov.hk (listed on data.gov.hk). arg: the data folder's name.
  hk-nat-2025-12-07  Legislative Council general election of 7 Dec 2025, the ten geographical constituencies (LC1..LC10, two seats each, one
                     vote per elector): files 2025_cs_result_LC1.csv ... LC10.csv (one per constituency) and the publisher's summary file
                     2025LCGE_counting_results.csv (every candidate's total, also the functional and Election Committee constituencies)
  hk-nat-2023-12-10  District Council ordinary election of 10 Dec 2023, the 44 directly elected geographical constituencies (two seats each):
                     counting_results_A1.csv ... T1.csv, one file per constituency
Both: kind races, one contest, candidates differ by constituency. The files carry NO party or name per candidate in the polling-place table (the
2025 summary file has names, no party), so an option column is the ballot number: "candidate no. 1" ... "candidate no. 6", the same column in every
constituency, NaN where the constituency has fewer candidates; style = constituency (so no column is ever pooled across constituencies). Valid
votes only; the files have no invalid, electors or turnout columns.
POLL = one row of a constituency file (a counting station with its code) and nothing is dropped (the files have no total rows; no void or merged
rows are marked). 2025 types of poll, from the code: letter + four digits -> "counting station"; CMCS (one row per constituency, "Kowloon Park Sports
Centre - LCn", a central counting station) -> "CMCS central counting station"; ZEC01 (one row, "Hong Kong Convention and Exhibition Centre (for counting
misplaced ballot papers)") -> "misplaced ballot papers". 2023: letter + four digits -> "polling station"; codes beginning NB (35 rows, "Covered
Playground ... - Hong Wan" and the like; the publisher gives no definition) -> "NB-coded station". Municipality: the constituency (no area lies between a
poll and its constituency in the file). ids = constituency | station code (CMCS and ZEC01 occur once in each constituency file, so ids do not repeat). Candidate cells are written "1,664" (comma) and a cell "--": in a column where
the constituency has votes elsewhere it is read as 0 (facts counts these cells; the 2025 sums then equal the publisher's totals), in a column that is "--" in
every row of the constituency (2023) the candidate is not on the ballot there (NaN). Cells may carry trailing tabs (stripped). The 2023 files are not all
UTF-8 (S1, S2, S3, T1 are Big5): only the English columns are used and the file is read as Big5-HKSCS when UTF-8 fails.
facts: 2025: every constituency's station sums set against the publisher's own per-candidate totals (summary file). 2023: the publisher gives no totals
file or total row for the District Council election (its results page fills the numbers in by script); facts says so and carries only the internal counts."""
import csv
import io
import re
from pathlib import Path

import numpy as np

K = 6
LC = {"hk-nat-2025-12-07": "Hong Kong, Legislative Council geographical constituencies (10 constituencies), 7 Dec 2025, by counting station",
      "hk-nat-2023-12-10": "Hong Kong, District Council ordinary election (44 geographical constituencies), 10 Dec 2023, by counting station"}


def _text(path):
    b = Path(path).read_bytes()
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("big5hkscs", errors="replace")


def _val(x):
    x = x.strip()
    if x == "" or x.startswith("--"):
        return None
    return int(x.replace(",", ""))


def read(root, arg="hk-nat-2025-12-07"):
    arg = arg or "hk-nat-2025-12-07"
    folder = Path(root) / arg
    ids, muni, grp, style, rows_v = [], [], [], [], []
    per_const = {}
    dash_zero = 0
    if arg == "hk-nat-2025-12-07":
        files = [(f"LC{i}", folder / f"2025_cs_result_LC{i}.csv") for i in range(1, 11)]
    else:
        files = sorted(((f.stem.replace("counting_results_", ""), f) for f in folder.glob("counting_results_*.csv")), key=lambda x: x[0])
    nfile_rows = 0
    for cname, f in files:
        rr = list(csv.reader(io.StringIO(_text(f))))
        head, body = rr[0], rr[1:]
        if arg == "hk-nat-2025-12-07":
            ncand = len(head) - 3
            cells = [r[3:3 + ncand] for r in body]
            codes = [r[0].strip() for r in body]
        else:
            assert all(len(r) == 12 for r in rr)
            ncand = 6
            cells = [r[6:12] for r in body]
            codes = [r[3].strip() for r in body]
            assert all(r[0].strip() == cname for r in body), f.name
        vals = [[_val(c) for c in row] for row in cells]
        on = [any(v[j] is not None for v in vals) for j in range(ncand)]
        if arg == "hk-nat-2025-12-07":
            on = [True] * ncand          # 2025: every candidate is on the constituency ballot (each has votes at ordinary stations)
            assert all(any(v[j] is not None for v in vals) for j in range(ncand))
        for code, v in zip(codes, vals):
            row = [np.nan] * K
            for j in range(ncand):
                if on[j]:
                    if v[j] is None:
                        dash_zero += 1
                    row[j] = 0.0 if v[j] is None else float(v[j])
            rows_v.append(row)
            ids.append(f"{cname}|{code}")
            muni.append(cname)
            style.append(cname)
            if arg == "hk-nat-2025-12-07":
                grp.append("CMCS central counting station" if code == "CMCS" else "misplaced ballot papers" if code == "ZEC01" else "counting station")
            else:
                grp.append("NB-coded station" if code.startswith("NB") else "polling station")
        per_const[cname] = (ncand, on, len(body))
        nfile_rows += len(body)
    assert len(set(ids)) == len(ids), "poll ids repeat"
    Vm = np.array(rows_v, float)
    opts = [f"candidate no. {j + 1}" for j in range(K)]
    keep = np.isfinite(Vm).any(axis=0)
    assert keep[:max(c[0] for c in per_const.values())].all()
    Vm = Vm[:, keep]; opts = [o for o, k_ in zip(opts, keep) if k_]
    facts = {"files": [f.name for _, f in files], "rows_in_files": nfile_rows, "polls": len(ids), "constituencies": len(files), "rows_dropped": "none (no total, void or merged rows in these files)",
             "dash_cells_read_as_0_in_a_column_with_votes_elsewhere": dash_zero,
             "polls_by_type": {t: grp.count(t) for t in sorted(set(grp))},
             "sums_by_ballot_number": {o: int(np.nansum(Vm[:, j])) for j, o in enumerate(opts)}}
    if arg == "hk-nat-2025-12-07":
        summ = list(csv.reader(io.StringIO(_text(folder / "2025LCGE_counting_results.csv"))))[1:]
        tot = {}
        for r in summ:
            if r[0] in {c for c, _ in files}:
                tot[(r[0], int(r[3]))] = int(r[8].replace(",", ""))
        res, bad = 0, []
        sty = np.array(style)
        for (c, no), v in tot.items():
            s = np.nansum(Vm[sty == c, no - 1])
            if int(s) == v:
                res += 1
            else:
                bad.append((c, no, int(s), v))
        facts["vs_publisher_summary_file"] = {"candidate_totals_in_summary_for_LC1_to_LC10": len(tot), "equal_to_station_sums": res, "different": bad,
                                              "note": "summary file 2025LCGE_counting_results.csv, columns 'Votes Obtained' by constituency code and candidate number (counts at counting stations include CMCS and ZEC01 rows)"}
        facts["valid_votes"] = int(np.nansum(Vm))
        facts["valid_votes_from_summary"] = int(sum(tot.values()))
    else:
        facts["vs_publisher_totals"] = ("none available: data.gov.hk lists only the 44 counting_results_*.csv files for this election (no total row in them); the "
                                        "results page rs_dcgc.html fills its numbers in by script (every cell is '--' in the saved page). The sums are therefore not set against a publisher total.")
        facts["valid_votes"] = int(np.nansum(Vm))
    return {"name": arg, "tested_on": LC[arg], "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"constituency": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
