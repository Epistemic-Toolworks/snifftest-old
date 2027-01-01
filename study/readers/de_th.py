"""Germany, Freistaat Thueringen, Landtag elections of 27 October 2019 and 1 September 2024, results by polling district (Wahlbezirk),
Thueringer Landesamt fuer Statistik (Landeswahlleiter). arg: the data folder's name (FILES): "de-th-2024-09-01" (default) or "de-th-2019-10-27".
File: LWInfoG12024.xlsx / LWInfoG12019.xlsx, the page's "Excel-Download - Wahlkreise, Gemeinden und Wahlbezirke" (first sheet; the second sheet "Satzbeschreibung"
describes the columns). Stand "endgueltiges Ergebnis" (2024: 12.09.2024; 2019: 07.11.2019). One sheet, a header of 7 rows, then rows of four sorts by column Satzart:
L = the Land (1 row), K = a Wahlkreis (44 rows), G = a Gemeinde (its subtotal), blank = one Wahlbezirk (the poll). Wahlbezirk numbers 9001 and up are Briefwahl districts
of a Gemeinde or supra-local Briefwahl districts (Gemeinde number 000); they are kept as polls (they have no electors: "-").
Rows dropped: the L, K and G rows (subtotals, recognised by Satzart; counted in facts); and, in 2024 only, the 22 Wahlbezirk rows whose column "abgebend nach" names the district their
votes were counted in (merged into another poll, README rule 1; they carry no figures at all, counted in facts). Every other Wahlbezirk row stays.
Kind: two_votes. Contests "first_vote" (Wahlkreisstimmen, a candidate of each party in the Wahlkreis) and "second_vote" (Landesstimmen, the state lists), each the other's ref.
Options = the parties in the file's column order (2024: DIE LINKE, AfD, CDU, SPD, GRUENE, FDP, TIERSCHUTZ hier!, OEDP / Familie .., PIRATEN, MLPD, BUENDNIS DEUTSCHLAND, BSW, FAMILIE,
FREIE WAEHLER, WU; 2019: CDU, DIE LINKE, SPD, AfD, GRUENE, NPD, FDP, PIRATEN, Die PARTEI, KPD, TIERSCHUTZ hier!, BGE, DIE DIREKTE!, Blaue #TeamPetry Thueringen, Graue Panther, MLPD,
OEDP / Familie .., Gesundheitsforschung); independents (the "Einzelbewerber" columns, only in the first vote; one column in 2024, three in 2019) are summed in one option
"Einzelbewerber" (README rule 6, races). The "in %" columns are not read. A cell "-" in a vote column is a zero.
First-vote NaN: a party (or the independents together) with 0 votes at every poll of a Wahlkreis did not stand a candidate there (the file does not say who stood), NaN at all
polls of that Wahlkreis. Second-vote NaN: a party with 0 votes at every poll of the state.
Poll id = "<Wahlkreis>|<Kreis>|<Gemeinde>|<Wahlbezirk>" (unique). Municipality: Kreis + Gemeinde number. Ballot style: the Wahlkreis (candidates differ by Wahlkreis). Type of poll: the
Wahlkreis too (README rule 5: for two_votes a type lies inside one style; the 44 Wahlkreise hold under 150 polls each, so they are NOT pooled into "other types").
Totals: the publisher's own L and K rows of the same file; facts compares the polls' sums with them, for the state and each Wahlkreis (electors, voters, valid and invalid votes of both
votes, every party), and also checks that at every poll the party votes add up to the valid votes of that vote."""
from pathlib import Path

import numpy as np
import openpyxl

# folder: (file, first column of the party block, number of Einzelbewerber slots, what)
FILES = {"de-th-2024-09-01": ("LWInfoG12024.xlsx", 23, 1, "Germany, Thuringia, Landtag, 1 September 2024, by polling district (Wahlbezirk), first and second vote"),
         "de-th-2019-10-27": ("LWInfoG12019.xlsx", 20, 3, "Germany, Thuringia, Landtag, 27 October 2019, by polling district (Wahlbezirk), first and second vote")}


def val(v):
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        return 0.0 if s == "-" else (None if s == "" else float(s.replace(" ", "")))
    return float(v)


