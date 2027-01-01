"""Washington State, statewide measures by precinct (results.vote.wa.gov export). arg: the data folder's name, e.g.
"us-wa-2020-11-03". Reads <yyyymmdd>_AllStatePrecincts.csv (one row per race x county x precinct x answer, every race
in the state) and <yyyymmdd>_AllState.csv (the state's own lines: the official totals).
Statewide measure = a race listed in AllState.csv with exactly two lines, both of them answers (Approved/Rejected,
Yes/No, Repealed/Maintained): referendums, initiatives, advisory votes, constitutional amendments. Races with
candidates, and local measures (not in AllState.csv), are left out. Questions and answers in the file's order.
Poll = CountyCode + PrecinctCode (PrecinctName changes its spelling from race to race). Municipality = CountyCode.
Dropped (rule 1):
  - rows with PrecinctName "Total" and PrecinctCode -1: a county's total for one race and answer;
  - rows whose PrecinctName ends "(*)": a mark the export does not explain. Such a row shows 0 for both answers, and
    in 2019 (the only year here with the mark on measure rows) the whole gap between the precinct rows and the state
    lines lies in the counties and measures that have such rows: 706 of 706 county x measure x answer cells with
    the mark are short of the county's Total row, 464 of 464 without it are exact. Read as: the precinct's count
    for that race is withheld and is only inside the county's Total row. The question is NaN at that poll, not 0;
    a precinct with every measure marked is not in the table.
Type of poll: the file has no column for it. A row named "Countywide" (King County: one row for the whole county,
the lowest unit the file gives there) or "Military" keeps that name as its type; every other row is "precinct".
One state ballot: style "all"."""
from pathlib import Path

import numpy as np
import pandas as pd

ANSWERS = {"APPROVED", "REJECTED", "YES", "NO", "REPEALED", "MAINTAINED", "FOR", "AGAINST"}
OWN_TYPE = {"countywide", "military"}
KEY = ["CountyCode", "PrecinctCode"]


