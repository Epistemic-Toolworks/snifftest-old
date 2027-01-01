"""France, presidential election of 21 April and 5 May 2002 (two rounds), Ministere de l'Interieur results by bureau de vote (data.gouv.fr,
dataset "Election presidentielle 2002 - Resultats par bureaux de vote", file PR02_BVot_T1T2.txt, 75.6 MB as published, stored gzip-compressed
as PR02_BVot_T1T2.txt.gz; both rounds are in that one file). arg: "fr-nat-2002-04-21". Totals workbook PR02_resultats_572114.xls (dataset
"Election presidentielle 2002 - Resultats", rounds 1 and 2 by region, department, constituency, canton) is in the folder.

File: latin-1, ';' separated, CRLF, a block of "--" comment lines (the field list) that is skipped, then 13 fields, LONG layout (one row per
bureau per candidate, no total rows): 1 round (1 or 2), 2 department code, 3 commune code, 4 commune name, 5 bureau code, 6 registered, 7
voters, 8 valid (Exprimes), 9 candidate's filing number, 10 surname, 11 first name, 12 short code, 13 votes. The file gives no separate count
of blank and invalid ballots: only voters minus valid (blank and invalid together). In this file the overseas areas are written 971.. 988 and
the French abroad 99 (the publisher's workbook writes ZA.. ZX and ZZ; they are read as such for the type of poll and for the department
comparison).
A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the file holds none; the reader asserts that every poll has one row per candidate of its round and that registered, voters and valid
are the same on all of a poll's rows); polls present in only one round would be dropped (counted in facts). The publisher marks no row void.
Options = the candidates, by surname, in filing-number order; contest round1 = all 16 candidates (ref None); round2 = the two finalists
(Chirac, Le Pen; ref round1), named as in round 1. Municipality = commune (department | commune code). Ballot style = "all". Type of poll = no
column in the file, so by department code: ZZ = "abroad", other Z* / 97* / 98* codes = "overseas", all others "mainland"; a type with under
150 polls would be "other types". Kind: rounds.
Totals: the publisher's workbook PR02_resultats_572114.xls: sheet "France entiere T1T2" (registered, voters, valid and every candidate's
votes, round by round) and the sheets "Departements T1" and "Departements T2" (registered, voters, valid and every candidate's votes in
every department). facts compares the bureau sums with both (VERIFY.txt)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _fr_older as H  # noqa: E402
import _xls  # noqa: E402

DEPMAP = {"971": "ZA", "972": "ZB", "973": "ZC", "974": "ZD", "975": "ZS", "976": "ZM", "977": "ZX", "986": "ZW", "987": "ZP", "988": "ZN", "99": "ZZ"}
COLS = ["rnd", "dep", "com", "cname", "bv", "ins", "vot", "exp", "pan", "nom", "pre", "sh", "voix"]


def _round(t):
    t = t.copy()
    for c in ("ins", "vot", "exp", "pan", "voix"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["id"] = t.dep + "|" + t.com + "|" + t.bv
    g = t.groupby("id", sort=False)
    for c in ("ins", "vot", "exp"):
        assert (g[c].nunique(dropna=False) <= 1).all(), f"{c} differs between rows of one poll"
    names = t.drop_duplicates("nom").sort_values("pan").nom.tolist()
    assert len(names) == t.nom.nunique() and t.groupby("nom").pan.nunique().max() == 1
    assert not t.duplicated(["id", "nom"]).any(), "a poll has the same candidate twice"
    assert (g.size() == len(names)).all(), "a poll lacks a candidate row"
    V = t.pivot(index="id", columns="nom", values="voix").reindex(index=t.id.drop_duplicates(), columns=names)
    one = t.drop_duplicates("id").set_index("id").reindex(V.index)
    return V, one, names, len(t)


def read(root, arg="fr-nat-2002-04-21"):
    d = Path(root) / arg
    t, nall = H.read_long(H.path_of(d, "PR02_BVot_T1T2.txt"), COLS)
    assert set(t.rnd) == {"1", "2"}
    V1, o1, n1, r1 = _round(t[t.rnd == "1"])
    V2, o2, n2, r2 = _round(t[t.rnd == "2"])
    both = V1.index[V1.index.isin(V2.index)]
    fin = [x for x in n2 if x in n1]
    assert len(fin) == len(n2), "a finalist is not a round-1 candidate"
    A, B = V1.loc[both], V2.loc[both, fin]
    ids = list(both)
    n = len(ids)
    dep = o1.loc[both].dep
    depz = dep.map(lambda x: DEPMAP.get(x, x))
    grp = H.poll_type(depz)
    wb = _xls.sheets(d / "PR02_resultats_572114.xls")
    fe = wb["France entière T1T2"]
    lab = {str(r[0]).strip(): r for r in fe if r and r[0] is not None}
    fe_cmp = {}
    cand_pub = {}
    for r in fe:
        if len(r) > 14 and r[9] and str(r[9]).strip() != "Candidat":
            cand_pub[str(r[9]).strip()] = (H.num(r[10]), H.num(r[14]))

    def surname_votes(name, k):
        hit = [v for s, v in cand_pub.items() if H.fold(name) in H.fold(s)]
        return hit[0][k] if len(hit) == 1 else np.nan
    for rn, col, one, V, nm, k in (("round1", 1, o1, V1, n1, 0), ("round2", 5, o2, V2, n2, 1)):
        mine = {"Inscrits": float(one.ins.sum()), "Votants": float(one.vot.sum()), "Exprimés": float(one.exp.sum())}
        pubt = {key: H.num(lab[key][col]) for key in ("Inscrits", "Votants", "Exprimés")}
        fe_cmp[rn] = {"bureau_sums": mine, "publisher_france_entiere": pubt, "candidate_votes_bureau": {x: float(np.nansum(V[x])) for x in nm},
                      "candidate_votes_publisher": {x: surname_votes(x, k) for x in nm}}
    dep_cmp = {}
    for rn, key, V, one, nm in (("round1", "Départements T1", V1, o1, n1), ("round2", "Départements T2", V2, o2, n2)):
        pub = {}
        for r in wb[key][1:]:
            if r and r[0] not in (None, "") and H.isnum(r[2]):
                votes = {}
                for b in range(13, len(r) - 3, 6):
                    if isinstance(r[b + 1], str) and H.isnum(r[b + 3]):
                        votes[H.fold(r[b + 1])] = float(r[b + 3])
                pub[H.code(r[0])] = dict(ins=float(r[2]), vot=float(r[5]), exp=float(r[10]), votes=votes)
        od = one.dep.map(lambda x: H.code(DEPMAP.get(x, x)))
        mine = one.groupby(od)[["ins", "vot", "exp"]].sum()
        mv = V.groupby(od.to_numpy()).sum()
        only_pub = sorted(set(pub) - set(mine.index))
        only_bur = sorted(set(mine.index) - set(pub))
        bad = {"registered": 0, "voters": 0, "valid": 0, "candidate_cells": 0}
        where = []
        cells = 0
        for dp in sorted(set(pub) & set(mine.index)):
            p, m = pub[dp], mine.loc[dp]
            for lab_, a_, b_ in (("registered", p["ins"], m.ins), ("voters", p["vot"], m.vot), ("valid", p["exp"], m.exp)):
                if a_ != b_:
                    bad[lab_] += 1
                    where.append(f"{dp} {lab_}: publisher {a_:.0f}, bureau sum {b_:.0f}")
            for x in nm:
                cells += 1
                if p["votes"].get(H.fold(x)) != mv.loc[dp, x]:
                    bad["candidate_cells"] += 1
                    where.append(f"{dp} {x}: publisher {p['votes'].get(H.fold(x))}, bureau sum {mv.loc[dp, x]:.0f}")
        dep_cmp[rn] = {"departments_in_publisher_sheet": len(pub), "departments_in_bureau_file": int(len(mine)), "in_publisher_not_in_bureau_file": only_pub,
                       "in_bureau_file_not_in_publisher": only_bur, "departments_compared": len(set(pub) & set(mine.index)), "differences": bad,
                       "difference_details": where[:40], "candidate_cells_compared": cells,
                       "publisher_sheet_sums": {"registered": float(sum(p["ins"] for p in pub.values())), "voters": float(sum(p["vot"] for p in pub.values())),
                                                "valid": float(sum(p["exp"] for p in pub.values()))}}
    facts = {"rows_in_file": int(nall), "rows_round1": r1, "rows_round2": r2, "polls_matched": n, "unmatched_round1": int(len(V1) - n), "unmatched_round2": int(len(V2) - n),
             "rows_dropped_as_totals": 0,
             "round1_all_rows": {"registered": float(o1.ins.sum()), "voters": float(o1.vot.sum()), "valid": float(o1.exp.sum()), "blank_and_invalid": float((o1.vot - o1.exp).sum())},
             "round2_all_rows": {"registered": float(o2.ins.sum()), "voters": float(o2.vot.sum()), "valid": float(o2.exp.sum()), "blank_and_invalid": float((o2.vot - o2.exp).sum())},
             "round1_polls_where_candidate_votes_differ_from_valid": int((V1.sum(axis=1).to_numpy() != o1.exp.to_numpy()).sum()),
             "round2_polls_where_candidate_votes_differ_from_valid": int((V2.sum(axis=1).to_numpy() != o2.exp.to_numpy()).sum()),
             "blank_vote_cells": int(t.voix.isna().sum()), "comparison_france_entiere_sheet": fe_cmp, "comparison_department_sheets": dep_cmp,
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"round1": {"registered": o1.loc[both].ins.to_numpy(float), "voters": o1.loc[both].vot.to_numpy(float)},
                        "round2": {"registered": o2.loc[both].ins.to_numpy(float), "voters": o2.loc[both].vot.to_numpy(float)}},
            "name": arg, "tested_on": "France, president, 21 April and 5 May 2002, by bureau de vote", "kind": "rounds", "ids": ids,
            "muni": [k.rsplit("|", 1)[0] for k in ids], "grp": list(grp), "style": ["all"] * n,
            "contests": {"round2": {"opts": fin, "V": B.to_numpy(float), "ref": "round1"}, "round1": {"opts": list(n1), "V": A.to_numpy(float), "ref": None}}, "facts": facts}
