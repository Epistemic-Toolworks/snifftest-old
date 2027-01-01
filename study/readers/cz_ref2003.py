"""Czechia, referendum on joining the European Union, 13-14 June 2003, Czech Statistical Office (volby.cz / volby.gov.cz)
results pages, by municipality (obec).
arg: the data folder's name (cz-ref-2003-06-13).  Kind: questions (one question, so ref None).

The office publishes no open-data file for this vote, so the files are its own HTML pages, saved under <folder>/pages/:
okres_<NUTS>.html (one per district: Praha's 15 districts and the 76 other districts of the country) each hold a table with
one row per municipality: code, name, precincts (total, processed, %), registered voters, envelopes issued, turnout %,
envelopes returned, valid votes, yes, no. national.html holds the office's national total row (checked in facts), kraje.html
the regional rows. Numbers have a no-break space as thousands separator. Pages are read as text with the re module.
Poll = one municipality row (the lowest unit read; precinct pages are not fetched), id "<obec code>". A municipality that
appears on two district pages (a code listed twice) would keep both rows under "<code>|<district>"; facts counts them.
No row is a total; none dropped. Options in the page's order: "ANO" (yes), "NE" (no). Style "all"; grp "all";
municipality = the district (okres) page the row sits on.
turnout: registered = Pocet oprav. obcanu; voters = Vydane obalky (envelopes issued; the page has no count of people who
voted other than envelopes: issued and returned differ by under 0.1%)."""
import html
import re
from pathlib import Path

import numpy as np

ROW = re.compile(r"<tr>\s*((?:<td[^>]*>.*?</td>\s*){12})</tr>", re.S)


def _num(s):
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", "").replace(" ", "").strip()
    return float(s) if s else float("nan")


def _cells(t):
    out = []
    for m in ROW.finditer(t):
        cs = re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S)
        out.append([html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", "").strip() for c in cs])
    return out


def read(root, arg="cz-ref-2003-06-13"):
    arg = arg or "cz-ref-2003-06-13"
    d = Path(root) / arg / "pages"
    rows, okr = [], []
    for f in sorted(d.glob("okres_*.html")):
        t = f.read_text(encoding="utf-8", errors="replace")
        for c in _cells(t):
            if re.fullmatch(r"\d{6}", c[0]):
                rows.append(c); okr.append(f.stem[6:])
    codes = [r[0] for r in rows]
    dup = {c for c in codes if codes.count(c) > 1}
    ids = [r[0] + ("|" + o if r[0] in dup else "") for r, o in zip(rows, okr)]
    n = lambda i: np.array([_num(r[i]) for r in rows], float)
    prec, reg, iss, ret, valid, yes, no = n(2), n(5), n(6), n(8), n(9), n(10), n(11)
    nat = _cells((d / "national.html").read_text(encoding="utf-8", errors="replace"))
    return {"turnout": {"registered": reg, "voters": iss}, "name": "cz_ref2003",
            "tested_on": "Czechia, referendum on joining the EU, 13-14 June 2003, by municipality", "kind": "questions",
            "ids": ids, "muni": okr, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"Q1": {"opts": ["ANO", "NE"], "V": np.column_stack([yes, no]), "ref": None}},
            "facts": {"pages": len(list(d.glob("okres_*.html"))), "municipality_rows": len(rows), "codes_on_two_pages": len(dup),
                      "sum_precincts": float(np.nansum(prec)), "sum_registered": float(np.nansum(reg)), "sum_issued": float(np.nansum(iss)),
                      "sum_returned": float(np.nansum(ret)), "sum_valid": float(np.nansum(valid)), "sum_yes": float(np.nansum(yes)),
                      "sum_no": float(np.nansum(no)), "yes_plus_no_differs_from_valid_rows": int(np.sum(yes + no != valid)),
                      "national_page_cells": nat[0] if nat else None}}
