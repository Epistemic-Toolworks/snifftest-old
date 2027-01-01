"""Austria, City of Vienna (Wien), results by Sprengel (polling district), Stadt Wien open government data (data.gv.at / wien.gv.at "Wahlergebnisse"), one csv per vote of the
new layout. arg: the data folder's name (FILES): at-vie-2025-04-27 (Gemeinderatswahl, 27 April 2025), at-vie-2024-09-29 (Nationalratswahl 2024, Vienna only),
at-vie-2024-06-09 (Europawahl 2024, Vienna only), at-vie-2022-10-09 (Bundespraesidentenwahl 2022, Vienna only).
File: GR251.csv / NR241.csv / EU241.csv / BP221.csv (windows-1252, ";"-separated, one header, a trailing empty column). Columns Kurzbezeichnung, Langbezeichnung, Timestamp,
NUTS1-3, Typ (Wien / Wahlkreis / Bezirk / Sprengel), [Landeswahlkreis,] Wahlkreis, Bezirk, DistrictCode, Sprengelnummer, Stimmtyp, ErfassungseinheitTyp, Wahlberechtigte, Abgegebene Stimmen,
Ungueltige Stimmen, then one column per list or candidate, Status. The file holds the polls and, in the same rows, the publisher's own totals (see below).
Kind: lists (one contest, the same options at every poll; the 2022 presidential vote is one round with seven candidates). Options = the list / candidate columns as named,
in the file's order. Not options: Wahlberechtigte, Abgegebene Stimmen, Ungueltige Stimmen. A blank list cell is NaN (the list did not stand in that Wahlkreis; counted in facts and
checked to be the same inside each Wahlkreis); a "0" is a count.
Polls = the rows with Stimmtyp "Parteistimmen" / "Personenstimmen": every Sprengel row (Typ Sprengel; a Sprengel row of election-day votes), plus the postal and absentee-card counting
units the file gives as rows of their own (ErfassungseinheitTyp "Briefwahlstimmen", "Wahlkartenstimmen OE" and, for the National Council vote, "(Brief-)Wahlkartenauszaehlung Landeswahlbehoerde"
at the level of a Wahlkreis): they are polls with their own type (README rule 1: advance and mail polls stay). Rows dropped: the rows with no Stimmtyp (the totals of Wien, each Wahlkreis
and each Bezirk: they are the publisher's totals, recognised by the empty Stimmtyp) and, in the National Council file, the one row of type "Nicht zuordenbare ungueltige Stimmen" (87 invalid ballots
with no list votes at all; void). Counts in facts.
Municipality: the Bezirk (23 Gemeindebezirke); for a counting unit at Wahlkreis level the Wahlkreis. Ballot style and type: Gemeinderatswahl: the Wahlkreis (the lists differ by Wahlkreis:
three small lists stand in some only) and the type is the style (README rule 5, a type lies inside one style). The other three votes have the same options everywhere in Vienna: style "all",
type = the file's own unit type ("Sprengel", "Briefwahlstimmen", ...), a type under 150 polls "other types".
Totals: the publisher's total rows of the same file (Wien, 17-ish Wahlkreise, 23 Bezirke): facts compares the sums of the polls with each, per option, and the Wien row's electors / ballots / invalid.
(Electors are not summed: the postal rows repeat a larger electorate.) The Status column says "Endergebnis ..." on the total rows."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"at-vie-2025-04-27": ("GR251.csv", "Austria, Vienna, municipal council (Gemeinderat), 27 April 2025, by Sprengel", True),
         "at-vie-2024-09-29": ("NR241.csv", "Austria, Vienna part of the National Council election, 29 September 2024, by Sprengel", False),
         "at-vie-2024-06-09": ("EU241.csv", "Austria, Vienna part of the European Parliament election, 9 June 2024, by Sprengel", False),
         "at-vie-2022-10-09": ("BP221.csv", "Austria, Vienna part of the Federal President election, 9 October 2022, by Sprengel", False)}


def read(root, arg="at-vie-2025-04-27"):
    arg = arg or "at-vie-2025-04-27"
    fn, what, by_wk = FILES[arg]
    d = pd.read_csv(Path(root) / arg / fn, sep=";", encoding="cp1252", dtype=str)
    d.columns = [c.strip() for c in d.columns]
    d = d.loc[:, [c for c in d.columns if c and not c.startswith("Unnamed")]]
    i0, i1 = list(d.columns).index("Ungültige Stimmen"), list(d.columns).index("Status")
    opts = list(d.columns[i0 + 1:i1])
    rows_in_file = len(d)
    num = lambda s: pd.to_numeric(d[s].str.replace(" ", ""), errors="raise")
    void = d.ErfassungseinheitTyp == "Nicht zuordenbare ungültige Stimmen"
    tot = d[d.Stimmtyp.isna()]
    P = d[d.Stimmtyp.notna() & ~void].reset_index(drop=True)
    n = len(P)
    V = P[opts].apply(lambda c: pd.to_numeric(c.str.replace(" ", ""), errors="raise")).values.astype(float)
    wk = P.Wahlkreis.fillna("").values
    unit = np.where(P.ErfassungseinheitTyp.isna(), "Sprengel", P.ErfassungseinheitTyp.fillna(""))
    key = np.where(P.DistrictCode.notna(), P.DistrictCode.fillna(""), P.Wahlkreis.fillna(""))
    nr = np.where(P.Sprengelnummer.notna(), P.Sprengelnummer.fillna(""), P.ErfassungseinheitTyp.fillna(""))
    ids = [f"{a}|{b}" for a, b in zip(key, nr)]
    assert len(set(ids)) == n, "poll ids repeat"
    muni = [b if isinstance(b, str) else w for b, w in zip(P.Bezirk, wk)]
    blank = int(np.isnan(V).sum())
    # blank cells must be the same for every poll of a Wahlkreis (a list that did not stand there); and a number must never sit next to a blank in the totals
    inconsistent = 0
    for w in set(wk):
        m = wk == w
        a = np.isnan(V[m])
        inconsistent += int(((a.any(axis=0)) & (~a.all(axis=0))).sum())
    if by_wk:
        style = [f"Wahlkreis {w}" for w in wk]
        grp = list(style)
    else:
        assert blank == 0
        style = ["all"] * n
        u = pd.Series(unit).value_counts()
        grp = [t if u[t] >= 150 else "other types" for t in unit]
    # publisher totals
    def tvec(r):
        return pd.to_numeric(pd.Series([str(x).replace(" ", "") if isinstance(x, str) else x for x in r[opts]]), errors="coerce").values
    diffs = {}
    def check(label, mask, row):
        got = np.where(np.isnan(V[mask]).all(axis=0), np.nan, np.nansum(V[mask], axis=0))
        pub = tvec(row)
        bad = {o: (None if np.isnan(g) else int(g), None if np.isnan(p) else int(p)) for o, g, p in zip(opts, got, pub) if not (np.isnan(g) and np.isnan(p)) and g != p}
        for c, col in (("Abgegebene Stimmen", "Abgegebene Stimmen"), ("Ungültige Stimmen", "Ungültige Stimmen")):
            g = float(pd.to_numeric(P.loc[mask, col].str.replace(" ", ""), errors="coerce").sum()); p = float(pd.to_numeric(str(row[col]).replace(" ", ""), errors="coerce"))
            if g != p:
                bad[c] = (int(g), int(p))
        if bad:
            diffs[label] = bad
    wien = tot[tot.Typ == "Wien"]
    assert len(wien) == 1
    check("Wien", np.ones(n, bool), wien.iloc[0])
    # the Wien row also counts the dropped void row (invalid ballots with no list votes): add it back before calling a difference
    vc = int(pd.to_numeric(d[void]["Abgegebene Stimmen"].str.replace(" ", ""), errors="coerce").sum()); vi = int(pd.to_numeric(d[void]["Ungültige Stimmen"].str.replace(" ", ""), errors="coerce").sum())
    explained = {}
    if "Wien" in diffs and void.any():
        w = diffs["Wien"]
        if set(w) <= {"Abgegebene Stimmen", "Ungültige Stimmen"} and w.get("Abgegebene Stimmen", (0, 0))[1] - w.get("Abgegebene Stimmen", (0, 0))[0] == vc and w.get("Ungültige Stimmen", (0, 0))[1] - w.get("Ungültige Stimmen", (0, 0))[0] == vi:
            explained = {"Wien": diffs.pop("Wien"), "reason": f"the Wien row's ballots and invalid ballots include the dropped void row ({vc} ballots, {vi} invalid): polls + void row = publisher's figure"}
    for _, r in tot[tot.Typ == "Wahlkreis"].iterrows():
        check(f"Wahlkreis {r.Wahlkreis}", wk == r.Wahlkreis, r)
    dc = P.DistrictCode.fillna("").values
    for _, r in tot[tot.Typ == "Bezirk"].iterrows():
        check(f"Bezirk {r.DistrictCode}", dc == r.DistrictCode, r)
    facts = {"rows_in_file": rows_in_file, "total_rows_dropped": {"how": "rows with an empty Stimmtyp (Wien, Wahlkreis and Bezirk totals)", "by_Typ": {k: int(v) for k, v in tot.Typ.value_counts().items()}},
             "void_row_dropped": {"how": "ErfassungseinheitTyp = Nicht zuordenbare ungültige Stimmen: invalid ballots only, no list votes", "count": int(void.sum()), "invalid_ballots": int(pd.to_numeric(d[void]["Ungültige Stimmen"].str.replace(" ", ""), errors="coerce").sum())},
             "polls": n, "polls_by_unit_type": {k: int(v) for k, v in pd.Series(unit).value_counts().items()}, "wahlkreise": int(len(set(wk) - {""})),
             "blank_cells_read_as_NaN_not_on_ballot": blank, "options_with_blank_cells_that_are_not_blank_in_every_poll_of_the_wahlkreis": inconsistent,
             "valid_votes": float(np.nansum(V)), "publisher_Wien_row_valid_votes": float(np.nansum(tvec(wien.iloc[0]))),
             "sums_differ_from_publisher_total_rows": diffs, "differences_explained_by_the_dropped_void_row": explained, "equals_publisher": {"every_total_row_every_option": not diffs, "total_rows_checked": int(len(tot))}}
    # the file's own Wahlberechtigte / Abgegebene Stimmen cells; the postal and absentee-card counting units repeat a larger electorate, so they carry no electors figure of their own
    reg = pd.to_numeric(P["Wahlberechtigte"].str.replace(" ", ""), errors="coerce").to_numpy(float)
    reg = np.where(P.ErfassungseinheitTyp.isna().to_numpy(), reg, np.nan)
    vot = pd.to_numeric(P["Abgegebene Stimmen"].str.replace(" ", ""), errors="coerce").to_numpy(float)
    return {"turnout": {"registered": reg, "voters": vot}, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
