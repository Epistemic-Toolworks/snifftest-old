"""France, presidential elections of 2012 and 2007 (two rounds), Ministere de l'Interieur results by bureau de vote
(data.gouv.fr, datasets "Election presidentielle 2012 / 2007 - Resultats par bureaux de vote"). arg: the vote's folder name,
"fr-nat-2012-04-22" (file PR12_Bvot_T1T2.txt) or "fr-nat-2007-04-22" (PR07_Bvot_T1T2.txt); both rounds are in that one file.

File: latin-1, ';' separated, CRLF, LONG layout: one row per bureau per candidate, no total rows. 2012: no header, 15 fields: 1 round
(1 or 2), 2 department code, 3 commune code, 4 commune name, 5 and 6 two 2-digit codes the file does not name, 7 bureau code,
8 registered, 9 voters, 10 valid (Exprimes), 11 panel number, 12 surname, 13 first name, 14 short label, 15 votes. 2007: a block
of "--" comment lines (the field list) that is skipped, then 13 fields: round, department code, commune code, commune name, bureau
code, registered, voters, valid, panel number, surname, first name, short label, votes. The file gives no separate count of blank
and invalid ballots: only voters minus valid (blank and invalid together).
A poll = one bureau = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the file holds none; the reader asserts that every poll has one row per candidate of its round and that registered, voters
and valid are the same on all of a poll's rows); polls present in only one round would be dropped (counted in facts; none).
The publisher marks no row void. Options = the candidates, by surname, in panel-number order; contest round1 = all candidates
(ref None); round2 = the two finalists (ref round1), named as in round 1. Municipality = commune (department | commune code).
Ballot style = "all". Type of poll = no column in the file, so by department code: ZZ (Francais etablis hors de France) = "abroad",
other Z* codes (overseas) = "overseas", all others "mainland"; a type with under 150 polls would be "other types".
Kind: rounds. Totals: the publisher's own workbook of the same election (PR12_resultats_572124.xls / PR07_resultats_572120.xls:
France entiere, regions, departments, constituencies, cantons; read with _xls.py) — facts compares the bureau sums with its
France-entiere sheet and with its department sheets (registered, voters, valid, every candidate's votes, round by round);
departments or overseas areas the workbook has and the bureau file lacks are listed there."""
import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _xls  # noqa: E402

CFG = {
    "fr-nat-2012-04-22": dict(f="PR12_Bvot_T1T2.txt", x="PR12_resultats_572124.xls", what="France, president, 22 April and 6 May 2012, by bureau de vote",
                              cols=["rnd", "dep", "com", "cname", "c5", "c6", "bv", "ins", "vot", "exp", "pan", "nom", "pre", "sh", "voix"]),
    "fr-nat-2007-04-22": dict(f="PR07_Bvot_T1T2.txt", x="PR07_resultats_572120.xls", what="France, president, 22 April and 6 May 2007, by bureau de vote",
                              cols=["rnd", "dep", "com", "cname", "bv", "ins", "vot", "exp", "pan", "nom", "pre", "sh", "voix"]),
}


def _n(x):
    if x is None or x == "":
        return np.nan
    if isinstance(x, (int, float)):
        return float(x)
    return float(str(x).replace("\xa0", "").replace(" ", "").replace(",", "."))


def _dep(x):
    return str(int(x)).zfill(2) if isinstance(x, (int, float)) else str(x).strip()


def _round(t):
    t = t.copy()
    for c in ("ins", "vot", "exp", "pan", "voix"):
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["id"] = t.dep + "|" + t.com + "|" + t.bv
    g = t.groupby("id", sort=False)
    for c in ("ins", "vot", "exp"):
        assert (g[c].nunique() <= 1).all(), f"{c} differs between rows of one poll"
    names = t.drop_duplicates("nom").sort_values("pan").nom.tolist()
    assert len(names) == t.nom.nunique() and t.groupby("nom").pan.nunique().max() == 1
    assert not t.duplicated(["id", "nom"]).any(), "a poll has the same candidate twice"
    sz = g.size()
    assert (sz == len(names)).all(), "a poll lacks a candidate row"
    V = t.pivot(index="id", columns="nom", values="voix").reindex(index=t.id.drop_duplicates(), columns=names)
    one = t.drop_duplicates("id").set_index("id").reindex(V.index)
    return V, one, names, len(t)


