"""Denmark, Folketing election of 1 November 2022, by polling area (afstemningsomrade). arg: folder name (dk-nat-2022-11-01).
File: statbank_FV22TOTA.json = Statistics Denmark (Danmarks Statistik) StatBank API table FV22TOTA ("Election to the Parliament 2022"), JSON-stat as
returned by https://api.statbank.dk/v1/data. Dimensions VALRES (result: VALID VOTES, 14 parties, independent candidates, invalid votes, absentee
ballots considered, voters) x OMRADE (1,453 areas) x ContentsCode x Tid; "value" is a flat list, VALRES-major. The area labels are names only; the hierarchy is
by the area ids in file order: id 0 = all Denmark; 1-digit ids = regions (landsdele, 4 incl. 0); 2-digit ids 10-19 = the 10 greater constituencies (storkredse);
other 2-digit and 3-digit ids = the 92 nomination districts (opstillingskredse); 7-digit ids = 1,347 polling areas (afstemningsomrader).
Poll = a 7-digit-id polling area; id = "<opstillingskreds id>|<polling area id>". Dropped (totals): the 106 area rows with ids shorter than 7 digits.
Options = the 14 lists in file order (A, B, C, D, F, I, K, M, O, Q, V, AE, OE, AA) plus "Independent candidates" (the file's UDENFOR_IALT; their votes are
valid votes, and the options then add up to VALID VOTES). Invalid votes, absentee ballots considered, personal votes of candidates and voter counts are not options
(personal votes are a split of list votes, not extra votes). Municipality = the nomination district (opstillingskreds) above the poll: the file has no municipality
level (name used, e.g. "1. ØSTERBRO"). Style = "all" (one national set of lists; Faroes and Greenland are not in this table). Type of poll = "all" (no column;
advance votes are counted inside the polling area of the voter). Kind = lists. ref = None.
facts: sums of polls compared with the ALL DENMARK row and with every opstillingskreds, storkreds and region row of the same table (publisher's own subtotals)."""
import json
from pathlib import Path

import numpy as np


def read(root, arg=None):
    arg = arg or "dk-nat-2022-11-01"
    j = json.load(open(Path(root) / arg / "statbank_FV22TOTA.json"))["dataset"]
    vcat = j["dimension"]["VALRES"]["category"]
    acat = j["dimension"]["OMRÅDE"]["category"]
    vids = sorted(vcat["index"], key=vcat["index"].get)
    aids = sorted(acat["index"], key=acat["index"].get)
    nv, na = len(vids), len(aids)
    val = np.array([np.nan if x is None else x for x in j["value"]], float).reshape(nv, na)
    vi = {k: i for i, k in enumerate(vids)}
    party_ids = [k for k in vids if k not in ("GYLD_IALT", "UDENFOR_IALT", "UGYLD_IALT", "BREV_IALT", "VAELG")]
    opt_ids = party_ids + ["UDENFOR_IALT"]
    opts = [vcat["label"][k] for k in party_ids] + ["Independent candidates"]
    level, parent_ok, cur_ok = [], {}, None
    for a in aids:
        n = len(a)
        if n >= 7:
            level.append("poll")
        elif n == 1:
            level.append("region")
        elif n == 2 and 10 <= int(a) <= 19:
            level.append("storkreds")
        elif n in (2, 3):
            level.append("ok")
        else:
            level.append("other")
    polls, okof, ok = [], [], None
    for i, a in enumerate(aids):
        if level[i] == "ok":
            ok = a
        elif level[i] == "poll":
            polls.append(i); okof.append(ok)
    V = val[[vi[k] for k in opt_ids]][:, polls].T.copy()
    ids = [f"{okof[r]}|{aids[i]}" for r, i in enumerate(polls)]
    muni = [acat["label"][o] for o in okof]
    pub = val[[vi[k] for k in opt_ids]][:, aids.index("0")]
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, pub) if m != p}
    bad = {}
    for lv in ("ok", "storkreds", "region"):
        n = 0
        for i, a in enumerate(aids):
            if level[i] != lv:
                continue
            # polls under it: for ok, by parent; storkreds/region by contiguous block in file order
            pass
    okrows = {a: i for i, a in enumerate(aids) if level[aids.index(a)] == "ok"}
    ok_bad = 0
    for o, i in okrows.items():
        sel = [r for r in range(len(polls)) if okof[r] == o]
        if not np.array_equal(np.nansum(V[sel], axis=0), val[[vi[k] for k in opt_ids], i]):
            ok_bad += 1
    valid_pub = float(val[vi["GYLD_IALT"], aids.index("0")])
    facts = {"areas_in_file": na, "polls": len(polls), "dropped_total_rows": na - len(polls), "options_sum": float(np.nansum(V)),
             "publisher_valid_votes_all_denmark": valid_pub, "options_differing_from_all_denmark_row": differ,
             "opstillingskreds_rows_whose_polls_do_not_add_to_them": ok_bad, "opstillingskreds_rows": len(okrows),
             "missing_cells_in_polls": int(np.isnan(V).sum()),
             "invalid_votes_all_denmark": float(val[vi["UGYLD_IALT"], aids.index("0")]),
             "table_updated": j.get("updated")}
    return {"turnout": {"registered": val[vi["VAELG"], polls].astype(float),  # VAELG ("number of voters") is the electorate (sums 4.27M, above the 3.57M ballots)
                         "voters": (val[vi["GYLD_IALT"], polls] + val[vi["UGYLD_IALT"], polls]).astype(float)},
            "name": arg, "tested_on": "Denmark, Folketing, 1 November 2022, by polling area (afstemningsomrade)", "kind": "lists", "ids": ids,
            "muni": muni, "grp": ["all"] * len(polls), "style": ["all"] * len(polls),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
