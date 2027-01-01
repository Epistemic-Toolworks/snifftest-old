"""City of Calgary general elections (mayor, councillor, school trustees; 2021 also senate nominees and three
questions), official results by voting station, from data.calgary.ca. arg: the data folder's name
(ca-ab-calgary-2025-10-20, ca-ab-calgary-2021-10-18 or ca-ab-calgary-2017-10-16).
Poll (rule 1) = a voting station: the pair (ward, station code) as published. "ward" 0 is the City's own label for
  city-wide stations (advance, hospital, mail-in, travelling) whose ballots serve voters from any ward. No total or
  subtotal rows exist in these files (long format, one row per station x contest x candidate). Dropped: none as
  totals. Stations that hold no mayor contest are not polls of this table (2025: 14 stations that carry only the
  Catholic school division's trustee rows, in the Airdrie, Cochrane and Chestermere pairings; 2017: the 451
  ward-numbered advance, hospital, mail-in and travelling stations whose mayor ballots the City recorded under
  ward 0). Counted in facts.
Contests taken (README "More on mixed and long ballots": only contests held at every poll): the mayor race, plus in
  2021 the senate-nominee contest (13 candidates, voters could mark up to three) and the three questions
  (Q1 the municipal fluoridation vote of the electors, Q2 provincial question 1 (equalization), Q3 provincial
  question 2 (daylight saving time)). LEFT OUT: councillor and school-trustee contests. Their candidates differ by
  ward or ward pair. The 2021 file lists every ward's contests at every station with zeros where a contest was not
  on the voter's ballot (a 0 is indistinguishable from "not held"); the 2025 and 2017 files list only the contests
  on a station's ballot, but the ward-0 city-wide stations serve several wards at once, so they have no single ballot style. Those contests are still in the data file.
Options (rule 2): the candidates as named (2021 and 2025 upper case "FIRST LAST", 2017 "LAST, First"), in the file's
  order of first appearance. Questions: YES then NO as listed in the file (2021 labels NON-YES/NON-NO, PRO-YES/PRO-NO).
  No blank or rejected column exists in these files.
Municipality (rule 3) = ward (as published; "0" city-wide stations). Ballot style = "all" (the mayor race, the senate
  and the questions are the same city-wide). Type of poll = the file's own votingstationtype / voting_station_type
  (2025 Advance, Election Day; 2021 Regular, Advance, Specials, Care Facility; 2017 Regular, Advance, Special,
  Hospital, Travelling, Mail-in, Outside Separate).
Kind: 2021 mixed (mayor, senate, three questions); 2025 and 2017 lists (the mayor race is the only city-wide contest).
ref: None for every contest (sweep.py sets it).
2025 note: the station file does not include special (mail-in) ballots (the City's results page says so); 2017 and
  2021 include them as ward-0 / "Specials" stations. The 2025 Alberta municipal election was hand-counted (no
  tabulators)."""
from pathlib import Path

import numpy as np
import pandas as pd

# arg -> (kind, what, main file, columns). columns: ward, code, station, type, office, cand, votes
FILES = {
    "ca-ab-calgary-2025-10-20": ("lists", "Calgary, general election, 20 Oct 2025, mayor, by voting station",
                                 "official_results_2025.csv", dict(ward="ward", code="votingstationcode", typ="votingstationtype",
                                                                   office="officetype", cand="candidatename", votes="votes"), "Mayor"),
    "ca-ab-calgary-2021-10-18": ("mixed", "Calgary, general election, 18 Oct 2021, mayor + senate + 3 questions, by voting station",
                                 "official_results_2021.csv", dict(ward="ward", code="votingstationcode", typ="votingstationtype",
                                                                   office="officetype", cand="candidatename", votes="votes"), "MAYOR"),
    "ca-ab-calgary-2017-10-16": ("lists", "Calgary, general election, 16 Oct 2017, mayor, by voting station",
                                 "official_results_by_station_2017.csv", dict(ward="ward", code="voting_station_id", typ="voting_station_type",
                                                                              office="office", cand="ballot_name", votes="votes"), "MAYOR"),
}
# the publisher's own totals (see each folder's VERIFY.txt for the source)
OFFICIAL = {
    "ca-ab-calgary-2025-10-20": {"mayor": {"JEROMY FARKAS": 91112, "SONYA SHARP": 90496}},
    "ca-ab-calgary-2021-10-18": {"mayor": {"JYOTI GONDEK": 176344, "JEROMY FARKAS": 116698, "JEFF DAVISON": 50654, "BRAD FIELD": 19329, "JAN DAMERY": 8935},
                                 "senate": {"ERIKA BAROOTES": 132564, "PAM DAVIDSON": 143580, "RICK BONNETT": 32471},
                                 "Q2": {"YES": 218856, "NO": 157244}, "Q3": {"YES": 187286, "NO": 198957}},
    "ca-ab-calgary-2017-10-16": {"mayor": {"NENSHI, Naheed Kurban": 199131, "SMITH, Bill": 169587, "CHABOT, Andre": 11946, "OLSON, Curtis": 1784,
                                           "LAPP, David": 1291, "GABRIEL, Emile": 1257, "HEATHER, Larry R": 848, "WACIAK, Stan the Man": 696,
                                           "CHISHOLM, Brent": 577}},
}


