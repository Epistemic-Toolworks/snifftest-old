"""Moldova, parliamentary elections 28 Sep 2025 and 11 Jul 2021 (snap), Central Electoral Commission (a.cec.md) results spreadsheets.
arg: "md-nat-2025-09-28" (file Rezultatele_alegerilor_parlamentare_2025.xlsx, sheet Foaie1, 37 columns) or "md-nat-2021-07-11"
(file Totalizator_parlamentare_2021.xlsx, sheet Лист3, 36 columns). One national list ballot (a single nationwide constituency; the
file groups the stations in 38 numbered "circumscriptions" for administration only, 1 Chisinau, 2 Balti, 4-35 raions, 36 Gagauzia, 37 left-bank
localities, 38 abroad; 3 absent).
2025 layout: row 0 the column descriptions (party names in cols L..AH), row 1 the column codes (A..J, G1..G23), row 2 the national total
(col A = number of stations, 2,274), then per circumscription a heading row ("NN - Circumscripția ..."), a "Nr. | Denumire secție | A ..
g23" label row, its stations (Nr. = "circ/station", name of the station), and a "Total secții de votare: n" subtotal row.
2021 layout: rows 0-3 titles and column headers, row 4 the national total (col B = "TOTAL"), then per circumscription a heading
row (col A circ number, col B "NN - Circumscripția ...", no station number) followed by its stations (col A circ, col B locality, col C
station number, col D location).
Poll = circumscription | station number (2025: the file's "circ/station" key; 2021: circ number | Nr. secției): 2,274 polls in 2025, 2,150 in
2021, ids unique. Rows dropped (publisher's own totals and labels, compared in facts): 2025: the column-code row, the national total
row, 37 circumscription heading rows, 37 "Nr." label rows and 37 subtotal rows (113 rows, all rows but the header and the polls); 2021: the
national total row and 37 circumscription heading rows (which carry the circumscription's totals). The files hold no other rows.
Options = the 23 lists / blocs / independents as the header names them (whitespace collapsed to single spaces; the 2025 file's
parenthesised formulas and the 2021 "g" prefixes are not part of names); invalid ballots (f), lists-of-electors counts and ballot-paper
counts are not options. Check: at every poll the options sum to h (total valid votes). Municipality: 2025, the circumscription heading
(the file has no area between the station and the circumscription); 2021, column B "Localitatea". Ballot style = "all"; type of poll =
"all" (no type column; abroad and left-bank stations are circumscriptions 38 and 37, kept as ordinary rows). Kind: lists.
Totals: 2021, the polls add up to the national total row in every column and to every circumscription's total row. 2025, the polls add
up to every circumscription's total row and to the national total row in every column but three: the publisher's footnote says one valid
vote for "MOLDOVA MARE" at station 38/188 (Tokyo) was declared invalid at the central stage after a court decision (CEC decision 4128/2025);
the station row (and its circumscription's total) still carries it, the national row does not, so the polls sum to valid votes
1,578,723 against the national row's 1,578,722, invalid ballots one fewer, and "MOLDOVA MARE" one more (facts gives the three
differences; nothing is adjusted)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"md-nat-2025-09-28": "Rezultatele_alegerilor_parlamentare_2025.xlsx", "md-nat-2021-07-11": "Totalizator_parlamentare_2021.xlsx"}


def _clean(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def read(root, arg=None):
    arg = arg or "md-nat-2025-09-28"
    t = pd.read_excel(Path(root) / arg / FILES[arg], header=None, dtype=object)
    circ, ids, muni, rows, circ_tot, circ_of = None, [], [], [], {}, []
    if arg == "md-nat-2025-09-28":
        names = [_clean(x) for x in t.iloc[0, 11:34]]
        national = [float(x) for x in t.iloc[2, 2:34]]
        first, vcols = 3, slice(2, 34)
        for i in range(first, len(t)):
            r = t.iloc[i]; a = str(r[0])
            if re.match(r"^\d+ - Circ", a):
                circ = int(a.split(" - ")[0]); circ_name = _clean(a); continue
            if re.match(r"^\d+/\d+$", a):
                ids.append(a); muni.append(circ_name); rows.append([float(x) for x in r[2:34]]); circ_of.append(circ)
            elif a.startswith("Total secții"):
                circ_tot.setdefault(circ, [float(x) for x in r[2:34]])
        cols_of_sum = (6, list(range(9, 32)))      # inside the 32 value columns A,B,C,D,E,F,H,I,J,G1..G23: H is position 6, the 23 options 9..31
        n_dropped = len(t) - 1 - len(ids)
        electors_col = 0
    else:
        names = [_clean(x) for x in t.iloc[3, 10:33]]
        national = [float(x) for x in t.iloc[4, 4:36]]
        for i in range(5, len(t)):
            r = t.iloc[i]
            if pd.isna(r[2]):
                circ = int(r[0]); circ_tot[circ] = [float(x) for x in r[4:36]]; continue
            ids.append(f"{int(r[0])}|{int(r[2])}"); muni.append(_clean(r[1])); rows.append([float(x) for x in r[4:36]]); circ_of.append(int(r[0]))
        cols_of_sum = (29, list(range(6, 29)))     # h is column 33 of the sheet = position 29 in cols 4..35; options cols 10..32 = positions 6..28
        n_dropped = len(t) - 4 - len(ids)
        electors_col = 0
    assert len(set(ids)) == len(ids)
    M = np.array(rows)
    vpos, opos = cols_of_sum
    V = M[:, opos]
    assert (V.sum(axis=1) == M[:, vpos]).all(), "options do not sum to valid votes"
    nat = np.array(national)
    diff = M.sum(axis=0) - nat
    circ_arr = np.array(circ_of)
    circ_bad = [c for c in circ_tot if not np.allclose(M[circ_arr == c].sum(axis=0), np.array(circ_tot[c]))]
    facts = {"polls": len(ids), "rows_in_sheet": int(len(t)), "dropped_rows": int(n_dropped),
             "dropped_rows_are": "column headers/codes, the national total row, circumscription headings and subtotal rows (the publisher's own totals)",
             "valid_votes": int(M[:, vpos].sum()), "official_national_row_valid": int(nat[vpos]),
             "electors_main_lists_A": int(M[:, 0].sum()),
             "official_national_row_A": int(nat[0]),
             "option_sums": dict(zip(names, map(int, V.sum(0)))), "official_national_row_options": dict(zip(names, map(int, nat[opos]))),
             "station_sums_minus_national_row_by_column": {int(i): int(d) for i, d in enumerate(diff) if d},
             "sums_equal_national_row": bool(not np.any(diff)),
             "circumscriptions_whose_total_row_differs_from_sum_of_polls": circ_bad}
    n = len(ids)
    tn = {"registered": (M[:, 0] + M[:, 1]).astype(float), "voters": M[:, 2].astype(float)}   # registered = A main + B supplementary lists; voters = C voters who received ballots (D is d=f+h, the valid + invalid sum)
    return {"turnout": tn, "name": arg, "tested_on": f"Moldova, parliamentary, {'28 Sep 2025' if '2025' in arg else '11 Jul 2021'}, by polling station", "kind": "lists",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": names, "V": V, "ref": None}}, "facts": facts}
