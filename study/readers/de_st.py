"""Germany, Sachsen-Anhalt, Landtag election of 6 September 2026, results by Wahlbezirk, Statistisches Landesamt Sachsen-Anhalt. arg: "de-st-2026-09-06".
File Ergebnisse_WBZ_LT_2026.csv (utf-8, ';', quoted; one row per Wahlbezirk, column Wahllokal U = Urnen-, B = Briefwahllokal; field list in DSB_WBZ_LT_2026.pdf),
totals Ergebnisse_Land_RKR_WKR_LT_2026.csv (row Satzart "LAN" with blank Wahllokal = the Land, both kinds of Wahllokal together; the U and B rows are its parts). Kind two_votes: first_vote (columns D.., a candidate per party in each of the Wahlkreise; D21.EB =
Einzelbewerber, one option) and second_vote (F.., state list). Not options: A.Wahlberechtigte, B.Waehler, C/E Ungueltige, D/F Gueltige. Blank cell = NaN. A party with 0 votes at every
poll of a Wahlkreis is NaN there (first vote; the file does not say who stood); 0 everywhere is NaN (second vote). Poll = row; id = Wahlkreis|Gemeindeschluessel|Wahlbezirk
(+ "#n" if repeated). Rows dropped: none (no total rows in the file). Municipality: Gemeindeschluessel. Style "all"; type = Wahllokal (U/B).
facts compare the sums of the polls with the Land row for every party and for voters and valid votes."""
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-st-2026-09-06"


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    t = pd.read_csv(d / "Ergebnisse_WBZ_LT_2026.csv", sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)
    L = pd.read_csv(d / "Ergebnisse_Land_RKR_WKR_LT_2026.csv", sep=";", dtype=str, encoding="utf-8-sig", keep_default_na=False)
    land = L[(L["Satzart"] == "LAN") & (L["Wahllokal"] == "")].iloc[0]
    num = lambda cs: t[cs].replace("", np.nan).apply(pd.to_numeric, errors="raise").values.astype(float)
    dc = [c for c in t.columns if c[:1] == "D" and c[1:3].isdigit() and c[3:4] == "."]
    fc = [c for c in t.columns if c[:1] == "F" and c[1:3].isdigit() and c[3:4] == "."]
    nm = lambda c: c.split(".", 1)[1]
    E = num(dc); Z = num(fc)
    assert (E[~np.isnan(E)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    ev = num(["D.Gültige.Erststimmen"])[:, 0]; zv = num(["F.Gültige.Zweitstimmen"])[:, 0]; bw = num(["B.Wähler"])[:, 0]
    key = t["Wahlkreisnummer"] + "|" + t["Gemeindeschlüssel"] + "|" + t["Wahlbezirk"]
    occ = key.groupby(key, sort=False).cumcount().values
    ids = [k + (f"#{o + 1}" if o else "") for k, o in zip(key, occ)]
    n = len(t)
    opts = list(dict.fromkeys([nm(c) for c in dc] + [nm(c) for c in fc]))
    V1 = np.full((n, len(opts)), np.nan); V2 = V1.copy()
    for j, c in enumerate(dc): V1[:, opts.index(nm(c))] = E[:, j]
    for j, c in enumerate(fc): V2[:, opts.index(nm(c))] = Z[:, j]
    wk = t["Wahlkreisnummer"].values
    V1 = np.where(pd.DataFrame(V1).groupby(wk).transform("sum", min_count=1).values == 0, np.nan, V1)
    V2 = np.where(np.nansum(V2, axis=0)[None, :] == 0, np.nan, V2)
    differ = {}
    for c, M in list(zip(dc, E.T)) + list(zip(fc, Z.T)):
        dv = float(np.nansum(M)) - float(land[c] or 0)
        if dv: differ[c] = dv
    for c, M in (("A.Wahlberechtigte", num(["A.Wahlberechtigte"])[:, 0]), ("B.Wähler", bw), ("D.Gültige.Erststimmen", ev), ("F.Gültige.Zweitstimmen", zv)):
        dv = float(np.nansum(M)) - float(land[c] or 0)
        if dv: differ[c] = dv
    facts = {"polls": n, "dropped_rows": 0, "repeated_keys_suffixed": int((occ > 0).sum()), "types": t["Wahllokal"].value_counts().to_dict(), "wahlkreise": int(len(set(wk))),
             "cells_party_vs_Gueltige_differ": {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())},
             "valid_first_sum": float(np.nansum(ev)), "valid_second_sum": float(np.nansum(zv)), "official_land_valid": [float(land["D.Gültige.Erststimmen"]), float(land["F.Gültige.Zweitstimmen"])],
             "columns_compared_with_Land_row": len(dc) + len(fc) + 4, "differ_from_Land_row": differ, "official_source": "Ergebnisse_Land_RKR_WKR_LT_2026.csv row LAN"}
    reg = num(["A.Wahlberechtigte"])[:, 0]; reg = np.where(reg == 0, np.nan, reg)  # blank or 0 = no figure
    return {"turnout": {"registered": reg, "voters": bw.copy()}, "name": arg, "tested_on": "Germany, Sachsen-Anhalt Landtag, 6 September 2026, by polling district", "kind": "two_votes", "ids": ids, "muni": list(t["Gemeindeschlüssel"]),
            "grp": list(t["Wahllokal"]), "style": ["all"] * n, "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
