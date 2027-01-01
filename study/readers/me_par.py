"""Montenegro, parliamentary elections of 30 Aug 2020 and 16 Oct 2016, State Election Commission (DIK, cik.me), the commission's
workbook of final results by polling station (birackim mjestima).
arg: "me-nat-2020-08-30" (RezParlamentarni_2020_konacni-1.xlsx, sheet "Po birackim mjestima", national summary sheet "Crna Gora") or
"me-nat-2016-10-16" (ukupni-za-objavu.xlsx, sheet "Po_Birackim_mjestima", national summary sheet "CG_zbirno"). Both are read with openpyxl
(values; the sheets hold numbers as numbers or digit strings).
Layout: the sheet opens with a few lines of legal text, then one BLOCK per municipality (opstina) in alphabetical order: a header line
with the municipality name (2020: with the column titles in the same line; 2016: the name alone, one column-title line near the top), one
line per polling station, and a total line ("Sum:" in 2020, "<municipality> ukupno" in 2016). 2020 ends with a block "Izdvojena BM"
(separate polling stations: three prisons) that 2016 lacks; 2016 has its own prison block inside the municipality list ("ZIKS"). Columns:
2020: Primljeno, Neupotrijebljeno, Upotrijebljeno, Kontrolnih kupona, Odrezaka potvrda, Vazeci, Nevazeci, Upisano, Glasali na biracakom
mjestu, Glasali van biracakog mjesta, Ukupno glasalo, then 11 lists. 2016: Upisano, Glasali na biracakom mjestu, Glasali pismom, Ukupno
glasalo, Primljeno, Neupotrijebljeno, Upotrijebljeno, Nevazecih, Vazecih, then 17 lists named "Lista1".."Lista17" (the sheet gives no
list names, only numbers; the names are kept as the file gives them).
Poll = municipality | station label (2020 "( n ) NAME", 2016 "n NAME"); ids are unique (asserted). Rows dropped: the block total lines
(2020 "Sum:" x 25, 2016 "... ukupno") and the municipality name lines, counted in facts; a blank line is not a row. Options = the list
columns in file order; invalid ballots are not options. Check: in every poll the lists add to Vazeci (asserted). Municipality = the
block's municipality. Ballot style "all" (one national list ballot). Type of poll: the block of separate stations "Izdvojena BM" /
prison block "ZIKS" is "separate"; all others "ordinary"; a type with under 150 polls is "other types" (README rule 5). Kind: lists. ref None.
Publisher's totals: the workbook's own block total lines and its national summary sheet (every municipality plus "Crna Gora" total). facts
compares, per municipality, the polls' sums of every list with the block total line and with the summary sheet, and the national
list sums with the summary sheet's national row."""
import re
from pathlib import Path

import numpy as np
import openpyxl

CFG = {
    "me-nat-2020-08-30": dict(file="RezParlamentarni_2020_konacni-1.xlsx", sheet="Po birackim mjestima", summ="Crna Gora",
                              valid=6, c0=12, nl=11, when="30 Aug 2020"),
    "me-nat-2016-10-16": dict(file="ukupni-za-objavu.xlsx", sheet="Po_Birackim_mjestima", summ="CG_zbirno",
                              valid=9, c0=10, nl=17, when="16 Oct 2016"),
}


def _num(x):
    if x is None:
        return None
    try:
        return float(str(x).replace("\xa0", "").strip())
    except ValueError:
        return None


