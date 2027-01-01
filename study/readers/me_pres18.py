"""Montenegro, presidential election of 15 Apr 2018 (one round), State Election Commission (DIK, cik.me): the PROVISIONAL results by municipality and polling
station, workbook "20180417 privremeni_rezultati.xls" (the first count published 17 Apr 2018; the final results are published as a PDF only, not read).
arg: "me-nat-2018-04-15" (the folder name). Read with _xls.py (no xlrd needed). Sheets: "Crna_Gora" (national summary: one line per municipality, ZIKS, and "Crna Gora", then a line of
percentages) and one sheet per municipality (24 of them) plus "ZIKS" (the three prisons). A municipality sheet: a header line (municipality name, column titles, the seven candidates "1. Marko Milacic" ...),
one line per station ("n. NAME", also "6-A. ..."), a total line ("Ukupno X" or "X ukupno"). Columns: letter requests, ballots received, unused, used, control coupons, stubs, Vazeci (valid), Nevazeci, Upisano
(registered), ..., Ukupno glasalo, then the 7 candidates.
Kind: lists (one national round with more than two candidates). ref None. Style "all". A poll: a station line: municipality | label and name (unique: asserted).
Rows dropped: each sheet's total line and header line, and the summary sheet, counted in facts. Options = the 7 candidates in file order; invalid ballots are not options. Municipality = the sheet.
Type of poll: the stations are "ordinary", the prison lines of sheet ZIKS "separate"; a type with under 150 polls is written "other types" (README rule 5).
At a station the candidates should add to Vazeci (valid); stations where they do not are listed in facts and kept as published.
Totals: each sheet's own total line and the national summary sheet. facts gives the differences between my sums and both (valid ballots and every candidate).
NOTE: provisional count, not the final one."""
import re
from pathlib import Path
import importlib.util

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

FILE = {"me-nat-2018-04-15": "20180417_privremeni_rezultati.xls"}
VALID, C0, NC = 9, 16, 7


def _f(x):
    return float(x) if isinstance(x, (int, float)) else None


def read(root, arg="me-nat-2018-04-15"):
    sh = _xls.sheets((Path(root) / arg / FILE[arg]).read_bytes())
    summ = sh["Crna_Gora"]
    ids, mun, typ, V, valid = [], [], [], [], []
    reg, vot = [], []
    tots = {}
    opts = [str(x).strip() for x in summ[0][C0:C0 + NC]]
    dropped = {"header_lines": 0, "total_lines": 0}
    for sn, rows in sh.items():
        if sn == "Crna_Gora":
            continue
        muni = str(rows[0][0]).strip(); dropped["header_lines"] += 1
        assert [str(x).strip() for x in rows[0][C0:C0 + NC]] == opts, sn
        for r in rows[1:]:
            if r[0] is None:
                continue
            nm = str(r[0]).strip()
            if re.search(r"ukupno", nm, re.I):
                tots[muni] = [_f(x) for x in r]; dropped["total_lines"] += 1; continue
            vals = [_f(x) for x in r[C0:C0 + NC]]
            ids.append(f"{muni}|{nm}"); mun.append(muni); typ.append("separate" if muni == "ZIKS" else "ordinary")
            reg.append(np.nan if _f(r[11]) is None else _f(r[11])); vot.append(np.nan if _f(r[15]) is None else _f(r[15]))   # Upisano, Ukupno glasalo
            V.append([np.nan if x is None else x for x in vals]); valid.append(_f(r[VALID]) if _f(r[VALID]) is not None else np.nan)
    V = np.array(V, float); v = np.array(valid); mu = np.array(mun)
    assert len(set(ids)) == len(ids)
    types = np.array(typ, dtype=object)
    for t in set(typ):
        if (types == t).sum() < 150:
            types[types == t] = "other types"
    sums = np.nansum(V, axis=1)
    bad = [(ids[i], float(sums[i]), float(v[i])) for i in range(len(ids)) if sums[i] != v[i]]
    blk = []
    for m, t in tots.items():
        sel = mu == m
        dv = float(np.nansum(v[sel]) - t[VALID]); dl = np.nansum(V[sel], axis=0) - np.array(t[C0:C0 + NC], float)
        if dv != 0 or (dl != 0).any():
            blk.append({"sheet": m, "valid_difference": dv, "candidate_differences": [float(x) for x in dl]})
    srows = {str(r[0]).strip(): r for r in summ[1:] if r[0] is not None and _f(r[VALID]) is not None}
    sd = []
    for nm, r in srows.items():
        if nm == "Crna Gora":
            continue
        key = [m for m in set(mun) if m.replace("_", " ").lower() == nm.replace("_", " ").lower()]
        if not key:
            sd.append((nm, "no sheet of that name")); continue
        sel = mu == key[0]
        dv = float(np.nansum(v[sel]) - r[VALID]); dl = np.nansum(V[sel], axis=0) - np.array(r[C0:C0 + NC], float)
        if dv != 0 or (dl != 0).any():
            sd.append((nm, dv, [float(x) for x in dl]))
    nat = srows["Crna Gora"]
    facts = {"polls": len(ids), "dropped": dropped, "polls_by_type": {k: int((types == k).sum()) for k in set(types)},
             "blank_cells_in_counts": int(np.isnan(V).sum()), "stations_where_candidates_differ_from_valid": len(bad), "first_such(id, sum, valid)": bad[:6],
             "sheets_with_total_line": len(tots), "sheet_total_line_differences": blk,
             "summary_sheet_lines_compared": len(srows) - 1, "summary_sheet_differences": sd,
             "national_valid_publisher": nat[VALID], "national_valid_mine": float(np.nansum(v)),
             "national_candidate_differences": [float(x) for x in np.nansum(V, axis=0) - np.array(nat[C0:C0 + NC], float)],
             "provisional_count_not_final": True, "unopposed_races_left_out": []}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)},
            "name": arg, "tested_on": "Montenegro, presidential election, 15 Apr 2018, provisional results by polling station",
            "kind": "lists", "ids": ids, "muni": mun, "grp": list(types), "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
