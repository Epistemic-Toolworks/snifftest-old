"""Norway, Storting election, by polling district (stemmekrets), Valgdirektoratet (valgresultat.no). arg: folder name (no-nat-2021-09-13).
File: totalrapport_st_<year>_partier_stemmekrets.json = the site's export report "partier" at level stemmekrets; "geografi" is a list of rows,
each with fylkeNr/fylkeNavn, kommuneNr/kommuneNavn, kretsNr/kretsNavn and a list "partier" with votes (stemmer.resultat.antall.total, .fhs = of which advance).
Poll = kommuneNr + kretsNr (e.g. 0301|0101). Rows dropped: geografi rows whose "partier" list is empty (343 placeholder rows for municipality numbers
of the later municipal map, kretsNr 0000, no name, no votes, not in the 2021 election). Every other row stays, including the 356 rows
kretsNr 0000 "Uoppgitt krets" (one per municipality: advance votes not assigned to a polling district), which are kept as polls.
Options = parties in "partier", in the file's order; the party "Blanke" (blank ballots) is dropped (not an option). Where two party codes
carry the same name (Generasjonspartiet GENE in Oslo-area county 02, GT in 12) the option is named "name [code]".
Lists differ by county: a party not on a county's ballot (no entry in that county's rows) is NaN there; a party listed with 0 votes is 0.
Municipality = kommuneNr (the municipal map of the election). Style = the county (fylkeNavn; the 19 constituencies of 2021).
Type of poll (grp): the file has no column, and with several styles README rule 5 sets the type to the style; a style with under 150 polls is
written "other types". Kind = lists. ref = None.
facts: sums compared with the publisher's national reports (partier/land and stemmer/land JSON in the same folder)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"no-nat-2021-09-13": ("2021", "Norway, Storting, 13 September 2021, by polling district (stemmekrets)"),
         "no-nat-2025-09-08": ("2025", "Norway, Storting, 8 September 2025, by polling district (stemmekrets)"),
         "no-nat-2017-09-11": ("2017", "Norway, Storting, 11 September 2017, by polling district (stemmekrets)")}


def read(root, arg="no-nat-2021-09-13"):
    yr, what = FILES[arg]
    base = Path(root) / arg
    d = json.load(open(base / f"totalrapport_st_{yr}_partier_stemmekrets.json"))["geografi"]
    rows = [x for x in d if x["partier"]]
    dup = {}
    for x in rows:
        for p in x["partier"]:
            dup.setdefault(p["id"]["navn"], set()).add(p["id"]["partikode"])
    def nm(i):
        return i["navn"] + (f" [{i['partikode']}]" if len(dup[i["navn"]]) > 1 else "")
    order = []
    for x in rows:
        for p in x["partier"]:
            n = nm(p["id"])
            if p["id"]["navn"] != "Blanke" and n not in order:
                order.append(n)
    col = {n: i for i, n in enumerate(order)}
    V = np.full((len(rows), len(order)), np.nan)
    blank = 0
    for r, x in enumerate(rows):
        for p in x["partier"]:
            if p["id"]["navn"] == "Blanke":
                blank += p["stemmer"]["resultat"]["antall"]["total"]; continue
            V[r, col[nm(p["id"])]] = p["stemmer"]["resultat"]["antall"]["total"]
    ids = [f"{x['kommuneNr']}|{x['kretsNr']}" for x in rows]
    style = [x["fylkeNavn"] for x in rows]
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    land = json.load(open(base / f"totalrapport_st_{yr}_partier_land.json"))["geografi"][0]["partier"]
    pub = {}
    for p in land:
        if p["id"]["navn"] != "Blanke":
            pub[nm(p["id"])] = p["stemmer"]["resultat"]["antall"]["total"]
    mine = dict(zip(order, np.nansum(V, axis=0)))
    differ = {k: (mine.get(k), pub.get(k)) for k in set(mine) | set(pub) if mine.get(k) != pub.get(k)}
    facts = {"rows_in_file": len(d), "rows_dropped_empty_placeholder": len(d) - len(rows), "polls": len(rows),
             "uoppgitt_krets_polls_kept": int(sum(x["kretsNr"] == "0000" for x in rows)), "blank_ballots_dropped": float(blank),
             "options_sum": float(np.nansum(V)), "publisher_party_votes_total": float(sum(pub.values())),
             "parties_differing_from_publisher_land_total": differ}
    # turnout: registered = the row's antallStemmeberettigede (0 = no electors, read as no figure); voters = the stemmer file's own
    # approved-votes total (blank included) + rejected votes, i.e. the votes counted in this row, the same votes the parties' columns are drawn from
    # registered only where the row is the municipality's only row: elsewhere advance votes sit in the municipality's "Uoppgitt krets" row, so a polling
    # district's electors are not the people whose votes are in that row
    nrow = pd.Series([x["kommuneNr"] for x in rows]).value_counts()
    reg = np.array([x["antallStemmeberettigede"] if nrow[x["kommuneNr"]] == 1 else 0 for x in rows], float)
    reg[reg == 0] = np.nan
    vot = np.full(len(rows), np.nan)
    sf = base / f"totalrapport_st_{yr}_stemmer_stemmekrets.json"
    if sf.exists():
        sm = {(x["kommuneNr"], x["kretsNr"]): x["stemmer"] for x in json.load(open(sf))["geografi"]}
        for r, x in enumerate(rows):
            s = sm.get((x["kommuneNr"], x["kretsNr"]))
            if s:
                vot[r] = s["godkjente"]["totalt"] + s["forkastede"]["totalt"]
    tn = {k: v for k, v in (("registered", reg), ("voters", vot)) if not np.isnan(v).all()}
    out = {"name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": [x["kommuneNr"] for x in rows], "grp": grp, "style": style,
            "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}
    if tn:
        out["turnout"] = tn
    return out
