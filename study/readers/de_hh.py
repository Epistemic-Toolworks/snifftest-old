"""Germany, Hamburg, Buergerschaft (state parliament) election of 2 March 2025, Landesstimmen (state-list votes) by polling district
(Wahlbezirk), Statistikamt Nord for the Landeswahlleitung. arg: "de-hh-2025-03-02" (the only one).
Files: ergebnis-download-land.csv (the publisher's result export, Landesstimmen, one row per polling district),
Landesliste_F_Feldbezeichner.xlsx (publisher's key from field names F1.. to party names), ergebnisse_land_02000000.html (the publisher's
Land result page). ergebnis-download-wahlkreis.csv (Wahlkreisstimmen, candidate lists that differ by Wahlkreis) is in the folder but NOT read.

Kind: lists. One contest "lists", ref None. A Hamburg voter has FIVE Landesstimmen, which can be cumulated on candidates and split among
parties (panachage), so the numbers are whole numbers of VOTES, not voters (like the Swiss party votes in ch_nr.py); "Stimmen gueltige (F)"
is the total of them. Options = the 16 parties, one per field "F1".."F16" = the party's GESAMTSTIMMEN (list votes + personal votes + Heilungs
votes), named from the Feldbezeichner sheet (row 8, text "GESAMSTIMMEN (<party>)"), in field order. The fields F<k>_H, F<k>_0, F<k>_P and
the candidate fields F<k>_<n> are parts of the party total, not options. Spoiled ballots (Stimmzettel ungueltig) are not options.
Poll = one row = one Stimmbezirk (STIMMBEZIRK, 1269) or Briefwahlbezirk (BRIEFWAHLBEZIRK, 703), keyed by Erfassungsgebietsnummer (unique).
Rows dropped: none. The file has no total rows; the columns "Ausgezaehlt abweichend Gebiet/AGS" (counted elsewhere) are empty in all rows and
"Ausbleibend" is "N" in all rows. Rows with no ballots (Waehler 0: 'Stimmzettel gesamt' 0) are kept and counted in facts.
Municipality: the Stadtteil. Ballot style: "all" (one state list ballot; all 16 parties stand everywhere). Type of poll: the file's own
column Erfassungsgebietsart.
Totals: the publisher's Land page ergebnisse_land_02000000.html (Landesliste, party Anzahl = the party's total votes; "Gueltige Stimmen
Landesliste"). facts compares the sum of the polls with it for each party and the valid votes."""
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-hh-2025-03-02"


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    t = pd.read_csv(d / "ergebnis-download-land.csv", sep=";", dtype=str, keep_default_na=False, encoding="utf-8")
    fb = pd.read_excel(d / "Landesliste_F_Feldbezeichner.xlsx", header=None, dtype=object)
    names = {}
    for code, txt in zip(fb.iloc[5], fb.iloc[7]):
        m = re.fullmatch(r"F(\d+)", str(code))
        if m:
            nm = re.fullmatch(r"GESAMSTIMMEN \((.*)\)", str(txt).strip())
            assert nm, (code, txt)
            names[str(code)] = nm.group(1)
    codes = [c for c in t.columns if re.fullmatch(r"F\d+", c)]
    assert codes == list(names), "field order differs from the key"
    X = t[codes + ["Stimmen gueltige (F)", "Waehler gesamt (B)", "Stimmzettel gesamt (B4)"]].apply(lambda s: s.str.strip())
    assert X.apply(lambda s: s.str.fullmatch(r"\d+")).all().all(), "non-digit or blank vote cell"
    X = X.astype(float)
    V = X[codes].values; fv = X["Stimmen gueltige (F)"].values
    ids = [str(a).strip() for a in t["Erfassungsgebietsnummer"]]
    assert len(set(ids)) == len(ids)
    typ = t["Erfassungsgebietsart"].str.strip().values
    facts = {"rows_in_file": len(t), "dropped_rows": 0, "rows_with_no_ballots_kept": int((X["Stimmzettel gesamt (B4)"].values == 0).sum()),
             "rows_where_party_totals_differ_from_Stimmen_gueltige": int((V.sum(axis=1) != fv).sum()),
             "types": pd.Series(typ).value_counts().to_dict(), "votes_not_voters": "5 votes per voter; valid votes sum below",
             "valid_votes_sum": float(fv.sum()), "ausgezaehlt_abweichend_nonempty_rows": int((t["Ausgezaehlt abweichend Gebiet"].str.strip() != "").sum())}
    # publisher's Land page
    page = (d / "ergebnisse_land_02000000.html").read_text(encoding="utf-8")
    off, validv = {}, None
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        th = re.search(r"<th[^>]*>(.*?)</th>", r, flags=re.S); tds = re.findall(r'<td[^>]*data-sort="([^"]*)"', r)
        if th and tds and re.fullmatch(r"\d+", tds[0] or "x"):
            lab = html.unescape(re.sub("<[^>]+>", "", th.group(1))).strip()
            if lab == "Gültige Stimmen Landesliste": validv = float(tds[0])
            elif len(tds) >= 5 and lab not in off: off[lab] = float(tds[0])
    pn = [names[c] for c in codes]
    diff = {p: float(V[:, j].sum()) - off[p] for j, p in enumerate(pn) if p in off and V[:, j].sum() != off[p]}
    facts["official_land_compare"] = {"source": "ergebnisse_land_02000000.html", "parties_matched": sum(p in off for p in pn),
                                      "parties_not_in_official": [p for p in pn if p not in off], "differ": diff,
                                      "official_valid_votes": validv, "file_valid_votes": float(fv.sum())}
    return {"name": arg, "tested_on": "Germany, Hamburg Buergerschaft, 2 March 2025, Landesstimmen by polling district (5 votes per voter)",
            "kind": "lists", "ids": ids, "muni": list(t["Stadtteil"].str.strip()), "grp": list(typ), "style": ["all"] * len(t),
            "contests": {"lists": {"opts": pn, "V": V, "ref": None}}, "facts": facts}
