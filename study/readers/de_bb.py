"""Germany, Brandenburg, Landtag election of 22 September 2024, results by Wahlbezirk (polling district), Amt fuer Statistik
Berlin-Brandenburg for the Landeswahlleiter. arg: "de-bb-2024-09-22" (the only one).
File DL_BB_LT2024.xlsx: sheet Brandenburg_Landtagswahl_W_1 (Erststimme, a candidate in each of the 44 Landtagswahlkreise, named by party) and
Brandenburg_Landtagswahl_W_2 (Zweitstimme, a state list); same 3,925 rows in the same order, key "Adresse" (unique). Same layout family as the Berlin
file read by de_be.py. Kind: two_votes; contests "first_vote" and "second_vote", each the other's ref. Options = the party columns as named, first-vote order,
then parties only in the second vote; a party with no column in one vote is NaN in that contest everywhere. The seven independent candidates (columns "EB <name>")
are summed into one option "Einzelbewerber" (README rule 6, races). Not options: Wahlberechtigte (insgesamt, A1, A2, A3), Waehlende, Gueltige/Ungueltige Stimmen and every
"... in Prozent" column.
Poll = one row = one Wahlbezirk (column "Wahlbezirk": W = Urnenwahl, B = Briefwahl). Rows dropped: none; the file has no total, void or merged rows (its Erlaeuterungen sheet
describes none). Rows with no Waehlende are kept and counted in facts. No cell of the vote columns is blank (checked).
Municipality: the ARS (12-digit Gemeinde code, column "ARS"). Ballot style and type of poll: the Landtagswahlkreis ("Wahlkreis <n>", 44), because the first-vote candidates differ by Wahlkreis
and README rule 5 asks that a type lies inside one style (the file's own W / B column is kept only in facts["types"]).
First-vote NaN: a party (or the independents together) with 0 votes at every poll of a Landtagswahlkreis is NaN at all polls of that Wahlkreis (the file does not say who
stood). Second-vote NaN: a party with 0 votes everywhere.
Totals: the publisher's Land result page (ergebnisse_landtagswahl_land.html in the folder: Anzahl of each party, first and second vote). facts compares the sum of the polls with it."""
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-bb-2024-09-22"


