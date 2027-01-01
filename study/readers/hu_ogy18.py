"""Hungary, National Assembly (Orszaggyules) election of 8 April 2018, polling-station minutes from the National Election Office (NVI).
arg: "hu-nat-2018-04-08" (the folder name). Same layout as hu.py (2022) but the files are semicolon csv inside the inner archive 2018_parlamenti.zip
(the NVI's archive of results 1990-2024: valasztasi_eredmenyek_1990-2024.zip on static.valasztas.hu; the inner archive was taken out of it unchanged).
Kind: two_votes. Contests `list_vote` (national party list; the national-minority lists are also valid list votes) and `constituency_vote`
(single-member constituency, OEVK); each is the other's `ref`.
Files read (names stored in the DOS code page cp852):
  Listás_szavazás_szkjkv_teljes_nemz.csv  list vote by station incl. the nationality lists (rows: F = station header, T = one list's votes; 10,285 stations)
  Egyéni_szavazás_szkjkv.csv              constituency vote by station (F header, T one candidate)
  Levélben_szavazás_jkv.csv               the postal list vote, counted at one national place (one header row, then one row per list)
  Egyéni_szavazás_erjkv.csv, Orsz_listás_erjkv1.csv  the publisher's constituency and national totals (used only for `facts`)
  (Listás_szavazás_szkjkv.csv, the same without the nationality lists, is not read.)
A poll: one polling station, key SZAVAZÓKÖR_AZON without its last letter. The F row carries electors, turnout, valid and invalid counts, T rows the votes.
Rows dropped: none are totals (the totals are separate files). A station is in both files, the same ids. The postal count is a poll of its own: id
"mail-<minutes id>", type and style "mail", municipality "mail"; its constituency vote is NaN. It is the only poll of its style.
Options: list vote = the party lists then the nationality lists present (a station without the row has NaN: not on that ballot). Constituency vote = the party labels
that also stand a list (the T row's SZERVEZET), others and independents summed in `other candidates`; a party with no candidate in a constituency is NaN there.
Municipality: county code + settlement number. Ballot style: constituency (county code-OEVK); "mail" for the postal count. Type of poll: no column in the files,
so the type is the style (README rule 5). Constituencies under 150 stations are NOT pooled into "other types": that would put one type inside 100+ styles, which rule 5 forbids and _try.py flags.
A blank numeric cell is read as NaN and counted in facts.
Totals: the publisher's Egyéni_szavazás_erjkv.csv (106 constituency minutes) and Orsz_listás_erjkv1.csv (national list result). facts holds the differences."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"hu-nat-2018-04-08": ("hu-nat-2018-04-08/2018_parlamenti.zip",
                               "Hungary, National Assembly, 8 April 2018, by polling station (list and constituency vote)")}


def _csv(z, names, key):
    d = pd.read_csv(io.BytesIO(z.read(names[key])), sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)
    d.columns = [c.strip() for c in d.columns]
    return d


def _num(s):
    return pd.to_numeric(s.replace("", np.nan).str.strip(), errors="raise")


def read(root, arg="hu-nat-2018-04-08"):
    zp, what = FILES[arg]
    z = zipfile.ZipFile(Path(root) / zp)
    names = {i.filename.encode("cp437").decode("cp852").split("/")[-1]: i for i in z.infolist()}
    names = {k: v for k, v in names.items() if k}
    L = _csv(z, names, "Listás_szavazás_szkjkv_teljes_nemz.csv")
    E = _csv(z, names, "Egyéni_szavazás_szkjkv.csv")
    M = _csv(z, names, "Levélben_szavazás_jkv.csv")
    blank = {"list": 0, "constituency": 0}

    def split(d, which):
        k = d["SZAVAZÓKÖR_AZON"].str[-1]
        f = d[k == "F"].copy(); t = d[k == "T"].copy()
        f["id"] = f["SZAVAZÓKÖR_AZON"].str[:-1]; t["id"] = t["SZAVAZÓKÖR_AZON"].str[:-1]
        for c in ("VÁLASZTÓPOLGÁR", "MEGJELENTEK", "ÉRVÉNYTELEN", "ÉRVÉNYES"):
            f[c] = _num(f[c])
        blank[which] += int(t["SZAVAZAT"].eq("").sum())
        t["SZAVAZAT"] = _num(t["SZAVAZAT"])
        return f.set_index("id"), t
    fl, tl = split(L, "list"); fe, te = split(E, "constituency")
    assert fl.index.is_unique and fe.index.is_unique
    assert set(fl.index) == set(fe.index), "list and constituency files do not hold the same stations"
    ids = list(fl.index)
    lw = tl.pivot_table(index="id", columns="LISTA", values="SZAVAZAT", aggfunc="sum", dropna=False).reindex(ids)
    order = list(dict.fromkeys(tl["LISTA"]))
    party = [o for o in order if (tl.loc[tl["LISTA"] == o, "LISTA_TÍPUS"].str.strip() == "").all()]
    mino = [o for o in order if o not in party]
    lw = lw[party + mino]
    te["lab"] = np.where(te["SZERVEZET"].isin(party), te["SZERVEZET"], "other candidates")
    ew = te.pivot_table(index="id", columns="lab", values="SZAVAZAT", aggfunc="sum").reindex(ids)
    ew = ew[[c for c in party if c in ew.columns] + (["other candidates"] if "other candidates" in ew.columns else [])]
    mh = M[M["LISTA"] == ""].iloc[0]
    mv = M[M["LISTA"] != ""].set_index("LISTA")["SZAVAZAT"].astype(float)
    mail_l = np.array([float(mv[p]) if p in mv.index else np.nan for p in lw.columns])
    VL = np.vstack([lw.values.astype(float), mail_l])
    VE = np.vstack([ew.values.astype(float), np.full(ew.shape[1], np.nan)])
    h = fl.loc[ids]
    style = list((h["MEGYEKÓD"] + "-" + h["OEVK"]).values) + ["mail"]
    muni = list((h["MEGYEKÓD"] + h["TELEPÜLÉS_SORSZÁM"]).values) + ["mail"]
    cnt = pd.Series(style).value_counts()
    grp = list(style)
    ids_out = ids + [f"mail-{mh['JKV_AZONOSÍTÓ']}"]
    # totals
    n1 = _csv(z, names, "Orsz_listás_erjkv1.csv")
    nat_valid = float(n1["ÉRVÉNYES"].replace("", np.nan).dropna().iloc[0])
    pl = n1[n1["PÁRT_LISTA"] != ""].set_index("PÁRT_LISTA")["PÁRT_LISTA_SZAVAZAT"].astype(float)
    nl = n1[n1["NEMZ_LISTA"] != ""].set_index("NEMZ_LISTA")["NEMZ_LISTA_SZAVAZAT"].astype(float)
    ls = pd.Series(np.nansum(VL, axis=0), index=lw.columns)
    d_list = {c: float(ls[c] - (pl[c] if c in pl.index else nl[c])) for c in lw.columns if c in pl.index or c in nl.index}
    missing = [c for c in lw.columns if c not in pl.index and c not in nl.index]
    er = _csv(z, names, "Egyéni_szavazás_erjkv.csv")
    erF = er[er["TIPUS"] == "F"].copy(); erT = er[er["TIPUS"] == "T"].copy()
    erF["ÉRVÉNYES"] = _num(erF["ÉRVÉNYES"]); erT["SZAVAZAT"] = _num(erT["SZAVAZAT"])
    sv = fe["ÉRVÉNYES"].groupby(fe["MEGYEKÓD"] + "-" + fe["OEVK"]).sum()
    ov = erF.set_index(erF["MEGYEKÓD"] + "-" + erF["OEVK"])["ÉRVÉNYES"]
    n_oevk_diff = int((sv.reindex(ov.index) != ov).sum())
    te_o = te[["id", "SZERVEZET", "SZAVAZAT"]].merge(fe[["MEGYEKÓD", "OEVK"]], left_on="id", right_index=True, how="left")
    sp = te_o.groupby([te_o["MEGYEKÓD"] + "-" + te_o["OEVK"], "SZERVEZET"])["SZAVAZAT"].sum()
    op = erT[["JKV_AZONOSÍTÓ", "SZERVEZET", "SZAVAZAT"]].merge(erF[["JKV_AZONOSÍTÓ", "MEGYEKÓD", "OEVK"]], on="JKV_AZONOSÍTÓ")
    op = op.groupby([op["MEGYEKÓD"] + "-" + op["OEVK"], "SZERVEZET"])["SZAVAZAT"].sum()
    n_cand_diff = int((sp.reindex(op.index).fillna(-1) != op).sum() + len(set(sp.index) - set(op.index)))
    facts = {
        "stations": len(ids), "polls": len(ids_out), "rows_in_list_file": int(len(L)), "rows_in_constituency_file": int(len(E)),
        "rows_dropped": "none (F header rows are read as the station's counts, T rows as votes; no total rows in these files)",
        "blank_vote_cells": blank,
        "list_valid_stations": float(fl["ÉRVÉNYES"].sum()), "list_valid_mail": float(_num(pd.Series([mh["ÉRVÉNYES"]])).iloc[0]),
        "list_valid_NVI_national": nat_valid,
        "list_votes_sum_vs_NVI_by_list_difference": d_list, "lists_in_file_not_in_NVI_national": missing,
        "constituency_valid_stations": float(fe["ÉRVÉNYES"].sum()), "constituency_valid_NVI": float(erF["ÉRVÉNYES"].sum()),
        "constituencies_whose_valid_total_differs_from_NVI": n_oevk_diff, "constituency_x_organisation_cells_differing_from_NVI": n_cand_diff,
        "oevk_polls_over_150": int((cnt >= 150).sum()), "styles": int(cnt.shape[0]),
    }
    def _tn(d, c):
        return _num(d.loc[ids, c].astype(str)).to_numpy(float)
    # voters = MEGJELENTEK (voters who appeared at the station); URNÁBAN_LEVŐ equals valid + invalid at every station, so it is not used. Postal: valid voting documents
    tn = {"list_vote": {"registered": np.append(_tn(fl, "VÁLASZTÓPOLGÁR"), pd.to_numeric(mh["VÁLASZTÓPOLGÁR"], errors="coerce")),
                        "voters": np.append(_tn(fl, "MEGJELENTEK"), pd.to_numeric(mh["ÉRVÉNYES_SZAVAZÁSI_IRATOK"], errors="coerce"))},
          "constituency_vote": {"registered": np.append(_tn(fe, "VÁLASZTÓPOLGÁR"), np.nan), "voters": np.append(_tn(fe, "MEGJELENTEK"), np.nan)}}
    return {"turnout": tn, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids_out, "muni": muni, "grp": grp, "style": style,
            "contests": {"list_vote": {"opts": list(lw.columns), "V": VL, "ref": "constituency_vote"},
                         "constituency_vote": {"opts": list(ew.columns), "V": VE, "ref": "list_vote"}},
            "facts": facts}
