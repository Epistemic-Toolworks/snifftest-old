"""France, European Parliament election of 25 May 2014, Ministere de l'Interieur results by bureau de vote (data.gouv.fr, dataset
"Elections europeennes 2014 - Resultats par bureaux de vote", file ER14_BVOT.txt, 108.2 MB as published, stored gzip-compressed as
ER14_BVOT.txt.gz). arg: "fr-nat-2014-05-25". The totals workbook euro-2014-resultats-c.xlsx (dataset "Elections europeennes 2014 -
Resultats", the final figures proclaimed by the national commission) is in the folder.

File: latin-1, ';' separated, CRLF, a block of "--" comment lines (the field list) that is skipped, then 13 fields, LONG layout (one row per
bureau per list, no total rows): 1 round, 2 department code, 3 commune code, 4 commune name, 5 bureau code, 6 registered, 7 voters, 8 valid
(Exprimes), 9 list's filing number, 10 head-of-list surname, 11 first name, 12 nuance (party-group code), 13 votes. The file gives no blank and
no invalid counts (voters minus valid only) and NO column for the European constituency. The vote is held in 8 European constituencies
(Nord-Ouest, Ouest, Est, Sud-Ouest, Sud-Est, Massif central-Centre, Ile-de-France, Outre-mer), each with its own lists; the constituency of
a bureau is found by matching the set of (nuance, head-of-list name) on its rows to the same set on a row of the publisher's constituency
sheet (asserted: every bureau matches exactly one constituency and no two constituencies have the same set).
A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the file holds no total or subtotal row; every row has department, commune and bureau codes; the reader asserts that a poll has each
list once and the same registered, voters and valid on all its rows). The publisher marks no row void. Options (kind races: the lists differ
between the 8 constituencies, as candidates differ between constituencies in fr_leg_bv.py): one column per nuance, in order of first
appearance in the file. Within one constituency a nuance carried by two or more lists there (LDIV, LDVD...) or a blank nuance is not a column
for that constituency: those lists' votes are summed in "other candidates". A nuance with no list in the constituency is NaN there, not 0;
"other candidates" is NaN where none fell into it. Blank and invalid are not options. Ballot style = the European constituency (the
publisher's constituency code). Municipality = commune (department | commune code). Type of poll = no column in the file, so by department
code (this file writes the overseas areas 971.. 988 and the French abroad 99; they are read as the publisher's ZA.. ZX and ZZ): ZZ = "abroad", other codes beginning Z or 97 or 98 = "overseas", else "mainland"; a type with under 150 polls is "other types". Kind:
races. A row with a blank vote cell is kept (counted in facts.blank_vote_cells).
Totals: the publisher's workbook: sheet "Circo euro" (every constituency's registered, voters, valid and every list's votes joined on the head
of list's name) and sheet "Departements" (registered, voters, valid). Blank and invalid cannot be compared. facts carries the comparison
(VERIFY.txt)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _fr_older as H  # noqa: E402

# this file writes the overseas departments and collectivities as 971.. and 986.. and the French abroad as 99; the publisher's workbook writes them ZA..ZZ
DEPMAP = {"971": "ZA", "972": "ZB", "973": "ZC", "974": "ZD", "975": "ZS", "976": "ZM", "977": "ZX", "986": "ZW", "987": "ZP", "988": "ZN", "99": "ZZ"}
COLS = ["rnd", "dep", "com", "cname", "bv", "ins", "vot", "exp", "pan", "nom", "pre", "nuance", "voix"]


def read(root, arg="fr-nat-2014-05-25"):
    d = Path(root) / arg
    t, nall = H.read_long(H.path_of(d, "ER14_BVOT.txt"), COLS)
    assert set(t.rnd) == {"1"}
    for col in ("ins", "vot", "exp", "pan", "voix"):
        t[col] = pd.to_numeric(t[col], errors="coerce")
    t["nuance"] = t["nuance"].fillna("")
    t["id"] = t["dep"] + "|" + t["com"] + "|" + t["bv"]
    t["nmf"] = (t["nom"].fillna("") + t["pre"].fillna("")).map(H.fold)
    assert t["id"].notna().all() and t["pan"].notna().all()
    assert not t.duplicated(["id", "pan"]).any(), "a poll has the same list twice"
    g = t.groupby("id", sort=False)
    for col in ("ins", "vot", "exp"):
        assert (g[col].nunique(dropna=False) <= 1).all(), f"{col} differs between rows of one poll"
    one = t.drop_duplicates("id").set_index("id")
    ids = list(one.index)
    n = len(ids)
    t["i"] = pd.Series(np.arange(n), index=ids).reindex(t["id"]).to_numpy()
    wb = pd.read_excel(d / "euro-2014-resultats-c.xlsx", sheet_name=None, header=None)
    C = wb["Circo euro"]
    C = C[C[1].apply(H.isnum) & C[3].apply(H.isnum)].reset_index(drop=True)
    sigs = {}
    pub_rows = {}
    pubc = {}
    for _, r in C.iterrows():
        row = r.tolist()
        code = str(int(row[1]))
        bl = [(nu, H.fold(nm), v) for p, nu, nm, v in H.blocks(row, 17, 1)]
        pub_rows[code] = dict(registered=row[3], voters=row[6], valid=row[14])
        pubc[code] = {nm: v for nu, nm, v in bl}
        sg = "|".join(sorted(f"{nu}:{nm}" for nu, nm, v in bl))
        assert sg not in sigs, "two constituencies have the same lists"
        sigs[sg] = code
    sg_b = t.assign(s=lambda z: z.nuance + ":" + z.nmf).groupby("i").s.agg(lambda x: "|".join(sorted(x)))
    miss = set(sg_b.unique()) - set(sigs)
    assert not miss, ("a bureau's lists match no publisher constituency", list(miss)[:2])
    style = sg_b.map(sigs).reindex(range(n)).to_numpy()
    t["style"] = style[t["i"].to_numpy()]
    order, V = H.races_table(t, n)
    depz = one["dep"].map(lambda x: DEPMAP.get(x, x))
    grp = H.poll_type(depz)
    tot = dict(registered=one["ins"].to_numpy(float), voters=one["vot"].to_numpy(float), valid=one["exp"].to_numpy(float))
    pub = pd.DataFrame(pub_rows).T.astype(float)
    mine = pd.DataFrame(tot, index=style).groupby(level=0).sum()
    diff_c, where_c = H.compare(mine, pub, list(tot))
    my_l = t.groupby(["style", "nmf"]).voix.sum()
    bad = []
    cells = 0
    for code, vs in pubc.items():
        for nm, vv in vs.items():
            cells += 1
            m = my_l.get((code, nm), np.nan)
            if not (m == vv):
                bad.append(f"constituency {code} list of {nm}: publisher {vv:.0f}, bureau sum {m}")
    for (code, nm), m in my_l.items():
        if nm not in pubc[code]:
            cells += 1
            bad.append(f"constituency {code} list of {nm}: not in publisher sheet, bureau sum {m}")
    Dp = wb["Départements"]
    Dp = Dp[Dp[1].notna() & Dp[3].apply(H.isnum)].reset_index(drop=True)
    dpub = pd.DataFrame({"registered": Dp[3].astype(float).to_numpy(), "voters": Dp[6].astype(float).to_numpy(), "valid": Dp[14].astype(float).to_numpy()},
                        index=[H.code(x) for x in Dp[1]])
    md = pd.DataFrame(tot, index=[H.code(x) for x in depz]).groupby(level=0).sum()
    diff_d, where_d = H.compare(md, dpub, list(tot))
    byi = t.groupby("i").voix.sum().reindex(range(n)).to_numpy()
    facts = {"rows_in_file": int(nall), "polls": int(n), "rows_dropped_as_totals": 0, "ballot_styles": int(pd.Series(style).nunique()),
             "blank_vote_cells": int(t.voix.isna().sum()), **{a: float(np.nansum(v)) for a, v in tot.items()},
             "list_votes_sum": float(t.voix.sum()), "polls_where_list_votes_differ_from_valid": int((byi != tot["valid"]).sum()),
             "publisher_constituency_rows": int(len(pub)), "publisher_constituency_sums": {a: float(pub[a].sum()) for a in tot},
             "constituencies_where_bureau_sum_differs_from_publisher_row": diff_c, "constituency_difference_details": where_c,
             "list_cells_compared": int(cells), "list_cells_differing": int(len(bad)), "list_differences_first": bad[:20],
             "publisher_department_rows": int(len(dpub)), "publisher_department_sums": {a: float(dpub[a].sum()) for a in tot},
             "departments_where_bureau_sum_differs_from_publisher_row": diff_d, "department_difference_details": where_d,
             "votes_by_nuance_all_lists": {a: float(v) for a, v in t.groupby("nuance").voix.sum().items()},
             "types": {a: int(v) for a, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": one["ins"].to_numpy(float), "voters": one["vot"].to_numpy(float)}, "name": arg, "tested_on": "France, European Parliament election, 25 May 2014, by bureau de vote", "kind": "races", "ids": ids,
            "muni": [f"{a}|{b}" for a, b in zip(one["dep"], one["com"])], "grp": list(grp), "style": [str(s) for s in style],
            "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
