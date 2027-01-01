"""British Columbia provincial general elections of 2013, 2009 and 2005, from the same Elections BC results file as ca_bc.py (BC Data
Catalogue, "Provincial Voting Results", provincial_voting_results_by_va.csv, voting areas, all events 2005-2020; the file is the same, each
vote has its own folder). arg: ca-bc-2013-05-14, ca-bc-2009-05-12 or ca-bc-2005-05-17. Rows are first cut to the one general election
(EVENT_NAME '2013 General Election', ...).
Everything is as in ca_bc.py (kind races; style = electoral district; poll = district + voting opportunity + voting area for General voting,
voting location for Advance voting, the whole district for the other opportunities; type of poll = VOTING_OPPORTUNITY as published; municipality =
the district; polls the publisher combined into another AND with zero votes on every row are dropped, a combined poll that carries votes is
kept; options = party labels, a blank or shared label goes to "other candidates"), with one difference: a candidate labelled "Independent" has no
party and also goes to "other candidates" (README rule 6), where ca_bc.py keeps a lone "Independent" as its own column. Where an opportunity or
column is missing in an older event the reader says so in facts.
Totals: the publisher's own count of ballots cast ("Registered voters who voted", elections.bc.ca/resources/results/voter-turnout/, page saved
in the folder as voter-turnout.html) is compared with this table's valid votes + rejected ballots. The publisher's Statement of Votes PDFs for
these years (21 to 57 MB each) were not fetched (disk and budget); the per-district totals are not compared.
Publisher's own list of corrections: for 2005 the folder holds 2005-Errata.pdf (Errata to the 2005 Statement of Votes / Report of the Chief
Electoral Officer); it was not applied (nothing is corrected)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

VA = "provincial_voting_results_by_va.csv"
VP = "provincial_voting_results_by_voting_place.csv"
NO_PARTY = ("", "Independent")
# folder -> (file, tested_on, publisher's own national totals: valid votes, rejected ballots)
# folder -> (file, event name, tested_on, publisher's own count of ballots cast = valid + rejected)
VOTES = {
    "ca-bc-2013-05-14": (VA, "2013 General Election", "British Columbia, 40th general election, 14 May 2013, by voting area", 1813912),
    "ca-bc-2009-05-12": (VA, "2009 General Election", "British Columbia, 39th general election, 12 May 2009, by voting area", 1651567),
    "ca-bc-2005-05-17": (VA, "2005 General Election", "British Columbia, 38th general election, 17 May 2005, by voting area", 1774269),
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


def read(root, arg="ca-bc-2013-05-14"):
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
    # README rule 6: a candidate with no party goes to "other candidates". In this file that is a blank AFFILIATION or the word "Independent"
    # (ca_bc.py keeps a lone "Independent" as its own column; this reader does not).
    no_party = cand.AFFILIATION.isin(NO_PARTY)
    cand["opt"] = np.where(~no_party & (n == 1), cand.AFFILIATION, "other candidates")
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
        "publisher_ballots_cast": official, "valid_plus_rejected": float(valid.v.sum() + rej.v.sum()),
        "ballots_cast_equal_publisher": bool(valid.v.sum() + rej.v.sum() == official),
        "difference_from_publisher": float(valid.v.sum() + rej.v.sum() - official),
        "publisher_source": "Elections BC voter-turnout page, 'Registered voters who voted' (voter-turnout.html in the folder)",
        "voting_opportunities_in_event": sorted(set(t.VOTING_OPPORTUNITY)),
        "other_candidates": f"{int(no_party.sum())} candidates with no party (AFFILIATION blank or 'Independent'); "
                            f"party labels shared inside a district: {sorted(set(cand.AFFILIATION[~no_party & (n > 1)]))}",
    }
    return {"name": arg, "tested_on": what, "kind": "races", "ids": list(polls), "muni": list(info.ED_NAME.values), "grp": list(info.VOTING_OPPORTUNITY.values),
            "style": list(style), "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
