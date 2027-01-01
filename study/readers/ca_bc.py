"""British Columbia provincial general elections, Elections BC results in the BC Data Catalogue ("Provincial Voting Results").
arg: the vote's folder name: ca-bc-2017-05-09, ca-bc-2020-10-24 (file provincial_voting_results_by_va.csv, voting areas)
or ca-bc-2024-10-19 (file provincial_voting_results_by_voting_place.csv, voting places). One folder per vote; the
file holds other events too (by-elections, other years), so rows are first cut to the one general election.

Kind: races (one seat per district, candidates differ by district). Style = the electoral district (ED_NAME).
Rows are one candidate (or the rejected-ballot count) at one counting unit; a row is "Valid" or "Rejected" (VOTE_CATEGORY).

A poll is one counting unit the publisher reports: electoral district + voting opportunity + unit, where the unit is the
voting area (EDVA_CODE) for "General voting" 2017 and 2020, the voting location (name and address id) for advance voting
(2017, 2020) and for advance and final voting (2024), and the whole district for the other opportunities (absentee, special,
mail, district electoral office, telephone), which the publisher reports once per district.
Type of poll (grp) = VOTING_OPPORTUNITY as published ("General voting", "Advance voting", "s. 98 Special", "s. 99 Absentee - in ED",
"s. 100 Absentee - out of ED", "s. 101 Absentee - advance", "s. 104 Voting in DEO office", "s. 106 Voting by mail" in 2017 and 2020;
"Final voting", "Advance voting", "Advance voting - out-of-district", "Final voting - out-of-district", "Assisted telephone voting",
"DEO office voting", "Special voting", "Vote by mail" in 2024). The file has no municipality: muni = the electoral district name.

Rows dropped: only polls the publisher marks as combined into another (COMBINED_INDICATOR = Y) AND whose every row has zero votes
(valid and rejected): the votes of such a poll are reported under RESULTS_REPORTED_UNDER. A combined poll that carries votes
(the one the others were combined into, and two cases where the target name is spelled differently) stays. Nothing else is dropped.
Rejected-ballot rows are not options (rule 2) and are summed in facts.

Options = party labels (AFFILIATION), in the order they first appear in the file (district by district), then "other candidates"
last. A candidate whose label is blank, or shared with another candidate in the same district, goes into "other candidates" in
that district (so "Independent" is its own column only in a district with exactly one independent). A label not on a district's
ballot is NaN there. ref None (races).

facts: rows in the event, polls kept, rows and polls dropped, valid and rejected totals, the same by district, and the publisher's
own national totals typed in from its Statement of Votes (see VERIFY.txt in the folder) with whether they are equal."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

VA = "provincial_voting_results_by_va.csv"
VP = "provincial_voting_results_by_voting_place.csv"
# folder -> (file, tested_on, publisher's own national totals: valid votes, rejected ballots)
VOTES = {
    "ca-bc-2017-05-09": (VA, "2017 General Election", "British Columbia, 41st general election, 9 May 2017, by voting area", (1974712, 11662)),
    "ca-bc-2020-10-24": (VA, "2020 General Election", "British Columbia, 42nd general election, 24 October 2020, by voting area", (1883632, 14921)),
    "ca-bc-2024-10-19": (VP, "2024 Provincial General Election", "British Columbia, 43rd general election, 19 October 2024, by voting place", (2105341, 4317)),
}


def _load(path):
    raw = Path(path).read_bytes()
    if raw[:3] == b"\xef\xbb\xbf":
        raw = raw[3:]
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("cp1252")   # the by-voting-area file is Windows-1252 (accents in names)
    import io
    return pd.read_csv(io.StringIO(txt), dtype=str, keep_default_na=False)


def read(root, arg="ca-bc-2024-10-19"):
    fname, event, what, official = VOTES[arg]
    t = _load(Path(root) / arg / fname)
    t = t[t.EVENT_NAME == event].copy()
    assert len(t), "event not found"
    t["v"] = t.VOTES_CONSIDERED.astype(int)
    for c in ("VA_CODE", "EDVA_CODE", "VOTING_LOCATION", "ADDRESS_STANDARD_ID"):
        t[c] = t[c].fillna("")
    unit = np.where(t.EDVA_CODE != "", t.EDVA_CODE, np.where(t.VOTING_LOCATION != "", t.VOTING_LOCATION + "#" + t.ADDRESS_STANDARD_ID, ""))
    t["pid"] = t.ED_ABBREVIATION + "|" + t.VOTING_OPPORTUNITY + "|" + pd.Series(unit, index=t.index)
    # polls combined into another and carrying no votes of their own
    g = t.groupby("pid", sort=False)
    tot = g.v.sum()
    comb = g.COMBINED_INDICATOR.agg(lambda s: (s == "Y").all())
    drop_polls = set(tot.index[comb & (tot == 0)])
    dropped_rows = int(t.pid.isin(drop_polls).sum())
    carrying = int((comb & (tot > 0) & (g.RESULTS_REPORTED_UNDER.first() != "")).sum())
    t = t[~t.pid.isin(drop_polls)]
    valid = t[t.VOTE_CATEGORY == "Valid"].copy()
    rej = t[t.VOTE_CATEGORY == "Rejected"]
    # option label per candidate: party label if one candidate in the district has it, else "other candidates"
    cand = valid[["ED_NAME", "CANDIDATE", "AFFILIATION"]].drop_duplicates()
    n = cand.groupby(["ED_NAME", "AFFILIATION"]).CANDIDATE.transform("size")
    cand["opt"] = np.where((cand.AFFILIATION != "") & (n == 1), cand.AFFILIATION, "other candidates")
    valid = valid.merge(cand, on=["ED_NAME", "CANDIDATE", "AFFILIATION"], how="left")
    first_seen = list(dict.fromkeys(valid.opt))
    opts = [o for o in first_seen if o != "other candidates"] + (["other candidates"] if "other candidates" in first_seen else [])
    w = valid.pivot_table(index="pid", columns="opt", values="v", aggfunc="sum", sort=False)
    polls = pd.Index(list(dict.fromkeys(t.pid)))
    w = w.reindex(index=polls, columns=opts)
    info = t.drop_duplicates("pid").set_index("pid").loc[polls]
    style = info.ED_NAME.values
    onballot = cand.groupby("ED_NAME").opt.agg(set)
    mask = np.array([[o in onballot[s] for o in opts] for s in style])
    V = w.values.astype(float)
    holes = int((mask & ~np.isfinite(V)).sum())   # on the ballot but no row for it in this poll
    V[mask & ~np.isfinite(V)] = 0.0
    V[~mask] = np.nan
    ed_valid = valid.groupby("ED_NAME").v.sum()
    ed_rej = rej.groupby("ED_NAME").v.sum()
    facts = {
        "rows_in_event": int(len(t) + dropped_rows), "polls": len(polls), "polls_dropped_combined_zero": len(drop_polls), "rows_dropped": dropped_rows,
        "combined_polls_kept_with_votes": carrying, "options_with_no_row_in_poll_set_to_0": holes,
        "valid_votes": float(valid.v.sum()), "rejected_ballots": float(rej.v.sum()),
        "valid_by_district": {k: int(v) for k, v in ed_valid.items()}, "rejected_by_district": {k: int(v) for k, v in ed_rej.items()},
        "districts": int(t.ED_NAME.nunique()),
        "publisher_valid_votes": official[0], "publisher_rejected_ballots": official[1],
        "valid_equal_publisher": bool(valid.v.sum() == official[0]), "rejected_equal_publisher": bool(rej.v.sum() == official[1]),
        "publisher_source": "Elections BC Statement of Votes (national totals); per-district check in VERIFY.txt",
    }
    return {"name": arg, "tested_on": what, "kind": "races", "ids": list(polls), "muni": list(info.ED_NAME.values), "grp": list(info.VOTING_OPPORTUNITY.values),
            "style": list(style), "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
