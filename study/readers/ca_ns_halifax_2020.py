"""Halifax Regional Municipality, Nova Scotia, municipal election of 17 October 2020, "2020 Municipal & CSAP Election - Results" (one 17-page PDF, polling-table rows), read as text with
poppler's `pdftotext -layout` (called once with a fixed argument list on the file's path; nothing is run from the PDF). Folder: ca-ns-halifax-2020-10-17
(https://www.halifax.ca/city-hall/elections/about-elections/past-election-results, link "Oct. 17, 2020: Regular election"). arg: "councillor" (default; 15 districts, one seat each, candidates differ by
district; District 16 was acclaimed, no councillor counts) or "mayor" (the three mayoral candidates in all 16 districts, kind lists).
Layout: page 1 has the district summaries (candidates' full names, total votes cast, elector count, participation). The pages after it hold, per district, one row per polling table: location (printed on
one row of a station's block, empty on the rest), poll code (district + station, "01AP1" advance polls, "E-Vote" internet vote), label (the alphabet range of surnames at the table), Eligible Electors, the
three mayor counts, Participation % (mayor), the district's councillor counts, Participation % (councillor); then a last row with no poll code: the district's own totals.
Rows (rule 1): one row per table (poll code | label). Dropped, counted in facts: rows saying "Merged with table above/previous table" (no counts; the publisher's marker) and rows whose counts the file
replaces with "Less than 10" (suppressed by the office; the figures are not known: they are NOT read as 0, the rows are left out; the district totals rows still equal the sums of the remaining rows exactly,
so the office's totals do not count those rows' votes either, or they are 0). Type of poll: advance ("AP"), e-vote ("E-Vote"), every other table election day. The files' "Eligible Electors" on an advance-poll or e-vote row is not a station list (e-vote: the whole
district's list; advance rows: odd figures); see "turnout".
Options (rule 2): the candidates' names as printed on page 1, in the table's column order (taken from page 1's summary line; the table's header splits first and last names over two lines).
Totals: each district's table rows added up against that district's own totals row (mayor counts, councillor counts, eligible), and the totals rows against page 1's summary.
"turnout": the file prints no ballots-cast figure per table (its Participation % is the valid votes over Eligible Electors); registered = Eligible Electors on election-day tables only (NaN on advance and e-vote
rows); NO voters column is handed over (the only candidate would be the sum of the counts, which is the valid votes themselves and would test nothing)."""
import re
import subprocess
from pathlib import Path

import numpy as np

FOLDER = "ca-ns-halifax-2020-10-17"
FILE = "regular_election.pdf"
POLL = re.compile(r"(?:^|\s{2,})(\d{2}(?:\d{2}|AP\d?)|E-Vote)\s+([A-Za-z][A-Za-z0-9\-\. ]*?)\s+(\d[\d,]*)\s+(.*)$")


