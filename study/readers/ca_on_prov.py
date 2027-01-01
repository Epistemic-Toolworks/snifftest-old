"""Ontario, provincial general election of 27 February 2025, Elections Ontario "Election Returns with Statistics from the Records - 2023 and 2024
By-elections and 2025 General Election" (PDF, 362 pages; page https://www.elections.on.ca/resource-centre/elections-results). arg: the data folder's
name (ca-on-2025-02-27; file returns_2023_2024_bye_2025_general.pdf). Only the 2025 general election is read; the by-election tables in the same PDF
(pages 71 to 90) are not.
Read with `pdftotext -layout` (one call on the file's path with a fixed argument list; nothing is run from the PDF).
Layout: for each of the 124 electoral districts, from page 91 on, a table with one row per poll: poll number (001 ..., the 700s are the long-term-care and
  retirement-home polls, then ADV001 ... under the heading "Advance Polls"), poll type U or R, one cell per candidate (alphabetical by surname), Rejected as to
  Markings, Unmarked Ballots from Boxes, Ballots Declined by Voter, Total Voter Turnout, Names on List of Electors, the voting place. Zero is printed "-".
  A "Total" row closes each district. The publisher's note: polls ADV001 and ADV002 of every district are the Special Ballot polls for reporting.
  The pages 56 to 70 summary lists every candidate with the party code (political interest code) and total valid votes; page 28 on the statistical
  table (valid, rejected, unmarked, declined ballots; number of rural, urban and advance polling places; names on the list) by district.
Kind races (one seat per district; candidates differ by district). Style = muni = the electoral district (no smaller area is printed).
Poll = district number + poll number (the printed poll number repeats from district to district). Dropped (rule 1): the "Total" row of each district (read, kept
  in facts, and the polls are added up against it). Every other row stays: ordinary, 700-series, advance and special-ballot polls.
Type of poll (grp): the poll type column for the ordinary and 700-series polls ("U", "R"); polls in the Advance Polls section, which the file's poll type column
  prints as U or R as well, are "advance"; ADV001 and ADV002, which the publisher's note names the Special Ballot polls, are "special ballot".
Options: the party code (political interest code of the summary pages) of each candidate, in the order of first appearance district by district (columns
  in the file's own alphabetical-by-surname order); a candidate with code IND, or with a code another candidate of the district also has, goes into "other candidates"
  (last). NaN where the district has no such candidate. A candidate's party code comes from the summary pages: the poll table's column is matched to
  the summary's candidate by the candidate's total (the district's Total row against the summary's total valid ballots), and where two candidates have the same
  total by the surname's place in the column header.
Blank cells: none. The file prints a zero as "-" (the sums of the dashed columns equal the Total row), so "-" in a candidate cell is 0. In the
  Names on List of Electors cell "-" means no figure (the advance polls, ADV001 onward, have none): that is NaN in "turnout", never 0.
turnout: voters = Total Voter Turnout of the row (it counts valid ballots, rejected, unmarked and declined: checked on the rows); registered = Names on List
  of Electors.
facts: rows read, polls, polls per district against the statistical table (rural + urban + advance polling places), every candidate column against the
  Total row and the Total row against the summary page's candidate total, valid, rejected, unmarked, declined, voters and the names on list (poll rows
  against the Total row), the Total row's valid votes against the statistical table's "Valid Ballots from Boxes"."""
import re
import subprocess
from pathlib import Path

import numpy as np

FILES = {"ca-on-2025-02-27": ("returns_2023_2024_bye_2025_general.pdf", "Ontario, provincial general election, 27 February 2025, by poll")}
OTHER = "other candidates"
NUM = re.compile(r"^(?:-|(?:\d{1,3}(?:,\d{3})*|\d+)[-*]?)$")   # "26-" and "515*" are printed artifacts of a figure (see facts)
ROW = re.compile(r"^\s*(\d{3}[A-Z]{0,2}|ADV\d{3}|Total)\s+([UR]-?|-)(?=\s|$)(.*)$")
CAND = re.compile(r"\s([A-Z]{2,5})\s+(\d{1,3}(?:,\d{3})*)\s+\d+\.\d\d %")
DIST_SUM = re.compile(r"^(\d{3})\s{2,}\S")
DIST_POLL = re.compile(r"Circonscription électorale - (\d{3})\b")
STAT = re.compile(r"^(\d{3})\s+(.+?)\s{2,}(\d+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+[\d.]+ %")


