"""Germany, Rheinland-Pfalz (Rhineland-Palatinate), Landtag elections of 13 March 2016 and 14 March 2021, results by Stimmbezirk (polling district),
Statistisches Landesamt Rheinland-Pfalz for the Landeswahlleiter. arg: "de-rp-2016-03-13" or "de-rp-2021-03-14".
File (each vote): LW2016_Endgueltiges_Ergebnis.xlsx / LW2021_Endgueltiges_Ergebnis.xlsx ("Endgueltiges Ergebnis"; a workbook of eight sheets by area level).
Sheet read: "nur Stimmbezirke" (Ergebnisse in den Stimmbezirken: header rows 4-7, then one row per Stimmbezirk); sheet "Landesergebnis" is the publisher's state result.
Kind: two_votes. Contests "first_vote" (Wahlkreisstimme: a candidate in each Wahlkreis, named by party) and "second_vote" (Landesstimme: the party's state list),
each the other's ref. Options = the party columns as the file names them (row 5 of the header), first-vote order, then parties only in the second vote. The percent
columns (no label in row 5) and A, A1-A3, B, B1, C, D, E, F (Stimmberechtigte, Waehler, ungueltig, gueltig) are not options. Single candidates without a party (2016:
"Pestemer"; 2021: "Dr. Moritz", "SIGGI waehlen", who have no second-vote column) are summed into one option "Einzelbewerber" (README rule 6, races); other
parties that have a first-vote column only (2016 "Friedenskaempfer"; 2021 "Basisdemokratie") stay as options of the first vote.
Poll = one row of the sheet with a 13-digit Id.-Schluessel. Rows dropped: the row "Landesergebnis Rheinland-Pfalz" (key 0, the state total) and the blank rows (counted
in facts). No row is marked void or merged in this file. Poll id = Id.-Schluessel|Stimmbezirk|Wahl-art (checked unique). Municipality: the Id.-Schluessel (the Gemeinde's
key). Ballot style: "all" (one Land list, as the 2026 reader de_rp.py). Type of poll: the file's own column Wahl-art (U Urnenwahl, W Wahlschein/Briefwahl, G both counted
together in one district); a type with under 150 polls is "other types". Wahlkreis of a row = the first 3 digits of the key (checked against the Wahlkreis sheet: 51
Wahlkreise in 2016, 52 in 2021).
A BLANK party cell means the party was not on that ballot and is NaN (first vote: blank for whole Wahlkreise); a blank in any other column is an error (checked, none).
A party on the ballot with no votes is 0. Totals: the file's own state row in the same sheet, compared with the sum of the polls for every column read
(facts["official_land_compare"]), plus the voters and valid votes in the sheet "Landesergebnis". The sheet text "4824 / 4824" on the Landesergebnis sheet is the
publisher's count of Stimmbezirke; facts gives the number read."""
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {"de-rp-2016-03-13": ("LW2016_Endgueltiges_Ergebnis.xlsx", ["Pestemer"]),
       "de-rp-2021-03-14": ("LW2021_Endgueltiges_Ergebnis.xlsx", ["Dr. Moritz", "SIGGI wählen"])}
N = lambda s: " ".join(str(s).split())


