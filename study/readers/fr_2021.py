"""France, regional elections and departmental elections of 20 and 27 June 2021, Ministere de l'Interieur results by bureau de
vote (data.gouv.fr, datasets "Elections regionales 2021 - Resultats du 1er tour / du 2eme tour" and "Elections departementales
2021 - Resultats du 1er tour / du 2eme tour"). arg picks the vote (the data folder's name; each ROUND is its own vote, with its
own date folder, candidates and table; a second-round table holds only the bureaux of regions / cantons where a second round was
held):
  "fr-reg-2021-06-20" regional, round 1   (burvot-t1-france-entiere.txt.gz; totals: resultats-par-niveau-reg-t1 and -dpt-t1 files)
  "fr-reg-2021-06-27" regional, round 2   (burvot-t2-france-entiere.txt.gz; totals: -reg-t2 and -dpt-t2 files)
  "fr-dep-2021-06-20" departmental, round 1 (burvot-t1-france-entiere.txt.gz; totals: -can-t1 and -dpt-t1 files)
  "fr-dep-2021-06-27" departmental, round 2 (burvot-t2-france-entiere.txt.gz; totals: -can-t2 and -dpt-t2 files)
The bureau files were stored gzip-compressed (they are over 30 MB as published); pandas reads the .gz directly.

Bureau files: latin-1, ';' separated, unquoted, decimal comma in percentages, one row per bureau de vote, a header row.
REGIONAL: 20 fixed columns (0 department code, 1 department name, 2 "section electorale" label, 3 commune code (3 digits, department not
included), 4 commune name, 5 bureau code, 6 registered, 7 abstentions, 9 voters, 11 blank, 14 invalid, 17 valid (Exprimes), the rest
percentages), then one block of 8 columns per list standing in that bureau's region: list number, nuance, short label, long label,
head-of-list name, votes, % of registered, % of valid. The file has NO region column: the region of a bureau is found by matching
the set of (list number, head-of-list name) on its row to the same set on a row of the publisher's region file (asserted: every
bureau matches exactly one region; the regions are the 13 mainland-and-overseas rows of that file, including Corse, Guadeloupe,
Martinique, Guyane and La Reunion).
DEPARTMENTAL: 21 fixed columns (0 department code, 1 name, 2 canton code (2 digits, repeats between departments), 3 canton name, 4
commune code, 5 commune name, 6 bureau code, 7 registered, 8 abstentions, 10 voters, 12 blank, 15 invalid, 18 valid, percentages),
then one block of 6 columns per binome (pair of candidates) standing in the bureau's canton: panel number, the pair's names,
nuance, votes, % of registered, % of valid.

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped:
none as totals (the file holds no total or subtotal row: every row has department, commune and bureau codes and the ids are unique,
asserted). The publisher marks no row void. Options (kind races, as fr_leg_bv.py reads the legislative files): one column per nuance, in
order of first appearance in the file. Within one ballot style a nuance carried by two or more lists / binomes there, or a blank
nuance, is not a column for that style: those votes are summed in "other candidates". A nuance with no list in the style is NaN there,
not 0; "other candidates" is NaN where none fell into it. Blank and invalid are not options. Ballot style = the region (regional; the
publisher's region code) or department | canton code (departmental). Municipality = commune (department | commune code). Type of poll =
no column in the file, so by department code: ZZ = "abroad", other codes beginning Z or 97 or 98 = "overseas", else "mainland"; a type
with under 150 polls is "other types". Kind: races.

Totals: the publisher's own region table (regional) or canton table (departmental), compared style by style on registered, voters,
blank, invalid, valid and every list's / binome's votes joined on the panel number, and the publisher's department table compared
on the five totals. facts carries the comparison (VERIFY.txt). A bureau-file cell where a list block is present but its vote count is
blank would be counted in facts.blank_vote_cells (the reader keeps such a row and its other cells)."""
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "fr-reg-2021-06-20": dict(k="reg", b="burvot-t1-france-entiere.txt.gz", c="resultats-par-niveau-reg-t1-france-entiere.txt",
                              d="resultats-par-niveau-dpt-t1-france-entiere.txt", what="France, regional elections, first round 20 June 2021, by bureau de vote"),
    "fr-reg-2021-06-27": dict(k="reg", b="burvot-t2-france-entiere.txt.gz", c="resultats-par-niveau-reg-t2-france-entiere.txt",
                              d="resultats-par-niveau-dpt-t2-france-entiere.txt", what="France, regional elections, second round 27 June 2021, by bureau de vote"),
    "fr-dep-2021-06-20": dict(k="dep", b="burvot-t1-france-entiere.txt.gz", c="resultats-par-niveau-can-t1-france-entiere.txt",
                              d="resultats-par-niveau-dpt-t1-france-entiere.txt", what="France, departmental elections, first round 20 June 2021, by bureau de vote"),
    "fr-dep-2021-06-27": dict(k="dep", b="burvot-t2-france-entiere.txt.gz", c="resultats-par-niveau-can-t2-france-entiere.txt",
                              d="resultats-par-niveau-dpt-t2-france-entiere.txt", what="France, departmental elections, second round 27 June 2021, by bureau de vote"),
}
# per kind: bureau file (fixed columns, block width, dept, commune, bureau, commune-level key columns, five totals, block offsets panel/nuance/name/votes)
LAY = {
    "reg": dict(fix=20, w=8, dep=0, com=3, bv=5, tot=dict(registered=6, voters=9, blank=11, invalid=14, valid=17), blk=dict(pan=0, nuance=1, nom=4, voix=5), maxk=20,
                pfix=16, pw=9, pkey=(0,), ptot=dict(registered=2, voters=5, blank=7, invalid=10, valid=13)),
    "dep": dict(fix=21, w=6, dep=0, com=4, bv=6, can=2, tot=dict(registered=7, voters=10, blank=12, invalid=15, valid=18), blk=dict(pan=0, nuance=2, nom=1, voix=3), maxk=24,
                pfix=18, pw=7, pkey=(0, 2), ptot=dict(registered=4, voters=7, blank=9, invalid=12, valid=15)),
}
DPT_TOT = dict(registered=2, voters=5, blank=7, invalid=10, valid=13)  # the publisher's department files (both elections) share these columns


