"""Newfoundland and Labrador, provincial general elections, Elections NL "General Election Report" (PDF, poll by poll results by electoral district), read as text with poppler's
`pdftotext -layout` (called once with a fixed argument list on the file's path, as us_wy.py does; nothing is run from the PDF). arg: the data folder's name; so far
ca-nl-2025-10-14 (2025-General-Election-Report.pdf, 430 pages, https://www.elections.gov.nl.ca/files/2025-General-Election-Report.pdf, the 52nd general election of 14 October 2025).
Layout: for each electoral district one section of tables headed "ELECTORAL DISTRICT OF <NAME>: OFFICIAL RESULTS" ("OFFICIAL JUDICIAL RECOUNT RESULTS" for Topsail - Paradise, the only
district whose tables are the court recount's), repeated on every page, then "Votes by Candidate" and a header of the candidates' surnames and first names (staggered over several
lines), a line with the party of each candidate that has one ("LIB", "NDP", "PC"; a candidate with none prints nothing), and one row per polling division: the poll number, its
description (a community and a building, often wrapped over two lines), one count per candidate in the header's order, "Rejected Ballots", "Total Votes Cast", and (not on advance polls)
"Final Voters List" and "Swear Ins and Updates to the Polls". After the polls come a row "Special Ballots" (a count per candidate, rejected, total, no description) and a row "TOTAL".
Kind races. Style = municipality = the electoral district (the descriptions name a community, but in the same cell as the building, not as a field).
Poll (rule 1) = one numbered polling division row, advance polls included (they have their own numbers at the end of the district's list), and the one "Special Ballots" row of each
district (type "special ballots"). Dropped: the "TOTAL" row of each district (the publisher's own figure the reader adds up against), the header lines, the page numbers and the
"SUMMARY OF POLLING DIVISIONS" / "RECAPITULATION OF VOTES" sections (boundary descriptions with elector counts, not results). Counted in facts. Poll id = district | poll number
(the special ballots row: district | special ballots); poll numbers are unique inside a district.
Options (rule 2): one column per party label ("LIB", "NDP", "PC"); candidates with no party printed are summed in "other candidates" (independents and non-affiliated; one candidate
ran in two districts and is counted in each); NaN where a district had no such candidate. Rejected ballots are not an option. A label is assigned to a candidate's column by the
horizontal position of the printed party text over the columns of numbers (nearest column); the assignment is checked against the publisher's provincial party totals (below).
Type of poll: "advance" where the poll's own text (description, including the line before it) says "ADVANCE" (ADVANCED POLL - ...); "special ballots" for the special ballots row;
otherwise "election day". Counts of each in facts, against the report's own "186 advance polls" and "1,665 polls".
Blank cells: a candidate count left empty would be read as 0 and counted in facts (none expected). The number of candidates of a table is the number of surnames in its header; each row's
trailing run of whole numbers is read from the right: the layout that makes candidates + rejected = total (with 0, 1 or 2 further numbers after the total); rows where none does are kept
with the layout the number of figures allows and counted in facts.
Totals: (1) each district's polls added up against that district's own TOTAL row (every candidate column, rejected, total votes cast); (2) the party totals of all polls against the
report's "Total votes" figures (PC 88,551; LIB 86,668; NDP 16,580; Independent 7,766 = the 199,565 votes recorded, page 21), the number of polls and of advance polls against the "Quick facts"."""
import re
import subprocess
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

OTHER = "other candidates"
FILES = {"ca-nl-2025-10-14": ("2025-General-Election-Report.pdf", "Newfoundland and Labrador, provincial general election, 14 October 2025, by polling division",
                              {"PC": 88551, "LIB": 86668, "NDP": 16580, "other candidates": 7766}, 199565, 186, 1665)}
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?![\w.])")
HEAD = re.compile(r"ELECTORAL DISTRICT OF (.+?): OFFICIAL (?:JUDICIAL RECOUNT )?RESULTS")


def _run(line):
    """maximal trailing run of whole numbers: [(value, start, end)]; a printed "n/a" counts as the number 0 (it only occurs in the last column, swear-ins)"""
    line = re.sub(r"\bn/a\b", "  0", line, flags=re.I)
    toks = [(m.group(), m.start(), m.end()) for m in NUM.finditer(line)]
    out = []; pos = len(line.rstrip())
    for t, s, e in reversed(toks):
        if e == pos or line[e:pos].strip() == "":
            out.append((int(t.replace(",", "")), s, e)); pos = s
        else:
            break
    return out[::-1]


