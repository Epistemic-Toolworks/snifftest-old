"""Sweden, Riksdag election, final count by election district (valdistrikt), Valmyndigheten. arg: folder name (se-nat-2022-09-11).
File: "Roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-riksdagsvalet-2022.xlsx", sheet roster_RD:
one row per district x party, plus per-district rows labelled "Summa giltiga roster" (valid votes), "Valdeltagande" (all votes cast),
"blanka roster", "ovriga ogiltiga" and "ej anmalt deltagande" (invalid ballots). The other sheets (pivots) are not read.
Poll = the column Distrikt (e.g. RD-01-80-0100: lan 01, kommun 80, district 0100): 6,578 of them.
Rows dropped (by the label in column Parti): the five labels above are totals or invalid-ballot counts, not options;
"ovriga anmalda partier" (26 votes in the whole country) is the publisher's bucket for write-ins of registered parties
that have no ballot, so it is dropped as a write-in total (the valid votes of the options then fall 26 short of the publisher's valid votes;
facts says so). No poll rows are dropped.
Options = the parties named in column Parti, in the file's order of first appearance. A party with no row at a district got no votes there:
the national ballot lets any registered party be voted for anywhere, so a missing row is 0, not NaN.
Municipality = kommun (the code is lan+kommun taken from Distrikt, 290 of them; column Kommun is the name).
Type of poll (grp) = "valdistrikt" (ordinary election district) or "uppsamlingsdistrikt" (district number 0000 in Distrikt, one per kommun,
273 of them: the municipality-level collecting district where late-arriving advance votes and votes received elsewhere are counted).
Both kept as polls. Style = "all" (one national party list ballot; the 29 constituencies, column Valkretsnamn, do not change the parties).
Kind = lists. ref = None.
facts: sums of the options and of the file's own valid / invalid rows, compared with sheet Riket of
slutligt-valresultat-riksdagen-jamforande-statistik-2018-2022.xlsx (the publisher's national totals)."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

FILES = {"se-nat-2022-09-11": ("Roster-per-distrikt-slutligt-antal-roster-inklusive-totalt-valdeltagande-riksdagsvalet-2022.xlsx",
                               "slutligt-valresultat-riksdagen-jamforande-statistik-2018-2022.xlsx",
                               "Sweden, Riksdag, 11 September 2022, final count by election district (valdistrikt)")}
NOT_OPTIONS = {"Summa giltiga röster", "Valdeltagande", "blanka röster", "övriga ogiltiga", "ej anmält deltagande", "övriga anmälda partier"}


def read(root, arg="se-nat-2022-09-11"):
    f, f2, what = FILES[arg]
    base = Path(root) / arg
    ws = openpyxl.load_workbook(base / f, read_only=True)["roster_RD"]
    rows = list(ws.iter_rows(values_only=True))
    t = pd.DataFrame(rows[1:], columns=[str(c).strip() for c in rows[0]])
    for c in ("Distrikt", "Kommun", "Parti"):
        t[c] = t[c].astype(str).str.strip()
    p = t.Distrikt.str.split("-", expand=True)
    t["kk"] = p[1] + p[2]
    rest = t[~t.Parti.isin(NOT_OPTIONS)]
    order = list(dict.fromkeys(rest.Parti))
    w = rest.pivot_table(index="Distrikt", columns="Parti", values="Röster", aggfunc="sum")[order].fillna(0.0)
    info = t.drop_duplicates("Distrikt").set_index("Distrikt").loc[w.index]
    ids = list(w.index)
    n = len(ids)
    grp = ["uppsamlingsdistrikt" if i.endswith("-0000") else "valdistrikt" for i in ids]
    V = w.values.astype(float)
    ex = {k: float(t[t.Parti == k].Röster.sum()) for k in NOT_OPTIONS}
    # publisher's national totals (sheet Riket of the summary file)
    rk = openpyxl.load_workbook(base / f2, read_only=True)["Riket"]
    pub = {r[1]: r[2] for r in rk.iter_rows(values_only=True) if r[1]}
    facts = {"rows_in_file": int(len(t)), "polls": n, "rows_dropped": "labels " + "; ".join(sorted(NOT_OPTIONS)),
             "options_sum": float(V.sum()), "file_valid_votes_rows": ex["Summa giltiga röster"], "write_in_registered_parties_dropped": ex["övriga anmälda partier"],
             "invalid_blank": ex["blanka röster"], "invalid_other": ex["övriga ogiltiga"], "invalid_unregistered": ex["ej anmält deltagande"],
             "publisher_valid_votes": float(pub.get("Giltiga Röster", np.nan)), "publisher_votes_cast": float(pub.get("Valdeltagande", np.nan)),
             "file_votes_cast_rows": ex["Valdeltagande"], "uppsamlingsdistrikt": int(sum(g == "uppsamlingsdistrikt" for g in grp))}
    # turnout: voters = the file's own "Valdeltagande" row of the district (all ballots cast); registered = column Röstberättigade (0 at districts with no electors = no figure)
    tn = {"voters": pd.to_numeric(t[t.Parti == "Valdeltagande"].drop_duplicates("Distrikt").set_index("Distrikt")["Röster"]).reindex(ids).to_numpy(float)}
    if "Röstberättigade" in t.columns:
        rg = pd.to_numeric(t["Röstberättigade"]).groupby(t.Distrikt).max().reindex(ids).to_numpy(float)
        rg[rg == 0] = np.nan
        tn["registered"] = rg
    return {"turnout": tn, "name": arg, "tested_on": what, "kind": "lists", "ids": ids, "muni": list(info.kk), "grp": grp, "style": ["all"] * n,
            "contests": {"lists": {"opts": order, "V": V, "ref": None}}, "facts": facts}
