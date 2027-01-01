"""Saskatchewan, provincial general elections of 2024, 2020 and 2016, Elections Saskatchewan "poll by poll results" CSV (one file per election,
linked from https://www.elections.sk.ca/reports-data/election-results/). arg: the data folder's name (ca-sk-2024-10-28, ca-sk-2020-10-26,
ca-sk-2016-04-04). One row per poll; columns: constituency name, number, code, Poll (the poll code), Poll Name (the place), Notes, Registered
Voters, one count column per party code, Rejected, then one "<party> Candidate" column per party (the name; blank where the party had no candidate
in that constituency). The 2016 header has no spaces (ConstituencyName, PollName, RegisteredVoters, RejectedBallots, GPCandidate ...).
Kind races. Style = municipality = the constituency (no smaller area is published). Poll = constituency + Poll code + Poll Name (the code alone repeats
in 2016, where hospital, absentee and homebound rows have no code).
Options: one column per party code; the IND column and any code two candidates share are summed in "other candidates" (a constituency has one column
per party code, so none is shared); NaN where the party is not on the constituency's ballot: no row of the constituency has a name in its "<party> Candidate" cell and none gives it a vote
(the 2016 file has no Western Independence Party candidate names at all but votes for it in some constituencies; those cells count as on the ballot).
Type of poll: no column. The Poll code as published: a number (with letters for a split poll: 9A, 9A/9B, 14 A/B; or two polls reported together:
  39 / 40, 39 / 40A/B) -> "numbered"; otherwise the letters of the first code (A001/A002 -> A): A (2020, 2024 advance), AP (2016 advance poll), MP (2016 mobile / special care), ABS (absentee), VBM (vote by mail), HRT (hospital,
  remand, temporarily displaced), PCF (personal care facility), X-VOTE (2020 extraordinary voting), Home (homebound); a blank code (2016) -> "no code".
Dropped (rule 1): rows the publisher marks as combined into another poll (Notes, or the Poll Name in 2016, contains "COMBINED WITH") AND whose counts
  are all blank or all zero. The 2024 file has two rows that are blank in every count column with no note (Regina Northeast PCF, Regina Rochdale HRT):
  they are kept (nothing marks them) and read as 0.
Blank cells: a count blank where the party has a candidate, on a row that is kept, is read as 0 and counted in facts (2016 has several such cells;
  in 2020 and 2024 none on a row that has other counts). NaN means only "no candidate".
Totals: the CSV has no total row. The publisher's Statement of Votes (PDF in the folder, when fetched) gives the totals; facts say what was compared."""
import io
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"ca-sk-2024-10-28": ("2024-GE-POLL-BY-POLL-RESULTS-v1.0.csv", "Saskatchewan, provincial general election, 28 October 2024, by poll"),
         "ca-sk-2020-10-26": ("2020-GE-POLL-BY-POLL-RESULTS-v2.0.csv", "Saskatchewan, provincial general election, 26 October 2020, by poll"),
         "ca-sk-2016-04-04": ("2016 GE Poll by Poll Results.csv", "Saskatchewan, provincial general election, 4 April 2016, by poll")}
OTHER = "other candidates"
NO_PARTY = ("IND",)


def _text(path):
    b = Path(path).read_bytes()
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def _kind(code):
    code = code.strip()
    if code == "":
        return "no code"
    first = re.split(r"\s*/\s*", code)[0]     # polls reported together ("39 / 40", "39 / 40A/B", "A001/A002" in 2020) take the type of the first code
    if re.match(r"\d", first):
        return "numbered"
    return re.sub(r"\d+", "", first).strip() or "numbered"


