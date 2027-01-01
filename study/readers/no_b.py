"""Norway, Storting 2013 and the municipal (kommunestyre) and county (fylkesting) elections of 2019 and 2023, by polling district (stemmekrets),
Valgdirektoratet (valgresultat.no). arg: folder name (no-nat-2013-09-09, no-muni-2019-09-09, no-county-2019-09-09, no-muni-2023-09-11, no-county-2023-09-11).
Same layout and rules as no.py (which is not edited; its table only lists 2017/2021/2025): file totalrapport_<st|ko|fy>_<year>_partier_stemmekrets.json
(the site's export report "partier" at level stemmekrets: "geografi" = rows with fylkeNr/fylkeNavn, kommuneNr/kommuneNavn, kretsNr/kretsNavn and a list "partier"
with stemmer.resultat.antall.total, .fhs = of which advance).
Poll = kommuneNr + kretsNr. Dropped: geografi rows whose "partier" list is empty (placeholder rows for municipality numbers of other years' maps; counted in facts).
All other rows stay, including kretsNr 0000 "Uoppgitt krets" rows (advance or other votes not assigned to a district; one per municipality), which are kept as polls.
In 2013 most municipalities (428 of 648 non-empty rows) publish ONLY that 0000 row: the 2013 file is mostly municipality-level (see facts).
Options = parties/lists in "partier", in file order; "Blanke" (blank ballots) dropped. A name carried by two party codes becomes "name [code]". NaN = not on that ballot.
For the municipal election the lists differ by municipality (many local lists), so style = municipality (kommune); for the county election and the Storting style = county.
Municipality = kommuneNr. Type of poll: no column; with several styles README rule 5 sets the type to the style (not pooled into "other types" here, sweep.py does that, so that every type lies inside one style).
Kind = lists. ref = None.
facts: sums over polls compared with the publisher's national report (partier/land and stemmer/land JSON in the same folder; same API)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"no-nat-2013-09-09": ("st", "2013", "Norway, Storting, 9 September 2013, by polling district (stemmekrets)", "fylk"),
         "no-muni-2019-09-09": ("ko", "2019", "Norway, municipal councils, 9 September 2019, by polling district (stemmekrets)", "kom"),
         "no-county-2019-09-09": ("fy", "2019", "Norway, county councils, 9 September 2019, by polling district (stemmekrets)", "fylk"),
         "no-muni-2023-09-11": ("ko", "2023", "Norway, municipal councils, 11 September 2023, by polling district (stemmekrets)", "kom"),
         "no-county-2023-09-11": ("fy", "2023", "Norway, county councils, 11 September 2023, by polling district (stemmekrets)", "fylk")}


def read(root, arg="no-nat-2013-09-09"):
    t, yr, what, sty = FILES[arg]
    base = Path(root) / arg
    d = json.load(open(base / f"totalrapport_{t}_{yr}_partier_stemmekrets.json"))["geografi"]
    rows = [x for x in d if x["partier"]]
    dup = {}
    for x in rows:
        for p in x["partier"]:
            dup.setdefault(p["id"]["navn"], set()).add(p["id"]["partikode"])

    def nm(i):
        return i["navn"] + (f" [{i['partikode']}]" if len(dup[i["navn"]]) > 1 else "")
    order = []
    seen = set()
    for x in rows:
        for p in x["partier"]:
            n = nm(p["id"])
            if p["id"]["navn"] != "Blanke" and n not in seen:
                seen.add(n); order.append(n)
    col = {n: i for i, n in enumerate(order)}
    V = np.full((len(rows), len(order)), np.nan)
    blank = 0
    for r, x in enumerate(rows):
        for p in x["partier"]:
            if p["id"]["navn"] == "Blanke":
                blank += p["stemmer"]["resultat"]["antall"]["total"]; continue
            V[r, col[nm(p["id"])]] = p["stemmer"]["resultat"]["antall"]["total"]
    ids = [f"{x['kommuneNr']}|{x['kretsNr']}" for x in rows]
    if sty == "kom":
        style = [f"{x['kommuneNr']} {x['kommuneNavn']}" for x in rows]
    else:
        style = [x["fylkeNavn"] for x in rows]
    grp = list(style)   # type = style (rule 5); the pooling of types under 150 polls into "other types" is done by sweep.py, so every type here lies inside one style
    land = json.load(open(base / f"totalrapport_{t}_{yr}_partier_land.json"))["geografi"][0]["partier"]
    pub = {}
    for p in land:
        if p["id"]["navn"] != "Blanke":
            pub[nm(p["id"])] = pub.get(nm(p["id"]), 0) + p["stemmer"]["resultat"]["antall"]["total"]
    mine = dict(zip(order, np.nansum(V, axis=0)))
    differ = {k: (mine.get(k), pub.get(k)) for k in set(mine) | set(pub) if mine.get(k) != pub.get(k)}
    st = json.load(open(base / f"totalrapport_{t}_{yr}_stemmer_land.json"))
    facts = {"rows_in_file": len(d), "rows_dropped_empty_placeholder": len(d) - len(rows), "polls": len(rows),
             "uoppgitt_krets_polls_kept": int(sum(x["kretsNr"] == "0000" for x in rows)),
             "municipalities_with_only_a_0000_row": int(len({x["kommuneNr"] for x in rows}) - len({x["kommuneNr"] for x in rows if x["kretsNr"] != "0000"})),
             "blank_ballots_dropped": float(blank), "options_sum": float(np.nansum(V)), "publisher_party_votes_total": float(sum(pub.values())),
             "parties_differing_from_publisher_land_total": differ, "publisher_stemmer_land_head": json.dumps(st)[:300]}
    # turnout: registered = the row's antallStemmeberettigede (0 = no electors, read as no figure); voters = the stemmer file's own
    # approved-votes total (blank included) + rejected votes, i.e. the votes counted in this row, the same votes the parties' columns are drawn from
    # registered only where the row is the municipality's only row: elsewhere advance votes sit in the municipality's "Uoppgitt krets" row, so a polling
    # district's electors are not the people whose votes are in that row
    nrow = pd.Series([x["kommuneNr"] for x in rows]).value_counts()
    reg = np.array([x["antallStemmeberettigede"] if nrow[x["kommuneNr"]] == 1 else 0 for x in rows], float)
    reg[reg == 0] = np.nan
    vot = np.full(len(rows), np.nan)
    sf = base / f"totalrapport_{t}_{yr}_stemmer_stemmekrets.json"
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
