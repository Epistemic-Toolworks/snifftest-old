"""South Korea, 22nd National Assembly election of 10 April 2024, the proportional (party-list) vote: the National
Election Commission's count by counting unit, one long CSV in CP949 (EUC-KR), columns 시도명, 구시군명, 읍면동명, 투표구명,
정당 (item), 득표수 (number); one row per (unit, item). arg: the data folder's name (default kr-nat-2024-04-10).
Follows the conventions of kr.py (2025 presidential).

Poll = one (province, gu/si/gun, eup/myeon/dong, station), the lowest unit the file gives (18,822). The file has no total
or subtotal rows (no cell equals 소계 or 합계; every (unit, item) pair occurs once), so 0 rows are dropped. 42 items per
unit: 선거인수 electors, 투표수 votes cast, 38 parties, 무효 투표수 invalid, 기권자수 abstentions.
Options = the 38 parties in the file's order (the ballot order). Electors, votes cast, invalid and abstentions are not options.
One national party-list ballot: style "all". (The same day's constituency vote is a separate file and not read here.)
Type of poll (as kr.py): blank station cell -> the category written in the eup/myeon/dong cell (거소·선상투표 absentee and
ship, 관외사전투표 early vote outside the voter's district, 재외투표 overseas, 잘못 투입·구분된 투표지 misplaced ballots);
station cell "관내사전투표" -> early voting inside the district, one unit per dong; any other station -> "투표구".
Municipality = the eup/myeon/dong for stations and early-voting units; for the four special categories, which the file
gives once per gu/si/gun, the gu/si/gun.
kind lists, ref None. The file has no total rows, so facts compares the sums with the national numbers written in VERIFY.txt
(internal checks only, from the file itself: its own sums of electors, votes, valid, invalid, abstentions and four parties)."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"kr-nat-2024-04-10": ("kr_assembly_2024_proportional_count_by_district.csv", "South Korea, National Assembly proportional vote, 10 April 2024, by counting unit (station, early-voting unit or special category)")}
NOT_OPTIONS = {"선거인수": "electors", "투표수": "votes cast", "무효 투표수": "invalid votes", "기권자수": "abstentions"}
EARLY, STATION = "관내사전투표", "투표구"
ENGLISH = {STATION: "election-day station", EARLY: "early voting inside the district (one per eup/myeon/dong)", "거소·선상투표": "absentee and ship voting",
           "관외사전투표": "early voting outside the district", "재외투표": "overseas voting", "잘못 투입·구분된 투표지": "misplaced or misclassified ballots"}
# VERIFY.txt, national sums of the file as stated there (no separate publisher file with totals was fetched)
VERIFY = {"선거인수": 44280011, "투표수": 29654450, "무효 투표수": 1309931, "기권자수": 14625561,
          "조국혁신당": 6874278, "국민의미래": 10395264, "더불어민주연합": 7567459, "개혁신당": 1025775}
VERIFY_VALID = 28344519


def types(col, least=150):
    """study.py types: a type with under `least` polls is written "other types"."""
    col = pd.Series(col).astype(str); vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


def read(root, arg="kr-nat-2024-04-10"):
    arg = arg or "kr-nat-2024-04-10"
    file, what = FILES[arg]
    t = pd.read_csv(Path(root) / arg / file, dtype=str, encoding="cp949", keep_default_na=False)
    t.columns = ["sido", "gsg", "emd", "station", "item", "n"]
    t["n"] = t.n.astype(int)
    key = ["sido", "gsg", "emd", "station"]
    assert not t.duplicated(key + ["item"]).any(), "a (unit, item) pair repeats"
    assert not (t[["emd", "station"]].isin(["소계", "합계"])).any().any(), "a total row is present"
    items = list(t.item.drop_duplicates())
    w = t.pivot_table(index=key, columns="item", values="n", aggfunc="sum", sort=False)[items]
    assert not w.isna().any().any(), "a unit lacks one of the items"
    nrows = int(len(t)); del t
    u = w.index.to_frame(index=False)
    special = (u.station == "").values
    opts = [c for c in items if c not in NOT_OPTIONS]
    raw = np.where(special, u.emd, np.where(u.station == EARLY, EARLY, STATION))
    grp = types(raw)
    gsg = u.sido + "|" + u.gsg
    muni = np.where(special, gsg, gsg + "|" + u.emd)
    ids = np.where(special, gsg + "|" + u.emd, gsg + "|" + u.emd + "|" + u.station)
    V = w[opts].values.astype(float)
    assert (V >= 0).all(), "a negative party count"
    tot = {c: int(w[c].sum()) for c in w.columns}
    vs = {k: {"file": tot[k], "VERIFY.txt": v, "equal": tot[k] == v} for k, v in VERIFY.items()}
    facts = {"rows_in_file": nrows, "polls": int(len(w)), "items_per_poll": int(w.shape[1]), "rows_dropped": 0,
             "total_rows": "none: no cell equals 소계 or 합계 and every (unit, item) pair occurs once",
             "polls_by_type": {k: int(v) for k, v in pd.Series(raw).value_counts().items()}, "types_in_english": ENGLISH,
             "muni": f"eup/myeon/dong ({u[~special].drop_duplicates(['sido', 'gsg', 'emd']).shape[0]}) for stations and early-voting units; gu/si/gun ({pd.Series(gsg).nunique()}) for the four special categories",
             "sums": {c: tot[c] for c in opts}, "not_options": {f"{k} ({v})": tot[k] for k, v in NOT_OPTIONS.items()},
             "valid_votes": int(V.sum()), "valid_equals_VERIFY": int(V.sum()) == VERIFY_VALID,
             "parties_plus_invalid_equals_votes_cast": bool(int(V.sum()) + tot["무효 투표수"] == tot["투표수"]),
             "vs_VERIFY_txt": vs, "all_VERIFY_numbers_equal": all(d["equal"] for d in vs.values()),
             "note": "no publisher total file was fetched; these numbers are the file's own sums as written in VERIFY.txt, so equality shows consistency, not agreement with an official total",
             "odd": "units with electors below votes cast (overseas/misplaced-style lines) have negative abstentions: "
                    f"{int((w['선거인수'] < w['투표수']).sum())} units"}
    turnout = {"registered": w["선거인수"].values.astype(float), "voters": w["투표수"].values.astype(float)}   # the file's own 선거인수 and 투표수 cells
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": list(muni), "grp": list(grp), "style": ["all"] * len(w),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
