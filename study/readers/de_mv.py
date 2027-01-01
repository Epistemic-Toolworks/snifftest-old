"""Germany, Mecklenburg-Vorpommern, Landtag elections of 4 September 2016, 26 September 2021 and 20 September 2026, results by Wahlbezirk (polling district;
Briefwahl districts included), Landeswahlleiterin/Landeswahlleiter M-V (Landesamt fuer innere Verwaltung, laiv-mv.de), final results ("Endgueltiges Ergebnis").
arg: "de-mv-2016-09-04", "de-mv-2021-09-26" or "de-mv-2026-09-20".
Files: L_Wahlbezirke.csv (2016) / l_wahlbezirke.csv (2021, 2026): cp1252, ';', a few title lines, then a header row beginning "Berechnungsdatum"; four rows per Wahlbezirk: column
"Ausgabe" A (absolute counts) or P (percent), column "Erst-/Zweitstimme" 1 or 2. Only the A rows are used. Totals: L_Wahlkreise.csv / l_wahlkreise.csv (same layout, one A row
per Wahlkreis and vote and, for Wahlkreis 99 "Mecklenburg-Vorpommern", the state total); the publisher's field notes are in LW_2016_Datensatzbeschreibung.pdf (2016), dsb_l.pdf (2021, 2026).
Kind: two_votes. Contests "first_vote" (Erststimme: a candidate per party in each of the Wahlkreise; "Einzelbewerber" is the file's own single column for independents) and
"second_vote" (Zweitstimme, state list), each the other's ref. Options = the party columns as the file names them (from "SPD" to the end of the header), file order. Not options: Wahlberechtigte,
Waehler, Wahlbeteiligung, Ungueltige, Gueltige. The file's "x" ("nicht angetreten") is NaN; any other cell is a count (0 is 0). A column that is "x" at every poll of a vote is not an option in
that vote (named in facts). An "x" in Waehler, Wahlberechtigte or the invalid/valid columns would be an error (checked, none).
Poll = one A row pair (first and second vote) of one Wahlbezirk, the lowest unit the file publishes; Briefwahl districts ("Briefwahl ...", numbers 9xx, Wahlberechtigte 0 as published) are polls too.
Rows dropped: the title lines; the P (percent) rows are ignored (same counts as shares, counted in facts); none of the A rows (the file has no total rows at Wahlbezirk level and marks nothing void or merged). Id = Gemeinde|Wahlbezirk (plus
"#n" where repeated, counted in facts). Municipality: the Gemeinde key (column Gemeinde). Ballot style "all"; type of poll "all" (no column for it).
Totals: facts compares the sum of the polls with the A rows of the Wahlkreis file for Wahlkreis 99 (the state), column by column and for voters and valid votes, both votes, and the number of
polls with the publisher's "Wahlbezirke insg."; it also counts the Wahlkreise whose sums differ."""
import csv
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {"de-mv-2016-09-04": ("L_Wahlbezirke.csv", "L_Wahlkreise.csv"), "de-mv-2021-09-26": ("l_wahlbezirke.csv", "l_wahlkreise.csv"), "de-mv-2026-09-20": ("l_wahlbezirke.csv", "l_wahlkreise.csv")}


def _load(path):
    rows = list(csv.reader(open(path, encoding="cp1252", newline=""), delimiter=";"))
    h = [i for i, r in enumerate(rows) if r and r[0] == "Berechnungsdatum"][0]
    head = [" ".join(x.split()) for x in rows[h]]
    body = [r for r in rows[h + 1:] if len(r) == len(head)]
    return head, body, len(rows) - h - 1


