"""Newfoundland and Labrador, provincial general election of 16 May 2019, Elections NL "May 16, 2019 Provincial General Election Report" (PDF, 312 pages, poll by poll results by electoral
district), read as text with poppler's `pdftotext -layout` (called once with a fixed argument list on the file's path, as ca_nl_pdf.py does; nothing is run from the PDF).
arg: the data folder's name; so far ca-nl-2019-05-16 (gereport2019.pdf, https://www.elections.gov.nl.ca/files/resources-pdf-electionreports-genelections-gereport2019.pdf).
Layout (differs from the 2025 report, so this is a new reader): the report's "Official Election Results" table (one row per candidate: name, party, votes) gives the candidates of each of the
40 districts in the order of their surnames; for each district a section "ELECTORAL DISTRICT OF <NAME>: OFFICIAL RESULTS" (repeated on every page) holds one row per polling division:
number, community, eligible voters (revised 2019 list; blank on advance and special rows), swear-ins at the polls, one count per candidate (columns in the order of the surnames), rejected
ballots, total ballots; after the polls rows "Advance - <place>" (numbered like polls), "Special Ballots", and a last row with the district's totals. Other sections (maps, "SUMMARY OF POLLING
DIVISIONS" boundary descriptions) are not read.
Kind races. Style = municipality = the electoral district. Poll (rule 1) = one numbered row of the district's table, advance rows and the one "Special Ballots" row included (types
"advance" and "special ballots"; the rest "election day"). Dropped: the totals row of each district (the figure the reader adds up against), headers, page numbers, boundary text.
Poll id = district | poll number.
Options (rule 2): one column per party label as the summary table prints it (LIB, PC, NDP, NL ALL); candidates with no party printed (non-affiliated) are summed in "other candidates"
(only one per district in this vote; checked in facts); NaN where a district had no candidate of a party. Rejected ballots are not an option. The party of the j-th column of a district is
that of the j-th candidate of the district in the summary table; checked: each candidate's votes over the polls equal the votes printed for that candidate in the summary table.
Blank cells: where a count is blank (a row with fewer figures than the header says) the row is kept, counted in facts and its figures are read as printed (the row's totals are checked).
Totals: (1) each district's polls added up against that district's own totals row (every candidate, rejected, total ballots); (2) each candidate's votes against the report's summary table;
(3) the province: 214,807 votes cast, 1,757 rejected, 213,050 valid, 184,203 cast at 1,444 regular polls, 21,291 at 147 advance polls, 9,313 special ballots (page 10, "Voting statistics")."""
import re
import subprocess
from collections import Counter, defaultdict

import numpy as np

OTHER = "other candidates"
FILES = {"ca-nl-2019-05-16": ("gereport2019.pdf", "Newfoundland and Labrador, provincial general election, 16 May 2019, by polling division")}
NUM = re.compile(r"(?<![\w.,])\d[\d,]*(?![\w.])")
HEAD = re.compile(r"ELECTORAL DISTRICT OF (.+?): OFFICIAL RESULTS")
CAND = re.compile(r"([A-Z][A-Z'’\-\.]*(?: [A-Z'’\-\.]+)*, [A-Za-zÀ-ÿ][^\d]*?)\s{2,}(NL ALL|LIB|PC|NDP|N-A)?\s*([\d,]+)\s+[\d.]+%")
OFFICIAL = {"votes_cast": 214807, "rejected": 1757, "valid": 213050, "regular_votes": 184203, "regular_polls": 1444, "advance_votes": 21291, "advance_polls": 147, "special_votes": 9313}


def _ints(s):
    return [int(x.replace(",", "")) for x in NUM.findall(s)]