def _int(s):
    return int(s.replace(",", "").rstrip("-*"))


def _pages(pdf):
    t = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return t.split("\f")


def _summary(pages):
    """district -> list of (name segment, party, votes) from the 2025 general election summary pages."""
    out = {}; cur = None; on = False
    for p in pages:
        if "Summary of Valid Votes Cast for Each Candidate" in p and "2025 Provincial General Election" in p:
            on = True
        if not on:
            continue
        for l in p.split("\n"):
            m = DIST_SUM.match(l)
            if m:
                cur = m.group(1); out.setdefault(cur, [])
            m = CAND.search(l)
            if m and cur:
                pre = re.split(r"\s{2,}", l[:m.start()].strip())
                out[cur].append((pre[-1].strip(), m.group(1), _int(m.group(2))))
        if "124" in out:
            break
    return out


def _stats(pages):
    out = {}
    for p in pages:
        if "Statistical Summary by Electoral District" not in p or "General" in p[:0]:
            pass
        for l in p.split("\n"):
            m = STAT.match(l)
            if m:
                g = m.groups()
                out[g[0]] = dict(cands=int(g[2]), names=_int(g[3]), revised=_int(g[4]), total_names=_int(g[5]), rural=int(g[6]), urban=int(g[7]), adv=int(g[8]),
                                 valid=_int(g[9]), rejected=_int(g[10]), unmarked=_int(g[11]), declined=_int(g[12]), voters=_int(g[13]))
    return out


def _cells(line):
    return [(m.group(), (m.start() + m.end()) / 2) for m in re.finditer(r"\S+(?: \S+)*", line)]


