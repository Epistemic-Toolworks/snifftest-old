"""Victoria (Australia), state general election of 26 November 2022, Legislative Assembly (87 districts), first preferences
by voting centre (Victorian Electoral Commission, "spreadsheet of all 2022 district results", .xlsx).
arg: au-vic-2022-11-26.  Kind: races (one seat per district, candidates differ by district).

Files in the folder: 2022-district-results.xlsx (one sheet; columns Electorate, Count phase, Count type, Polling place,
Candidate name, Ballot order, Party name, Vote type new, Votes; every row is Count phase "Recheck" and Count type "First
Preference", the VEC's final recheck of first preferences), 2022-state-election-results-page.html (the VEC's own results
page, for the totals), 2022-two-party-preferred-all-districts.xlsx (not read).
Poll: one (Electorate, Polling place, Vote type new); id "<district>|<place>|<vote type>". The file lists, per district, the
polling places (election day: "Ordinary"; early voting centres: "Early Votes") and, as single named rows per district,
"Absent", "Other Early Votes", "Postal Vote", "Provisional" and "Marked As Voted" (types Absent Votes, Early Votes, Postal
Votes, Provisional Votes, Marked As Voted). These district-level rows are the lowest unit published for those ballots, are
not subtotals of the place rows, and are kept as polls with their own type. Rows dropped: the "Total Votes" row of every poll
(a total; it equals candidates plus informal at every poll) and the "Informal Votes" row (not an option); both counted in facts.
Options: one column per Party name as published; candidates named "Independent", and any party name carried by two or more
candidates in one district, are summed in "other candidates" (last column). NaN where no candidate carried the party in the
district; 0 where it polled 0 at the poll. Municipality = style = district. Type of poll = "Vote type new" as published.
Narracan (the supplementary election after the candidate's death) is not in the file.
facts: sums against the VEC results page saved beside the file: total formal votes, total informal votes, votes counted, and
the first-preference total of each party the page lists (the page's "Other Candidates" is compared with Independent).
Result: formal, informal and counted totals equal the page exactly; every party equals the page except New Democrats: the page gives
them 4,874 and "Other Candidates" 196,795, the file labels the New Democrats candidates "Independent" (201,669 = 196,795 + 4,874),
so nothing is missing; the labels differ.
"""
import re
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd


def _page(path):
    t = re.sub(r"<[^>]*>", "\n", Path(path).read_text(encoding="utf-8", errors="replace"))
    ln = [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]
    ln = [x for x in ln if x]
    num = lambda s: float(re.sub(r"[^0-9]", "", s.split("(")[0]))
    i = ln.index("Lower House election statistics")
    out = {"formal": num(ln[ln.index("Total formal votes", i) + 1]), "informal": num(ln[ln.index("Total informal votes", i) + 1]),
           "counted": num(ln[ln.index("Total votes counted", i) + 1])}
    j = ln.index("Overall lower house results")
    k = ln.index("Total", j) + 4
    parties = {}
    while k < i:
        parties[ln[k].replace("&#39;", "'").replace("&amp;", "&").strip()] = num(ln[k + 1]); k += 4
    out["parties"] = parties
    return out


def read(root, arg="au-vic-2022-11-26"):
    d = Path(root) / arg
    wb = openpyxl.load_workbook(d / "2022-district-results.xlsx", read_only=True, data_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    df = pd.DataFrame(rows[1:], columns=["E", "ph", "ct", "pp", "cand", "bo", "party", "vt", "votes", "x", "y"]).dropna(subset=["E"])
    n_rows = len(df)
    K = ["E", "pp", "vt"]
    tot = df[df.cand == "Total Votes"]; inf = df[df.cand == "Informal Votes"]
    cand = df[~df.cand.isin(["Total Votes", "Informal Votes"])].copy()
    nun = cand.groupby(["E", "party"]).cand.transform("nunique")
    cand["lab"] = np.where((cand.party == "Independent") | (nun > 1), "other candidates", cand.party)
    cand["pid"] = cand.E + "|" + cand.pp + "|" + cand.vt
    polls = df.drop_duplicates(K)[K]
    polls = polls.assign(pid=polls.E + "|" + polls.pp + "|" + polls.vt)
    ids = polls.pid.tolist()
    labs = [x for x in dict.fromkeys(cand.lab) if x != "other candidates"] + (["other candidates"] if (cand.lab == "other candidates").any() else [])
    W = cand.pivot_table(index="pid", columns="lab", values="votes", aggfunc="sum").reindex(index=ids, columns=labs)
    pg = _page(d / "2022-state-election-results-page.html")
    byp = cand.groupby("party").votes.sum()
    cmp = {}
    for name, v in pg["parties"].items():
        if name == "Other Candidates":
            cmp[name] = float(byp.get("Independent", 0)) - v
        else:
            alias = {"Australian Greens": "The Greens", "Freedom Party of Victoria": "Freedom Party", "Liberal Democrats": "Libertarian"}.get(name, name)
            cmp[name] = float(byp.get(alias, 0)) - v
    st = (inf.assign(i=1).groupby(K).votes.sum() + cand.groupby(K).votes.sum()).sub(tot.set_index(K).votes).abs().sum()
    tv = tot.groupby(K).votes.sum().reindex(pd.MultiIndex.from_frame(polls[K])).to_numpy(float)     # the file's own "Total Votes" row per poll
    return {"turnout": {"voters": tv}, "name": arg, "tested_on": "Victoria, Legislative Assembly, 26 November 2022, by voting centre", "kind": "races", "ids": ids, "muni": polls.E.tolist(),
            "grp": polls.vt.tolist(), "style": polls.E.tolist(), "contests": {"first_preferences": {"opts": labs, "V": W.values.astype(float), "ref": None}},
            "facts": {"rows_in_file": int(n_rows), "total_rows_dropped": int(len(tot)), "informal_rows_dropped": int(len(inf)), "polls": len(ids), "districts": int(polls.E.nunique()),
                      "candidate_plus_informal_differs_from_total_row_at_polls": int(st != 0),
                      "formal_votes_polls_sum": float(cand.votes.sum()), "page_total_formal": pg["formal"],
                      "informal_votes_polls_sum": float(inf.votes.sum()), "page_total_informal": pg["informal"],
                      "votes_counted_polls_sum": float(tot.votes.sum()), "page_votes_counted": pg["counted"],
                      "page_parties_compared": len(cmp), "page_parties_where_sum_differs": int(sum(v != 0 for v in cmp.values())), "page_party_differences": {k: v for k, v in cmp.items() if v != 0},
                      "polls_by_type": polls.vt.value_counts().to_dict(),
                      "district_level_rows": "Absent, Other Early Votes, Postal Vote, Provisional and Marked As Voted are one row per district; kept as polls with their own type"}}
