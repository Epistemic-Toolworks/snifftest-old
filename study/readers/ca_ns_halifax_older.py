"""Halifax Regional Municipality, Nova Scotia, municipal elections of 18 October 2008 (folder ca-ns-halifax-2008-10-18) and 16 October 2004 (folder ca-ns-halifax-2004-10-16):
"Municipal Elections Result Recap ... Official Results" for Mayor (mayor.pdf) and Councillor (council.pdf), linked as "Mayor" and "Councillors" beside the date on
https://www.halifax.ca/city-hall/elections/about-elections/past-election-results, read as text with poppler's `pdftotext -layout` (one call, fixed argument list, on the file's path).
arg: "2008-councillor" (default), "2008-mayor", "2004-councillor", "2004-mayor". Same layout as the 2012 file (see ca_ns_halifax_2012.py, whose text reader and number reader are reused):
per district a header (Poll, Table, Rejected Ballots, Eligible Voters, Total Votes, % Turnout, one column per candidate), one row per table, an advance-poll row "NNAPE ELECTRONIC VOTING" with no eligible
voters and no % (2008; checked for 2004), a "Total" row and a "District Totals" row. New here: the header's candidate names are cut across two lines in places (e.g. a surname split after its ninth letter, or
"MCLAREN,Ro" over "ss"), so the names are rebuilt from the two header lines by column and the number of names is checked against the number of count columns in every row.
Rows: one row per printed table row (poll code | table number), advance-poll row one per district ("advance (electronic)", code APE), other advance-poll rows (codes AP1-AP4) "advance", others "election day". Options: surname as printed (rebuilt), prefixed with the district for
councillors. Totals: each district's rows against its "Total" row and, for valid votes, rejected, eligible and total votes, against its "District Totals" row.
"turnout": registered = Eligible Voters on election-day rows only (NaN where none is printed); voters = the file's Total Votes (valid + rejected) on every row. Tables with eligible voters and 0 votes are kept
as the zeros the file prints (listed in facts). The councillor file of 2008 prints 19 districts and says "Districts 5, 6 & 7 were acclaimed" and "District 15 was acclaimed"; the 2004 file prints 21 districts (16 and 21 are absent and nothing in the file says why)."""
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ca_ns_halifax_2012 as H12     # noqa: E402  (reused: _txt, _num)

FOLDERS = {"2008": "ca-ns-halifax-2008-10-18", "2004": "ca-ns-halifax-2004-10-16"}
DATES = {"2008": "18 October 2008", "2004": "16 October 2004"}
FILES = {"mayor": "mayor.pdf", "councillor": "council.pdf"}
_txt, _num = H12._txt, H12._num
CAND = re.compile(r"[A-Z][A-Z'\-\.]{2,}[^\s]*")


def _names(L, li):
    """Candidate names from the two header lines (line li and the next), by column."""
    l1, l2 = L[li], L[li + 1]
    k = l1.find("%")
    out = []
    for m in re.finditer(r"\S+", l1):
        if m.start() <= k:
            continue
        tok = m.group(0)
        if not re.match(r"[A-Z][A-Z'\-\.]{2,}", tok):
            continue                                    # a first name written beside the surname
        sur = re.match(r"[A-Z][A-Z'\-\.]*", tok).group(0).rstrip(".")
        if "," not in tok and not tok.endswith(".") and "," not in l1[m.end():m.end() + 1]:
            seg = l2[max(0, m.start() - 2): m.end() + 8]     # the surname runs on to the next line
            mm = re.match(r"\s*([A-Za-z'\-]*),", seg)
            if mm and mm.group(1):
                sur += mm.group(1)
        out.append(sur)
    return out


def _parse(L):
    dists, d, cur_poll = {}, None, None
    for li, l in enumerate(L):
        m = re.match(r"\s*District (\d\d) (\S.*?)\s*$", l)
        if m and "Totals" not in l and "acclaimed" not in l:
            d = int(m.group(1)); dists.setdefault(d, dict(names=None, rows=[], tot=None, dt=None)); cur_poll = None
            continue
        if d is None:
            continue
        D = dists[d]
        if re.match(r"\s*Poll\s+Table\s+Rejected", l):
            if D["names"] is None:
                D["names"] = _names(L, li)
            continue
        m = re.match(r"\s*Total\s+((?:\d[\d,]*\s*)+)$", l)
        if m:
            D["tot"] = [int(_num(x)) for x in m.group(1).split()]
            continue
        m = re.match(r"\s*District Totals:\s+([\d,\.]+)\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+(\d+\.\d+)%", l)
        if m:
            D["dt"] = dict(valid=_num(m.group(1)), rej=int(_num(m.group(2))), elig=int(_num(m.group(3))), total=int(_num(m.group(4))))
            continue
        m = re.match(r"^\s*(?:(\d{2}[0-9A-Z]{2,3})\s+(.+?)\s{2,})?(\d+)\s+(\d+)\s+(\d[\d,]*(?:\s+[\d,\.%]+)*)\s*$", l)
        if m and D["names"] is not None:
            if m.group(1):
                cur_poll = (m.group(1), m.group(2).strip())
            assert cur_poll is not None, l
            tbl, rej = m.group(3), int(m.group(4)); rest = m.group(5).split()
            n = len(D["names"])
            if len(rest) == n + 1:
                elig, total, counts = None, int(_num(rest[0])), [int(_num(x)) for x in rest[1:]]
            else:
                assert len(rest) == n + 3 and rest[2].endswith("%"), (d, l, rest, D["names"])
                elig, total, counts = int(_num(rest[0])), int(_num(rest[1])), [int(_num(x)) for x in rest[3:]]
            D["rows"].append(dict(code=cur_poll[0], name=cur_poll[1], tbl=int(tbl), rej=rej, elig=elig, total=total, counts=counts))
    return dists


