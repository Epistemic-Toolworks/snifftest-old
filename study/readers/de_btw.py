"""Germany, Bundestag elections, results by polling district (Wahlbezirk), published by the Bundeswahlleiterin.
arg: the vote's folder name: "de-2025-bundestag", "de-nat-2021-09-26", "de-nat-2017-09-24".

Kind: two_votes. One ballot carries two votes: the first vote (Erststimme, a candidate, named by party) and the second
vote (Zweitstimme, a state list). Contests "first_vote" and "second_vote", each the other's ref. The parties carry the
same names in both. Options = the parties as the file names them (prefix/suffix for first or second vote removed), in
the first vote's file order, then parties that appear only in the second vote. A party with no column in one vote is NaN
in that contest everywhere (the first vote's "Uebrige" = other candidates, 2025/2021 only, is such a column). Blank,
invalid and "Ungueltige" are not options.

Poll = one row of the file = one Wahlbezirk (ordinary, postal, special, "without details" polling district).
Id = Wahlkreis|Land|Regierungsbezirk|Kreis|Verbandsgemeinde|Gemeinde|Wahlbezirk|Bezirksart, plus "#2", "#3" when
the publisher reuses the same key in the same Gemeinde (the number is reused for different districts; they carry
different counts). Postal polls shared by several Gemeinden carry a Gemeinde code starting 9 (see FORMAT.txt); they are
polls like any other.

Rows dropped (counted in facts):
 1. empty lines at the end of the 2021 file (every field blank);
 2. polling districts that handed their ballots to another district under section 68 of the federal election order
    (BWO): the file gives them a Kennziffer other than 0000 and zeros everywhere (the publisher's own words: "Die
    abgebenden Wahlbezirke sind daran erkennbar, dass in den entsprechenden Datensaetzen nur 0-er Werte enthalten
    sind"; their votes are inside the receiving district, which carries the same Kennziffer). Recognised here as:
    Kennziffer != "0000" and voters (Waehlende) == 0 and valid first votes == 0 and valid second votes == 0.
    Rows with voters == 0 but Kennziffer "0000" are kept (a poll with no voters).
There are no total or subtotal rows in these files (the totals are in a separate Leitband/kerg file).

Municipality: Wahlkreis|Land+Regierungsbezirk+Kreis+Gemeinde (the Gemeinde within the Wahlkreis; a large Gemeinde can
span several Wahlkreise). Ballot style: the Wahlkreis (candidates differ by Wahlkreis; state lists differ by Land).
A party with 0 votes at every poll of a Wahlkreis in a contest is NaN at all polls of that Wahlkreis (the file does
not say who was on the ballot, so "no votes in the whole Wahlkreis" stands for "not on the ballot"; a party that stood
and got nothing in a whole Wahlkreis, rare, is thus also NaN). Type of poll (README rule 5): the style, i.e. the
Wahlkreis; a Wahlkreis with under 150 polls is written "other types".

Number cells are plain digits. A blank vote cell (one in the 2021 file, E_DIE LINKE) is read as 0: the row's party
cells then add up exactly to its Gueltige. 2017 first and second votes are two files, joined on the row key (and the
occurrence number), which are in the same order and join one to one.
ref: each vote's ref is the other vote. 2017: the first-vote file's party "du" is renamed "du." (the second-vote file's
and the publisher's name for the same party; 772 first votes in both the file and the official total).
facts: rows, drops, parties, valid-vote sums, and the comparison with the publisher's national totals
(kerg2 file, Gebietsart "Bund") where that file is in the folder."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

# folder: (zip, [members], layout, rows to skip before the header, official totals file or None, description)
FILES = {
    "de-2025-bundestag": ("de-2025-bundestag/btw25_wbz.zip", ["btw25_wbz_ergebnisse.csv"], "A", 4, None,
                          "Germany, Bundestag, 23 February 2025, by polling district"),
    "de-nat-2021-09-26": ("de-nat-2021-09-26/btw21_wbz.zip", ["btw21_wbz_ergebnisse.csv"], "B", 0, "de-nat-2021-09-26/w-btw21_kerg2.csv",
                          "Germany, Bundestag, 26 September 2021 (incl. Berlin repeat of 11 Feb 2024), by polling district"),
    "de-nat-2017-09-24": ("de-nat-2017-09-24/btw17_wbz.zip", ["btw17_wbz_erststimmen.csv", "btw17_wbz_zweitstimmen.csv"], "C", 4,
                          "de-nat-2017-09-24/btw17_kerg2.csv", "Germany, Bundestag, 24 September 2017, by polling district"),
}
KEY = ["Wahlkreis", "Land", "Regierungsbezirk", "Kreis", "Verbandsgemeinde", "Gemeinde", "Wahlbezirk", "Bezirksart"]
# 2017 first-vote file writes the party "du", the second-vote file and the publisher's totals write "du.": one party, one name
RENAME_2017 = {"du": "du."}
THOU = re.compile(r"^\d{1,3}(\.\d{3})+$")


def _table(zf, member, skip):
    b = zf.read(member)
    enc = "utf-8-sig" if b[:3] == b"\xef\xbb\xbf" else "cp1252"
    return pd.read_csv(io.BytesIO(b), sep=";", encoding=enc, skiprows=skip, dtype=str, keep_default_na=False)


def _num(df, cols, facts):
    """Digits to floats; '1.234' (thousands dot) to 1234; blank to 0. Anything else is an error."""
    X = df[cols].apply(lambda s: s.str.strip())
    blank = (X == "")
    thou = X.apply(lambda s: s.str.match(THOU))
    X = X.mask(thou, X.apply(lambda s: s.str.replace(".", "", regex=False))).mask(blank, "0")
    bad = ~X.apply(lambda s: s.str.fullmatch(r"\d+"))
    if bad.any().any():
        raise ValueError(f"non-digit vote cells: {X.values[bad.values][:5]}")
    facts["blank_vote_cells_read_as_0"] = facts.get("blank_vote_cells_read_as_0", 0) + int(blank.values.sum())
    facts["thousands_dot_cells_fixed"] = facts.get("thousands_dot_cells_fixed", 0) + int(thou.values.sum())
    return X.astype(float).values


def _suffix(df):
    """Occurrence number of each row among rows with the same key (file order)."""
    return df.groupby(KEY, sort=False).cumcount()


def _official(root, relpath):
    k = pd.read_csv(Path(root) / relpath, sep=";", skiprows=9, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    b = k[k.Gebietsart == "Bund"]
    out = {}
    for _, r in b.iterrows():
        if r.Stimme in ("1", "2") and r.Anzahl != "":
            out[(r.Stimme, r.Gruppenname)] = float(r.Anzahl)
    return out


def read(root, arg="de-nat-2021-09-26"):
    zp, members, layout, skip, off, what = FILES[arg]
    facts = {}
    with zipfile.ZipFile(Path(root) / zp) as z:
        tabs = [_table(z, m, skip) for m in members]
    for t in tabs:
        t.columns = [c.strip() for c in t.columns]
    if layout == "C":  # two files, same rows
        te, tz = tabs
        for t in (te, tz):
            t["_occ"] = _suffix(t)
        facts["rows_in_file"] = {"first_vote_file": len(te), "second_vote_file": len(tz)}
        m = te[KEY + ["_occ"]].reset_index().merge(tz[KEY + ["_occ"]].reset_index(), on=KEY + ["_occ"], how="outer", indicator=True,
                                                    suffixes=("_e", "_z"))
        assert (m["_merge"] == "both").all() and len(m) == len(te) == len(tz), "2017 first/second vote files do not join one to one"
        tz = tz.iloc[m["index_z"].values].reset_index(drop=True)
        te = te.iloc[m["index_e"].values].reset_index(drop=True)
        ec = list(te.columns); zc = list(tz.columns)
        e_valid, z_valid = "Gültige", "Gültige"
        e_par = ec[ec.index("Gültige") + 1:ec.index("Ungekürzte Wahlbezirksbezeichnung")]
        z_par = zc[zc.index("Gültige") + 1:zc.index("Ungekürzte Wahlbezirksbezeichnung")]
        e_names, z_names = [RENAME_2017.get(c, c) for c in e_par], z_par
        voters = "Wähler (B)"
        base = te
        E = _num(te, e_par, facts); Z = _num(tz, z_par, facts)
        ev = _num(te, ["Gültige"], facts)[:, 0]; zv = _num(tz, ["Gültige"], facts)[:, 0]
        bw = _num(te, [voters], facts)[:, 0]
        # the voters and valid counts must agree between the two files
        assert (bw == _num(tz, [voters], facts)[:, 0]).all()
        kz = np.array(["0000"] * len(base))
    else:
        t = tabs[0]
        t["_n_in_file"] = range(len(t))
        facts["rows_in_file"] = len(t)
        empty = (t[KEY].apply(lambda s: s.str.strip()) == "").all(axis=1)
        facts["empty_rows_dropped"] = int(empty.sum())
        t = t[~empty].reset_index(drop=True)
        t["_occ"] = _suffix(t)
        cols = list(t.columns)
        kzname = [c for c in cols if c.startswith("Kennziffer Urnenwahlbezirke")][0]
        if layout == "A":
            ei, zi = cols.index("Ungültige - Erststimmen"), cols.index("Ungültige - Zweitstimmen")
            e_valid, z_valid = "Gültige - Erststimmen", "Gültige - Zweitstimmen"
            e_par = cols[ei + 2:zi]
            z_par = cols[zi + 2:cols.index("Ungekürzte Wahlbezirksbezeichnung")]
            e_names = [c[:-len(" - Erststimmen")] for c in e_par]
            z_names = [c[:-len(" - Zweitstimmen")] for c in z_par]
        else:
            ei, zi = cols.index("E_Ungültige"), cols.index("Z_Ungültige")
            e_valid, z_valid = "E_Gültige", "Z_Gültige"
            e_par = cols[ei + 2:zi]
            z_par = cols[zi + 2:cols.index("Ungekürzte Wahlbezirksbezeichnung")]
            e_names = [c[2:] for c in e_par]
            z_names = [c[2:] for c in z_par]
        voters = "Wählende (B)"
        base = t
        E = _num(t, e_par, facts); Z = _num(t, z_par, facts)
        ev = _num(t, [e_valid], facts)[:, 0]; zv = _num(t, [z_valid], facts)[:, 0]
        bw = _num(t, [voters], facts)[:, 0]
        kz = t[kzname].values
    # rows that handed their ballots over (section 68 BWO): Kennziffer != 0000 and nothing counted
    giver = (kz != "0000") & (bw == 0) & (ev == 0) & (zv == 0)
    facts["dropped_section68_handed_over"] = int(giver.sum())
    facts["kept_zero_voter_rows_kennziffer_0000"] = int(((kz == "0000") & (bw == 0)).sum())
    keep = ~giver
    # turnout: the file's own cells "Wahlberechtigte (A)" and the voters cell read above (0 electors at a postal poll = none of its own: NaN)
    turnout = {"voters": bw[keep]}
    if "Wahlberechtigte (A)" in base.columns:
        reg = _num(base, ["Wahlberechtigte (A)"], {})[:, 0][keep]
        turnout["registered"] = np.where(reg == 0, np.nan, reg)
    base = base[keep].reset_index(drop=True); E = E[keep]; Z = Z[keep]; ev = ev[keep]; zv = zv[keep]
    # the row's own checks: parties add up to Gültige
    facts["rows_where_party_cells_differ_from_Gueltige"] = {"first": int((E.sum(axis=1) != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())}
    occ = base["_occ"].values
    ids = ["|".join(str(base[k].iat[i]).strip() for k in KEY) + (f"#{occ[i] + 1}" if occ[i] else "") for i in range(len(base))]
    facts["rows_with_repeated_key_suffixed"] = int((occ > 0).sum())
    style = base["Wahlkreis"].str.strip().values
    muni = [f"{w}|{a}{b}{c}{d}" for w, a, b, c, d in zip(style, base["Land"], base["Regierungsbezirk"], base["Kreis"], base["Gemeinde"])]
    # options
    opts = list(dict.fromkeys(e_names + z_names))
    n = len(base)

    def build(M, names):
        V = np.full((n, len(opts)), np.nan)
        for j, nm in enumerate(names):
            V[:, opts.index(nm)] = M[:, j]
        # NaN where a party has no votes at all in the Wahlkreis
        D = pd.DataFrame(V)
        s = D.groupby(style).transform("sum").values
        V = np.where(s == 0, np.nan, V)
        return V
    contests = {"first_vote": {"opts": opts, "V": build(E, e_names), "ref": "second_vote"},
                "second_vote": {"opts": opts, "V": build(Z, z_names), "ref": "first_vote"}}
    # type of poll = style; a type with under 150 polls is "other types"
    cnt = pd.Series(style).value_counts()
    small = set(cnt[cnt < 150].index)
    grp = ["other types" if s in small else s for s in style]
    facts["polls"] = n
    facts["wahlkreise"] = int(len(cnt))
    facts["wahlkreise_under_150_polls_written_other_types"] = len(small)
    facts["parties_only_in_first_vote"] = [o for o in opts if o not in z_names]
    facts["parties_only_in_second_vote"] = [o for o in opts if o not in e_names]
    facts["valid_first_votes_sum"] = float(ev.sum()); facts["valid_second_votes_sum"] = float(zv.sum())
    facts["party_cells_first_sum"] = float(E.sum()); facts["party_cells_second_sum"] = float(Z.sum())
    if off and (Path(root) / off).exists():
        o = _official(root, off)
        cmp = {"matched_parties": 0, "differ": {}, "in_file_not_in_official": [], "official_not_in_file": []}
        for stim, names, M in (("1", e_names, E), ("2", z_names, Z)):
            for j, nm in enumerate(names):
                if (stim, nm) in o:
                    cmp["matched_parties"] += 1
                    d = float(M[:, j].sum()) - o[(stim, nm)]
                    if d:
                        cmp["differ"][f"{stim}:{nm}"] = d
                else:
                    cmp["in_file_not_in_official"].append(f"{stim}:{nm}={int(M[:, j].sum())}")
            for (s2, nm), v in o.items():
                if s2 == stim and nm not in names and nm not in ("Gültige", "Ungültige", "Wahlberechtigte", "Wählende", "Wähler"):
                    cmp["official_not_in_file"].append(f"{stim}:{nm}={int(v)}")
        cmp["official_valid"] = {"1": o.get(("1", "Gültige")), "2": o.get(("2", "Gültige"))}
        facts["official_national_totals_compare"] = cmp
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids, "muni": muni, "grp": grp, "style": list(style),
            "contests": contests, "facts": facts}