def read(root, arg=None):
    arg = arg or "me-nat-2020-08-30"
    c = CFG[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / c["file"], read_only=True, data_only=True)
    rows = [list(r) for r in wb[c["sheet"]].iter_rows(values_only=True)]
    srows = [list(r) for r in wb[c["summ"]].iter_rows(values_only=True)]
    wb.close()
    c0, nl, vc = c["c0"], c["nl"], c["valid"]
    is2020 = arg.endswith("2020-08-30")
    opts = None
    muni = None
    ids, mun, typ, V = [], [], [], []
    reg, vot = [], []
    rc, vc2 = (8, 11) if is2020 else (1, 4)      # Upisano (registered), Ukupno glasalo (voters), as sheet columns
    totals = {}      # municipality -> block total line values
    seen_hdr = 0
    dropped_total = dropped_name = 0
    for r in rows:
        lab = r[0]
        if lab is None:
            continue
        lab = str(lab).strip()
        if is2020 and r[1] == "Primljeno":                       # header line with the municipality name
            names = [str(x).strip() for x in r[c0:c0 + nl]]
            assert opts is None or opts == names
            opts = names
            muni = lab
            seen_hdr += 1
            continue
        if not is2020 and lab == "Biračko mjesto":              # the one title line
            opts = [str(x).strip() for x in r[c0:c0 + nl]]
            continue
        vals = [_num(x) for x in r[1:c0 + nl]]
        has_num = vals[0] is not None
        if not has_num:
            if not is2020 and opts is not None and len(lab) < 40 and not lab.upper().startswith(("DRŽAVNA", "PREDSJEDNIK")) and re.match(r"^[A-ZČĆŠŽĐ]", lab):
                muni = lab
                dropped_name += 1
                seen_hdr += 1
            continue
        if opts is None or muni is None:
            continue
        if lab.startswith("Sum:") or lab.endswith(" ukupno"):
            totals[muni] = np.array([_num(x) for x in r[c0:c0 + nl]], float)
            dropped_total += 1
            continue
        v = np.array([_num(x) for x in r[c0:c0 + nl]], float)
        assert not np.isnan(v).any(), (muni, lab)
        assert v.sum() == _num(r[vc]), (muni, lab, v.sum(), r[vc])
        ids.append(f"{muni}|{lab}")
        mun.append(muni)
        typ.append("separate" if (muni == "Izdvojena BM" or muni.upper().startswith("ZIKS")) else "ordinary")
        reg.append(_num(r[rc]) if _num(r[rc]) is not None else np.nan); vot.append(_num(r[vc2]) if _num(r[vc2]) is not None else np.nan)
        V.append(v)
    V = np.array(V)
    assert len(set(ids)) == len(ids), "ids repeat"
    cnt = {t: typ.count(t) for t in set(typ)}
    grp = [t if cnt[t] >= 150 else "other types" for t in typ]
    # checks against block total lines
    bad_block = []
    for m, tv in totals.items():
        s = V[[i for i, x in enumerate(mun) if x == m]].sum(axis=0)
        if not np.array_equal(s, tv):
            bad_block.append((m, (s - tv).tolist()))
    # national summary sheet
    nat = None
    sum_by = {}
    for r in srows:
        if r[0] is None:
            continue
        lab = str(r[0]).strip()
        lab = re.sub(r" ukupno$", "", lab)
        vv = [_num(x) for x in r]
        if is2020:
            lv = vv[c0 + 3:c0 + 3 + nl] if False else vv[15:15 + nl]
        else:
            lv = vv[c0:c0 + nl]
        if len(lv) == nl and all(x is not None for x in lv):
            sum_by[lab] = np.array(lv, float)
    natrow = sum_by.get("Crna Gora")
    nat_diff = None if natrow is None else (V.sum(axis=0) - natrow).tolist()
    muni_diff = {}
    for m, sv in sum_by.items():
        if m == "Crna Gora":
            continue
        idx = [i for i, x in enumerate(mun) if x.lower() == m.lower()]
        if idx:
            d = V[idx].sum(axis=0) - sv
            if d.any():
                muni_diff[m] = d.tolist()
        else:
            muni_diff[m] = "no polls under this name in the polling sheet"
    facts = {"rows_in_sheet": len(rows), "polls": len(ids), "lists": nl, "municipality_blocks": seen_hdr,
             "dropped_total_lines": dropped_total, "dropped_municipality_name_lines": dropped_name,
             "polls_by_type": cnt, "blank_cells_in_counts": 0,
             "list_sums_polls": dict(zip(opts, V.sum(axis=0).astype(int).tolist())),
             "valid_votes_polls": int(V.sum()),
             "blocks_whose_polls_differ_from_block_total_line": bad_block,
             "national_summary_row_found": natrow is not None,
             "polls_minus_national_summary_row_by_list": nat_diff,
             "national_summary_all_lists_equal": (not np.any(nat_diff)) if nat_diff is not None else None,
             "municipalities_where_polls_differ_from_summary_sheet": muni_diff}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)},
            "name": arg, "tested_on": f"Montenegro, parliamentary, {c['when']}, by polling station", "kind": "lists",
            "ids": ids, "muni": mun, "grp": grp, "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