def _split(run, kc):
    """-> (offset s, extra e) with candidates run[s:s+kc], rejected, total; or None"""
    R = len(run)
    for e in (2, 1, 0):
        s = R - (kc + 2 + e)
        if s < 0: continue
        v = [x[0] for x in run]
        if sum(v[s:s + kc]) + v[s + kc] == v[s + kc + 1]:
            return s, e, True
    e = min(2, max(0, R - kc - 2))
    return R - (kc + 2 + e), e, False


def read(root, arg="ca-nl-2025-10-14"):
    arg = arg or "ca-nl-2025-10-14"
    fname, what, official, official_valid, official_adv, official_polls = FILES[arg]
    pdf = Path(root) / arg / fname
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    L = text.split("\n")
    tables = []; cur = None; dist = None
    i = 0
    while i < len(L):
        l = L[i]
        m = HEAD.search(l)
        if m: dist = re.sub(r"\s+", " ", m.group(1)).strip()
        if re.search(r"SUMMARY OF POLLING DIVISIONS|RECAPITULATION OF VOTES", l):
            cur = None
        if "Votes by Candidate" in l and dist:
            k = next(j for j in range(i + 1, i + 14) if re.search(r"\bthe\s*(Polls)?\s*$", L[j]))
            hdr = L[i + 1:k + 1]
            scen = sorted((mm.start() + mm.end() - 1) / 2 for line in hdr for mm in re.finditer(r"\b[A-Z][A-Z'’\-\.]+(?:\s[A-Z][A-Z'’\-\.]+)*,", line))
            sur = len(scen)
            ptoks = [(t.group(), (t.start() + t.end()) / 2) for line in L[i + 1:k + 3] for t in re.finditer(r"(?<![A-Za-z'’\-])(?:LIB|NDP|PC)(?![A-Za-z'’\-])", line)]
            cur = {"dash": [], "dist": dist, "kc": sur, "scen": scen, "ptoks": ptoks, "rows": [], "total": None, "pending": []}
            tables.append(cur); i = k + 1; continue
        if cur is not None:
            kc = cur["kc"]
            mt = re.match(r"^\s*TOTAL\s+(\d[\d\s,]*)$", l)
            run = _run(l)
            lead = re.match(r"^\s{0,16}(\d+)\s{2,}(\S.*)$", l) or re.match(r"^\s{0,16}(\d+)\s*$", l)
            dm = re.match(r"^\s{0,16}(\d+)\s{2,}.*?(?:\s+-){3,}\s*$", l)
            if dm:
                cur["dash"].append(int(dm.group(1)))
            elif mt:
                cur["total"] = [int(x.replace(",", "")) for x in mt.group(1).split()]
            elif re.match(r"^\s*Ballots\s+\d", l) and len(run) >= kc + 2:
                cur["rows"].append({"no": "SB", "line": l, "pre": ""}); cur["pending"] = []
            elif (len(run) == kc + 1 + 2 or len(run) == kc + 1 + 1) and not _split(run, kc)[2] and not lead and cur["pending"] \
                    and re.search(r"(\d[\d,]*)\s*$", cur["pending"][-1]) \
                    and sum(x[0] for x in run[:kc]) + run[kc][0] == int(re.search(r"(\d[\d,]*)\s*$", cur["pending"][-1]).group(1).replace(",", "")):
                # the Total Votes Cast figure was printed on the wrapped description line above the counts (Humber - Bay of Islands, poll 1)
                T = int(re.search(r"(\d[\d,]*)\s*$", cur["pending"][-1]).group(1).replace(",", ""))
                no = None
                for j in (i + 1, i - 1):
                    mj = re.match(r"^\s{0,16}(\d+)\s{2,}(\S.*)$", L[j]) if 0 <= j < len(L) else None
                    if mj: no = int(mj.group(1)); break
                cur["rows"].append({"no": no, "line": l, "pre": " ".join(cur["pending"]), "vals": [x[0] for x in run[:kc + 1]] + [T], "moved_total": True}); cur["pending"] = []
            elif len(run) >= kc + 2 and (_split(run, kc)[2] or lead):
                no = None
                if lead and len(run) > 0 and lead.start(1) < run[0][1] + 1 and (len(lead.group(1)) and run and lead.start(1) == run[0][1]) and _split(run, kc)[0] >= 1:
                    no = int(lead.group(1))                   # the poll number is the first figure of the run (no description on the line)
                elif lead and lead.start(1) < min(x[1] for x in run) if run else False:
                    no = int(lead.group(1))                   # poll number, description, counts on one line
                if no is None and re.match(r"^\s{0,16}Advance\s{2,}\S", l):
                    no = "Advance"                            # unnumbered advance poll rows (the word where the number would be)
                if no is None and not (re.match(r"^\s{0,16}\d+\s{2,}", l)) and re.search(r"SPECIAL|BALLOT", (" ".join(cur["pending"]) + " " + l[:run[0][1]]).upper()):
                    no = "SB"                                 # the special ballots row, printed in several ways
                if no is None:
                    # counts on a line of their own: the poll number is on the next (or previous) line, with the tail of the description
                    for j in (i + 1, i - 1):
                        mj = re.match(r"^\s{0,16}(\d+)\s{2,}(\S.*)$", L[j]) if 0 <= j < len(L) else None
                        if mj and len(_run(L[j])) < kc + 2:
                            no = int(mj.group(1)); cur["pending"].append(mj.group(2)); break
                cur["rows"].append({"no": no, "line": l, "pre": " ".join(cur["pending"])}); cur["pending"] = []
            elif l.strip() and not re.fullmatch(r"\s*\d+\s*", l) and not HEAD.search(l):
                cur["pending"].append(l.strip())
                cur["pending"] = cur["pending"][-3:]
        i += 1
    by = defaultdict(list)
    for t in tables: by[t["dist"]].append(t)
    # per district: candidate count and party columns
    ids, muni, grp, rows_out = [], [], [], []
    t_reg, t_vot = [], []                                        # per row: the row's own Final Voters List (only where all of candidates, rejected, total, list, swear-ins are printed) and Total Votes Cast cells (turnout key)
    bad_rows = []; blank = 0; seen = set()
    merged_dash = []; moved_total = []; poll_gaps = {}; adv_n = 0; dist_facts = {}; adv_seq = Counter(); unnumbered = 0
    label_order = []
    adv_by_position = []
    div_maps = {}
    for d, ts in by.items():
        for t in ts: merged_dash += [(d, x) for x in t["dash"]]
        kc = ts[0]["kc"]
        assert all(t["kc"] == kc for t in ts), (d, [t["kc"] for t in ts])
        best = max(ts, key=lambda t: len(t["ptoks"]))
        ptoks = best["ptoks"]
        # the candidates are in the order of their surnames across the header; a party text belongs to the nearest surname
        scen = best["scen"]
        assert len(scen) == kc
        labels = [OTHER] * kc
        pt = sorted(ptoks, key=lambda t: t[1])
        # the party texts, left to right, go to distinct surnames in the same order; take the choice with the smallest total horizontal distance
        best_c = min(combinations(range(kc), len(pt)), key=lambda c: sum(abs(scen[j] - x) for j, (_, x) in zip(c, pt)))
        for j, (name, _) in zip(best_c, pt): labels[j] = name
        div_maps[d] = labels
        for lab in labels:
            if lab not in label_order: label_order.append(lab)
    opts = [c for c in label_order if c != OTHER] + [OTHER]
    for d, ts in by.items():
        kc = ts[0]["kc"]; labels = div_maps[d]
        tot_rows = [t["total"] for t in ts if t["total"]]
        nrows = 0; sums = np.zeros(kc + 2)
        last_typ = None
        for t in ts:
            for r in t["rows"]:
                run = _run(r["line"]); s, e, ok = _split(run, kc)
                if "vals" in r:
                    run = [(v, 0, 0) for v in r["vals"]]; s, e, ok = 0, 0, True; moved_total.append((d, r["no"]))
                if s < 0: bad_rows.append((d, r["no"], "too few numbers", [x[0] for x in run])); s = 0
                vals = [x[0] for x in run][s:s + kc + 2]
                if not ok: bad_rows.append((d, r["no"], [x[0] for x in run]))
                inline = "" if "vals" in r else re.sub(r"\s+", " ", r["line"][:run[0][1] if s == 0 else run[s][1]]).upper()
                text_u = (r["pre"].upper() + " " + inline)
                if r["no"] == "SB": typ = "special ballots"; pid = f"{d}|special ballots"
                elif r["no"] == "Advance":
                    adv_seq[d] += 1; typ = "advance"; pid = f"{d}|advance {adv_seq[d]}"; unnumbered += 1
                else:
                    typ = "advance" if "ADVANC" in text_u else "election day"; pid = f"{d}|{r['no']}"
                    if typ == "election day" and e == 1 and last_typ == "advance":
                        typ = "advance"; adv_by_position.append((d, r["no"]))   # no Final Voters figure (as on every advance row) and straight after advance rows: an advance poll whose description omits the word
                last_typ = typ if typ != "special ballots" else last_typ
                assert pid not in seen, pid
                seen.add(pid)
                row = {}
                for lab, v in zip(labels, vals[:kc]): row[lab] = row.get(lab, 0) + v
                ids.append(pid); muni.append(d); grp.append(typ); rows_out.append((d, row))
                t_vot.append(float(vals[kc + 1]) if ok and len(vals) == kc + 2 else np.nan)
                t_reg.append(float(run[s + kc + 2][0]) if ok and e == 2 and "vals" not in r and len(run) >= s + kc + 4 else np.nan)
                sums += np.array(vals, float); nrows += 1
        dist_facts[d] = (nrows, sums, tot_rows)
        nums = sorted(int(x["no"]) for t in ts for x in t["rows"] if isinstance(x["no"], int))
        gaps = sorted(set(range(1, (nums[-1] if nums else 0) + 1)) - set(nums))
        dups = [k for k, c in Counter(nums).items() if c > 1]
        if gaps or dups or any(x["no"] is None for t in ts for x in t["rows"]): poll_gaps[d] = (gaps, dups, sum(x["no"] is None for t in ts for x in t["rows"]))
    n = len(ids)
    V = np.full((n, len(opts)), np.nan)
    for i, (d, row) in enumerate(rows_out):
        for lab, v in row.items(): V[i, opts.index(lab)] = v
    # check against each district's own TOTAL row
    diffs = []; no_total = []; ok_d = 0
    for d, (nr, sums, tr) in dist_facts.items():
        if not tr: no_total.append(d); continue
        kc = len(div_maps[d])
        # the TOTAL row of the district: candidates, rejected, total, (final, swear)
        want = np.array(tr[-1][:kc + 2], float)
        if (sums == want).all(): ok_d += 1
        else: diffs.append((d, [int(x) for x in (sums - want)]))
    party = {o: int(np.nansum(V[:, j])) for j, o in enumerate(opts)}
    party_from_total_rows = defaultdict(int)
    for d, (_, _, tr) in dist_facts.items():
        if tr:
            for lab, v in zip(div_maps[d], tr[-1][:len(div_maps[d])]): party_from_total_rows[lab] += v
    tc = Counter(grp)
    facts = {"districts": len(by), "tables_pages": len(tables), "polls": n, "dropped": f"{len(by)} TOTAL rows (one per district), header lines, page numbers, and the 'SUMMARY OF POLLING DIVISIONS' and 'RECAPITULATION OF VOTES' sections (boundary descriptions)",
             "types_of_poll": dict(tc), "advance_polls_typed_by_position_not_by_the_word_Advance (no Final Voters figure, straight after advance rows; reviewer fix: gives the report's 186 advance polls)": adv_by_position, "advance_rows_with_the_word_Advance_in_place_of_a_poll_number (id = district | advance k, in the report's order)": unnumbered, "advance_polls_in_report (Quick facts)": official_adv, "polls_in_report (Quick facts, 'POLLS')": official_polls,
             "rows_where_candidates+rejected_do_not_equal_total": bad_rows[:10], "n_such_rows": len(bad_rows),
             "districts_where_the_polls_add_up_to_the_districts_TOTAL_row": f"{ok_d} of {len(by)}", "differences (district, polls minus TOTAL row: candidates, rejected, total)": diffs,
             "districts_with_no_TOTAL_row_found": no_total, "rows_whose_Total_Votes_Cast_figure_is_printed_on_the_description_line_above_the_counts (district, poll)": moved_total,
             "polls_printed_with_dashes_in_every_cell_and_no_count_(merged_by_the_publisher_into_another_poll,_note_under_the_table)": merged_dash, "districts_whose_poll_numbers_have_gaps_or_repeats_or_unreadable_numbers (district: (missing numbers, repeated numbers, rows without a number))": poll_gaps,
             "party_totals_by_label": party, "report_party_totals (Independent = candidates with no party)": official,
             "party_totals_equal_the_report": party == official, "party_totals_added_from_the_40_districts_TOTAL_rows": dict(party_from_total_rows),
             "party_totals_difference_polls_minus_report": {k: party[k] - official[k] for k in official}, "valid_votes": int(np.nansum(V)), "report_votes_recorded": official_valid,
             "rejected_ballots": int(sum(s[-2 + 0] for _, s, _ in dist_facts.values()) * 0) if False else int(sum(s[len(div_maps[d])] for d, (_, s, _) in dist_facts.items())),
             "blank_candidate_cells": blank,
             "unopposed_races_left_out": [], "unopposed_note": "every district had two or more candidates (40 districts, 129 candidates); acclaimed districts would have no table",
             "recount_note": "Topsail - Paradise tables are the report's 'OFFICIAL JUDICIAL RECOUNT RESULTS'; no earlier count of that district is in the report"}
    return {"turnout": {"registered": np.array(t_reg, float), "voters": np.array(t_vot, float)}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
