"""Montenegro, parliamentary elections of 10 Sep 2006, 29 Mar 2009 and 14 Oct 2012, State Election Commission (DIK, cik.me), the commission's
workbook of final results by polling station (birackim mjestima). Three layouts, one reader; arg picks the vote (the data folder's name):
  "me-nat-2006-09-10"  KONACNI-REZULTATI-2006.xlsx, sheet POBJEDA (openpyxl). The text is in the file's own broken Latin-2 encoding ("^" for C-caron,
                       "@" for Z-caron, "[" for S-caron, "]" for C-acute, "`" for dj ...) and is kept as the file gives it. A block per municipality: the
                       municipality's header line CARRIES THE BLOCK TOTAL, then one line per station; a last block "ZATVORI" (prisons) has its total in the header line too.
                       Columns: Upisano, Primljeno, Neupotrijebljeno, Upotrijebljeno, Nevazeci, Vazeci, Glasalo na birackom mjestu, Glasalo putem pisma, then 13 lists.
  "me-nat-2009-03-29"  ukupni-rezultati-izbora-2009.xls (read with _xls.py), sheet "29.03.2009". A legend of the 16 lists (number, name) at the top (sheet "Sheet1" repeats it);
                       a block per municipality: a header line (municipality, column titles, list numbers 1-16), station lines, a line UKUPNO. The file ends with one line "ZIKS" (the
                       prisons' votes, with no station list).
  "me-nat-2012-10-14"  konacni_za_objavu_medijima.xls (_xls.py), sheet "Rezultati izbora 2012" (the legal text, then a block per municipality: header line "Broj, <municipality>, <column
                       titles>", station lines, "UKUPNO"; last block "ZIKS" = prisons, 3 stations); sheet "Sheet1" is the publisher's summary by municipality plus a national row "Crna Gora".
A poll: a station line: municipality | station label | station name (ids are unique: asserted). For 2009 the single "ZIKS" line is one poll (the prisons, no breakdown) of its own, id "ZIKS".
Rows dropped: the block total lines (2012/2009 "UKUPNO", 2006 the header lines that carry the totals), the municipality header lines, the 2012 summary sheet and the legal text; all counted in facts.
Options = the list columns in file order; invalid ballots are not options. Style "all" (one national list ballot). Municipality = the block's municipality. Type of poll: station lines are
"ordinary"; the prison stations (2012 block ZIKS, 2006 block ZATVORI, 2009 line ZIKS) are "separate", and a type with under 150 polls is written "other types" (README rule 5). Kind: lists. ref None.
At a station the lists should add to the valid ballots (Vazeci); stations where they do not are listed in facts, kept as published.
Totals: the publisher's block total lines (all three) and, for 2012, the summary sheet "Sheet1" (every municipality and the national row). facts says by how much my sums differ."""
import re
from pathlib import Path
import importlib.util

import numpy as np

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

CFG = {
    "me-nat-2006-09-10": dict(file="KONACNI-REZULTATI-2006.xlsx", when="10 Sep 2006", valid=7, c0=10),
    "me-nat-2009-03-29": dict(file="ukupni-rezultati-izbora-2009.xls", when="29 Mar 2009", valid=8, c0=13),
    "me-nat-2012-10-14": dict(file="konacni_za_objavu_medijima.xls", when="14 Oct 2012", valid=11, c0=12),
}


