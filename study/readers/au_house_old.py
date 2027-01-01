"""Australia, House of Representatives general elections 2004-2016 (AEC Tally Room CSV downloads), by polling place.
Same layout as au_house.py (which reads 2019-2025); a separate file so the older reader is untouched. The 2004 files have
SittingMemberFl in place of Elected/HistoricElected (no effect: those columns are not read), and no Latitude/Longitude.
arg: the vote's folder name: au-nat-2016-07-02, au-nat-2013-09-07, au-nat-2010-08-21, au-nat-2007-11-24 or au-nat-2004-10-09.  Kind: mixed.

Files read (all in the folder): HouseStateFirstPrefsByPollingPlaceDownload-<event>-<STATE>.csv (eight files),
HouseTcpByCandidateByPollingPlaceDownload-<event>.csv, GeneralPollingPlacesDownload-<event>.csv (type of poll), and for
the sums in `facts` HouseFirstPrefsByCandidateByVoteTypeDownload / HouseTcpByCandidateByVoteTypeDownload.
All have a one-line banner above the header row (skipped).

Poll: one polling place = (DivisionID, PollingPlaceID); the id is "<DivisionID>|<PollingPlaceID>". Every row of the
first-preference files is a candidate row of a polling place, plus one "Informal" row per polling place (CandidateID 999,
PartyNm "Informal"): the informal rows are the only rows dropped (informal votes are not an option); no total rows exist.
Division-level declaration votes (absent, provisional, postal, pre-poll declaration) are NOT rows in these files (they
are only in the by-vote-type files, per candidate per division, not per place), so they are left out. The AEC counts
pre-poll voting centres (PPVC) as polling places, and they are kept (type "pre-poll voting centre").

Contests:
 - first_preferences: one column per party label (PartyAb as published; options in order of first appearance, files in
   state order NSW, VIC, QLD, WA, SA, TAS, ACT, NT). Candidates labelled IND or NAFD (the AEC's two labels for no party:
   PartyNm "Independent", and PartyNm blank = "Non Affiliated" in the AEC's by-party file; 2 to 10 NAFD candidates per
   election) and any label shared by two or more candidates inside one division are summed in "other candidates"
   (last column). NaN where no candidate carried that label in the division; 0 where the candidate polled 0 there.
   (au_house.py, which reads 2019-2025, still gives NAFD a column of its own; this file was corrected by the checker.)
 - two_candidate: the two-candidate-preferred count: columns "first" and "second" = the two candidates in the order
   the file lists them at that polling place (ballot-position order in the files). NaN if the file has no two rows for
   the place (none occur in the three files read).
 ref: each contest is the other's.
Municipality = style = the division (DivisionNm); there is no smaller area above the polling place.
Type of poll = GeneralPollingPlaces PollingPlaceTypeID, read from the names it carries: 1 ordinary polling place,
2 special hospital team, 3 remote mobile team, 4 other mobile team, 5 pre-poll voting centre (names end in PPVC; in 2019
also "Divisional Office (PREPOLL)"). The AEC page does not define the codes; this is the reading from the names.
facts: polling-place sums equal the AEC's own "ordinary votes" by candidate by division (the by-vote-type files; the AEC's
"ordinary" there is every polling place, pre-poll voting centres included), first preferences and two-candidate-preferred.
"""
import csv
import glob
from pathlib import Path

import numpy as np
import pandas as pd

STATES = ["NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"]
TYPES = {1: "ordinary", 2: "special hospital team", 3: "remote mobile team", 4: "other mobile team", 5: "pre-poll voting centre"}
NO_PARTY = ["IND", "NAFD"]     # the AEC's two labels for a candidate with no party: "Independent" and "Non Affiliated" (PartyNm blank)
WHAT = {"au-nat-2016-07-02": "Australia, House of Representatives, 2 July 2016", "au-nat-2013-09-07": "Australia, House of Representatives, 7 September 2013",
        "au-nat-2010-08-21": "Australia, House of Representatives, 21 August 2010", "au-nat-2007-11-24": "Australia, House of Representatives, 24 November 2007",
        "au-nat-2004-10-09": "Australia, House of Representatives, 9 October 2004"}


