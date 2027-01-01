"""Alberta, provincial general election of 12 March 2001, the Chief Electoral Officer's "Report of the Chief Electoral Officer on the 2001 General Election"
(2001PGErpt.pdf, 473 pages, https://www.elections.ab.ca/uploads/2001PGErpt.pdf), read as text with poppler's `pdftotext -layout` (called once with a fixed argument
list on the file's path, as ca_nl_pdf.py does; nothing is run from the PDF). arg: the data folder's name; so far ca-prov-2001-03-12.
Layout: from about page 55, for each of the 83 electoral divisions one "Statement of Official Results - March 12, 2001" table, headed "Electoral Division of <name>"
(two pages say "Electoral Division <name>", no "of"), repeated on each page of the division's table. The header gives the candidates (names over several lines), a line of
party labels (PC, LIB, NDP, AG, SC, AFP, CP, IND) and the columns POLL NUMBER | NAME OF POLL | NAMES ON LIST | one count per candidate | V S D R | % VOTER TURNOUT.
Rows: one per polling station (the number is a number, "1A", or several joined by slashes for stations counted together); the name may wrap onto a second line (ignored; where the
name wraps over the figures, the line above the figures holds the number and the first part of the name and the two are joined);
the last rows of a division are its advance polls ("Advance", "Advance - <town>"), "Mobile - <place>" polls and one "Special Ballot" row, all with NAMES ON LIST 0; then a row TOTAL
(the publisher's own figure the reader adds up against). The turnout % is left empty on some rows. The text layer is the report's own (the map pages in between have none).
Poll (rule 1) = a row that starts with a poll number and ends in the figures NAMES ON LIST, one count per candidate, V, S, D, R (read from the right, so a name with a figure in it is
safe), with or without the turnout %. Poll id = division | number | first line of the name (checked unique). Dropped: header lines, TOTAL rows, the pages that are not results tables
(maps, summaries, cost tables). Counted in facts.
Options (kind races): one column per party label; candidates labelled IND, and any label two candidates of one division share, are summed in "other candidates"; NaN where the
division had no such candidate. The label of each column is its position among the labels over the columns, left to right (checked: the number of labels equals the number of
candidates for every division, and every division's polls add up to its TOTAL row in every column). Not options: V (valid, the sum of the candidates), S, D, R.
Style = municipality = electoral division (no smaller area is published). Type of poll (grp): "advance" (name starts "Advance"), "mobile" (starts "Mobile -"), "special ballot",
otherwise "election day". Kind races. ref None.
Blank cells: a poll row with fewer figures than the division's layout needs is not read as a poll; they are counted in facts (none expected).
Totals: (1) every division's polls added up against its TOTAL row (names on list, every candidate column, V, S, D, R); (2) the provincial party totals of all polls against the
report's own "Candidate Summary of Results - Monday, March 12, 2001" (page 37 of the PDF: 1,013,152 valid ballots), typed in below from that page; (3) the provincial V + D + R
against the report's "Comparative Statistics" row for 2001 (valid 1,013,152, rejected/declined 2,692, names on list 1,922,721).
turnout: registered = NAMES ON LIST (0 on advance, mobile and special ballot rows = no list of its own: NaN); voters = V + D + R (the TOTAL row's own turnout %, 54.8 for a
division of 22,099 names, 12,067 + 9 + 29 = 12,105 -> 54.8 matches V + D + R; spoiled S are not cast)."""
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

FILES = {"ca-prov-2001-03-12": ("2001PGErpt.pdf", "Alberta, provincial general election, 12 Mar 2001, by poll")}
LABELS = {"PC", "LIB", "NDP", "AG", "IND", "SC", "AFP", "CP"}
NO_PARTY = ("IND",)
OTHER = "other candidates"
NUM = re.compile(r"^[\d,]+(\.\d+)?$")
HEAD = re.compile(r"Electoral Division (?:of )?([^\n]+?)\s*\n\s*Statement of Official Results")
# the report's own provincial figures (Candidate Summary of Results, 2001; Comparative Statistics)
OFFICIAL = {"AFP": 8851, "AG": 2850, "LIB": 276854, "NDP": 81339, "SC": 5361, "CP": 117, "PC": 627252, "IND": 10528}
OFFICIAL_V, OFFICIAL_REJ, OFFICIAL_NAMES = 1013152, 2692, 1922721


def _int(x):
    return int(x.replace(",", ""))


