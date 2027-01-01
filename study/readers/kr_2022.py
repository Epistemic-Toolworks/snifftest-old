"""South Korea, presidential elections of 9 March 2022 and 9 May 2017 (two layouts, one reader; arg picks the vote): the National Election Commission's count by counting unit, one
wide .xlsx sheet (every cell is text, numbers carry thousands commas). Columns: 시도 (province), 구시군 (gu/si/gun),
읍면동명 (eup/myeon/dong, or the name of a special category), 투표구명 (station), 선거인수 electors, 투표수 votes cast,
12 candidate columns "party<newline>name", 계 valid votes, 무효투표수 invalid, 기권수 abstentions.
arg: the data folder's name (default kr-nat-2022-03-09). Follows the conventions of kr.py (2025 presidential).

Rows dropped (totals and subtotals of other rows, 3,778 of them), recognised by the row's own labels:
  시도 == "전국"                  the national total (one row)
  구시군 starts with "합계"        a province total (17)
  읍면동명 == "합계"              a gu/si/gun total (250)
  투표구명 == "소계"              an eup/myeon/dong subtotal (3,510; the dong's name sits in 읍면동명 on this row)
Poll = every other row (18,975): the lowest unit the file gives. The dong name is written only on its 소계 row, so the
station rows under it (읍면동명 empty) take it by forward fill from the last 소계 row.
Options = the 12 candidates in the ballot order of the header (party and name joined by a space). Electors, votes cast,
valid total (계), invalid and abstentions are not options. One national ballot: style "all".
Type of poll (as kr.py): a blank station cell -> the category written in the 읍면동명 cell (거소·선상투표 absentee and
ship, 관외사전투표 early vote outside the voter's district, 재외투표 overseas, 잘못 투입·구분된 투표지 misplaced ballots,
and, one row only, 재외투표(공관) overseas at the missions, kept as its own type; the runner pools it under "other types");
station cell "관내사전투표" -> early voting inside the district (one per dong); any other station -> "투표구".
Municipality = the eup/myeon/dong for stations and early-voting units; for the special categories, which the file gives
once per gu/si/gun, the gu/si/gun. ids include the province, so same-named gu in different provinces stay apart.
2017 layout (kr-nat-2017-05-09, file 제19대 대통령선거 개표결과.xlsx): two header rows (names in the second), numeric cells,
the dong name repeated on every row (no forward fill), totals recognised by 시도명 == "전국" (national), 구시군명 == "합계"
(province), 읍면동명 == "합계" (gu/si/gun), 투표구명 == "합계" (dong); otherwise as above.
kind lists, ref None. facts carries the unit sums set against the file's own national row, province rows and gu rows."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

FILES = {"kr-nat-2022-03-09": ("kr_president_2022_count_by_unit.xlsx", "South Korea, president, 9 March 2022, by counting unit (station, early-voting unit or special category)"),
         "kr-nat-2017-05-09": ("kr_president_2017_count_by_unit.xlsx", "South Korea, president, 9 May 2017, by counting unit (station, early-voting unit or special category)")}
EARLY, STATION = "관내사전투표", "투표구"
ENGLISH = {STATION: "election-day station", EARLY: "early voting inside the district (one per eup/myeon/dong)", "거소·선상투표": "absentee and ship voting",
           "관외사전투표": "early voting outside the district", "재외투표": "overseas voting", "재외투표(공관)": "overseas voting at the missions (one row)",
           "잘못 투입·구분된 투표지": "misplaced or misclassified ballots"}


def types(col, least=150):
    """study.py types: a type with under `least` polls is written "other types"."""
    col = pd.Series(col).astype(str); vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


def read(root, arg="kr-nat-2022-03-09"):
    arg = arg or "kr-nat-2022-03-09"
    file, what = FILES[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / file, read_only=True)
    rows = list(wb.active.iter_rows(values_only=True)); wb.close()
    two = str(rows[0][0]) == "시도명"      # 2017 layout: two header rows, numeric cells, dong name on every row, totals labelled 합계
    if two:
        k = [str(x) for x in rows[1]].index("계")
        head = ["시도", "구시군"] + [str(x) for x in rows[0][2:6]] + [" ".join(str(h).split()) for h in rows[1][6:k + 1]] + [str(x) for x in rows[0][k + 1:k + 3]]
        body = rows[2:]
    else:
        head = [" ".join(str(h).split()) for h in rows[0]]
        body = rows[1:]
    t = pd.DataFrame(body, columns=head).fillna("").astype(str)
    c0 = ["시도", "구시군", "읍면동명", "투표구명"]
    assert head[:4] == c0 and head[4:6] == ["선거인수", "투표수"] and head[-3:] == ["계", "무효투표수", "기권수"], head
    cand = head[6:-3]
    num = head[4:]
    for c in num:
        t[c] = t[c].str.replace(",", "").astype(float).astype(int)
    kind = np.select([t["시도"] == "전국", t["구시군"].str.startswith("합계"), t["읍면동명"] == "합계", t["투표구명"].isin(["소계", "합계"]) if two else t["투표구명"] == "소계"],
                     ["national", "sido", "gu", "dong"], "unit")
    dong = t["읍면동명"] if two else t["읍면동명"].where(t["투표구명"] == "소계").ffill()    # 2022: the dong's name, carried down from its 소계 row
    u = t[kind == "unit"].copy(); dong = dong[kind == "unit"]
    special = (u["투표구명"] == "").values
    assert not (special & (u["읍면동명"] == "").values).any(), "a special row without its category"
    emd = np.where(special, u["읍면동명"], dong).astype(object)
    assert not (~special & pd.isna(pd.Series(emd))).any(), "a station row before any 소계 row"
    raw = np.where(special, u["읍면동명"], np.where(u["투표구명"] == EARLY, EARLY, STATION))
    grp = types(raw)
    gsg = (u["시도"] + "|" + u["구시군"]).values
    muni = np.where(special, gsg, gsg + "|" + emd)
    ids = np.where(special, gsg + "|" + u["읍면동명"].values, gsg + "|" + emd + "|" + u["투표구명"].values)
    V = u[cand].values.astype(float)
    assert (V >= 0).all(), "a negative candidate count"
    tot = u[num].sum()
    nat = t[kind == "national"].iloc[0][num]
    sido = t[kind == "sido"].set_index("시도")[num]
    sido_ok = bool((u.groupby("시도")[num].sum().loc[sido.index] == sido).all().all())
    gu = t[kind == "gu"].set_index(["시도", "구시군"])[num]
    gu_ok = bool((u.groupby(["시도", "구시군"])[num].sum().loc[gu.index] == gu).all().all())
    facts = {"rows_in_file": int(len(t)), "polls": int(len(u)),
             "rows_dropped": {"national total (시도 == 전국)": int((kind == "national").sum()), "province totals (구시군 starts with 합계)": int((kind == "sido").sum()),
                              "gu/si/gun totals (읍면동명 == 합계)": int((kind == "gu").sum()), "dong subtotals (투표구명 == 소계)": int((kind == "dong").sum())},
             "polls_by_type": {k: int(v) for k, v in pd.Series(raw).value_counts().items()}, "types_in_english": ENGLISH,
             "muni": f"eup/myeon/dong ({pd.Series(muni[~special]).nunique()}) for stations and early-voting units; gu/si/gun ({pd.Series(gsg).nunique()}) for the special categories",
             "sums": {c: int(tot[c]) for c in cand}, "not_options": {c: int(tot[c]) for c in ("선거인수", "투표수", "계", "무효투표수", "기권수")},
             "vs_file_national_row": {c: {"units": int(tot[c]), "file": int(nat[c]), "equal": bool(tot[c] == nat[c])} for c in num},
             "all_15_columns_equal_national_row": bool((tot == nat).all()),
             "unit_sums_equal_all_17_province_rows": sido_ok, "unit_sums_equal_all_gu_rows": gu_ok, "gu_rows_checked": int(len(gu)),
             "candidates_equal_valid_total": bool(int(V.sum()) == int(tot["계"])),
             "odd": "(2022 only) the one 재외투표(공관) row has 0 electors and 188 votes, so its abstentions are -188; the misplaced-ballot rows can also be negative in abstentions"}
    turnout = {"registered": u["선거인수"].values.astype(float), "voters": u["투표수"].values.astype(float)}   # the file's own 선거인수 and 투표수 cells
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": list(muni), "grp": list(grp), "style": ["all"] * len(u),
            "contests": {"lists": {"opts": cand, "V": V, "ref": None}}, "facts": facts}
