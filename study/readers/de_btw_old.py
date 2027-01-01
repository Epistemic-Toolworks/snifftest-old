"""Germany, Bundestag elections of 2013 and 2009, results by polling district (Wahlbezirk), published by the Bundeswahlleiterin.
arg: the vote's folder name: "de-nat-2013-09-22" (default) or "de-nat-2009-09-27".

Same publisher and same idea as de_btw.py, but these two older zips have a different layout: two csv files
(Erststimmen and Zweitstimmen, same rows in the same order), a title block of 3 lines before the header, no
"Kennziffer Urnenwahlbezirke" column, no "Ungekuerzte Wahlbezirksbezeichnung" column, and an extra column
"Kennziffer Briefwahlzugehoerigkeit" (the group of Gemeinden sharing one postal-vote board).

Kind: two_votes. First vote (Erststimme, a candidate, named by party) and second vote (Zweitstimme, a state list).
Contests "first_vote" and "second_vote", each the other's ref. Options = the parties as the files name them, in the
first-vote file's order, then parties that appear only in the second-vote file. A party with no column in one vote is NaN
in that contest everywhere (2013 first vote has no PSG, DIE RECHTE, DIE FRAUEN, Partei der Nichtwaehler; 2009 second vote
has no Uebrige; the first-vote 2009 column "Uebrige" = candidates of no listed party, kept as an option because votes go to it).
Not options: Wahlberechtigte (A, A1, A2, A3), Waehler (B, B1), Ungueltig, Gueltig.

Poll = one row = one Wahlbezirk (ordinary Bezirksart 0, postal 5, special 6, "without details" 8). Id = Wahlkreis|Land|
Regierungsbezirk|Kreis|Verbandsgemeinde|Gemeinde|Wahlbezirk|Bezirksart, plus "#2", "#3" when the same key occurs again
(counted in facts). Postal polls shared by several Gemeinden carry a Gemeinde code 996-999; they are polls like any other.
Rows dropped: none. The files have no total, subtotal, void or handed-over rows (the publisher's notes, Hinweise_Wbz.pdf in the
zip, describe no such rows; the 2017 field "Kennziffer Urnenwahlbezirke" for handed-over districts does not exist in these
files). Rows with no voters (Waehler 0) are kept and counted in facts.
Municipality: Wahlkreis|Land+Regierungsbezirk+Kreis+Gemeinde. Ballot style: the Wahlkreis. A party with 0 votes at every poll
of a Wahlkreis in a contest is NaN at all polls of that Wahlkreis (the file does not say who was on the ballot). Type of poll
(README rule 5): the style, i.e. the Wahlkreis; a Wahlkreis with under 150 polls is written "other types".
Number cells are plain digits (checked: no blank, no other character). ref: each vote's ref is the other vote.

Totals: the publisher's own file btw13_kerg.csv / btw09_kerg.csv (results by Wahlkreis, with a row "Bundesgebiet" = the
national result, endgueltig). facts compares the sum of the polls with that national row for every party in both votes,
and the voters and valid votes; any difference is listed. Four 2013 columns carry other names in the totals file
(Bergpartei=B, NEIN=NEIN!, WGr/EB=Übrige, Partei der Nichtwähler=Nichtwähler); matched by that alias table."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (zip, [first-vote member, second-vote member], kerg file, description)
FILES = {
    "de-nat-2013-09-22": ("de-nat-2013-09-22/btw13_wbz.zip", ["BTW13_Erststimmen_Wahlbezirke.csv", "BTW13_Zweitstimmen_Wahlbezirke.csv"],
                          "de-nat-2013-09-22/btw13_kerg.csv", "Germany, Bundestag, 22 September 2013, by polling district"),
    "de-nat-2009-09-27": ("de-nat-2009-09-27/btw09_wbz.zip", ["BTW09_Erststimmen_Wbz.csv", "BTW09_Zweitstimmen_Wbz.csv"],
                          "de-nat-2009-09-27/btw09_kerg.csv", "Germany, Bundestag, 27 September 2009, by polling district"),
}
# the publisher's totals file names four 2013 columns differently from the polling-district file (same votes: the sums are equal)
ALIAS = {"Bergpartei": "B", "NEIN": "NEIN!", "WGr/EB": "Übrige", "Partei der Nichtwähler": "Nichtwähler"}
KEY = ["Wahlkreis", "Land", "Regierungsbezirk", "Kreis", "Verbandsgemeinde", "Gemeinde", "Wahlbezirk", "Bezirksart"]
NONPARTY = {"Wahlberechtigte (A)", "Wahlberechtigte ohne Sperrvermerk (A1)", "Wahlberechtigte mit Sperrvermerk (A2)",
            "Wahlberechtigte nach § 25 Abs. 2 BWO (A3)", "Wähler (B)", "Wähler mit Wahlschein (B1)", "Ungültig", "Gültig"}


def _table(zf, member):
    b = zf.read(member)
    txt = b.decode("utf-8-sig")
    lines = txt.split("\n")
    h = [i for i, l in enumerate(lines[:12]) if l.startswith('"Wahlkreis"')][0]
    t = pd.read_csv(io.StringIO("\n".join(lines[h:])), sep=";", dtype=str, keep_default_na=False)
    t.columns = [c.strip() for c in t.columns]
    return t


def _num(df, cols):
    X = df[cols].apply(lambda s: s.str.strip())
    assert X.apply(lambda s: s.str.fullmatch(r"\d+")).all().all(), "non-digit or blank cell"
    return X.astype(float).values


def _official(root, rel):
    """kerg file: header row 'Nr;Gebiet;gehoert;<group>;;;;...'; each group has 4 columns:
    first vote final, first vote previous election, second vote final, second vote previous. Row 'Bundesgebiet' = national."""
    raw = Path(root, rel).read_bytes().decode("cp1252")
    rows = [r for r in csv.reader(io.StringIO(raw), delimiter=";") if r and not r[0].startswith("#")]
    head = rows[0]
    nat = [r for r in rows[1:] if len(r) > 2 and r[1] == "Bundesgebiet"][0]
    out = {}
    for j in range(3, len(head)):
        if head[j].strip():
            for v, off in (("1", 0), ("2", 2)):
                x = nat[j + off].strip() if j + off < len(nat) else ""
                out[(v, head[j].strip())] = float(x) if x else None
    return out


def read(root, arg="de-nat-2013-09-22"):
    zp, members, off, what = FILES[arg]
    facts = {}
    with zipfile.ZipFile(Path(root) / zp) as z:
        te, tz = [_table(z, m) for m in members]
    for t in (te, tz):
        t["_occ"] = t.groupby(KEY, sort=False).cumcount()
    facts["rows_in_file"] = {"first_vote_file": len(te), "second_vote_file": len(tz)}
    m = te[KEY + ["_occ"]].reset_index().merge(tz[KEY + ["_occ"]].reset_index(), on=KEY + ["_occ"], how="outer", indicator=True, suffixes=("_e", "_z"))
    assert (m["_merge"] == "both").all() and len(m) == len(te) == len(tz), "first/second vote files do not join one to one"
    te = te.iloc[m["index_e"].values].reset_index(drop=True)
    tz = tz.iloc[m["index_z"].values].reset_index(drop=True)
    e_par = [c for c in te.columns if c not in KEY and c not in NONPARTY and c not in ("Kennziffer Briefwahlzugehörigkeit", "_occ")]
    z_par = [c for c in tz.columns if c not in KEY and c not in NONPARTY and c not in ("Kennziffer Briefwahlzugehörigkeit", "_occ")]
    E = _num(te, e_par); Z = _num(tz, z_par)
    ev = _num(te, ["Gültig"])[:, 0]; zv = _num(tz, ["Gültig"])[:, 0]
    bw = _num(te, ["Wähler (B)"])[:, 0]
    assert (bw == _num(tz, ["Wähler (B)"])[:, 0]).all() and (_num(te, ["Ungültig"]) >= 0).all()
    facts["dropped_rows"] = 0
    facts["rows_with_no_voters_kept"] = int((bw == 0).sum())
    facts["rows_where_party_cells_differ_from_Gueltig"] = {"first": int((E.sum(axis=1) != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())}
    occ = te["_occ"].values
    ids = ["|".join(str(te[k].iat[i]).strip() for k in KEY) + (f"#{occ[i] + 1}" if occ[i] else "") for i in range(len(te))]
    facts["rows_with_repeated_key_suffixed"] = int((occ > 0).sum())
    style = te["Wahlkreis"].str.strip().values
    muni = [f"{w}|{a}{b}{c}{d}" for w, a, b, c, d in zip(style, te["Land"], te["Regierungsbezirk"], te["Kreis"], te["Gemeinde"])]
    opts = list(dict.fromkeys(e_par + z_par))
    n = len(te)

    def build(M, names):
        V = np.full((n, len(opts)), np.nan)
        for j, nm in enumerate(names):
            V[:, opts.index(nm)] = M[:, j]
        s = pd.DataFrame(V).groupby(style).transform("sum").values
        return np.where(s == 0, np.nan, V)
    contests = {"first_vote": {"opts": opts, "V": build(E, e_par), "ref": "second_vote"},
                "second_vote": {"opts": opts, "V": build(Z, z_par), "ref": "first_vote"}}
    cnt = pd.Series(style).value_counts()
    small = set(cnt[cnt < 150].index)
    grp = ["other types" if s in small else s for s in style]
    facts.update({"polls": n, "wahlkreise": int(len(cnt)), "wahlkreise_under_150_polls_written_other_types": len(small),
                  "parties_only_in_first_vote": [o for o in opts if o not in z_par], "parties_only_in_second_vote": [o for o in opts if o not in e_par],
                  "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()),
                  "party_cells_first_sum": float(E.sum()), "party_cells_second_sum": float(Z.sum())})
    o = _official(root, off)
    cmp = {"source": off + " row Bundesgebiet", "matched": 0, "differ": {}, "in_file_not_in_official": [], "official_not_in_file": []}
    for stim, names, M in (("1", e_par, E), ("2", z_par, Z)):
        for j, nm in enumerate(names):
            on = nm if (stim, nm) in o else ALIAS.get(nm, nm)
            if (stim, on) in o:
                cmp["matched"] += 1
                ov = o[(stim, on)] or 0.0
                d = float(M[:, j].sum()) - ov
                if d:
                    cmp["differ"][f"{stim}:{nm}"] = d
            else:
                cmp["in_file_not_in_official"].append(f"{stim}:{nm}={int(M[:, j].sum())}")
        for (s2, nm), v in o.items():
            if s2 == stim and nm not in names and nm not in [ALIAS.get(x) for x in names] and nm not in ("Wahlberechtigte", "Wähler", "Ungültige", "Gültige") and v:
                cmp["official_not_in_file"].append(f"{stim}:{nm}={int(v)}")
    cmp["voters_file_vs_official"] = [float(bw.sum()), o.get(("1", "Wähler"))]
    cmp["valid_first_file_vs_official"] = [float(ev.sum()), o.get(("1", "Gültige"))]
    cmp["valid_second_file_vs_official"] = [float(zv.sum()), o.get(("2", "Gültige"))]
    facts["official_national_totals_compare"] = cmp
    reg = _num(te, ["Wahlberechtigte (A)"])[:, 0]  # the file's own cells A and B; 0 electors at a postal poll = none of its own: NaN
    turnout = {"registered": np.where(reg == 0, np.nan, reg), "voters": bw}
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids, "muni": muni, "grp": grp, "style": list(style),
            "contests": contests, "facts": facts}