def _raw(p, fix, w, kmax):
    return pd.read_csv(p, sep=";", header=None, skiprows=1, names=list(range(fix + w * kmax)), dtype=str, encoding="latin-1",
                       keep_default_na=False, na_values=[""], low_memory=False)


def _blocks(raw, fix, w, blk, key):
    rows = []
    for j in range((raw.shape[1] - fix) // w):
        b = fix + w * j
        m = raw[b + blk["nom"]].notna() | raw[b + blk["pan"]].notna()
        if not m.any():
            continue
        rows.append(pd.DataFrame({"i": np.flatnonzero(m.to_numpy()), "pan": pd.to_numeric(raw.loc[m, b + blk["pan"]], errors="coerce").to_numpy(),
                                  "nuance": raw.loc[m, b + blk["nuance"]].fillna("").to_numpy(), "nom": raw.loc[m, b + blk["nom"]].fillna("").to_numpy(),
                                  "voix": pd.to_numeric(raw.loc[m, b + blk["voix"]], errors="coerce").to_numpy(float)}))
    L = pd.concat(rows, ignore_index=True)
    L["style"] = key.to_numpy()[L.i]
    return L


def read(root, arg="fr-reg-2021-06-20"):
    c = CFG[arg]
    k = LAY[c["k"]]
    d = Path(root) / arg
    raw = _raw(d / c["b"], k["fix"], k["w"], k["maxk"])
    n = len(raw)
    dep, com, bv = raw[k["dep"]], raw[k["com"]], raw[k["bv"]]
    ids = dep + "|" + com + "|" + bv
    assert ids.notna().all() and not ids.duplicated().any(), "poll ids repeat or a row lacks a code"
    num = lambda col: pd.to_numeric(raw[col], errors="coerce").to_numpy(float)
    tot = {a: num(col) for a, col in k["tot"].items()}
    # publisher's own table (region or canton) and department table
    pr = _raw(d / c["c"], k["pfix"], k["pw"], k["maxk"])
    pkey = pr[k["pkey"][0]] if len(k["pkey"]) == 1 else pr[k["pkey"][0]] + "|" + pr[k["pkey"][1]]
    assert pkey.notna().all() and not pkey.duplicated().any()
    PL = _blocks(pr, k["pfix"], k["pw"], k["blk"], pkey)
    pdf = pd.DataFrame({a: pd.to_numeric(pr[col], errors="coerce").to_numpy(float) for a, col in k["ptot"].items()}, index=pkey)
    # style of every bureau
    if c["k"] == "dep":
        style = dep + "|" + raw[k["can"]]
        assert style.notna().all()
        L = _blocks(raw, k["fix"], k["w"], k["blk"], style)
    else:
        L = _blocks(raw, k["fix"], k["w"], k["blk"], pd.Series([""] * n))
        sig = lambda D: D.assign(s=D.pan.astype(int).astype(str) + ":" + D.nom).sort_values(["i", "pan"]).groupby("i").s.agg("|".join)
        psig = sig(PL.assign(i=PL.i)).rename("sig")
        assert not psig.duplicated().any(), "two regions have the same lists"
        reg_of_sig = {s: pkey.iloc[i] for i, s in psig.items()}
        bsig = sig(L)
        assert len(bsig) == n, "a bureau has no list block"
        miss = set(bsig.unique()) - set(reg_of_sig)
        assert not miss, ("a bureau's lists match no publisher region", list(miss)[:2])
        style = pd.Series(bsig.map(reg_of_sig).reindex(range(n)).to_numpy(), index=raw.index)
        L["style"] = style.to_numpy()[L.i]
    cand = L.drop_duplicates(["style", "pan", "nuance", "nom"])
    cnt = cand.groupby(["style", "nuance"]).size().rename("c")
    L = L.join(cnt, on=["style", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = [v for v in L.sort_values("i", kind="stable").lab.drop_duplicates() if v != "other candidates"] + ["other candidates"]
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    V = P.to_numpy(float)
    dd = dep.astype(str)
    grp = np.where(dd == "ZZ", "abroad", np.where(dd.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    # comparison with the publisher's region / canton table
    mine = pd.DataFrame(dict(tot), index=style.to_numpy()).groupby(level=0).sum()
    cmp = mine.join(pdf, rsuffix="_pub", how="outer")
    diff_c = {a: int((cmp[a].fillna(-1) != cmp[a + "_pub"].fillna(-1)).sum()) for a in tot}
    where_c = [f"{ix} {a}: publisher {r[a + '_pub']:.0f}, bureau sum {r[a]:.0f}" for ix, r in cmp.iterrows() for a in tot
               if not (r[a] == r[a + "_pub"])][:40]
    my_l = L.groupby(["style", "pan"]).voix.sum()
    pub_l = PL.groupby(["style", "pan"]).voix.sum()
    j = pd.concat([my_l.rename("mine"), pub_l.rename("pub")], axis=1)
    bad = j[j.mine.fillna(-1) != j.pub.fillna(-1)]
    # department table, five totals
    dr = _raw(d / c["d"], 16, 8, 60).iloc[:, :16]
    dp = pd.DataFrame({a: pd.to_numeric(dr[col], errors="coerce").to_numpy(float) for a, col in DPT_TOT.items()}, index=dr[0])
    md = pd.DataFrame(dict(tot), index=dd.to_numpy()).groupby(level=0).sum()
    cd = md.join(dp, rsuffix="_pub", how="outer")
    diff_d = {a: int((cd[a].fillna(-1) != cd[a + "_pub"].fillna(-1)).sum()) for a in tot}
    where_d = [f"{ix} {a}: publisher {r[a + '_pub']:.0f}, bureau sum {r[a]:.0f}" for ix, r in cd.iterrows() for a in tot
               if not (r[a] == r[a + "_pub"])][:40]
    byi = L.groupby("i").voix.sum().reindex(range(n)).to_numpy()
    facts = {"rows_in_file": int(n), "polls": int(n), "rows_dropped_as_totals": 0, "ballot_styles": int(style.nunique()),
             "list_or_binome_blocks": int(len(L)), "blank_vote_cells": int(L.voix.isna().sum()),
             **{a: float(np.nansum(v)) for a, v in tot.items()}, "candidate_votes_sum": float(L.voix.sum()),
             "rows_where_candidate_votes_differ_from_valid": int((byi != tot["valid"]).sum()),
             "publisher_table_rows": int(len(pr)), "publisher_table_sums": {a: float(np.nansum(pdf[a])) for a in tot}, "publisher_table_votes_sum": float(PL.voix.sum()),
             "styles_where_bureau_sum_differs_from_publisher_row": diff_c, "style_difference_details": where_c,
             "style_candidate_cells_compared": int(len(j)), "style_candidate_cells_differing": int(len(bad)),
             "style_candidate_differences_first": [f"{ix}: bureau sum {r.mine}, publisher {r.pub}" for ix, r in bad.head(20).iterrows()],
             "publisher_department_rows": int(len(dr)), "publisher_department_sums": {a: float(np.nansum(dp[a])) for a in tot},
             "departments_where_bureau_sum_differs_from_publisher_row": diff_d, "department_difference_details": where_d,
             "votes_by_nuance_all_lists": {a: float(v) for a, v in L.groupby("nuance").voix.sum().items()},
             "types": {a: int(v) for a, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": tot["registered"], "voters": tot["voters"]}, "name": arg, "tested_on": c["what"], "kind": "races", "ids": list(ids), "muni": [f"{a}|{b}" for a, b in zip(dep, com)], "grp": list(grp),
            "style": list(style), "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
