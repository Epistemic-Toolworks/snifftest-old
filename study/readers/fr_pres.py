"""France, presidential election, two rounds, Ministere de l'Interieur results by bureau de vote (data.gouv.fr).
arg: the vote's folder name, "fr-nat-2017-04-23" (files PR17_BVot_T1_FE.txt and PR17_BVot_T2_FE.txt, both rounds in that
one folder). The same wide layout as fr-2022-presidentielle (arg "fr-2022-presidentielle": files
resultats-par-niveau-burvot-t1/t2-france-entiere.txt), so this reader reads that folder too.

File: latin-1, ';' separated, one row per bureau de vote, 21 fixed columns (department code and name, [2017: constituency
code and name], commune code and name, bureau code, registered, abstentions, voters, blank, invalid, valid, with their
percentages), then one block of 7 columns per candidate (panel number, sex, surname, first name, votes, % of registered,
% of valid) in panel-number order. Round 2 has two blocks.

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes.
Rows dropped: none as totals (the file holds no total or subtotal rows; every row has a department, commune and
bureau code and the ids are unique, asserted by the reader). Polls present in only one round are dropped
(counted in facts). The publisher does not mark any row void.
Options = the candidates, by surname, in panel order; blank and invalid are not options. Contest round1 = all
candidates (ref None); round2 = the two finalists (ref round1), named as in round 1.
Municipality = commune (department code | commune code). Ballot style = "all" (one national ballot).
Type of poll = the file has no column for it, so it is taken from the department code: ZZ (Francais etablis hors de
France) = "abroad", other Z* codes (ZA-ZX: overseas departments and collectivities) = "overseas", all others
"mainland" (as study.py does for 2022); a type with under 150 polls would be "other types".
Kind: rounds. facts carries the sums for the comparison with the publisher's own totals (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "fr-nat-2017-04-23": ("PR17_BVot_T1_FE.txt", "PR17_BVot_T2_FE.txt", "France, president, 23 April and 7 May 2017, by bureau de vote"),
    "fr-2022-presidentielle": ("resultats-par-niveau-burvot-t1-france-entiere.txt", "resultats-par-niveau-burvot-t2-france-entiere.txt",
                               "France, president, 10 and 24 April 2022, by bureau de vote"),
}


def _round(path):
    raw = pd.read_csv(path, sep=";", header=None, skiprows=1, names=list(range(21 + 7 * 20)), dtype=str, encoding="latin-1",
                      keep_default_na=False, na_values=[""], low_memory=False)
    # layout: the 2017 and 2022 files both have 21 fixed columns (constituency code and name at 2-3)
    nk = int(raw.iloc[:, 21 + 2::7].notna().sum(axis=1).max())
    dep, com, bv = raw[0], raw[4], raw[6]
    ids = (dep + "|" + com + "|" + bv)
    names = [raw[21 + 7 * j + 2].dropna().iloc[0] for j in range(nk)]
    V = np.column_stack([pd.to_numeric(raw[21 + 7 * j + 4], errors="coerce").to_numpy(float) for j in range(nk)])
    for j in range(nk):  # the candidate must be the same one in every row of the block
        assert (raw[21 + 7 * j + 2].dropna() == names[j]).all(), ("candidate order differs between rows", j)
    num = lambda c: pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    tot = {"registered": num(7), "voters": num(10), "blank": num(12), "invalid": num(15), "valid": num(18)}
    return ids, dep, names, V, tot


def read(root, arg="fr-nat-2017-04-23"):
    f1, f2, what = FILES[arg]
    d = Path(root) / arg
    i1, dep1, n1, V1, t1 = _round(d / f1)
    i2, dep2, n2, V2, t2 = _round(d / f2)
    assert i1.notna().all() and i2.notna().all(), "a row lacks a department, commune or bureau code"
    assert not i1.duplicated().any() and not i2.duplicated().any(), "poll ids repeat inside a round"
    s1, s2 = pd.Series(np.arange(len(i1)), index=i1), pd.Series(np.arange(len(i2)), index=i2)
    both = s1.index.intersection(s2.index)
    both = s1.index[s1.index.isin(both)]  # keep round-1 file order
    a, b = s1[both].to_numpy(), s2[both].to_numpy()
    fin = [c for c in n2 if c in n1]
    assert len(fin) == len(n2), "a finalist is not a round-1 candidate"
    r2 = V2[b][:, [n2.index(c) for c in fin]]
    r1 = V1[a]
    dep = dep1.to_numpy()[a].astype(str)
    grp = np.where(dep == "ZZ", "abroad", np.where(np.char.startswith(dep, "Z"), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    ids = list(both)
    n = len(ids)
    muni = [k.rsplit("|", 1)[0] for k in ids]
    facts = {"rows_round1": int(len(i1)), "rows_round2": int(len(i2)), "polls_matched": n,
             "unmatched_round1": int(len(i1) - n), "unmatched_round2": int(len(i2) - n), "rows_dropped_as_totals": 0,
             "round1_all_rows": {"voix": {c: float(np.nansum(V1[:, j])) for j, c in enumerate(n1)}, **{k: float(np.nansum(v)) for k, v in t1.items()}},
             "round2_all_rows": {"voix": {c: float(np.nansum(V2[:, j])) for j, c in enumerate(n2)}, **{k: float(np.nansum(v)) for k, v in t2.items()}},
             "round1_rows_where_candidate_votes_differ_from_valid": int((np.nansum(V1, axis=1) != t1["valid"]).sum()),
             "round2_rows_where_candidate_votes_differ_from_valid": int((np.nansum(V2, axis=1) != t2["valid"]).sum()),
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"round1": {"registered": t1["registered"][a], "voters": t1["voters"][a]},
                        "round2": {"registered": t2["registered"][b], "voters": t2["voters"][b]}},
            "name": arg, "tested_on": what, "kind": "rounds", "ids": ids, "muni": muni, "grp": list(grp), "style": ["all"] * n,
            "contests": {"round2": {"opts": fin, "V": r2.astype(float), "ref": "round1"},
                         "round1": {"opts": list(n1), "V": r1.astype(float), "ref": None}},
            "facts": facts}
