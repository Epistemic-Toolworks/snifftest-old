"""Croatia, election of the members of the European Parliament, 14 Apr 2013 and 25 May 2014, State Electoral Commission (izbori.hr)
open-data archive. arg: "hr-nat-2013-04-14" or "hr-nat-2014-05-25". File in each folder: Rezultati.zip with one CSV and one XLSX of the
same table (2013: EUP2013_rezultati_po_BM_Work.csv/.xlsx; 2014: rezultati_eupa_interno_rezultati_eupa.csv / rezultati_eupa_interno.xlsx).
Delimiter ';', cp1250, one header row, one row per polling station (biracko mjesto, BM); 6,696 rows (2013) and 6,337 (2014). Unlike
the 2019 and 2024 files there is no separate lists-only file: each list column is followed by that list's candidates (preference
votes), and the CSV does not mark which columns are lists. The XLSX does (a list column's header cell has a solid fill; candidate
columns have none), read with openpyxl read-only; the fill is looked for only in the columns after "Nevazeci listici".
Poll = every id column joined (2013: county | kind | municipality | Rbr BM | Naziv BM; 2014: also Rbr GC, Rbr MO and Rbr IJ, which the
2014 file adds); abroad rows have an empty county and the country in the municipality column. Rows dropped: none (no total or
subtotal rows). Options = the list columns (names stripped of padding spaces); candidate preference votes, blank/invalid ballots
are not options. Check: at every row the list columns add to Vazeci listici (asserted).
One national list ballot: style "all", type of poll "all" (no type column). Municipality = the municipality column
(Grad/opcina[/drzava]). Kind: lists. ref None.
Publisher's totals: the zip has no total rows or summary file, and the archive page is script-driven with no file link, so no
publisher national total could be compared; facts gives the file's own sums (valid ballots, electors, list sums) only."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl

FILES = {"hr-nat-2013-04-14": ("EUP2013_rezultati_po_BM_Work.csv", "EUP2013_rezultati_po_BM.xlsx", 13, "14 Apr 2013"),
         "hr-nat-2014-05-25": ("rezultati_eupa_interno_rezultati_eupa.csv", "rezultati_eupa_interno.xlsx", 19, "25 May 2014")}


def read(root, arg=None):
    arg = arg or "hr-nat-2014-05-25"
    csvn, xlsn, nid, when = FILES[arg]
    with zipfile.ZipFile(Path(root) / arg / "Rezultati.zip") as z:
        t = pd.read_csv(io.BytesIO(z.read(csvn)), sep=";", encoding="cp1250", dtype=str, keep_default_na=False)
        wb = openpyxl.load_workbook(io.BytesIO(z.read(xlsn)), read_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(min_row=1, max_row=2))
    isl = [i for i, c in enumerate(rows[1]) if i >= nid and c.fill.fill_type]
    wb.close()
    assert len(rows[0]) == t.shape[1], (len(rows[0]), t.shape)
    cols = [str(c).replace("\xa0", " ").strip() for c in t.columns]
    assert cols[nid - 1].startswith("Nevažeći"), cols[nid - 1]
    idc = list(range(0, 8)) if nid == 13 else [0, 2, 3, 4, 6, 8, 10, 11]  # county no., kind, municipality ... station
    idcols = [t.columns[i] for i in range(0, nid - 5) if not str(t.columns[i]).startswith(("Županija", "Lokacija", "Adresa"))]
    idv = t[idcols[0]]
    for c in idcols[1:]:
        idv = idv + "|" + t[c]
    t["id"] = idv
    assert t.id.is_unique, int(t.id.duplicated().sum())
    names = [cols[i] for i in isl]
    assert len(set(names)) == len(names)
    V = t.iloc[:, isl].replace("", np.nan).astype(float).values
    valid = t["Važeći listići"].astype(float).values
    assert (np.nansum(V, axis=1) == valid).all()
    sums = np.nansum(V, axis=0).astype(int)
    muni = [x for x in t.iloc[:, 3]]
    facts = {"rows_in_file": int(len(t)), "dropped_total_rows": 0, "polls": int(len(t)), "lists": len(names),
             "valid": int(valid.sum()), "electors": int(t["Ukupno birača"].astype(float).sum()),
             "list_sums": {c: int(s) for c, s in zip(names, sums)}, "blank_cells_in_counts": int(np.isnan(V).sum()),
             "id_columns_used": list(idcols),
             "publisher_totals": "none in the zip and none reachable as a file (script-driven archive page); sums not set against a "
                                 "publisher total; row-level check only (lists add to Vazeci listici in every row)"}
    n = len(t)
    num = lambda c: pd.to_numeric(t[c], errors="coerce").astype(float).values
    return {"turnout": {"registered": num("Ukupno birača"), "voters": num("Glasovalo birača")}, "name": arg, "tested_on": f"Croatia, European Parliament, {when}, by polling station", "kind": "lists",
            "ids": list(t.id), "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": names, "V": V, "ref": None}}, "facts": facts}
