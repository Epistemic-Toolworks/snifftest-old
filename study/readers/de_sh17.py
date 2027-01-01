"""Germany, Schleswig-Holstein, Landtag election of 7 May 2017, results by Wahlbezirk (polling district), Statistisches Amt fuer Hamburg und
Schleswig-Holstein (Statistikamt Nord) for the Landeswahlleiterin. arg: "de-sh-2017-05-07" (the only one).
Files: LTW2017_e_Inter_Down_5.csv ("Endgueltige Ergebnisse ... Ergebnisse in den Wahlbezirken in absoluten Werten, Erststimmen / Zweitstimmen"; cp1252, ';'
separated, a 3-line title cell, a header row, a row of column codes, then one row per Wahlbezirk or Briefwahlbezirk; key "Statistische Kennziffer"),
e-LTW_2017_Landesergebnisse.xlsx (the publisher's state result, absolute numbers: the totals used).
Kind: two_votes. Contests "first_vote" (Erststimme, candidates of each Landtagswahlkreis named by party; "EzB" = independents in one column) and "second_vote"
(Zweitstimme, state list), each the other's ref. Options = the party columns as named (suffix " Erststimmen"/" Zweitstimmen" removed), first-vote order then
parties only in the second vote. Not options: voter / Wahlberechtigte columns, Ungueltige, Gueltige.
Poll = one row. Id = Statistische Kennziffer, plus "#2" when repeated (counted in facts). Rows dropped: the row of column codes under the header only (no total rows in this
file; no void marks). Rows with no voters are kept and counted in facts. Blank cells in the vote columns: checked, counted in facts (kept as NaN only if blank; none expected).
Municipality: Gemeindename; where blank, Kreisname. Ballot style "all"; type of poll "all". A party (or EzB) with 0 votes at every poll of a Landtagswahlkreis in the
first vote is NaN at all polls of that Wahlkreis (the file does not say who stood); in the second vote a party with 0 votes everywhere is NaN.
Totals: the xlsx state result: facts compares the sum of the polls with it for each party (both votes) and for voters and valid votes."""
import csv
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-sh-2017-05-07"
N = lambda s: " ".join(str(s).split())


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    rows = list(csv.reader(open(d / "LTW2017_e_Inter_Down_5.csv", encoding="cp1252", newline=""), delimiter=";"))
    names = [N(x) for x in rows[1]]
    body = rows[3:]
    nonblank = [r for r in body if any(c.strip() for c in r)]
    t = pd.DataFrame(nonblank, columns=names)
    t = t.replace(r"^\s*$", np.nan, regex=True)
    ec = [c for c in names if c.endswith(" Erststimmen") and not c.startswith(("Ungültige", "Gültige"))]
    zc = [c for c in names if c.endswith(" Zweitstimmen") and not c.startswith(("Ungültige", "Gültige"))]
    e_par = [c[:-len(" Erststimmen")] for c in ec]; z_par = [c[:-len(" Zweitstimmen")] for c in zc]
    num = lambda cs: t[cs].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(ec); Z = num(zc)
    blanks = int(np.isnan(E).sum() + np.isnan(Z).sum())
    assert (np.nan_to_num(E) >= 0).all() and (np.nan_to_num(Z) >= 0).all()
    ev = num(["Gültige Erststimmen"])[:, 0]; zv = num(["Gültige Zweitstimmen"])[:, 0]
    bw = num(["Wählerinnen und Wähler insgesamt"])[:, 0]
    key = t["Statistische Kennziffer"].astype(str).str.strip()
    occ = key.groupby(key, sort=False).cumcount().values
    ids = [k + (f"#{o + 1}" if o else "") for k, o in zip(key, occ)]
    gem = t["Gemeindename"].astype(str).where(t["Gemeindename"].notna(), t["Kreisname"].astype(str)).str.strip().values
    wk = t["Landtagswahl-kreis-Nr."].astype(str).str.strip().values
    n = len(t)
    facts = {"rows_in_file": len(body), "dropped_rows": len(body) - n, "dropped_why": "the row of column codes (A1, A2, ... F13) under the header", "blank_vote_cells_kept_as_NaN": blanks,
             "rows_with_no_voters_kept": int((bw == 0).sum()), "rows_with_repeated_key_suffixed": int((occ > 0).sum()),
             "rows_where_party_cells_differ_from_Gueltige": {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())},
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()), "landtagswahlkreise": int(len(set(wk)))}
    opts = list(dict.fromkeys(e_par + z_par))
    V1 = np.full((n, len(opts)), np.nan); V2 = np.full((n, len(opts)), np.nan)
    for j, c in enumerate(e_par): V1[:, opts.index(c)] = E[:, j]
    for j, c in enumerate(z_par): V2[:, opts.index(c)] = Z[:, j]
    V1 = np.where(pd.DataFrame(np.nan_to_num(V1)).groupby(wk).transform("sum").values == 0, np.nan, V1)
    V2 = np.where(np.nansum(V2, axis=0)[None, :] == 0, np.nan, V2)
    facts["parties_only_in_first_vote"] = [o for o in opts if o not in z_par]; facts["parties_only_in_second_vote"] = [o for o in opts if o not in e_par]
    # totals from the state-result xlsx: two blocks (first votes, then second votes) of "Name | Anzahl | % | 2012 ..."
    o = pd.read_excel(d / "e-LTW_2017_Landesergebnisse.xlsx", header=None, dtype=object)
    lab = [N(x) for x in o[0]]
    iz = lab.index("Ungültige Zweitstimmen")
    def num1(v):
        v = str(v).replace(" ", "").replace(" ", "")
        return float(v) if v.lstrip("-").isdigit() else None
    off1 = {lab[i]: num1(o.iloc[i, 1]) for i in range(lab.index("Ungültige Erststimmen"), iz)}
    off2 = {lab[i]: num1(o.iloc[i, 1]) for i in range(iz, len(lab))}
    differ, matched, missing = {}, 0, []
    for nm, par, M, off in (("first", e_par, E, off1), ("second", z_par, Z, off2)):
        for j, c in enumerate(par):
            if off.get(c) is not None:
                matched += 1
                dv = float(np.nansum(M[:, j])) - off[c]
                if dv: differ[f"{nm}:{c}"] = dv
            else:
                missing.append(f"{nm}:{c}")
    facts["official_land_compare"] = {"source": "e-LTW_2017_Landesergebnisse.xlsx", "columns_matched": matched, "columns_not_in_official": missing, "differ": differ,
                                      "valid_first": [float(ev.sum()), off1.get("Gültige Erststimmen")], "valid_second": [float(zv.sum()), off2.get("Gültige Zweitstimmen")],
                                      "voters": [float(bw.sum()), num1(o.iloc[lab.index("Wählerinnen/Wähler"), 1])]}
    rc = [c for c in names if c.startswith("Wahlberechtigte insgesamt")][:1]
    tn = {"voters": bw.copy()}
    if rc: tn["registered"] = np.where(num(rc)[:, 0] == 0, np.nan, num(rc)[:, 0])  # 0 = no figure
    return {"turnout": tn, "name": arg, "tested_on": "Germany, Schleswig-Holstein Landtag, 7 May 2017, by polling district", "kind": "two_votes", "ids": ids, "muni": list(gem),
            "grp": ["all"] * n, "style": ["all"] * n, "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
