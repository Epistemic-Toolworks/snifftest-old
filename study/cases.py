"""Poland 2025 run-off: set the check's marks beside the commissions whose ballots were inspected.
  python -I cases.py <data root> <known_cases_pl2025.csv> <out json>
Needs <data root>/_derived/pl2025_named_far6.csv.gz and pl2025_plain_far6.csv.gz from study.py.
"""
import csv
import io
import json
import sys
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd

root, courts_csv, out_path = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
num = lambda x: None if x in (None, "", "None") else int(float(str(x).replace(" ", "")))

with zipfile.ZipFile(root / "pl-2025-prezydent" / "protokoly_po_obwodach_w_drugiej_turze_csv.zip") as z:
    pub = pd.read_csv(io.BytesIO(z.read("protokoly_po_obwodach_w_drugiej_turze_utf8.csv")), sep=";", encoding="utf-8-sig", low_memory=False)
pub["id"] = pub["Teryt Gminy"].fillna(0).astype(int).astype(str) + "|" + pub["Nr komisji"].astype(int).astype(str)
pub["N"], pub["T"] = pub.iloc[:, 31], pub.iloc[:, 32]


def find(place, nr, n, t):
    """The commission in the published file: by number and name, and by its published numbers where names repeat."""
    import re
    m = re.match(r"^(gm|m)\.\s*(.*)$", place.strip())
    pre, word = (m.group(1), m.group(2)) if m else (None, place)
    word = word.split(" (")[0].strip().lower()
    g = pub["Gmina"].str.lower().str.strip()
    c = pub[(pub["Nr komisji"] == nr) & g.str.contains(word, regex=False)]
    if len(c) > 1 and pre:
        exact = c[g[c.index] == f"{pre}. {word}"]
        c = exact if len(exact) else c
    if len(c) > 1:
        exact = c[g[c.index].isin([word, "m. " + word, "gm. " + word])]
        c = exact if len(exact) else c
    if len(c) > 1 and n is not None:
        both = c[((c.N == n) & (c["T"] == t)) | ((c.N == t) & (c["T"] == n))]   # as reported, or since corrected
        c = both if len(both) else c
    return c.iloc[0] if len(c) == 1 else None


def sort_case(pn, pt, fn, ft):
    if None in (pn, pt, fn, ft):
        return "no numbers"
    near = lambda a, b: abs(a - b) <= max(3, 0.01 * b)
    if abs(fn - pn) <= 3 and abs(ft - pt) <= 3:
        return "clean"
    if near(fn, pt) and near(ft, pn) and abs(pn - pt) > 6:
        return "swap"
    if max(abs(fn - pn), abs(ft - pt)) >= 10:
        return "part moved"
    return "small difference"


cases = {}
ws = openpyxl.load_workbook(root / "pl-2025-prokuratura" / "Tabela_OKW_z_6_sierpnia_2025_r.xlsx", read_only=True, data_only=True).active
for r in ws.iter_rows(min_row=4, values_only=True):
    if r[1] is None or num(r[2]) is None:
        continue
    cases[(str(r[1]).strip(), num(r[2]))] = {"place": str(r[1]).strip(), "nr": num(r[2]), "pn": num(r[5]), "pt": num(r[6]), "fn": num(r[8]), "ft": num(r[9]), "list": "prosecutors"}
n_pros = len(cases)
with open(courts_csv, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        c = {"place": r["place"], "nr": int(r["commission"]), "pn": num(r["protocol_nawrocki"]), "pt": num(r["protocol_trzaskowski"]),
             "fn": num(r["found_nawrocki"]), "ft": num(r["found_trzaskowski"]), "list": "courts"}
        cases[("court", r["place"], c["nr"])] = c

S = {p: pd.read_csv(root / "_derived" / f"pl2025_{p}_far6.csv.gz").set_index("id") for p in ("named", "plain")}
rows, seen_ids = [], {}
for key, c in cases.items():
    hit = find(c["place"], c["nr"], c["pn"], c["pt"])
    c["sort"] = sort_case(c["pn"], c["pt"], c["fn"], c["ft"])
    c["id"] = None if hit is None else hit["id"]
    if hit is not None:
        c["file_n"], c["file_t"] = int(hit.N), int(hit["T"])
        c["file_as_reported"] = None if c["pn"] is None else bool(c["file_n"] == c["pn"] and c["file_t"] == c["pt"])
        for p in S:
            if c["id"] in S[p].index:
                s = S[p].loc[c["id"]]
                c[p] = {"z": round(float(s.z), 2), "seen": bool(s.seen), "far": bool(s.far), "exchange_fits": bool(s.far and s.exfit)}
        if c["list"] == "courts" and c["id"] in seen_ids:      # the prosecutors' table wins
            c["also_in_prosecutors"] = True
            c["agrees"] = seen_ids[c["id"]] == c["sort"]
        elif c["list"] == "prosecutors":
            seen_ids[c["id"]] = c["sort"]
    rows.append(c)

uniq = [c for c in rows if not c.get("also_in_prosecutors")]


def tally(p, cs):
    t = {}
    for kind in ("swap", "part moved", "small difference", "clean", "no numbers"):
        d = [c for c in cs if c["sort"] == kind]
        sc = [c for c in d if p in c]
        t[kind] = {"cases": len(d), "found_in_file_and_scored": len(sc), "can_be_seen": sum(c[p]["seen"] for c in sc),
                   "marked": sum(c[p]["far"] for c in sc), "marked_where_seen": sum(c[p]["far"] and c[p]["seen"] for c in sc),
                   "sorted_as_exchange": sum(c[p]["exchange_fits"] for c in sc)}
    marked = [c for c in cs if p in c and c[p]["far"]]
    wrong = [c for c in marked if c["sort"] in ("swap", "part moved")]
    t["marked_and_inspected"] = {"commissions": len(marked), "had_something_wrong": len(wrong), "swap": sum(c["sort"] == "swap" for c in marked),
                                 "part_moved": sum(c["sort"] == "part moved" for c in marked), "small_or_clean": len(marked) - len(wrong)}
    return t


out = {"prosecutors_rows": n_pros, "court_rows": len(rows) - n_pros, "court_rows_also_in_prosecutors": sum(bool(c.get("also_in_prosecutors")) for c in rows),
       "court_rows_that_disagree": [f'{c["place"]} {c["nr"]}' for c in rows if c.get("agrees") is False],
       "not_found_in_file": [f'{c["place"]} {c["nr"]}' for c in rows if c["id"] is None],
       "file_no_longer_as_reported": [f'{c["place"]} {c["nr"]}' for c in rows if c.get("file_as_reported") is False],
       "all_marks_in_file": {p: int(S[p].far.sum()) for p in S}, "marks_sorted_as_exchange_in_file": {p: int((S[p].far & S[p].exfit).sum()) for p in S},
       "named": tally("named", uniq), "plain": tally("plain", uniq),
       "swaps": [{k: c.get(k) for k in ("place", "nr", "list", "pn", "pt", "fn", "ft", "named", "plain")} for c in uniq if c["sort"] == "swap"],
       "part_moved": [{k: c.get(k) for k in ("place", "nr", "list", "pn", "pt", "fn", "ft", "named")} for c in uniq if c["sort"] == "part moved"]}
Path(out_path).write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps({k: v for k, v in out.items() if k not in ("swaps", "part_moved")}, indent=1, ensure_ascii=False))
