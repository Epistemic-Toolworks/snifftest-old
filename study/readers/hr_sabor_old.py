"""Croatia, Sabor (parliament) elections of 8 Nov 2015 and 11 Sep 2016, State Electoral Commission (izbori.hr) open-data archive.
arg: "hr-nat-2015-11-08" or "hr-nat-2016-09-11". File in each folder: Rezultati.zip (CSV/ and Excel/ folders). Same layout as
hr_sabor20.py (the 2020 reader), with two differences of packaging: the CSV files are named 02_NN_rezultati*.csv (2015) or
NNN_00_rezultati*.csv (2016) for constituency (izborna jedinica, IJ) NN = 1..11, and unit 11 (diaspora) has no _inozemstvo file.
Per IJ there are up to three CSVs (';', cp1250, one header row, one row per polling station): ..._rezultati (stations of the IJ),
..._rezultati_posebna (special stations: hospitals, prisons, homes) and ..._rezultati_inozemstvo (stations abroad); the posebna
and inozemstvo stations are repeated in every IJ file, each time with the votes of that IJ's ballot. Unit 12 (national minorities,
files 13_12.. / 012_13.. etc.) is a different ballot (candidates for minority seats, no lists) and is NOT read here.
Columns: 15 id columns, then in ballot order a list column followed by that list's candidates (preference votes). The CSV does not
mark which column is a list; the XLSX does (list columns have a solid fill in the first data row), read with openpyxl read-only.
Check: for every row the list columns sum to Vazeci listici (valid ballots).
Poll = IJ | file type | county | kind | municipality-or-country | Rbr BM | Naziv BM (one row of one file). Rows dropped: fully blank rows
(Rbr IJ empty), counted in facts. The files have no total or subtotal rows.
Options = the list columns (candidate preference votes are not options); blank/invalid ballots are not options. A list name is one
option across IJs; where a list is not on an IJ's ballot, NaN. Ballot style = the IJ; type of poll = the style (rule 5: several
styles). Municipality = Grad/opcina/drzava. The file type (ordinary / posebna / inozemstvo) is in the poll id only. Kind: lists.
ref None.
Publisher's totals: the zip has no total rows and no summary file, and the archive page (arhiva-izbora) is a script-driven page
without a file link, so no publisher national or per-unit total could be compared. facts says so and gives the file's own sums (valid
ballots by IJ, list sums); the only check made is the row-level one (lists sum to valid ballots in every row, asserted)."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl

FILES = [("", "ordinary"), ("_posebna", "posebna"), ("_inozemstvo", "inozemstvo")]
NAMING = {"hr-nat-2015-11-08": ("02_{u:02d}", "02_{u:02d}"), "hr-nat-2016-09-11": ("{u:03d}_00", "{u:03d}_00")}
TESTED = {"hr-nat-2015-11-08": "Croatia, Sabor, 8 Nov 2015, by polling station and constituency",
          "hr-nat-2016-09-11": "Croatia, Sabor, 11 Sep 2016, by polling station and constituency"}


def read(root, arg=None):
    arg = arg or "hr-nat-2016-09-11"
    base_fmt = NAMING[arg][0]
    Z = zipfile.ZipFile(Path(root) / arg / "Rezultati.zip")
    names = set(Z.namelist())
    parts, per_unit_opts, unit_names = [], {}, {}
    dropped_blank = 0
    missing = []
    for u in range(1, 12):
        base = base_fmt.format(u=u)
        wb = openpyxl.load_workbook(io.BytesIO(Z.read(f"Excel/{base}.xlsx")), read_only=True)
        rows = list(wb["rezultati"].iter_rows(min_row=1, max_row=2))
        isl = [i for i, c in enumerate(rows[1]) if i >= 15 and c.fill.fill_type]
        xcols = [str(c.value).replace("\n", ", ") for c in rows[0]]
        wb.close()
        for suf, typ in FILES:
            fn = f"CSV/{base}_rezultati{suf}.csv"
            if fn not in names:
                missing.append(fn)
                continue
            t = pd.read_csv(io.BytesIO(Z.read(fn)), sep=";", encoding="cp1250", dtype=str)
            t.columns = ["Rbr IJ", "Naziv izborne jedinice"] + list(t.columns[2:])  # some files call these "... birača"
            blank = t["Rbr IJ"].isna()
            dropped_blank += int(blank.sum())
            t = t[~blank]
            cols = list(t.columns)
            assert [c.replace(", ", " ") for c in cols[2:]] == [x.replace(", ", " ") for x in xcols[2:]], (base, suf)
            per_unit_opts[u] = [cols[i] for i in isl]
            L = t.iloc[:, isl].astype(float)
            assert (L.sum(axis=1).values == t["Važeći listići"].astype(float).values).all(), (base, suf)
            d = pd.DataFrame({
                "id": f"{u:02d}|{typ}|" + t["Županija"].fillna("") + "|" + t["Oznaka Gr/Op/Dr"] + "|" + t["Grad/općina/država"] + "|"
                      + t["Rbr BM"] + "|" + t["Naziv BM"],
                "muni": t["Grad/općina/država"].values, "u": u, "typ": typ,
                "elect": t["Ukupno birača"].astype(float).values, "voted": t["Glasovalo birača"].astype(float).values, "valid": t["Važeći listići"].astype(float).values})
            if len(t):
                unit_names[u] = t["Naziv izborne jedinice"].iloc[0]
            L.columns = [cols[i] for i in isl]
            parts.append((d, L))
    opts = []
    for u in range(1, 12):
        for o in per_unit_opts[u]:
            if o not in opts:
                opts.append(o)
    D = pd.concat([p[0] for p in parts], ignore_index=True)
    V = np.full((len(D), len(opts)), np.nan)
    pos, ix = 0, {o: i for i, o in enumerate(opts)}
    for d, L in parts:
        for c in L.columns:
            V[pos:pos + len(d), ix[c]] = L[c].values
        pos += len(d)
    assert D.id.is_unique
    facts = {"rows_in_files": int(len(D) + dropped_blank), "dropped_blank_rows": dropped_blank, "dropped_total_rows": 0,
             "polls": int(len(D)), "polls_by_type": D.typ.value_counts().to_dict(),
             "polls_by_unit": {unit_names[u]: int((D.u == u).sum()) for u in range(1, 12)},
             "valid_by_unit_file_sum": {unit_names[u]: int(D.valid[D.u == u].sum()) for u in range(1, 12)},
             "list_sums_file": {o: int(np.nansum(V[:, i])) for i, o in enumerate(opts)},
             "csv_files_absent_from_zip": missing,
             "publisher_totals": "none in the zip (no total rows, no summary file); the arhiva-izbora page is script-driven with no "
                                 "file link; so sums could not be set against a publisher total. Row-level check only: in every row the "
                                 "list columns add to Vazeci listici (asserted for every file).",
             "unit_12_minorities_not_read": True, "lists": len(opts)}
    facts["blank_cells_in_counts"] = 0  # NaN cells are only lists not on that constituency's ballot
    return {"turnout": {"registered": D.elect.to_numpy(float), "voters": D.voted.to_numpy(float)}, "name": arg, "tested_on": TESTED[arg], "kind": "lists",
            "ids": list(D.id), "muni": list(D.muni), "grp": [unit_names[u] for u in D.u], "style": [unit_names[u] for u in D.u],
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
