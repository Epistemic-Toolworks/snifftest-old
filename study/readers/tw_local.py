"""Taiwan, local elections of 26 Nov 2022: Central Election Commission election-database archive votedata.zip (data.cec.gov.tw), read in
memory from the zip, folder voteData/2022-111年地方公職人員選舉/C1/prv/ (mayors of the six special municipalities) or .../C1/city/ (the
15 county magistrates and city mayors of Taiwan Province, Kinmen and Lienchiang (Chiayi City's mayoral vote was held again later and is not in this folder)). Same five members and layout as tw_pres.py (elbase, elcand,
elpaty, elprof, elctks; comma-separated, UTF-8, fully quoted, no header). arg: the data folder's name
  tw-local-2022-11-26         mayors of the 6 special municipalities (63 Taipei, 64 Kaohsiung, 65 New Taipei, 66 Taichung, 67 Tainan, 68 Taoyuan)
  tw-local-2022-11-26-county  the other 15 counties and cities with a magistrate or city mayor election
Rows with 投開票所 == 0 are the publisher's totals at every level (national, municipality or county, township, village) and are dropped
(counted in facts). A POLL = a row with 投開票所 > 0, the polling station (lowest unit). One contest, one seat per district (the district =
the municipality or county, 省市|縣市 codes), candidates differ by district: kind races, one option column per party label (party name from
elpaty; code 999 = no party), candidates with no party, or sharing a party label inside one district, summed in "other candidates"; NaN
where the district has no such candidate. Style = district name. Type of poll: no column (election-day polling stations), "all".
Municipality = village (county + township + village from elbase). ids = codes 省市|縣市|鄉鎮|村里|所.
facts: station sums (each candidate) against the publisher's own rows at the municipality or county, township and village level (same file)
and station valid votes in elprof; the national row of the file adds the districts together (not a candidate sum), so it is compared on valid
votes only."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

B = "voteData/2022-111年地方公職人員選舉/C1/"
V = {"tw-local-2022-11-26": (B + "prv/", "Taiwan, mayors of the six special municipalities, 26 Nov 2022, by polling station"),
     "tw-local-2022-11-26-county": (B + "city/", "Taiwan, county magistrates and city mayors (15 counties and cities), 26 Nov 2022, by polling station")}
OTHER = "other candidates"
NOPARTY = "999"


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


def _csv(z, m, name):
    return list(csv.reader(io.StringIO(z.read(m[name]).decode("utf-8-sig"))))


def read(root, arg="tw-local-2022-11-26"):
    arg = arg or "tw-local-2022-11-26"
    pre, what = V[arg]
    z = zipfile.ZipFile(Path(root) / arg / "votedata.zip")
    m = _members(z)
    base, cand, prof, ctks, paty = (_csv(z, m, pre + f"el{k}.csv") for k in ("base", "cand", "prof", "ctks", "paty"))
    party = {r[0]: r[1] for r in paty}
    # candidates per district (省市, 縣市): ticket number -> party code
    cd = {}
    for r in cand:
        cd.setdefault((r[0], r[1]), {})[int(r[5])] = r[7]
    # one option per party label; no-party and labels shared inside a district go to OTHER
    lab = {}
    for dist, d in cd.items():
        labs = [party.get(pc, "?" + pc) if pc != NOPARTY else None for pc in d.values()]
        for no, pc in d.items():
            l = party.get(pc, "?" + pc) if pc != NOPARTY else None
            lab[(dist, no)] = OTHER if (l is None or labs.count(l) > 1) else l
    assert not any(str(v).startswith("?") for v in lab.values()), "party code missing from elpaty"
    opts = list(dict.fromkeys(v for v in lab.values() if v != OTHER)) + [OTHER]
    oi = {o: i for i, o in enumerate(opts)}
    nm = {tuple(r[:2] + r[3:5]): r[5] for r in base}
    P = pd.DataFrame(prof, columns=["p", "c", "d", "t", "v", "s", "valid", "invalid", "cast", "electors"] + [f"x{i}" for i in range(len(prof[0]) - 10)])[
        ["p", "c", "d", "t", "v", "s", "valid", "invalid", "cast", "electors"]]
    C = pd.DataFrame(ctks, columns=["p", "c", "d", "t", "v", "s", "ticket", "n", "pct", "mark"]).drop(columns=["pct", "mark"])
    for df, cols in ((P, ["s", "valid", "invalid", "cast", "electors"]), (C, ["s", "ticket", "n"])):
        for k in cols:
            df[k] = df[k].astype(int)
    key = ["p", "c", "t", "v", "s"]
    st = C[C.s > 0].copy()
    assert not st.duplicated(key + ["ticket"]).any()
    keys = st[key].drop_duplicates().reset_index(drop=True)
    pi = pd.MultiIndex.from_frame(keys).get_indexer(pd.MultiIndex.from_frame(st[key]))
    n, k = len(keys), len(opts)
    col = np.array([oi[lab[((p, c), t)]] for p, c, t in zip(st.p, st.c, st.ticket)])
    Vm = np.bincount(pi * k + col, weights=st.n.values, minlength=n * k).reshape(n, k)
    on = np.zeros((n, k), bool); on[pi, col] = True
    Vm[~on] = np.nan
    # every station has a row for every candidate of its district
    cnt = st.groupby(key).size()
    need = pd.Series([len(cd[(p, c)]) for p, c, *_ in cnt.index], index=cnt.index)
    assert (cnt == need).all(), "a station lacks a candidate row"
    Ps = P[P.s > 0].set_index(key).loc[pd.MultiIndex.from_frame(keys)]
    dist = (keys.p + "|" + keys.c).values
    dname = {(r[0], r[1]): r[5] for r in base if r[3] == "000" and r[4] == "0000"}
    style = np.array([dname.get(tuple(d.split("|")), d) for d in dist], dtype=object)
    def name(p, c, t, v):
        return nm.get((p, c, t, v)) or ("?" + v)
    labm = [dname.get((p, c), p) + name(p, c, t, "0000") + name(p, c, t, v) for p, c, t, v in zip(keys.p, keys.c, keys.t, keys.v)]
    chk = pd.DataFrame({"l": labm, "k": keys.p + keys.c + keys.t + keys.v}).drop_duplicates()
    assert not chk.l.duplicated().any(), "two village codes share a label"
    ids = (keys.p + "|" + keys.c + "|" + keys.t + "|" + keys.v + "|" + keys.s.astype(str).str.zfill(4)).values
    # publisher's totals: per candidate at each level
    A = C[(C.s == 0) & (C.p != "00")].copy()
    vill = A.v.str.strip("0") != ""
    town = (A.t != "000") & ~vill
    A["level"] = np.select([vill, town], ["village", "township"], "municipality or county")
    st["lab"] = col
    res = {}
    for L, gk in (("municipality or county", ["p", "c"]), ("township", ["p", "c", "t"]), ("village", ["p", "c", "t", "v"])):
        rows = A[A.level == L]
        g = st.groupby(gk + ["ticket"]).n.sum()
        got = rows.set_index(gk + ["ticket"]).n
        both = got.index.intersection(g.index)
        res[L] = {"candidate_rows": int(len(got)), "found_in_station_sums": int(len(both)), "mismatching": int((g.loc[both].values != got.loc[both].values).sum())}
    Pnat = P[(P.p == "00")].iloc[0]
    Pd = P[(P.s == 0) & (P.p != "00") & (P.t == "000") & (P.v == "0000")]
    vs = {"valid_station_sum": int(Ps.valid.sum()), "valid_candidates_sum": int(np.nansum(Vm)), "national_row_valid_in_elprof": int(Pnat.valid),
          "stations_where_candidates_differ_from_elprof_valid": int((np.nansum(Vm, axis=1) != Ps.valid.values).sum()),
          "district_rows_valid_sum_equals_station_sum": bool(int(Pd.valid.sum()) == int(Ps.valid.sum())),
          "invalid": int(Ps.invalid.sum()), "votes_cast": int(Ps.cast.sum()), "electors": int(Ps.electors.sum()),
          "cast_equals_valid_plus_invalid_every_station": bool(((Ps.valid + Ps.invalid) == Ps.cast).all())}
    facts = {"rows_in_elctks": int(len(C)), "rows_in_elprof": int(len(P)), "polls": int(n), "districts": int(len(set(dist))),
             "rows_dropped": {"elctks rows at coarser levels (投開票所 == 0)": int((C.s == 0).sum()), "elprof rows at coarser levels": int((P.s == 0).sum())},
             "candidates": int(len(cand)), "options": int(k),
             "other_candidates": f"{sum(v == OTHER for v in lab.values())} candidates with no party (code 999) or sharing a party label inside the district",
             "vs_publisher_rows_same_file": res, "vs_elprof": vs,
             "muni": f"village label from elbase ({len(set(labm))} distinct)", "type": "no type column: election-day polling stations"}
    return {"turnout": {"registered": Ps.electors.to_numpy(float), "voters": Ps.cast.to_numpy(float)}, "name": arg, "tested_on": what, "kind": "races", "ids": list(ids), "muni": labm, "grp": ["all"] * n, "style": list(style),
            "contests": {"mayor": {"opts": opts, "V": Vm, "ref": None}}, "facts": facts}
