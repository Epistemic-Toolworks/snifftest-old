"""Germany, European Parliament elections of 2019 and 2014, results by polling district (Wahlbezirk), Bundeswahlleiterin.
arg: the vote's folder name: "de-nat-2019-05-26" (default) or "de-nat-2014-05-25".

Same publisher and idea as de_ew.py (2024), but the older zips differ: the 2019 csv is cp1252 with a 4-line title block
and an extra last column "Ungekuerzte Wahlbezirksbezeichnung" (a name); the 2014 csv is utf-8 with a 4-line title block
and no name column; neither has the 2024 column "Kennziffer zusammengelegte Urnenwahlbezirke" (handed-over districts).
They have "Kennziffer Briefwahlzugehoerigkeit" (the group of Gemeinden sharing one postal-vote board).

Kind: lists (one vote per voter, for a party list). Contest "lists", ref None. Options = the parties named in the file, in
column order, after the column "Gueltig". Ungueltig is not an option. Ballot: the lists are federal EXCEPT that the CDU
stands in every Land but Bavaria and the CSU only in Bavaria (the file shows it: CSU zero outside Bavaria, CDU zero in Bavaria).
Style = the Land; a party with 0 votes at every poll of a Land is NaN at all polls of that Land. Type of poll (README rule 5):
the Land (the file's Bezirksart cannot be used as type: it would not lie inside one style); no Land has under 150 polls.

Poll = one row = one Wahlbezirk (ordinary, postal 5, special 6, without details 8). Id = Land|Regierungsbezirk|Kreis|
Verbandsgemeinde|Gemeinde|Wahlbezirk|Bezirksart, plus "#2".. when the same key occurs again in the file (counted in facts: the
2014 file has 11 rows that repeat an earlier row's key; the rows carry different counts). Postal polls shared by several Gemeinden carry a Gemeinde code
starting 9 (2019) or 996-999 (2014); they are polls like any other.
Municipality: Land+Regierungsbezirk+Kreis+Gemeinde.
Rows dropped: none. No total, subtotal, void or handed-over rows exist in these files (the publisher's Hinweise_Wbz.pdf in the
zip describes none). Rows with no voters are kept and counted in facts.
Blank cell where a count belongs: 2019, column CSU, 11 postal polls in Rheinland-Pfalz (Land 07; Gemeinde 901, 902, 903, 905, 909) have a blank cell where
the 5470 other Rheinland-Pfalz rows have a number. The rows are kept and the blank is read as 0 (the row's party cells then add
up exactly to its Gueltig); the CSU is NaN in all of Rheinland-Pfalz anyway (no votes at any poll of that Land). Number cells
are otherwise plain digits (checked).
ref: None.

Totals: the publisher's own national result. 2019: ew19_kerg2.csv rows Gebietsart "Bund", Stimme 1 (Partei rows and the system
groups Waehler/-innen and Gueltige). 2014: ew14_kerg.csv row 99x "Bundesgebiet" (column 'Endgueltig' of each party, results by
Kreis; its 'Die PARTEI' is the polling-district file's 'DIE PARTEI'; its column Uebrige is blank, i.e. no votes). facts lists every party's sum of polls minus the official figure (empty = equal) and the voters and valid-vote sums."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (zip, member, encoding, key column that starts the header, official file, description)
FILES = {
    "de-nat-2019-05-26": ("de-nat-2019-05-26/ew19_wbz.zip", "ew19_wbz_ergebnisse.csv", "cp1252", "Land", "de-nat-2019-05-26/ew19_kerg2.csv",
                          "Germany, European Parliament, 26 May 2019, by polling district"),
    "de-nat-2014-05-25": ("de-nat-2014-05-25/ew14_wbz.zip", "EW14_Wbz_Ergebnisse.csv", "utf-8-sig", "Land", "de-nat-2014-05-25/ew14_kerg.csv",
                          "Germany, European Parliament, 25 May 2014, by polling district"),
}
KEY = ["Land", "Regierungsbezirk", "Kreis", "Verbandsgemeinde", "Gemeinde", "Wahlbezirk", "Bezirksart"]
LASTCOL = "Ungekürzte Wahlbezirksbezeichnung"


def _official(root, rel, arg):
    p = Path(root) / rel
    out = {}
    if arg == "de-nat-2019-05-26":
        k = pd.read_csv(p, sep=";", skiprows=9, encoding="utf-8-sig", dtype=str, keep_default_na=False)
        b = k[(k.Gebietsart == "Bund") & (k.Anzahl != "")]
        for _, r in b.iterrows():
            if r.Gruppenart == "Partei" and r.Stimme == "1":
                out[r.Gruppenname] = float(r.Anzahl)
            elif r.Gruppenart == "System-Gruppe" and r.Gruppenname in ("Wähler/-innen", "Gültige", "Ungültige", "Wahlberechtigte"):
                out[r.Gruppenname] = float(r.Anzahl)
    else:
        rows = [r for r in csv.reader(io.StringIO(p.read_bytes().decode("cp1252")), delimiter=";") if r and not r[0].startswith("#")]
        head = rows[0]
        nat = [r for r in rows[1:] if len(r) > 2 and r[1] == "Bundesgebiet"][0]
        for j in range(3, len(head) - 1, 2):  # each name has two columns: Endgueltig, Vorperiode
            assert head[j] == head[j + 1]
            if head[j].strip() and nat[j].strip():
                out[head[j].strip()] = float(nat[j])
        out["Wähler/-innen"] = out.pop("Wähler")
        out["DIE PARTEI"] = out.pop("Die PARTEI")  # the totals file writes "Die PARTEI", the polling-district file "DIE PARTEI"
    return out


def read(root, arg="de-nat-2019-05-26"):
    zp, member, enc, key, off, what = FILES[arg]
    with zipfile.ZipFile(Path(root) / zp) as z:
        lines = z.read(member).decode(enc).split("\n")
    h = [i for i, l in enumerate(lines[:12]) if l.replace('"', "").startswith(key + ";")][0]
    t = pd.read_csv(io.StringIO("\n".join(lines[h:])), sep=";", dtype=str, keep_default_na=False)
    t.columns = [c.strip() for c in t.columns]
    cols = list(t.columns)
    end = cols.index(LASTCOL) if LASTCOL in cols else len(cols)
    parties = cols[cols.index("Gültig") + 1:end]
    facts = {"rows_in_file": len(t), "dropped_rows": 0}
    X = t[parties + ["Gültig", "Ungültig", "Wähler (B)"]].apply(lambda s: s.str.strip())
    blank = X == ""
    facts["blank_vote_cells_read_as_0"] = int(blank.values.sum())
    facts["blank_cells_by_column_and_land"] = {f"{c}|Land {l}": int(n) for c in X.columns for l, n in blank[c][blank[c]].groupby(t["Land"][blank[c]]).size().items()}
    X = X.mask(blank, "0")
    assert X.apply(lambda s: s.str.fullmatch(r"\d+")).all().all(), "non-digit vote cells"
    X = X.astype(float)
    V = X[parties].values; valid = X["Gültig"].values; voters = X["Wähler (B)"].values
    facts["rows_with_no_voters_kept"] = int((voters == 0).sum())
    facts["rows_where_party_cells_differ_from_Gueltig"] = int((V.sum(axis=1) != valid).sum())
    occ = t.groupby(KEY, sort=False).cumcount().values
    ids = ["|".join(str(t[k].iat[i]).strip() for k in KEY) + (f"#{occ[i] + 1}" if occ[i] else "") for i in range(len(t))]
    facts["rows_with_repeated_key_suffixed"] = int((occ > 0).sum())
    style = t["Land"].str.strip().values
    muni = [f"{a}{b}{c}{d}" for a, b, c, d in zip(t["Land"], t["Regierungsbezirk"], t["Kreis"], t["Gemeinde"])]
    s = pd.DataFrame(V).groupby(style).transform("sum").values
    V = np.where(s == 0, np.nan, V)
    facts["polls"] = len(t)
    facts["parties"] = len(parties)
    facts["parties_NaN_in_some_land"] = {parties[j]: sorted(set(style[np.isnan(V[:, j])])) for j in range(len(parties)) if np.isnan(V[:, j]).any()}
    facts["valid_votes_sum"] = float(valid.sum())
    o = _official(root, off, arg)
    d = {p: float(np.nansum(V[:, j])) - o[p] for j, p in enumerate(parties) if p in o and np.nansum(V[:, j]) != o[p]}
    facts["official_national_compare"] = {
        "source": off, "parties_matched": sum(p in o for p in parties), "parties_not_in_official": [p for p in parties if p not in o],
        "official_parties_not_in_file": [p for p in o if p not in parties and p not in ("Wähler/-innen", "Gültige", "Ungültige", "Wahlberechtigte")],
        "differ": d, "official_valid": o.get("Gültige"), "file_valid": float(valid.sum()),
        "official_voters": o.get("Wähler/-innen"), "file_voters": float(voters.sum())}
    reg = t["Wahlberechtigte (A)"].str.strip().replace("", "0").astype(float).values  # file cells A and B; 0 electors at a postal poll = none of its own: NaN
    turnout = {"registered": np.where(reg == 0, np.nan, reg), "voters": voters}
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": muni, "grp": list(style), "style": list(style),
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
