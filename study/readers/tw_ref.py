"""Taiwan, referendum of 26 Nov 2022 (the constitutional amendment lowering the voting age to 18, 修憲複決第１案): Central Election
Commission election-database archive votedata.zip (data.cec.gov.tw), read in memory from the zip, folder
2018_2021公投_2022修憲複決/第１案修憲複決/ (rfarea.csv area names, rfprof.csv turnout and agree/disagree, rftckt.csv agree/disagree,
header rows, comma-separated UTF-8). arg: the data folder's name (tw-nat-2022-11-26, default).
Rows are written at every level (national 00/000/00/000/0000, special municipality or county, township, village, polling station); every
row with tbox_no == "0000" is a total of other rows and is dropped (counted in facts, by level). A POLL = a row with tbox_no != "0000":
one polling station (tbox_no is the station number, repeating between villages). The unique id is prv|city|dept|li|tbox.
kind questions: one contest Q1, options 同意 (agree) then 不同意 (disagree), the order of the file's columns. Invalid ballots, electors
(votable_population) and population are not options. Municipality = village (li_code) name from rfarea with its county/township
(county + township + village). One national ballot: style "all". Type of poll: no column (election-day polling only), so "all".
facts: the station sums against the publisher's own rows at the national, county, township and village levels (same file), against rftckt
(the other file's agree/disagree at the station), and the electors and ballots cast."""
import csv
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

V = {"tw-nat-2022-11-26": ("2018_2021公投_2022修憲複決/第１案修憲複決/", "Taiwan, referendum of 26 Nov 2022 (constitutional amendment, voting age 18), by polling station")}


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


def _df(z, m, name):
    rows = list(csv.reader(io.StringIO(z.read(m[name]).decode("utf-8-sig"))))
    return pd.DataFrame(rows[1:], columns=rows[0])


def read(root, arg="tw-nat-2022-11-26"):
    arg = arg or "tw-nat-2022-11-26"
    pre, what = V[arg]
    z = zipfile.ZipFile(Path(root) / arg / "votedata.zip")
    m = _members(z)
    A, P, T = (_df(z, m, pre + f"rf{k}.csv") for k in ("area", "prof", "tckt"))
    key = ["prv_code", "city_code", "dept_code", "li_code"]
    for c in ["valid_ticket", "agree_ticket", "disagree_ticket", "invalid_ticket", "vote_ticket", "votable_population"]:
        P[c] = P[c].astype(int)
    for c in ["agree_ticket", "disagree_ticket"]:
        T[c] = T[c].astype(int)
    st = P.tbox_no != "0000"
    S = P[st].copy()
    assert not S.duplicated(key + ["tbox_no"]).any(), "a station repeats"
    Ts = T[T.tbox_no != "0000"].set_index(key + ["tbox_no"])
    Si = S.set_index(key + ["tbox_no"])
    assert Si.index.is_unique and Ts.index.is_unique and set(Ts.index) == set(Si.index), "rftckt and rfprof stations differ"
    Ts = Ts.loc[Si.index]
    nm = {tuple(r[:5]): r[5] for r in A.itertuples(index=False)}
    def nmx(p, c, d, l):
        return nm.get((p, c, "00", d, l)) or nm.get((p, c, "01", d, l)) or "?" + l
    cn = {(r.prv_code, r.city_code): r.area_name for r in A.itertuples() if r.dept_code == "000" and r.li_code == "0000"}
    S["lab"] = [cn.get((p, c), cn.get((p, "000"), p)) + nmx(p, c, d, "0000").replace("?0000", "") + nmx(p, c, d, l) for p, c, d, l in zip(S.prv_code, S.city_code, S.dept_code, S.li_code)]
    chk = S[key + ["lab"]].drop_duplicates()
    assert not chk.lab.duplicated().any(), "two village codes share a label"
    Vm = S[["agree_ticket", "disagree_ticket"]].values.astype(float)
    ids = (S.prv_code + "|" + S.city_code + "|" + S.dept_code + "|" + S.li_code + "|" + S.tbox_no).values
    # totals the publisher wrote, by level
    D = P[~st].copy()
    nat = D.prv_code == "00"
    vil = D.li_code != "0000"
    town = (D.dept_code != "000") & ~vil
    cty = ~nat & ~vil & ~town
    D["level"] = np.select([nat, vil, town, cty], ["national", "village", "township", "special municipality or county"], "other")
    res = {}
    for L, keys in (("national", []), ("special municipality or county", ["prv_code", "city_code"]), ("township", ["prv_code", "city_code", "dept_code"]), ("village", key)):
        rows = D[D.level == L]
        cols = ["agree_ticket", "disagree_ticket", "valid_ticket", "invalid_ticket", "vote_ticket", "votable_population"]
        if keys:
            g = S.groupby(keys)[cols].sum() if False else S.assign(**{c: S[c].astype(int) for c in cols}).groupby(keys)[cols].sum()
            got = rows.set_index(keys)[cols]
            both = got.index.intersection(g.index)
            bad = int((g.loc[both].values != got.loc[both].values).any(axis=1).sum())
            res[L] = {"rows": int(len(got)), "found_in_station_sums": int(len(both)), "mismatching_rows": bad}
        else:
            tot = S[cols].astype(int).sum(); got = rows.iloc[0][cols].astype(int)
            res[L] = {"rows": int(len(rows)), "station_sums": {c: int(tot[c]) for c in cols}, "publisher_row": {c: int(got[c]) for c in cols}, "equal": bool((tot == got).all())}
    facts = {"rows_in_rfprof": int(len(P)), "polls": int(len(S)),
             "rows_dropped": {"rfprof rows with tbox_no == 0000 (totals of other rows)": int((~st).sum()), "by level": {k: int(v) for k, v in D.level.value_counts().items()}},
             "sums": {"同意 agree": int(Vm[:, 0].sum()), "不同意 disagree": int(Vm[:, 1].sum())},
             "not_options": {"invalid": int(S.invalid_ticket.sum()), "votes cast": int(S.vote_ticket.sum()), "electors (votable_population)": int(S.votable_population.sum())},
             "vs_publisher_rows_same_file": res,
             "valid_equals_agree_plus_disagree_every_station": bool((S.valid_ticket == S.agree_ticket + S.disagree_ticket).all()),
             "rftckt_station_agree_disagree_equal_rfprof": bool(((Ts.agree_ticket.values == S.set_index(key + ["tbox_no"]).loc[Si.index].agree_ticket.values).all()) and ((Ts.disagree_ticket.values == Si.disagree_ticket.values).all())),
             "muni": f"village (county + township + village from rfarea), {S.lab.nunique()} distinct", "type": "no type column: election-day polling stations only"}
    return {"turnout": {"registered": S.votable_population.to_numpy(float), "voters": S.vote_ticket.to_numpy(float)}, "name": arg, "tested_on": what, "kind": "questions", "ids": list(ids), "muni": list(S.lab), "grp": ["all"] * len(S), "style": ["all"] * len(S),
            "contests": {"Q1": {"opts": ["同意 (agree)", "不同意 (disagree)"], "V": Vm, "ref": None}}, "facts": facts}