def read(root, arg="ca-on-2025-02-27"):
    arg = arg or "ca-on-2025-02-27"
    fname, what = FILES[arg]
    pages = _pages(Path(root) / arg / fname)
    summ = _summary(pages)
    # the statistical table of the general election (the pages after the by-election tables carry it first for 2025? both exist: take the one whose district names
    # are the general election's by matching the Total rows below; here the first 124 rows found are kept and later compared)
    stats = _stats(pages)
    # start of the general election poll tables: the page after the cover page with the ADV001 and ADV002 note
    start = next(i for i, p in enumerate(pages) if "polls ‘ADV001’ and ‘ADV002’" in p or "polls 'ADV001' and 'ADV002'" in p)
    dist = None
    raw = []             # (district, poll id, type, tokens)
    totals = {}
    hdrx = {}            # district -> header cells of the page that holds its Total row
    page_hdr = None
    nocand = []; combined = []; artifacts = 0
    for p in pages[start + 1:]:
        lines = p.split("\n")
        hs = [i for i, l in enumerate(lines) if "Poll Type (U =" in l]
        page_hdr = None
        if hs:
            h0 = hs[0]
            h1 = next((i for i in range(h0, h0 + 6) if "Type de bureau de" in lines[i]), h0 + 2)
            page_hdr = [_cells(lines[i]) for i in range(h0, h1)]
        for l in lines:
            m = DIST_POLL.search(l)
            if m:
                dist = m.group(1)
        if dist is None:
            continue
        for l in lines:
            m = ROW.match(l)
            if not m:
                continue
            pid, typ, rest = m.group(1), m.group(2), m.group(3)
            n = len(summ.get(dist, ()))
            toks = rest.split()
            if ("Combined with" in rest or "No Poll Taken" in rest) and not any(NUM.match(t) for t in toks[:1]):
                combined.append((dist, pid, "combined" if "Combined" in rest else "no poll taken")); continue
            if not n or len(toks) < n + 5 or not all(NUM.match(t) for t in toks[:n + 5]):
                nocand.append((dist, pid, l.strip()[:80]))
                continue
            artifacts += sum(1 for t in toks[:n + 5] if t != "-" and t[-1] in "-*")
            vals = [None if t == "-" else _int(t) for t in toks[:n + 5]]
            center = [(mm.start() + mm.end()) / 2 for mm in re.finditer(r"\S+", l)]
            if pid == "Total":
                totals[dist] = vals
                hdrx[dist] = (page_hdr, l)
            else:
                raw.append((dist, pid, typ[0], vals, toks[n + 5:]))
    assert not nocand, nocand[:5]
    dists = list(dict.fromkeys(d for d, *_ in raw))
    # map each district's poll columns to the summary's candidates
    colparty = {}; colname = {}; notes = {"ties_resolved_by_header": 0, "districts_with_unmatched_column": []}
    for d in dists:
        tv = totals[d][:-5]
        cands = summ[d]
        used = set(); assign = [None] * len(tv)
        for j, t in enumerate(tv):
            opts = [k for k, c in enumerate(cands) if c[2] == t and k not in used]
            if len(opts) == 1:
                assign[j] = opts[0]; used.add(opts[0])
        # ties: columns with several candidates of the same total
        for j, t in enumerate(tv):
            if assign[j] is not None:
                continue
            opts = [k for k, c in enumerate(cands) if c[2] == (t or 0) and k not in used]
            if not opts:
                notes["districts_with_unmatched_column"].append(d); assign[j] = -1; continue
            # the header: column centre of the Total row against the header cell holding the candidate's surname
            hdr, trow = hdrx[d]
            tc = [(mm.start() + mm.end()) / 2 for mm in re.finditer(r"\S+", trow)]
            best = None
            if hdr:
                cx = None
                # centre of the j-th numeric token after the type token
                toks = [(mm.group(), (mm.start() + mm.end()) / 2) for mm in re.finditer(r"\S+", trow)]
                cx = toks[2 + j][1] if len(toks) > 2 + j else None
                cells = [c for row in hdr for c in row]
                if cx is not None:
                    def score(k):
                        words = [w for w in re.split(r"[\s,]+", cands[k][0]) if len(w) > 2]
                        xs = [c[1] for c in cells for w in words if w in c[0].upper().replace(",", " ").split()]
                        return min((abs(x - cx) for x in xs), default=1e9)
                    best = min(opts, key=score)
            k = best if best is not None else opts[0]
            assign[j] = k; used.add(k); notes["ties_resolved_by_header"] += 1
        colparty[d] = [cands[k][1] if k >= 0 else "?" for k in assign]
        colname[d] = [cands[k][0] if k >= 0 else "?" for k in assign]
    # option labels
    lab = {}
    for d in dists:
        ps = colparty[d]
        lab[d] = [p if (p != "IND" and ps.count(p) == 1) else OTHER for p in ps]
    first = list(dict.fromkeys(l for d in dists for l in lab[d] if l != OTHER))
    opts = first + ([OTHER] if any(OTHER in lab[d] for d in dists) else [])
    oi = {o: i for i, o in enumerate(opts)}
    n_polls = len(raw)
    V = np.full((n_polls, len(opts)), np.nan)
    ids, muni, grp, style, reg, voters = [], [], [], [], [], []
    rej = unm = dec = 0; built = 0; with_voters = 0
    for r, (d, pid, typ, vals, addr) in enumerate(raw):
        for j, l in enumerate(lab[d]):
            c = oi[l]
            V[r, c] = (0 if np.isnan(V[r, c]) else V[r, c]) + (vals[j] or 0)
        # a poll's options that the district has stay finite; the others stay NaN
        k = len(lab[d])
        ids.append(f"{d}|{pid}"); muni.append(d); style.append(d)
        grp.append("special ballot" if pid in ("ADV001", "ADV002") else ("advance" if pid.startswith("ADV") else typ))
        reg.append(np.nan if vals[k + 4] is None else float(vals[k + 4]))
        voters.append(np.nan if vals[k + 3] is None else float(vals[k + 3]))
        if vals[k + 3] is not None:
            with_voters += 1; built += int(vals[k + 3] == sum((v or 0) for v in vals[:k + 3]))
        rej += vals[k] or 0; unm += vals[k + 1] or 0; dec += vals[k + 2] or 0
    # checks against the file's own totals
    bad_cols = []; bad_sum = []; bad_summ = []; bad_polls = []; bad_stat = []
    by = {}
    for r, (d, *_rest) in enumerate(raw):
        by.setdefault(d, []).append(r)
    for d in dists:
        rows = [raw[r][3] for r in by[d]]
        k = len(lab[d])
        tot = totals[d]
        for j in range(k + 5):
            s = sum((v[j] or 0) for v in rows)
            if j == k + 4:                       # names on list: the Total row also counts names added after the lists (revised), so only note the difference
                continue
            if s != (tot[j] or 0):
                bad_cols.append((d, j, s, tot[j]))
        st = stats.get(d)
        if st:
            if sum(tot[:k]) != st["valid"] or tot[k] != st["rejected"] or tot[k + 1] != st["unmarked"] or tot[k + 2] != st["declined"] or tot[k + 3] != st["voters"]:
                bad_stat.append(d)
            nc = sum(1 for c in combined if c[0] == d)
            if len(rows) + nc != st["rural"] + st["urban"] + st["adv"]:
                bad_polls.append((d, len(rows), nc, st["rural"] + st["urban"] + st["adv"]))
            if tot[k + 4] != st["total_names"]:
                bad_stat.append(d + "names")
        if sorted(tot[:k]) != sorted(c[2] for c in summ[d]):
            bad_summ.append(d)
    names_gap = sum((totals[d][len(lab[d]) + 4] or 0) - sum((raw[r][3][len(lab[d]) + 4] or 0) for r in by[d]) for d in dists)
    facts = {
        "poll_rows_read": n_polls, "rows_dropped_printed_with_no_figures (Combined with Poll / No Poll Taken)": {k: sum(1 for c in combined if c[2] == k) for k in ("combined", "no poll taken")}, "districts": len(dists), "total_rows_dropped": len(totals),
        "polls_by_grp": {g: int(sum(1 for x in grp if x == g)) for g in sorted(set(grp))},
        "options": opts, "ties_resolved_by_header": notes["ties_resolved_by_header"], "districts_with_unmatched_column": notes["districts_with_unmatched_column"],
        "valid_votes": float(np.nansum(V)), "rejected_ballots": rej, "unmarked": unm, "declined": dec,
        "publisher_total_valid": int(sum(sum(totals[d][:len(lab[d])]) for d in dists)),
        "poll_columns_not_equal_total_row (district, column, sum of polls, Total row)": bad_cols[:10], "n_such_columns": len(bad_cols),
        "districts_total_row_candidate_totals_not_equal_summary_page": bad_summ,
        "districts_total_row_not_equal_statistical_table": bad_stat,
        "districts_where_polls_read + rows_printed_without_figures != statistical_table_rural+urban+advance (district, polls, no-figure rows, table)": bad_polls,
        "stat_table_districts_found": len(stats),
        "names_on_list: Total row minus the polls' cells (the revised names added after the lists)": int(names_gap),
        "figures_printed_with_a_trailing_hyphen_or_asterisk_read_as_the_figure": artifacts,
        "rows_where_Total_Voter_Turnout_equals_valid+rejected+unmarked+declined": f"{built} of {with_voters}",
        "zero": "the file prints a zero as '-'; read as 0 in candidate, rejected, unmarked, declined cells; '-' in Names on List (advance polls) is NaN",
    }
    return {"name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            "turnout": {"registered": reg, "voters": voters}}