def _csv(path):
    try:
        return pd.read_csv(path, skiprows=1, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(path, skiprows=1, encoding="latin-1")


def _places(path):
    """First six columns only (some rows in AEC place files carry an extra empty field further right)."""
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        r = csv.reader(f); next(r); next(r)
        for row in r:
            if len(row) >= 6:
                out[(int(row[1]), int(row[3]))] = int(row[4])
    return out


def read(root, arg="au-nat-2016-07-02"):
    d = Path(root) / arg
    ev = Path(glob.glob(str(d / "HouseTcpByCandidateByPollingPlaceDownload-*.csv"))[0]).stem.split("-")[-1]
    fp = pd.concat([_csv(d / f"HouseStateFirstPrefsByPollingPlaceDownload-{ev}-{s}.csv") for s in STATES], ignore_index=True)
    tcp = _csv(d / f"HouseTcpByCandidateByPollingPlaceDownload-{ev}.csv")
    pl = _places(d / f"GeneralPollingPlacesDownload-{ev}.csv")
    n_rows = len(fp)
    inf = fp[(fp.PartyNm == "Informal") | (fp.CandidateID == 999)]
    cand = fp.drop(inf.index).copy()
    # label: PartyAb; IND or NAFD (no party), or a label shared inside one division, goes to "other candidates"
    cnt = cand.groupby(["DivisionID", "PartyAb"]).CandidateID.transform("nunique")
    cand["lab"] = np.where(cand.PartyAb.isin(NO_PARTY) | (cnt > 1), "other candidates", cand.PartyAb)
    cand["pid"] = cand.DivisionID.astype(str) + "|" + cand.PollingPlaceID.astype(str)
    polls = fp.drop_duplicates(["DivisionID", "PollingPlaceID"])[["DivisionID", "PollingPlaceID", "DivisionNm"]]
    polls = polls.assign(pid=polls.DivisionID.astype(str) + "|" + polls.PollingPlaceID.astype(str))
    ids = polls.pid.tolist()
    labs = list(dict.fromkeys(cand.lab)); labs = [x for x in labs if x != "other candidates"] + (["other candidates"] if (cand.lab == "other candidates").any() else [])
    W = cand.pivot_table(index="pid", columns="lab", values="OrdinaryVotes", aggfunc="sum").reindex(index=ids, columns=labs)
    t = tcp.copy(); t["pid"] = t.DivisionID.astype(str) + "|" + t.PollingPlaceID.astype(str); t["k"] = t.groupby("pid").cumcount()
    T = t[t.k < 2].pivot(index="pid", columns="k", values="OrdinaryVotes").reindex(index=ids, columns=[0, 1])
    two = t.groupby("pid").size()
    # sums against the AEC's by-vote-type files (ordinary = all polling places)
    vf = _csv(d / f"HouseFirstPrefsByCandidateByVoteTypeDownload-{ev}.csv"); vt = _csv(d / f"HouseTcpByCandidateByVoteTypeDownload-{ev}.csv")
    a = fp.groupby(["DivisionID", "CandidateID"]).OrdinaryVotes.sum(); b = vf.set_index(["DivisionID", "CandidateID"]).OrdinaryVotes
    a2 = tcp.groupby(["DivisionID", "CandidateID"]).OrdinaryVotes.sum(); b2 = vt.set_index(["DivisionID", "CandidateID"]).OrdinaryVotes
    d1 = (a.reindex(b.index).fillna(-1) - b); d2 = (a2.reindex(b2.index).fillna(-1) - b2)
    typ = [TYPES.get(pl.get((int(a_), int(b_))), "unknown") for a_, b_ in zip(polls.DivisionID, polls.PollingPlaceID)]
    n = len(ids)
    return {"name": arg, "tested_on": WHAT[arg] + ", by polling place", "kind": "mixed", "ids": ids, "muni": polls.DivisionNm.tolist(),
            "grp": typ, "style": polls.DivisionNm.tolist(),
            "contests": {"first_preferences": {"opts": labs, "V": W.values.astype(float), "ref": "two_candidate"},
                         "two_candidate": {"opts": ["first", "second"], "V": T.values.astype(float), "ref": "first_preferences"}},
            "facts": {"rows_in_first_pref_files": int(n_rows), "informal_rows_dropped": int(len(inf)), "polls": n, "polling_places_in_place_file": len(pl),
                      "polls_without_type": int(sum(x == "unknown" for x in typ)), "tcp_rows": int(len(tcp)), "polls_without_two_tcp_rows": int((two.reindex(ids).fillna(0) != 2).sum()),
                      "first_pref_votes_polls_sum": float(cand.OrdinaryVotes.sum()), "informal_votes_polls_sum": float(inf.OrdinaryVotes.sum()),
                      "aec_ordinary_first_pref_candidates_formal_sum": float(vf[vf.CandidateID != 999].OrdinaryVotes.sum()),
                      "first_pref_candidate_division_cells_differing_from_aec": int((d1 != 0).sum()), "of": int(len(b)),
                      "tcp_candidate_division_cells_differing_from_aec": int((d2 != 0).sum()), "tcp_of": int(len(b2)),
                      "tcp_votes_polls_sum": float(tcp.OrdinaryVotes.sum()), "aec_ordinary_tcp_sum": float(vt.OrdinaryVotes.sum()),
                      "declaration_votes": "not rows in these files; left out"}}