def read(root, arg="fr-nat-2012-04-22"):
    c = CFG[arg]
    d = Path(root) / arg
    lines = [l for l in open(d / c["f"], encoding="latin-1", newline="") if not l.startswith("--") and l.strip()]
    t = pd.read_csv(io.StringIO("".join(lines)), sep=";", header=None, dtype=str, keep_default_na=False, na_values=[""])
    t.columns = c["cols"]
    assert set(t.rnd) == {"1", "2"}
    V1, o1, n1, r1 = _round(t[t.rnd == "1"])
    V2, o2, n2, r2 = _round(t[t.rnd == "2"])
    both = V1.index.intersection(V2.index)
    both = V1.index[V1.index.isin(both)]
    fin = [x for x in n2 if x in n1]
    assert len(fin) == len(n2), "a finalist is not a round-1 candidate"
    A, B = V1.loc[both], V2.loc[both, fin]
    ids = list(both)
    n = len(ids)
    dep = o1.loc[both].dep.to_numpy().astype(str)
    grp = np.where(dep == "ZZ", "abroad", np.where(np.char.startswith(dep, "Z"), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    # the publisher's own workbook
    wb = _xls.sheets(d / c["x"])
    fe = wb[[k for k in wb if k.startswith("France")][0]]
    lab = {str(r[0]).strip(): r for r in fe if r and r[0] is not None}
    fe_tot = {}
    for rn, col in (("round1", 1), ("round2", 5)):
        fe_tot[rn] = {k: _n(lab[k][col]) for k in ("Inscrits", "Votants", "Exprimés") if k in lab}
    cand = {}
    for r in fe:
        if len(r) > 10 and r[9] and str(r[9]).strip() not in ("Candidat",):
            cand[str(r[9]).strip()] = (_n(r[10]), _n(r[14]) if len(r) > 14 else np.nan)
    def surname_votes(name, k):
        hit = [v for s, v in cand.items() if name.upper() in s.upper().replace("É", "E") or name.upper().replace("É", "E") in s.upper().replace("É", "E")]
        return hit[0][k] if len(hit) == 1 else np.nan
    fe_cmp = {"round1": {}, "round2": {}}
    for rn, V, one, nm, k in (("round1", V1, o1, n1, 0), ("round2", V2, o2, n2, 1)):
        mine = {"Inscrits": float(one.ins.sum()), "Votants": float(one.vot.sum()), "Exprimés": float(one.exp.sum())}
        fe_cmp[rn] = {"bureau_sums": mine, "publisher_france_entiere": fe_tot[rn],
                      "candidate_votes_bureau": {x: float(np.nansum(V[x])) for x in nm},
                      "candidate_votes_publisher": {x: surname_votes(x, k) for x in nm}}
    # department sheets: five totals and every candidate's votes
    dep_cmp = {}
    for rn, key, V, one, nm in (("round1", "Départements T1", V1, o1, n1), ("round2", "Départements T2", V2, o2, n2)):
        rows = wb[key]
        pub = {}
        for r in rows[1:]:
            if r and r[0] is not None and r[1] is not None:
                votes = {}
                for b in range(13, len(r) - 3, 6):
                    if r[b + 1] not in (None, ""):
                        votes[str(r[b + 1]).strip()] = _n(r[b + 3])
                pub[_dep(r[0])] = dict(ins=_n(r[2]), vot=_n(r[5]), exp=_n(r[10]), votes=votes)
        mine = one.groupby("dep")[["ins", "vot", "exp"]].sum()
        mv = V.groupby(one.dep).sum()
        only_pub = sorted(set(pub) - set(mine.index))
        only_bur = sorted(set(mine.index) - set(pub))
        bad = {"registered": 0, "voters": 0, "valid": 0, "candidate_cells": 0}
        where = []
        cells = 0
        for dp in sorted(set(pub) & set(mine.index)):
            p, m = pub[dp], mine.loc[dp]
            bad["registered"] += int(p["ins"] != m.ins); bad["voters"] += int(p["vot"] != m.vot); bad["valid"] += int(p["exp"] != m.exp)
            for lab_, a_, b_ in (("registered", p["ins"], m.ins), ("voters", p["vot"], m.vot), ("valid", p["exp"], m.exp)):
                if a_ != b_:
                    where.append(f"{dp} {lab_}: publisher {a_:.0f}, bureau sum {b_:.0f}")
            for x in nm:
                cells += 1
                bad["candidate_cells"] += int(p["votes"].get(x) != mv.loc[dp, x])
        dep_cmp[rn] = {"departments_in_publisher_sheet": len(pub), "departments_in_bureau_file": int(len(mine)), "in_publisher_not_in_bureau_file": only_pub,
                       "in_bureau_file_not_in_publisher": only_bur, "departments_compared": len(set(pub) & set(mine.index)), "differences": bad, "difference_details": where,
                       "candidate_cells_compared": cells, "publisher_sheet_sums": {"registered": float(sum(p["ins"] for p in pub.values())),
                       "voters": float(sum(p["vot"] for p in pub.values())), "valid": float(sum(p["exp"] for p in pub.values()))}}
    facts = {"rows_round1": r1, "rows_round2": r2, "polls_matched": n, "unmatched_round1": int(len(V1) - n), "unmatched_round2": int(len(V2) - n),
             "rows_dropped_as_totals": 0, "round1_all_rows": {"registered": float(o1.ins.sum()), "voters": float(o1.vot.sum()), "valid": float(o1.exp.sum()),
                                                            "blank_and_invalid": float((o1.vot - o1.exp).sum())},
             "round2_all_rows": {"registered": float(o2.ins.sum()), "voters": float(o2.vot.sum()), "valid": float(o2.exp.sum()), "blank_and_invalid": float((o2.vot - o2.exp).sum())},
             "round1_polls_where_candidate_votes_differ_from_valid": int((V1.sum(axis=1).to_numpy() != o1.exp.to_numpy()).sum()),
             "round2_polls_where_candidate_votes_differ_from_valid": int((V2.sum(axis=1).to_numpy() != o2.exp.to_numpy()).sum()),
             "comparison_france_entiere_sheet": fe_cmp, "comparison_department_sheets": dep_cmp,
             "types": {k: int(v) for k, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"round1": {"registered": o1.loc[both].ins.to_numpy(float), "voters": o1.loc[both].vot.to_numpy(float)},
                        "round2": {"registered": o2.loc[both].ins.to_numpy(float), "voters": o2.loc[both].vot.to_numpy(float)}},
            "name": arg, "tested_on": c["what"], "kind": "rounds", "ids": ids, "muni": [k.rsplit("|", 1)[0] for k in ids], "grp": list(grp),
            "style": ["all"] * n, "contests": {"round2": {"opts": fin, "V": B.to_numpy(float), "ref": "round1"},
                                                "round1": {"opts": list(n1), "V": A.to_numpy(float), "ref": None}}, "facts": facts}
