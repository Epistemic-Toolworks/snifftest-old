"""France, regional elections of 6 and 13 December 2015 and departmental elections of 22 and 29 March 2015, Ministere de
l'Interieur results by bureau de vote (data.gouv.fr, datasets "Elections regionales 2015 et des assemblees de Corse, de Guyane et de
Martinique - Resultats par bureaux de vote - Tour 1 / Tour 2" and "Elections departementales 2015 - Resultats par bureaux de vote").
arg picks the vote (the data folder's name; each ROUND is its own vote, with its own date folder, lists / binomes and table; a
second-round table holds only the bureaux of regions / cantons where a second round was held):
  "fr-reg-2015-12-06" regional round 1 (RG15_Bvot_T1.txt.gz;  totals workbook Reg_15_Resultats_T1_c.xlsx)
  "fr-reg-2015-12-13" regional round 2 (RG15_Bvot_T2.txt;     totals workbook Reg_15_Resultats_T2c.xlsx)
  "fr-dep-2015-03-22" departmental round 1 (DP15_Bvot_T1T2.txt.gz, rows with round 1; totals workbook Dep_15_Resultats_T1_c.xlsx)
  "fr-dep-2015-03-29" departmental round 2 (DP15_Bvot_T1T2.txt.gz, rows with round 2; totals workbook Dep_15_Resultats_T2_c.xlsx)
The big files were stored gzip-compressed (the regional round-1 file and the departmental file are over 30 MB as published); the
departmental file holds both rounds and is stored once in each of the two departmental folders. pandas reads the .gz directly.

Bureau files: latin-1, ';' separated, a header row, LONG layout: one row per bureau per list (regional) or per binome (departmental), no
total rows. REGIONAL (13 fields): round, department code, commune code (3 digits), commune name, bureau code, registered, voters, valid
(Exprimes), list number, head-of-list surname, first name, nuance, votes. DEPARTMENTAL (14 fields): round, department code, commune code,
commune name, bureau code, canton code (2 digits, repeats between departments), canton name, registered, voters, valid, panel number, the
pair's names, nuance, votes. The files give no blank and no invalid counts (voters minus valid only) and the regional file has NO region
column: the region of a bureau is found by matching the set of (nuance, head-of-list name) on its rows to the same set on a
row of the publisher's region sheet (the bureau file's list numbers are NOT the sheet's list numbers) (asserted: every bureau matches exactly one region and no two regions have the same set).

A poll = one bureau de vote = (department code | commune code | bureau code), the lowest unit the file publishes. Rows dropped: none as
totals (the files hold no total or subtotal row; every row has department, commune and bureau codes; the reader asserts that a poll has
each list once and the same registered, voters and valid on all its rows). The publisher marks no row void. Options (kind races, as
fr_2021.py reads the 2021 files): one column per nuance, in order of first appearance in the file. Within one ballot style a nuance
carried by two or more lists / binomes there, or a blank nuance, is not a column for that style: those votes are summed in "other
candidates". A nuance with no list in the style is NaN there, not 0; "other candidates" is NaN where none fell into it. Blank and invalid
are not options. Ballot style = the region (regional; the publisher's region code) or department | canton code (departmental).
Municipality = commune (department | commune code). Type of poll = no column in the file, so by department code: ZZ = "abroad", other
codes beginning Z or 97 or 98 = "overseas", else "mainland"; a type with under 150 polls is "other types". Kind: races. A bureau-file row
with a blank vote cell is kept (counted in facts.blank_vote_cells).

Totals: the publisher's own workbook of the same round. Regional: sheet "Regions" (every region's registered, voters, valid and every
list's votes, joined on the list number) and sheet "Departements" (registered, voters, valid). Departmental: sheet "Cantons" (registered,
voters, valid and every binome's votes joined on the pair's names) and sheet "Departements" (registered, voters, valid). Blank and invalid
cannot be compared (the bureau file has none). facts carries the comparison (VERIFY.txt)."""
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "fr-reg-2015-12-06": dict(k="reg", rnd="1", f="RG15_Bvot_T1.txt", x="Reg_15_Resultats_T1_c.xlsx", w=9, v=5, what="France, regional elections, first round 6 December 2015, by bureau de vote"),
    "fr-reg-2015-12-13": dict(k="reg", rnd="2", f="RG15_Bvot_T2.txt", x="Reg_15_Resultats_T2c.xlsx", w=10, v=6, what="France, regional elections, second round 13 December 2015, by bureau de vote"),
    "fr-dep-2015-03-22": dict(k="dep", rnd="1", f="DP15_Bvot_T1T2.txt", x="Dep_15_Resultats_T1_c.xlsx", what="France, departmental elections, first round 22 March 2015, by bureau de vote"),
    "fr-dep-2015-03-29": dict(k="dep", rnd="2", f="DP15_Bvot_T1T2.txt", x="Dep_15_Resultats_T2_c.xlsx", what="France, departmental elections, second round 29 March 2015, by bureau de vote"),
}


