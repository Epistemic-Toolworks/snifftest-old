"""Halifax Regional Municipality, Nova Scotia, municipal election of 20 October 2012, "Municipal Elections Result Recap ... Official Results" for Mayor (mayor.pdf) and Councillor (council.pdf),
39 pages each, read as text with poppler's `pdftotext -layout` (one call per file with a fixed argument list on the file's path; nothing is run from the PDF). Folder: ca-ns-halifax-2012-10-20
(https://www.halifax.ca/city-hall/elections/about-elections/past-election-results, links "Mayor" and "Councillors" beside "Oct. 20, 2012: Regular election"). arg: "councillor" (default; 16 districts,
one seat each, candidates differ by district) or "mayor" (the same candidates in all 16 districts, kind lists).
Layout: per district, a heading "District NN NAME", a header (Poll, Table, Rejected Ballots, Eligible Voters, Total Votes, % Turnout, then one column per candidate, surname first, the first name on
the next line); then one row per table: poll code and name (printed on the poll's first table only), table number, rejected ballots, eligible voters, total votes (valid + rejected), % turnout, the
candidates' counts. The district's advance poll is one row coded "NNAPE ... ADVANCE POLL ELECTR(onic)" with no eligible voters and no % (a single row for the whole district). Then a "Total" row (the
candidates' district totals) and a "District Totals" row (valid votes, rejected, eligible, total votes, % turnout, each candidate's %). The file carries the pages in several parts per district.
Rows (rule 1): one row per printed table row (poll code | table number); the advance-poll row is one row per district, type "advance (electronic)"; every other row election day.
Options (rule 2): the candidates' surnames as printed in the header, prefixed with the district for councillors.
Totals: each district's rows added up against its "Total" row and, for valid votes, rejected and eligible, against its "District Totals" row.
"turnout": registered = Eligible Voters on the election-day rows only (NaN on the advance-poll row, which prints none); voters = the file's Total Votes (valid + rejected) on every row. Tables printed
with eligible voters and 0 votes and 0.00% are kept as the zeros the file prints (listed in facts)."""
import re
import subprocess
from pathlib import Path

import numpy as np

FOLDER = "ca-ns-halifax-2012-10-20"
FILES = {"mayor": "mayor.pdf", "councillor": "council.pdf"}
SUR = re.compile(r"[A-Z][A-Z'\-\.]*,")


def _txt(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\n")


def _num(s):
    return float(s.replace(",", ""))


def _parse(L):
    dists = {}
    d, cur_poll = None, None
    for li, l in enumerate(L):
        m = re.match(r"\s*District (\d\d) (\S.*?)\s*$", l)
        if m and "Totals" not in l:
            d = int(m.group(1)); dists.setdefault(d, dict(names=None, rows=[], tot=None, dt=None)); cur_poll = None
            continue
        if d is None:
            continue
        D = dists[d]
        if re.match(r"\s*Poll\s+Table\s+Rejected", l):
            if D["names"] is None:
                area = l.split("Turnout")[-1].split("%")[-1]
                names = []
                for tok in re.findall(r"\S+", area):
                    if SUR.fullmatch(tok):
                        names.append(tok[:-1])
                    elif re.fullmatch(r"[A-Z][A-Z'\-]{2,}", tok):      # a compound surname wrapped over two lines: the rest is the first all-capitals-and-comma word below
                        below = [x for ln in L[li + 1:li + 3] for x in re.findall(r"\S+", ln) if SUR.fullmatch(x) and x[:-1] not in [y[:-1] for y in re.findall(r"\S+", area)]]
                        names.append(tok + " " + below[0][:-1])
                D["names"] = names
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
            if len(rest) == n + 1:      # the advance-poll row: no eligible voters, no %
                elig, total, counts, pct = None, int(_num(rest[0])), [int(_num(x)) for x in rest[1:]], None
            else:
                assert len(rest) == n + 3 and rest[2].endswith("%"), (l, rest, n)
                elig, total, pct, counts = int(_num(rest[0])), int(_num(rest[1])), rest[2], [int(_num(x)) for x in rest[3:]]
            D["rows"].append(dict(code=cur_poll[0], name=cur_poll[1], tbl=int(tbl), rej=rej, elig=elig, total=total, counts=counts))
    return dists


def read(root, arg=None):
    arg = arg or "councillor"
    assert arg in FILES, arg
    dists = _parse(_txt(Path(root) / FOLDER / FILES[arg]))
    assert sorted(dists) == list(range(1, 17)), sorted(dists)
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
            typ = "advance (electronic)" if r["code"][2:] == "APE" else "election day"
            nm = [f"D{d:02d} {x}" for x in D["names"]] if arg == "councillor" else D["names"]
            for x in nm:
                if x not in order:
                    order.append(x)
            ids.append(f"D{d:02d}|{r['code']} {r['name']}|{r['tbl']}"); muni.append(f"D{d:02d}"); grp.append(typ)
            style.append("all" if arg == "mayor" else f"D{d:02d}")
            rowsV.append(dict(zip(nm, r["counts"])))
            T_reg.append(float(r["elig"]) if (typ == "election day" and r["elig"] is not None) else np.nan)
            T_vot.append(float(r["total"]))
            if r["total"] == 0 and r["elig"]:
                zero_rows.append((d, r["code"], r["tbl"]))
    assert len(set(ids)) == len(ids), [x for x in ids if ids.count(x) > 1][:5]
    if arg == "mayor":
        assert len({tuple(dists[d]["names"]) for d in dists}) == 1
    V = np.full((len(ids), len(order)), np.nan)
    for i, dct in enumerate(rowsV):
        for c, x in dct.items():
            V[i, order.index(c)] = x
    facts = {"file": arg, "districts_read": len(dists), "tables_read": len(ids), "options": len(order),
             "districts_whose_rows_equal_the_Total_row": f"{len(dists) - len(gaps)} of {len(dists)}",
             "differences_Total_row_minus_rows (district: per option)": gaps,
             "differences_rows_minus_District_Totals_row (district: valid, rejected, eligible, total votes)": dt_bad,
             "rows_whose_Total_Votes_differs_from_counts_plus_Rejected": bad_total,
             "rows_with_eligible_voters_and_0_votes_kept_as_printed (district, poll, table)": zero_rows,
             "types_of_poll": {t: grp.count(t) for t in set(grp)}, "valid_votes": int(np.nansum(V)),
             "rejected_total": int(sum(r["rej"] for D in dists.values() for r in D["rows"]))}
    return {"turnout": {"registered": np.array(T_reg, float), "voters": np.array(T_vot, float)}, "name": f"{FOLDER}-{arg}",
            "tested_on": f"Halifax, Nova Scotia, municipal election 20 October 2012, {arg}, by polling table",
            "kind": "lists" if arg == "mayor" else "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {arg: {"opts": order, "V": V, "ref": None}}, "facts": facts}
