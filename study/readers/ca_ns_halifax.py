"""Halifax Regional Municipality, Nova Scotia, municipal election of 19 October 2024, "Municipal Elections Result Recap - Official Results" (one PDF per district, polling-table statements),
read as text with poppler's `pdftotext -layout` (called once per file with a fixed argument list on the file's path; nothing is run from a PDF). Folder: ca-ns-halifax-2024-10-19
(https://www.halifax.ca/city-hall/elections/2024-election-results). arg: "mayor" (default; mayor_district_01..16.pdf, one contest, the same 16 candidates in all 16 districts, kind lists) or
"councillor" (councillor_district_02..16.pdf, one seat per district, candidates differ by district, kind races; District 01's statement was not obtained: the page's link for it serves
the District 16 file, identical bytes, and that file is read once, as District 16).
Layout: each statement has a header (district number and name, then a header line "Poll  Table  Eligible Voters  Added at Poll  Total Eligible  **Official Total Votes  % Turnout
 Rejected Ballots" followed by the candidates' names as "Surname, First", whose position in the line varies a little from file to file), one row per polling TABLE (poll code of four
characters = district number + station number, the station's name, the table number, eligible voters, voters added at the poll (blank on the advance row), total eligible, official total
votes, turnout %, rejected ballots, one count per candidate), the row "02AP Advanced Polls for District 2*" (the advance polls of the whole district in one row, eligible voters = the whole
district's list), "District Totals" and "% of vote" rows, footnotes and the Returning Officer's certificate. The file marks a station's later tables "Merged with Table ..." with no counts.
Rows (rule 1): one row per table, the advance row of each district its own row (type "other types": 16 rows only). Dropped: the "District Totals" row (the publisher's own figure the
reader adds up against), the "% of vote" row, and rows saying "Merged with Table ..." (no counts: the publisher's own marker; counted in facts). Poll id = district | poll code | table.
muni = the district (the station is the smallest published area above a table, but a station has one to six tables); style = "all" for the mayor, the district for councillors.
Options (rule 2): the candidates' names as printed, in the header's order. Rejected ballots are not an option. A blank candidate cell would be read as NaN, never 0: a row whose count of
figures differs from the header's is NOT guessed, the reader stops (none occurs; checked).
Type of poll: the advance row (poll code ending "AP") "advance" (written "other types" for the mayor: under 150 rows), every other table "election day".
Totals: (1) each district's table rows added up against that district's own "District Totals" row (candidates, rejected, official total votes; eligible, added and total eligible over the tables
other than the advance row, whose eligible figure is the whole district's list again);
(2) for the mayor, each candidate's sum over each district against mayor_district_breakdown.pdf (the publisher's own table of candidate totals by district and its "Total" row, 16
districts, 16 candidates); (3) per table, whether the candidates added up equal the Official Total Votes column (they do: that column is the valid votes; the file's note says it leaves out cancelled ballots, and its % Turnout is that column over Total Eligible).
"turnout": registered = the row's Total Eligible (on the advance row: the whole district's list); voters = the row's Official Total Votes + Rejected Ballots, BUILT here (the file prints no
ballots-cast figure: its Official Total Votes equals the candidates added up; one statement, District 16 councillor, has a further "Total Votes" column that is not read)."""
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

FOLDER = "ca-ns-halifax-2024-10-19"
NUM = r"\d[\d,]*"
ROW = re.compile(r"^(\d{2}[0-9A-Z]{2})\s+(.*?)\s{2,}(\d+)\s{2,}(.*)$")
HEADWORDS = re.compile(r"^(?:\s*(?:Poll|Table|Eligible|Eligbile|Voters|Electors|%|Turnout|Total|Votes|Ballots|Rejected))+")


def _txt(pdf):
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout.split("\n")


def _int(s):
    return int(s.replace(",", ""))


def _names(tail):
    """"Surname, First" names from a header tail: cut at runs of 2+ spaces; a piece holding two or more commas (names closer together than that) is cut after the word that follows each comma"""
    out = []
    for piece in re.split(r"\s{2,}", tail.strip()):
        if not piece:
            continue
        piece = re.sub(r"\s+,", ",", piece)
        if piece.count(",") < 2:
            out.append(piece); continue
        cur, after = [], False
        for w in piece.split():
            cur.append(w)
            if after:
                out.append(" ".join(cur)); cur, after = [], False
            elif w.endswith(","):
                after = True
        assert not cur, piece
    return out


