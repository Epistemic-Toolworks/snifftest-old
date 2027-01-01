"""Germany, Bavaria (Bayern), Landtag election of 14 October 2018, results by Stimmbezirk (polling district), Bayerisches Landesamt
fuer Statistik. arg: "de-by-2018-10-14" (the only one). Same publisher and family as de_by.py (2023) but a different workbook.
File: ltw_2018_stimmbezirksergebnisse.xlsx, first sheet "Tabellenband StBez Ergebnisse" (two header rows, then one row per Stimmbezirk, 13-digit key; the
second sheet "CSV-Rohdaten StBez Ergebnisse" is the same data with damaged umlauts in its headers and is not read). Read by column position, the positions checked
against the header text. Kind: two_votes. Contests "first_vote" (Erststimme: a candidate of the Stimmkreis, named by party) and "second_vote" (Zweitstimme),
each the other's ref. Options = the 18 parties, in the file's order, the same in both votes. Not options: the Stimmberechtigte columns (A1, A2, A3, A), the voter
columns (B1, B2, B3, B), gueltige and ungueltige Stimmen (D, C, E).
Poll = one row = one Stimmbezirk (18,055 rows, key unique). The sheet has no total or subtotal row and no void or merged marker (the publisher's page
lists none). Rows dropped: none. Rows with no voters are kept and counted in facts. No cell of a vote column is blank (checked); the file writes a party that was
not on the ballot as 0, so a party with 0 votes at every poll of a Stimmkreis (first vote) or of a Wahlkreis (second vote) is NaN there (the file does not say who stood).
Key structure: digits 1-3 Stimmkreis (91), digit 1 = Wahlkreis (7 Regierungsbezirke), digits 4-9 Regionalschluessel of the Gemeinde, digits 10-13 the Stimmbezirk.
Municipality: the Regionalschluessel. Ballot style and type of poll: the Wahlkreis (as in de_by.py).
Totals: the publisher's Statistischer Bericht B VII 2-4/G 2018 "Endgueltiges Ergebnis - Regionalergebnisse" (PDF in the folder), its first table, row "Bayern":
G = Gesamtstimmen (first + second vote) and E = Erststimmen, for Stimmberechtigte, Waehler, ungueltige and gueltige Stimmen and the five parties it shows (CSU, GRUENE,
FREIE WAEHLER, AfD, SPD). Saved as text in bayern_block_2018.txt (pdftotext -layout of that table, made by us). The report does not print second votes alone:
facts compares the polls' first votes with E, and first + second votes with G."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "de-by-2018-10-14"


def _official(path):
    g = e = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = " ".join(line.split())
        if g is None and re.search(r"\bBayern\b", line) and " G " in line:
            g = line
        elif g and e is None and " E " in line:
            e = line

    def split(line, marker):
        head, tail = line.split(f" {marker} ", 1)
        ints = lambda s: [float(x.replace(" ", "")) for x in re.findall(r"\d{1,3}(?: \d{3})*(?:,\d)?", s) if "," not in x]
        return ints(head), ints(tail)
    gh, gv = split(g, "G"); eh, ev = split(e, "E")
    return {"electorate": gh[-2], "voters": gh[-1], "G": gv, "E": ev}


def read(root, arg=FOLDER):
    d = Path(root) / FOLDER
    f = d / "ltw_2018_stimmbezirksergebnisse.xlsx"
    h = pd.read_excel(f, sheet_name=0, header=None, nrows=2, dtype=object)
    t = pd.read_excel(f, sheet_name=0, header=None, skiprows=2, dtype=object)
    names = [" ".join(str(x).split()) for x in h.iloc[1]]
    assert names[0].startswith("Stimmbezirksschlüssel") and names[17] == "CSU" and names[38] == "CSU", (names[0], names[17], names[38])
    assert names[35].startswith("Gültige Erststimmen") and names[56].startswith("Gültige Zweitstimmen"), (names[35], names[56])
    assert names[13].startswith("Wähler gemäß") and names[16].startswith("Wähler insgesamt")
    pe = names[17:35]; pz = names[38:56]
    assert pe == pz and len(pe) == 18, (pe, pz)
    pe = [p.replace("³", "3") for p in pe]
    n = len(t)
    num = lambda a, b: t.iloc[:, a:b].apply(pd.to_numeric, errors="raise").values.astype(float)
    E = num(17, 35); Z = num(38, 56)
    assert not np.isnan(E).any() and not np.isnan(Z).any() and (E >= 0).all() and (Z >= 0).all()
    ev = num(35, 36)[:, 0]; ei = num(36, 37)[:, 0]; zv = num(56, 57)[:, 0]; zi = num(57, 58)[:, 0]
    bw = num(16, 17)[:, 0]; a_all = num(12, 13)[:, 0]
    key = t.iloc[:, 0].astype(str).str.strip()
    assert key.is_unique and (key.str.len() == 13).all() and key.str.isdigit().all()
    facts = {"rows_in_file": int(n), "dropped_rows": 0, "rows_with_no_voters_kept": int((bw == 0).sum()),
             "rows_where_party_cells_differ_from_gueltige": {"first": int((E.sum(axis=1) != ev).sum()), "second": int((Z.sum(axis=1) != zv).sum())},
             "art_des_stimmbezirks_counts": t.iloc[:, 8].astype(str).value_counts().to_dict(),
             "valid_first_votes_sum": float(ev.sum()), "valid_second_votes_sum": float(zv.sum())}
    sk = key.str[:3].values; wk = key.str[0].values; muni = list(key.str[3:9])
    V1 = np.where(pd.DataFrame(E).groupby(sk).transform("sum").values == 0, np.nan, E)
    V2 = np.where(pd.DataFrame(Z).groupby(wk).transform("sum").values == 0, np.nan, Z)
    facts["stimmkreise"] = int(len(set(sk))); facts["wahlkreise"] = int(len(set(wk)))
    facts["parties_NaN_somewhere"] = {"first": [p for j, p in enumerate(pe) if np.isnan(V1[:, j]).any()], "second": [p for j, p in enumerate(pe) if np.isnan(V2[:, j]).any()]}
    o = _official(d / "bayern_block_2018.txt")
    sums_e = [float(E[:, pe.index(p)].sum()) for p in ("CSU", "GRÜNE", "FREIE WÄHLER", "AFD", "SPD")]
    sums_g = [float(E[:, pe.index(p)].sum() + Z[:, pe.index(p)].sum()) for p in ("CSU", "GRÜNE", "FREIE WÄHLER", "AFD", "SPD")]
    # official order after ungueltig, gueltig: CSU, GRUENE, FREIE WAEHLER, AfD, SPD
    og, oe = o["G"], o["E"]
    facts["official_bayern_compare"] = {
        "source": "Statistischer Bericht B VII 2-4/G 2018, table 1, row Bayern (bayern_block_2018.txt)",
        "electorate_file_vs_official": [float(a_all.sum()), o["electorate"]], "voters_file_vs_official": [float(bw.sum()), o["voters"]],
        "valid_first": [float(ev.sum()), oe[1]], "invalid_first": [float(ei.sum()), oe[0]],
        "valid_first_plus_second": [float(ev.sum() + zv.sum()), og[1]], "invalid_first_plus_second": [float(ei.sum() + zi.sum()), og[0]],
        "five_parties_first_file_vs_official": list(zip(sums_e, oe[2:7])), "five_parties_first_plus_second_file_vs_official": list(zip(sums_g, og[2:7])),
        "all_equal": bool(float(ev.sum()) == oe[1] and float(ei.sum()) == oe[0] and float(ev.sum() + zv.sum()) == og[1] and float(ei.sum() + zi.sum()) == og[0]
                          and sums_e == oe[2:7] and sums_g == og[2:7] and float(bw.sum()) == o["voters"] and float(a_all.sum()) == o["electorate"])}
    return {"name": arg, "tested_on": "Germany, Bavaria Landtag, 14 October 2018, by polling district (Stimmbezirk)", "kind": "two_votes",
            "ids": list(key), "muni": muni, "grp": [f"Wahlkreis {w}" for w in wk], "style": [f"Wahlkreis {w}" for w in wk],
            "contests": {"first_vote": {"opts": pe, "V": V1, "ref": "second_vote"}, "second_vote": {"opts": pe, "V": V2, "ref": "first_vote"}}, "facts": facts}
