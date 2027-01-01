"""Denmark, by polling area (afstemningsomrade), Statistics Denmark (Danmarks Statistik) StatBank, JSON-stat as returned by https://api.statbank.dk/v1/data.
arg: folder name: dk-nat-2026-03-24 (Folketing, table FV26TOTA), dk-nat-2019-06-05 (Folketing, FV19TOTA), dk-nat-2015-06-18 (Folketing, FV15S01..FV15S10 for the
polling areas and FV15TOT for the national row), dk-nat-2024-06-09 (European Parliament, EV24TOTA), dk-nat-2019-05-26 (European Parliament, EV19TOTA),
dk-nat-2022-06-01 (referendum of 1 June 2022 on the defence opt-out, FA22TOTA, answers YES / NO). (dk.py, not edited, reads only FV22TOTA.)
Layout as dk.py: dimensions VALRES x OMRÅDE x Tid, "value" flat and VALRES-major; the area hierarchy is by the area ids in file order: id 0 = all Denmark; 1-digit ids =
regions; 2-digit ids 10-19 = the 10 greater constituencies (storkredse); other 2-digit and 3-digit ids = nomination districts (opstillingskredse); longer ids = polling areas
(7 digits in the tables up to 2024, 4 to 6 digits in the 2026 table, where Statistics Denmark changed the area ids; a polling area is any id of 4 digits or more).
Poll = a polling-area row, id "<opstillingskreds id>|<polling area id>". Dropped (totals): the rows with ids shorter than 4 digits (region, storkreds, nomination-district and national rows).
Options: parties (labels of the form "A. Name"; in the 2015 per-storkreds tables the independents are also listed by name, as a split of UDENFOR_IALT, and those named rows are skipped so they are not counted twice) in file order (the VALRES ids before the "PERSONAL VOTES" block; personal votes of candidates are a split of list votes, not extra votes, and were not fetched) plus,
where the table has it, "Independent candidates" (UDENFOR_IALT). Referendum: Q1 with YES, NO. Invalid votes, absentee ballots considered (BREV_IALT) and voters (VAELG) were fetched
but are not options. Municipality = the nomination district above the poll (the file has no municipality level). Style = "all"; type of poll = "all".
Kind = lists (referendum: questions). ref = None.
2015: the 10 per-storkreds tables are stacked; an option a storkreds table lacks is NaN at its polls; national / totals come from FV15TOT.
facts: sums of polls compared with the ALL DENMARK row and with every nomination-district row of the same tables (publisher's own subtotals); missing cells counted."""
import json
import re
from pathlib import Path

import numpy as np

SPEC = {"dk-nat-2026-03-24": (["FV26TOTA"], "FV26TOTA", "lists", "Denmark, Folketing, 24 March 2026, by polling area (afstemningsomrade)"),
        "dk-nat-2019-06-05": (["FV19TOTA"], "FV19TOTA", "lists", "Denmark, Folketing, 5 June 2019, by polling area (afstemningsomrade)"),
        "dk-nat-2015-06-18": ([f"FV15S{i:02d}" for i in range(1, 11)], "FV15TOT", "lists", "Denmark, Folketing, 18 June 2015, by polling area (afstemningsomrade)"),
        "dk-nat-2024-06-09": (["EV24TOTA"], "EV24TOTA", "lists", "Denmark, European Parliament, 9 June 2024, by polling area (afstemningsomrade)"),
        "dk-nat-2019-05-26": (["EV19TOTA"], "EV19TOTA", "lists", "Denmark, European Parliament, 26 May 2019, by polling area (afstemningsomrade)"),
        "dk-nat-2022-06-01": (["FA22TOTA"], "FA22TOTA", "questions", "Denmark, referendum on the defence opt-out, 1 June 2022, by polling area (afstemningsomrade)")}
SPECIAL = ("GYLD_IALT", "UDENFOR_IALT", "UGYLD_IALT", "BREV_IALT", "VAELG")


def _load(p):
    j = json.load(open(p))["dataset"]
    vcat = j["dimension"]["VALRES"]["category"]
    acat = j["dimension"]["OMRÅDE"]["category"]
    vids = sorted(vcat["index"], key=vcat["index"].get)
    aids = sorted(acat["index"], key=acat["index"].get)
    val = np.array([np.nan if x is None else x for x in j["value"]], float).reshape(len(vids), len(aids))
    return j, vcat, acat, vids, aids, val