def _path(d, f):
    return d / f if (d / f).exists() else d / (f + ".gz")


def _num(x):
    return float(x) if isinstance(x, (int, float, np.integer, np.floating)) and x == x else np.nan


def _code(x):
    """department / canton code from a sheet or file: digits are zero-padded to two characters, anything else as text"""
    if isinstance(x, (int, float, np.integer, np.floating)):
        return str(int(x)).zfill(2)
    s = str(x).strip()
    return s.zfill(2) if s.isdigit() else s


def _fold(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def _isnum(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and x == x


def _blocks(row, start, namepos):
    """[(panel, nuance, folded head-of-list / pair names, votes)] from a region or canton sheet row. The blocks are not of one width (a
    column "Composition des Elus" or an "Elus" mark is present in some and not in others), so a block is found by its shape: a panel
    number followed by a text cell (the nuance); the votes are the first number after that, and the name is the text at position namepos
    among the texts in between (region sheet: abrege, etendu, head-of-list name = position 2; canton sheet: the pair's names = position 0)."""
    out = []
    j = start
    n = len(row)
    while j + 3 < n:
        if _isnum(row[j]) and isinstance(row[j + 1], str) and row[j + 1].strip():
            k = j + 2
            while k < n and not _isnum(row[k]):
                k += 1
            if k >= n:
                break
            names = [x for x in row[j + 2:k] if isinstance(x, str)]
            nom = names[namepos] if len(names) > namepos else ""
            out.append((int(row[j]), str(row[j + 1]).strip(), nom, float(row[k])))
            j = k + 3
        else:
            j += 1
    return out


def read(root, arg="fr-reg-2015-12-06"):
    c = CFG[arg]
    d = Path(root) / arg
    t = pd.read_csv(_path(d, c["f"]), sep=";", dtype=str, encoding="latin-1", keep_default_na=False, na_values=[""], low_memory=False)
    nrows_all = len(t)
    t = t[t["NUMTOUR"] == c["rnd"]].reset_index(drop=True)
    reg = c["k"] == "reg"
    if reg:
        t = t.rename(columns={"SUM(M.NBRINS)": "ins", "SUM(M.NBRVOT)": "vot", "SUM(M.NBREXP)": "exp", "NBRINS": "ins", "SUM(V.NBRVOIX)": "voix"})
        t = t.rename(columns={"NUMDEPCAND": "pan", "CODNUA": "nuance", "NOMPSN": "nom", "CODDPT": "dep", "CODSUBCOM": "com", "CODBURVOT": "bv"})
        t = t.rename(columns={"SUM(M.NBRVOT)": "vot"})
        t = t.rename(columns={"SUM(M.NBREXP)": "exp"})
    else:
        t = t.rename(columns={"NBRINS": "ins", "NBRVOT": "vot", "NBREXP": "exp", "NBRVOIX": "voix", "NUMDEPCAND": "pan", "CODNUA": "nuance",
                              "LIBLISEXT": "nom", "CODDPT": "dep", "CODSUBCOM": "com", "CODBURVOT": "bv", "CODCAN": "can"})
    if "SUM(M.NBRVOT)" in t.columns:
        t = t.rename(columns={"SUM(M.NBRVOT)": "vot"})
    for col in ("ins", "vot", "exp", "pan", "voix"):
        t[col] = pd.to_numeric(t[col], errors="coerce")
    t["nuance"] = t["nuance"].fillna("")
    t["id"] = t["dep"] + "|" + t["com"] + "|" + t["bv"]
    assert t["id"].notna().all() and t["pan"].notna().all()
    assert not t.duplicated(["id", "pan"]).any(), "a poll has the same list / binome twice"
    g = t.groupby("id", sort=False)
    for col in ("ins", "vot", "exp"):
        assert (g[col].nunique(dropna=False) <= 1).all(), f"{col} differs between rows of one poll"
    one = t.drop_duplicates("id").set_index("id")
    ids = list(one.index)
    n = len(ids)
    pos = pd.Series(np.arange(n), index=ids)
    t["i"] = pos.reindex(t["id"]).to_numpy()
    wb = pd.read_excel(d / c["x"], sheet_name=None, header=None)
    sheet = lambda name: wb[[k for k in wb if k.replace("é", "e").lower() == name.lower()][0]]
    # ---- ballot style of every bureau
    if reg:
        R = sheet("Regions")
        R = R[R[1].apply(lambda v: isinstance(v, (int, float, np.integer, np.floating)) and v == v)].reset_index(drop=True)
        assert len(R) == R[1].nunique()
        pub_reg = {}
        sigs = {}
        for _, r in R.iterrows():
            row = r.tolist()
            bl = [(p, nu, _fold(nm), v) for p, nu, nm, v in _blocks(row, 17, 2)]
            code = str(int(row[1]))
            pub_reg[code] = dict(ins=_num(row[3]), vot=_num(row[6]), exp=_num(row[14]), lists={nm: v for p, nu, nm, v in bl})
            sg = "|".join(sorted(f"{nu}:{nm}" for p, nu, nm, _ in bl))
            assert sg not in sigs, "two regions have the same lists"
            sigs[sg] = code
        t["nmf"] = (t["nom"].fillna("") + t["PREPSN"].fillna("")).map(_fold)
        sg_b = t.assign(s=lambda z: z.nuance + ":" + z.nmf).groupby("i").s.agg(lambda x: "|".join(sorted(x)))
        miss = set(sg_b.unique()) - set(sigs)
        assert not miss, ("a bureau's lists match no publisher region", list(miss)[:2])
        style = sg_b.map(sigs).reindex(range(n)).to_numpy()
    else:
        style = (one["dep"] + "|" + one["can"]).to_numpy()
        assert pd.notna(style).all()
    t["style"] = style[t["i"].to_numpy()]
    # ---- options
    cand = t.drop_duplicates(["style", "pan", "nuance", "nom"])
    cnt = cand.groupby(["style", "nuance"]).size().rename("c")
    L = t.join(cnt, on=["style", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = [v for v in L.sort_values("i", kind="stable").lab.drop_duplicates() if v != "other candidates"] + ["other candidates"]
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    V = P.to_numpy(float)
    dd = one["dep"].to_numpy().astype(str)
    grp = np.where(dd == "ZZ", "abroad", np.where(pd.Series(dd).str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    grp = np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)
    tot = dict(registered=one["ins"].to_numpy(float), voters=one["vot"].to_numpy(float), valid=one["exp"].to_numpy(float))
    mine = pd.DataFrame(tot, index=style).groupby(level=0).sum()
    # ---- publisher's style table
    where_c = []
    cells = 0
    bad_cells = []
    if reg:
        pub = pd.DataFrame({k: {a: v[b] for a, v in pub_reg.items()} for k, b in (("registered", "ins"), ("voters", "vot"), ("valid", "exp"))})
        my_l = t.groupby(["style", "nmf"]).voix.sum()
        for code, v in pub_reg.items():
            for nm, vv in v["lists"].items():
                cells += 1
                m = my_l.get((code, nm), np.nan)
                if not (m == vv):
                    bad_cells.append(f"region {code} list of {nm}: publisher {vv}, bureau sum {m}")
        for (code, nm), m in my_l.items():
            if nm not in pub_reg[code]["lists"]:
                cells += 1
                bad_cells.append(f"region {code} list of {nm}: not in publisher sheet, bureau sum {m}")
        unit = "regions"
    else:
        C = sheet("Cantons")
        C = C[C[1].notna() & C[3].notna()].reset_index(drop=True)
        C = C[C[1].apply(lambda v: not isinstance(v, str) or v.strip().upper().startswith(("Z", "2A", "2B")) or v.strip().isdigit())]
        rows = {}
        pubc = {}
        for _, r in C.iterrows():
            row = r.tolist()
            if not isinstance(row[5], (int, float, np.integer, np.floating)):
                continue  # a header row
            key = _code(row[1]) + "|" + _code(row[3])
            assert key not in rows, ("canton twice in the publisher sheet", key)
            rows[key] = dict(registered=_num(row[5]), voters=_num(row[8]), valid=_num(row[16]))
            pubc[key] = {_fold(nm): v for p, nu, nm, v in _blocks(row, 19, 0)}
        pub = pd.DataFrame(rows).T
        pub.index.name = None
        t["nmf"] = t["nom"].fillna("").map(_fold)
        my_l = t.assign(style=lambda z: z["dep"] + "|" + z["can"]).groupby(["style", "nmf"]).voix.sum()
        mine.index = [str(a.split("|")[0]).zfill(2) + "|" + _code(a.split("|")[1]) for a in mine.index]
        mine = mine.groupby(level=0).sum()
        my_l.index = pd.MultiIndex.from_tuples([(a.split("|")[0].zfill(2) + "|" + _code(a.split("|")[1]), p) for a, p in my_l.index])
        assert my_l.index.is_unique, "two binomes with the same names in one canton"
        for key, vs in pubc.items():
            for p, vv in vs.items():
                cells += 1
                m = my_l.get((key, p), np.nan)
                if not (m == vv):
                    bad_cells.append(f"canton {key} binome {p}: publisher {vv}, bureau sum {m}")
        for (key, p), m in my_l.items():
            if p not in pubc.get(key, {}):
                cells += 1
                bad_cells.append(f"canton {key} binome {p}: not in publisher sheet, bureau sum {m}")
        unit = "cantons"
    cmp = mine.join(pub, rsuffix="_pub", how="outer")
    diff_c = {a: int((cmp[a].fillna(-1) != cmp[a + "_pub"].fillna(-1)).sum()) for a in tot}
    for ix, r in cmp.iterrows():
        for a in tot:
            if not (r[a] == r[a + "_pub"]):
                where_c.append(f"{ix} {a}: publisher {r[a + '_pub']}, bureau sum {r[a]}")
    # ---- department sheet: registered, voters, valid
    Dp = sheet("Departements")
    Dp = Dp[Dp[1].notna() & Dp[3].apply(lambda v: isinstance(v, (int, float, np.integer, np.floating)) and v == v)].reset_index(drop=True)
    pd_ = pd.DataFrame({"registered": Dp[3].astype(float).to_numpy(), "voters": Dp[6].astype(float).to_numpy(), "valid": Dp[14].astype(float).to_numpy()},
                       index=[_code(x) for x in Dp[1]])
    md = pd.DataFrame(tot, index=[_code(x) for x in dd]).groupby(level=0).sum()
    cd = md.join(pd_, rsuffix="_pub", how="outer")
    diff_d = {a: int((cd[a].fillna(-1) != cd[a + "_pub"].fillna(-1)).sum()) for a in tot}
    where_d = [f"{ix} {a}: publisher {r[a + '_pub']}, bureau sum {r[a]}" for ix, r in cd.iterrows() for a in tot if not (r[a] == r[a + "_pub"])]
    byi = L.groupby("i").voix.sum().reindex(range(n)).to_numpy()
    facts = {"rows_in_file": int(nrows_all), "rows_of_this_round": int(len(t)), "polls": int(n), "rows_dropped_as_totals": 0, "ballot_styles": int(pd.Series(style).nunique()),
             "blank_vote_cells": int(t.voix.isna().sum()), **{a: float(np.nansum(v)) for a, v in tot.items()},
             "list_or_binome_votes_sum": float(t.voix.sum()),
             "polls_where_list_votes_differ_from_valid": int((byi != tot["valid"]).sum()),
             f"publisher_{unit}_rows": int(len(pub)), "publisher_style_sums": {a: float(np.nansum(pub[a])) for a in tot},
             f"{unit}_where_bureau_sum_differs_from_publisher_row": diff_c, "style_difference_details": where_c[:40],
             "style_list_cells_compared": int(cells), "style_list_cells_differing": int(len(bad_cells)), "style_list_differences_first": bad_cells[:20],
             "publisher_department_rows": int(len(pd_)), "publisher_department_sums": {a: float(np.nansum(pd_[a])) for a in tot},
             "departments_where_bureau_sum_differs_from_publisher_row": diff_d, "department_difference_details": where_d[:40],
             "votes_by_nuance_all_lists": {a: float(v) for a, v in t.groupby("nuance").voix.sum().items()},
             "types": {a: int(v) for a, v in pd.Series(grp).value_counts().items()}}
    return {"turnout": {"registered": one["ins"].to_numpy(float), "voters": one["vot"].to_numpy(float)}, "name": arg, "tested_on": c["what"], "kind": "races", "ids": ids, "muni": [f"{a}|{b}" for a, b in zip(one["dep"], one["com"])], "grp": list(grp),
            "style": [str(s) for s in style], "contests": {"races": {"opts": order, "V": V, "ref": None}}, "facts": facts}
