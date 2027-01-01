"""France, legislative elections of 2022 and 2017, Ministere de l'Interieur results by bureau de vote (data.gouv.fr).
arg picks the vote (the data folder's name; each ROUND of a legislative election is its own vote, with its own date, its own
candidates and its own table; a second-round table holds only the bureaux of constituencies where a second round was held):
  "fr-nat-2022-06-12" first round, "fr-nat-2022-06-19" second round (resultats-par-niveau-burvot-t1/t2-france-entiere.txt);
  "fr-nat-2017-06-11" first round, "fr-nat-2017-06-18" second round (Leg_2017_Resultats_BVT_T1_c.txt / BVT_T2_c.txt).
All four bureau files share one layout.

File: latin-1, ';' separated, CRLF, unquoted, decimal comma in percentages. 21 fixed columns: 0 department code, 1 department
name, 2 constituency code (2 digits, repeats between departments), 3 constituency name, 4 commune code (3 digits, department not
included), 5 commune name, 6 bureau code, 7 registered, 8 abstentions, 10 voters, 12 blank, 15 invalid, 18 valid (Exprimes), the rest
percentages; then one block of 8 columns per candidate standing in that bureau's constituency: panel number, sex, surname, first
name, nuance (party-group code), votes, % of registered, % of valid. Blocks are in no fixed order. Round 1 has 1 to ~20 blocks,
round 2 usually 2 (up to 4).

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped:
none as totals (the file holds no total or subtotal row: every row has department, commune and bureau codes, ids unique, asserted).
The publisher marks no row void. Options (kind races, as fr_leg.py reads the 2024 file): one column per nuance, in order of first
appearance in the file. Within one constituency a nuance carried by two or more candidates there (DIV, DVG, DVD...) or a blank
nuance is not a column for that constituency: those candidates' votes are summed in "other candidates". A nuance with no candidate
in the constituency is NaN there, not 0; "other candidates" is NaN where no candidate fell into it. Blank and invalid are not
options. Ballot style = department | constituency code (the constituency code alone repeats between departments). Municipality =
commune (department | commune code). Type of poll = no column in the file, so by department code: ZZ = "abroad", other codes
beginning Z or 97 or 98 = "overseas", else "mainland"; a type with under 150 polls would be "other types".
Kind: races. Totals: the publisher's own constituency table, candidate by candidate: 2022 resultats-par-niveau-cirlg-t?-france-entiere.txt
(text, 19 fixed columns, blocks of 9); 2017 sheet "Circo. leg. T1/T2" of Leg_2017_Resultats_T1_c.xlsx / T2_c.xlsx (18 fixed
columns, blocks of 9, codes written as numbers there). facts carries the comparison (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

ROUNDS = {
    "fr-nat-2022-06-12": dict(b="resultats-par-niveau-burvot-t1-france-entiere.txt", c="resultats-par-niveau-cirlg-t1-france-entiere.txt",
                              what="France, legislative, first round 12 June 2022, by bureau de vote"),
    "fr-nat-2022-06-19": dict(b="resultats-par-niveau-burvot-t2-france-entiere.txt", c="resultats-par-niveau-cirlg-t2-france-entiere.txt",
                              what="France, legislative, second round 19 June 2022, by bureau de vote"),
    "fr-nat-2017-06-11": dict(b="Leg_2017_Resultats_BVT_T1_c.txt", c="Leg_2017_Resultats_T1_c.xlsx", sheet="Circo. leg. T1",
                              what="France, legislative, first round 11 June 2017, by bureau de vote"),
    "fr-nat-2017-06-18": dict(b="Leg_2017_Resultats_BVT_T2_c.txt", c="Leg_2017_Resultats_T2_c.xlsx", sheet="Circo. leg. T2",
                              what="France, legislative, second round 18 June 2017, by bureau de vote"),
}
W, MAXK = 8, 32


def _raw(p, start, w, kmax):
    return pd.read_csv(p, sep=";", header=None, skiprows=1, names=list(range(start + w * kmax)), dtype=str, encoding="latin-1",
                       keep_default_na=False, na_values=[""], low_memory=False)


def _blocks(raw, start, w, vcol, key):
    rows = []
    for j in range((raw.shape[1] - start) // w):
        b = start + w * j
        m = raw[b + 2].notna()
        if not m.any():
            continue
        rows.append(pd.DataFrame({"i": np.flatnonzero(m.to_numpy()), "pan": pd.to_numeric(raw.loc[m, b], errors="coerce").to_numpy(), "nuance": raw.loc[m, b + 4].fillna("").to_numpy(),
                                  "nom": raw.loc[m, b + 2].to_numpy(), "prenom": raw.loc[m, b + 3].to_numpy(),
                                  "voix": pd.to_numeric(raw.loc[m, b + vcol], errors="coerce").to_numpy(float)}))
    L = pd.concat(rows, ignore_index=True)
    L["circo"] = key.to_numpy()[L.i]
    return L


def read(root, arg="fr-nat-2022-06-12"):
    c = ROUNDS[arg]
    d = Path(root) / arg
    raw = _raw(d / c["b"], 21, W, MAXK)
    n = len(raw)
    dep, cir, com, bv = raw[0], raw[2], raw[4], raw[6]
    ids = dep + "|" + com + "|" + bv
    assert ids.notna().all() and not ids.duplicated().any(), "poll ids repeat or a row lacks a code"
    num = lambda col: pd.to_numeric(raw[col], errors="coerce").to_numpy(float)
    tot = {"registered": num(7), "voters": num(10), "blank": num(12), "invalid": num(15), "valid": num(18)}
    circo = dep + "|" + cir
    assert circo.notna().all()
    L = _blocks(raw, 21, W, 5, circo)
    cand = L.drop_duplicates(["circo", "nuance", "nom", "prenom"])
    cnt = cand.groupby(["circo", "nuance"]).size().rename("c")
    L = L.join(cnt, on=["circo", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = [v for v in L.sort_values("i", kind="stable").lab.drop_duplicates() if v != "other candidates"] + ["other candidates"]
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    V = P.to_numpy(float)
    dd = dep.astype(str)
    grp = np.where(dd == "ZZ", "abroad", np.where(dd.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    # publisher's constituency table: five totals and every candidate's votes
    if "sheet" in c:  # 2017: .xlsx, codes as numbers, 18 fixed columns, no "Etat saisie" column
        import openpyxl
        ws = openpyxl.load_workbook(d / c["c"], read_only=True, data_only=True)[c["sheet"]]
        rows = [r for r in ws.iter_rows(min_row=4, values_only=True) if r[0] is not None]
        wid = max(len(r) for r in rows)
        rc = pd.DataFrame([list(r) + [None] * (wid - len(r)) for r in rows]).astype(object).where(lambda x: x.notna(), None)
        _c = lambda x: (str(int(x)).zfill(2) if isinstance(x, (int, float)) else str(x).strip())
        rc[0], rc[2] = rc[0].map(_c), rc[2].map(_c)
        for col in rc.columns[3:]:
            if col not in (3,):
                rc[col] = rc[col].map(lambda x: None if x is None else str(x))
        fixed, cols = 18, dict(registered=4, voters=7, blank=9, invalid=12, valid=15)
        rc = rc.replace({"None": None})
    else:
        rc = _raw(d / c["c"], 19, 9, MAXK)
        fixed, cols = 19, dict(registered=5, voters=8, blank=10, invalid=13, valid=16)
    ck = rc[0] + "|" + rc[2]
    ctot = pd.DataFrame({k: pd.to_numeric(rc[col], errors="coerce").to_numpy(float) for k, col in cols.items()}, index=ck)
    mine = pd.DataFrame(dict(tot), index=circo).groupby(level=0).sum()
    cmp = mine.join(ctot, rsuffix="_pub", how="outer")
    diff_c = {k: int((cmp[k].fillna(-1) != cmp[k + "_pub"].fillna(-1)).sum()) for k in tot}
    LC = _blocks(rc, fixed, 9, 5, ck)
    pub_l = LC.groupby(["circo", "pan"]).voix.sum()  # joined on the panel number: the 2017 bureau file writes "LŒVENBRUCK" as "LVENBRUCK" (latin-1 has no oe ligature)
    my_l = L.groupby(["circo", "pan"]).voix.sum()
    j = pd.concat([my_l.rename("mine"), pub_l.rename("pub")], axis=1)
    facts = {"rows_in_file": int(n), "polls": int(n), "rows_dropped_as_totals": 0, "constituencies": int(circo.nunique()),
             "constituency_rows_in_publisher_file": int(len(rc)), "candidate_blocks": int(len(L)),
             **{k: float(np.nansum(v)) for k, v in tot.items()}, "candidate_votes_sum": float(L.voix.sum()),
             "rows_where_candidate_votes_differ_from_valid": int((L.groupby("i").voix.sum().reindex(range(n)).to_numpy() != tot["valid"]).sum()),
             "publisher_constituency_file_sums": {k: float(np.nansum(ctot[k])) for k in tot}, "publisher_candidate_votes_sum": float(LC.voix.sum()),
             "constituencies_where_bureau_sum_differs_from_publisher_row": diff_c,
             "constituency_candidate_cells_compared": int(len(j)), "constituency_candidate_cells_differing": int((j.mine.fillna(-1) != j.pub.fillna(-1)).sum()),
             "votes_by_nuance_all_candidates": {k: float(v) for k, v in L.groupby("nuance").voix.sum().items()},
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": tot["registered"], "voters": tot["voters"]}, "name": arg, "tested_on": c["what"], "kind": "races", "ids": list(ids), "muni": [f"{a}|{b}" for a, b in zip(dep, com)], "grp": list(grp),
            "style": list(circo), "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
