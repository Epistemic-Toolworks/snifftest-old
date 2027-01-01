"""Germany, Hamburg, Buergerschaft (state parliament) election of 23 February 2020, Landesliste (state-list) votes by polling district (Wahlbezirk),
Statistikamt Nord for the Landeswahlleitung. arg: "de-hh-2020-02-23" (the only one). Not the same file layout as de_hh.py (the 2025 csv export), hence a new reader.
Files: Bue_e_999-002-2020-Landesliste-WBZ-mit-Brief_korr.xlsx (sheet Down_2_2020: a 2-line title, then a header row and one row per Wahlbezirk; columns Bezirk, Wahlkreis,
Wahlbezirk, electors, voters, ballots, then per party "<party> - Gesamtstimmen / Listenstimmen / Personenstimmen / Stimmen aus Heilungsregel") and
Bue_e_001-001-2020-Gesamtstimmen-Landesliste.xlsx (the publisher's Land result: Gesamtstimmen per party, valid votes, ballots).
Kind: lists. One contest "lists", ref None. A Hamburg voter has FIVE Landesstimmen, cumulated on candidates and split among parties, so the numbers are whole numbers of VOTES,
not voters (as in de_hh.py and the Swiss party votes in ch_nr.py). Options = the 15 parties, each the party's "Gesamtstimmen" column (list votes + personal votes + Heilungsregel
votes) in the file's order. The Listenstimmen / Personenstimmen / Heilungsregel columns are parts of that total, not options. Invalid ballots are not options.
Poll = one row = one Wahlbezirk: a 5-digit number is an Urnenwahlbezirk, a 7-digit number (ending ...99nn) a Briefwahlbezirk (no electors of its own: Wahlberechtigte 0). Id = the Wahlbezirk
number (unique). Rows dropped: none (the file has no total rows). Rows with no ballots are kept and counted in facts.
Municipality: the Wahlkreis (17; the smallest published area above the polling district: the file has no Stadtteil). Ballot style: "all" (one state-list ballot, the same 15 parties
everywhere). Type of poll: "Urnenwahl" or "Briefwahl" from the length of the Wahlbezirk number (the file has no type column; the publisher's own numbering marks the Briefwahlbezirke).
Totals: the publisher's Land result workbook: facts compares the sum of the polls with it for each party's votes, the valid votes, electors, voters, ballots and invalid ballots."""
from pathlib import Path

import numpy as np
import openpyxl

NAME = "de-hh-2020-02-23"
WBZ = "Bue_e_999-002-2020-Landesliste-WBZ-mit-Brief_korr.xlsx"
TOT = "Bue_e_001-001-2020-Gesamtstimmen-Landesliste.xlsx"


def read(root, arg=NAME):
    d = Path(root) / (arg or NAME)
    wb = openpyxl.load_workbook(d / WBZ, read_only=True, data_only=True)
    rows = list(wb["Down_2_2020"].iter_rows(values_only=True))
    wb.close()
    h = list(rows[2])
    body = [r for r in rows[3:] if r and r[2] is not None]
    n = len(body)
    ix = {c: i for i, c in enumerate(h) if c}
    parties = [c[:-len(" - Gesamtstimmen")] for c in h if isinstance(c, str) and c.endswith(" - Gesamtstimmen")]
    V = np.array([[float(r[ix[p + " - Gesamtstimmen"]]) for p in parties] for r in body], float)
    ids = [str(r[ix["Wahlbezirk"]]) for r in body]
    assert len(set(ids)) == n
    typ = ["Briefwahl" if len(i) == 7 else "Urnenwahl" for i in ids]
    muni = [str(r[ix["Wahlkreis"]]) for r in body]
    col = lambda name: sum(float(r[ix[name]]) for r in body)
    wt = openpyxl.load_workbook(d / TOT, read_only=True, data_only=True)
    tr = list(wt.worksheets[0].iter_rows(values_only=True)); wt.close()
    pub = {str(r[0]).strip(): r[1] for r in tr if r and r[0] is not None}
    mism = {}
    for p, g in zip(parties, np.nansum(V, axis=0)):
        if float(pub[p]) != g:
            mism[p] = (int(g), pub[p])
    for key, name in (("Wahlberechtigte", "Wahlberechtigte"), ("abgegebene Stimmzettel", "Abgegebene Stimmzettel"), ("ungültige Stimmzettel", "Üngültige Stimmzettel"),
                      ("gültige Stimmzettel", "Gültige Stimmzettel"), ("gültige Stimmen", "Gültige Stimmen (Gesamt)")):
        if float(pub[key]) != col(name):
            mism[key] = (int(col(name)), pub[key])
    if float(pub["Wählende / Wahlbeteiligung"]) != col("Wählende"):
        mism["Wählende"] = (int(col("Wählende")), pub["Wählende / Wahlbeteiligung"])
    no_ballots = sum(1 for r in body if not float(r[ix["Abgegebene Stimmzettel"]]))
    parts_ok = bool(np.array_equal(np.nansum(V, axis=1), np.array([float(r[ix["Gültige Stimmen (Gesamt)"]]) for r in body])))
    facts = {"rows_in_file": len(rows) - 3, "total_rows_dropped": {"how": "none: no total rows in the Wahlbezirk sheet", "count": 0}, "polls": n,
             "polls_by_type": {t: typ.count(t) for t in set(typ)}, "polls_with_no_ballots_kept": no_ballots,
             "parties": len(parties), "valid_votes": float(np.nansum(V)), "publisher_valid_votes": pub["gültige Stimmen"],
             "party_votes_add_to_Gueltige_Stimmen_Gesamt_at_every_poll": parts_ok,
             "sums_differ_from_publisher_land_result": mism, "equals_publisher": {"every_party_and_total": not mism}}
    return {"name": arg or NAME, "tested_on": "Germany, Hamburg, Buergerschaft, 23 February 2020, state-list votes by polling district (Wahlbezirk)", "kind": "lists", "ids": ids, "muni": muni,
            "grp": typ, "style": ["all"] * n, "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
