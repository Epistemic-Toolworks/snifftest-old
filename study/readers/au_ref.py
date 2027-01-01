"""Australia, referendum of 14 October 2023 (the Voice), AEC Tally Room CSV downloads, by polling place.
arg: au-nat-2023-10-14.  Kind: questions (one question, so ref None).

Files: ReferendumPollingPlaceResultsByStateDownload-29581-<STATE>.csv (eight, one banner line above the header),
GeneralPollingPlacesDownload-29581.csv (type of poll), ReferendumVotesCountedByDivisionDownload-29581.csv and
ReferendumInformalByDivisionDownload-29581.csv (the AEC's own totals for `facts`).
Poll: one polling place = (DivisionID, PollingPlaceId); id "<DivisionID>|<PollingPlaceId>". One row per place
(QuestionNo is 1 throughout). No total rows exist and none is dropped. Options: "Yes", "No" (formal votes); informal
votes are not an option. Division-level declaration votes (postal, absent, provisional, pre-poll declaration) are not
rows in this file (the AEC gives only their counts by division, not yes/no), so they are left out; the AEC's yes/no
totals including them are on its national results page (saved beside), and are not comparable with the place sums.
Style "all" (one national ballot); municipality = the division (DivisionName).
Type of poll = PollingPlaceTypeID from the places file, read from the names: 1 ordinary polling place, 2 special hospital
team, 3 remote mobile team, 4 other mobile team, 5 pre-poll voting centre (names end PPVC); the AEC does not define the
codes on the page. The places file has rows with one extra empty field (e.g. Dimboola), so only its first six columns
are read, with the csv module.
facts: polling-place total votes (formal plus informal) equal the AEC's "ordinary votes" by division in every division.
"""
import csv
from pathlib import Path

import pandas as pd

STATES = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
TYPES = {1: "ordinary", 2: "special hospital team", 3: "remote mobile team", 4: "other mobile team", 5: "pre-poll voting centre"}


def _csv(path):
    return pd.read_csv(path, skiprows=1, encoding="utf-8-sig")


def _places(path):
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        r = csv.reader(f); next(r); next(r)
        for row in r:
            if len(row) >= 6:
                out[(int(row[1]), int(row[3]))] = int(row[4])
    return out


def read(root, arg="au-nat-2023-10-14"):
    d = Path(root) / arg
    t = pd.concat([_csv(d / f"ReferendumPollingPlaceResultsByStateDownload-29581-{s}.csv") for s in STATES], ignore_index=True)
    pl = _places(d / "GeneralPollingPlacesDownload-29581.csv")
    vc = _csv(d / "ReferendumVotesCountedByDivisionDownload-29581.csv").set_index("DivisionID")
    inf = _csv(d / "ReferendumInformalByDivisionDownload-29581.csv").set_index("DivisionID")
    ids = (t.DivisionID.astype(str) + "|" + t.PollingPlaceId.astype(str)).tolist()
    typ = [TYPES.get(pl.get((int(a), int(b))), "unknown") for a, b in zip(t.DivisionID, t.PollingPlaceId)]
    V = t[["YesVotes", "NoVotes"]].values.astype(float)
    g = t.groupby("DivisionID")[["TotalVotes", "FormalVotes", "InformalVotes"]].sum()
    tv = pd.to_numeric(t["TotalVotes"], errors="coerce").to_numpy(float)     # the file's own TotalVotes cell (formal + informal) per place; no registered figure in the file
    return {"turnout": {"voters": tv}, "name": arg, "tested_on": "Australia, referendum (the Voice), 14 October 2023, by polling place", "kind": "questions", "ids": ids,
            "muni": t.DivisionName.tolist(), "grp": typ, "style": ["all"] * len(ids),
            "contests": {"Q1": {"opts": ["Yes", "No"], "V": V, "ref": None}},
            "place": t.PollingPlaceNm.tolist(),
            "facts": {"rows_in_file": int(len(t)), "rows_dropped": 0, "polls": len(ids), "yes": float(V[:, 0].sum()), "no": float(V[:, 1].sum()),
                      "informal_at_places": float(t.InformalVotes.sum()), "polls_without_type": int(sum(x == "unknown" for x in typ)),
                      "divisions_where_place_total_differs_from_aec_ordinary": int(((g.TotalVotes - vc.OrdinaryVotes.reindex(g.index)) != 0).sum()), "divisions": int(len(g)),
                      "aec_ordinary_votes": float(vc.OrdinaryVotes.sum()), "aec_informal_all_vote_types": float(inf.InformalVotes.sum()),
                      "declaration_votes": "not rows in this file; left out"}}
