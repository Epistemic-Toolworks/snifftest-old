"""South Korea, National Election Commission (NEC, 중앙선거관리위원회) count by counting unit, from the NEC open-data portal (data.nec.go.kr)
.xlsx files, three more votes of the same family as kr.py / kr_2022.py. Every cell is text with thousands commas. arg picks the vote (the
data folder's name):
  kr-nat-2012-12-19            president, 18th election, 19 Dec 2012 (file 제18대 대통령선거 개표결과.xlsx, one sheet); kind lists, 6 candidates
  kr-nat-2020-04-15            National Assembly 21st general election, 15 Apr 2020, PROPORTIONAL (party-list) vote, sheet 비례대표; kind lists, 35 lists
  kr-nat-2016-04-13            National Assembly 20th general election, 13 Apr 2016, proportional vote, sheet 비례대표; kind lists
  kr-nat-2020-04-15-district   2020, DISTRICT (constituency) vote, sheet 지역구, 253 districts; kind races
  kr-nat-2016-04-13-district   2016, district vote, sheet 지역구, 253 districts; kind races
The 2020 and 2016 files are one workbook with both sheets (hard-linked into the -district folder; the district folder name carries the sheet).
Layouts. President 2012: two header rows (names in the second, "party<newline>name"), columns 시도 구시군 읍면동 투표구 선거인수 투표수, six
candidates, 계 (valid), 무효투표수, 기권수; the dong name is written on every row. Proportional sheets: one header row of party names; a row 시도
"전체" is the national total; the dong name is written only on its 소계 row and station rows below it have an empty 읍면동 (forward fill, as in
kr_2022.py). District sheet: for every district a two-row header (party names, then candidate names) with empty unit cells, then that district's
rows; the district is the 선거구 column.
Rows dropped (totals of other rows, recognised by the row's own labels): national 전체 (시도 == "전체"; proportional sheets); gu/si/gun total
(읍면동 == "합계" in the president file and the district sheet; the district's total there; 읍면동 == "합계" in the proportional sheet is a gu/si/gun total);
province total (구시군 == "합계", president 2012 only); dong subtotal (투표구 == "소계"); the header rows. POLL = every other row: one polling
station (투표구), one early-voting-inside-the-district unit per dong (관내사전투표), and the special rows the publisher gives once per gu/si/gun
or district (거소·선상투표 absentee and ship, 관외사전투표 early vote outside the district, 국외부재자투표 / 재외투표 overseas, the overseas
mission row 국외부재자투표(공관) / 재외투표(공관), 잘못 투입·구분된 투표지 misplaced ballots, and 국내부재자투표 domestic absentee in 2012).
Options: lists/races as kr.py: the candidates (president) or parties (proportional) in the header order; electors, votes cast, valid total (계),
invalid and abstentions are not options. District sheet = races: one column per party label (party names from the first header row; 무소속
(independent) and any label two candidates share inside one district summed in "other candidates"), NaN where a district has no such candidate;
style = district (시도|선거구). Type of poll as kr_2022.py: station -> "투표구", 관내사전투표 -> early inside, special rows -> their category; a type with
under 150 polls is written "other types". Municipality = eup/myeon/dong for stations, the gu/si/gun (district for the district sheet) for
the special rows. Blank cells in a poll row where a count belongs are listed in facts (none expected).
facts: unit sums set against the file's own total rows (national / province / gu rows, or each district's total row) and dong 소계 rows."""
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

OTHER = "other candidates"
SPECIAL = {"거소·선상투표", "관외사전투표", "국외부재자투표", "국외부재자투표(공관)", "재외투표", "재외투표(공관)", "국내부재자투표", "잘못 투입·구분된 투표지"}
EARLY, STATION = "관내사전투표", "투표구"
V = {"kr-nat-2012-12-19": ("kr_president_2012_count_by_unit.xlsx", None, "pres", "South Korea, president, 19 Dec 2012, by counting unit (station or special category)"),
     "kr-nat-2020-04-15": ("kr_assembly_2020_count_by_unit.xlsx", "비례대표", "prop", "South Korea, National Assembly proportional vote, 15 Apr 2020, by counting unit"),
     "kr-nat-2016-04-13": ("kr_assembly_2016_count_by_unit.xlsx", "비례대표", "prop", "South Korea, National Assembly proportional vote, 13 Apr 2016, by counting unit"),
     "kr-nat-2020-04-15-district": ("kr_assembly_2020_count_by_unit.xlsx", "지역구", "dist", "South Korea, National Assembly district vote (253 districts), 15 Apr 2020, by counting unit"),
     "kr-nat-2016-04-13-district": ("kr_assembly_2016_count_by_unit.xlsx", "지역구", "dist", "South Korea, National Assembly district vote (253 districts), 13 Apr 2016, by counting unit")}


