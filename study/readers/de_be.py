"""Germany, Land Berlin, Abgeordnetenhaus (state parliament) elections, results by polling district (Wahlbezirk),
Amt fuer Statistik Berlin-Brandenburg for the Landeswahlleiter. arg: the vote's folder name:
"de-be-2026-09-20" (default; the election of 20 September 2026) or "de-be-2023-02-12" (the repeat election of 12 February 2023,
the 2021 vote re-held). One xlsx per vote: sheets AGH_W1 (first vote, Erststimme, a candidate in each of the 78 Wahlkreise),
AGH_W2 (second vote, Zweitstimme, a party list for the Bezirk), BVV (the district assemblies' vote, NOT read here),
the two Kandidaturen sheets (not read), Impressum, Erlaeuterungen.

Kind: two_votes. Contests "first_vote" and "second_vote", each the other's ref. Options = the party columns as the file names them
(first-vote order, then parties only in the second vote); a party with no column in one vote is NaN in that contest everywhere.
Independent candidates (Einzelbewerbung) have one column each in the first-vote sheet (2026: the surname; 2023: columns "EB",
"EB.1" ...). They are summed into one option "Einzelbewerber" (README rule 6, races: candidates with no party are summed in
"other candidates"; the first-vote sheet is the only place they appear). 2026 independents are recognised by the Erlaeuterungen
sheet (Feldinhalt = "<Feldname>, <given name>": Fleischmann, Dr. Gerken, Kanzler, Lindlmair, Mansamba, Mihm, Ngwa, Schnitzer,
Snelinski, Trockle, Worbs); 2023 by the column name EB. Not options: Wahlberechtigte (insgesamt, A1, A2, A3), Waehlende (B1),
Gueltige / Ungueltige Stimmen.

Poll = one row = one Wahlbezirk (Wahlbezirksart W = Urnenwahlbezirk, B = Briefwahlbezirk; both kept). Id = the file's key "Adresse"
(Bezirk number + W/B + Wahlbezirk number), unique in both sheets. Rows dropped: none; the file has no total, void or merged rows
(the Erlaeuterungen sheet describes none). Rows with no Waehlende are kept and counted in facts.
Municipality: Bezirk|Wahlkreis (Abgeordnetenhauswahlkreis, which lies inside one Bezirk; the Bezirk is the smallest named area).
Ballot style and type of poll: the Bezirk (12). Reasoning: the second vote is a Bezirk list (the lists differ by Bezirk); the first vote's
candidates differ by Wahlkreis (78 Wahlkreise of 28-80 polls each, all under 150, which would put every poll in "other types" and
break README rule 5's "a type lies inside one style"), so the Bezirk is the style and type, and the NaN rule (a party with 0 votes at every poll of
a Wahlkreis in the first vote, or of a Bezirk in the second vote, is NaN there) is applied per Wahlkreis for the first vote and per
Bezirk for the second. Every Bezirk has over 150 polls.
Number cells: whole numbers (checked; no blank cell in the vote columns).
Totals: the publisher's own Land result for the Abgeordnetenhaus, the page ergebnisse (saved in the folder as
ergebnisse_AGH_Landesergebnis.html; table of Anzahl by party for first and second vote). facts compares the sum of the polls with it
for every party, the independents together, voters and valid votes; differences are listed."""
import html
import re
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"de-be-2026-09-20": ("de-be-2026-09-20/DL_BE_AGHBVV2026.xlsx", "Germany, Berlin Abgeordnetenhaus, 20 September 2026, by polling district"),
         "de-be-2023-02-12": ("de-be-2023-02-12/DL_BE_AGHBVV2023.xlsx", "Germany, Berlin Abgeordnetenhaus (repeat election), 12 February 2023, by polling district")}
NON = ["Stimmart", "Adresse", "Bezirksnummer", "Bezirksname", "Wahlbezirk", "Wahlbezirksart", "Briefwahlbezirk", "Abgeordneten-\nhauswahlkreis",
       "Bundestags-\nwahlkreis", "OstWest", "Wahlberechtigte insgesamt", "Wahlberechtigte A1", "Wahlberechtigte A2", "Wahlberechtigte A3",
       "Wählende", "Wählende B1", "Gültige Stimmen", "Ungültige Stimmen"]


def _page(path):
    t = Path(path).read_text(encoding="utf-8")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", t, flags=re.S)
    out, eb, seen_first_party = {}, [], None
    for r in rows:
        th = re.search(r"<th[^>]*>(.*?)</th>", r, flags=re.S)
        tds = re.findall(r'<td[^>]*data-sort="([^"]*)"', r)
        if not th or len(tds) < 4 or not re.fullmatch(r"\d*", tds[0]) or not re.fullmatch(r"\d*", tds[3]):
            continue
        lab = html.unescape(re.sub("<[^>]+>", "", th.group(1))).strip()
        v = (float(tds[0]) if tds[0] else None, float(tds[3]) if tds[3] else None)
        if lab == "EB":
            if "Gültige Stimmen" not in out:  # first block only
                eb.append(v)
            continue
        if lab == "SPD" and "SPD" in out:
            break
        out.setdefault(lab, v)
    return out, eb


