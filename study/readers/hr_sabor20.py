"""Croatia, Sabor (parliament) election 5 Jul 2020, State Electoral Commission (izbori.hr) open data. Same layout as hr.py
(the 2024 reader) with three differences of packaging: the file is Rezultati.zip, the spreadsheets are in Excel/ (not XLSX/), and
the official totals are in the DIP's report "Izvjesce o provedenim izborima za zastupnike u Hrvatski sabor 2020" (PDF, kept in the
folder). arg: "hr-nat-2020-07-05". Uses the CSV and, for one thing only, the XLSX.
Layout: per constituency (izborna jedinica, IJ) 1..11 there are three CSVs (';', cp1250, one header row, one row per polling
station): NN_rezultati (stations of the IJ), NN_rezultati_posebna (special stations: hospitals, prisons, homes) and
NN_rezultati_inozemstvo (stations abroad); the posebna and inozemstvo stations are repeated in every IJ file, each time with the
votes of that IJ's ballot (voters there vote for the list of their IJ of residence). Unit 11 (diaspora) has its stations
in NN_rezultati and empty posebna/inozemstvo files (one blank row each). Unit 12 (national minorities, files 13_12..63_12) is a
different ballot (candidates for the minority seats, no lists) and is NOT read here (see hr_manj.py).
Columns: 15 id columns, then in ballot order a list column followed by that list's candidates (preference votes). The CSV does
not mark which column is a list; the XLSX does (list columns have a solid fill in the first data row, candidates none), read
with openpyxl in read-only mode. The XLSX header has line breaks inside the names of coalition lists where the CSV has ", " (same text otherwise); the CSV names are used. Check: for every row the list columns sum to Vazeci listici (valid ballots).
Poll = IJ | file type | county | kind | municipality-or-country | Rbr BM | Naziv BM (one row of one file). Rows dropped: fully blank
rows (Rbr IJ empty: 2 rows in the unit 11 posebna/inozemstvo files). The file has no total or subtotal rows.
Options = the list columns (candidate preference votes are not options); blank/invalid ballots not options. A list name is one
option across IJs; where a list is not on an IJ's ballot, NaN. Ballot style = the IJ (I. IZBORNA JEDINICA ...); type of poll =
the style (rule 5: several styles). Municipality = Grad/opcina/drzava. The file type (ordinary / posebna / inozemstvo) is in
the poll id only. Kind: lists. ref None. facts carries sums against the DIP report (VERIFY.txt)."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import openpyxl

# DIP report on the 2020 election ("Izvjesce o provedenim izborima ... 2020", Izvjesce_Sabor_2020.pdf, "UKUPNO" box of each
# constituency): valid ballots ("vazecih listica") by IJ I..XI
OFFICIAL_VALID = [173718, 169252, 152774, 138993, 140832, 146766, 190471, 154518, 179242, 191997, 28410]
FILES = [("", "ordinary"), ("_posebna", "posebna"), ("_inozemstvo", "inozemstvo")]


def read(root, arg=None):
    arg = arg or "hr-nat-2020-07-05"
    Z = zipfile.ZipFile(Path(root) / arg / "Rezultati.zip")
    parts, per_unit_opts, unit_names = [], {}, {}
    dropped_blank = 0
    for u in range(1, 12):
        base = f"02_{u:02d}"
        wb = openpyxl.load_workbook(io.BytesIO(Z.read(f"Excel/{base}.xlsx")), read_only=True)
        rows = list(wb["rezultati"].iter_rows(min_row=1, max_row=2))
        isl = [i for i, c in enumerate(rows[1]) if i >= 15 and c.fill.fill_type]
        xcols = [str(c.value).replace("\n", ", ") for c in rows[0]]
        wb.close()
        for suf, typ in FILES:
            t = pd.read_csv(io.BytesIO(Z.read(f"CSV/{base}_rezultati{suf}.csv")), sep=";", encoding="cp1250", dtype=str)
            blank = t["Rbr IJ"].isna()
            dropped_blank += int(blank.sum())
            t = t[~blank]
            cols = list(t.columns)
            assert cols == xcols, (base, suf)
            per_unit_opts[u] = [cols[i] for i in isl]
            L = t.iloc[:, isl].astype(float)
            assert (L.sum(axis=1).values == t["Važeći listići"].astype(float).values).all(), (base, suf)
            d = pd.DataFrame({
                "id": f"{u:02d}|{typ}|" + t["Županija"].fillna("") + "|" + t["Oznaka Gr/Op/Dr"] + "|" + t["Grad/općina/država"] + "|"
                      + t["Rbr BM"] + "|" + t["Naziv BM"],
                "muni": t["Grad/općina/država"].values, "u": u, "typ": typ,
                "elect": t["Ukupno birača"].astype(float).values, "voted": t["Glasovalo birača"].astype(float).values,
                "valid": t["Važeći listići"].astype(float).values})
            unit_names[u] = t["Naziv izborne jedinice"].iloc[0] if len(t) else unit_names.get(u)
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
    unit_sums = [int(D.valid[D.u == u].sum()) for u in range(1, 12)]
    facts = {"rows_in_files": int(len(D) + dropped_blank), "dropped_blank_rows": dropped_blank, "dropped_total_rows": 0,
             "polls": int(len(D)), "polls_by_type": D.typ.value_counts().to_dict(),
             "polls_by_unit": {unit_names[u]: int((D.u == u).sum()) for u in range(1, 12)},
             "valid_by_unit": unit_sums, "official_valid_by_unit": OFFICIAL_VALID, "valid_equal_official": unit_sums == OFFICIAL_VALID,
             "electors_by_unit_ordinary_only_note": "Ukupno birača summed over all three file types; the posebna/inozemstvo electors are "
                                                    "counted again in each unit, so not compared",
             "list_sums_equal_official_per_unit": "checked in VERIFY.txt (all 11 units, multiset of list totals)",
             "unit_12_minorities_not_read": True, "lists": len(opts)}
    return {"turnout": {"registered": D.elect.to_numpy(float), "voters": D.voted.to_numpy(float)}, "name": arg, "tested_on": "Croatia, Sabor, 5 Jul 2020, by polling station and constituency", "kind": "lists",
            "ids": list(D.id), "muni": list(D.muni), "grp": [unit_names[u] for u in D.u], "style": [unit_names[u] for u in D.u],
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