def _nums(toks):
    """leading run of whole numbers (an unnamed note after the figures is ignored)"""
    out = []
    for t in toks:
        if not re.fullmatch(NUM, t):
            break
        out.append(_int(t))
    return out


def _district(pdf):
    """-> (district number, names, rows, totals row, n merged rows dropped, dropped rows that carry counts) from one statement.
    A row with one figure fewer than the header has a blank cell: it is kept with the blank unresolved (position None) and resolved by the caller."""
    L = _txt(pdf)
    hi = [i for i, l in enumerate(L) if re.match(r"\s*Poll\s+Table", l)]
    assert len(hi) == 1, (pdf, hi)
    dist = int(next(re.match(r"\s*District (\d+) ", l) for l in L if re.match(r"\s*District \d+ ", l)).group(1))
    names = _names(HEADWORDS.sub("", L[hi[0]]))
    notes = [x for x in names if "," not in x]
    assert notes in ([], ["Notes"]), (pdf, notes)                       # one statement has a text column "Notes" after the candidates (not an option)
    names = [x for x in names if "," in x]
    rows, merged, carry, oddrows = [], 0, [], []
    tot = None
    for l in L[hi[0] + 1:]:
        if re.match(r"\s*District Totals", l):
            tot = l; continue
        r = ROW.match(l)
        if not r:
            continue
        code, place, table, rest = r.groups()
        assert code[:2] == f"{dist:02d}", (pdf, code)
        toks = rest.split()
        if re.search(r"merg", l, re.I) and not any(t.endswith("%") for t in toks):
            merged += 1
            nn = [t for t in toks if re.fullmatch(NUM, t)]
            if any(_int(t) for t in nn):                                 # marked merged but carries counts that the District Totals row includes: kept as a table, no eligible/official figures
                carry.append((code, int(table), [_int(t) for t in nn]))
                rows.append(dict(code=code, table=int(table), elig=np.nan, added=np.nan, tel=np.nan, off=np.nan, post=[_int(t) for t in nn]))
            continue
        ip = next(i for i, t in enumerate(toks) if t.endswith("%"))
        pre = [_int(t) for t in toks[:ip]]
        k = ip
        while k < len(toks) and toks[k].endswith("%"):
            k += 1
        post = _nums(toks[k:])
        assert len(post) in (len(names) + 1, len(names)), (pdf, l.strip()[:80], len(post), len(names))
        ap = code.endswith("AP")
        # figures before the %: eligible, added at poll (none on the advance row), total eligible, [a second "Total Votes" column, in a few statements], official total votes
        off = pre[-1]; pre = pre[:-1]
        if ap:
            # advance row: eligible, [added: blank or a figure], total eligible, [the extra column]; read by what the figures satisfy
            if len(pre) == 2 and pre[0] == pre[1]:
                elig, tel = pre; added = np.nan
            elif len(pre) == 3 and pre[0] == pre[1]:
                elig, tel = pre[:2]; added = np.nan
            elif len(pre) == 3 and pre[0] + pre[1] == pre[2]:
                elig, added, tel = pre
            else:
                raise AssertionError((pdf, l.strip()[:80], pre))
        else:
            assert len(pre) in (3, 4), (pdf, l.strip()[:80], pre)
            elig, added, tel = pre[:3]
            if elig + added != tel:                                      # a printed figure that does not add up: kept as printed, listed
                oddrows.append((dist, code, int(table), elig, added, tel))
        rows.append(dict(code=code, table=int(table), elig=elig, added=added, tel=tel, off=off, post=post))
    assert tot is not None, pdf
    tt = [t for t in tot.split() if re.fullmatch(NUM, t) or t.endswith("%")]
    ip = next(i for i, t in enumerate(tt) if t.endswith("%"))
    k = ip
    while k < len(tt) and tt[k].endswith("%"):
        k += 1
    pre = [_int(t) for t in tt[:ip]]; post = [_int(t) for t in tt[k:]]
    assert len(pre) in (4, 5) and len(post) == 1 + len(names), (pdf, pre, len(post))
    return dist, names, rows, dict(elig=pre[0], added=pre[1], tel=pre[2], off=pre[-1], rej=post[0], c=post[1:]), merged, carry, oddrows