def _page(path):
    t = Path(path).read_text(encoding="utf-8")
    out = {}
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S):
        th = re.search(r"<th[^>]*>(.*?)</th>", r, flags=re.S); tds = re.findall(r'<td[^>]*data-sort="([^"]*)"', r)
        if not th or len(tds) < 4 or not re.fullmatch(r"\d*", tds[0]) or not re.fullmatch(r"\d*", tds[3]):
            continue
        lab = html.unescape(re.sub("<[^>]+>", "", th.group(1))).strip()
        if lab == "SPD" and "SPD" in out:
            break
        out.setdefault(lab, (float(tds[0]) if tds[0] else None, float(tds[3]) if tds[3] else None))
    return out


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    f = d / "DL_BB_LT2024.xlsx"
    w = []
    for s in ("Brandenburg_Landtagswahl_W_1", "Brandenburg_Landtagswahl_W_2"):
        t = pd.read_excel(f, sheet_name=s, dtype=object)
        t.columns = [" ".join(str(c).split()) for c in t.columns]
        w.append(t)
    w1, w2 = w
    assert list(w1["Adresse"]) == list(w2["Adresse"]) and w1["Adresse"].is_unique
    start = list(w1.columns).index("Ungültige Stimmen in Prozent") + 1
    cols = lambda t: [c for c in t.columns[start:] if " in Prozent" not in c]
    c1, c2 = cols(w1), cols(w2)
    indep = [c for c in c1 if c.startswith("EB ")]
    p1 = [c for c in c1 if c not in indep]; p2 = list(c2)
    assert not [c for c in c2 if c.startswith("EB ")]
    n = len(w1)
    num = lambda df, cs: df[cs].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(w1, p1); Z = num(w2, p2); EBv = num(w1, indep).sum(axis=1)
    assert not np.isnan(E).any() and not np.isnan(Z).any() and not np.isnan(EBv).any() and (E >= 0).all() and (Z >= 0).all()
    ev = num(w1, ["Gültige Stimmen"])[:, 0]; zv = num(w2, ["Gültige Stimmen"])[:, 0]; bw = num(w1, ["Wählende"])[:, 0]
    facts = {"rows_in_file": n, "dropped_rows": 0, "rows_with_no_voters_kept": int((bw == 0).sum()), "independent_columns_summed": indep,
             "rows_where_party_cells_differ_from_Gueltige": {"first": int((E.sum(axis=1) + EBv != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())},
             "types": w1["Wahlbezirk"].astype(str).value_counts().to_dict()}
    wk = w1["Landtags- wahlkreis"].astype(str).str.strip().values
    typ = w1["Wahlbezirk"].astype(str).str.strip().values
    opts = list(dict.fromkeys(p1 + ["Einzelbewerber"] + p2))
    V1 = np.full((n, len(opts)), np.nan); V2 = np.full((n, len(opts)), np.nan)
    for j, c in enumerate(p1): V1[:, opts.index(c)] = E[:, j]
    V1[:, opts.index("Einzelbewerber")] = EBv
    for j, c in enumerate(p2): V2[:, opts.index(c)] = Z[:, j]
    V1 = np.where(pd.DataFrame(V1).groupby(wk).transform("sum").values == 0, np.nan, V1)
    V2 = np.where(np.nansum(V2, axis=0)[None, :] == 0, np.nan, V2)
    facts.update({"polls": n, "landtagswahlkreise": int(len(set(wk))), "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()),
                  "parties_only_in_first_vote": [o for o in opts if o not in p2 and o != "Einzelbewerber"], "parties_only_in_second_vote": [o for o in opts if o not in p1 and o != "Einzelbewerber"]})
    o = _page(d / "ergebnisse_landtagswahl_land.html")
    cmp = {"source": "ergebnisse_landtagswahl_land.html", "differ": {}, "matched": 0, "in_file_not_in_official": []}
    for stim, names, M, k in ((1, p1, E, 0), (2, p2, Z, 1)):
        for j, nm in enumerate(names):
            if nm in o:
                cmp["matched"] += 1
                dv = float(M[:, j].sum()) - (o[nm][k] or 0.0)
                if dv: cmp["differ"][f"{stim}:{nm}"] = dv
            else:
                cmp["in_file_not_in_official"].append(f"{stim}:{nm}={int(M[:, j].sum())}")
    cmp["independents_file"] = float(EBv.sum()); cmp["independents_official_rows_EB"] = [k for k in o if k.startswith("EB")]
    cmp["voters_file_vs_official"] = [float(bw.sum()), o["Wählende"][0]]
    cmp["valid_first_file_vs_official"] = [float(ev.sum()), o["Gültige Stimmen"][0]]
    cmp["valid_second_file_vs_official"] = [float(zv.sum()), o["Gültige Stimmen"][1]]
    facts["official_land_totals_compare"] = cmp
    turnout = {"registered": np.where(num(w1, ["Wahlberechtigte insgesamt"])[:, 0] == 0, np.nan, num(w1, ["Wahlberechtigte insgesamt"])[:, 0]), "voters": bw}  # file's own cells; postal polls state 0 electors (none of their own): NaN
    return {"turnout": turnout, "name": arg, "tested_on": "Germany, Brandenburg Landtag, 22 September 2024, by polling district", "kind": "two_votes", "ids": [str(a) for a in w1["Adresse"]],
            "muni": [str(a) for a in w1["ARS"]],
            # README rules 4 and 5: first-vote candidates differ by Landtagswahlkreis (NaN where a party did not stand), so the ballot style is the
            # Wahlkreis, and in a two_votes file with several styles the type of poll is the style (as the Bavarian reader does). 19 Dec: was "all" and W / B.
            "grp": [f"Wahlkreis {w}" for w in wk], "style": [f"Wahlkreis {w}" for w in wk],
            "contests": {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}, "facts": facts}
