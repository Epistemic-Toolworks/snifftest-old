"""Germany, European Parliament election, results by polling district (Wahlbezirk), Bundeswahlleiterin.
arg: the vote's folder name: "de-nat-2024-06-09".

Kind: lists (one vote per voter, for a party list). Contest "lists", ref None. Options = the parties named in the file,
in the file's column order, between the column "gültig" and the optional long-name column. "ungültig" is not an option.
Ballot: the lists are federal EXCEPT that the CDU stands in every Land but Bavaria and the CSU only in Bavaria (the file
shows it: CSU has zero votes outside Bavaria, CDU zero in Bavaria). So the style is the Land, and a party with 0 votes
at every poll of a Land is NaN at all polls of that Land (CSU NaN in 15 Laender, CDU NaN in Bavaria). Every other
list is on the ballot in all 16 Laender. Type of poll (README rule 5): the style, i.e. the Land (the file's own
column Bezirksart, 0 ordinary / 5 postal / 6 special / 8 without details, is NOT used: the type must lie inside one
style, and each Land has over 150 polls so none is written "other types").

Poll = one row = one Wahlbezirk. Id = Land|Reg.-Bezirk|Kreis|Verbandsgemeinde|Gemeinde|Wahlbezirk|Bezirksart, plus "#2".. when
the same key is repeated in the same Gemeinde (postal polls numbered 000999 in a few Saxon Gemeinde codes starting 9;
the rows carry different counts). Postal polls shared by several Gemeinden carry a Gemeinde code starting 9.
Municipality: Land+Reg.-Bezirk+Kreis+Gemeinde (the file has no Wahlkreis: there is none at a European election).

Rows dropped (counted in facts): polling districts that handed their ballots over to another district (the file's
column "Kennziffer zusammengelegte Urnenwahlbezirke n. § 61 EuWO" is not 0000), recognised as: that Kennziffer != 0000
and voters == 0 and valid votes == 0 (all their cells are zero; their votes are in the receiving district, which has the
same Kennziffer). The publisher's notes for this vote do not describe them; the rule is the one its Bundestag notes
state for the same field. Rows with Kennziffer 0000 and no voters are kept. There are no total rows in this file.

Number cells: plain digits, except that the Saarland (Land 10) rows write numbers of 1000 or more with a thousands dot
("1.309" = 1309); 78 cells in 40 rows (party, valid, invalid and voter cells). A cell that matches digits.digits(3) is read with the dot removed. The check: each row's
party cells then add up to its "gültig" (without this fix 37 rows did not).
ref: None. facts: rows, drops, sums, and the comparison with the publisher's national totals (ew24_kerg2.csv)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"de-nat-2024-06-09": ("de-nat-2024-06-09/ew24_wbz.zip", "Wbz_EW24_Ergebnisse.csv", "de-nat-2024-06-09/ew24_kerg2.csv",
                               "Germany, European Parliament, 9 June 2024, by polling district")}
KEY = ["Land", "Reg.-Bezirk", "Kreis", "Verbandsgemeinde", "Gemeinde", "Wahlbezirk", "Bezirksart"]
THOU = re.compile(r"^\d{1,3}(\.\d{3})+$")


def read(root, arg="de-nat-2024-06-09"):
    zp, member, off, what = FILES[arg]
    with zipfile.ZipFile(Path(root) / zp) as z:
        b = z.read(member)
    t = pd.read_csv(io.BytesIO(b), sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    t.columns = [c.strip() for c in t.columns]
    cols = list(t.columns)
    kzname = [c for c in cols if c.startswith("Kennziffer zusammen")][0]
    parties = cols[cols.index("gültig") + 1:cols.index([c for c in cols if c.startswith("Optional")][0])]
    facts = {"rows_in_file": len(t)}
    X = t[parties + ["gültig", "ungültig", "Wählende"]].apply(lambda s: s.str.strip())
    thou = X.apply(lambda s: s.str.match(THOU))
    X = X.mask(thou, X.apply(lambda s: s.str.replace(".", "", regex=False)))
    facts["thousands_dot_cells_fixed"] = int(thou.values.sum())
    facts["thousands_dot_rows_by_land"] = t.loc[thou.any(axis=1), "Land"].value_counts().to_dict()
    assert X.apply(lambda s: s.str.fullmatch(r"\d+")).all().all(), "non-digit vote cells"
    X = X.astype(float)
    V = X[parties].values; valid = X["gültig"].values; voters = X["Wählende"].values
    giver = (t[kzname].values != "0000") & (voters == 0) & (valid == 0)
    facts["dropped_handed_over_to_another_district"] = int(giver.sum())
    facts["kept_zero_voter_rows_kennziffer_0000"] = int(((t[kzname].values == "0000") & (voters == 0)).sum())
    # turnout: the file's own cells "Wahlberechtigte" and "Wählende" (thousands dot fixed like the vote cells; 0 electors at a postal poll = none of its own: NaN)
    rg = t["Wahlberechtigte"].str.strip(); rg = rg.mask(rg.str.match(THOU), rg.str.replace(".", "", regex=False))
    assert rg.str.fullmatch(r"\d+").all(), "non-digit registered cells"
    rg = rg.astype(float).values[~giver]
    turnout = {"registered": np.where(rg == 0, np.nan, rg), "voters": voters[~giver]}
    t = t[~giver].reset_index(drop=True); V = V[~giver]; valid = valid[~giver]
    facts["rows_where_party_cells_differ_from_gueltig"] = int((V.sum(axis=1) != valid).sum())
    occ = t.groupby(KEY, sort=False).cumcount().values
    ids = ["|".join(str(t[k].iat[i]).strip() for k in KEY) + (f"#{occ[i] + 1}" if occ[i] else "") for i in range(len(t))]
    facts["rows_with_repeated_key_suffixed"] = int((occ > 0).sum())
    style = t["Land"].str.strip().values
    muni = [f"{a}{b}{c}{d}" for a, b, c, d in zip(t["Land"], t["Reg.-Bezirk"], t["Kreis"], t["Gemeinde"])]
    s = pd.DataFrame(V).groupby(style).transform("sum").values
    V = np.where(s == 0, np.nan, V)
    facts["polls"] = len(t)
    facts["parties"] = len(parties)
    facts["parties_NaN_in_some_land"] = {parties[j]: sorted(set(style[np.isnan(V[:, j])])) for j in range(len(parties)) if np.isnan(V[:, j]).any()}
    facts["valid_votes_sum"] = float(valid.sum())
    k = pd.read_csv(Path(root) / off, sep=";", skiprows=9, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    o = {r.Gruppenname: float(r.Anzahl) for _, r in k[(k.Gebietsart == "Bund") & (k.Stimme == "1") & (k.Anzahl != "")].iterrows()}
    d = {p: float(np.nansum(V[:, j])) - o[p] for j, p in enumerate(parties) if p in o and np.nansum(V[:, j]) != o[p]}
    facts["official_national_compare"] = {"parties_matched": sum(p in o for p in parties), "parties_not_in_official": [p for p in parties if p not in o],
                                          "differ": d, "official_valid": o.get("Gültige"), "file_valid": float(valid.sum())}
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": list(style), "style": list(style),
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