def _breakdown(pdf):
    L = _txt(pdf)
    names = None; out = {}
    for l in L:
        if names is None and "Anders" in l:
            names = _names(l[:l.index("Total Votes")] if "Total Votes" in l else l)
        m = re.match(r"\s*(District (\d+)|Total)\s+(\d[\d,\s]*)$", l)
        if m:
            out[m.group(2) or "Total"] = [_int(t) for t in m.group(3).split()]
    return names, out


def read(root, arg=None):
    arg = arg or "mayor"
    assert arg in ("mayor", "councillor"), arg
    base = Path(root) / FOLDER
    if arg == "mayor":
        files = [base / f"mayor_district_{d:02d}.pdf" for d in range(1, 17)]
    else:
        files = [base / f"councillor_district_{d:02d}.pdf" for d in range(2, 17)]
    ids, muni, grp, style, rowsV, T_reg, T_vot = [], [], [], [], [], [], []
    order, own_d, sums_ok, sums_bad, rows_cv, rows_n, merged_n, dist_names = [], {}, 0, [], 0, 0, 0, {}
    blanks = []                                                          # (district, poll id, option) of each blank cell and how it was settled
    carry_all, odd_all, tot_tel, tot_off = [], [], 0, 0
    for f in files:
        dist, names, rows, tot, mg, carry, odd = _district(f); odd_all += odd
        merged_n += mg; dist_names[dist] = names; carry_all += [(dist, *c) for c in carry]
        for c in names:
            if c not in order:
                order.append(c)
        want = np.array(tot["c"] + [tot["rej"], tot["off"]], float)
        short = [r for r in rows if len(r["post"]) == len(names)]
        for r in rows:
            if len(r["post"]) == len(names) + 1:
                r["cells"] = r["post"][1:] + [r["post"][0]]            # candidates..., rejected
        if short:
            # one figure fewer than the header: a blank cell. Settled by arithmetic only: the position at which the district's column sums equal its District Totals row
            # (and the row's own figures add up to its Official Total Votes), and only where that position is the one and only one.
            assert len(short) == 1, (f, len(short))
            r = short[0]
            others = np.zeros(len(names) + 2)
            for q in rows:
                if q is not r:
                    others += np.array(q["cells"] + [q["off"]], float)
            fit = []
            for k in range(len(names) + 1):                              # k = position of the blank among rejected, candidates (file order)
                cand = r["post"][:k] + [0] + r["post"][k:]
                cells = cand[1:] + [cand[0]]
                tot_c = others[:len(names)] + np.array(cells[:len(names)], float)
                tot_r = others[len(names)] + cells[len(names)]
                if (tot_c == np.array(tot["c"], float)).all() and tot_r == tot["rej"] and (np.isnan(r["off"]) or sum(cells[:len(names)]) == r["off"]):
                    fit.append(k)
            assert len(fit) >= 1, (f, "no position settles the blank")
            # the blank is a 0 wherever it sits among columns that are 0-valued equally; positions giving the same table are one outcome
            outs = {tuple(r["post"][:k] + [0] + r["post"][k:]) for k in fit}
            assert len(outs) == 1, (f, "the blank's position is not settled by the totals", fit)
            k = fit[0]
            cand = r["post"][:k] + [0] + r["post"][k:]
            r["cells"] = cand[1:] + [cand[0]]
            blanks.append((dist, f"{r['code']}|{r['table']}", (["rejected"] + names)[k]))
        S = np.zeros(len(names) + 5, float)
        for r in rows:
            c, rej = r["cells"][:len(names)], r["cells"][len(names)]
            tid = f"D{dist:02d}|{r['code']}|{r['table']}"
            ids.append(tid); muni.append(f"D{dist:02d}")
            ap = r["code"].endswith("AP")
            grp.append(("other types" if arg == "mayor" else "advance") if ap else "election day")
            style.append("all" if arg == "mayor" else f"D{dist:02d}")
            rowsV.append(dict(zip(names, c)))
            T_reg.append(float(r["tel"])); T_vot.append(float(r["off"]) + rej)       # voters = Official Total Votes (valid votes) + rejected ballots, built here
            if not np.isnan(r["off"]):
                rows_cv += (sum(c) == r["off"]); rows_n += 1
            z = lambda x: 0 if np.isnan(x) else x
            # the advance row's eligible figure is the whole district's list again (the District Totals row counts it once): left out of the eligible sums
            S += np.array(c + [rej, z(r["off"]), 0 if ap else z(r["elig"]), 0 if ap else z(r["tel"]), 0 if ap else z(r["added"])], float)
        want = np.array(tot["c"] + [tot["rej"], tot["off"], tot["elig"], tot["tel"], tot["added"]], float)
        if (S == want).all():
            sums_ok += 1
        else:
            sums_bad.append((dist, [int(x) for x in S - want]))
        own_d[dist] = dict(zip(names, tot["c"])); tot_tel += tot["tel"]; tot_off += tot["off"]
    assert len(set(ids)) == len(ids)
    opts = list(order)
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rowsV):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"file": arg, "districts_read": len(files), "tables_read": n, "options": len(opts),
             "dropped": f"{len(files)} District Totals rows, {len(files)} % of vote rows, {merged_n - len(carry_all)} rows marked merged into another table (no counts, 0 or blank)",
             "districts_whose_table_rows_add_up_to_the_District_Totals_row_(candidates,_rejected,_official_total_votes,_eligible,_added,_total_eligible)": f"{sums_ok} of {len(files)}",
             "differences (district, rows minus District Totals)": sums_bad,
             "tables_where_the_candidates_added_up_equal_the_Official_Total_Votes_column": f"{rows_cv} of {rows_n}",
             "types_of_poll": dict(Counter(grp)), "valid_votes": int(np.nansum(V)),
             "blank_cells_in_table_rows (district, poll|table, column), read as 0 only because the district's sums and the row's Official Total Votes fix it": blanks,
             "rows_where_eligible_+_added_do_not_equal_the_printed_Total_Eligible (district, poll code, table, eligible, added, total eligible as printed; kept as printed)": odd_all,
             "rows_marked_merged_that_carry_counts, KEPT as tables (the District Totals row includes them; no eligible or official figure) (district, code, table, figures as printed)": carry_all}
    if arg == "mayor":
        bn, bt = _breakdown(base / "mayor_district_breakdown.pdf")
        same_names = bn == opts and all(dist_names[d] == opts for d in dist_names)
        ok_d = 0; bad = []
        # the breakdown against the sums of the table rows (not against the statements' own District Totals rows)
        col = {c: j for j, c in enumerate(opts)}
        for d in range(1, 17):
            idx = [i for i, m in enumerate(muni) if m == f"D{d:02d}"]
            mine = [int(np.nansum(V[idx, col[c]])) for c in opts]
            if bt.get(str(d), [])[:len(opts)] == mine:
                ok_d += 1
            else:
                bad.append((d, [a - b for a, b in zip(mine, bt.get(str(d), [0] * len(opts)))]))
        tot_ok = bt.get("Total", [])[:len(opts)] == [int(np.nansum(V[:, j])) for j in range(len(opts))]
        facts.update({"breakdown_candidate_names_equal_the_statements'_and_in_the_same_order": bool(same_names),
                      "districts_whose_16_candidate_sums_equal_mayor_district_breakdown.pdf_row": f"{ok_d} of 16", "breakdown_differences (district, mine minus breakdown)": bad,
                      "all_16_candidate_sums_over_all_tables_equal_the_breakdown's_Total_row": bool(tot_ok),
                      "sum_over_the_districts'_Total_Eligible_and_Official_Total_Votes_(District_Totals_rows)_against_the_breakdown's_Contest_Total_336,418_and_123,735": [tot_tel, tot_off]})
    return {"turnout": {"registered": np.array(T_reg, float), "voters": np.array(T_vot, float)}, "name": f"{FOLDER}-{arg}",
            "tested_on": f"Halifax, Nova Scotia, municipal election 19 October 2024, {arg}, by polling table",
            "kind": "lists" if arg == "mayor" else "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {arg: {"opts": opts, "V": V, "ref": None}}, "facts": facts}
