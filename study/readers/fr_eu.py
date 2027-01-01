"""France, European Parliament elections, Ministere de l'Interieur results by bureau de vote (data.gouv.fr), one national
list ballot. arg: the vote's folder name, "fr-nat-2019-05-26" (resultats-definitifs-par-bureau-de-vote.txt) or
"fr-nat-2024-06-09" (resultats-definitifs-par-bureau-de-vote.csv).

2019 file: latin-1, ';' separated, CRLF, unquoted. 19 fixed columns (0 department code, 1 department name, 2 commune
code (3 digits), 3 commune name, 4 bureau code, 5 registered, 6 abstentions, 8 voters, 10 blank, 13 invalid, 16 valid,
the rest percentages), then one block of 7 per list: list number, short label, long label, head-of-list name, votes,
% of registered, % of valid. 34 lists.
2024 file: UTF-8, ';' separated, text fields quoted. 21 fixed columns (0 localisation code "FE", 1 its name, 2
department code, 3 department name, 4 commune code (5 digits, department included), 5 commune name, 6 bureau code,
7 registered, 8 voters, 11 abstentions, 12 valid, 15 blank, 18 invalid, percentages with a "%" sign),
then one block of 8 per list: panel number, nuance, short label, long label, votes, % of registered, % of valid, seats
(the seat column is empty at polling-station level). 38 lists.

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit published. Rows dropped:
none as totals (no total or subtotal row exists in either file: every row has a bureau code, the poll ids are unique,
and the localisation column is "FE" on every 2024 row); facts.rows_dropped_as_totals = 0. The publisher marks no row void.
Options = the lists, by short label (panel number added if two lists share a label), in panel-number order; blank and
invalid are not options. Municipality = commune (department code | commune code). Ballot style = "all" (one national
list per party in every commune). Type of poll = the files have no column for it, so it is taken from the department
code: ZZ = "abroad" (Francais etablis hors de France), any other code beginning Z, or starting with 97 or 98 (overseas
departments and collectivities) = "overseas", all others "mainland"; a type with under 150 polls would be
"other types". Kind: lists, one contest "lists", ref None.
facts carries the sums compared with the publisher's totals (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "fr-nat-2019-05-26": dict(f="resultats-definitifs-par-bureau-de-vote.txt", enc="latin-1", fixed=19, w=7, dep=0, com=2, bv=4, nm=1,
                              tot=dict(registered=5, voters=8, blank=10, invalid=13, valid=16), what="France, European Parliament, 26 May 2019, by bureau de vote"),
    "fr-nat-2024-06-09": dict(f="resultats-definitifs-par-bureau-de-vote.csv", enc="utf-8", fixed=21, w=8, dep=2, com=4, bv=6, nm=2,
                              tot=dict(registered=7, voters=8, blank=15, invalid=18, valid=12), what="France, European Parliament, 9 June 2024, by bureau de vote"),
}


def read(root, arg="fr-nat-2024-06-09"):
    c = FILES[arg]
    p = Path(root) / arg / c["f"]
    with open(p, encoding=c["enc"]) as fh:
        fh.readline()  # the 2019 header names only the first list block, so the width is taken from the first data row
        row = fh.readline().rstrip("\r\n").split(";")
        while row and row[-1] == "":
            row.pop()
        ncol = len(row)
    nl = (ncol - c["fixed"]) // c["w"]
    assert c["fixed"] + c["w"] * nl == ncol, "first data row width is not fixed + blocks"
    vcols = [c["fixed"] + c["w"] * j + 4 for j in range(nl)]
    ncols = [c["fixed"] + c["w"] * j + c["nm"] for j in range(nl)]
    pcols = [c["fixed"] + c["w"] * j for j in range(nl)]
    use = sorted({c["dep"], c["com"], c["bv"], *c["tot"].values(), *vcols, *ncols, *pcols})
    raw = pd.read_csv(p, sep=";", header=None, skiprows=1, usecols=use, dtype=str, encoding=c["enc"], keep_default_na=False, na_values=[""], low_memory=False)
    dep, com, bv = raw[c["dep"]], raw[c["com"]], raw[c["bv"]]
    ids = dep + "|" + com + "|" + bv
    assert not ids.duplicated().any(), "poll ids repeat"
    names = [raw[k].dropna().iloc[0] for k in ncols]
    for k, nm in zip(ncols, names):
        assert (raw[k].dropna() == nm).all(), ("list label differs between rows", nm)
    pan = [raw[k].dropna().iloc[0] for k in pcols]
    if len(set(names)) < len(names):
        names = [f"{n} (No. {q})" if names.count(n) > 1 else n for n, q in zip(names, pan)]
    V = np.column_stack([pd.to_numeric(raw[k], errors="coerce").to_numpy(float) for k in vcols])
    tot = {k: float(pd.to_numeric(raw[v], errors="coerce").sum()) for k, v in c["tot"].items()}
    d = dep.astype(str)
    num_ = lambda k: pd.to_numeric(raw[c["tot"][k]], errors="coerce").to_numpy(float)
    grp = np.where(d == "ZZ", "abroad", np.where(d.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    n = len(ids)
    valid_row = pd.to_numeric(raw[c["tot"]["valid"]], errors="coerce").to_numpy(float)
    facts = {"rows_in_file": int(n), "polls": int(n), "rows_dropped_as_totals": 0, "lists": nl, "valid_votes_column": tot["valid"],
             "valid_votes_sum_of_lists": float(np.nansum(V)), "registered": tot["registered"], "voters": tot["voters"], "blank": tot["blank"], "invalid": tot["invalid"],
             "rows_where_list_votes_differ_from_valid": int((np.nansum(V, axis=1) != valid_row).sum()), "votes_by_list": {k: float(np.nansum(V[:, j])) for j, k in enumerate(names)},
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": num_("registered"), "voters": num_("voters")}, "name": arg, "tested_on": c["what"], "kind": "lists", "ids": list(ids), "muni": [f"{a}|{b}" for a, b in zip(dep, com)], "grp": list(grp),
            "style": ["all"] * n, "contests": {"lists": {"opts": names, "V": V.astype(float), "ref": None}}, "facts": facts}