def read(root, arg="ca-prov-2001-03-12"):
    arg = arg or "ca-prov-2001-03-12"
    fname, what = FILES[arg]
    pdf = Path(root) / arg / fname
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = text.split("\f")
    divs = {}
    for pg in pages:
        m = HEAD.search(pg)
        if not m:
            continue
        name = m.group(1).strip()
        D = divs.setdefault(name, {"labels": None, "rows": [], "total": None})
        labs, started, pending = [], False, None
        for ln in pg.split("\n"):
            s = ln.split()
            if not s:
                continue
            if s[0] == "TOTAL" and sum(bool(NUM.match(x)) for x in s) >= 6:
                D["total"] = ln; continue
            if pending and all(NUM.match(x) for x in s) and len(s) >= 6:
                D["rows"].append(pending + "  " + ln.strip()); pending = None; continue
            pending = None
            if re.match(r"^\d", s[0]) and sum(bool(NUM.match(x)) for x in s) >= 2:
                started = True; D["rows"].append(ln); continue
            if started and re.match(r"^\d[\dA-Za-z/]*$", s[0]) and len(s) > 1 and sum(bool(NUM.match(x)) for x in s) == 1:
                pending = ln       # a row whose name wraps over the figures: number and first part of the name above, the figures on the next line
                continue
            if not started:
                for mm in re.finditer(r"\b[A-Z]{2,3}\b", ln):
                    if mm.group() in LABELS:
                        labs.append((mm.start() + len(mm.group()) / 2, mm.group()))
        labs = [l for _, l in sorted(labs)]
        if D["labels"] is None:
            D["labels"] = labs
        assert D["labels"] == labs, (name, D["labels"], labs)
    assert len(divs) == 83, len(divs)
    ids, style, grp, rows, regd, vot = [], [], [], [], [], []
    order, shared, by_label = [], set(), Counter()
    rows_seen = short = nthird = n_ind = n_cand = 0; diffs = []; divs_equal = 0; sumV = sumRD = sumNames = 0
    for dname, D in divs.items():
        labs = D["labels"]; k = len(labs); n = 1 + k + 4
        cols = [OTHER if lab in NO_PARTY or labs.count(lab) > 1 else lab for lab in labs]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labs if lab not in NO_PARTY and labs.count(lab) > 1}
        n_cand += k; n_ind += sum(lab in NO_PARTY for lab in labs)
        own = np.zeros(n); seen = set()
        for ln in D["rows"]:
            rows_seen += 1
            s = ln.split(); nums = []
            while len(s) > 1 and NUM.match(s[-1]):
                nums.append(s.pop())
            nums = nums[::-1]
            if nums and "." in nums[-1]:
                nums = nums[:-1]
            if len(nums) < n:
                short += 1; continue
            fig = [_int(x) for x in nums[-n:]]
            num = s[0]; nm = re.sub(r"\s+", " ", " ".join(s[1:] + nums[:-n])).strip()
            pid = f"{dname}|{num}|{nm}"
            assert pid not in seen, pid
            seen.add(pid)
            d = {}
            for c, lab, x in zip(cols, labs, fig[1:1 + k]):
                d[c] = d.get(c, 0) + x; by_label[lab] += x
            own += fig
            ids.append(pid); style.append(dname); rows.append(d)
            low = nm.lower()
            grp.append("advance" if low.startswith("advance") else "mobile" if low.startswith("mobile -") else "special ballot" if low.startswith("special ballot") else "election day")
            v, sp, dec, rej = fig[1 + k:]
            regd.append(float(fig[0])); vot.append(float(v + dec + rej))
            sumV += v; sumRD += dec + rej; sumNames += fig[0]
        tn = [_int(x) for x in D["total"].split()[1:] if NUM.match(x) and "." not in x][:n]
        if len(tn) == n and (own == np.array(tn, float)).all():
            divs_equal += 1
        else:
            diffs.append((dname, [int(x) for x in own - np.array(tn if len(tn) == n else [0] * n, float)]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    N = len(ids); V = np.full((N, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    off = {k_: (int(by_label[k_]), v_, int(by_label[k_]) - v_) for k_, v_ in OFFICIAL.items()}
    facts = {"rows_in_file (poll-like rows read)": rows_seen, "rows_with_fewer_figures_than_the_layout_needs (not read)": short, "polls": N, "divisions": len(divs),
             "divisions_where_polls_sum_to_the_division's_TOTAL_row (all columns)": f"{divs_equal} of {len(divs)}",
             "divisions_differing (division, polls minus total)": diffs,
             "candidates": n_cand, "other_candidates": f"{n_ind} candidates labelled {' or '.join(NO_PARTY)}; party labels shared by two candidates of a division: {sorted(shared)}",
             "valid_votes_in_polls": int(sumV), "official_valid_votes": OFFICIAL_V, "polls_minus_official_valid": int(sumV) - OFFICIAL_V,
             "declined_plus_rejected_in_polls": int(sumRD), "official_rejected_declined": OFFICIAL_REJ,
             "names_on_list_in_polls": int(sumNames), "official_names_on_list": OFFICIAL_NAMES,
             "provincial_party_totals (label: polls, official, difference)": off,
             "types_of_poll": dict(Counter(grp)),
             "official": "each division's own TOTAL row, and the report's provincial party totals and comparative statistics (page 37), typed in above"}
    rg = np.array(regd, float); rg[rg <= 0] = np.nan
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": rg, "voters": np.array(vot, float)}}