def read(root, arg="dk-nat-2026-03-24"):
    tabs, tot, kind, what = SPEC[arg]
    base = Path(root) / arg
    opt_key, opt_label = [], {}
    chunks = []
    for t in tabs:
        j, vcat, acat, vids, aids, val = _load(base / f"statbank_{t}.json")
        vi = {k: i for i, k in enumerate(vids)}
        ids = [k for k in vids if k not in SPECIAL and (kind == "questions" or re.match(r"^[A-ZÆØÅ]\. ", vcat["label"][k]))]
        if "UDENFOR_IALT" in vi:
            ids.append("UDENFOR_IALT")
        for k in ids:
            if k not in opt_label:
                opt_key.append(k)
            opt_label[k] = "Independent candidates" if k == "UDENFOR_IALT" else vcat["label"][k]
        chunks.append((vi, acat, aids, val))
    col = {k: i for i, k in enumerate(opt_key)}
    rows, ids_out, muni, ok_rows, vot, reg = [], [], [], [], [], []
    for vi, acat, aids, val in chunks:
        ok = None
        for i, a in enumerate(aids):
            n = len(a)
            if n >= 4:
                r = np.full(len(opt_key), np.nan)
                for k in opt_key:
                    if k in vi:
                        r[col[k]] = val[vi[k], i]
                rows.append(r); ids_out.append(f"{ok}|{a}"); muni.append(acat["label"][ok] if ok else "?")
                reg.append(val[vi["VAELG"], i] if "VAELG" in vi else np.nan)  # VAELG = the electorate (see dk.py)
                vot.append(val[vi["GYLD_IALT"], i] + val[vi["UGYLD_IALT"], i] if "GYLD_IALT" in vi and "UGYLD_IALT" in vi else np.nan)
            elif (n == 2 and not 10 <= int(a) <= 19) or n == 3:
                ok = a
                r = np.full(len(opt_key), np.nan)
                for k in opt_key:
                    if k in vi:
                        r[col[k]] = val[vi[k], i]
                ok_rows.append((a, r))
    V = np.array(rows)
    opts = [opt_label[k] for k in opt_key]
    if kind == "questions":
        opts = ["YES", "NO"]
    jt, vct, act, vidt, aidt, valt = _load(base / f"statbank_{tot}.json")
    vit = {k: i for i, k in enumerate(vidt)}
    nat = np.array([valt[vit[k], aidt.index("0")] if k in vit else np.nan for k in opt_key])
    mine = np.nansum(V, axis=0)
    differ = {o: (float(m), float(p)) for o, m, p in zip(opts, mine, nat) if m != p}
    ok_bad = 0
    for a, r in ok_rows:
        sel = [i for i, x in enumerate(ids_out) if x.startswith(a + "|")]
        if not np.array_equal(np.nansum(V[sel], axis=0), np.nan_to_num(r)):
            ok_bad += 1
    facts = {"tables": tabs, "polls": len(ids_out), "options_sum": float(np.nansum(V)),
             "publisher_valid_all_denmark_GYLD_IALT": float(valt[vit["GYLD_IALT"], aidt.index("0")]),
             "options_differing_from_all_denmark_row": differ, "opstillingskreds_rows": len(ok_rows),
             "opstillingskreds_rows_whose_polls_do_not_add_to_them": ok_bad, "missing_cells_in_polls": int(np.isnan(V).sum()),
             "table_updated": jt.get("updated")}
    n = len(ids_out)
    contests = {"Q1": {"opts": opts, "V": V, "ref": None}} if kind == "questions" else {"lists": {"opts": opts, "V": V, "ref": None}}
    out = {"name": arg, "tested_on": what, "kind": kind, "ids": ids_out, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": contests, "facts": facts}
    tn = {k: np.array(v, float) for k, v in (("registered", reg), ("voters", vot)) if len(v) and not np.isnan(np.array(v, float)).all()}
    if tn:
        out["turnout"] = tn
    return out
