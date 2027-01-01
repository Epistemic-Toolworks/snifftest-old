"""Germany, Rheinland-Pfalz (Rhineland-Palatinate), Landtag election of 22 March 2026, results by Stimmbezirk (polling district),
Landeswahlleiter Rheinland-Pfalz. arg: "de-rp-2026-03-22" (the only one).
File: LW_2026_Endergebnis_Stimmbezirksebene.xlsx (one sheet; the publisher also offers the same table as csv, but its csv writes the
13-digit keys in scientific notation, 4,52334E+12, so the xlsx is the file used; the csv was not kept).
Kind: two_votes. Contests "first_vote" (Wahlkreisstimme: a candidate in each of the 52 Wahlkreise, named by party) and "second_vote"
(Landesstimme: the party's state list), each the other's ref. Options = the party columns as the file names them (same order in both votes).
The two independent candidates (Bastian Ruhl, Yunus Emre) have a column in the first vote only and are summed into one option
"Einzelbewerber" (README rule 6, races: candidates with no party are summed in "other candidates"); their second-vote columns are empty or zero
(checked). Not options: A, A1, A2, A3 (Wahlberechtigte), B, B1 (Waehler), Wahlbeteiligung, ungueltige and gueltige Stimmen, every "Prozent" column.
Rows. The file is a hierarchy; its column "Stimmbezirkskennzeichen" says the level: LD (Land), BZ, WK (Wahlkreis), KS, LK, VG, VF, TK, TS, ST, GD (Gemeinde) are
totals of areas rows DROPPED (the sums of SB rows equal them, see facts); SB = Stimmbezirk = THE POLL (4,046 with GUW "U" Urnenwahl, 705 with "W"
Wahlschein/Briefwahl). Of the SB rows, 59 have a filled "Zusammenlegung Abgabe Identifikationsschluessel" (district merged into another: Grund
PARAGRAPH_10_3_LWAHLG or PARAGRAPH_57_2_LWO) and no vote numbers (blank): these are DROPPED (their votes are counted in the district that took them,
column "Zusammenlegung Aufnahme"; 41 such receiving rows stay). Counted in facts.
Poll id = Identifikationsschluessel (the Gemeinde's 13-digit code)|Stimmbezirk-Id|GUW; unique. Municipality: the Identifikationsschluessel.
Wahlkreis of a row = its first 3 digits (the WK rows carry the codes 101...; checked against the file's order). Ballot style: "all" (one Land list); type of
poll: the file's own column GUW (U / W). A BLANK party cell in the file means the party was not on that ballot and is NaN here (first vote: blank for whole Wahlkreise, counted in facts; second vote: no list for Team Todenhoefer, Die PARTEI, and the two independents); a blank in any other column is an error (checked: none). A party on the ballot with no votes is 0.
Totals: the file's own row LD (Rheinland-Pfalz) and its Wahlkreis rows; facts compares the sum of the polls with the LD row for every column read, and each Wahlkreis's sum
with its WK row."""
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-rp-2026-03-22"
INDEP = ["Bastian Ruhl", "Yunus Emre"]


