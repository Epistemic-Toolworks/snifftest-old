"""Taiwan, Central Election Commission election-database files (data.cec.gov.tw, bulk archive votedata.zip), read in
memory from the zip (the zip is hard-linked into each vote's folder). Same file layout as tw_pres.py (five comma-separated,
UTF-8, fully quoted, headerless members elbase, elcand, elprof, elctks, elpaty), for four party-list votes and one
older presidential vote. arg picks the vote (the data folder's name):
  tw-nat-2012-01-14       president and vice-president, 14 Jan 2012 (zip folder voteData/20120114-總統及立委/總統/; every code in these files
                          carries a leading apostrophe, removed here; three tickets, president listed first of each pair)
  tw-nat-2012-01-14-list  legislative party-list vote (不分區政黨), 14 Jan 2012, 11 lists   (.../20120114-總統及立委/不分區政黨/)
  tw-nat-2016-01-16-list  party-list vote, 16 Jan 2016, 18 lists    (2016總統立委/不分區政黨/, member names end _T4)
  tw-nat-2020-01-11-list  party-list vote, 11 Jan 2020, 19 lists    (2020總統立委/不分區政黨/)
  tw-nat-2024-01-13-list  party-list vote, 13 Jan 2024, 18 lists    (2024總統立委/不分區政黨/)
The party-list ballot is a second ballot handed out beside the district ballot; in elctks 候選人號次 is the list number and the name
in elcand is the party's. Each list's option label is "<no.> <party name>".

Rows in elprof/elctks are written at every level of the hierarchy (the publisher's own totals): national (省市 00), province or
special municipality, county, township and village rows all have 投開票所 == 0. Those rows are dropped (counted in facts). A POLL = a
row with 投開票所 > 0: one polling station, the lowest unit published. Valid votes (有效票), invalid (無效票), votes cast (投票數) and
electors (選舉人數) are in elprof and are not options. Municipality = the village (村里), name from elbase (county + township +
village); letter-coded multi-village stations use the code's own elbase name. One national ballot: style "all". Type of poll: the files
have no type column (no advance, mail or absentee voting at these elections), so "all". ids = codes 省市|縣市|鄉鎮|村里|所.
kind lists, ref None. facts: station sums set against the publisher's own national row, province, county, township and village rows
(same file) and against the station-level valid votes in elprof."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

D = "voteData/"
V = {"tw-nat-2012-01-14": (D + "20120114-總統及立委/總統/", "", "pres", "Taiwan, president and vice-president, 14 Jan 2012, by polling station (投開票所)", "tw-nat-2012-01-14"),
     "tw-nat-2012-01-14-list": (D + "20120114-總統及立委/不分區政黨/", "", "list", "Taiwan, legislative party-list vote, 14 Jan 2012, by polling station (投開票所)", "tw-nat-2012-01-14"),
     "tw-nat-2016-01-16-list": (D + "2016總統立委/不分區政黨/", "_T4", "list", "Taiwan, legislative party-list vote, 16 Jan 2016, by polling station (投開票所)", "tw-nat-2016-01-16"),
     "tw-nat-2020-01-11-list": (D + "2020總統立委/不分區政黨/", "", "list", "Taiwan, legislative party-list vote, 11 Jan 2020, by polling station (投開票所)", "tw-nat-2020-01-11"),
     "tw-nat-2024-01-13-list": (D + "2024總統立委/不分區政黨/", "", "list", "Taiwan, legislative party-list vote, 13 Jan 2024, by polling station (投開票所)", "tw-nat-2024-01-13")}


def _members(z):
    out = {}
    for i in z.infolist():
        n = i.filename
        if not (i.flag_bits & 0x800):
            try:
                n = n.encode("cp437").decode("utf-8")
            except UnicodeError:
                pass
        out[n.replace("votedata/votedata/", "")] = i
    return out


def _csv(z, m, name, ncode):
    """rows as lists of text; the first ncode fields are codes: a leading apostrophe (2012 files) is removed."""
    rows = list(csv.reader(io.StringIO(z.read(m[name]).decode("utf-8-sig"))))
    return [[x.lstrip("'") for x in r[:ncode]] + r[ncode:] for r in rows]


def read(root, arg="tw-nat-2024-01-13-list"):
    arg = arg or "tw-nat-2024-01-13-list"
    pre, suf, mode, what, folder = V[arg]
    z = zipfile.ZipFile(Path(root) / arg / "votedata.zip")
    m = _members(z)
    base, cand, prof, ctks = (_csv(z, m, f"{pre}el{k}{suf}.csv", nc) for k, nc in (("base", 5), ("cand", 5), ("prof", 6), ("ctks", 6)))
    if mode == "pres":
        paty = {r[0].lstrip("'"): r[1] for r in _csv(z, m, pre + "elpaty.csv", 0)}
        tk = {}
        for r in cand:
            d = tk.setdefault(int(r[5]), {})
            if "pres" not in d:
                d["pres"] = r[6]
                d["party"] = paty.get(r[7].lstrip("'"), r[7].lstrip("'"))
            else:
                d["vp"] = r[6]
        nums = sorted(tk)
        opts = [f"{n} {tk[n]['pres']}/{tk[n]['vp']} ({tk[n]['party']})" for n in nums]
    else:
        pt = {}
        for r in cand:
            pt.setdefault(int(r[5]), r[6])
        nums = sorted(pt)
        opts = [f"{n} {pt[n]}" for n in nums]
    nm = {}
    for r in base:
        nm[tuple(r[:2] + r[3:5])] = r[5]            # province, county, township, village
    def name(p, c, t, v):
        return nm.get((p, c, t, v)) or ("?" + v)
    P = pd.DataFrame(prof, columns=["p", "c", "d", "t", "v", "s", "valid", "invalid", "cast", "electors"] + [f"x{i}" for i in range(len(prof[0]) - 10)])
    C = pd.DataFrame(ctks, columns=["p", "c", "d", "t", "v", "s", "ticket", "n", "pct", "mark"]).drop(columns=["pct", "mark"])
    for df, cols in ((P, ["s", "valid", "invalid", "cast", "electors"]), (C, ["s", "ticket", "n"])):
        for k in cols:
            df[k] = df[k].astype(int)
    P = P[["p", "c", "d", "t", "v", "s", "valid", "invalid", "cast", "electors"]]
    key = ["p", "c", "t", "v", "s"]
    st = C[C.s > 0]
    assert not st.duplicated(key + ["ticket"]).any(), "a (station, option) pair repeats"
    assert set(st.ticket) == set(nums), (set(st.ticket), nums)
    W = st.pivot(index=key, columns="ticket", values="n")[nums]
    assert not W.isna().any().any(), "a station lacks an option"
    Ps = P[P.s > 0].set_index(key)
    assert not Ps.index.duplicated().any()
    Ps = Ps.loc[W.index]
    u = W.index.to_frame(index=False)
    ids = (u.p + "|" + u.c + "|" + u.t + "|" + u.v + "|" + u.s.astype(str).str.zfill(4)).values
    cn = {}
    for r in base:
        if r[3] == "000" and r[4] == "0000":
            cn[(r[0], r[1])] = r[5]
    lab = [cn.get((p, c), cn.get((p, "000"), p)) + name(p, c, t, "0000") + name(p, c, t, v) for p, c, t, v in zip(u.p, u.c, u.t, u.v)]
    chk = pd.DataFrame({"l": lab, "k": u.p + u.c + u.t + u.v}).drop_duplicates()
    assert not chk.l.duplicated().any(), "two village codes share one label"
    Vm = W.values.astype(float)
    tot = Vm.sum(0).astype(int)
    A = C[C.s == 0]
    def lvl(df):
        nat = df.p == "00"
        prov = (df.p != "00") & (df.c == "000") & (df.t == "000") & (df.v.str.strip("0") == "")
        county = (df.c != "000") & (df.t == "000") & (df.v.str.strip("0") == "")
        town = (df.t != "000") & (df.v.str.strip("0") == "")
        vill = df.v.str.strip("0") != ""
        return np.select([nat, vill, town, county, prov], ["national", "village", "township", "county", "province/special municipality"], "other")
    A = A.assign(level=lvl(A))
    sums = pd.DataFrame({"p": u.p, "c": u.c, "t": u.t, "v": u.v})
    for j, n in enumerate(nums):
        sums[n] = Vm[:, j]
    res = {}
    for L, keys in (("national", []), ("province/special municipality", ["p"]), ("county", ["p", "c"]), ("township", ["p", "c", "t"]), ("village", ["p", "c", "t", "v"])):
        rows = A[A.level == L]
        if L == "national":
            s = pd.Series({n: Vm[:, j].sum() for j, n in enumerate(nums)})
            g = rows.set_index("ticket").n
            eq = bool(len(g) == len(nums) and (s.sort_index() == g.sort_index()).all())
            res[L] = {"rows": int(len(rows) // len(nums)), "equal": eq, "mismatching_rows": int(not eq)}
            continue
        gs = sums.groupby(keys)[nums].sum()
        got = rows.pivot(index=keys, columns="ticket", values="n")[nums]
        both = got.index.intersection(gs.index)
        bad = int((gs.loc[both].values != got.loc[both].values).any(axis=1).sum()) if len(both) else 0
        res[L] = {"rows": int(len(got)), "found_in_station_sums": int(len(both)), "mismatching_rows": bad}
    vs_prof = {"valid_votes_station_sum_equals_options": bool(int(Ps.valid.sum()) == int(Vm.sum())),
               "stations_where_options_differ_from_elprof_valid": int((Ps.valid.values != Vm.sum(1)).sum()),
               "valid": int(Ps.valid.sum()), "invalid": int(Ps.invalid.sum()), "votes_cast": int(Ps.cast.sum()), "electors": int(Ps.electors.sum()),
               "cast_equals_valid_plus_invalid_every_station": bool(((Ps.valid + Ps.invalid) == Ps.cast).all())}
    npf = P[(P.p == "00")]
    if len(npf):
        vs_prof["publisher_national_row_in_elprof"] = {k: int(npf.iloc[0][k]) for k in ("valid", "invalid", "cast", "electors")}
    facts = {"rows_in_elctks": int(len(C)), "rows_in_elprof": int(len(P)), "polls": int(len(W)),
             "rows_dropped": {"elctks rows at coarser levels (投開票所 == 0)": int(len(A)), "elprof rows at coarser levels": int((P.s == 0).sum()),
                              "by level (rows per option)": {k: int(v) for k, v in (A.level.value_counts() // len(nums)).items()}},
             "sums": {o: int(t) for o, t in zip(opts, tot)}, "vs_publisher_rows_same_file": res, "vs_elprof": vs_prof,
             "villages_with_letter_code_spanning_several_villages": int(pd.Series(u.v).str[0].str.isalpha().sum()),
             "muni": f"village label from elbase ({len(set(lab))} distinct) for {len(W)} stations",
             "type": "no type column in the files: all stations are election-day polling stations"}
    return {"turnout": {"registered": Ps.electors.to_numpy(float), "voters": Ps.cast.to_numpy(float)}, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": lab, "grp": ["all"] * len(W), "style": ["all"] * len(W),
            "contests": {"lists": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