def read(root, arg=None):
    arg = arg or "2008-councillor"
    yr, kind = arg.split("-")
    assert yr in FOLDERS and kind in FILES, arg
    FOLDER = FOLDERS[yr]
    dists = _parse(_txt(Path(root) / FOLDER / FILES[kind]))
    ids, muni, grp, style, rowsV, T_reg, T_vot, order = [], [], [], [], [], [], [], []
    gaps, dt_bad, zero_rows, bad_total = {}, {}, [], []
    for d in sorted(dists):
        D = dists[d]
        n = len(D["names"])
        assert D["tot"] is not None and D["dt"] is not None and len(D["tot"]) == n, (d, D["names"], D["tot"])
        S = np.sum([r["counts"] for r in D["rows"]], axis=0)
        g = (np.array(D["tot"]) - S).tolist()
        if any(g):
            gaps[d] = g
        dt = D["dt"]
        chk = dict(valid=int(sum(D["tot"])) - int(dt["valid"]), rej=sum(r["rej"] for r in D["rows"]) - dt["rej"],
                   elig=sum(r["elig"] for r in D["rows"] if r["elig"] is not None) - dt["elig"],
                   total=sum(r["total"] for r in D["rows"]) - dt["total"])
        if any(chk.values()):
            dt_bad[d] = chk
        for r in D["rows"]:
            if r["total"] != sum(r["counts"]) + r["rej"]:
                bad_total.append((d, r["code"], r["tbl"], r["total"], sum(r["counts"]) + r["rej"]))
            sfx = r["code"][2:]
            typ = "advance (electronic)" if sfx == "APE" else ("advance" if re.fullmatch(r"AP\d", sfx) else "election day")
            old_ed = sfx != "APE"          # registered kept as before: every row not coded APE (advance-poll rows AP1-AP4 included)
            nm = [f"D{d:02d} {x}" for x in D["names"]] if kind == "councillor" else D["names"]
            for x in nm:
                if x not in order:
                    order.append(x)
            ids.append(f"D{d:02d}|{r['code']} {r['name']}|{r['tbl']}"); muni.append(f"D{d:02d}"); grp.append(typ)
            style.append("all" if kind == "mayor" else f"D{d:02d}")
            rowsV.append(dict(zip(nm, r["counts"])))
            T_reg.append(float(r["elig"]) if (old_ed and r["elig"] is not None) else np.nan)
            T_vot.append(float(r["total"]))
            if r["total"] == 0 and r["elig"]:
                zero_rows.append((d, r["code"], r["tbl"]))
    assert len(set(ids)) == len(ids), [x for x in ids if ids.count(x) > 1][:5]
    if kind == "mayor":
        assert len({tuple(dists[d]["names"]) for d in dists}) == 1
    assert len(set(order)) == len(order)
    V = np.full((len(ids), len(order)), np.nan)
    for i, dct in enumerate(rowsV):
        for c, x in dct.items():
            V[i, order.index(c)] = x
    facts = {"file": arg, "districts_read": sorted(dists), "tables_read": len(ids), "options": len(order),
             "districts_whose_rows_equal_the_Total_row": f"{len(dists) - len(gaps)} of {len(dists)}",
             "differences_Total_row_minus_rows (district: per option)": gaps,
             "differences_rows_minus_District_Totals_row (district: valid, rejected, eligible, total votes)": dt_bad,
             "rows_whose_Total_Votes_differs_from_counts_plus_Rejected": bad_total,
             "rows_with_eligible_voters_and_0_votes_kept_as_printed (district, poll, table)": zero_rows,
             "types_of_poll": {t: grp.count(t) for t in set(grp)}, "valid_votes": int(np.nansum(V)),
             "rejected_total": int(sum(r["rej"] for D in dists.values() for r in D["rows"])),
             "names_by_district": {d: dists[d]["names"] for d in sorted(dists)}}
    return {"turnout": {"registered": np.array(T_reg, float), "voters": np.array(T_vot, float)}, "name": f"{FOLDER}-{kind}",
            "tested_on": f"Halifax, Nova Scotia, municipal election {DATES[yr]}, {kind}, by polling table",
            "kind": "lists" if kind == "mayor" else "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {kind: {"opts": order, "V": V, "ref": None}}, "facts": facts}