def read(root, arg="de-rp-2021-03-14"):
    fn, indep = CFG[arg]
    d = Path(root) / arg
    raw = pd.read_excel(d / fn, sheet_name="nur Stimmbezirke", header=None, dtype=object)
    lab = [N(x) if pd.notna(x) else "" for x in raw.iloc[5]]
    top = [N(x) if pd.notna(x) else "" for x in raw.iloc[4]]
    code = [N(x) if pd.notna(x) else "" for x in raw.iloc[7]]
    body = raw.iloc[8:].reset_index(drop=True)
    isrow = body[0].notna() & (body[0].astype(str) != "0")
    total = body[(body[0].astype(str) == "0")]
    assert len(total) == 1
    tot = total.iloc[0]
    t = body[isrow].reset_index(drop=True)
    assert t[0].astype(str).str.fullmatch(r"\d{13}").all()
    # column positions
    c_inv1 = 11; c_val1 = 13; c_inv2 = lab.index("ungültig", c_val1 + 1); c_val2 = c_inv2 + 2
    assert code[c_inv1] == "C" and code[c_val1] == "D" and code[c_inv2] == "E" and code[c_val2] == "F"
    j1 = [j for j in range(c_val1 + 1, c_inv2) if lab[j]]
    j2 = [j for j in range(c_val2 + 1, len(lab)) if lab[j]]
    num = lambda js: t[js].apply(pd.to_numeric, errors="raise").values.astype(float)
    core = num([4, 8, c_inv1, c_val1, c_inv2, c_val2])
    assert not np.isnan(core).any(), "blank in a core column"
    E = num(j1); Z = num(j2)
    assert (E[~np.isnan(E)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    n1 = [lab[j] for j in j1]; n2 = [lab[j] for j in j2]
    ind = [n1.index(c) for c in indep]
    assert all(c not in n2 for c in indep)
    party = [k for k in range(len(n1)) if k not in ind]
    EB = np.where(np.isnan(E[:, ind]).all(axis=1), np.nan, np.nansum(E[:, ind], axis=1))
    ev = core[:, 3]; zv = core[:, 5]; bw = core[:, 1]
    key = t[0].astype(str).str.strip().values
    ids = [f"{a}|{b}|{g}" for a, b, g in zip(key, t[1].astype(str).str.strip(), t[3].astype(str).str.strip())]
    assert len(set(ids)) == len(ids)
    wk = np.array([k[:3] for k in key])
    typ = t[3].astype(str).str.strip().values
    vc = pd.Series(typ).value_counts()
    grp = [x if vc[x] >= 150 else "other types" for x in typ]
    opts = [n1[k] for k in party] + ["Einzelbewerber"] + [c for c in n2 if c not in n1]
    V1 = np.full((len(t), len(opts)), np.nan); V2 = np.full((len(t), len(opts)), np.nan)
    for k in party: V1[:, opts.index(n1[k])] = E[:, k]
    V1[:, opts.index("Einzelbewerber")] = EB
    for k, c in enumerate(n2): V2[:, opts.index(c)] = Z[:, k]
    # Late addition (19 Dec 2026): the frozen planting stopped on a blank in a main option's column of the first vote (a party with no candidate in whole
    # Wahlkreise: the AfD, Greens, Linke, Freie Waehler). Per the rule of 19 Dec an option not on that ballot reads 0 there -- only in the column of a main
    # option (5 % or more of the vote, the six largest: engine.py's own definition). Both args of this reader stopped on it; the blanks elsewhere keep NaN.
    late_zero, not_on = {}, []
    tot1 = np.nansum(V1, axis=0); sh1 = tot1 / max(tot1.sum(), 1)
    for k in (int(j) for j in np.argsort(-sh1)[:6] if sh1[j] >= 0.05):
        nn = np.isnan(V1[:, k])
        if nn.any() and not nn.all():
            late_zero[opts[k]] = int(nn.sum()); V1[nn, k] = 0.0; not_on.extend([int(i), k] for i in np.flatnonzero(nn))
    facts = {"rows_in_sheet_below_header": len(body), "dropped_rows": len(body) - len(t), "dropped_why": "the state total row (key 0) and blank rows",
             "polls": len(t), "polls_by_Wahl_art": vc.to_dict(), "rows_with_no_voters_kept": int((bw == 0).sum()), "wahlkreise": int(len(set(wk))),
             "rows_where_party_cells_differ_from_gueltige": {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())},
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()), "independents_summed": indep,
             "late_blank_cells_read_as_0_in_main_options_first_vote": late_zero, "first_vote_only_options": [c for c in opts if c not in n2 and c != "Einzelbewerber"], "second_vote_only_options": [c for c in n2 if c not in n1]}
    cmp = {"source": "state row (key 0) of the sheet 'nur Stimmbezirke' in the same file", "differ": {}}
    tv = lambda j: float(0 if pd.isna(tot[j]) else tot[j])
    for nm, M, js in (("first", E, j1), ("second", Z, j2)):
        for k, j in enumerate(js):
            dv = float(np.nansum(M[:, k])) - tv(j)
            if dv: cmp["differ"][f"{nm}:{lab[j]}"] = dv
    for nm, mine, j in (("voters_B", bw.sum(), 8), ("electorate_A", core[:, 0].sum(), 4), ("invalid_first_C", core[:, 2].sum(), c_inv1), ("valid_first_D", ev.sum(), c_val1),
                        ("invalid_second_E", core[:, 4].sum(), c_inv2), ("valid_second_F", zv.sum(), c_val2)):
        if float(mine) != tv(j): cmp["differ"][nm] = float(mine) - tv(j)
    L = pd.read_excel(d / fn, sheet_name="Landesergebnis", header=None, dtype=object)
    l0 = [N(x) for x in L[0]]
    def lv(label, col, occurrence=0):
        i = [k for k, x in enumerate(l0) if x == label][occurrence]
        return float(L.iloc[i, col])
    cmp["landesergebnis_sheet"] = {"voters": [float(bw.sum()), lv("insgesamt", 1, 1)], "valid_first": [float(ev.sum()), lv("Gültige", 1)], "valid_second": [float(zv.sum()), lv("Gültige", 3)]}
    facts["official_land_compare"] = cmp
    reg = np.where(core[:, 0] == 0, np.nan, core[:, 0])  # col 4 = A, Stimmberechtigte insgesamt; 0 = no figure
    return {"turnout": {"registered": reg, "voters": core[:, 1].copy()}, "name": arg, "tested_on": f"Germany, Rheinland-Pfalz Landtag, {arg[-10:]}, by Stimmbezirk", "kind": "two_votes", "ids": ids, "muni": list(key),
            "grp": grp, "style": ["all"] * len(t), "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts,
            # the cells read as 0 above, which the office left blank (no candidate there): the tool's CSV writes them blank again
            "not_on_ballot": {"first_vote": not_on}}
