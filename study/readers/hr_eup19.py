"""Croatia, election of the members of the European Parliament, 26 May 2019, State Electoral Commission (izbori.hr) open-data archive.
arg: "hr-nat-2019-05-26". File: Rezultati.zip; reads Rezultati/CSV/rezultati_eupa_liste.csv (votes per list). The sibling
rezultati_eupa.csv (list columns followed by each list's candidates' preference votes) and the two .xlsx copies are ignored.
Delimiter ';', cp1250, one header row (a list name has a line break inside quotes), one row per polling station (biracko mjesto,
BM): 6,546 rows. Every list column is followed by a "(%)" column (text such as "0,00%"; not options).
Poll = Zupanija | Oznaka Gr/Op/Dr | Grad/opcina/drzava | Rbr BM | Naziv BM (county, kind, municipality-or-country, station number,
station name; abroad rows have an empty county and the country in the municipality column). Rows dropped: none (no total or
subtotal rows). Options = the lists as the file names them; blank/invalid ballots are not options.
Check: at every row the list columns sum to Vazeci listici (asserted). One national list ballot: style "all", type of poll "all"
(no type column). Municipality = Grad/opcina/drzava. Kind: lists. ref None.
Publisher's totals: the zip has no total rows or summary file, and the archive page is script-driven with no file link, so no
publisher national total could be compared; facts gives the file's own sums (valid ballots, electors, list sums) only."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["Županija", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM", "Naziv BM"]


def read(root, arg=None):
    arg = arg or "hr-nat-2019-05-26"
    with zipfile.ZipFile(Path(root) / arg / "Rezultati.zip") as z:
        t = pd.read_csv(io.BytesIO(z.read("Rezultati/CSV/rezultati_eupa_liste.csv")), sep=";", encoding="cp1250", dtype=str)
    t["id"] = t[KEY[0]].fillna("") + "|" + t[KEY[1]] + "|" + t[KEY[2]] + "|" + t[KEY[3]] + "|" + t[KEY[4]]
    assert t.id.is_unique
    cols = [c for c in t.columns[13:] if not c.startswith("(%)") and c != "id"]
    V = t[cols].astype(float).values
    assert (V.sum(axis=1) == t["Važeći listići"].astype(float).values).all()
    sums = V.sum(axis=0).astype(int)
    facts = {"rows_in_file": int(len(t)), "dropped_total_rows": 0, "polls": int(len(t)), "lists": len(cols),
             "valid": int(t["Važeći listići"].astype(float).sum()), "electors": int(t["Ukupno birača"].astype(float).sum()),
             "list_sums": {c: int(s) for c, s in zip(cols, sums)}, "blank_cells_in_counts": int(np.isnan(V).sum()),
             "publisher_totals": "none in the zip and none reachable as a file (script-driven archive page); sums not set against a "
                                 "publisher total; row-level check only (lists add to Vazeci listici in every row)"}
    return {"turnout": {"registered": t["Ukupno birača"].astype(float).values, "voters": t["Glasovalo birača"].astype(float).values}, "name": arg, "tested_on": "Croatia, European Parliament, 26 May 2019, by polling station", "kind": "lists",
            "ids": list(t.id), "muni": list(t["Grad/općina/država"]), "grp": ["all"] * len(t), "style": ["all"] * len(t),
            "contests": {"lists": {"opts": cols, "V": V, "ref": None}}, "facts": facts}
