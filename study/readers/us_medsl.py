"""United States, MEDSL precinct returns for one state (the state's zip from MEDSL/2024-elections-official, one csv,
one row per precinct x office x candidate x way of voting): the statewide ballot measures only.
arg: the data folder's name, e.g. "us-ar-2024-11-05".
Statewide measure = an office whose district is STATEWIDE and whose two "candidates" are a pair of answers
(FOR/AGAINST, YES/NO, ...). Statewide offices and local measures are left out.
Poll = county + precinct (+ jurisdiction where it is not the county). The rows by way of voting (ABSENTEE, EARLY VOTE,
ELECTION DAY, PROVISIONAL) are added (README, long ballots). A poll whose rows all carry one way of voting would be a
separate place of counting and take that way as its type; otherwise the type is "all".
Municipality = jurisdiction_name (the county, or the town where MEDSL gives one). One state ballot: style "all".
Options = the two answers in the file's order. Questions in the file's order of first appearance.
MEDSL publishes no totals file: the sums in facts are the file's own."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ANSWERS = {"FOR", "AGAINST", "YES", "NO", "APPROVE", "REJECT", "APPROVED", "REJECTED", "MAINTAINED", "REPEALED"}
TOTAL_NAME = r"(?i)\s*((county|grand|precinct)\s+)?totals?\s*"


def read(root, arg):
    d = Path(root) / arg
    (zp,) = sorted(d.glob("*.zip"))
    with zipfile.ZipFile(zp) as z:
        (member,) = [m for m in z.namelist() if m.lower().endswith(".csv")]
        t = pd.read_csv(io.BytesIO(z.read(member)), dtype=str, keep_default_na=False)
    rows = len(t)
    t["votes"] = t.votes.astype("int64")
    tot = t.precinct.str.fullmatch(TOTAL_NAME)
    t = t[~tot]
    town = (t.jurisdiction_name != t.county_name).any()
    t["poll"] = t.county_name + "|" + (t.jurisdiction_name + "|" if town else "") + t.precinct
    ways = sorted(t["mode"].unique())
    assert not ("TOTAL" in ways and len(ways) > 1), "TOTAL rows beside rows by way of voting: they would be counted twice"

    sw = t[t.district.str.upper() == "STATEWIDE"]
    cands = sw.groupby("office", sort=False).candidate.agg(lambda s: list(pd.unique(s)))
    labels = [o for o, c in cands.items() if len(c) == 2 and all(x.upper() in ANSWERS for x in c)]
    local = t[~t.office.isin(labels) & t.candidate.str.upper().isin(ANSWERS)].office.nunique()

    first = t.drop_duplicates("poll").set_index("poll")
    ids = list(first.index); n = len(ids); pos = pd.Series(np.arange(n), index=ids)
    per = t.groupby("poll", sort=False)["mode"].agg(["nunique", "first"]).reindex(ids)
    grp = np.where((per["nunique"] == 1) & ~per["first"].isin(["TOTAL", ""]), per["first"], "all").tolist()

    names = [f"Q{k}" for k in range(1, len(labels) + 1)]
    contests, sums, by_way, at = {}, {}, {}, {}
    for k, o in enumerate(labels):
        dq = sw[sw.office == o]
        assert not dq.duplicated(["poll", "candidate", "mode"]).any(), f"{o}: a row repeats"
        w = dq.groupby(["poll", "candidate"], sort=False).votes.sum().unstack("candidate").reindex(ids)[cands[o]]
        contests[names[k]] = {"opts": list(cands[o]), "V": w.values.astype(float), "ref": (names[1] if k == 0 else names[0]) if len(labels) > 1 else None}
        sums[names[k]] = {a: int(w[a].sum()) for a in cands[o]}
        by_way[names[k]] = {m: {a: int(v) for a, v in g.groupby("candidate", sort=False).votes.sum().reindex(cands[o]).items()} for m, g in dq.groupby("mode")}
        at[names[k]] = int(w.notna().all(axis=1).sum())
    facts = {
        "file": f"{zp.name}/{member}", "rows_in_file": int(rows), "polls": n, "counties": int(first.county_name.nunique()),
        "total_rows_dropped": {"recognised_by": "a precinct named TOTAL(S), COUNTY TOTAL(S) or the like", "rows": int(tot.sum())},
        "ways_of_voting_added": ways,
        "polls_by_number_of_ways": {int(a): int(c) for a, c in per["nunique"].value_counts().sort_index().items()},
        "question_labels": labels, "rows_of_the_questions": int(sw.office.isin(labels).sum()), "polls_with_the_question": at,
        "left_out": {"statewide_offices": [o for o in cands.index if o not in labels], "other_contests_with_answers_for_candidates": int(local)},
        "sums": sums, "sums_by_way_of_voting": by_way,
        "official": "no totals file in the folder (MEDSL publishes none); compare sums with the folder's VERIFY.txt", "sums_equal_official": None,
    }
    return {"name": arg, "tested_on": f"United States, {t.state.iloc[0].title()}, statewide ballot measures, {t.date.iloc[0]}, by precinct (MEDSL)",
            "kind": "questions", "ids": ids, "muni": first.jurisdiction_name.tolist(), "grp": grp, "style": ["all"] * n,
            "contests": contests, "facts": facts}
