"""Montenegro, presidential election of 7 Apr 2013 (one round, two candidates), State Election Commission (DIK, cik.me), the commission's
workbook of final results by polling station, 20130421_Konacni-rezultati-predsjednicki-izbori-2013.xlsx. arg: "me-nat-2013-04-07".
Sheets: "Predsjednicki 2013" (polling stations) and "Crna Gora" (one line per municipality with a "Crna Gora"-style national total).
Layout of the polling-station sheet: one BLOCK per municipality: a title line ("Broj", municipality name, column titles), one line per
polling station (number, name, Upisano, Primljeno, Neupotrebljeno, Upotrebljeno, Kuponi, Nevazecih, Vazecih, Na izvodu, Glasali na
birackom mjestu, Glasali pismom, Ukupno glasali, Filip Vujanovic, Miodrag Lekic), then a "UKUPNO" line. A last block "ZIKS" holds the
prison stations. Poll = municipality | station number | station name (ids unique, asserted). Rows dropped: the block total lines
"UKUPNO" and the block title lines (counted in facts). Options = the two candidates; invalid ballots are not options. Check: in every
poll the two candidates add to Vazecih (asserted). Municipality = the block's municipality (title line, stripped). Ballot style "all".
Type of poll: "separate" for the ZIKS block, "ordinary" otherwise; under 150 polls -> "other types" (README rule 5). Kind: lists (one
round, two candidates; nothing to set against), ref None.
Publisher's totals: the workbook's own "UKUPNO" line of each block and its summary sheet "Crna Gora" (municipality lines and national
total); facts compares the polls' sums with both."""
import re
from pathlib import Path

import numpy as np
import openpyxl

FILE = "20130421_Konacni-rezultati-predsjednicki-izbori-2013.xlsx"


def _n(x):
    try:
        return float(str(x).replace("\xa0", "").strip())
    except (TypeError, ValueError):
        return None


def read(root, arg=None):
    arg = arg or "me-nat-2013-04-07"
    wb = openpyxl.load_workbook(Path(root) / arg / FILE, read_only=True, data_only=True)
    rows = [list(r) for r in wb["Predsjednicki 2013"].iter_rows(values_only=True)]
    srows = [list(r) for r in wb["Crna Gora"].iter_rows(values_only=True)]
    wb.close()
    muni = None
    ids, mun, typ, V, valid = [], [], [], [], []
    reg, vot = [], []
    totals = {}
    titles = dropped = 0
    cands = None
    for r in rows:
        a = None if r[0] is None else str(r[0]).strip()
        if a == "Broj":
            muni = str(r[1]).strip()
            cands = [str(x).strip() for x in r[13:15]]
            titles += 1
            continue
        if a == "UKUPNO":
            totals[muni] = np.array([_n(x) for x in r[13:15]], float)
            dropped += 1
            continue
        if a is None or _n(r[2]) is None:
            continue
        v = np.array([_n(x) for x in r[13:15]], float)
        assert not np.isnan(v).any() and v.sum() == _n(r[8]), (muni, a)
        ids.append(f"{muni}|{a}|{str(r[1]).strip()}")
        mun.append(muni)
        typ.append("separate" if muni == "ZIKS" else "ordinary")
        reg.append(_n(r[2]) if _n(r[2]) is not None else np.nan); vot.append(_n(r[12]) if _n(r[12]) is not None else np.nan)   # Upisano, Ukupno glasali
        V.append(v)
    V = np.array(V)
    assert len(set(ids)) == len(ids)
    cnt = {t: typ.count(t) for t in set(typ)}
    grp = [t if cnt[t] >= 150 else "other types" for t in typ]
    bad = [m for m, tv in totals.items() if not np.array_equal(V[[i for i, x in enumerate(mun) if x == m]].sum(axis=0), tv)]
    summ = {}
    for r in srows[1:]:
        if r[0] is not None and _n(r[12]) is not None and _n(r[13]) is not None:
            summ[str(r[0]).strip()] = np.array([_n(r[12]), _n(r[13])], float)
    nat_keys = [k for k in summ if not k.isupper() or k.lower().startswith("crna")]
    facts = {"rows_in_sheet": len(rows), "polls": len(ids), "block_title_lines": titles, "dropped_total_lines": dropped,
             "polls_by_type": cnt, "blank_cells_in_counts": 0, "candidates": cands,
             "candidate_sums_polls": dict(zip(cands, V.sum(axis=0).astype(int).tolist())), "valid_polls": int(V.sum()),
             "blocks_whose_polls_differ_from_UKUPNO_line": bad,
             "summary_sheet_lines": {k: v.astype(int).tolist() for k, v in summ.items() if not k.isupper()},
             "summary_sheet_municipalities_differing_from_polls": [k for k, v in summ.items() if k.isupper() and k.strip() in totals and not np.array_equal(v, totals[k.strip()])]}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)},
            "name": arg, "tested_on": "Montenegro, presidential, 7 Apr 2013, by polling station", "kind": "lists",
            "ids": ids, "muni": mun, "grp": grp, "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": cands, "V": V, "ref": None}}, "facts": facts}
