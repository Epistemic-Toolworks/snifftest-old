"""Germany, Freistaat Sachsen, Landtag elections of 1 September 2019 and 1 September 2024, results by polling district (Wahlbezirk),
Statistisches Landesamt Sachsen (Landeswahlleiter). arg: the data folder's name (FILES): "de-sn-2024-09-01" (default) or "de-sn-2019-09-01".
Files: statistik-sachsen_LW24_endgErgebnisse_WBZ.xlsx / LW19_endgErgebnisse_WBZ.xlsx (sheet LW24_endgErgebnisse_WBZ / LW19_endgErgebnisse_WBZ: one row per
Wahlbezirk, the legend sheet describes the columns) and statistik-sachsen_LW24_endgErgebniss.xlsx / LW19_endgErgebnisse_Stand27092019.xlsx (the publisher's own
final results: sheet "...SN&WK" has the row of the Freistaat and one row per Wahlkreis). Columns "<party>_1" = first vote (Direktstimme, a candidate in each of the 60
Wahlkreise), "<party>_2" = second vote (Listenstimme, one state list); the "... in %" columns are not read.
Kind: two_votes. Contests "first_vote" and "second_vote", each the other's ref. Options = the party columns as the file names them (first-vote order, then
parties only in the second vote). Independents and local voter groups with no state list (2024: Daniel Richter, Ebermann Frank Gottfried, Loesungen fuer unsere Region,
parteilos und unabhaengig, Roland Voigt, Team Zastrow, Thomas Ender, WIR sind LEIPZIGER; 2019: Dr. Mueller, PRO CHEMNITZ, Schaar, Weil ich es kann,
WIR sind LEIPZIGER) are summed in one option "Einzelbewerber" (README rule 6, races: candidates with no party are summed in "other candidates"; they appear only in the first vote).
A cell "x" is the file's mark for a party that did not stand there (read as NaN, counted in facts); a first-vote party not standing in a Wahlkreis has x at every poll of it.
Not options: A1, A2, A3, Waehlende, B1, ungueltige_1/2, gueltige_1/2.
Poll = one row = one Wahlbezirk (WBZ-Art UB = Allgemeiner Wahlbezirk, BW = Briefwahlvorstand: both kept; a Briefwahl row has "x" in A1-A3 and Wahlberechtigte).
Id = AGS|WBZ-Art|WBZ-Nr (Gemeinde key, type, district number inside it: unique; WBZ-Nr alone repeats between Gemeinden in most of the file). Rows dropped: none; the file has no total rows (the totals are in the other workbook).
Municipality: AGS (Gemeinde key) of the row. Ballot style: the Wahlkreis (first-vote candidates differ by Wahlkreis). Type of poll: the Wahlkreis too (README rule 5:
for two_votes a type lies inside one style; the 60 Wahlkreise hold under 150 polls each, so they are NOT pooled into "other types"). The file's own type column
(UB / BW) is kept in facts only.
Totals: the publisher's own Freistaat row (and the 60 Wahlkreis rows) of the final-results workbook; facts compares the polls' sums with it: electors, voters, valid votes
and the votes of every party in both votes, for the state and for every Wahlkreis, and says where it differs (and by how much)."""
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"de-sn-2024-09-01": ("statistik-sachsen_LW24_endgErgebnisse_WBZ.xlsx", "LW24_endgErgebnisse_WBZ", "statistik-sachsen_LW24_endgErgebniss.xlsx", "LW24_endgErgebnisse_SN&WK",
                              "Germany, Saxony, Landtag, 1 September 2024, by polling district (Wahlbezirk), first and second vote",
                              {"Daniel Richter", "Ebermann, Frank Gottfried", "Lösungen für unsere Region", "parteilos und unabhängig", "Roland Voigt", "Team Zastrow", "Thomas Ender", "WIR sind LEIPZIGER"}),
         "de-sn-2019-09-01": ("LW19_endgErgebnisse_WBZ.xlsx", "LW19_endgErgebnisse_WBZ", "LW19_endgErgebnisse_Stand27092019.xlsx", "LW19_endgErgebnisse_SN&WK",
                              "Germany, Saxony, Landtag, 1 September 2019, by polling district (Wahlbezirk), first and second vote",
                              {"Dr. Müller", "PRO CHEMNITZ", "Schaar", "Weil ich es kann", "WIR sind LEIPZIGER"})}
NOT_OPTIONS = {"ungültige_1", "gültige_1", "ungültige_2", "gültige_2"}


def sheet(path, name):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb[name].iter_rows(values_only=True))
    wb.close()
    return rows


def num(v):
    """number, or None for a blank, or 'x' for the file's not-there mark."""
    if v is None or (isinstance(v, str) and v.strip() == ""):
        return None
    if isinstance(v, str):
        return "x" if v.strip().lower() == "x" else float(v.replace(" ", ""))
    return float(v)