def _wide(d, pos, n, order_key="cand", valcol="v"):
    opts = list(pd.unique(d[order_key]))
    M = np.full((n, len(opts)), np.nan)
    assert not d.duplicated(["poll", order_key]).any(), "a candidate repeats at one poll"
    r = d.poll.map(pos).values; c = d[order_key].map({o: i for i, o in enumerate(opts)}).values
    M[r, c] = d[valcol].values
    return opts, M


def read(root, arg="ca-ab-calgary-2025-10-20"):
    arg = arg or "ca-ab-calgary-2025-10-20"
    kind, what, fname, c, mayor = FILES[arg]
    base = Path(root) / arg
    d = pd.read_csv(base / fname, dtype=str, keep_default_na=False)
    d["v"] = pd.to_numeric(d[c["votes"]]); assert d.v.notna().all()
    d["poll"] = d[c["ward"]] + "|" + d[c["code"]]
    allp = d.drop_duplicates("poll")
    m = d[d[c["office"]] == mayor].copy(); m["cand"] = m[c["cand"]]
    polls = m.drop_duplicates("poll"); ids = polls.poll.tolist(); pos = {p: i for i, p in enumerate(ids)}; n = len(ids)
    opts, M = _wide(m, pos, n)
    contests = {"mayor": {"opts": opts, "V": M, "ref": None}}
    facts = {"rows_in_file": int(len(d)), "stations_in_file": int(len(allp)), "polls_with_mayor": n,
             "stations_without_mayor_dropped": int(len(allp) - n), "rows_dropped_as_totals": 0, "mayor_valid_votes": int(M.sum())}
    if arg.endswith("2021-10-18"):
        s = pd.read_csv(base / "senate_2021.csv", dtype=str, keep_default_na=False); s["v"] = pd.to_numeric(s.votes)
        s["poll"] = s.ward + "|" + s.votingstationcode; s["cand"] = s.candidatename
        so, SM = _wide(s[s.poll.isin(pos)], pos, n); contests["senate"] = {"opts": so, "V": SM, "ref": None}
        q = pd.read_csv(base / "referendum_questions_2021.csv", dtype=str, keep_default_na=False); q["v"] = pd.to_numeric(q.votes)
        q["poll"] = q.ward + "|" + q.votingstationcode
        for k, (qt, lab) in enumerate(list(dict.fromkeys(zip(q.questiontype, q.jurisdiction))), 1):
            qq = q[(q.questiontype == qt) & (q.jurisdiction == lab) & q.poll.isin(pos)].copy(); qq["cand"] = qq.choice.str[-3:].str.strip("-")
            qo, QM = _wide(qq, pos, n); contests[f"Q{k}"] = {"opts": qo, "V": QM, "ref": None}
            facts[f"Q{k}_is"] = f"{qt} ({lab})"
        facts["senate_polls_missing"] = int(np.isnan(SM).all(axis=1).sum())
    chk = {}
    for name, truth in OFFICIAL[arg].items():
        o, V = contests[name]["opts"], contests[name]["V"]
        for cand, t in truth.items():
            chk[f"{name}:{cand}"] = (int(np.nansum(V[:, o.index(cand)])), t)
    facts["sums_vs_publisher"] = chk
    facts["sums_equal_publisher"] = all(a == b for a, b in chk.values())
    grp = polls[c["typ"]].tolist(); muni = polls[c["ward"]].tolist()
    return {"name": arg, "tested_on": what, "kind": kind, "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * n,
            "contests": contests, "facts": facts}
