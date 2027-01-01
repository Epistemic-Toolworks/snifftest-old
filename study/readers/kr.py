"""South Korea, presidential election of 3 June 2025: the National Election Commission's count file, one long CSV
(시도명, 구시군명, 읍면동명, 투표구명, 후보자, 득표수 = province, gu/si/gun, eup/myeon/dong, station, item, number).
arg: the data folder's name.

Poll = one (province, gu/si/gun, eup/myeon/dong, station), the lowest unit the file gives. No row is a total.
Options = the five candidates, in the file's order. Electors, votes cast, invalid votes and abstentions are not options.
One national ballot: style "all".
Type of poll = the file's own categories:
  blank station cell -> the category written in the eup/myeon/dong cell (거소·선상투표 absentee and ship,
      관외사전투표 early voting outside the voter's district, 재외투표 overseas, 잘못 투입·구분된 투표지 misplaced ballots);
  station cell "관내사전투표" -> early voting inside the district, one unit per eup/myeon/dong;
  any other station -> "투표구", an election-day station.
  Then rule 5: a type with under 150 polls would be written "other types" (none is).
Municipality = the eup/myeon/dong for stations and for its early-voting unit. The four blank-station categories are
counted once per gu/si/gun and have no eup/myeon/dong, so their municipality is the gu/si/gun."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"kr-nat-2025-06-03": ("kr_president_2025_count_by_district.csv", "South Korea, president, 3 June 2025, by counting unit (station, early-voting unit or special category)")}
NOT_OPTIONS = {"선거인수": "electors", "투표수": "votes cast", "무효 투표수": "invalid votes", "기권자수": "abstentions"}
EARLY, STATION = "관내사전투표", "투표구"
ENGLISH = {STATION: "election-day station", EARLY: "early voting inside the district (one per eup/myeon/dong)", "거소·선상투표": "absentee and ship voting",
           "관외사전투표": "early voting outside the district", "재외투표": "overseas voting", "잘못 투입·구분된 투표지": "misplaced or misclassified ballots"}
OFFICIAL = {"더불어민주당 이재명": 17287513, "국민의힘 김문수": 14395639}   # VERIFY.txt: final count as reported from the commission


def types(col, least=150):
    """study.py types: a type with under `least` polls is written "other types"."""
    col = pd.Series(col).astype(str); vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


def read(root, arg="kr-nat-2025-06-03"):
    arg = arg or "kr-nat-2025-06-03"   # _try.py passes None when no arg is given
    file, what = FILES[arg]
    t = pd.read_csv(Path(root) / arg / file, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    t.columns = ["sido", "gsg", "emd", "station", "item", "n"]
    t["n"] = t.n.astype(int)
    key = ["sido", "gsg", "emd", "station"]
    assert not t.duplicated(key + ["item"]).any(), "a (unit, item) pair repeats"
    w = t.pivot_table(index=key, columns="item", values="n", aggfunc="sum", sort=False)
    assert not w.isna().any().any(), "a unit lacks one of the items"
    u = w.index.to_frame(index=False)
    special = (u.station == "").values
    opts = [c for c in w.columns if c not in NOT_OPTIONS]
    raw = np.where(special, u.emd, np.where(u.station == EARLY, EARLY, STATION))
    grp = types(raw)
    gsg = u.sido + "|" + u.gsg
    muni = np.where(special, gsg, gsg + "|" + u.emd)
    ids = np.where(special, gsg + "|" + u.emd, gsg + "|" + u.emd + "|" + u.station)
    V = w[opts].values.astype(float)
    tot = {c: int(w[c].sum()) for c in w.columns}
    facts = {"rows_in_file": int(len(t)), "polls": int(len(w)), "items_per_poll": int(w.shape[1]),
             "rows_dropped": 0, "total_rows": "none: every (unit, item) pair occurs once and no unit is named as a total",
             "polls_by_type": {k: int(v) for k, v in pd.Series(raw).value_counts().items()}, "types_in_english": ENGLISH,
             "type_from": "blank station cell: the category in the eup/myeon/dong cell; station cell 관내사전투표: that; else 투표구",
             "muni": f"eup/myeon/dong ({u[~special].drop_duplicates(['sido', 'gsg', 'emd']).shape[0]}) for stations and early-voting units; "
                     f"gu/si/gun ({pd.Series(gsg).nunique()}) for the four special categories, which the file gives once per gu/si/gun",
             "sums": {c: tot[c] for c in opts}, "not_options": {f"{k} ({v})": tot[k] for k, v in NOT_OPTIONS.items()},
             "valid_votes": int(V.sum()), "candidates_plus_invalid_equals_votes_cast": bool(int(V.sum()) + tot["무효 투표수"] == tot["투표수"]),
             "official": {k: {"file": tot[k], "official": v, "equal": tot[k] == v} for k, v in OFFICIAL.items()},
             "odd": "the misplaced-ballot units carry votes but no electors, so their abstentions are negative; "
                    "VERIFY.txt's '9,108 special units at 2,277 districts' counts rows: there are 1,012 such units, 4 at each of 253 gu/si/gun"}
    turnout = {"registered": w["선거인수"].values.astype(float), "voters": w["투표수"].values.astype(float)}   # the file's own 선거인수 and 투표수 cells
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": list(muni), "grp": list(grp), "style": ["all"] * len(w),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
