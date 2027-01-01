"""Germany, Schleswig-Holstein, Landtag election of 8 May 2022, results by Wahlbezirk (polling district), Statistisches Amt fuer Hamburg und
Schleswig-Holstein (Statistikamt Nord) for the Landeswahlleiterin. arg: "de-sh-2022-05-08" (the only one).
Files: e_Tab_79_LTW2022_SH.xlsx ("Ergebnisse in den Wahlbezirken in absoluten Werten, Erststimmen / Zweitstimmen"; one sheet, 2,909 rows, one per
Wahlbezirk or Briefwahlbezirk, key "Statistische Kennziffer"), e_Tab_80_LTW2022_SH.xlsx (the publisher's table by Kreis with a row "Schleswig-Holstein", absolute
values: the totals used).
Kind: two_votes. Contests "first_vote" (Erststimme: a candidate in each of the 35 Landtagswahlkreise, named by party; "EzB" = Einzelbewerberin/Einzelbewerber, all
independents in one column, as the file has it) and "second_vote" (Zweitstimme: a state list), each the other's ref. Options = the party columns
as named (suffix " Erststimmen" / " Zweitstimmen" removed), first-vote order, then parties only in the second vote; a party with no column in one vote is NaN in that
contest everywhere. Not options: the voter and Wahlberechtigte columns (A1, A2, A3, A, B1, B2a, B2b, B), Ungueltige, Gueltige.
Poll = one row = one Wahlbezirk/Briefwahlbezirk. Id = Statistische Kennziffer, plus "#2" when repeated (counted in facts). Rows dropped: none; the file has no
total rows (the totals are in e_Tab_80) and no void/merged marks. Rows with no voters are kept and counted in facts (a Briefwahlbezirk can have no Wahlberechtigte of its own).
No cell of the vote columns is blank (checked). Municipality: Gemeindename; where blank, Kreisname. Ballot style: "all" (one state list); type of poll: "all"
(the file has no column for it). A party (or EzB) with 0 votes at every poll of a Landtagswahlkreis in the first vote is NaN at all polls of that Wahlkreis (the file does not say who
stood); in the second vote a party with 0 votes everywhere is NaN.
Totals: e_Tab_80 row "Schleswig-Holstein": facts compares the sum of the polls with it for every party, both votes, and the voters and valid votes."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-sh-2022-05-08"
N = lambda s: " ".join(str(s).split())


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    raw = pd.read_excel(d / "e_Tab_79_LTW2022_SH.xlsx", header=None, dtype=object)
    names = [N(x) for x in raw.iloc[1]]
    t = raw.iloc[3:].reset_index(drop=True)
    t.columns = names
    assert t["Statistische Kennziffer"].astype(str).str.fullmatch(r"\d{8}").all()
    ec = [c for c in names if c.endswith(" Erststimmen") and not c.startswith(("Ungültige", "Gültige"))]
    zc = [c for c in names if c.endswith(" Zweitstimmen") and not c.startswith(("Ungültige", "Gültige"))]
    assert names.index(ec[-1]) < names.index("Ungültige Zweitstimmen")
    e_par = [c[:-len(" Erststimmen")] for c in ec]; z_par = [c[:-len(" Zweitstimmen")] for c in zc]
    num = lambda cs: t[cs].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(ec); Z = num(zc)
    assert not np.isnan(E).any() and not np.isnan(Z).any() and (E >= 0).all() and (Z >= 0).all()
    ev = num(["Gültige Erststimmen"])[:, 0]; zv = num(["Gültige Zweitstimmen"])[:, 0]
    bw = num(["Wählerinnen und Wähler insgesamt"])[:, 0] if "Wählerinnen und Wähler insgesamt" in names else num([c for c in names if c.startswith("Wählerinnen und Wähler")][:1])[:, 0]
    key = t["Statistische Kennziffer"].astype(str).str.strip()
    occ = key.groupby(key, sort=False).cumcount().values
    ids = [k + (f"#{o + 1}" if o else "") for k, o in zip(key, occ)]
    gem = t["Gemeindename"].astype(str).where(t["Gemeindename"].notna(), t["Kreisname"].astype(str)).str.strip().values
    wk = t["Landtagswahl-kreis-Nr."].astype(str).str.strip().values
    n = len(t)
    facts = {"rows_in_file": n, "dropped_rows": 0, "rows_with_no_voters_kept": int((bw == 0).sum()), "rows_with_repeated_key_suffixed": int((occ > 0).sum()),
             "rows_where_party_cells_differ_from_Gueltige": {"first": int((E.sum(axis=1) != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())},
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()), "landtagswahlkreise": int(len(set(wk)))}
    opts = list(dict.fromkeys(e_par + z_par))
    V1 = np.full((n, len(opts)), np.nan); V2 = np.full((n, len(opts)), np.nan)
    for j, c in enumerate(e_par): V1[:, opts.index(c)] = E[:, j]
    for j, c in enumerate(z_par): V2[:, opts.index(c)] = Z[:, j]
    V1 = np.where(pd.DataFrame(V1).groupby(wk).transform("sum").values == 0, np.nan, V1)
    V2 = np.where(np.nansum(V2, axis=0)[None, :] == 0, np.nan, V2)
    facts["parties_only_in_first_vote"] = [o for o in opts if o not in z_par]; facts["parties_only_in_second_vote"] = [o for o in opts if o not in e_par]
    # totals: e_Tab_80, row Schleswig-Holstein, the column whose row-5 label is "absolut"
    o = pd.read_excel(d / "e_Tab_80_LTW2022_SH.xlsx", header=None, dtype=object)
    h = [N(x) for x in o.iloc[3]]; unit = [N(x) for x in o.iloc[5]]
    row = o[o[0].astype(str).str.strip() == "Schleswig-Holstein"].iloc[0]
    off = {h[j]: float(row[j]) for j in range(1, len(h)) if h[j] != "nan" and unit[j] == "absolut" and pd.notna(row[j])}
    differ, matched, missing = {}, 0, []
    for nm, cs, M in (("first", ec, E), ("second", zc, Z)):
        for j, c in enumerate(cs):
            if c in off:
                matched += 1
                dv = float(M[:, j].sum()) - off[c]
                if dv: differ[f"{nm}:{c}"] = dv
            else:
                missing.append(c)
    facts["official_land_compare"] = {"source": "e_Tab_80_LTW2022_SH.xlsx row Schleswig-Holstein", "columns_matched": matched, "columns_not_in_official": missing, "differ": differ,
                                      "valid_first": [float(ev.sum()), off.get("Gültige Erststimmen")], "valid_second": [float(zv.sum()), off.get("Gültige Zweitstimmen")],
                                      "voters": [float(bw.sum()), off.get("Wählerinnen und Wähler insgesamt")]}
    reg = num([c for c in names if c.startswith("Wahlberechtigte insgesamt")][:1])[:, 0]; reg = np.where(reg == 0, np.nan, reg)  # 0 = no figure
    return {"turnout": {"registered": reg, "voters": bw.copy()}, "name": arg, "tested_on": "Germany, Schleswig-Holstein Landtag, 8 May 2022, by polling district", "kind": "two_votes", "ids": ids, "muni": list(gem),
            "grp": ["all"] * n, "style": ["all"] * n, "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