def read(root, arg):
    d = Path(root) / arg
    (pp,) = sorted(d.glob("*_AllStatePrecincts.csv")); (sp,) = sorted(d.glob("*_AllState.csv"))
    st = pd.read_csv(sp, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    t = pd.read_csv(pp, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    st["Votes"] = st.Votes.astype("int64"); t["Votes"] = t.Votes.astype("int64")
    total = t.PrecinctCode == "-1"
    assert (t.PrecinctName[total] == "Total").all() and not (t.PrecinctName[~total].str.strip().str.lower() == "total").any(), "a Total row not coded -1"

    lines = st.groupby("Race", sort=False).Candidate.agg(list)
    in_file = set(t.Race.unique())
    labels = [r for r, c in lines.items() if len(c) == 2 and all(x.upper() in ANSWERS for x in c) and r in in_file]
    m = t[t.Race.isin(labels)]
    tot = m[m.PrecinctCode == "-1"]
    p = m[m.PrecinctCode != "-1"]
    mark = p.PrecinctName.str.rstrip().str.endswith("(*)")
    kept = p[~mark].copy()
    kept["poll"] = kept.CountyCode + "|" + kept.PrecinctCode

    first = kept.drop_duplicates("poll").set_index("poll")
    ids = list(first.index); n = len(ids)
    nm = first.PrecinctName.str.strip()
    grp = np.where(nm.str.lower().isin(OWN_TYPE), nm, "precinct")

    names = [f"Q{k}" for k in range(1, len(labels) + 1)]
    contests, sums, official, at = {}, {}, {}, {}
    for k, r in enumerate(labels):
        opts = lines[r]
        w = kept[kept.Race == r].pivot(index="poll", columns="Candidate", values="Votes").reindex(ids)[opts]
        contests[names[k]] = {"opts": list(opts), "V": w.values.astype(float), "ref": (names[1] if k == 0 else names[0]) if len(labels) > 1 else None}
        sums[names[k]] = {a: int(w[a].sum()) for a in opts}
        official[names[k]] = {a: int(v) for a, v in st[st.Race == r].set_index("Candidate").Votes.reindex(opts).items()}
        at[names[k]] = int(w.notna().all(axis=1).sum())
    diff = {q: {a: sums[q][a] - official[q][a] for a in sums[q]} for q in sums}

    # where a difference lies: county x measure x answer, the county's Total row against its precinct rows
    cell = ["Race", "CountyCode", "Candidate"]
    c = pd.concat([tot.groupby(cell).Votes.sum().rename("total_row"), kept.groupby(cell).Votes.sum().rename("precincts"),
                   p[mark].groupby(cell).size().rename("marked")], axis=1).fillna(0)
    short = c.total_row != c.precincts
    all_polls = p.drop_duplicates(KEY)
    marked_q = p[mark].drop_duplicates(["Race"] + KEY).groupby(KEY).size()
    Q1 = contests[names[0]]["V"] if names else np.zeros((n, 2))
    facts = {
        "files": [pp.name, sp.name], "rows_in_file": int(len(t)), "races_in_file": len(in_file), "rows_of_the_measures": int(len(m)),
        "total_rows_dropped": {"recognised_by": "PrecinctName = Total and PrecinctCode = -1 (one per county, race and answer)",
                               "rows_in_file": int(total.sum()), "rows_of_the_measures": int(len(tot))},
        "marked_rows_dropped": {"recognised_by": "PrecinctName ends (*)", "rows": int(mark.sum()), "votes_in_them": int(p[mark].Votes.sum()),
                                "question_x_precinct_cells": int(len(p[mark].drop_duplicates(["Race"] + KEY))),
                                "precincts_with_some_but_not_every_measure_marked": int((marked_q < len(labels)).sum()),
                                "precincts_with_every_measure_marked_not_in_table": int(len(all_polls) - n)},
        "precincts_in_file": int(len(all_polls)), "polls": n, "counties": int(first.CountyCode.nunique()),
        "polls_by_type": {str(a): int(v) for a, v in pd.Series(grp).value_counts().items()},
        "Q1_valid_votes_by_type": {str(a): int(v) for a, v in pd.Series(np.nansum(Q1, axis=1)).groupby(grp).sum().items()},
        "polls_not_precincts": {i: g for i, g in zip(ids, grp) if g != "precinct"},
        "question_labels": labels, "polls_with_the_question": at,
        "left_out": {"other_races_listed_in_AllState": int(len(lines) - len(labels)), "races_only_in_the_precinct_file": int(len(in_file - set(lines.index)))},
        "sums": sums, "official": official, "official_source": f"{sp.name} (the state's line for each answer)",
        "sums_minus_official": diff, "sums_equal_official": sums == official,
        "why_not_equal": None if sums == official else ("every county x measure x answer cell that is short has (*) rows, and every cell with (*) rows is short: "
                                                        "the counts withheld from those precinct rows are only in the county Total rows"
                                                        if (short == (c.marked > 0)).all() else "not explained by the (*) rows alone"),
        "county_total_rows_add_up_to_official": bool((tot.groupby(["Race", "Candidate"]).Votes.sum() == st[st.Race.isin(labels)].groupby(["Race", "Candidate"]).Votes.sum()).all()),
        "where_the_difference_is": {"county_x_measure_x_answer_cells": int(len(c)), "cells_where_precinct_rows_differ_from_the_county_total_row": int(short.sum()),
                                    "of_those_with_marked_rows": int((short & (c.marked > 0)).sum()), "cells_with_marked_rows_that_add_up": int((~short & (c.marked > 0)).sum()),
                                    "votes_missing_from_precinct_rows": int((c.total_row - c.precincts).sum())},
    }
    ymd = pp.name[:8]
    return {"name": arg, "tested_on": f"United States, Washington, statewide measures, {ymd[:4]}-{ymd[4:6]}-{ymd[6:]}, by precinct", "kind": "questions",
            "ids": ids, "muni": first.CountyCode.tolist(), "grp": grp.tolist(), "style": ["all"] * n, "contests": contests, "facts": facts}