def read(root, arg="de-th-2024-09-01"):
    arg = arg or "de-th-2024-09-01"
    fn, p0, slots, what = FILES[arg]
    d = Path(root) / arg
    wb = openpyxl.load_workbook(d / fn, read_only=True, data_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    wb.close()
    h5 = rows[5]
    body = [r for r in rows[7:] if r and r[0] is not None]
    sat = [r[1] for r in body]
    polls = [r for r in body if r[1] is None]
    # 2024 only: columns "abgebend nach" (a Wahlbezirk whose votes were counted in another one) are filled for 22 rows that carry no figures at all: merged, dropped (README rule 1)
    merged = [r for r in polls if p0 == 23 and r[8] is not None] if p0 == 23 else []
    polls = [r for r in polls if r not in merged] if merged else polls
    n = len(polls)
    # party blocks: [WK abs, WK %, LS abs, LS %] from p0; 2024 and 2019 alike; then the Einzelbewerber slots (WK abs, WK %)
    parties = []
    i = p0
    while i + 3 < len(h5) and h5[i] and h5[i] != "Einzelbewerber":
        assert rows[4][i] == "Wahlkreisstimmen" and rows[4][i + 2] == "Landesstimmen" and h5[i] == h5[i + 2], (i, h5[i])
        parties.append((str(h5[i]), i, i + 2))
        i += 4
    ind = [i + 2 * k for k in range(slots)]
    assert all(h5[j] == "Einzelbewerber" for j in ind), [h5[j] for j in ind]
    col = {"el": 12 if p0 == 23 else 9, "voters": 16 if p0 == 23 else 13, "inv1": p0 - 4, "val1": p0 - 3, "inv2": p0 - 2, "val2": p0 - 1}
    ids = [f"{r[2]}|{r[3]}|{r[4]}|{r[5]}" for r in polls]
    assert len(set(ids)) == n, "polls ids repeat"
    wk = np.array([str(r[2]) for r in polls])
    style = [f"Wahlkreis {k}" for k in wk]
    muni = [f"{r[3]}|{r[4]}" for r in polls]
    o1 = [p for p, _, _ in parties] + ["Einzelbewerber"]
    o2 = [p for p, _, _ in parties]
    V1 = np.array([[val(r[a]) for _, a, _ in parties] + [sum(val(r[j]) or 0.0 for j in ind)] for r in polls], float)
    V2 = np.array([[val(r[b]) for _, _, b in parties] for r in polls], float)
    blank = int(np.isnan(V1).sum() + np.isnan(V2).sum())
    assert not blank, "a blank vote cell"
    nan1 = 0
    for k in set(wk):
        m = wk == k
        z = V1[m].sum(axis=0) == 0
        V1[np.ix_(m, z)] = np.nan
        nan1 += int(z.sum())
    z2 = V2.sum(axis=0) == 0
    V2[:, z2] = np.nan
    # checks against the publisher's own L and K rows of the same file
    def pub(r):
        out = {"el": val(r[col["el"]]), "voters": val(r[col["voters"]]), "val1": val(r[col["val1"]]), "inv1": val(r[col["inv1"]]), "val2": val(r[col["val2"]]), "inv2": val(r[col["inv2"]])}
        out["first"] = [val(r[a]) for _, a, _ in parties] + [sum(val(r[j]) or 0.0 for j in ind)]
        out["second"] = [val(r[b]) for _, _, b in parties]
        return out
    def mine(m):
        g = lambda c: float(sum((val(r[col[c]]) or 0.0) for r, k in zip(polls, m) if k))
        return {"el": g("el"), "voters": g("voters"), "val1": g("val1"), "inv1": g("inv1"), "val2": g("val2"), "inv2": g("inv2"),
                "first": [float(np.nansum(V1[m, j])) for j in range(V1.shape[1])], "second": [float(np.nansum(V2[m, j])) for j in range(V2.shape[1])]}
    def diff(a, b):
        out = {}
        for k in ("el", "voters", "val1", "inv1", "val2", "inv2"):
            if a[k] != b[k]:
                out[k] = (a[k], b[k])
        for k, names in (("first", o1), ("second", o2)):
            for nm, x, y in zip(names, a[k], b[k]):
                if x != y:
                    out[f"{k}:{nm}"] = (x, y)
        return out
    L = [r for r in body if r[1] == "L"][0]
    state = diff(mine(np.ones(n, bool)), pub(L))
    wk_bad = {}
    for r in body:
        if r[1] == "K":
            k = str(r[2])
            dd = diff(mine(wk == k), pub(r))
            if dd:
                wk_bad[k] = dd
    sum1 = np.nansum(V1, axis=1); sum2 = np.nansum(V2, axis=1)
    v1 = np.array([val(r[col["val1"]]) or 0.0 for r in polls]); v2 = np.array([val(r[col["val2"]]) or 0.0 for r in polls])
    from collections import Counter
    facts = {"rows_in_sheet": len(rows), "data_rows": len(body), "total_rows_dropped": {"how": "Satzart L (Land), K (Wahlkreis) and G (Gemeinde subtotal); Wahlbezirk rows have no Satzart",
                                                                                    "by_Satzart": dict(Counter(s for s in sat if s is not None))},
             "merged_wahlbezirke_dropped_no_figures": len(merged), "polls": n, "polls_numbered_9000_and_up_briefwahl": int(sum(1 for r in polls if int(r[5]) >= 9000)), "wahlkreise": len(set(wk)),
             "blank_vote_cells": blank, "first_vote_party_wahlkreis_pairs_read_as_NaN": nan1, "second_vote_parties_read_as_NaN": int(z2.sum()),
             "valid_first": float(np.nansum(V1)), "valid_second": float(np.nansum(V2)),
             "polls_where_first_vote_parties_do_not_add_to_valid_first": int((sum1 != v1).sum()), "polls_where_second_vote_parties_do_not_add_to_valid_second": int((sum2 != v2).sum()),
             "sums_differ_from_publisher_state_row": state, "wahlkreise_where_sums_differ_from_publisher": wk_bad,
             "equals_publisher": {"state_every_figure": not state, "all_44_wahlkreise_every_figure": not wk_bad}}
    tg = lambda c: np.array([(lambda v: np.nan if v is None else v)(val(r[col[c]])) for r in polls], float)  # blank = no figure; "-" is 0
    reg = tg("el"); reg = np.where(reg == 0, np.nan, reg)
    return {"turnout": {"registered": reg, "voters": tg("voters")}, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids, "muni": muni, "grp": style, "style": style,
            "contests": {"first_vote": {"opts": o1, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": o2, "V": V2, "ref": "first_vote"}}, "facts": facts}
