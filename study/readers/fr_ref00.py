"""France, constitutional referendum of 24 September 2000 (the five-year presidential term), Ministere de l'Interieur results by bureau de
vote (data.gouv.fr, dataset "Referendum de 2000 - Resultats par bureaux de vote", file RF00_Bvot.txt, 6.3 MB). arg: "fr-nat-2000-09-24".
Totals workbook RF00_resultats_571469.xls (dataset "Referendum de 2000", regions, departments, constituencies, cantons) is in the folder.

File: latin-1, ';' separated, CRLF, a block of "--" comment lines (the field list) that is skipped, then 11 fields, LONG layout (two rows per
bureau, one for OUI and one for NON, no total rows): 1 round, 2 department code, 3 commune code, 4 commune name, 5 bureau code, 6 registered,
7 voters, 8 abstentions, 9 valid (Exprimes), 10 answer (OUI or NON), 11 votes. The file's own field list names field 7 "Votants" and field 8
"Abstentions"; the numbers agree with that (registered = field 7 + field 8) and the workbook's department figures confirm it (facts).
A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the file holds none; the reader asserts that every poll has exactly one OUI row and one NON row and the same registered, voters and
valid on both). The publisher marks no row void. Options: OUI first, NON second (file order); blank and invalid are not in the file as
answers (the file gives no blank and no invalid count). Kind questions: one contest Q1, ref None. Municipality = commune (department |
commune code). Ballot style "all". Type of poll = no column in the file, so by department code (this file writes the overseas areas 971..
988 and the French abroad 99 as the publisher's workbook writes ZA.. ZX and ZZ; they are read as such): ZZ = "abroad", other Z* / 97* / 98*
= "overseas", all others "mainland"; a type with under 150 polls is "other types".
Totals: the publisher's workbook, sheet "Departements" (registered, abstentions, voters, valid, OUI, NON in each department), compared with
the bureau sums department by department and in total; a department the bureau file lacks is listed in facts."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _fr_older as H  # noqa: E402
import _xls  # noqa: E402

DEPMAP = {"971": "ZA", "972": "ZB", "973": "ZC", "974": "ZD", "975": "ZS", "976": "ZM", "977": "ZX", "986": "ZW", "987": "ZP", "988": "ZN", "99": "ZZ"}
COLS = ["rnd", "dep", "com", "cname", "bv", "ins", "vot", "abs", "exp", "ans", "voix"]


def read(root, arg="fr-nat-2000-09-24"):
    d = Path(root) / arg
    t, nall = H.read_long(H.path_of(d, "RF00_Bvot.txt"), COLS)
    t["ans"] = t.ans.str.strip()
    assert set(t.ans) == {"OUI", "NON"}, set(t.ans)
    for c in ("ins", "vot", "abs", "exp", "voix"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["id"] = t.dep + "|" + t.com + "|" + t.bv
    assert not t.duplicated(["id", "ans"]).any(), "a poll has the same answer twice"
    g = t.groupby("id", sort=False)
    assert (g.size() == 2).all(), "a poll lacks an answer row"
    for c in ("ins", "vot", "abs", "exp"):
        assert (g[c].nunique(dropna=False) <= 1).all(), f"{c} differs between the rows of one poll"
    w = t.pivot(index="id", columns="ans", values="voix")[["OUI", "NON"]].reindex(t.id.drop_duplicates())
    one = t.drop_duplicates("id").set_index("id").reindex(w.index)
    n = len(w)
    V = w.to_numpy(float)
    depz = one["dep"].map(lambda x: DEPMAP.get(x, x))
    grp = H.poll_type(depz)
    wb = _xls.sheets(d / "RF00_resultats_571469.xls")
    dp = {}
    for r in wb["Departements"][1:]:
        if r and r[0] not in (None, "") and H.isnum(r[2]):
            assert r[13] == "OUI" and r[17] == "NON"
            dp[H.code(r[0])] = dict(registered=r[2], abstentions=r[3], voters=r[5], valid=r[10], oui=r[14], non=r[18])
    pub = pd.DataFrame(dp).T.astype(float)
    cols = ["registered", "abstentions", "voters", "valid", "oui", "non"]
    mine = pd.DataFrame({"registered": one.ins.to_numpy(float), "abstentions": one["abs"].to_numpy(float), "voters": one.vot.to_numpy(float),
                         "valid": one.exp.to_numpy(float), "oui": V[:, 0], "non": V[:, 1]}, index=[H.code(x) for x in depz]).groupby(level=0).sum()
    diff, where = H.compare(mine, pub, cols)
    facts = {"rows_in_file": int(nall), "polls": int(n), "rows_dropped_as_totals": 0, "blank_vote_cells": int(t.voix.isna().sum()),
             "registered": float(one.ins.sum()), "voters": float(one.vot.sum()), "abstentions": float(one["abs"].sum()), "valid": float(one.exp.sum()),
             "oui": float(np.nansum(V[:, 0])), "non": float(np.nansum(V[:, 1])),
             "polls_where_oui_plus_non_differs_from_valid": int((np.nansum(V, axis=1) != one.exp.to_numpy()).sum()),
             "polls_where_voters_plus_abstentions_differs_from_registered": int((one.vot + one["abs"] != one.ins).sum()),
             "publisher_department_rows": int(len(pub)), "publisher_department_sums": {a: float(pub[a].sum()) for a in cols},
             "departments_in_publisher_not_in_bureau_file": sorted(set(pub.index) - set(mine.index)), "departments_in_bureau_file_not_in_publisher": sorted(set(mine.index) - set(pub.index)),
             "departments_where_bureau_sum_differs_from_publisher_row": diff, "department_difference_details": where,
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": one.ins.to_numpy(float), "voters": one.vot.to_numpy(float)},
            "name": arg, "tested_on": "France, referendum on the five-year presidential term, 24 September 2000, by bureau de vote", "kind": "questions",
            "ids": list(w.index), "muni": [i.rsplit("|", 1)[0] for i in w.index], "grp": list(grp), "style": ["all"] * n,
            "contests": {"Q1": {"opts": ["OUI", "NON"], "V": V, "ref": None}}, "facts": facts}
