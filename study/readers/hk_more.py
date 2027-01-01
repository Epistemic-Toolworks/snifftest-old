"""Hong Kong, Registration and Electoral Office (REO) results by counting station (each is a polling place): the publisher's own open-data CSV files on
elections.gov.hk (listed on data.gov.hk). Four more votes of the layouts of hk.py (which is not edited); arg = the data folder's name:
  hk-nat-2021-12-19  Legislative Council general election of 19 Dec 2021, the ten geographical constituencies (LC1..LC10, 2 seats each, one vote per elector):
                     2021_cs_result_LC1.csv ... LC10.csv; kind races, style = constituency; totals: the publisher's 2021LCGE_counting_results.csv
  hk-nat-2016-09-04  Legislative Council general election of 4 Sep 2016, the five geographical constituencies (list PR; LC1..LC5): 2016_cs_result_LC1..5.csv;
                     kind races, style = constituency, one column per LIST NUMBER ("list no. 1".."list no. 15"; lists are numbered per constituency, so the same
                     number is a different list in another constituency and no column is pooled across styles); totals: 2016_gc_count_result_LC1..5.csv
  hk-nat-2016-09-04-ds  same day, the District Council (Second) functional constituency (one territory-wide ballot, lists 801..809): 2016_cs_result_DS.csv;
                     kind lists, style "all"; totals: 2016_ds_count_result.csv
  hk-nat-2019-11-24  District Council ordinary election of 24 Nov 2019, directly elected constituencies (one seat each) contested: counting_results_A..T.csv
                     (one file per District Council, a letter; the rows carry the constituency code, e.g. A01); kind races, style = constituency code
  hk-nat-2015-11-22  same for the District Council ordinary election of 22 Nov 2015
POLL = one row of a counting-station file (a station code such as A0101); nothing is dropped (no total, void or merged rows; every file has its rows read in full).
Options: valid votes of each candidate (or list) by ballot number / list number; blank, invalid and total columns are not options ('Total' of 2016 is
checked, not used). A "--" cell is "no votes recorded": in a column where the constituency has votes elsewhere it is read as 0 (counted in facts), in a column
that is "--" in every row of the constituency the candidate is not on the ballot there (NaN). A poll whose every cell is "--" (2021 ZEC01, the misplaced-ballot
centre) is kept, all zeros, and counted in facts. A constituency with a single candidate (unopposed) would be left out and named in
facts["unopposed_races_left_out"]. Municipality: 2016 GC and DS: the District (18 District Council districts, the file's own column; the constituency for the
central misplaced-ballot row); 2021 and DC: the constituency (nothing lies between a station and its constituency in the file). Type of poll: the code:
letter+4 digits -> "counting station"; "*" + letter+4 digits (the publisher's own star, undefined in the file; 2021, 17 rows) -> "starred counting station"; LW001, LMC01, HYW01 (Lo Wu, Lok Ma Chau Spur Line, Heung Yuen Wai control points) with or without a star -> "border control point";
ZEC01, LC001..LC005 (names say "for counting misplaced ballot papers") -> "misplaced ballot papers"; anything else is listed in facts. Files are UTF-8, or Big5-HKSCS
(2019), trailing tabs stripped.
Totals: 2021 and 2016 GC/DS: the publisher's own per-candidate (per-list) vote totals file, set against the sums of the station rows (facts); the DC files
have no totals file (data.gov.hk lists only the station files; the results page fills its numbers in by script), so facts says so and gives internal counts."""
import csv
import io
import re
from pathlib import Path

import numpy as np

V = {"hk-nat-2021-12-19": "Hong Kong, Legislative Council geographical constituencies (10), 19 Dec 2021, by counting station",
     "hk-nat-2016-09-04": "Hong Kong, Legislative Council geographical constituencies (5, list PR), 4 Sep 2016, by counting station",
     "hk-nat-2016-09-04-ds": "Hong Kong, Legislative Council District Council (Second) functional constituency, 4 Sep 2016, by counting station",
     "hk-nat-2019-11-24": "Hong Kong, District Council ordinary election (contested directly elected constituencies), 24 Nov 2019, by counting station",
     "hk-nat-2015-11-22": "Hong Kong, District Council ordinary election (contested directly elected constituencies), 22 Nov 2015, by counting station"}