def _f(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace("\xa0", "").strip()
    return float(s) if re.fullmatch(r"-?\d+(\.\d+)?", s) else None


def _rows(root, arg):
    p = Path(root) / arg / CFG[arg]["file"]
    if p.suffix == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        rows = [list(r) for r in wb["POBJEDA"].iter_rows(values_only=True)]; wb.close()
        return rows, None
    sh = _xls.sheets(p.read_bytes())
    return (sh["29.03.2009"] if "2009" in arg else sh["Rezultati izbora 2012"]), sh


def read(root, arg=None):
    arg = arg or "me-nat-2012-10-14"
    c = CFG[arg]; vc, c0 = c["valid"], c["c0"]
    rows, sheets = _rows(root, arg)
    yr = arg[7:11]
    opts = None
    muni = None
    ids, mun, typ, V, valid, upis = [], [], [], [], [], []
    reg, vot = [], []
    vcell = 12 if yr == "2009" else 5      # Upisano is col 2 in all three; voters = 2006 Upotrijebljeno (used ballots), 2009/2012 Ukupno glasalo
    btot, dropped = {}, {"total_lines": 0, "header_lines": 0}
    legend = {}
    prison = False
    cur = None
    for r in rows:
        r = list(r) + [None] * (c0 + 20 - len(r))
        a = None if r[0] is None else str(r[0]).strip()
        b = None if r[1] is None else str(r[1]).strip()
        if yr == "2012":
            if a == "Broj":
                muni = b; dropped["header_lines"] += 1; prison = muni.upper() == "ZIKS"
                if opts is None:
                    opts = [str(x).strip() for x in r[c0:] if x is not None and str(x).strip()]
                    nl = len(opts)
                continue
            if muni is None:
                continue
            if a and a.upper().startswith("UKUPNO"):
                btot[muni] = [_f(x) for x in r[2:c0 + nl]]; dropped["total_lines"] += 1; muni = None; continue
            if a and re.fullmatch(r"\d+(-[A-Z])?", a) and b and _f(r[2]) is not None:
                lab = a
            else:
                continue
        elif yr == "2009":
            if a and re.fullmatch(r"\d+(\.0)?", a) and r[2] is None and b and muni is None and not legend.get("done"):
                legend[int(float(a))] = b; continue
            if a and b is None and r[2] is not None and str(r[2]).strip().upper() == "UPISANO":
                muni = a; dropped["header_lines"] += 1; legend["done"] = True; prison = False
                if opts is None:
                    nl = len([x for x in r[c0:] if x is not None])
                    opts = [legend[int(float(x))] for x in r[c0:c0 + nl]]
                continue
            if a == "ZIKS" and b is None and _f(r[2]) is not None:
                lab, b, muni, prison = "ZIKS", "ZIKS", "ZIKS", True
            elif muni is None:
                continue
            elif a and a.upper().startswith("UKUPNO") and b is None:
                btot[muni] = [_f(x) for x in r[2:c0 + nl]]; dropped["total_lines"] += 1; muni = None; continue
            elif a and re.fullmatch(r"\d+(-[A-Z])?", a) and b and _f(r[2]) is not None:
                lab = a
            else:
                continue
        else:  # 2006
            if a and b is None and a.startswith("BIRA"):
                nl = len([x for x in r[c0:] if x is not None])
                opts = [str(x).strip() for x in r[c0:c0 + nl]]; continue
            if a and b is None and r[3] is not None and not re.fullmatch(r"\d+", a):
                muni = a; dropped["header_lines"] += 1; dropped["total_lines"] += 1; prison = muni.upper() == "ZATVORI"
                btot[muni] = [_f(x) for x in r[2:c0 + nl]]; continue
            if a and b and muni is not None and re.fullmatch(r"\d+(-[A-Z])?", a):
                lab = a
            else:
                continue
        name = b
        vals = [_f(x) for x in r[c0:c0 + nl]]
        pid = f"{muni}|{lab}|{name}"
        ids.append(pid); mun.append(muni); typ.append("separate" if prison else "ordinary")
        reg.append(np.nan if _f(r[2]) is None else _f(r[2])); vot.append(np.nan if _f(r[vcell]) is None else _f(r[vcell]))
        V.append([np.nan if x is None else x for x in vals]); valid.append(_f(r[vc]) if _f(r[vc]) is not None else np.nan)
    V = np.array(V, float)
    assert len(set(ids)) == len(ids), [i for i in ids if ids.count(i) > 1][:5]
    types = np.array(typ, dtype=object)
    for t in set(typ):
        if (types == t).sum() < 150:
            types[types == t] = "other types"
    nblank = int(np.isnan(V).sum())
    v = np.array(valid)
    sums = np.nansum(V, axis=1)
    bad = [(ids[i], float(sums[i]), float(v[i])) for i in range(len(ids)) if sums[i] != v[i]]
    # totals: block lines against my sums
    mu = np.array(mun)
    blk_diff = []
    for m, tot in btot.items():
        sel = mu == m
        if not sel.any():
            continue
        mine_valid = float(np.nansum(v[sel])); mine_l = np.nansum(V[sel], axis=0)
        pub_valid = tot[vc - 2]; pub_l = np.array([np.nan if x is None else x for x in tot[c0 - 2:c0 - 2 + nl]])
        d_l = (mine_l - pub_l)
        if mine_valid != pub_valid or np.nansum(np.abs(d_l)) > 0:
            blk_diff.append({"block": m, "valid_mine": mine_valid, "valid_publisher": pub_valid, "list_cells_different": int((d_l != 0).sum()),
                             "largest_list_difference": float(np.nanmax(np.abs(d_l)))})
    facts = {"rows_read": len(ids) + dropped["total_lines"] + (0 if yr == "2006" else dropped["header_lines"]), "polls": len(ids), "dropped": dropped,
             "polls_by_type": {k: int((types == k).sum()) for k in set(types)}, "lists": nl,
             "blank_cells_in_counts": nblank, "stations_where_lists_differ_from_valid": len(bad), "first_such(id, lists sum, Vazeci)": bad[:6],
             "blocks_with_total_line": len(btot), "blocks_different_from_total_line": len(blk_diff), "block_differences": blk_diff[:8],
             "valid_ballots_total_mine": int(np.nansum(v)), "list_votes_total_mine": int(np.nansum(V)),
             "unopposed_races_left_out": []}
    if sheets is not None and yr == "2012":
        s1 = sheets["Sheet1"]
        hdr = next(r for r in s1 if r and r[0] and str(r[0]).strip().upper().startswith("OP"))
        summ, nat = {}, None
        for r in s1:
            if r and r[0] and isinstance(r[0], str) and _f(r[1]) is not None:
                nm = r[0].strip()
                (summ.__setitem__(nm, r) if nm != "Crna Gora" else None)
                if nm == "Crna Gora":
                    nat = r
        sd = []
        for nm, r in summ.items():
            key = {k for k in btot if k.strip().upper() == nm.upper() or k.strip().upper().replace("S", "S") == nm.upper()}
            mm = [k for k in set(mun) if str(k).strip().upper().replace(" ", "") == nm.upper().replace(" ", "")]
            if not mm:
                sd.append((nm, "no block of that name")); continue
            sel = mu == mm[0]
            pv = _f(r[10]); mv = float(np.nansum(v[sel]))
            pl = np.array([_f(x) if _f(x) is not None else np.nan for x in r[11:11 + nl]])
            dl = np.nansum(V[sel], axis=0) - pl
            if pv != mv or np.nansum(np.abs(dl)) > 0:
                sd.append((nm, mv, pv, float(np.nansum(np.abs(dl)))))
        nat_l = np.array([_f(x) for x in nat[11:11 + nl]])
        facts["summary_sheet_municipalities"] = len(summ)
        facts["summary_sheet_differences(municipality, valid mine, valid publisher, sum of |list differences|)"] = sd
        facts["national_row"] = {"valid_publisher": _f(nat[10]), "valid_mine": float(np.nansum(v)),
                                 "list_differences": [float(x) for x in (np.nansum(V, axis=0) - nat_l)]}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)},
            "name": arg, "tested_on": f"Montenegro, parliamentary election, {c['when']}, by polling station",
            "kind": "lists", "ids": ids, "muni": mun, "grp": list(types), "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
