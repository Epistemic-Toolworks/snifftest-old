"""Alberta, provincial general election of 22 November 2004, the Chief Electoral Officer's report (2004PGErpt.pdf, 443 pages), the "Statement of Official
Results" tables of pages 80 to about 440: one table per electoral division (83), one row per poll. Read as text with poppler's `pdftotext -layout` (called once with
a fixed argument list on the file's path, as ca_nl_pdf.py does; nothing is run from the PDF). arg: the data folder's name, ca-prov-2004-11-22.
Layout: a heading "Electoral Division of <name>" and "General Election Statement of Official Results - November 22, 2004" (repeated on every page of a division), a header of
the candidates' names (staggered over lines), "POLL NUMBER | NAME OF POLL | NAMES ON LIST | one column per candidate | V S D R | % VOTER TURNOUT", and under it a line with the
party label of each candidate (PC, NDP, IND ...) in the column order; then the rows: the poll number (a number, or text such as 5/6 where two polls were counted together), the poll's name, names on list, one count per candidate, V (valid),
S (spoiled), D (declined), R (rejected), turnout %. Advance, mobile and special-ballot rows are in the same table (names on list 0 and no turnout printed); the last row of a
division is TOTAL (publisher's own figure). Same options, ids and rules as ab_prov_old.py (the 2012 / 2015 workbooks of the same office).
Poll (rule 1) = a row that begins with a poll number and carries the right count of figures; poll id = division | number | name (checked unique). Dropped: TOTAL rows, headers,
footers, the page numbers, the map pages. Blank cell: none expected (each row's figures are read from the right: turnout if it has a decimal point, then V S D R, then one count per
candidate of the header, then names on list); a row with fewer figures than that is NOT guessed: it is dropped and counted in facts.
Options (kind races): one column per party label; IND and any label two candidates of a division share are summed in "other candidates"; NaN where a division had no such candidate. Not options:
V, S, D, R, turnout. Style = municipality = electoral division. Type of poll: "advance" / "mobile" / "special ballot" where the poll's own name starts that way, else "ordinary".
facts: each division's polls added up against its TOTAL row, and against the report's own "Summary of Results by Electoral Division" (pages 50-60: valid votes per candidate and names on list);
the provincial valid ballots (890,635) and names on list (2,001,287) of the report's "Comparative Statistics" (page 61).
turnout: registered = names on list (0 on advance / mobile / special rows: NaN), voters = V + D + R, as ab_prov_old.py."""
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

OTHER = "other candidates"
FILES = {"ca-prov-2004-11-22": ("2004PGErpt.pdf", "Alberta, provincial general election, 22 Nov 2004, by poll (Chief Electoral Officer's report)")}
OFFICIAL_VALID, OFFICIAL_LIST = 890635, 2001287
NUMTOK = re.compile(r"^\d[\d,]*$")
ROW = re.compile(r"^\s*(\d\S*)\s+(\S.*?)\s*$")


def n(t):
    return int(t.replace(",", ""))


