"""Germany, Bavaria (Bayern), Landtag election of 8 October 2023, results by Stimmbezirk (polling district), Bayerisches Landesamt
fuer Statistik (the Landeswahlleiter's office). arg: "de-by-2023-10-08" (the only one).
File: ltw_2023_stimmbezirksergebnisse.xlsx, sheet "Rohdaten StBez Ergebnisse" (one row per Stimmbezirk, 13-digit key "Schluessel";
the other sheet is the same data as a formatted table and is not read). Kind: two_votes. Contests "first_vote" (Erststimme: a candidate of
the Stimmkreis, named by party) and "second_vote" (Zweitstimme: a candidate on a party's list of the Wahlkreis), each the other's ref.
Options = the 15 parties, in the file's order, the same in both votes. In Bavaria each voter also names candidates, so a party's Zweitstimmen
are the votes for the party's list candidates (the publisher's "Zweitstimmen"; the official "Gesamtstimmen" = first + second). Not options:
Ungueltige, gueltige+ungueltige, the voter and Stimmberechtigte columns (A1..A, B1..B).
Poll = one row = one Stimmbezirk, as the file keys it (Schluessel unique, 18,806 rows). Art des Stimmbezirks (0 ordinary, 1 postal, others
special) is kept for facts but not used as type: see below. Rows dropped: none. The sheet has no total or subtotal rows and no merged/void marks
(the publisher's note on the page lists none). Rows with no voters are kept and counted in facts. No cell is blank in any vote column
(the file writes a party that was not on the ballot as 0, so a party with 0 votes at every poll of a Stimmkreis in the first vote, or of a Wahlkreis in the
second vote, is NaN there: the file does not say who stood).
Key structure (digits): 1-3 Stimmkreis (91), 1 = Wahlkreis (7 Regierungsbezirke), 4-9 Regionalschluessel of the Gemeinde, 10-13 the Stimmbezirk.
Municipality: the Regionalschluessel (digits 4-9). Ballot style and type of poll: the Wahlkreis (the second vote's list area; the first
vote's candidates differ by Stimmkreis, 91 areas of ~200 polls, handled by the NaN rule at Stimmkreis level; the type is the style because
README rule 5 asks that a type lies inside one style). Each Wahlkreis has over 150 polls.
Totals: the Landeswahlleiter's Bekanntmachung of 24 October 2023 (PDF, in the folder), its section "Bayern" for the Staatsgebiet, saved as plain text in
bekanntmachung_land_block.txt (pdftotext of the PDF's first Bayern table; stated in SOURCE.txt). facts compares the sum of the polls with the
published Erststimmen and Zweitstimmen of each party, and the valid and invalid votes."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-by-2023-10-08"


def _official(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(\S.*?)\s{2,}(\d[\d ]*\d|\d)\s{2,}(\d[\d ]*\d|\d)\s{2,}(\d[\d ]*\d|\d)\s*$", line)
        if m and m.group(1) not in ("Stimmen/",):
            f = lambda s: float(s.replace(" ", ""))
            out[m.group(1)] = (f(m.group(2)), f(m.group(3)))
        elif (m2 := re.match(r"^\s*(Stimmberechtigte|Wählende Personen)\s{2,}(\d[\d ]*\d)\s*$", line)):
            out[m2.group(1)] = (float(m2.group(2).replace(" ", "")), None)
    return out


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    r = pd.read_excel(d / "ltw_2023_stimmbezirksergebnisse.xlsx", sheet_name="Rohdaten StBez Ergebnisse", dtype=object)
    r.columns = [str(c).strip() for c in r.columns]
    e = [c for c in r.columns if c.startswith("Erststimmen ")]
    z = [c for c in r.columns if c.startswith("Zweitsstimmen ")]
    pe = [c[len("Erststimmen "):] for c in e]; pz = [c[len("Zweitsstimmen "):] for c in z]
    assert pe == pz and len(pe) == 15
    num = lambda cols: r[cols].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(e); Z = num(z)
    assert not np.isnan(E).any() and not np.isnan(Z).any() and (E >= 0).all() and (Z >= 0).all()
    ev = num(["Gültige Erststimmen zusammen"])[:, 0]; zv = num(["Gültige Zweitsstimmen zusammen"])[:, 0]
    ei = num(["Ungültige Erststimmen"])[:, 0]; zi = num(["Ungültige Zweitsstimmen"])[:, 0]
    bw = num(["B"])[:, 0]
    key = r["Schluessel"].astype(str).str.strip()
    assert key.is_unique and (key.str.len() == 13).all()
    facts = {"rows_in_file": len(r), "dropped_rows": 0, "rows_with_no_voters_kept": int((bw == 0).sum()),
             "rows_where_party_cells_differ_from_gueltige": {"first": int((E.sum(axis=1) != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())},
             "art_des_stimmbezirks_counts": r["Art"].astype(str).value_counts().to_dict(),
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum())}
    sk = key.str[:3].values; wk = key.str[0].values; muni = list(key.str[3:9])
    s1 = pd.DataFrame(E).groupby(sk).transform("sum").values; s2 = pd.DataFrame(Z).groupby(wk).transform("sum").values
    V1 = np.where(s1 == 0, np.nan, E); V2 = np.where(s2 == 0, np.nan, Z)
    facts["stimmkreise"] = int(len(set(sk))); facts["wahlkreise"] = int(len(set(wk)))
    facts["parties_NaN_somewhere"] = {"first": [p for j, p in enumerate(pe) if np.isnan(V1[:, j]).any()], "second": [p for j, p in enumerate(pe) if np.isnan(V2[:, j]).any()]}
    o = _official(d / "bekanntmachung_land_block.txt")
    differ = {}
    for j, p in enumerate(pe):
        if p in o:
            for nm, a, k in (("first", E, 0), ("second", Z, 1)):
                dv = float(a[:, j].sum()) - o[p][k]
                if dv: differ[f"{nm}:{p}"] = dv
    facts["official_staatsgebiet_compare"] = {"source": "bekanntmachung_land_block.txt (Bekanntmachung des Landeswahlleiters, 24 Oct 2023, Bayern)",
                                              "parties_matched": sum(p in o for p in pe), "parties_not_in_official": [p for p in pe if p not in o], "differ": differ,
                                              "valid_first": [float(ev.sum()), o["gültig"][0]], "valid_second": [float(zv.sum()), o["gültig"][1]],
                                              "invalid_first": [float(ei.sum()), o["ungültig"][0]], "invalid_second": [float(zi.sum()), o["ungültig"][1]],
                                              "voters_file_vs_official": [float(bw.sum()), o["Wählende Personen"][0]]}
    turnout = {"registered": np.where(num(["A"])[:, 0] == 0, np.nan, num(["A"])[:, 0]), "voters": bw}  # file cells A (Stimmberechtigte; 0 at postal polls = none of their own: NaN) and B (Waehlende)
    return {"turnout": turnout, "name": arg, "tested_on": "Germany, Bavaria Landtag, 8 October 2023, by polling district (Stimmbezirk)", "kind": "two_votes",
            "ids": list(key), "muni": muni, "grp": [f"Wahlkreis {w}" for w in wk], "style": [f"Wahlkreis {w}" for w in wk],
            "contests": {"first_vote": {"opts": pe, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": pe, "V": V2, "ref": "first_vote"}}, "facts": facts}