def read(root, arg=FOLDER):
    f = Path(root) / FOLDER / "LW_2026_Endergebnis_Stimmbezirksebene.xlsx"
    d = pd.read_excel(f, header=2, dtype=object)
    d.columns = [" ".join(str(c).split()) for c in d.columns]
    cols = list(d.columns)
    kz = d["Stimmbezirks- kennzeichen"].astype(str).str.strip()
    guw = d["GUW (Gesamt, Urnenwahl, Wahlschein/Briefwahl)"].astype(str).str.strip()
    i1 = cols.index("gültige Wahlkreis- stimmen Prozent") + 1
    i2 = cols.index("gültige Landesstimmen Prozent") + 1
    first = [c for c in cols[i1:i1 + 40] if not c.startswith("Unnamed") and not c.endswith(" Prozent")]
    first = [c for c in first if c in cols[i1:cols.index("ungültige Landesstimmen")]]
    second_raw = [c for c in cols[i2:i2 + 40] if not c.startswith("Unnamed") and " Prozent" not in c]
    assert [c + ".1" for c in first] == second_raw, (first, second_raw)
    num = lambda df, cs: df[cs].apply(pd.to_numeric, errors="raise").values.astype(float)
    sb = (kz == "SB").values
    abgabe = d["Zusammenlegung Abgabe Identifikationsschlüssel"].notna().values
    facts = {"rows_in_file": len(d), "rows_by_level": kz.value_counts().to_dict(), "total_rows_dropped": int((~sb).sum()),
             "sb_rows": int(sb.sum()), "sb_rows_merged_into_another_district_dropped": int((sb & abgabe).sum()),
             "sb_rows_receiving_merged_district_kept": int((sb & d["Zusammenlegung Aufnahme"].notna().values).sum())}
    keep = sb & ~abgabe
    p = d[keep].reset_index(drop=True)
    # a BLANK party cell means the party was not on that ballot (the publisher's file; NaN here). Blank in any other column is an error.
    E = num(p, first); Z = num(p, second_raw)
    assert (E[~np.isnan(E)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    ind = [first.index(c) for c in INDEP]
    assert np.isnan(Z[:, ind]).all(), "independent has second-vote cells"
    ev = num(p, ["gültige Wahlkreis- stimmen"])[:, 0]; zv = num(p, ["gültige Landesstimmen"])[:, 0]
    bw = num(p, ["B"])[:, 0]
    EB = np.where(np.isnan(E[:, ind]).all(axis=1), np.nan, np.nansum(E[:, ind], axis=1))
    party_idx = [j for j in range(len(first)) if j not in ind]
    pn = [first[j] for j in party_idx]
    facts["rows_where_party_cells_differ_from_gueltige"] = {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())}
    facts["rows_with_no_voters_kept"] = int((bw == 0).sum())
    ident = p["Identifikationsschlüssel"].astype(str).str.strip().values
    sid = p["Stimm bezirk-Id"].astype(str).str.strip().values
    ids = [f"{a}|{b}|{g}" for a, b, g in zip(ident, sid, guw[keep].values)]
    assert len(set(ids)) == len(ids)
    wk = np.array([s[:3] for s in ident])
    opts = pn + ["Einzelbewerber"]
    V1 = np.column_stack([E[:, party_idx], EB]); V2 = np.column_stack([Z[:, party_idx], np.full(len(p), np.nan)])
    blank_part = pd.DataFrame(np.isnan(V1)).groupby(wk).agg(["all", "any"])
    facts["wahlkreis_party_cells_blank_for_only_part_of_the_wahlkreis"] = int(sum(blank_part[(j, "any")].ne(blank_part[(j, "all")]).sum() for j in range(V1.shape[1])))
    facts.update({"polls": len(p), "wahlkreise": int(len(set(wk))), "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()),
                  "independents_summed": INDEP})
    # totals: the LD row and the WK rows of the same file
    ld = d[kz == "LD"].iloc[0]
    cmp = {"source": "row LD (Rheinland-Pfalz) of the same file", "differ": {}}
    for nm, M, cs in (("first", E, first), ("second", Z, second_raw)):
        for j, c in enumerate(cs):
            dv = float(np.nansum(M[:, j])) - float(0 if pd.isna(ld[c]) else ld[c])
            if dv: cmp["differ"][f"{nm}:{c}"] = dv
    for c, mine in (("gültige Wahlkreis- stimmen", ev), ("gültige Landesstimmen", zv), ("B", bw)):
        dv = float(mine.sum()) - float(ld[c])
        if dv: cmp["differ"][c] = dv
    wkrows = d[kz == "WK"]
    wbad = 0
    for _, r in wkrows.iterrows():
        sel = wk == str(r["Identifikationsschlüssel"])[:3]
        for c in first + ["gültige Wahlkreis- stimmen"]:
            if float(np.nansum(p.loc[sel, c].astype(float))) != float(0 if pd.isna(r[c]) else r[c]): wbad += 1
    cmp["wahlkreis_rows"] = int(len(wkrows)); cmp["wahlkreis_row_columns_differing"] = wbad
    cmp["voters_B_file_vs_LD"] = [float(bw.sum()), float(ld["B"])]
    facts["official_totals_compare"] = cmp
    reg = num(p, ["A"])[:, 0]; reg = np.where(reg == 0, np.nan, reg)  # A = Wahlberechtigte; 0 = no figure
    return {"turnout": {"registered": reg, "voters": bw.copy()}, "name": arg, "tested_on": "Germany, Rheinland-Pfalz Landtag, 22 March 2026, by polling district (Stimmbezirk)", "kind": "two_votes", "ids": ids,
            "muni": list(ident), "grp": list(guw[keep].values), "style": ["all"] * len(p), "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
