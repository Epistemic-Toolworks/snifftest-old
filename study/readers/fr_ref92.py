"""France, referendum of 20 September 1992 (ratification of the Maastricht Treaty), Ministere de l'Interieur results BY COMMUNE (data.gouv.fr,
dataset "Referendum de 1992", resource "Resultats du referendum de 1992 par communes", workbook RF92_communes_571467.xls). arg:
"fr-nat-1992-09-20". There is NO polling-station file for this vote: the commune is the lowest level the publisher gives (about 36,000
units, enough to be read). The publisher's own workbook of the same vote by region, department, constituency and canton
(RF92_resultats_571465.xls, dataset "Referendum de 1992", resource "par regions, departements, circonscriptions legislatives et cantons")
is in the folder and is the totals.

File: Excel 97-2003 workbook, sheet "Feuil1" (the other two sheets are empty), a header row then one row per commune, read with _xls.py:
0 department code (a number, or text for the overseas areas: ZA ZB ZC ZD ...), 1 department name, 2 commune code (a number), 3 commune name,
4 registered, 5 abstentions, 6 %, 7 voters, 8 %, 9 blank and invalid together, 10 %, 11 %, 12 valid (Exprimes), 13 %, 14 %, 15 "OUI", 16 votes,
17 %, 18 %, 19 "NON", 20 votes, 21 %, 22 %.
A poll = one commune = (department code | commune code), the lowest unit the file publishes (so a poll here is a whole commune, not a polling
station). Rows dropped: none as totals (the file holds no total or subtotal row: every row has a department and a commune code and the ids
are unique, asserted). The publisher marks no row void. Options: OUI first, NON second (file order); blank and invalid are not options.
Kind questions: one contest Q1, ref None. Municipality: the file has no area between the commune and the department, so the department
(the smallest published area above the poll). Ballot style "all". Type of poll = no column in the file, so by department code: ZZ =
"abroad", other codes beginning Z or 97 or 98 = "overseas", else "mainland"; a type with under 150 polls is "other types".
Totals: the publisher's workbook RF92_resultats_571465.xls, sheet "Departements" (registered, abstentions, voters, blank and invalid, valid,
OUI, NON in each department); facts compares the commune sums with it department by department and in total."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _fr_older as H  # noqa: E402
import _xls  # noqa: E402


def read(root, arg="fr-nat-1992-09-20"):
    d = Path(root) / arg
    rows = [r for r in _xls.sheets(d / "RF92_communes_571467.xls")["Feuil1"][1:] if r and any(x is not None for x in r)]
    ids, dep, com, V = [], [], [], []
    cols = {k: [] for k in ("registered", "abstentions", "voters", "blank_invalid", "valid")}
    for r in rows:
        assert r[0] is not None and H.isnum(r[2]), ("a row without a department or commune code", r[:4])
        assert r[15] == "OUI" and r[19] == "NON"
        dp = H.code(r[0])
        cm = str(int(r[2])).zfill(3)
        dep.append(dp)
        com.append(cm)
        ids.append(dp + "|" + cm)
        V.append([H.num(r[16]), H.num(r[20])])
        for k, j in (("registered", 4), ("abstentions", 5), ("voters", 7), ("blank_invalid", 9), ("valid", 12)):
            cols[k].append(H.num(r[j]))
    assert len(set(ids)) == len(ids), "poll ids repeat"
    n = len(ids)
    V = np.array(V, float)
    grp = H.poll_type(dep)
    wb = _xls.sheets(d / "RF92_resultats_571465.xls")
    dp_pub = {}
    for r in wb["Départements"][1:]:
        if r and r[0] not in (None, "") and H.isnum(r[2]):
            dp_pub[H.code(r[0])] = dict(registered=r[2], abstentions=r[3], voters=r[4], blank_invalid=r[5], valid=r[6], oui=r[7], non=r[9])
    pub = pd.DataFrame(dp_pub).T.astype(float)
    ck = ["registered", "abstentions", "voters", "blank_invalid", "valid", "oui", "non"]
    mine = pd.DataFrame({**{k: np.array(v, float) for k, v in cols.items()}, "oui": V[:, 0], "non": V[:, 1]}, index=dep).groupby(level=0).sum()
    diff, where = H.compare(mine, pub, ck)
    facts = {"rows_in_file": int(len(rows)), "polls": int(n), "rows_dropped_as_totals": 0, "unit": "commune (no polling-station file exists for this vote)",
             "blank_vote_cells": int(np.isnan(V).sum()), **{k: float(np.nansum(v)) for k, v in cols.items()},
             "oui": float(np.nansum(V[:, 0])), "non": float(np.nansum(V[:, 1])),
             "communes_where_oui_plus_non_differs_from_valid": int((np.nansum(V, axis=1) != np.array(cols["valid"])).sum()),
             "publisher_department_rows": int(len(pub)), "publisher_department_sums": {a: float(pub[a].sum()) for a in ck},
             "departments_in_publisher_not_in_commune_file": sorted(set(pub.index) - set(mine.index)),
             "departments_in_commune_file_not_in_publisher": sorted(set(mine.index) - set(pub.index)),
             "departments_where_commune_sum_differs_from_publisher_row": diff, "department_difference_details": where,
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": np.asarray(cols["registered"], float), "voters": np.asarray(cols["voters"], float)},
            "name": arg, "tested_on": "France, referendum on the Maastricht Treaty, 20 September 1992, by commune", "kind": "questions", "ids": ids,
            "muni": list(dep), "grp": list(grp), "style": ["all"] * n, "contests": {"Q1": {"opts": ["OUI", "NON"], "V": V, "ref": None}}, "facts": facts}
