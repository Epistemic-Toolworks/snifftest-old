"""France, legislative elections of 10 and 17 June 2012, Ministere de l'Interieur results by bureau de vote (data.gouv.fr, dataset
"Elections legislatives 2012 - Resultats par bureaux de vote", file LG12_Bvot_T1T2.txt). arg picks the vote (the data folder's name; each
ROUND is its own vote, with its own date folder, candidates and table; a second-round table holds only the bureaux of constituencies where a
second round was held):
  "fr-nat-2012-06-10" first round, "fr-nat-2012-06-17" second round.
The file (61.6 MB as published) was stored gzip-compressed (LG12_Bvot_T1T2.txt.gz) and holds both rounds; it is stored once in each of the
two folders; totals workbook LG12_resultats_572077.xls (dataset "Elections legislatives 2012 - Resultats", regions, departments,
constituencies, cantons, elected) is in both folders.

File: latin-1, ';' separated, CRLF, a block of "--" comment lines (the field list) that is skipped, then 15 fields, LONG layout (one row per
bureau per candidate, no total rows): 1 round, 2 department code, 3 commune code, 4 commune name, 5 constituency number (2 digits), 6 canton
number, 7 bureau code, 8 registered, 9 voters, 10 valid (Exprimes), 11 candidate's filing number, 12 surname, 13 first name, 14 nuance (party-
group code), 15 votes. The file gives no blank and no invalid counts (voters minus valid only).
A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the file holds no total or subtotal row; every row has department, commune and bureau codes; the reader asserts that a poll has each
candidate once and the same registered, voters and valid on all its rows). The publisher marks no row void. Options (kind races, as
fr_leg_bv.py reads the 2017 and 2022 files): one column per nuance, in order of first appearance in the file. Within one constituency a
nuance carried by two or more candidates there (DVG, DVD, DIV...) or a blank nuance is not a column for that constituency: those candidates'
votes are summed in "other candidates". A nuance with no candidate in the constituency is NaN there, not 0; "other candidates" is NaN where
none fell into it. Blank and invalid are not options. Ballot style = department | constituency number. Municipality = commune (department |
commune code). Type of poll = no column in the file, so by department code: ZZ = "abroad", other codes beginning Z or 97 or 98 =
"overseas", else "mainland"; a type with under 150 polls is "other types". Kind: races. A row with a blank vote cell is kept (counted in
facts.blank_vote_cells).
Totals: the publisher's workbook of the same round: sheet "Circo leg T1" / "Circo leg T2" (every constituency's registered, voters, valid and
every candidate's votes joined on surname + first name) and sheet "Departements T1" / "Departements T2" (registered, voters, valid). Blank and
invalid cannot be compared. facts carries the comparison (VERIFY.txt)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _fr_older as H  # noqa: E402
import _xls  # noqa: E402

CFG = {
    "fr-nat-2012-06-10": dict(rnd="1", sh="T1", what="France, legislative, first round 10 June 2012, by bureau de vote"),
    "fr-nat-2012-06-17": dict(rnd="2", sh="T2", what="France, legislative, second round 17 June 2012, by bureau de vote"),
}
COLS = ["rnd", "dep", "com", "cname", "circ", "can", "bv", "ins", "vot", "exp", "pan", "nom", "pre", "nuance", "voix"]


def read(root, arg="fr-nat-2012-06-10"):
    c = CFG[arg]
    d = Path(root) / arg
    t, nall = H.read_long(H.path_of(d, "LG12_Bvot_T1T2.txt"), COLS)
    assert set(t.rnd) == {"1", "2"}
    t = t[t.rnd == c["rnd"]].reset_index(drop=True)
    for col in ("ins", "vot", "exp", "pan", "voix"):
        t[col] = pd.to_numeric(t[col], errors="coerce")
    t["nuance"] = t["nuance"].fillna("")
    t["id"] = t["dep"] + "|" + t["com"] + "|" + t["bv"]
    t["nmf"] = (t["nom"].fillna("") + t["pre"].fillna("")).map(H.fold)
    assert t["id"].notna().all()
    assert not t.duplicated(["id", "nmf"]).any(), "a poll has the same candidate twice"
    g = t.groupby("id", sort=False)
    for col in ("ins", "vot", "exp"):
        assert (g[col].nunique(dropna=False) <= 1).all(), f"{col} differs between rows of one poll"
    one = t.drop_duplicates("id").set_index("id")
    ids = list(one.index)
    n = len(ids)
    t["i"] = pd.Series(np.arange(n), index=ids).reindex(t["id"]).to_numpy()
    style = (one["dep"] + "|" + one["circ"]).to_numpy()
    t["style"] = style[t["i"].to_numpy()]
    order, V = H.races_table(t, n)
    grp = H.poll_type(one["dep"])
    tot = dict(registered=one["ins"].to_numpy(float), voters=one["vot"].to_numpy(float), valid=one["exp"].to_numpy(float))
    # publisher: constituency sheet
    wb = _xls.sheets(d / "LG12_resultats_572077.xls")
    rows = {}
    pubc = {}
    for r in wb["Circo leg " + c["sh"]][1:]:
        if r and H.isnum(r[2]) and H.isnum(r[4]):
            key = H.code(r[0]) + "|" + H.code(r[2])
            assert key not in rows
            rows[key] = dict(registered=r[4], voters=r[7], valid=r[12])
            pubc[key] = {}
            for b in range(15, len(r) - 6, 7):
                if isinstance(r[b + 1], str) and H.isnum(r[b + 4]):
                    pubc[key][H.fold(str(r[b + 1]) + str(r[b + 2]))] = float(r[b + 4])
    pub = pd.DataFrame(rows).T.astype(float)
    mine = pd.DataFrame(tot, index=style).groupby(level=0).sum()
    diff_c, where_c = H.compare(mine, pub, list(tot))
    my_l = t.groupby(["style", "nmf"]).voix.sum()
    bad = []
    cells = 0
    for key, vs in pubc.items():
        for nm, vv in vs.items():
            cells += 1
            m = my_l.get((key, nm), np.nan)
            if not (m == vv):
                bad.append(f"constituency {key} {nm}: publisher {vv:.0f}, bureau sum {m}")
    for (key, nm), m in my_l.items():
        if nm not in pubc.get(key, {}):
            cells += 1
            bad.append(f"constituency {key} {nm}: not in publisher sheet, bureau sum {m}")
    # publisher: department sheet
    dp = {}
    for r in wb["Départements " + c["sh"]][1:]:
        if r and r[0] not in (None, "") and H.isnum(r[2]):
            dp[H.code(r[0])] = dict(registered=r[2], voters=r[5], valid=r[10])
    dpub = pd.DataFrame(dp).T.astype(float)
    md = pd.DataFrame(tot, index=[H.code(x) for x in one["dep"]]).groupby(level=0).sum()
    diff_d, where_d = H.compare(md, dpub, list(tot))
    byi = t.groupby("i").voix.sum().reindex(range(n)).to_numpy()
    facts = {"rows_in_file_both_rounds": int(nall), "rows_of_this_round": int(len(t)), "polls": int(n), "rows_dropped_as_totals": 0, "ballot_styles": int(pd.Series(style).nunique()),
             "blank_vote_cells": int(t.voix.isna().sum()), **{a: float(np.nansum(v)) for a, v in tot.items()},
             "candidate_votes_sum": float(t.voix.sum()), "polls_where_candidate_votes_differ_from_valid": int((byi != tot["valid"]).sum()),
             "publisher_constituency_rows": int(len(pub)), "publisher_constituency_sums": {a: float(pub[a].sum()) for a in tot},
             "constituencies_where_bureau_sum_differs_from_publisher_row": diff_c, "constituency_difference_details": where_c,
             "candidate_cells_compared": int(cells), "candidate_cells_differing": int(len(bad)), "candidate_differences_first": bad[:20],
             "publisher_department_rows": int(len(dpub)), "publisher_department_sums": {a: float(dpub[a].sum()) for a in tot},
             "departments_where_bureau_sum_differs_from_publisher_row": diff_d, "department_difference_details": where_d,
             "votes_by_nuance_all_candidates": {a: float(v) for a, v in t.groupby("nuance").voix.sum().items()},
             "types": {a: int(v) for a, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": one["ins"].to_numpy(float), "voters": one["vot"].to_numpy(float)}, "name": arg, "tested_on": c["what"], "kind": "races", "ids": ids, "muni": [f"{a}|{b}" for a, b in zip(one["dep"], one["com"])], "grp": list(grp),
            "style": [str(s) for s in style], "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
