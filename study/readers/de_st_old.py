"""Germany, Sachsen-Anhalt, Landtag elections of 13 March 2016 and 6 June 2021, results by Wahlbezirk (polling district; Briefwahl districts included),
Statistisches Landesamt Sachsen-Anhalt. arg: "de-st-2016-03-13" or "de-st-2021-06-06".
Files: LT2016_WBZ.xlsx ("Endgueltige Ergebnisse in den Wahlbezirken", Datei 4 of the 2016 download page) with totals lt16dat2.csv (Datei 2, state row "LAN"; field names
F01.., D01.. explained in DSB_LT_2016.pdf, whose order matches the xlsx columns: checked name by name); LT2021_WBZ.xlsx ("Endgueltiges Wahlergebnis", one sheet, one row per
Wahlbezirk with a final row "Sachsen-Anhalt insgesamt": the totals used) with lt21dat1.csv (state row, kept as a second check).
Kind: two_votes. Contests "first_vote" (Erststimme: a candidate per party in each of the Landtagswahlkreise; the Einzelbewerber columns, one in 2016 and three in 2021,
are summed into one option "Einzelbewerber", README rule 6) and "second_vote" (Zweitstimme, state list), each the other's ref. Options = the party columns as the file names them
(line breaks and hyphenation of the header removed), first-vote order, then parties only in the second vote. Not options: Wahlberechtigte (and its parts), Waehler, Wahlbeteiligung,
ungueltig, gueltig. A column that is "x" at every poll of a vote (a party that stood nowhere in that vote) is not an option in that vote (named in facts).
Cells: a number is a count; "-" ("nichts vorhanden") is 0; "x" ("Tabellenfach gesperrt, weil Aussage nicht sinnvoll; bei Wahlen: keine Kandidatur") is a party with no candidate there:
NaN. In the Wahlberechtigte columns "-" at Briefwahl rows is 0 (these districts have no electorate of their own). An "x" in a core column (voters, invalid, valid) is an error (checked, none).
Poll = one row whose first cell is the Wahlkreis number. Rows dropped: footnote rows and, in 2021, the row "Sachsen-Anhalt insgesamt" (the total); counted in facts. No row is marked void
or merged. Id = Wahlkreis|AGS|Verbandsgemeinde Nr|Stadtteil Nr (2016 only)|Wahlbezirk Nr|Wahlbezirk name, plus "#n" when repeated (counted in facts). Municipality: the AGS (Gemeindeschluessel; for 2016 Briefwahl rows the
file gives the Landkreis key where a Wahlbezirk cannot be assigned, as published). Ballot style "all"; type of poll: the file's column Wahllokalart (2016 Urne/Brief, 2021 U/B), a type with under 150 polls is "other types".
Totals: facts compares the sum of the polls with the publisher's state row for every column read, both votes, voters, invalid and valid votes."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {"de-st-2016-03-13": dict(xlsx="LT2016_WBZ.xlsx", head=3, first_row=6, a=11, b=12, c=13, d=14, e=28, f=29, p1=(15, 28), p2=(30, 45), muni=2, key=(0, 2, 4, 6, 8, 9), eb=[27]),
       "de-st-2021-06-06": dict(xlsx="LT2021_WBZ.xlsx", head=4, first_row=7, a=11, b=15, c=18, d=19, e=45, f=46, p1=(20, 45), p2=(47, 69), muni=4, key=(0, 4, 6, 8, 9), eb=[42, 43, 44])}
N = lambda s: re.sub(r"\s+", " ", str(s).replace("-\n", "").replace("- ", "")).strip()


def read(root, arg="de-st-2021-06-06"):
    c = CFG[arg]; d = Path(root) / arg
    raw = pd.read_excel(d / c["xlsx"], header=None, dtype=object)
    lab = [N(x) if pd.notna(x) else "" for x in raw.iloc[c["head"]]]
    body = raw.iloc[c["first_row"]:].reset_index(drop=True)
    isrow = body[0].astype(str).str.fullmatch(r"\d+")
    t = body[isrow].reset_index(drop=True)
    totrow = body[body[0].astype(str).str.startswith("Sachsen-Anhalt insgesamt")]
    n = len(t)

    def cells(js):
        sub = t[js]
        x = sub.map(lambda v: isinstance(v, str) and v.strip() == "x").values
        z = sub.map(lambda v: isinstance(v, str) and v.strip() == "-").values
        v = sub.map(lambda v: 0 if (isinstance(v, str) and v.strip() == "-") else (np.nan if (isinstance(v, str) and v.strip() == "x") else v))
        out = v.apply(pd.to_numeric, errors="raise").values.astype(float)
        return out, x.sum()
    core_js = [c["a"], c["b"], c["c"], c["d"], c["e"], c["f"]]
    core, nx = cells(core_js)
    assert nx == 0 and not np.isnan(core).any(), "x or blank in a core column"
    A, B, C, D, Ec, F = core.T
    js1 = list(range(*c["p1"])); js2 = list(range(*c["p2"]))
    E1, _ = cells(js1); Z, _ = cells(js2)
    assert (E1[~np.isnan(E1)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    # Einzelbewerber summed
    first_names = []; first_cols = []
    ebpos = [js1.index(j) for j in c["eb"]]
    for k, j in enumerate(js1):
        if k in ebpos: continue
        first_names.append(lab[j]); first_cols.append(E1[:, k])
    ebcol = np.where(np.isnan(E1[:, ebpos]).all(axis=1), np.nan, np.nansum(E1[:, ebpos], axis=1))
    first_names.append("Einzelbewerber"); first_cols.append(ebcol)
    second_names = [lab[j] for j in js2]
    dropped_all_x = {"first": [nm for nm, col in zip(first_names, first_cols) if np.isnan(col).all()], "second": [nm for nm, col in zip(second_names, Z.T) if np.isnan(col).all()]}
    f_ok = [(nm, col) for nm, col in zip(first_names, first_cols) if not np.isnan(col).all()]
    z_ok = [(nm, col) for nm, col in zip(second_names, Z.T) if not np.isnan(col).all()]
    opts = list(dict.fromkeys([nm for nm, _ in f_ok] + [nm for nm, _ in z_ok]))
    assert len(opts) == len(set([nm for nm, _ in f_ok] + [nm for nm, _ in z_ok])), "name clash"
    V1 = np.full((n, len(opts)), np.nan); V2 = np.full((n, len(opts)), np.nan)
    for nm, col in f_ok: V1[:, opts.index(nm)] = col
    for nm, col in z_ok: V2[:, opts.index(nm)] = col
    # Late addition (19 Dec 2026): the frozen planting stopped on an "x" (keine Kandidatur) in a main option's column of the 2016 first vote (the AfD has no
    # candidate in six Wahlkreise). Per the rule of 19 Dec an option not on that ballot reads 0 there -- only in the column of a main option (5 % or more
    # of the vote, the six largest: engine.py's own definition) and only for this arg; the 2021 file and every other column keep their NaN.
    late_zero, not_on = {}, []
    if arg == "de-st-2016-03-13":
        for V_, nmv in ((V1, "first_vote"),):
            tot = np.nansum(V_, axis=0); sh = tot / max(tot.sum(), 1)
            for k in (int(j) for j in np.argsort(-sh)[:6] if sh[j] >= 0.05):
                nn = np.isnan(V_[:, k])
                if nn.any() and not nn.all():
                    late_zero[opts[k]] = int(nn.sum()); V_[nn, k] = 0.0; not_on.extend([int(i), k] for i in np.flatnonzero(nn))
    keyp = t[list(c["key"])].astype(str).apply(lambda r: "|".join(x.strip() for x in r), axis=1)
    occ = keyp.groupby(keyp, sort=False).cumcount().values
    ids = [k + (f"#{o + 1}" if o else "") for k, o in zip(keyp, occ)]
    muni = t[c["muni"]].astype(str).str.replace(r"\s+", "", regex=True).values
    typ = t[10].astype(str).str.strip().values
    vc = pd.Series(typ).value_counts()
    grp = [x if vc[x] >= 150 else "other types" for x in typ]
    facts = {"rows_below_header": len(body), "polls": n, "dropped_rows": len(body) - n, "dropped_why": "footnote rows, blank rows and the state-total row (2021)",
             "polls_by_type": vc.to_dict(), "rows_with_repeated_key_suffixed": int((occ > 0).sum()), "rows_with_no_voters_kept": int((B == 0).sum()),
             "rows_where_party_cells_differ_from_gueltige": {"first": int((np.nansum(E1, axis=1) != D).sum()), "second": int((np.nansum(Z, axis=1) != F).sum())},
             "valid_first_votes_sum": float(D.sum()), "valid_second_votes_sum": float(F.sum()), "options_never_on_the_ballot_dropped": dropped_all_x,
             "independents_summed": [lab[j] for j in c["eb"]], "late_x_cells_read_as_0_in_main_options_first_vote": late_zero, "x_cells_first": int(np.isnan(E1).sum()), "x_cells_second": int(np.isnan(Z).sum())}
    # totals
    off = {}
    if arg == "de-st-2021-06-06":
        r = totrow.iloc[0]
        tv = lambda j: float(r[j]) if isinstance(r[j], (int, float, np.integer, np.floating)) and pd.notna(r[j]) else None
        src = "row 'Sachsen-Anhalt insgesamt' of the same sheet"
        offc = {"A": tv(c["a"]), "B": tv(c["b"]), "C": tv(c["c"]), "D": tv(c["d"]), "E": tv(c["e"]), "F": tv(c["f"])}
        o1 = {lab[j]: tv(j) for j in js1}; o2 = {lab[j]: tv(j) for j in js2}
        o1["Einzelbewerber"] = sum(tv(j) or 0 for j in c["eb"])
    else:
        L = pd.read_csv(d / "lt16dat2.csv", sep=";", dtype=str, encoding="cp1252", keep_default_na=False)
        L.columns = [x.strip() for x in L.columns]
        r = L[L["SART"] == "LAN"].iloc[0]; g = lambda k: float(r[k]) if r[k] != "" else None
        src = "state row LAN of lt16dat2.csv (field order checked against DSB_LT_2016.pdf)"
        offc = {"A": g("A"), "B": g("B"), "C": g("C"), "D": g("D"), "E": g("E"), "F": g("F")}
        dk = ["D01", "D02", "D03", "D04", "D06", "D07", "D09", "D10", "D11", "D12", "D14", "D17", "D18"]
        assert len(dk) == len(js1)
        o1 = {lab[j]: g(k) for j, k in zip(js1, dk)}
        o1["Einzelbewerber"] = o1.pop(lab[c["eb"][0]])
        fk = [f"F{i:02d}" for i in range(1, 16)]
        o2 = {lab[j]: g(k) for j, k in zip(js2, fk)}
    mine = {"A": A.sum(), "B": B.sum(), "C": C.sum(), "D": D.sum(), "E": Ec.sum(), "F": F.sum()}
    differ = {k: float(mine[k] - offc[k]) for k in mine if offc[k] is not None and mine[k] != offc[k]}
    matched = 0; notin = []
    for nm, cols_, off_ in (("first", dict(f_ok), o1), ("second", dict(z_ok), o2)):
        for p, col in cols_.items():
            ov = off_.get(p)
            if ov is None: notin.append(f"{nm}:{p}"); continue
            matched += 1
            dv = float(np.nansum(col)) - ov
            if dv: differ[f"{nm}:{p}"] = dv
    facts["official_land_compare"] = {"source": src, "columns_matched": matched + len(offc), "columns_with_no_official_number": notin, "differ": differ,
                                      "valid_first": [float(D.sum()), offc["D"]], "valid_second": [float(F.sum()), offc["F"]], "voters": [float(B.sum()), offc["B"]]}
    reg = np.where(A == 0, np.nan, A)  # column a = Wahlberechtigte; "-" (0) at Briefwahl rows = no figure
    return {"turnout": {"registered": reg, "voters": B.copy()}, "name": arg, "tested_on": f"Germany, Sachsen-Anhalt Landtag, {arg[-10:]}, by Wahlbezirk", "kind": "two_votes", "ids": ids, "muni": list(muni),
            "grp": grp, "style": ["all"] * n, "district": [str(x).split("|")[0] for x in ids],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts,
            # the cells read as 0 above, which the office marked "x" (no candidate there): the tool's CSV writes them blank again
            "not_on_ballot": {"first_vote": not_on}}
