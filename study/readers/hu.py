"""Hungary, National Assembly (Országgyűlés), polling-station minutes from the National Election Office (NVI).
arg: "hu-nat-2022-04-03" (the folder name).
Kind: two_votes. Contests `list_vote` (national party list; the 12 national-minority lists are also valid list votes)
and `constituency_vote` (single-member constituency, OEVK); each is the other's `ref`.

Files read (zip "A2022_orszaggyulesi_valasztas_jogeros_eredmenyei.zip", the NVI's "100% processed, legally valid results"):
  Listás_szavazás_szkjkv.xlsx   polling-station minutes, list vote   (rows: F = station header, T = one list's votes)
  Egyéni_szavazás_szkjkv.xlsx   polling-station minutes, constituency (rows: F = header, T = one candidate's votes)
  Levélben_leadott_szavazatok_számlálási_jkv.xlsx   the postal list vote, counted at one national place
  Egyéni_szavazás_erjkv.xlsx, Országos_listás_eredmény.xlsx   the constituency and national totals (used only for `facts`)

A poll: one polling station (szavazókör), key SZAVAZÓKÖR_AZON without its last letter (county + settlement + station
numbers). The F row of each station carries the electors, turnout and valid and invalid counts; T rows carry the votes.
Rows dropped: none are totals. (The OEVK and national files are separate files and are not read as polls.) A station
is in both files (10,243 each), the same ids. The postal count (one row, list vote only, 267,834 valid votes) is a
poll of its own: id "mail-248152", type and style "mail", municipality "mail"; its constituency vote is NaN (postal
voters have no constituency vote). It is the only poll of its style.
Options: a list vote's options are the six national party lists and, at stations that have them, the national-minority
lists (a station without the row has NaN: not on that ballot). The constituency vote's options are the party labels that
also stand a list (the T row's SZERVEZET), a candidate's party label being the organisation named on the row (joint
candidates carry the joint list's name, the same text as the list). Candidates of any other organisation, and
independents ("Független jelölt"), are summed in `other candidates`. A party with no candidate in a constituency has NaN
there (the file has no row), not 0. Options that exist on no ballot of a contest are left out of that contest (minority
lists are not on the constituency ballot; `other candidates` is not on the list ballot).
Municipality: the settlement (county code + settlement number, which also separates the Budapest districts).
Ballot style: the single-member constituency (county code + "-" + OEVK number), 106 of them; "mail" for the postal count.
Type of poll: the files have no column for it, so under rule 5 the type is the style, and a style under 150 polls
is written "other types": every constituency but a few has under 150 stations, so most polls carry "other types"
(this makes the "every type inside one style" line of _try.py print False).
ref: each contest's ref is the other. facts holds the sums compared with the NVI's national and constituency totals."""
import io
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

FILES = {"hu-nat-2022-04-03": ("hu-nat-2022-04-03/A2022_orszaggyulesi_valasztas_jogeros_eredmenyei.zip",
                               "Hungary, National Assembly, 3 April 2022, by polling station (list and constituency vote)")}


def _sheet(z, names, key, which=0):
    wb = openpyxl.load_workbook(io.BytesIO(z.read(names[key])), read_only=True)
    rows = list(wb.worksheets[which].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=rows[0])


def _wide(d, label, opts_order=None):
    """T rows -> station x label table (NaN where the station has no such row), plus the F-row header table."""
    k = d["SZAVAZÓKÖR_AZON"].str[-1]
    f = d[k == "F"].copy()
    t = d[k == "T"].copy()
    f["id"] = f["SZAVAZÓKÖR_AZON"].str[:-1]
    t["id"] = t["SZAVAZÓKÖR_AZON"].str[:-1]
    return f.set_index("id"), t


