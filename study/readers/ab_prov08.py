"""Alberta, provincial general election of 3 March 2008, Chief Electoral Officer's report "2008PGErpt.pdf" (595 pages; the poll-by-poll "Statements of Official Results",
pages 169 to 575 of its own numbering), read as text with poppler's `pdftotext -layout` (called once with a fixed argument list on the file's path, as ca_nl_pdf.py does;
nothing is run from the PDF). arg: the data folder's name, ca-prov-2008-03-03.
Layout: per electoral division (83) one table over two or three pages, each page headed "Electoral Division of <name>" / "General Election Statement of Official Results - March 3,
2008" and the same column heading: POLL NUMBER | NAME OF POLL | NAMES ON LIST | one column per candidate (name over party label, the label on the last heading line) | V S D R |
% VOTER TURNOUT. One row per poll: its number, name, then the figures. Advance, mobile and special ballot polls are rows of the same table with NAMES ON LIST and turnout
left blank. Last row of the division: TOTAL (names on list, a count per candidate, V S D R, turnout), the publisher's own figure the reader adds up against. Pages in between
carry maps and a title page "01 DUNVEGAN-CENTRAL PEACE" (the title page is not a poll: it has no figures).
Kind races. Style = municipality = electoral division (no smaller area is published). Type of poll = "all" (the type is only readable in the poll's name; the reader does not parse names).
Poll (rule 1) = a row with a poll number, a name and the figures of the division's columns; id = division | poll number | name. Dropped: the TOTAL rows, headings, legends, maps,
and the title pages (counted in facts).
Options: one column per party label (the line under the candidates' names, split at two or more spaces: "CP - A" is one label); candidates labelled IND and any label two
candidates of one division share are summed in "other candidates"; NaN where a division had no such candidate. Order = first appearance, division 1 onwards. Not options: V, S, D, R.
Reading a row: the numbers at the end of the line, a decimal figure last = turnout (left off on advance rows), then V S D R, then one count per candidate, then NAMES ON LIST if
one figure is left over. A poll name that ends in a number ("CANYON MEADOWS 1") would add one more figure: the first figure left over is names on list when a turnout figure is printed, otherwise part of the name (V must equal the sum of the candidates in either case; counted in facts).
Blank cells: the file prints a 0 in every candidate cell; a blank NAMES ON LIST (advance, mobile, special ballot) is NaN, a printed 0 stays 0 (the "REMOTE" polls).
turnout: registered = NAMES ON LIST, voters = V + D + R (the report's note says the turnout percentage includes rejected and declined ballots; spoiled ballots are not cast).
facts: per division, polls added up against its TOTAL row (every candidate, V, S, D, R, names on list); provincial totals by party label against the report's own "Candidate Summary
of Results" table (page 142), division valid votes against its "Summary of Results by Electoral Division" (pages 143 to 153)."""
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

OTHER = "other candidates"
NO_PARTY = ("IND",)
FILES = {"ca-prov-2008-03-03": ("2008PGErpt.pdf", "Alberta, provincial general election, 3 Mar 2008, by poll (Chief Electoral Officer's report)")}
ROW = re.compile(r"^\s*(\d+[A-Za-z]?(?:/\d+[A-Za-z]?)*)\s+(\S.*?)\s*$")
NUMT = re.compile(r"^\d[\d,]*(\.\d+)?$")
# the report's own provincial figures by party label (Candidate Summary of Results, page 142), read from the text below; labels as in the division tables
PARTY_NAME = {"Alberta Greens": "AG", "Alberta Party": "AP", "Communist Party - Alberta": "CP - A", "Alberta Liberal Party": "LIB",
              "Alberta New Democratic Party": "NDP", "Alberta Social Credit Party": "SC", "Separation Party of Alberta": "SPA",
              "Wildrose Alliance Party": "WAP", "Independent Candidates": "IND"}


def _tail(s):
    t = s.split(); k = len(t)
    while k and NUMT.match(t[k - 1]):
        k -= 1
    return " ".join(t[:k]), t[k:]


def _int(x):
    return int(x.replace(",", ""))


