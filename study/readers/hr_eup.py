"""Croatia, election of the members of the European Parliament, 9 Jun 2024, State Electoral Commission (izbori.hr) open data.
arg: "hr-nat-2024-06-09". File: rezultati_eup.zip; reads Rezultati/CSV/rezultati_eupa_liste.csv (votes per list). The sibling
rezultati_eupa.csv (list columns followed by each list's candidates' preference votes) and the two .xlsx copies are ignored.
Delimiter ';', cp1250, one header row (list names with line breaks inside quotes for coalition lists), one row per polling station
(biracko mjesto, BM): 6,751 rows. Every list column is followed by a "(%)" column (text such as "0,00%"; not options).
Poll = Zupanija | Oznaka Gr/Op/Dr | Grad/opcina/drzava | Rbr BM | Naziv BM (county, kind, municipality-or-country, station number,
station name; abroad rows have an empty county and the country in the municipality column). Rows dropped: none (no total or
subtotal rows; the published totals are in the DIP report "EU parlament 2024. Izvjesce o provedenim izborima", Izvjesce_EUP_2024.pdf,
kept in the folder; all 25 list totals and the valid ballots and electors equal it, compared in facts). Options = the 25 lists as the file names them (names kept exactly as the header gives them; a coalition's name has line
breaks between its parties); blank/invalid ballots are not options.
Check: at every row the list columns sum to Vazeci listici. One national list ballot: style "all", type of poll "all" (no type
column). Municipality = Grad/opcina/drzava. Kind: lists. ref None."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["Županija", "Oznaka Gr/Op/Dr", "Grad/općina/država", "Rbr BM", "Naziv BM"]
# DIP report, national totals ("POTPUNI REZULTATI", list lines only, in the report's own order; the report abbreviates coalition
# names): valid ballots 740,722; electors on the processed stations 3,524,179; 6,751 stations
OFFICIAL_VALID = 740722
OFFICIAL_ELECTORS = 3524179
OFFICIAL_LISTS = [256295, 192314, 65383, 43890, 41606, 30127, 29824, 22214, 10219, 9085, 8708, 5225, 4684, 4294, 3044, 2819, 2259,
                  1617, 1386, 1086, 991, 973, 959, 957, 763]


def read(root, arg=None):
    arg = arg or "hr-nat-2024-06-09"
    with zipfile.ZipFile(Path(root) / arg / "rezultati_eup.zip") as z:
        t = pd.read_csv(io.BytesIO(z.read("Rezultati/CSV/rezultati_eupa_liste.csv")), sep=";", encoding="cp1250", dtype=str)
    t["id"] = t[KEY[0]].fillna("") + "|" + t[KEY[1]] + "|" + t[KEY[2]] + "|" + t[KEY[3]] + "|" + t[KEY[4]]
    assert t.id.is_unique
    cols = [c for c in t.columns[13:] if not c.startswith("(%)") and c != "id"]
    V = t[cols].astype(float).values
    assert (V.sum(axis=1) == t["Važeći listići"].astype(float).values).all()
    sums = V.sum(axis=0).astype(int)
    facts = {"rows_in_file": int(len(t)), "dropped_total_rows": 0, "polls": int(len(t)), "lists": len(cols),
             "valid": int(t["Važeći listići"].astype(float).sum()), "official_valid": OFFICIAL_VALID,
             "electors": int(t["Ukupno birača"].astype(float).sum()), "official_electors": OFFICIAL_ELECTORS,
             "list_sums": {c: int(s) for c, s in zip(cols, sums)}, "official_list_totals_found": OFFICIAL_LISTS,
             "list_sums_nonzero_equal_official_multiset": None}
    mine = sorted(int(s) for s in sums if s)
    facts["list_sums_nonzero_equal_official_multiset"] = bool(mine == sorted(OFFICIAL_LISTS))
    return {"turnout": {"registered": t["Ukupno birača"].astype(float).values, "voters": t["Glasovalo birača"].astype(float).values}, "name": arg, "tested_on": "Croatia, European Parliament, 9 Jun 2024, by polling station", "kind": "lists",
            "ids": list(t.id), "muni": list(t["Grad/općina/država"]), "grp": ["all"] * len(t), "style": ["all"] * len(t),
            "contests": {"lists": {"opts": cols, "V": V, "ref": None}}, "facts": facts}