def read(root, arg="de-sn-2024-09-01"):
    arg = arg or "de-sn-2024-09-01"
    wbz, wsh, tot, tsh, what, indep = FILES[arg]
    d = Path(root) / arg
    rows = sheet(d / wbz, wsh)
    h = list(rows[0])
    body = [r for r in rows[1:] if r and r[0] is not None]
    ix = {}
    for i, c in enumerate(h):
        if c is not None:
            ix.setdefault(c, i)      # "Ebene" occurs twice in 2024; the first is kept, none is read
    c1 = [c for c in h if isinstance(c, str) and c.endswith("_1") and c not in NOT_OPTIONS]
    c2 = [c for c in h if isinstance(c, str) and c.endswith("_2") and c not in NOT_OPTIONS]
    n = len(body)
    col = lambda name: [r[ix[name]] for r in body]
    ids = [f"{a}|{t}|{v}" for a, t, v in zip(col("AGS"), col("WBZ-Art"), col("WBZ-Nr"))]
    assert len(set(ids)) == n, "polls ids repeat"
    wk = [str(int(float(v))) for v in col("WK-Nr")]
    style = [f"Wahlkreis {int(k):02d}" for k in wk]
    ags = [str(v) for v in col("AGS")]
    art = col("WBZ-Art")
    blank = {"first_vote": 0, "second_vote": 0}
    xs = {"first_vote": 0, "second_vote": 0}
    # the first-vote columns of independents and local groups are summed into one option
    def build(cols, key, indep_names):
        opts, parts = [], []
        for c in cols:
            nm = c[:-2]
            if nm in indep_names:
                continue
            opts.append(nm); parts.append([c])
        ind = [c for c in cols if c[:-2] in indep_names]
        if ind:
            opts.append("Einzelbewerber"); parts.append(ind)
        V = np.full((n, len(opts)), np.nan)
        for j, group in enumerate(parts):
            acc = np.zeros(n); anyv = np.zeros(n, bool); allx = np.ones(n, bool)
            for c in group:
                for i, r in enumerate(body):
                    v = num(r[ix[c]])
                    if v == "x":
                        xs[key] += 1
                    elif v is None:
                        blank[key] += 1
                        allx[i] = False
                    else:
                        acc[i] += v; anyv[i] = True; allx[i] = False
            V[:, j] = np.where(anyv, acc, np.nan)
        return opts, V
    o1, V1 = build(c1, "first_vote", indep)
    o2, V2 = build(c2, "second_vote", set())
    # first vote: a party with 0 votes at every poll of a Wahlkreis did not stand there unless the file says "x" (checked in facts); we read x as NaN only
    wk_arr = np.array(wk)
    zero_not_x = 0
    for j in range(V1.shape[1]):
        for k in set(wk):
            m = wk_arr == k
            if np.isfinite(V1[m, j]).all() and V1[m, j].sum() == 0:
                zero_not_x += 1
    # publisher totals
    trows = sheet(d / tot, tsh)
    th = list(trows[0]); tix = {c: i for i, c in enumerate(th) if c is not None}
    sn = [r for r in trows[1:] if r and r[1] == "SN"][0]
    wkr = {str(int(float(r[2]))): r for r in trows[1:] if r and r[1] == "WK"}
    tcol = lambda r, c: num(r[tix[c]]) if c in tix else None
    diffs = {}
    def compare(label, mask, row):
        out = {}
        for key, cols, V, opts in (("first_vote", c1, V1, o1), ("second_vote", c2, V2, o2)):
            for j, o in enumerate(opts):
                src = [c for c in cols if (c[:-2] == o or (o == "Einzelbewerber" and c[:-2] in indep))]
                pub = [tcol(row, c) for c in src]
                got = np.nansum(V[mask, j]) if np.isfinite(V[mask, j]).any() else None
                if got is None:
                    if any(isinstance(p, float) and p > 0 for p in pub):
                        out[f"{key}:{o}"] = ("no votes read", pub)
                    continue
                p = sum(x for x in pub if isinstance(x, float))
                if p != got:
                    out[f"{key}:{o}"] = (int(got), int(p))
        for c, name in (("Wahlberechtigte", "electors"), ("Wähler", "voters"), ("gültige_1", "valid_1"), ("gültige_2", "valid_2"), ("ungültige_1", "invalid_1"), ("ungültige_2", "invalid_2")):
            got = sum(x for x in (num(r[ix[c]]) for r, m in zip(body, mask) if m) if isinstance(x, float))
            p = tcol(row, c)
            if p != got:
                out[name] = (int(got), p)
        return out
    all_mask = np.ones(n, bool)
    state = compare("state", all_mask, sn)
    wk_bad = {}
    for k, r in wkr.items():
        dd = compare(k, wk_arr == k, r)
        if dd:
            wk_bad[k] = dd
    types = {}
    for a in art:
        types[a] = types.get(a, 0) + 1
    facts = {"rows_in_file": len(rows) - 1, "total_rows_dropped": {"how": "none: the file has no total rows", "count": 0},
             "polls": n, "types_in_file_not_used": types, "wahlkreise": len(set(wk)),
             "x_cells_read_as_NaN": xs, "blank_cells_read_as_NaN": blank,
             "valid_first": float(np.nansum(V1)), "valid_second": float(np.nansum(V2)),
             "publisher_valid_first_second": [tcol(sn, "gültige_1"), tcol(sn, "gültige_2")],
             "party_wahlkreis_pairs_with_zero_votes_everywhere_but_not_marked_x": zero_not_x,
             "sums_differ_from_publisher_state_row": state, "wahlkreise_where_sums_differ_from_publisher": wk_bad,
             "equals_publisher": {"state_every_figure": not state, "all_60_wahlkreise_every_figure": not wk_bad}}
    tv = lambda c: np.array([(lambda v: v if isinstance(v, float) else np.nan)(num(r[ix[c]])) for r in body], float)  # blank or "x" = no figure
    reg = tv("Wahlberechtigte"); reg = np.where(reg == 0, np.nan, reg)
    return {"turnout": {"registered": reg, "voters": tv("Wähler")}, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids, "muni": ags, "grp": style, "style": style,
            "contests": {"first_vote": {"opts": o1, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": o2, "V": V2, "ref": "first_vote"}}, "facts": facts}