def types(col, least=150):
    col = pd.Series(col).astype(str); vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


def _cell(x):
    return "" if x is None else " ".join(str(x).split())


def _num(x):
    return int(x.replace(",", "")) if x != "" else None


def read(root, arg="kr-nat-2020-04-15"):
    arg = arg or "kr-nat-2020-04-15"
    file, sheet, mode, what = V[arg]
    wb = openpyxl.load_workbook(Path(root) / arg / file, read_only=True)
    ws = wb[sheet] if sheet else wb.active
    rows = [[_cell(x) for x in r] for r in ws.iter_rows(values_only=True)]
    wb.close()
    head0 = rows[0]
    k = max(i for i, h in enumerate(head0) if h.endswith("계") and i > 6)    # column of the valid total (계)
    assert head0[k + 1].startswith("무효") and head0[k + 2] == "기권수", head0[k:]
    ncol = k + 3
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    c0 = rows[0][:4]
    assert [c0[0], c0[2], c0[3]] == ["시도", "읍면동", "투표구"] and c0[1] in ("구시군", "선거구"), c0
    body = rows[1:]
    if mode == "pres":
        head = rows[1]
        cands = [" ".join(h.split()) for h in head[6:k]]
        body = rows[2:]
        cname = {i: c for i, c in zip(range(6, k), cands)}
    elif mode == "prop":
        cands = [h for h in rows[1][6:k]]
        body = rows[2:]
    recs = []
    blocks = []          # district sheet: per header pair (party labels, candidate names)
    cur = None
    for r in body:
        isheader = r[2] == "" and r[3] == "" and r[4] == "" and r[5] == ""
        if mode == "dist" and isheader:
            if cur is not None and cur["names"] is not None:
                cur = None
            if cur is None:
                cur = {"sido": r[0], "dist": r[1], "party": r[6:k], "names": None}; blocks.append(cur)
            else:
                cur["names"] = r[6:k]
            continue
        if mode != "dist" and r[4] == "" and r[0] not in ("전체", "전국"):
            # a data row always has electors; a row without electors in the prop/pres sheets is unexpected
            raise AssertionError(f"row without electors: {r[:6]}")
        recs.append((r, len(blocks) - 1))
    if mode == "dist":
        assert all(b["names"] is not None for b in blocks)
    # classify
    sido, gu, dong, stn = ([r[j] for r, _ in recs] for j in range(4))
    blk = np.array([b for _, b in recs])
    t = pd.DataFrame({"sido": sido, "gu": gu, "dong": dong, "stn": stn, "blk": blk})
    nums = np.array([[_num(x) if x != "" else -999999999999 for x in r[4:ncol]] for r, _ in recs], dtype=np.int64)
    blank_marker = -999999999999
    kind = np.select([t.sido.isin(["전체", "전국"]),
                      (t.gu == "합계") if mode == "pres" else np.zeros(len(t), bool),
                      t.dong == "합계",
                      t.stn == "소계"],
                     ["national", "sido", "gu", "dong"], "unit")
    unit = kind == "unit"
    # dong name for stations
    if mode == "pres":
        dongn = t.dong
    else:
        dongn = t.dong.where(t.stn == "소계").ffill()
    special = unit & (t.stn == "").values
    assert (t.dong[special].isin(SPECIAL)).all(), set(t.dong[special]) - SPECIAL
    u = t[unit].copy(); un = nums[unit]; sp = special[unit]; dn = dongn[unit]
    assert not (~sp & dn.isna().values).any(), "a station row before any 소계 row"
    raw = np.where(sp, u.dong, np.where(u.stn == EARLY, EARLY, STATION))
    grp = types(raw)
    gsg = (u.sido + "|" + u.gu).values
    muni = np.where(sp, gsg, gsg + "|" + dn.fillna("").values).astype(object)
    ids = np.where(sp, gsg + "|" + u.dong.values, gsg + "|" + dn.fillna("").values + "|" + u.stn.values)
    ids = np.array(ids, dtype=object)
    if mode == "dist":
        # a district can span several gu/si/gun whose dong names repeat (the file has no gu column inside a district): the dong's running number is added
        didx = np.cumsum((t.stn == "소계").values)[unit]
        ids = np.where(sp, ids, gsg + "|" + dn.fillna("").values + "#" + didx.astype(str) + "|" + u.stn.values).astype(object)
    names_ = ["electors", "cast"] + [f"c{i}" for i in range(k - 6)] + ["valid", "invalid", "abstain"]
    ncand = k - 6
    blanks_poll = int((un == blank_marker).sum())
    # ---------- contests
    facts = {"rows_in_file_sheet": int(len(rows)), "polls": int(unit.sum()),
             "rows_dropped": {"header rows": int(len(rows) - len(recs)), "national total (시도 == 전체 or 전국)": int((kind == "national").sum()),
                              "province totals (구시군 == 합계)": int((kind == "sido").sum()), "gu/si/gun or district totals (읍면동 == 합계)": int((kind == "gu").sum()),
                              "dong subtotals (투표구 == 소계)": int((kind == "dong").sum())},
             "polls_by_type": {kk: int(v) for kk, v in pd.Series(raw).value_counts().items()},
             "blank_count_cells_in_poll_rows": blanks_poll}
    # dong subtotal check (same for all modes): station + early rows below a 소계 row add to it
    dk = np.cumsum((t.stn == "소계").values)       # the dong a row belongs to: its subtotal row opens it (names repeat inside a gu or district)
    sub = pd.DataFrame(nums[kind == "dong"]); sub["k"] = np.array(dk)[kind == "dong"]
    stm = pd.DataFrame(nums[unit & ~special]); stm["k"] = np.array(dk)[unit & ~special]
    g = stm.groupby("k").sum()
    sb = sub.set_index("k")
    both = g.index.intersection(sb.index)
    bad = int((g.loc[both].values != sb.loc[both].values).any(axis=1).sum())
    facts["dong_subtotal_rows_vs_their_station_rows"] = {"rows": int(len(sb)), "matched": int(len(both)), "rows_not_equal": bad}
    if mode in ("pres", "prop"):
        tot = un.sum(0)
        nat = nums[kind == "national"]
        gsg_all = (t.sido + "|" + t.gu)
        gur = pd.DataFrame(nums[kind == "gu"]); gur["k"] = gsg_all[kind == "gu"].values
        gug = pd.DataFrame(un); gug["k"] = gsg
        ggs = gug.groupby("k").sum(); gur = gur.set_index("k")
        both = ggs.index.intersection(gur.index)
        gu_bad = int((ggs.loc[both].values != gur.loc[both].values).any(axis=1).sum())
        facts["gu_rows_vs_unit_sums"] = {"gu_rows": int(len(gur)), "matched_to_unit_groups": int(len(both)), "rows_not_equal": gu_bad,
                                         "gu_rows_with_no_unit_group": int(len(gur) - len(both))}
        if len(nat):
            facts["unit_sums_vs_national_row"] = {"columns_compared": int(un.shape[1]), "columns_equal": int((tot == nat[0]).sum()),
                                                  "differences": {names_[j] if j < len(names_) else str(j): [int(tot[j]), int(nat[0][j])] for j in range(un.shape[1]) if tot[j] != nat[0][j]}}
        if mode == "pres":
            sd = pd.DataFrame(nums[kind == "sido"]); sd["k"] = t.sido[kind == "sido"].values
            sg = pd.DataFrame(un); sg["k"] = u.sido.values
            sgs = sg.groupby("k").sum(); sd = sd.set_index("k")
            bo = sgs.index.intersection(sd.index)
            facts["province_rows_vs_unit_sums"] = {"rows": int(len(sd)), "matched": int(len(bo)), "rows_not_equal": int((sgs.loc[bo].values != sd.loc[bo].values).any(axis=1).sum())}
            nat_row = nums[kind == "national"]
            facts["national_row"] = "present" if len(nat_row) else "the national row is the 전국 row"
        V_ = un[:, 2:2 + ncand].astype(float)
        valid = un[:, 2 + ncand]
        assert (V_ >= 0).all() or (V_ == blank_marker).any() == False, "negative candidate count"
        facts["candidates_sum_equals_valid_total_every_poll"] = bool((V_.sum(1) == valid).all())
        facts["polls_where_candidates_differ_from_valid_total"] = int((V_.sum(1) != valid).sum())
        facts["sums"] = {c: int(s) for c, s in zip(cands, V_.sum(0))}
        facts["not_options"] = {n: int(un[:, i].sum()) for i, n in ((0, "electors"), (1, "votes cast"), (2 + ncand, "valid total 계"), (3 + ncand, "invalid"), (4 + ncand, "abstentions"))}
        facts["muni"] = f"eup/myeon/dong ({pd.Series(muni[~sp]).nunique()}) for stations; gu/si/gun for the {int(sp.sum())} special rows"
        if mode == "pres":
            opts = cands
        else:
            opts = list(cands)
        turnout = {"registered": np.where(un[:, 0] == blank_marker, np.nan, un[:, 0]).astype(float), "voters": np.where(un[:, 1] == blank_marker, np.nan, un[:, 1]).astype(float)}   # the file's own 선거인수 and 투표수 cells, one pair for the one contest
        # 관내사전투표 (early vote inside the district): the 선거인수 cell is the early voters themselves, not a list (21 Dec 2026: 한강로동 2016, 950 and 951 voted), so no figure
        turnout["registered"][raw == EARLY] = np.nan
        return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": list(muni), "grp": list(grp), "style": ["all"] * len(u),
                "contests": {"lists": {"opts": opts, "V": V_, "ref": None}}, "facts": facts}
    # ---------- district sheet: races
    bi = u.blk.values
    labs, shared_note = [], []
    colmap = []          # per block: list of (slot index, option label)
    for b in blocks:
        slots = [i for i, p in enumerate(b["party"]) if p != ""]
        pl = [b["party"][i] for i in slots]
        out = []
        for i, p in zip(slots, pl):
            lab = OTHER if (p == "무소속" or pl.count(p) > 1) else p
            out.append((i, lab))
        colmap.append(out)
    opts = list(dict.fromkeys(l for out in colmap for _, l in out if l != OTHER)) + [OTHER]
    oi = {o: i for i, o in enumerate(opts)}
    n, m = len(u), len(opts)
    Vm = np.full((n, m), np.nan)
    cand_cols = un[:, 2:2 + ncand]
    dist_has = np.zeros((len(blocks), m), bool)
    for bidx, out in enumerate(colmap):
        sel = np.where(bi == bidx)[0]
        for slot, lab in out:
            j = oi[lab]
            vals = cand_cols[sel, slot].astype(float)
            cur_ = Vm[sel, j]
            Vm[sel, j] = np.where(np.isnan(cur_), vals, cur_ + vals)
    # sums checks
    assert not (Vm[np.isfinite(Vm)] < 0).any(), "a negative candidate count (or a blank cell)"
    # district total rows: (kind == "gu" rows are the district totals in this sheet)
    tot_rows = np.where(kind == "gu")[0]
    bt = t.blk.values
    ok_rows, bad_rows = 0, []
    for i in tot_rows:
        sel = np.where((bi == bt[i]))[0]
        s = un[sel].sum(0)
        if (s == nums[i]).all():
            ok_rows += 1
        else:
            bad_rows.append((t.sido[i] + "|" + t.gu[i], [int(x) for x in np.where(s != nums[i])[0]]))
    # a district's candidates equal valid total
    valid = un[:, 2 + ncand]
    Tn = np.nansum(Vm, axis=1)
    facts.update({"districts": int(len(blocks)), "district_total_rows": int(len(tot_rows)), "district_total_rows_equal_unit_sums_all_columns": ok_rows,
                  "district_total_rows_not_equal": bad_rows[:10], "options": int(m),
                  "candidates": int(sum(len(o) for o in colmap)),
                  "other_candidates": f"{sum(1 for out in colmap for _, l in out if l == OTHER)} candidates labelled 무소속 (independent) or sharing a party label inside the district",
                  "candidates_sum_equals_valid_total_every_poll": bool((Tn == valid).all()),
                  "polls_where_candidates_differ_from_valid_total": int((Tn != valid).sum()),
                  "not_options": {nm_: int(un[:, i].sum()) for i, nm_ in ((0, "electors"), (1, "votes cast"), (2 + ncand, "valid total 계"), (3 + ncand, "invalid"), (4 + ncand, "abstentions"))},
                  "muni": f"eup/myeon/dong for stations; district for the {int(sp.sum())} special rows"})
    facts["odd"] = ("the file has %d district blocks; the %s Assembly had 253 district seats (2016: 경상남도 has 15 districts in the file, 16 seats; nothing was added)" % (len(blocks), "20th") if len(blocks) != 253 else "none")
    style = (u.sido + "|" + u.gu).values
    # a district name alone is not unique by dong; ids carry the district
    turnout = {"registered": np.where(un[:, 0] == blank_marker, np.nan, un[:, 0]).astype(float), "voters": np.where(un[:, 1] == blank_marker, np.nan, un[:, 1]).astype(float)}   # the file's own 선거인수 and 투표수 cells, one pair for the one contest
    # 관내사전투표 (early vote inside the district): the 선거인수 cell is the early voters themselves, not a list (21 Dec 2026: 한강로동 2016, 950 and 951 voted), so no figure
    turnout["registered"][raw == EARLY] = np.nan
    return {"turnout": turnout, "name": arg, "tested_on": what, "kind": "races", "ids": list(ids), "muni": list(muni), "grp": list(grp), "style": list(style),
            "contests": {"district": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
