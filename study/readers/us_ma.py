"""Massachusetts, statewide ballot questions by precinct (electionstats.state.ma.us downloads: one csv per question,
q1_precincts.csv, q2_precincts.csv, ...; columns Locality, Ward, Pct, Yes, No, Blanks, Total Votes Cast).
arg: the data folder's name, e.g. "us-ma-2002-11-05".
Poll = Locality + Ward + Pct; the question files are joined on those three, the publisher's own keys.
Municipality = Locality (the city or town). One state ballot and no column for a type of poll: style and type "all".
Options = Yes, No; Blanks are not an option. The row with Locality "TOTALS" (the last row of each file) is the state
total: it is dropped and the precinct rows are added up against it.
The files carry no wording for the questions: the labels are "Question N", N from the file name."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

COLS = ["Yes", "No", "Blanks", "Total Votes Cast"]


def read(root, arg):
    d = Path(root) / arg
    files = sorted((int(m.group(1)), p) for p in d.glob("q*_precincts.csv") if (m := re.fullmatch(r"q(\d+)_precincts\.csv", p.name)))
    names = [f"Q{k}" for k in range(1, len(files) + 1)]
    tabs, ids, facts_q = [], [], {}
    for name, (num, p) in zip(names, files):
        t = pd.read_csv(p, dtype=str, keep_default_na=False)
        t[COLS] = t[COLS].apply(lambda s: s.str.replace(",", "")).astype("int64")
        tot = (t.Locality.str.strip().str.upper() == "TOTALS") & (t.Ward.str.strip() == "") & (t.Pct.str.strip() == "")
        u = t[~tot].copy()
        u["poll"] = u.Locality + "|" + u.Ward + "|" + u.Pct
        assert not u.poll.duplicated().any(), f"{p.name}: a precinct repeats"
        sums = {c: int(u[c].sum()) for c in COLS}
        official = {c: int(t.loc[tot, c].sum()) for c in COLS} if tot.sum() == 1 else None
        facts_q[name] = {"file": p.name, "rows_in_file": int(len(t)), "total_rows_dropped": int(tot.sum()), "precinct_rows": int(len(u)),
                         "sums": sums, "official": official if official else "no single TOTALS row", "sums_equal_official": (sums == official) if official else None,
                         "precincts_with_no_votes_cast": int((u["Total Votes Cast"] == 0).sum())}
        tabs.append(u.set_index("poll"))
        seen = set(ids)
        ids += [x for x in u.poll if x not in seen]
    n = len(ids)
    contests = {}; turnout = {}
    for k, u in enumerate(tabs):
        w = u.reindex(ids)
        contests[names[k]] = {"opts": ["Yes", "No"], "V": w[["Yes", "No"]].values.astype(float), "ref": (names[1] if k == 0 else names[0]) if len(tabs) > 1 else None}
        turnout[names[k]] = {"voters": w["Total Votes Cast"].to_numpy(float)}     # the file's own "Total Votes Cast" cell (Yes + No + Blanks); no registered-voters column
    muni = pd.concat([u.Locality for u in tabs]).groupby(level=0).first().reindex(ids)
    y, mth, dd = arg.split("-")[2:5]
    facts = {
        "polls": n, "localities": int(muni.nunique()),
        "total_rows": "recognised by Locality = TOTALS with empty Ward and Pct; one at the end of each file",
        "polls_missing_from_a_question_file": {names[k]: int(n - len(u)) for k, u in enumerate(tabs)},
        "question_labels": [f"Question {num}" for num, _ in files],
        "questions": facts_q,
        "sums_equal_official": all(q["sums_equal_official"] is True for q in facts_q.values()),
    }
    return {"name": arg, "tested_on": f"United States, Massachusetts, statewide ballot questions, {y}-{mth}-{dd}, by precinct", "kind": "questions",
            "ids": ids, "muni": muni.tolist(), "grp": ["all"] * n, "style": ["all"] * n, "contests": contests, "facts": facts, "turnout": turnout}
