"""France, municipal elections, first round of 15 March 2026, Ministere de l'Interieur results by bureau de vote
(data.gouv.fr dataset "Elections municipales 2026 - Resultats du premier tour", Licence Ouverte v2.0). arg: "fr-nat-2026-03-15"
(file municipales-2026-resultats-bv-par-communes-2026-03-20.csv; the publisher's commune-level totals file
municipales-2026-resultats-communes-2026-03-20.csv sits in the same folder). Metropolitan, overseas and abroad-free
communes of the national file only: the Polynesie francaise file and the Paris/Lyon/Marseille arrondissement-council
(secteur) files are separate datasets and are not read. In this file Paris, Lyon and Marseille appear as ordinary communes
(the city-council ballot), by bureau.

File: UTF-8, ';' separated, CRLF, text quoted. 19 fixed columns: 0 department code, 1 department name, 2 commune code (INSEE,
department included), 3 commune name, 4 bureau code, 5 registered, 6 voters, 7 %, 8 abstentions, 9 %, 10 valid (Exprimes),
11-12 %, 13 blank, 14-15 %, 16 invalid (Nuls), 17-18 %; then 13 blocks of 13 columns, one per list standing in the commune:
panel number, candidate surname, first name, sex (these three empty in this file), nuance code (party-group code, empty for
many small-commune lists), short label, long label, votes (Voix), % of registered, % of valid, "Elu", seats in the municipal
council, seats in the community council. A row has 1 to 13 list blocks (every commune votes by list in this file, 27,832 rows
have one list). Percentages are written "55,08%".

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped:
none as totals (the file holds no total or subtotal row; ids are unique, asserted). The publisher marks no row void.
Options (kind races, as fr_leg.py reads the 2024 legislative file): one column per nuance, in order of first appearance. Within
one commune a nuance carried by two or more lists there, or a blank nuance, is not a column for that commune: those lists' votes
are summed in "other candidates". A nuance with no list in the commune is NaN there, not 0; "other candidates" is NaN where no
list fell into it. Blank and invalid votes are not options. Ballot style = the commune (department | commune code): lists
differ from commune to commune. Municipality = the same commune. Type of poll = no column in the file, so by department code:
ZZ = "abroad", other codes beginning Z or 97 or 98 = "overseas", else "mainland"; a type with under 150 polls would be
"other types" (every commune lies inside one type).
Kind: races. facts carries the bureau sums compared with the publisher's commune file (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

D1 = "municipales-2026-resultats-bv-par-communes-2026-03-20.csv"
DC = "municipales-2026-resultats-communes-2026-03-20.csv"
WHAT = "France, municipal, first round 15 March 2026, by bureau de vote"
W, MAXK = 13, 13


def _load(p, start):
    return pd.read_csv(p, sep=";", header=None, skiprows=1, names=list(range(start + W * MAXK)), dtype=str, encoding="utf-8",
                       keep_default_na=False, na_values=[""], low_memory=False)


def _lists(raw, start, key):
    rows = []
    for j in range(MAXK):
        b = start + W * j
        m = raw[b + 7].notna()
        rows.append(pd.DataFrame({"i": np.flatnonzero(m.to_numpy()), "pan": raw.loc[m, b].to_numpy(), "nuance": raw.loc[m, b + 4].fillna("").to_numpy(),
                                  "voix": pd.to_numeric(raw.loc[m, b + 7], errors="coerce").to_numpy(float)}))
    L = pd.concat(rows, ignore_index=True)
    L["com"] = key.to_numpy()[L.i]
    return L


def read(root, arg="fr-nat-2026-03-15"):
    d = Path(root) / arg
    raw = _load(d / D1, 19)
    n = len(raw)
    dep, com, bv = raw[0], raw[2], raw[4]
    ids = dep + "|" + com + "|" + bv
    assert ids.notna().all() and not ids.duplicated().any(), "poll ids repeat or a row lacks a code"
    num = lambda c: pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    tot = {"registered": num(5), "voters": num(6), "valid": num(10), "blank": num(13), "invalid": num(16)}
    ckey = dep + "|" + com
    L = _lists(raw, 19, ckey)
    L["circo"] = L.com
    cnt = L.groupby(["circo", "nuance"]).pan.nunique().rename("c")
    L = L.join(cnt, on=["circo", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = [v for v in L.sort_values(["i"], kind="stable").lab.drop_duplicates() if v != "other candidates"] + ["other candidates"]
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    V = P.to_numpy(float)
    dd = dep.astype(str)
    grp = np.where(dd == "ZZ", "abroad", np.where(dd.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    # the publisher's own commune totals
    rc = pd.read_csv(d / DC, sep=";", header=None, skiprows=1, names=list(range(18 + W * MAXK)), dtype=str, encoding="utf-8",
                     keep_default_na=False, na_values=[""], low_memory=False)
    ck = rc[0] + "|" + rc[2]
    ctot = pd.DataFrame({k: pd.to_numeric(rc[c], errors="coerce").to_numpy(float) for k, c in
                         dict(registered=4, voters=5, valid=9, blank=12, invalid=15).items()}, index=ck)
    mine = pd.DataFrame({k: v for k, v in tot.items()}, index=ckey).groupby(level=0).sum()
    cmp = mine.join(ctot, rsuffix="_pub", how="outer")
    diff_c = {k: int((cmp[k].fillna(-1) != cmp[k + "_pub"].fillna(-1)).sum()) for k in tot}
    LC = _lists(rc, 18, ck)
    pub_l = LC.groupby(["com", "pan"]).voix.sum()
    my_l = L.groupby(["com", "pan"]).voix.sum()
    j = pd.concat([my_l.rename("mine"), pub_l.rename("pub")], axis=1)
    facts = {"rows_in_file": int(n), "polls": int(n), "rows_dropped_as_totals": 0, "communes": int(ckey.nunique()), "commune_rows_in_publisher_file": int(len(rc)),
             "list_blocks": int(len(L)), **{k: float(np.nansum(v)) for k, v in tot.items()}, "list_votes_sum": float(L.voix.sum()),
             "rows_where_list_votes_differ_from_valid": int((L.groupby("i").voix.sum().reindex(range(n)).to_numpy() != tot["valid"]).sum()),
             "publisher_commune_file_sums": {k: float(np.nansum(ctot[k])) for k in tot}, "publisher_list_votes_sum": float(LC.voix.sum()),
             "communes_where_bureau_sum_differs_from_publisher_commune_row": diff_c,
             "commune_list_cells_compared": int(len(j)), "commune_list_cells_differing": int((j.mine.fillna(-1) != j.pub.fillna(-1)).sum()),
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": tot["registered"], "voters": tot["voters"]}, "name": arg, "tested_on": WHAT, "kind": "races", "ids": list(ids), "muni": list(ckey), "grp": list(grp), "style": list(ckey),
            "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