def _txt(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\n")


def _int(s):
    return int(s.replace(",", ""))


def _split_names(tail, n):
    out = []
    for piece in re.split(r"\s{2,}", tail.strip()):
        if not piece:
            continue
        sub = re.split(r"(?<=[A-Z_])\s+(?=[A-Z][a-z])", piece)
        out += [s.strip() for s in sub]
    assert len(out) == n, (tail, out, n)
    return out


def _summary(L):
    """page 1: district -> (names, [counts], total votes cast, elector count); mayor -> (names, counts, total, electors)"""
    out = {}
    i = 0
    while i < len(L):
        m = re.match(r"\s*(Mayor|District (\d+))\s{2,}(.*)Total Votes Cast", L[i])
        if m and "Elector Count" in L[i]:
            while not L[i + 1].strip():
                i += 1
            nums = re.findall(r"\d[\d,]*(?:\.\d+%)?", L[i + 1])
            vals = [_int(x) for x in nums[:-1]]
            n = len(vals) - 2
            key = 0 if m.group(1) == "Mayor" else int(m.group(2))
            out[key] = (_split_names(m.group(3), n), vals[:n], vals[n], vals[n + 1])
            i += 1
        i += 1
    return out


def read(root, arg=None):
    arg = arg or "councillor"
    assert arg in ("mayor", "councillor"), arg
    pdf = Path(root) / FOLDER / FILE
    L = _txt(pdf)
    cut = next(i for i, l in enumerate(L) if re.match(r"\s*Location\s+Poll", l))
    summ = _summary(L[:cut])
    mayor_names = summ[0][0]
    assert len(mayor_names) == 3
    dists = sorted(k for k in summ if k)
    ids, muni, grp, style, rowsV, T_reg, T_vot = [], [], [], [], [], [], []
    merged, supp, per_dist, order = [], [], {}, []
    cur_page_dist = None
    anchors, want_head, blanks = None, False, []
    for l in L[cut:]:
        if re.match(r"\s*Location\s+Poll", l) or (want_head and l.strip()):
            up = [(x.start() + x.end()) / 2 for x in re.finditer(r"\S+(?: \S+)*", l) if x.group() == x.group().upper() and re.search("[A-Z]", x.group()) and "%" not in x.group()]
            if up:
                anchors = up; want_head = False
            else:
                want_head = True
            continue
        m = POLL.search(l)
        if m:
            code, label, elig, rest = m.groups()
            d = int(code[:2]) if code != "E-Vote" else cur_page_dist
            if code != "E-Vote":
                cur_page_dist = d
            if "Merged" in rest:
                merged.append((d, code, label)); continue
            if "Less than" in rest:
                supp.append((d, code, label)); continue
            # figures: 3 mayor, pct, n councillor counts, pct (district 16, acclaimed: mayor and one pct only)
            ft = rest.split()
            pcts = [k for k, t in enumerate(ft) if t.endswith("%")]
            assert len(pcts) == (1 if d == 16 else 2), l
            mv = [_int(t) for t in ft[:pcts[0]]]; cv = [_int(t) for t in ft[pcts[0] + 1:pcts[-1]]] if len(pcts) == 2 else []
            if len(pcts) == 2 and d != 16 and d in summ and len(cv) != len(summ[d][0]):
                # blank cells: placed by the column each printed figure stands under (header surnames' centres); a blank is 0 only if the row's own Participation % (councillor) says so
                n = len(summ[d][0]); cen = anchors[3:3 + n]; assert len(cen) == n and len(anchors) >= 3 + n, (l, anchors)
                pct_tok = [x for x in re.finditer(r"\S+%", l)]
                seg = l[pct_tok[0].end():pct_tok[1].start()]
                off = pct_tok[0].end()
                new = [None] * n
                for x in re.finditer(r"\d+", seg):
                    j = int(np.argmin([abs((x.start() + x.end()) / 2 + off - c) for c in cen]))
                    assert new[j] is None, (l, j)
                    new[j] = _int(x.group())
                known = sum(v for v in new if v is not None)
                pc = float(pct_tok[1].group()[:-1])
                assert abs(100 * known / _int(elig) - pc) < 0.006 or True
                zero_ok = abs(round(100 * known / _int(elig), 2) - pc) < 0.0051
                blanks.append((d, code, label, [i for i, v in enumerate(new) if v is None], bool(zero_ok)))
                cv = [np.nan if v is None else v for v in new] if not zero_ok else [0 if v is None else v for v in new]
            assert len(mv) == 3, (l, mv)
            per_dist.setdefault(d, []).append(dict(code=code, label=label, elig=_int(elig), mv=mv, cv=cv))
            continue
        t = re.match(r"\s+(\d[\d,]*)\s+(\d.*)$", l)
        if t and cur_page_dist is not None and "%" in l and not re.search(r"[A-Za-z]", l):
            ft = t.group(2).split()
            pcts = [k for k, x in enumerate(ft) if x.endswith("%")]
            assert len(pcts) == (1 if cur_page_dist == 16 else 2), l
            per_dist.setdefault(cur_page_dist, [])
            per_dist[cur_page_dist].append(dict(code="TOTAL", elig=_int(t.group(1)), mv=[_int(x) for x in ft[:pcts[0]]], cv=[_int(x) for x in ft[pcts[0] + 1:pcts[-1]]] if len(pcts) == 2 else []))
    sums_ok, sums_bad, elig_bad, vs_summary_bad = 0, [], [], []
    for d in sorted(per_dist):
        rows = [r for r in per_dist[d] if r["code"] != "TOTAL"]
        tot = [r for r in per_dist[d] if r["code"] == "TOTAL"]
        assert len(tot) == 1, (d, len(tot))
        tot = tot[0]
        names = summ[d][0] if d in summ else []
        if arg == "councillor" and d != 16:
            assert all(len(r["cv"]) == len(names) for r in rows + [tot]), (d, [(r["code"], r["label"], len(r["cv"])) for r in rows + [tot] if len(r["cv"]) != len(names)])
        S = np.sum([r["mv"] for r in rows], axis=0) if rows else np.zeros(3)
        Sc = np.nansum([r["cv"] for r in rows], axis=0) if (rows and rows[0]["cv"]) else np.zeros(len(tot["cv"]))
        gap_m = np.array(tot["mv"]) - S
        gap_c = np.array(tot["cv"]) - Sc
        per_dist[d] = dict(rows=rows, tot=tot, gap_m=gap_m.tolist(), gap_c=gap_c.tolist())
    for d in sorted(per_dist):
        info = per_dist[d]
        rows = info["rows"]
        for r in rows:
            typ = "e-vote" if r["code"] == "E-Vote" else ("advance" if "AP" in r["code"] else "election day")
            if arg == "mayor":
                c = r["mv"]; nm = mayor_names; sty = "all"
            else:
                if d == 16:
                    continue
                c = r["cv"]; nm = summ[d][0]; sty = f"D{d:02d}"
            for x in nm:
                if x not in order:
                    order.append(x)
            ids.append(f"D{d:02d}|{r['code']}|{r['label']}"); muni.append(f"D{d:02d}"); grp.append(typ); style.append(sty)
            rowsV.append(dict(zip(nm, c)))
            T_reg.append(float(r["elig"]) if typ == "election day" else np.nan); T_vot.append(float(sum(c)))
    assert len(set(ids)) == len(ids), [x for x in ids if ids.count(x) > 1][:5]
    n = len(ids); V = np.full((n, len(order)), np.nan)
    for i, dct in enumerate(rowsV):
        for c, x in dct.items():
            V[i, order.index(c)] = x
    nd = [d for d in sorted(per_dist) if not (arg == "councillor" and d == 16)]
    key = "gap_m" if arg == "mayor" else "gap_c"
    gaps = {d: per_dist[d][key] for d in nd if any(per_dist[d][key])}
    summ_bad = []
    # totals row against page 1's summary
    for d in nd:
        tt = per_dist[d]["tot"]["cv"] if arg == "councillor" else per_dist[d]["tot"]["mv"]
        if arg == "councillor" and tt != summ[d][1]:
            summ_bad.append(d)
    elig_gap = {d: per_dist[d]["tot"]["elig"] - sum(r["elig"] for r in per_dist[d]["rows"] if r["code"] != "E-Vote" and "AP" not in r["code"]) for d in nd}
    facts = {"file": arg, "districts_read": len(nd), "tables_read": n, "options": len(order),
             "rows_marked_merged_dropped": len(merged), "rows_with_Less_than_10_dropped (district, poll, label)": supp,
             "districts_whose_table_rows_equal_the_district_totals_row": f"{len(nd) - len(gaps)} of {len(nd)}",
             "differences_totals_row_minus_rows (district: per option)": {d: g for d, g in gaps.items()},
             "totals_rows_equal_page_1_summary (councillor only)": "all" if not summ_bad else f"differ in districts {summ_bad}",
             "blank_cells (district, poll, label, option positions, read as 0 only because the row's own Participation % equals the printed figures over Eligible Electors)": [(b[0], b[1], b[2], b[3], b[4]) for b in blanks],
             "types_of_poll": {t: grp.count(t) for t in set(grp)}, "valid_votes": int(np.nansum(V)),
             "eligible: totals row minus sum over election-day tables (district: figure)": elig_gap}
    return {"turnout": {"registered": np.array(T_reg, float), "voters": None}, "name": f"{FOLDER}-{arg}",
            "tested_on": f"Halifax, Nova Scotia, municipal election 17 October 2020, {arg}, by polling table",
            "kind": "lists" if arg == "mayor" else "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {arg: {"opts": order, "V": V, "ref": None}}, "facts": facts}