def read(root, arg="de-mv-2026-09-20"):
    fw, fk = CFG[arg]; d = Path(root) / arg
    head, body, nbody = _load(d / fw)
    t = pd.DataFrame(body, columns=head)
    ip = head.index("SPD")
    pcols = head[ip:]
    A = t[t["Ausgabe"] == "A"].reset_index(drop=True)
    assert len(A) * 2 == (t["Ausgabe"] == "A").sum() * 2 and (t["Ausgabe"].isin(["A", "P"])).all()
    k1 = A[A["Erst-/Zweitstimme"] == "1"].reset_index(drop=True); k2 = A[A["Erst-/Zweitstimme"] == "2"].reset_index(drop=True)
    idc = ["Gemeinde", "Wahlbezirk"]
    assert len(k1) == len(k2) and (k1[["Kreis", "Wahlkreis", "Gemeinde", "Wahlbezirk", "Wahlbezirksname"]].values == k2[["Kreis", "Wahlkreis", "Gemeinde", "Wahlbezirk", "Wahlbezirksname"]].values).all()
    n = len(k1)

    def num(df, cs):
        v = df[cs].replace("x", np.nan)
        return v.apply(pd.to_numeric, errors="raise").values.astype(float)
    core1 = num(k1, ["Wahlberechtigte", "Wähler", "Ungültige Stimmen", "Gültige Stimmen"]); core2 = num(k2, ["Wahlberechtigte", "Wähler", "Ungültige Stimmen", "Gültige Stimmen"])
    assert not np.isnan(core1).any() and not np.isnan(core2).any()
    E = num(k1, pcols); Z = num(k2, pcols)
    assert (E[~np.isnan(E)] >= 0).all() and (Z[~np.isnan(Z)] >= 0).all()
    ev = core1[:, 3]; zv = core2[:, 3]; bw = core1[:, 1]
    assert (core1[:, 1] == core2[:, 1]).all()
    key = (k1["Gemeinde"] + "|" + k1["Wahlbezirk"]).str.strip()
    occ = key.groupby(key, sort=False).cumcount().values
    ids = [k + (f"#{o + 1}" if o else "") for k, o in zip(key, occ)]
    allx1 = [p for p, c in zip(pcols, E.T) if np.isnan(c).all()]; allx2 = [p for p, c in zip(pcols, Z.T) if np.isnan(c).all()]
    opts = [p for p in pcols if p not in allx1 or p not in allx2]
    V1 = np.column_stack([E[:, pcols.index(p)] for p in opts]); V2 = np.column_stack([Z[:, pcols.index(p)] for p in opts])
    wk = k1["Wahlkreis"].values
    facts = {"lines_below_header": nbody, "rows_read": len(body), "polls": n, "dropped_rows": 0, "percent_P_rows_ignored": int((t["Ausgabe"] == "P").sum()),
             "rows_with_repeated_key_suffixed": int((occ > 0).sum()), "rows_with_no_voters_kept": int((bw == 0).sum()), "polls_with_zero_Wahlberechtigte_kept": int((core1[:, 0] == 0).sum()),
             "rows_where_party_cells_differ_from_gueltige": {"first": int((np.nansum(E, axis=1) != ev).sum()), "second": int((np.nansum(Z, axis=1) != zv).sum())},
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()), "options_never_on_the_ballot_in_one_vote": {"first": allx1, "second": allx2}, "wahlkreise": int(len(set(wk)))}
    # totals
    wh, wb, _ = _load(d / fk)
    W = pd.DataFrame(wb, columns=wh)
    W = W[W["Ausgabe"] == "A"]
    wnum = lambda df, cs: df[cs].replace("x", np.nan).apply(pd.to_numeric, errors="raise").values.astype(float)
    land = {v: W[(W["Wahlkreis"] == "99") & (W["Erst-/Zweitstimme"] == v)].iloc[0] for v in ("1", "2")}
    differ = {}; matched = 0
    for nm, M, v in (("first", E, "1"), ("second", Z, "2")):
        for j, p in enumerate(pcols):
            ov = land[v][p]
            if ov == "x":
                if not np.isnan(M[:, j]).all(): differ[f"{nm}:{p}"] = "official x, polls have votes"
                continue
            matched += 1
            dv = float(np.nansum(M[:, j])) - float(ov)
            if dv: differ[f"{nm}:{p}"] = dv
    for nm, mine, col, v in (("voters", bw.sum(), "Wähler", "1"), ("valid_first", ev.sum(), "Gültige Stimmen", "1"), ("valid_second", zv.sum(), "Gültige Stimmen", "2"),
                             ("invalid_first", core1[:, 2].sum(), "Ungültige Stimmen", "1"), ("invalid_second", core2[:, 2].sum(), "Ungültige Stimmen", "2"), ("electorate", core1[:, 0].sum(), "Wahlberechtigte", "1")):
        matched += 1
        dv = float(mine) - float(land[v][col])
        if dv: differ[nm] = dv
    wk_bad = 0
    for w in sorted(set(wk), key=int):
        m = wk == w
        for v, M, c in (("1", E, core1), ("2", Z, core2)):
            r = W[(W["Wahlkreis"] == w) & (W["Erst-/Zweitstimme"] == v)].iloc[0]
            if float(c[m, 3].sum()) != float(r["Gültige Stimmen"]) or float(c[m, 1].sum()) != float(r["Wähler"]): wk_bad += 1
    facts["official_land_compare"] = {"source": f"{fk}, A rows of Wahlkreis 99 (Mecklenburg-Vorpommern)", "columns_matched": matched, "differ": differ,
                                      "valid_first": [float(ev.sum()), float(land["1"]["Gültige Stimmen"])], "valid_second": [float(zv.sum()), float(land["2"]["Gültige Stimmen"])],
                                      "voters": [float(bw.sum()), float(land["1"]["Wähler"])], "polls": [n, int(land["1"]["Wahlbezirke insg."])], "wahlkreis_vote_pairs_whose_valid_or_voters_sums_differ": wk_bad}
    reg = core1[:, 0].copy(); reg[reg == 0] = np.nan  # Briefwahl districts publish Wahlberechtigte 0 = no figure
    return {"turnout": {"registered": reg, "voters": core1[:, 1].copy()}, "name": arg, "tested_on": f"Germany, Mecklenburg-Vorpommern Landtag, {arg[-10:]}, by Wahlbezirk", "kind": "two_votes", "ids": ids, "muni": list(k1["Gemeinde"].values),
            "grp": ["all"] * n, "style": ["all"] * n, "district": [str(x) for x in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