def read(root, arg="de-be-2026-09-20"):
    rel, what = FILES[arg]
    f = Path(root) / rel
    w1 = pd.read_excel(f, sheet_name="AGH_W1", dtype=object)
    w2 = pd.read_excel(f, sheet_name="AGH_W2", dtype=object)
    erl = pd.read_excel(f, sheet_name="Erläuterungen", header=None, dtype=object)
    desc = {str(a).strip(): str(b) for a, b in zip(erl[0], erl[1])}
    for t in (w1, w2):
        t.columns = [str(c) for c in t.columns]
    assert list(w1["Adresse"]) == list(w2["Adresse"]) and w1["Adresse"].is_unique
    w1c = [c for c in w1.columns if c not in NON]; w2c = [c for c in w2.columns if c not in NON]
    indep = [c for c in w1c if re.fullmatch(r"EB(\.\d+)?", c) or desc.get(c, "").startswith(c + ",")]
    assert (not indep) or all(c in w1c for c in indep) and not set(indep) & set(w2c)
    p1 = [c for c in w1c if c not in indep]; p2 = list(w2c)
    n = len(w1)
    num = lambda df, cols: df[cols].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(w1, p1); Z = num(w2, p2); EBv = num(w1, indep).sum(axis=1) if indep else np.zeros(n)
    assert not np.isnan(E).any() and not np.isnan(Z).any() and (E >= 0).all() and (Z >= 0).all()
    ev = num(w1, ["Gültige Stimmen"])[:, 0]; zv = num(w2, ["Gültige Stimmen"])[:, 0]
    bw = num(w1, ["Wählende"])[:, 0]
    facts = {"rows_in_file": n, "dropped_rows": 0, "rows_with_no_voters_kept": int((bw == 0).sum()), "independent_columns_summed": indep,
             "rows_where_party_cells_differ_from_Gueltige": {"first": int((E.sum(axis=1) + EBv != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())}}
    bez = w1["Bezirksname"].astype(str).str.strip().values
    wk = w1["Abgeordneten-\nhauswahlkreis"].astype(str).str.strip().values
    ids = [str(a) for a in w1["Adresse"]]
    muni = [f"{b}|{k}" for b, k in zip(bez, wk)]
    opts = list(dict.fromkeys(p1 + (["Einzelbewerber"] if indep else []) + p2))
    V1 = np.full((n, len(opts)), np.nan); V2 = np.full((n, len(opts)), np.nan)
    for j, c in enumerate(p1): V1[:, opts.index(c)] = E[:, j]
    if indep: V1[:, opts.index("Einzelbewerber")] = EBv
    for j, c in enumerate(p2): V2[:, opts.index(c)] = Z[:, j]
    s1 = pd.DataFrame(V1).groupby([bez, wk]).transform("sum").values
    s2 = pd.DataFrame(V2).groupby(bez).transform("sum").values
    V1 = np.where(s1 == 0, np.nan, V1); V2 = np.where(s2 == 0, np.nan, V2)
    contests = {"first_vote": {"opts": opts, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": opts, "V": V2, "ref": "first_vote"}}
    facts.update({"polls": n, "bezirke": int(len(set(bez))), "wahlkreise": int(len(set(zip(bez, wk)))),
                  "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum()),
                  "parties_only_in_first_vote": [o for o in opts if o not in p2 and o != "Einzelbewerber"], "parties_only_in_second_vote": [o for o in opts if o not in p1 and o != "Einzelbewerber"]})
    o, eb = _page(Path(root) / Path(rel).parent / "ergebnisse_AGH_Landesergebnis.html")
    cmp = {"source": "ergebnisse_AGH_Landesergebnis.html (Landeswahlleiter, Berlin)", "differ": {}, "matched": 0, "in_file_not_in_official": [], "official_not_in_file": []}
    for stim, names, M, k in ((1, p1, E, 0), (2, p2, Z, 1)):
        for j, nm in enumerate(names):
            if nm in o:
                cmp["matched"] += 1
                d = float(M[:, j].sum()) - (o[nm][k] or 0.0)
                if d: cmp["differ"][f"{stim}:{nm}"] = d
            else:
                cmp["in_file_not_in_official"].append(f"{stim}:{nm}={int(M[:, j].sum())}")
    if indep:
        offi = sum(v[0] or 0 for v in eb) if eb else sum((o[c][0] or 0) for c in indep if c in o)
        cmp["independents_file_vs_official"] = [float(EBv.sum()), float(offi)]
    cmp["voters_file_vs_official"] = [float(bw.sum()), (o.get("Wählende") or [None])[0]]
    cmp["valid_first_file_vs_official"] = [float(ev.sum()), o["Gültige Stimmen"][0]]
    cmp["valid_second_file_vs_official"] = [float(zv.sum()), o["Gültige Stimmen"][1]]
    facts["official_land_totals_compare"] = cmp
    turnout = {"registered": np.where(num(w1, ["Wahlberechtigte insgesamt"])[:, 0] == 0, np.nan, num(w1, ["Wahlberechtigte insgesamt"])[:, 0]), "voters": bw}  # file's own cells; postal polls state 0 electors (none of their own): NaN
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "two_votes", "ids": ids, "muni": muni, "grp": list(bez), "style": list(bez),
            "contests": contests, "facts": facts}