def read(root, arg="ca-prov-2004-11-22"):
    arg = arg or "ca-prov-2004-11-22"
    fname, what = FILES[arg]
    text = subprocess.run(["pdftotext", "-layout", str(Path(root) / arg / fname), "-"], capture_output=True, text=True, check=True).stdout
    L = text.split("\n")
    divs, order = {}, []          # name -> dict(labels, rows, total)
    i, cur = 0, None
    bad = []
    while i < len(L):
        s = L[i]
        m = re.match(r"^\s*Electoral Division of (.+?)\s*$", s)
        if m and i + 1 < len(L) and "Statement of Official Results" in L[i + 1]:
            cur = m.group(1); i += 2
            # header: find the V S D R line, then the party-label line
            j = i
            while j < min(i + 12, len(L)) and not re.search(r"\bV\s+S\s+D\s+R\b", L[j]):
                j += 1
            if j < min(i + 12, len(L)):
                k = j + 1
                while not L[k].strip() or "TURNOUT" in L[k]:      # "TURNOUT" may sit on a later line of the header (a few divisions)
                    k += 1
                found = []                       # party labels with their horizontal position: the candidates' column order (a label may sit on a lower line)
                while L[k].strip():
                    for mm in re.finditer(r"CP\s*-\s*A|\S+", L[k]):
                        found.append((mm.start() + (mm.end() - mm.start()) / 2, "CPA" if mm.group(0).startswith("CP") else mm.group(0)))
                    k += 1
                lab = [t for _, t in sorted(found)]
                k -= 1
                d = divs.setdefault(cur, {"labels": None, "rows": [], "total": None, "n": 0})
                if d["labels"] is None:
                    d["labels"] = lab; order.append(cur)
                elif d["labels"] != lab:
                    bad.append((cur, "header differs on a later page"))
                i = k + 1
            continue
        if cur is not None and cur in divs and divs[cur]["labels"] is not None:
            d = divs[cur]; kk = len(d["labels"])
            mt = re.match(r"^\s*TOTAL\s+(.*)$", s)
            if mt:
                toks = mt.group(1).split()
                if toks and "." in toks[-1]:
                    toks = toks[:-1]
                if len(toks) == kk + 5 and all(NUMTOK.match(t) for t in toks):
                    d["total"] = [n(t) for t in toks]
                else:
                    bad.append((cur, "TOTAL row not read: " + s.strip()[:80]))
                cur = None
                continue
            mr = ROW.match(s)
            if mr and "Electoral Division" not in s:
                toks = mr.group(2).split()
                turn = None
                if toks and re.match(r"^\d+\.\d+$", toks[-1]):
                    turn = float(toks[-1]); toks = toks[:-1]
                need = kk + 5
                if len(toks) >= need + 1 and all(NUMTOK.match(t) for t in toks[-need:]):
                    nums = [n(t) for t in toks[-need:]]; name = " ".join(toks[:-need])
                    d["rows"].append((mr.group(1), name, nums, turn))
                elif len(toks) >= 2 and sum(bool(NUMTOK.match(t)) for t in toks) >= 3:
                    bad.append((cur, "row with too few figures dropped: " + s.strip()[:90]))
        i += 1
    # the report's own division summary (pages 50-60)
    summ = {}
    a = next(x for x, s in enumerate(L) if re.match(r"^\s*Summary of Results by Electoral Division\s*$", s) and "Valid" in "".join(L[x:x + 4]))
    b = next(x for x in range(a, len(L)) if L[x].startswith("Note: Percentage of voter turnout"))
    sc = None
    for s in L[a:b]:
        m = re.match(r"^(\d\d) (\S.*?)\s{2,}(\S.*?)\s{2,}([A-Z]{2,3}(?: - A)?)\s+([\d,]+)\s+[\d.]+%\s*$", s)
        if not m:        # the division's name runs into its first candidate with one space (the name is known from the poll tables)
            m = next((re.match(r"^(\d\d) (" + re.escape(dn_) + r") +(\S.*?)\s{2,}([A-Z]{2,3}(?: - A)?)\s+([\d,]+)\s+[\d.]+%\s*$", s) for dn_ in sorted(divs, key=len, reverse=True) if s[3:].startswith(dn_ + " ")), None)
        m2 = re.match(r"^\s{20,}(\S.*?)\s{2,}([A-Z]{2,3}(?: - A)?)\s+([\d,]+)\s+[\d.]+%\s*$", s)
        mt = re.match(r"^\s{30,}([\d,]+)\s+100\.0%\s+([\d,]+)\s+[\d.]+%\s*$", s)
        if m:
            sc = m.group(2).strip(); summ[sc] = {"cand": [(m.group(4).replace(" - A", "A"), n(m.group(5)))], "valid": None, "list": None}
        elif m2 and sc:
            summ[sc]["cand"].append((m2.group(2).replace(" - A", "A"), n(m2.group(3))))
        elif mt and sc:
            summ[sc]["valid"], summ[sc]["list"] = n(mt.group(1)), n(mt.group(2))
    ids, muni, grp, rows, regd, vot = [], [], [], [], [], []
    labels_all = []; shared = set(); by_label = Counter(); tot_eq = sub_eq = list_eq = 0; diffs = []; sum_diffs = []
    nraw = 0; tpe = Counter(); seen = set(); dup = 0
    for dn in order:
        d = divs[dn]; labs = d["labels"]; kk = len(labs)
        cols = [OTHER if lb == "IND" or labs.count(lb) > 1 else lb for lb in labs]
        shared |= {lb for lb in labs if lb != "IND" and labs.count(lb) > 1}
        own = np.zeros(kk + 5)
        for num, name, nums, turn in d["rows"]:
            pid = f"{dn}|{num}|{name}"
            if pid in seen:
                dup += 1; pid = f"{pid}|{dup}"
            seen.add(pid)
            names_on_list, cand, vsdr = nums[0], nums[1:1 + kk], nums[1 + kk:]
            # layout order: NAMES ON LIST, candidates, V S D R
            r = {}
            for c, lb, x in zip(cols, labs, cand):
                r[c] = r.get(c, 0) + x; by_label[lb] += x
            ids.append(pid); muni.append(dn); rows.append(r)
            low = name.lower()
            t = "advance" if low.startswith("advance") else "mobile" if low.startswith("mobile") else "special ballot" if low.startswith("special") else "ordinary"
            grp.append(t); tpe[t] += 1
            regd.append(float(names_on_list) if names_on_list > 0 else np.nan); vot.append(float(vsdr[0] + vsdr[2] + vsdr[3]))
            own += np.array(nums, float)
            nraw += 1
        if d["total"] is not None:
            same = bool((own == np.array(d["total"], float)).all()); tot_eq += same
            if not same:
                diffs.append((dn, [int(x) for x in own - np.array(d["total"], float)]))
        s = summ.get(dn)
        if s and s["valid"] is not None:
            cand_sums = [int(own[1 + q]) for q in range(kk)]
            ok = (own[1 + kk] == s["valid"]) and (own[0] == s["list"]) and sorted(cand_sums) == sorted(v for _, v in s["cand"])
            sub_eq += bool(ok)
            if not ok:
                sum_diffs.append((dn, int(own[1 + kk] - s["valid"]), int(own[0] - s["list"])))
        else:
            sum_diffs.append((dn, "no summary entry read"))
        labels_all += cols
    opts = []
    for c in labels_all:
        if c != OTHER and c not in opts:
            opts.append(c)
    if OTHER in labels_all:
        opts.append(OTHER)
    nn = len(ids); V = np.full((nn, len(opts)), np.nan)
    for q, dct in enumerate(rows):
        for c, x in dct.items():
            V[q, opts.index(c)] = x
    tot_valid = sum(row[2][1 + len(divs[dn]["labels"])] for dn in order for row in divs[dn]["rows"])
    tot_list = sum(row[2][0] for dn in order for row in divs[dn]["rows"])
    facts = {"divisions": len(order), "polls": nn, "types_of_poll": dict(tpe), "rows_with_too_few_figures_or_other_problems": bad,
             "polls_with_a_repeated_id_(suffix added)": dup,
             "divisions_where_polls_sum_to_the_TOTAL_row (every column)": f"{tot_eq} of {len(order)}", "divisions_differing_from_TOTAL_row": diffs,
             "divisions_where_polls_agree_with_the_report's_Summary_of_Results (valid, names on list, each candidate's votes)": f"{sub_eq} of {len(order)}",
             "divisions_differing_from_summary": sum_diffs, "summary_entries_read": len(summ),
             "valid_votes_sum_of_polls": tot_valid, "valid_votes_official_report_p61": OFFICIAL_VALID,
             "names_on_list_sum_of_polls": tot_list, "names_on_list_official_report_p61": OFFICIAL_LIST,
             "party_label_totals_from_polls": {k: int(v) for k, v in by_label.items()},
             "other_candidates": f"labels shared by two candidates of a division: {sorted(shared)}; IND summed in '{OTHER}'",
             "blank_cells": "none expected; rows with too few figures are listed above"}
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": np.array(regd, float), "voters": np.array(vot, float)}}