def read(root, arg="ca-nl-2019-05-16"):
    arg = arg or "ca-nl-2019-05-16"
    fname, what = FILES[arg]
    text = subprocess.run(["pdftotext", "-layout", str(__import__("pathlib").Path(root) / arg / fname), "-"], capture_output=True, text=True, check=True).stdout
    L = text.split("\n")
    # (a) summary table of candidates
    start = next(i for i, l in enumerate(L) if "Candidate" in l and "Party" in l and "Votes" in l and "Electoral District" in l)
    cands = []
    for l in L[start:start + 260]:
        if re.search(r"^\s*354,136", l): break
        m = CAND.search(l)
        if m and m.start() > 15:
            cands.append((m.group(1).strip(), m.group(2) if m.group(2) not in (None, "N-A") else OTHER, int(m.group(3).replace(",", ""))))
    # (b) district tables
    tables = defaultdict(lambda: {"rows": [], "total": None, "sur": None})
    dist = None; sur_pending = []
    for i, l in enumerate(L):
        m = HEAD.search(l)
        if m:
            dist = re.sub(r"\s+", " ", m.group(1)).strip(); hdr_i = i; tables[dist]
            # surnames of the header, in order
            hdr = " ".join(L[i + 1:i + 8])
            hdr = hdr.split("Revised")[1] if "Revised" in hdr else hdr
            hdr = re.split(r"\bRejected\b", hdr)[0]
            surn = re.findall(r"[A-Z][A-Z'’\-\.]*(?: [A-Z][A-Z'’\-\.]*)*,", hdr)
            if tables[dist]["sur"] is None: tables[dist]["sur"] = [s.rstrip(",") for s in surn]
            continue
        if re.search(r"SUMMARY OF POLLING DIVISIONS|RECAPITULATION OF VOTES|^POLLING DIVISION", l):
            dist = None
        if dist is None: continue
        t = tables[dist]
        if re.match(r"^[\s\d,]+$", l) and len(_ints(l)) >= 5 and re.match(r"^\s{20,}", l):
            t["total"] = _ints(l); dist = None     # nothing after the totals row belongs to the table
        elif re.match(r"^\s{0,12}\d+[A-Z]?\s+\S", l) and "Election Report" not in l and len(_ints(l)) >= len(t["sur"] or []) + (2 if re.match(r"^\s*\d+[A-Z]", l) else 3):
            prev = next((L[j] for j in (i - 1, i - 2) if L[j].strip()), "")
            nxt = next((L[j] for j in (i + 1, i + 2) if L[j].strip()), "")
            nb = lambda x: "" if re.match(r"^\s{0,12}\d", x) else x
            t["rows"].append((l, nb(prev) + " " + nb(nxt)))
    ids, muni, grp, rows_out = [], [], [], []
    t_reg, t_vot = [], []                                        # per row: the row's own eligible-voters cell (only where it is printed) and total-ballots cell (turnout key)
    bad_rows = []; blank_rows = []; seen = set(); diffs = []; ok_d = 0; no_total = []; sur_mismatch = []
    label_order = []; dlabels = {}; ci = 0; cand_checks = []
    no_elig_polls = []; dist_sums = {}; typ_votes = Counter(); typ_polls = Counter(); rej = 0; other_multi = []
    for d, t in tables.items():
        sur = t["sur"]; kc = len(sur)
        mine = cands[ci:ci + kc]; ci += kc
        for s, c in zip(sur, mine):
            if c[0].split(",")[0].strip().replace('’', "'") != s: sur_mismatch.append((d, s, c[0]))
        labels = [c[1] for c in mine]
        if labels.count(OTHER) > 1: other_multi.append(d)
        dlabels[d] = labels
        for lab in labels:
            if lab not in label_order and lab != OTHER: label_order.append(lab)
        sums = np.zeros(kc + 2)
        for l, prev in t["rows"]:
            mm = re.match(r"^\s*(\d+[A-Z]?)\s+(.*)$", l)
            no = mm.group(1); rest = mm.group(2)
            if re.match(r"^[\s\d,]+$", rest): rest = "  " + rest
            # trailing run of figures
            toks = list(NUM.finditer(rest)); run = []; pos = len(rest.rstrip())
            for tk in reversed(toks):
                if rest[tk.end():pos].strip() == "": run.append(int(tk.group().replace(",", ""))); pos = tk.start()
                else: break
            run = run[::-1]; desc = rest[:pos] if run else rest
            vals = None; noelig = False; reg_cell = np.nan
            n_adv = kc + 3; n_full = kc + 4
            for n in (n_full, n_adv, kc + 2):
                if len(run) >= n:
                    v = run[-n:]; c = v[-(kc + 2):]
                    if sum(c[:kc]) + c[kc] == c[kc + 1]: vals = c; noelig = (n != n_full); reg_cell = float(v[0]) if n == n_full else np.nan; break
            if vals is None:
                bad_rows.append((d, no, run))
                vals = (run[-(kc + 2):] if len(run) >= kc + 2 else [0] * (kc + 2 - len(run)) + run)
                if len(run) < kc + 2: blank_rows.append((d, no, run))
            text_u = (prev + " " + desc).upper()
            typ = "special ballots" if "SPECIAL BALLOTS" in text_u.replace(" ", " ") and desc.strip().upper().startswith("SPECIAL") else ("advance" if ("ADVANCE" in desc.upper()[:12] or (noelig and not desc.strip() and "ADVANCE" in prev.upper())) else "election day")
            if noelig and typ == "election day": no_elig_polls.append((d, no, desc.strip()[:30]))
            pid = f"{d}|{no}"
            assert pid not in seen, pid
            seen.add(pid)
            row = {}
            for lab, v in zip(labels, vals[:kc]): row[lab] = row.get(lab, 0) + v
            ids.append(pid); muni.append(d); grp.append(typ); rows_out.append((d, row))
            ok_row = (len(vals) == kc + 2 and sum(vals[:kc]) + vals[kc] == vals[kc + 1] and (d, no, run) not in bad_rows)
            t_vot.append(float(vals[kc + 1]) if ok_row else np.nan)
            t_reg.append(reg_cell if ok_row and reg_cell > 0 else np.nan)
            sums += np.array(vals, float)
            typ_votes[typ] += sum(vals[:kc]); typ_polls[typ] += 1
        rej += sums[kc]
        dist_sums[d] = sums
        if t["total"] is None: no_total.append(d)
        else:
            want = np.array(t["total"][-(kc + 2):], float)
            if (sums == want).all(): ok_d += 1
            else: diffs.append((d, [int(x) for x in sums - want]))
        # candidates against the summary table
        for j, c in enumerate(mine):
            cand_checks.append((d, c[0], int(sums[j]) - c[2]))
    opts = label_order + [OTHER]
    n = len(ids)
    V = np.full((n, len(opts)), np.nan)
    for i, (d, row) in enumerate(rows_out):
        for lab, v in row.items(): V[i, opts.index(lab)] = v
    valid = int(np.nansum(V))
    cand_bad = [x for x in cand_checks if x[2] != 0]
    facts = {"districts": len(tables), "candidates_in_summary_table": len(cands), "candidates_in_district_headers": sum(len(t["sur"]) for t in tables.values()),
             "surname_mismatches_between_header_and_summary_table": sur_mismatch,
             "polls": n, "dropped": f"{len(tables)} totals rows (one per district), header lines, page numbers, boundary-description sections",
             "types_of_poll": dict(typ_polls), "valid_votes_by_type": dict(typ_votes),
             "report_page10": OFFICIAL, "election_day_rows_with_no_eligible_voters_figure (district, poll, text; kept as election day: split polls 28B, 33B etc. share a list with the A poll)": no_elig_polls[:40], "n_such": len(no_elig_polls),
             "polls_regular_vs_report_1444": typ_polls["election day"], "polls_advance_vs_report_147": typ_polls["advance"], "special_ballot_rows_vs_40_districts": typ_polls["special ballots"],
             "valid_votes_total": valid, "report_valid": OFFICIAL["valid"], "rejected_total": int(rej), "report_rejected": OFFICIAL["rejected"],
             "votes_cast_total": valid + int(rej), "report_votes_cast": OFFICIAL["votes_cast"],
             "districts_where_polls_add_up_to_the_districts_totals_row": f"{ok_d} of {len(tables)}", "differences (district, polls minus totals row)": diffs, "districts_with_no_totals_row": no_total,
             "candidates_whose_poll_sum_differs_from_the_summary_table (district, name, difference)": cand_bad,
             "rows_where_candidates+rejected_do_not_equal_total": bad_rows[:10], "n_such_rows": len(bad_rows), "rows_with_a_missing_figure (kept)": blank_rows,
             "districts_with_more_than_one_candidate_without_a_party": other_multi,
             "unopposed_races_left_out": [], "unopposed_note": "every district had two or more candidates (40 districts)"}
    return {"turnout": {"registered": np.array(t_reg, float), "voters": np.array(t_vot, float)}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": list(muni),
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