STN = re.compile(r"^[A-Z]\d{4}$")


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


def _ptype(code):
    if STN.match(code):
        return "counting station"
    if code.lstrip("*") in ("LW001", "LMC01", "HYW01"):
        return "border control point"
    if code.startswith("*") and STN.match(code[1:]):
        return "starred counting station"
    if code == "ZEC01" or re.fullmatch(r"LC00\d", code):
        return "misplaced ballot papers"
    return "other:" + code


def _rows(path):
    return list(csv.reader(io.StringIO(_text(path))))


def read(root, arg="hk-nat-2021-12-19"):
    arg = arg or "hk-nat-2021-12-19"
    assert arg in V, arg
    folder = Path(root) / arg
    src = folder
    if arg == "hk-nat-2016-09-04-ds":
        src = folder  # hard-linked files in this folder
    K = {"hk-nat-2021-12-19": 12, "hk-nat-2016-09-04": 24, "hk-nat-2016-09-04-ds": 9, "hk-nat-2019-11-24": 6, "hk-nat-2015-11-22": 6}[arg]
    ids, muni, grp, style, rows_v = [], [], [], [], []
    dash_zero = alldash = 0
    unopposed, other_types, nfile_rows, files, totals_bad = [], set(), 0, [], []
    sumcheck = {"rows": 0, "total_column_equals_sum": 0}
    if arg == "hk-nat-2021-12-19":
        files = [(f"LC{i}", folder / f"2021_cs_result_LC{i}.csv") for i in range(1, 11)]
    elif arg == "hk-nat-2016-09-04":
        files = [(f"LC{i}", folder / f"2016_cs_result_LC{i}.csv") for i in range(1, 6)]
    elif arg == "hk-nat-2016-09-04-ds":
        files = [("DS", folder / "2016_cs_result_DS.csv")]
    else:
        files = sorted(((f.stem.replace("counting_results_", ""), f) for f in folder.glob("counting_results_*.csv")), key=lambda x: x[0])
    for cname, f in files:
        rr = _rows(f)
        head, body = rr[0], [r for r in rr[1:] if any(c.strip() for c in r)]
        nfile_rows += len(body)
        if arg == "hk-nat-2021-12-19":
            ncand = len(head) - 3; off = 3
            blocks = [(cname, body)]
            code = lambda r: r[0].strip(); mun = lambda r, c: c
        elif arg == "hk-nat-2016-09-04":
            ncand = len(head) - 6; off = 5   # last column is Total
            blocks = [(cname, body)]
            code = lambda r: r[0].strip(); mun = lambda r, c: (r[4].strip().title() if r[4].strip() else c)
        elif arg == "hk-nat-2016-09-04-ds":
            ncand = len(head) - 8; off = 7
            blocks = [(cname, body)]
            code = lambda r: r[0].strip(); mun = lambda r, c: (r[4].strip().title() if r[4].strip() else "misplaced ballot papers centre")
        else:
            assert all(len(r) == 12 for r in body), f.name
            ncand = 6; off = 6
            cons = {}
            for r in body:
                cons.setdefault(r[0].strip(), []).append(r)
            blocks = sorted(cons.items())
            code = lambda r: r[3].strip(); mun = lambda r, c: c
        for bname, brows in blocks:
            cells = [r[off:off + ncand] for r in brows]
            vals = [[_val(c) for c in row] for row in cells]
            if arg.startswith("hk-nat-2016"):
                for r, v in zip(brows, vals):
                    sumcheck["rows"] += 1
                    if sum(x or 0 for x in v) == int(r[off + ncand].replace(",", "")):
                        sumcheck["total_column_equals_sum"] += 1
            on = [any(v[j] is not None for v in vals) for j in range(ncand)]
            if sum(on) <= 1:
                unopposed.append(bname); continue
            for r, v in zip(brows, vals):
                row = [np.nan] * K
                if all(x is None for x in v):
                    alldash += 1
                for j in range(ncand):
                    if on[j]:
                        if v[j] is None:
                            dash_zero += 1
                        row[j] = 0.0 if v[j] is None else float(v[j])
                rows_v.append(row)
                c = code(r)
                ids.append(f"{bname}|{c}")
                muni.append(mun(r, bname))
                pt = _ptype(c)
                if pt.startswith("other:"):
                    other_types.add(c); pt = "other"
                grp.append(pt)
                style.append("all" if arg == "hk-nat-2016-09-04-ds" else bname)
    assert len(set(ids)) == len(ids), "poll ids repeat"
    Vm = np.array(rows_v, float)
    pre = "list no. " if arg.startswith("hk-nat-2016-09-04") else "candidate no. "
    if arg == "hk-nat-2016-09-04-ds":
        opts = [f"list no. {801 + j}" for j in range(K)]
    else:
        opts = [f"{pre}{j + 1}" for j in range(K)]
    keep = np.isfinite(Vm).any(axis=0)
    Vm = Vm[:, keep]; opts = [o for o, k_ in zip(opts, keep) if k_]
    if arg == "hk-nat-2016-09-04-ds":
        grp = ["counting station" if g == "counting station" else "other types" for g in grp]
        n_other = sum(g == "other types" for g in grp)
        if n_other and n_other < 150:
            pass
    facts = {"files": [f.name for _, f in files], "rows_in_files": nfile_rows, "polls": len(ids), "rows_dropped": "none (no total, void or merged rows in these files)",
             "unopposed_races_left_out": unopposed,
             "dash_cells_read_as_0_in_a_column_with_votes_elsewhere": dash_zero,
             "polls_with_every_cell_dash_kept_as_zeros": alldash,
             "polls_by_type": {t: grp.count(t) for t in sorted(set(grp))},
             "codes_of_type_other": sorted(other_types),
             "sums_by_ballot_number": {o: int(np.nansum(Vm[:, j])) for j, o in enumerate(opts)}}
    if sumcheck["rows"]:
        facts["total_column_vs_sum_of_options_per_poll"] = sumcheck
    sty = np.array(style)
    if arg == "hk-nat-2021-12-19":
        summ = _rows(folder / "2021LCGE_counting_results.csv")[1:]
        tot = {(r[0].strip(), int(r[3])): int(r[8].replace(",", "")) for r in summ if re.fullmatch(r"LC(\d+)", r[0].strip()) and int(r[0].strip()[2:]) <= 10}
        facts["vs_publisher_totals"] = _cmp(tot, Vm, sty, "2021LCGE_counting_results.csv, 'Votes Obtained' by constituency and candidate number")
    elif arg == "hk-nat-2016-09-04":
        tot = {}
        for i in range(1, 6):
            for r in _rows(folder / f"2016_gc_count_result_LC{i}.csv")[1:]:
                if r[0].strip() == f"LC{i}":
                    tot[(f"LC{i}", int(r[3]))] = int(r[9].replace(",", ""))   # the list's votes, repeated on each candidate row
        facts["vs_publisher_totals"] = _cmp(tot, Vm, sty, "2016_gc_count_result_LC1..5.csv, 'Votes Obtained' by constituency and list number (repeated on each candidate of a list; read once per list)")
    elif arg == "hk-nat-2016-09-04-ds":
        tot = {}
        for r in _rows(folder / "2016_ds_count_result.csv")[1:]:
            if r[0].strip() == "DS":
                tot[("all", int(r[3]) - 801 + 1)] = int(r[9].replace(",", ""))
        facts["vs_publisher_totals"] = _cmp(tot, Vm, sty, "2016_ds_count_result.csv, 'Votes Obtained' by list number (repeated on each candidate of a list; read once)")
    else:
        facts["vs_publisher_totals"] = ("none available: data.gov.hk lists only the station files (no total row in them); the results page fills its numbers in by script. "
                                        "The sums are therefore not set against a publisher total.")
    facts["valid_votes"] = int(np.nansum(Vm))
    kind = "lists" if arg == "hk-nat-2016-09-04-ds" else "races"
    out = {"name": arg, "tested_on": V[arg], "kind": kind, "ids": ids, "muni": muni, "grp": grp, "style": style,
           "contests": {"contest": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
    return out


def _cmp(tot, Vm, sty, what):
    eq, bad = 0, []
    for (c, no), v in tot.items():
        s = int(np.nansum(Vm[sty == c, no - 1]))
        if s == v:
            eq += 1
        else:
            bad.append((c, no, s, v))
    return {"publisher_totals_compared": len(tot), "equal_to_station_sums": eq, "different": bad, "source": what}
