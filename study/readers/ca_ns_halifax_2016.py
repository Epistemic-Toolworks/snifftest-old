"""Halifax Regional Municipality, Nova Scotia, municipal election of 15 October 2016, "Results Summary for All Matters as Voted Upon for the 2016 Municipal and School Board Elections"
(one 82-page PDF, posted 20 October 2016), read as text with poppler's `pdftotext -layout` (one call with a fixed argument list on the file's path; nothing is run from the PDF).
Folder: ca-ns-halifax-2016-10-15 (https://www.halifax.ca/city-hall/elections/about-elections/past-election-results, link "Oct. 15, 2016: Regular election"). Only the Mayor and the Councillor
tables are read here (not the school board, African Nova Scotian member or CSAP tables). arg: "councillor" (default; districts with a contest, one seat each, candidates differ by district;
districts 3, 4, 15 and 16 were acclaimed and have no counts) or "mayor" (two candidates, all 16 districts, kind lists).
Layout: pages 1-2 are the summary (per district: candidates' full names, Rejected, Total Votes Cast, Elector Count). Then, per district, one page for Mayor and one for Councillor (then school
board pages): Location, Full Poll Table Name (poll code and the surname range of the table, e.g. "0102 A-K"), Active Electors, the candidates' counts, Rejected, Participation %; the last row of
a table has no name: the district's totals. Poll rows: "ADV1" (location "E-Vote", the internet vote, Active Electors = the district's list), "ADV2 0105,0107" and "ADV3 ..." (advance polls serving several polling divisions).
Rows (rule 1): one row per printed table row with a name (poll code | label). Options (rule 2): the candidates in the table's column order; "Rejected" is not an option (it is kept in facts and in "turnout").
Totals: for each district, the sum of the rows against the district's own totals row, per candidate and for Rejected, and that totals row against pages 1-2's summary.
"turnout": registered = Active Electors on election-day tables only (NaN on advance and e-vote rows: the e-vote row repeats the whole district's list, the advance rows serve several divisions);
voters = valid votes + Rejected on the same rows (Rejected includes ballots cast but not counted, per the file's own note 1). The file prints no separate ballots-cast figure."""
import re
import subprocess
from pathlib import Path

import numpy as np

FOLDER = "ca-ns-halifax-2016-10-15"
FILE = "regular_election.pdf"
HY = "‐"


