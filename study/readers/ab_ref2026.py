"""Alberta referendum of 19 October 2026 (ten questions, each its own Elections Alberta event), official poll-level results as
copied from the Alberta referendum project: <root>/ca-ab-2026-referendum/units.parquet (one row per question and unit; see SOURCE.txt).
arg: the data folder's name (ca-ab-2026-referendum, default).
Columns used: q, ed, ed_name, seq, unit_type, va_id, unit_name, electors, opt1, opt2, valid (opt1 + opt2), spoiled, declined, rejected.
A POLL is what the referendum project calls a poll: an election-day voting area (id "ED<ed>-<va_id>"), an advance place, a mobile site
or the division's special-ballot total ("ED<ed>-<Adv|Mob|Spe>-<seq>"). Election-day voting areas that counted no ballots on any question
and share a voting place (same division and name) with one that did are the project's "shared ballot box" areas: they are folded into
the host (lowest va_id of the place with ballots), as the project does (pipeline/05_build_db.py); their counts are all zero, so no vote moves.
kind questions: Q1..Q10, options Yes then No (Q10: Option 1 then Option 2, the file's own labels). Spoiled, declined, rejected ballots and electors
are not options. Municipality = division (riding), 88 of them. Type of poll = unit_type (Election Day, Advance, Mobile, Special Ballot).
One provincial ballot: style "all". place = the voting place name (unit_name).
facts: sums per question and per option, rows, polls by type, rows dropped. (The comparison with the project's own province totals is made outside
this reader, by a scratch script that reads the project's subtotals.parquet 'Total Valid Vote' rows.)"""
from pathlib import Path

import numpy as np
import pandas as pd

TYPE = {"Advance": "Adv", "Mobile": "Mob", "Special Ballot": "Spe"}


def read(root, arg="ca-ab-2026-referendum"):
    arg = arg or "ca-ab-2026-referendum"
    base = Path(root) / arg
    u = pd.read_parquet(base / "units.parquet")
    qs = pd.read_parquet(base / "questions.parquet").set_index("q")
    for c in ("opt1", "opt2", "valid", "spoiled", "declined", "rejected"):
        u[c] = u[c].astype(int)
    assert (u.valid == u.opt1 + u.opt2).all(), "valid is not opt1 + opt2 somewhere"
    ed_day = u.unit_type == "Election Day"
    u["pid"] = np.where(ed_day, "ED" + u.ed + "-" + u.va_id.fillna(""), "ED" + u.ed + "-" + u.unit_type.map(TYPE).fillna("?") + "-" + u.seq.astype(str))
    # shared-ballot-box areas: election-day areas with no ballot of any kind on any question, electors > 0, and a host with ballots at the same place
    e = u[ed_day].copy(); e["b"] = e.valid + e.rejected + e.spoiled + e.declined
    g = e.groupby(["ed", "va_id", "unit_name"], as_index=False).agg(b=("b", "sum"), electors=("electors", "first"))
    host = g[g.b > 0].groupby(["ed", "unit_name"]).va_id.min().rename("host").reset_index()
    g = g.merge(host, on=["ed", "unit_name"], how="left")
    g["merged"] = (g.b == 0) & (g.electors > 0) & g.host.notna()
    merged = set(zip(g[g.merged].ed, g[g.merged].va_id))
    drop = ed_day & pd.Series([(a, b) in merged for a, b in zip(u.ed, u.va_id)], index=u.index)
    assert (u[drop][["opt1", "opt2"]].values == 0).all()
    d = u[~drop]
    first = d[d.q == 1].reset_index(drop=True)
    assert first.pid.is_unique, "poll ids repeat"
    ids = first.pid.tolist(); pos = {x: i for i, x in enumerate(ids)}
    contests = {}
    for q in sorted(d.q.unique()):
        dq = d[d.q == q]
        assert len(dq) == len(ids) and set(dq.pid) == set(ids)
        M = np.zeros((len(ids), 2)); r = dq.pid.map(pos).values
        M[r, 0] = dq.opt1.values; M[r, 1] = dq.opt2.values
        contests[f"Q{q}"] = {"opts": [qs.loc[q, "opt1_label"], qs.loc[q, "opt2_label"]], "V": M, "ref": None}
    facts = {"rows_in_units": int(len(u)), "questions": int(u.q.nunique()), "polls": len(ids),
             "rows_dropped": {"shared-ballot-box election-day areas folded into their host (all counts zero), per question": int(drop.sum() // u.q.nunique())},
             "polls_by_type": first.unit_type.value_counts().to_dict(),
             "sums": {c: {d_["opts"][0]: int(d_["V"][:, 0].sum()), d_["opts"][1]: int(d_["V"][:, 1].sum())} for c, d_ in contests.items()},
             "not_options": {"spoiled": int(u.spoiled.sum()), "declined": int(u.declined.sum()), "rejected": int(u.rejected.sum())},
             "muni": "division (ed_name)", "type": "unit_type"}
    return {"name": "ab_ref2026", "tested_on": "Alberta referendum, 19 Oct 2026, ten questions, by poll (election-day voting area, advance place, mobile site, special-ballot total)",
            "kind": "questions", "ids": ids, "muni": first.ed_name.tolist(), "grp": first.unit_type.tolist(), "style": ["all"] * len(ids),
            "contests": contests, "facts": facts, "place": first.unit_name.tolist()}