def read(root, arg="ca-prov-2008-03-03"):
    arg = arg or "ca-prov-2008-03-03"
    fname, what = FILES[arg]
    text = subprocess.run(["pdftotext", "-layout", str(Path(root) / arg / fname), "-"], capture_output=True, text=True, check=True).stdout
    # a page number stamp ("- 198 -") can share the line of a row: removed before reading
    L = [re.sub(r"^\s*-\s*\d+\s*-\s{2,}(?=\S)", "     ", l) for l in text.split("\n")]
    HDR = [i for i, l in enumerate(L) if "General Election Statement of Official Results" in l]
    divs = {}; order_div = []
    for n, h in enumerate(HDR):
        end = HDR[n + 1] if n + 1 < len(HDR) else len(L)
        dn = None
        for j in range(h - 1, max(h - 4, 0), -1):
            m = re.search(r"Electoral Division of (.+?)\s*$", L[j])
            if m:
                dn = re.sub(r"\s+", " ", m.group(1)).strip(); break
        assert dn, h
        seg = L[h + 1:end]
        # the party line: the last non-blank line before the first row that has figures
        fr = next(i for i, l in enumerate(seg) if i > 2 and ROW.match(l) and _tail(ROW.match(l).group(2))[1] and len(_tail(ROW.match(l).group(2))[1]) >= 5)
        q = fr - 1
        while not seg[q].strip():
            q -= 1
        party = [x for x in re.split(r"\s{2,}", seg[q].strip()) if x]
        if dn not in divs:
            divs[dn] = {"party": party, "raw": [], "total": None}; order_div.append(dn)
        d = divs[dn]
        assert d["party"] == party, (dn, d["party"], party)
        for l in seg[fr:]:
            if re.match(r"^\s+TOTAL\s", l):
                d["total"] = _tail(l.split("TOTAL", 1)[1])[1]; break
            m = ROW.match(l)
            if m:
                d["raw"].append((m.group(1), m.group(2)))
    ids, style, rows, regd, vot = [], [], [], [], []
    order, shared, by_label = [], set(), Counter()
    k_issue = []; title_pages = 0; ambiguous = name_digit = 0; diffs = []; sums_ok = 0; seen = Counter()
    div_totals = {}
    for dn in order_div:
        d = divs[dn]; party = d["party"]; k = len(party)
        tot = d["total"]
        assert tot is not None and len(tot) == k + 6, (dn, k, tot)
        labels = party
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        own = np.zeros(k + 4); own_list = 0
        for num, rest in d["raw"]:
            nm, t = _tail(rest)
            if len(t) < k + 4:
                title_pages += 1; continue          # the title page "01 DUNVEGAN-CENTRAL PEACE" has no figures
            turn = None
            if "." in t[-1]:
                turn = float(t[-1]); t = t[:-1]
            vals = [_int(x) for x in t]
            # candidates: which split of the figures (name digits, names on list, k counts, V S D R) has V equal to the sum of the counts
            ok = []
            for extra in range(0, len(vals) - (k + 4) + 1):
                body = vals[extra:]
                for lst in (0, 1):
                    if len(body) != k + 4 + lst:
                        continue
                    c = body[lst:lst + k]; V = body[lst + k]
                    if sum(c) == V:
                        ok.append((extra, lst))
            if not ok:
                k_issue.append((dn, num, nm, t)); continue
            if len(ok) > 1:
                ok.sort(key=lambda e: (-e[1] if turn is not None else e[1], e[0]))     # a row with a turnout figure has names on list; one without has none
                if turn is None:
                    ambiguous += 1      # a lone extra figure before the counts, no turnout printed: read as the end of the poll's name, not as names on list
            extra, lst = ok[0]
            name_digit += extra > 0
            nm = (nm + " " + " ".join(t[:extra])).strip() if extra else nm
            body = vals[extra:]
            reg = float(body[0]) if lst else np.nan
            c = body[lst:lst + k]; V, S, D, R = body[lst + k:lst + k + 4]
            name = re.sub(r"\s+", " ", nm).strip()
            pid = f"{dn}|{num}|{name}"
            seen[pid] += 1
            if seen[pid] > 1:
                pid += f"|{seen[pid]}"
            dct = {}
            for col, lab, x in zip(cols, labels, c):
                dct[col] = dct.get(col, 0) + x; by_label[lab] += x
            rows.append(dct); ids.append(pid); style.append(dn)
            regd.append(reg); vot.append(float(V + D + R))
            own += np.array(c + [V, S, D, R], float)
            if lst:
                own_list += reg
        tt = np.array([_int(x) for x in tot[1:k + 5]], float)
        div_totals[dn] = {"k": k, "total_row": [int(x) for x in tt], "total_list": _int(tot[0]), "polls_sum": [int(x) for x in own], "polls_list": int(own_list)}
        if not (own == tt).all() or own_list != _int(tot[0]):
            diffs.append((dn, [int(x) for x in own - tt], int(own_list - _int(tot[0]))))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    # the report's own tables
    summ = {}
    ci = next(i for i, l in enumerate(L) if "Candidate Summary of Results" in l and "General Election Results" in L[i + 1])
    for j in range(ci, ci + 30):
        m = re.match(r"^\s*(.+?)\s{2,}(\d+)\s+(\d+)\s+([\d,]+)\s+[\d.]+\s*$", L[j])
        if m and m.group(1) in PARTY_NAME:
            summ[PARTY_NAME[m.group(1)]] = _int(m.group(4))
        m = re.match(r"^\s+of Alberta\s+(\d+)\s+(\d+)\s+([\d,]+)\s+[\d.]+\s*$", L[j])
        if m:
            summ["PC"] = _int(m.group(3))
        m = re.match(r"^\s*TOTAL\s+(\d+)\s+(\d+)\s+([\d,]+)\s+100\.00", L[j])
        if m:
            summ["TOTAL"] = _int(m.group(3))
    # division summary: valid votes and names on list per division, in division order
    dsum = []
    for l in L:
        m = re.match(r"^\s+([\d,]+)\s+100\.0%\s+([\d,]+)\s+[\d.]+%\s*$", l)
        if m:
            dsum.append((_int(m.group(1)), _int(m.group(2))))
    dsum_ok = dsum_n = 0; dsum_bad = []
    for dn, (v_, l_) in zip(order_div, dsum):
        dsum_n += 1
        t = div_totals[dn]
        good = t["total_row"][t["k"]] == v_      # names on list differ on purpose: the summary pages use the post-polling-day list (the report says so)
        dsum_ok += good
        if not good:
            dsum_bad.append((dn, v_, l_, t["total_row"][t["k"]], t["total_list"]))
    prov = {k_: int(v) for k_, v in by_label.items()}
    prov_cmp = {k_: (prov.get(k_), summ.get(k_)) for k_ in list(summ) if k_ != "TOTAL"}
    facts = {"polls": n, "divisions": len(order_div), "pages_with_a_division_heading": len(HDR), "title_page_lines_dropped": title_pages,
             "rows_not_readable (kept out)": k_issue, "rows_without_turnout_and_one_extra_figure_read_as_part_of_the_name (names on list left blank)": ambiguous, "poll_names_ending_in_a_number": name_digit,
             "divisions_where_polls_sum_to_the_TOTAL_row (every candidate, V, S, D, R, names on list)": f"{len(order_div) - len(diffs)} of {len(order_div)}",
             "divisions_differing (division, polls minus total by column, names on list)": diffs,
             "valid_votes": int(np.nansum(V)), "provincial_totals_by_label_from_poll_rows": prov,
             "provincial_totals_in_the_report (page 142; label: (polls, report))": prov_cmp, "report_total_valid_votes": summ.get("TOTAL"),
             "division_summary_pages_match (valid votes; names on list are a different list there, by the report's own note)": f"{dsum_ok} of {dsum_n} (table rows read: {len(dsum)})", "division_summary_mismatch": dsum_bad,
             "shared_labels": sorted(shared), "official": "the TOTAL row of each division table; the Candidate Summary of Results; the Summary of Results by Electoral Division"}
    rg = np.array(regd, float)
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": ["all"] * n, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(vot, float)}}
