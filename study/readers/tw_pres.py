"""Taiwan, presidential and vice-presidential elections of 16 Jan 2016, 11 Jan 2020 and 13 Jan 2024: the Central
Election Commission's election-database files (data.cec.gov.tw, the "選舉資料庫" bulk archive votedata.zip), read in
memory from the zip. Members used, in the zip folder 2016總統立委/總統/ (names end _P1), 2020總統立委/總統/ or
2024總統立委/總統/: elbase (area names), elcand (tickets), elpaty (party names), elprof (turnout summary), elctks (votes by
ticket). All are comma-separated, UTF-8, every field in double quotes, no header. arg: the data folder's name
(tw-nat-2024-01-13, tw-nat-2020-01-11, tw-nat-2016-01-16; default 2024).

Rows in elprof/elctks are written at every level of the hierarchy (the publisher's own totals). The codes are
省市 / 縣市 / 選區 / 鄉鎮市區 / 村里 / 投開票所 (province-or-special-municipality, county, district, township, village,
polling station); a coarser level has the finer codes zero ("000", "0000", station 0). Rows dropped, and recognised by
投開票所 == 0: the national row, the province/special-municipality and county rows, township rows and village rows
(counted in facts). A POLL = a row with 投開票所 > 0: one polling station (投開票所), the lowest unit published.
Options = the tickets (President/Vice-President pairs) in the order of the ticket numbers (號次); label
"<no.> <president>/<vice-president> (<party>)". Three tickets in each of the three elections. Valid votes (有效票),
invalid votes (無效票), votes cast (投票數) and electors (選舉人數) are in elprof and are not options.
Municipality = the village (村里) the station is in: county + township + village name from elbase. A few stations
span several villages; the CEC gives them its own village code beginning with a letter (A001...), whose elbase name lists
the villages, and that is used as the municipality. One national ballot: style "all". Type of poll: the files have no
type column (no advance, mail or absentee voting in these elections), so "all". ids = codes 省市|縣市|鄉鎮|村里|所
(the station number repeats between townships, so all codes are in the id).
kind lists, ref None. facts: the station sums set against the publisher's own national row, province, county,
township and village rows (all from the same file), and against the station-level valid votes in elprof."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

V = {"tw-nat-2024-01-13": ("2024總統立委/總統/", "", "Taiwan, president and vice-president, 13 Jan 2024, by polling station (投開票所)"),
     "tw-nat-2020-01-11": ("2020總統立委/總統/", "", "Taiwan, president and vice-president, 11 Jan 2020, by polling station (投開票所)"),
     "tw-nat-2016-01-16": ("2016總統立委/總統/", "_P1", "Taiwan, president and vice-president, 16 Jan 2016, by polling station (投開票所)")}


def _members(z):
    out = {}
    for i in z.infolist():
        n = i.filename
        if not (i.flag_bits & 0x800):
            try:
                n = n.encode("cp437").decode("utf-8")
            except UnicodeError:
                pass
        out[n.replace("votedata/votedata/voteData/", "")] = i
    return out


def _csv(z, m, name):
    return list(csv.reader(io.StringIO(z.read(m[name]).decode("utf-8-sig"))))


def read(root, arg="tw-nat-2024-01-13"):
    arg = arg or "tw-nat-2024-01-13"
    pre, suf, what = V[arg]
    z = zipfile.ZipFile(Path(root) / arg / "votedata.zip")
    m = _members(z)
    base, cand, prof, ctks = (_csv(z, m, f"{pre}el{k}{suf}.csv") for k in ("base", "cand", "prof", "ctks"))
    paty = {r[0]: r[1] for r in _csv(z, m, pre + "elpaty.csv")}
    # tickets: president row (not 副手 Y) and vice-president row (副手 Y) per ticket number
    tk = {}
    for r in cand:
        d = tk.setdefault(int(r[5]), {})
        d["vp" if r[15].strip() == "Y" else "pres"] = r[6]
        if r[15].strip() != "Y":
            d["party"] = paty.get(r[7], r[7])
    nums = sorted(tk)
    opts = [f"{n} {tk[n]['pres']}/{tk[n]['vp']} ({tk[n]['party']})" for n in nums]
    # area names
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
    assert not st.duplicated(key + ["ticket"]).any(), "a (station, ticket) pair repeats"
    assert set(st.ticket) == set(nums), (set(st.ticket), nums)
    W = st.pivot(index=key, columns="ticket", values="n")[nums]
    assert not W.isna().any().any(), "a station lacks a ticket"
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
    # one village label must stand for one village code
    chk = pd.DataFrame({"l": lab, "k": u.p + u.c + u.t + u.v}).drop_duplicates()
    assert not chk.l.duplicated().any(), "two village codes share one label"
    Vm = W.values.astype(float)
    # totals the publisher wrote (all levels), against station sums
    tot = Vm.sum(0).astype(int)
    A = C[C.s == 0]
    levels = {}
    def lvl(df):
        z0 = lambda col, zeros: df[col].isin(zeros)
        nat = df.p == "00"
        prov = (df.p != "00") & (df.c == "000") & (df.t == "000") & (df.v.str.strip("0") == "")
        county = (df.c != "000") & (df.t == "000") & (df.v.str.strip("0") == "")
        town = (df.t != "000") & (df.v.str.strip("0") == "")
        vill = df.v.str.strip("0") != ""
        return np.select([nat, vill, town, county, prov], ["national", "village", "township", "county", "province/special municipality"], "other")
    A = A.assign(level=lvl(A))
    # station-level sums, keyed at each level
    sums = pd.DataFrame({"p": u.p, "c": u.c, "t": u.t, "v": u.v})
    for j, n in enumerate(nums):
        sums[n] = Vm[:, j]
    res = {}
    for L, keys in (("national", []), ("province/special municipality", ["p"]), ("county", ["p", "c"]), ("township", ["p", "c", "t"]), ("village", ["p", "c", "t", "v"])):
        rows = A[A.level == L]
        if L == "national":
            s = pd.Series({n: Vm[:, j].sum() for j, n in enumerate(nums)})
            g = rows.set_index("ticket").n
            res[L] = {"rows": int(len(rows) // len(nums)), "equal": bool((s.sort_index() == g.sort_index()).all()), "mismatching_rows": int(not (s.sort_index() == g.sort_index()).all())}
            continue
        gs = sums.groupby(keys)[nums].sum()
        got = rows.pivot(index=keys, columns="ticket", values="n")[nums]
        # a county row with county "000" (special municipality) is the same as its province row: match on whatever keys it has
        both = got.index.intersection(gs.index)
        bad = int((gs.loc[both].values != got.loc[both].values).any(axis=1).sum()) if len(both) else 0
        res[L] = {"rows": int(len(got)), "found_in_station_sums": int(len(both)), "mismatching_rows": bad}
    vs_prof = {"valid_votes_station_sum_equals_tickets": bool(int(Ps.valid.sum()) == int(Vm.sum())),
               "stations_where_tickets_differ_from_elprof_valid": int((Ps.valid.values != Vm.sum(1)).sum()),
               "valid": int(Ps.valid.sum()), "invalid": int(Ps.invalid.sum()), "votes_cast": int(Ps.cast.sum()), "electors": int(Ps.electors.sum()),
               "cast_equals_valid_plus_invalid_every_station": bool(((Ps.valid + Ps.invalid) == Ps.cast).all())}
    npf = P[(P.p == "00")].iloc[0]
    vs_prof["publisher_national_row_in_elprof"] = {k: int(npf[k]) for k in ("valid", "invalid", "cast", "electors")}
    facts = {"rows_in_elctks": int(len(C)), "rows_in_elprof": int(len(P)), "polls": int(len(W)),
             "rows_dropped": {"elctks rows at coarser levels (投開票所 == 0)": int(len(A)), "elprof rows at coarser levels": int((P.s == 0).sum()),
                              "by level (rows per ticket)": {k: int(v) for k, v in (A.level.value_counts() // len(nums)).items()}},
             "sums": {o: int(t) for o, t in zip(opts, tot)}, "vs_publisher_rows_same_file": res, "vs_elprof": vs_prof,
             "villages_with_letter_code_spanning_several_villages": int(pd.Series(u.v).str[0].str.isalpha().sum()),
             "muni": f"village label from elbase ({len(set(lab))} distinct) for {len(W)} stations",
             "type": "no type column in the files: all stations are election-day polling stations"}
    return {"turnout": {"registered": Ps.electors.to_numpy(float), "voters": Ps.cast.to_numpy(float)}, "name": arg, "tested_on": what, "kind": "lists", "ids": list(ids), "muni": lab, "grp": ["all"] * len(W), "style": ["all"] * len(W),
            "contests": {"lists": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