def read(root, arg="ca-sk-2024-10-28"):
    arg = arg or "ca-sk-2024-10-28"
    fname, what = FILES[arg]
    t = pd.read_csv(io.StringIO(_text(Path(root) / arg / fname)), dtype=str, keep_default_na=False)
    norm = {c.replace(" ", ""): c for c in t.columns}
    g = lambda n: norm[n]                                                        # the header with or without spaces
    cn, cc, code, pname, notes = g("Constituency") if "Constituency" in norm else g("ConstituencyName"), None, g("Poll"), g("PollName"), g("Notes")
    reg, rej = g("RegisteredVoters"), g("Rejected") if "Rejected" in norm else g("RejectedBallots")
    cand_cols = [c for c in t.columns if c.replace(" ", "").endswith("Candidate")]
    parties = [c.replace(" ", "")[:-len("Candidate")] for c in cand_cols]
    count_cols = [norm[p] for p in parties]
    for c in count_cols + [reg, rej]:
        t[c] = t[c].str.replace(",", "", regex=False).str.strip()       # a count above 999 carries a thousands comma in 2020 (e.g. "1,489")
    n_all = len(t)
    marked = (t[notes].str.upper().str.contains("COMBINED WITH") | t[pname].str.upper().str.contains("COMBINED WITH")).to_numpy()
    cnt = t[count_cols + [rej]]
    blank_all = (cnt == "").all(axis=1).to_numpy()
    zero_all = (cnt.replace("", "0").astype(int) == 0).all(axis=1).to_numpy()
    drop = marked & (blank_all | zero_all)
    marked_kept = int((marked & ~drop).sum()); unmarked_blank = int((blank_all & ~marked).sum())
    k = t[~drop].reset_index(drop=True)
    ids = (k[cn] + "|" + k[code].str.strip() + "|" + k[pname].str.strip()).tolist()
    assert len(set(ids)) == len(ids), "poll ids repeat"
    # a party is on the ballot in a constituency if any row of the constituency names its candidate, or any row of it gives the party a vote
    # (the 2016 file leaves every Western Independence Party candidate cell empty yet has votes in that column)
    byname = np.array([(k[c] != "").groupby(k[cn]).transform("any").to_numpy() for c in cand_cols]).T
    hasvote = np.array([(k[c].replace("", "0").astype(int) > 0).groupby(k[cn]).transform("any").to_numpy() for c in count_cols]).T
    on = byname | hasvote
    on_by_votes_only = int(((~byname) & hasvote).any(axis=0).sum()), int(pd.DataFrame((~byname) & hasvote).groupby(k[cn].to_numpy()).any().to_numpy().sum())
    vals = k[count_cols].replace("", "0").astype(float).to_numpy()
    blank_cells = int(((k[count_cols] == "").to_numpy() & on).sum()) + int((k[rej] == "").sum())
    is_other = np.array([p in NO_PARTY for p in parties])
    opts = [p for p in parties if p not in NO_PARTY] + ([OTHER] if is_other.any() else [])
    V = np.full((len(k), len(opts)), np.nan)
    for j, p in enumerate(parties):
        o = opts.index(OTHER if p in NO_PARTY else p)
        V[on[:, j], o] = np.where(np.isnan(V[on[:, j], o]), 0, V[on[:, j], o]) + vals[on[:, j], j]
    grp = [_kind(c) for c in k[code]]
    style = k[cn].tolist()
    valid = int(np.nansum(V)); rejected = int(k[rej].replace("", "0").astype(int).sum())
    by_party = {p: int(vals[on[:, j], j].sum()) for j, p in enumerate(parties)}
    facts = {"rows_in_file": n_all, "dropped (marked 'COMBINED WITH' and all counts blank or zero)": int(drop.sum()),
             "marked_combined_but_kept_because_they_carry_votes": marked_kept,
             "rows_blank_in_every_count_column_without_a_mark_kept_and_read_as_0": unmarked_blank,
             "blank_count_cells_read_as_0_on_kept_rows": blank_cells,
             "constituency_party_cells_on_the_ballot_by_votes_alone (candidate cell empty, votes present)": on_by_votes_only[1], "polls": len(k), "constituencies": int(k[cn].nunique()), "valid_votes": valid, "rejected_ballots": rejected,
             "registered_voters_blank_on_kept_rows": int((k[reg] == "").sum()),
             "totals_by_party_code": by_party, "types_of_poll": dict(Counter(grp)),
             "polls_kept_with_no_valid_votes": int((np.nansum(V, axis=1) == 0).sum())}
    # "Registered Voters" cell of the kept rows (blank -> NaN; 0 -> NaN: advance / special rows carry no electors). The file has no ballots-cast or valid-total cell, so no voters figure.
    rgv = pd.to_numeric(k[reg].replace("", np.nan), errors="coerce").to_numpy(float).copy(); rgv[rgv <= 0] = np.nan
    # a polling place with several sub-poll rows (3A, 3B, 3C) states "Registered Voters" once, on its first row, the rest blank: that figure is the place's, not the first sub-poll's -> NaN on every row of such a place
    _pl = {}
    for _i, (_c, _p, _n) in enumerate(zip(k[cn], k[code], k[pname])):
        _m = re.match(r"\s*(\d+)", _p)
        if _m: _pl.setdefault((_c, _m.group(1), _n.strip()), []).append(_i)
    for _ix in _pl.values():
        if len(_ix) > 1 and np.isfinite(rgv[_ix[0]]) and not np.isfinite(rgv[_ix[1:]]).all(): rgv[_ix] = np.nan
    out = {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
           "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
    if np.isfinite(rgv).any(): out["turnout"] = {"registered": rgv}
    return out