def _txt(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\n")


def _int(s):
    return int(s.replace(",", ""))


def _summary(L):
    out = {}
    for i, l in enumerate(L):
        m = re.match(r"\s*(Mayor|District (\d+))\s{2,}(.*?)\s{2,}Rejected\s+Total Votes Cast", l)
        if m:
            key = 0 if m.group(1) == "Mayor" else int(m.group(2))
            names = [x.strip() for x in re.split(r"\s{2,}", m.group(3).strip()) if x.strip()]
            nums = [_int(x) for x in re.findall(r"\d[\d,]*(?=\s|$)", re.sub(r"\d+\.\d+%", "", L[i + 1]))]
            n = len(names)
            assert len(nums) == n + 3, (l, nums)
            out[key] = dict(names=names, counts=nums[:n], rej=nums[n], cast=nums[n + 1], elec=nums[n + 2])
    return out


def read(root, arg=None):
    arg = arg or "councillor"
    assert arg in ("mayor", "councillor"), arg
    L = _txt(Path(root) / FOLDER / FILE)
    summ = _summary(L[:120])
    want = "Mayor" if arg == "mayor" else "Councillor"
    tables = {}          # district -> dict(names, rows, tot)
    dist, kind, names, cur = None, None, None, None
    for l in L:
        m = re.match(r"\s*DISTRICT (\d+):", l, re.I)
        if m:
            dist, kind, names, cur = int(m.group(1)), None, None, None
            continue
        if re.match(r"\s*(Mayor|Councillor)\s*$", l) and dist is not None and names is None:
            kind = l.strip(); continue
        m = re.match(r"\s*Location\s+.*?Active Electors\s+(.*?)\s{2,}Rejected\s+(?:Participation|Turnout) %", l)
        if m:
            if kind == want:
                names = [x.strip() for x in re.split(r"\s{2,}", m.group(1).strip())]
                cur = tables.setdefault(dist, dict(names=names, rows=[], tot=None))
                assert cur["names"] == names
            else:
                cur = None
            continue
        if cur is None:
            continue
        n = len(cur["names"])
        m = re.match(r"^(.*?)((?:\s+\d[\d,]*){%d})\s+(\d+\.\d+%%)\s*$" % (n + 2), l)
        if not m:
            m2 = re.match(r"^(\s*)((?:\s*\d[\d,]*){%d})\s+(\d+\.\d+%%)\s*$" % (n + 1), l)
            if not m2 or m2.group(1).strip() or len(m2.group(1)) < 20:
                continue
            nums = [None] + [_int(x) for x in m2.group(2).split()]    # a totals row that leaves the elector count blank
            left = ""; m = m2
        else:
            left = m.group(1); nums = [_int(x) for x in m.group(2).split()]
        elig, counts, rej = nums[0], nums[1:1 + n], nums[1 + n]
        pc = float(m.group(3)[:-1])
        parts = [p for p in re.split(r"\s{2,}", left.strip()) if p]
        if not left.strip():
            assert cur["tot"] is None
            cur["tot"] = dict(elig=elig, counts=counts, rej=rej, pct=pc)
            continue
        label = parts[-1].replace(HY, "-")
        loc = parts[0] if len(parts) > 1 else None
        cur["rows"].append(dict(code=label, loc=loc, elig=elig, counts=counts, rej=rej, pct=pc))
    # location is blank on the second and later rows of a building: the code alone identifies the row
    ids, muni, grp, style, rowsV, T_reg, T_vot, order = [], [], [], [], [], [], [], []
    gaps, rej_gaps, summ_bad, elig_gap, acclaimed = {}, {}, [], {}, []
    for d in sorted(tables):
        t = tables[d]
        assert t["tot"] is not None, d
        S = np.sum([r["counts"] for r in t["rows"]], axis=0)
        g = (np.array(t["tot"]["counts"]) - S).tolist()
        if any(g):
            gaps[d] = g
        rg = t["tot"]["rej"] - sum(r["rej"] for r in t["rows"])
        if rg:
            rej_gaps[d] = rg
        if arg == "councillor" and d in summ and summ[d]["counts"] != t["tot"]["counts"]:
            summ_bad.append(d)
        for r in t["rows"]:
            code = r["code"]
            typ = "e-vote" if code.startswith("ADV1") else ("advance" if code.startswith("ADV") else "election day")
            nm = [f"D{d:02d} {x}" for x in t["names"]] if arg == "councillor" else t["names"]
            for x in nm:
                if x not in order:
                    order.append(x)
            ids.append(f"D{d:02d}|{code}"); muni.append(f"D{d:02d}"); grp.append(typ)
            style.append("all" if arg == "mayor" else f"D{d:02d}")
            rowsV.append(dict(zip(nm, r["counts"])))
            T_reg.append(float(r["elig"]) if typ == "election day" else np.nan)
            T_vot.append(float(sum(r["counts"]) + r["rej"]))
        elig_gap[d] = t["tot"]["elig"] - sum(r["elig"] for r in t["rows"] if not r["code"].startswith("ADV")) if t["tot"]["elig"] is not None else None
    if arg == "mayor":
        tt = np.sum([t["tot"]["counts"] for t in tables.values()], axis=0).tolist()
        if tt != summ[0]["counts"]:
            summ_bad.append(("citywide mayor: sum of 16 totals rows", tt, summ[0]["counts"]))
    assert len(set(ids)) == len(ids), [x for x in ids if ids.count(x) > 1][:5]
    V = np.full((len(ids), len(order)), np.nan)
    for i, dct in enumerate(rowsV):
        for c, x in dct.items():
            V[i, order.index(c)] = x
    facts = {"file": arg, "districts_read": len(tables), "tables_read": len(ids), "options": len(order),
             "districts_with_no_counts_acclaimed (councillor)": [d for d in range(1, 17) if d not in tables] if arg == "councillor" else [],
             "districts_whose_rows_equal_the_district_totals_row": f"{len(tables) - len(gaps)} of {len(tables)}",
             "differences_totals_row_minus_rows (district: per option)": gaps,
             "rejected_differences_totals_row_minus_rows (district: figure)": rej_gaps,
             "totals_rows_equal_pages_1_2_summary": "all" if not summ_bad else f"differ in {summ_bad}",
             "rejected_total": int(sum(t["tot"]["rej"] for t in tables.values())),
             "types_of_poll": {t: grp.count(t) for t in set(grp)}, "valid_votes": int(np.nansum(V)),
             "eligible: totals row minus sum over election-day tables (district: figure)": elig_gap}
    return {"turnout": {"registered": np.array(T_reg, float), "voters": np.array(T_vot, float)}, "name": f"{FOLDER}-{arg}",
            "tested_on": f"Halifax, Nova Scotia, municipal election 15 October 2016, {arg}, by polling table",
            "kind": "lists" if arg == "mayor" else "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {arg: {"opts": order, "V": V, "ref": None}}, "facts": facts}