def read(root, arg="hu-nat-2022-04-03"):
    zp, what = FILES[arg]
    z = zipfile.ZipFile(Path(root) / zp)
    names = {n.encode("cp437").decode("cp852"): n for n in z.namelist()}  # the zip stores names in the DOS code page
    L = _sheet(z, names, "Listás_szavazás_szkjkv.xlsx")
    E = _sheet(z, names, "Egyéni_szavazás_szkjkv.xlsx")
    M = _sheet(z, names, "Levélben_leadott_szavazatok_számlálási_jkv.xlsx")
    fl, tl = _wide(L, "LISTA")
    fe, te = _wide(E, "SZERVEZET")
    assert set(fl.index) == set(fe.index), "list and constituency files do not hold the same stations"
    ids = list(fl.index)  # file order (county, settlement, station)
    # list vote
    lw = tl.pivot_table(index="id", columns="LISTA", values="SZAVAZAT", aggfunc="sum").reindex(ids)
    order = list(dict.fromkeys(tl["LISTA"]))  # file order
    party = [o for o in order if (tl.loc[tl["LISTA"] == o, "LISTA_TÍPUS"] == " ").all()]
    mino = [o for o in order if o not in party]
    lw = lw[party + mino]
    # constituency vote: label = organisation if it also stands a list, else "other candidates"
    te = te.copy()
    te["lab"] = np.where(te["SZERVEZET"].isin(party), te["SZERVEZET"], "other candidates")
    ew = te.pivot_table(index="id", columns="lab", values="SZAVAZAT", aggfunc="sum").reindex(ids)
    ew = ew[[c for c in party if c in ew.columns] + (["other candidates"] if "other candidates" in ew.columns else [])]
    # postal count
    mrow = M[M["JKV_AZONOSÍTÓ"].notna() & M["LISTA"].isna()].iloc[0]
    mv = M[M["LISTA"].notna()].set_index("LISTA")["SZAVAZAT"]
    mail_l = np.array([float(mv[p]) if p in mv.index else np.nan for p in lw.columns])
    mail_e = np.full(ew.shape[1], np.nan)
    VL = np.vstack([lw.values.astype(float), mail_l])
    VE = np.vstack([ew.values.astype(float), mail_e])
    h = fl.loc[ids]
    style = list((h["MEGYEKÓD"] + "-" + h["OEVK"]).values) + ["mail"]
    muni = list((h["MEGYEKÓD"] + h["TELEPÜLÉS_SORSZÁM"]).values) + ["mail"]
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    ids_out = ids + [f"mail-{int(mrow['JKV_AZONOSÍTÓ'])}"]
    # facts: the publisher's totals
    o = _sheet(z, names, "Országos_listás_eredmény.xlsx")
    nat_valid = float(o["ÉRVÉNYES"].iloc[0])
    natp = o.dropna(subset=["PÁRT_LISTA"]).set_index("PÁRT_LISTA")["PÁRT_LISTA_SZAVAZAT"]
    natn = o.dropna(subset=["NEMZ_LISTA"]).set_index("NEMZ_LISTA")["NEMZ_LISTA_SZAVAZAT"]
    ls = pd.Series(np.nansum(VL, axis=0), index=lw.columns)
    d_list = {c: float(ls[c] - (natp[c] if c in natp.index else natn[c])) for c in lw.columns}
    er = _sheet(z, names, "Egyéni_szavazás_erjkv.xlsx")
    erF = er[er["TIPUS"] == "F"]
    erT = er[er["TIPUS"] == "T"]
    # constituency valid per OEVK: sum of stations vs the constituency minutes
    sv = fe["ÉRVÉNYES"].groupby(fe["MEGYEKÓD"] + "-" + fe["OEVK"]).sum()
    ov = erF.set_index(erF["MEGYEKÓD"] + "-" + erF["OEVK"])["ÉRVÉNYES"]
    n_oevk_diff = int((sv.reindex(ov.index) != ov).sum())
    # constituency party votes per OEVK (all organisations, by name) vs the station sums
    te_o = te[["id", "SZERVEZET", "SZAVAZAT"]].merge(fe[["MEGYEKÓD", "OEVK"]], left_on="id", right_index=True, how="left")
    sp = te_o.groupby([te_o["MEGYEKÓD"] + "-" + te_o["OEVK"], "SZERVEZET"])["SZAVAZAT"].sum()
    op = erT[["JKV_AZONOSÍTÓ", "SZERVEZET", "SZAVAZAT"]].merge(erF[["JKV_AZONOSÍTÓ", "MEGYEKÓD", "OEVK"]], on="JKV_AZONOSÍTÓ")
    op = op.groupby([op["MEGYEKÓD"] + "-" + op["OEVK"], "SZERVEZET"])["SZAVAZAT"].sum()
    n_cand_diff = int((sp.reindex(op.index).fillna(-1) != op).sum() + len(set(sp.index) - set(op.index)))
    facts = {
        "stations": len(ids), "polls": len(ids_out), "rows_in_list_file": int(len(L)), "rows_in_constituency_file": int(len(E)),
        "rows_dropped": "none (F header rows are read as the station's counts, T rows as votes; no total rows in these two files)",
        "list_valid_stations": float(fl["ÉRVÉNYES"].sum()), "list_valid_mail": float(mrow["ÉRVÉNYES"]),
        "list_valid_total": float(fl["ÉRVÉNYES"].sum() + mrow["ÉRVÉNYES"]), "list_valid_NVI_national": nat_valid,
        "list_votes_sum_vs_NVI_by_list_difference": d_list,
        "constituency_valid_stations": float(fe["ÉRVÉNYES"].sum()), "constituency_valid_NVI": float(erF["ÉRVÉNYES"].sum()),
        "constituencies_whose_valid_total_differs_from_NVI": n_oevk_diff, "constituency_x_organisation_cells_differing_from_NVI": n_cand_diff,
        "oevk_polls_over_150": int((cnt >= 150).sum()), "styles": int(cnt.shape[0]),
    }
    def _tn(d, c):
        return pd.to_numeric(d.loc[ids, c], errors="coerce").to_numpy(float)
    tn = {"list_vote": {"registered": np.append(_tn(fl, "VÁLASZTÓPOLGÁR"), pd.to_numeric(mrow["VÁLASZTÓPOLGÁR"], errors="coerce")),
                        "voters": np.append(_tn(fl, "MEGJELENTEK"), pd.to_numeric(mrow["ÉRVÉNYES_SZAVAZÁSI_IRATOK"], errors="coerce"))},
          "constituency_vote": {"registered": np.append(_tn(fe, "VÁLASZTÓPOLGÁR"), np.nan), "voters": np.append(_tn(fe, "MEGJELENTEK"), np.nan)}}
    return {"turnout": tn, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids_out, "muni": muni, "grp": grp, "style": style,
            "contests": {"list_vote": {"opts": list(lw.columns), "V": VL, "ref": "constituency_vote"},
                         "constituency_vote": {"opts": list(ew.columns), "V": VE, "ref": "list_vote"}},
            "facts": facts}
