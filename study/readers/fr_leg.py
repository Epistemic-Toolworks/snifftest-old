"""France, legislative elections of 30 June and 7 July 2024, Ministere de l'Interieur results by bureau de vote
(data.gouv.fr). arg: "fr-nat-2024-06-30". FIRST ROUND ONLY is read (kind races); the second round is documented in
FORMAT.txt and not built into a table.

First-round file t1-resultats-definitifs-par-bureau-de-vote.csv: UTF-8, ';' separated, CRLF. 19 fixed columns: 0 department
code, 1 department name, 2 commune code (INSEE, department included), 3 commune name, 4 bureau code, 5 registered, 6 voters,
8 abstentions, 10 valid, 13 blank, 16 invalid (the others are percentages, written "74,32%"); then one block of 9 columns per
candidate present in that bureau's constituency: panel number, nuance (party-group code), surname, first name, sex, votes,
% of registered, % of valid, "Elu" (blank at first round). A row has 4 to 19 candidate blocks. In this file the codes are
NOT zero-padded ("1", "1001", "1"), unlike the second-round file ("01", "01001", "0001").
The file has NO constituency column. The constituency of a bureau is taken from the publisher's candidate list
(t1-candidatures-france-entiere-2024-06-28.csv: department code, constituency code, surname, first name): a bureau's
constituency is the one its candidates (department code + surname + first name) belong to; facts counts the bureaux whose
candidates map to no constituency or to more than one (a poll that cannot be placed in exactly one is not dropped: it
would be reported; at the time of writing the count is in facts.unplaced).

A poll = one bureau de vote = (department code | commune code | bureau code) as written in the file; the four rows of
Montbeliard (25|25388) that all carry bureau code "0" are four polls, with "#1".."#4" (file order) added to their ids
(facts.ids_made_unique = 4). Rows dropped: none as
totals (the file has no total or subtotal row: ids are unique, every row has a bureau code); the publisher marks no row void.
Options (kind races): one column per nuance, in order of first appearance in the file. Within one constituency, a nuance
carried by two or more candidates there (the generic DIV, DVG, DVD, ... labels) is not a column for that constituency: those
candidates' votes are summed in "other candidates" (a candidate whose nuance is blank would be treated the same way). A
nuance with no candidate in the constituency is NaN there, not 0; "other candidates" is NaN where no candidate fell into it.
Blank and invalid votes are not options. Ballot style = the constituency code (e.g. "101", "2A01", "ZZ05"). Municipality = commune
(department code | commune code). Type of poll = no column in the file, so by department code: ZZ = "abroad", other codes
starting Z or 97 or 98 = "overseas", else "mainland" (a type with under 150 polls would be "other types"; each constituency
lies inside one type).
facts carries the sums compared with the publisher's totals (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

D1 = "t1-resultats-definitifs-par-bureau-de-vote.csv"
CAND = "t1-candidatures-france-entiere-2024-06-28.csv"
WHAT = "France, legislative, first round 30 June 2024, by bureau de vote"
START, W, MAXK = 19, 9, 20


def _dep(x):
    x = str(x).strip()
    return str(int(x)) if x.isdigit() else x.upper()


def read(root, arg="fr-nat-2024-06-30"):
    d = Path(root) / arg
    raw = pd.read_csv(d / D1, sep=";", header=None, skiprows=1, names=list(range(START + W * MAXK)), dtype=str, encoding="utf-8",
                      keep_default_na=False, na_values=[""], low_memory=False)
    n = len(raw)
    dep, com, bv = raw[0], raw[2], raw[4]
    ids = dep + "|" + com + "|" + bv
    dup = ids.duplicated(keep=False)  # four Montbeliard rows all carry bureau code "0": they are four polls, told apart by file order
    ids = ids.where(~dup, ids + "#" + (ids.groupby(ids).cumcount() + 1).astype(str))
    assert not ids.duplicated().any(), "poll ids repeat"
    num = lambda c: pd.to_numeric(raw[c], errors="coerce").to_numpy(float)
    tot = {"registered": num(5), "voters": num(6), "valid": num(10), "blank": num(13), "invalid": num(16)}
    # candidate -> constituency, from the publisher's candidate list
    cl = pd.read_csv(d / CAND, sep=";", dtype=str, encoding="utf-8")
    key = cl["Code département"].map(_dep) + "|" + cl["Nom du candidat"].str.strip().str.upper() + "|" + cl["Prénom du candidat"].str.strip().str.upper()
    cmap = dict(zip(key, cl["Code circonscription"]))
    assert key.is_unique, "a candidate key repeats in the candidate list"
    K = int(raw.iloc[:, START + 2::W].notna().sum(axis=1).max())
    rows = []
    for j in range(K):
        b = START + W * j
        m = raw[b + 2].notna()
        part = pd.DataFrame({"i": np.flatnonzero(m.to_numpy()), "j": j, "nuance": raw.loc[m, b + 1].fillna("").to_numpy(),
                             "nom": raw.loc[m, b + 2].to_numpy(), "prenom": raw.loc[m, b + 3].to_numpy(),
                             "voix": pd.to_numeric(raw.loc[m, b + 5], errors="coerce").to_numpy(float)})
        rows.append(part)
    L = pd.concat(rows, ignore_index=True)
    L["k"] = dep.map(_dep).to_numpy()[L.i] + "|" + L.nom.str.strip().str.upper() + "|" + L.prenom.str.strip().str.upper()
    L["circo"] = L.k.map(cmap)
    unmatched_cand = int(L.circo.isna().sum())
    g = L.dropna(subset=["circo"]).groupby("i").circo.nunique()
    placed = L.groupby("i").circo.agg(lambda s: s.dropna().iloc[0] if s.notna().any() else None)
    bad = set(g.index[g > 1]) | set(range(n)) - set(g.index)
    circo = pd.Series(placed.reindex(range(n)).to_numpy(), dtype=object)
    if bad:
        circo[list(bad)] = np.nan
    assert circo.notna().all(), f"{circo.isna().sum()} bureaux cannot be placed in exactly one constituency"
    L["circo"] = circo.to_numpy()[L.i]
    # one column per nuance; a nuance carried twice in one constituency (or blank) goes to "other candidates"
    cand = L.drop_duplicates(["circo", "nuance", "nom", "prenom"])
    cnt = cand.groupby(["circo", "nuance"]).size().rename("c")
    L = L.join(cnt, on=["circo", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = []
    for v in L.sort_values(["i", "j"]).lab.drop_duplicates():
        if v != "other candidates":
            order.append(v)
    order.append("other candidates")
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    V = P.to_numpy(float)
    d = dep.astype(str)
    grp = np.where(d == "ZZ", "abroad", np.where(d.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    facts = {"rows_in_file": int(n), "polls": int(n), "rows_dropped_as_totals": 0, "unplaced": 0, "ids_made_unique": int(dup.sum()), "candidate_blocks": int(len(L)),
             "candidates_not_in_candidate_list": unmatched_cand, "constituencies": int(circo.nunique()),
             **{k: float(np.nansum(v)) for k, v in tot.items()}, "candidate_votes_sum": float(L.voix.sum()),
             "rows_where_candidate_votes_differ_from_valid": int((L.groupby("i").voix.sum().reindex(range(n)).to_numpy() != tot["valid"]).sum()),
             "votes_by_nuance_all_candidates": {k: float(v) for k, v in L.groupby("nuance").voix.sum().items()},
             "votes_by_constituency_candidate": {f"{a}|{b}|{c}": float(v) for (a, b, c), v in L.groupby(["circo", "nom", "prenom"]).voix.sum().items()},
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": tot["registered"], "voters": tot["voters"]}, "name": arg, "tested_on": WHAT, "kind": "races", "ids": list(ids), "muni": [f"{a}|{b}" for a, b in zip(dep, com)], "grp": list(grp),
            "style": list(circo), "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
