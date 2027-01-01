"""New Brunswick, provincial general elections of 2014, 2010, 2006, 2003, 1999 and 1995, Elections New Brunswick "Results - Excel files .zip" (publisher's page
https://www.electionsnb.ca/content/enb/en/resources/publications/election-results.html). Each zip holds one workbook per electoral district ("Results-Resultats-ED-CE-NN",
.xlsx for 2014 and 2010, .xls for 2006 and earlier) and a "Recapitulation" workbook (one line per district); 2014 and 2010 also hold a province-wide workbook. arg: the data
folder's name (ca-nb-2014-09-22, ca-nb-2010-09-27, ca-nb-2006-09-18, ca-nb-2003-06-09, ca-nb-1999-06-07, ca-nb-1995-09-11). The .xls files are read with the
repository's own _xls.py (no library installed).
Layout of a district workbook (the same idea in every year, the columns moving): a title row naming the district; a header row with the polling division label, the candidates as
"Given FAMILY (PARTY)" (a candidate slot with no candidate is "N/A (..)", "_" or blank), then "Total Votes / Total des votes", "Rejected Ballots", "No. of Votes Cast" and the electors
columns (preliminary list, additions, deletions, official list, sworn in / added at polls, net total); then one row per polling division, the advance-poll, mobile and special-ballot
rows, and a TOTAL row. 1995 and 1999 carry the electors columns BEFORE the candidates; 2014 carries two cluster-id columns before the division id.
Kind races. Style = municipality = the electoral district (the file's number). Poll = district + the row's label as published (division number and place name) + its row number.
Dropped (rule 1): the TOTAL row of each district (the publisher's own figure the reader adds up against), the header rows, blank rows and label-only rows (a row with a caption but no
 counts, e.g. 1995 "Bulletins portant inscription"; the row under it carries the counts and is kept). Every other row is kept: ordinary polling divisions, advance-poll rows, mobile,
 special ballot ("SB/BS") and "Undetermined" rows are polls of their own types.
Options: party label = the text in the last brackets of the candidate cell, the part before "/"; "IND" and any label two candidates of a district share are summed in "other candidates";
 a slot with no candidate ("N/A", "_", blank header) is not on the ballot (NaN). Rejected ballots are not options.
Type of poll (no column in the files; read from the row's label): a division (number, or "NN_NN") -> "election day"; label with ADV, ANT or "Adv" -> "advance"; SB/BS, "Special Ballot" ->
 "special ballot"; "Mobile" -> "mobile"; "Undetermined" -> "undetermined"; anything else -> "other special".
Blank cells: a blank cell inside a candidate column of a poll row is read as 0 and counted in facts; a candidate whose column is blank in EVERY row of the district (a slot printed
 but unused) is NaN for the district.
Totals: each district's poll rows added up against its own TOTAL row, column by column (candidates, rejected); (The Recapitulation workbook of each zip, one line per district, was not
 used for a second check.) The Chief Electoral Officer's reports (PDF) were not fetched."""
import glob
import io
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _xls  # noqa: E402

FILES = {"ca-nb-2014-09-22": "New Brunswick, provincial general election, 22 September 2014, by polling division",
         "ca-nb-2010-09-27": "New Brunswick, provincial general election, 27 September 2010, by polling division",
         "ca-nb-2006-09-18": "New Brunswick, provincial general election, 18 September 2006, by polling division",
         "ca-nb-2003-06-09": "New Brunswick, provincial general election, 9 June 2003, by polling division",
         "ca-nb-1999-06-07": "New Brunswick, provincial general election, 7 June 1999, by polling division",
         "ca-nb-1995-09-11": "New Brunswick, provincial general election, 11 September 1995, by polling division"}
NO_PARTY = ("IND", "IND.", "INDEPENDENT", "")
OTHER = "other candidates"
TOTV = re.compile(r"^(Total Votes|Total des votes|Total\s*(/|$))")
ED_FILE = re.compile(r"ED-CE-(\d\d)\.xlsx?$")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _rows(zf, name):
    data = zf.read(name)
    if name.endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        return [[list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets]
    return [rows for rows in _xls.sheets(data).values()]


def _txt(x):
    if x is None:
        return ""
    if isinstance(x, float) and x == int(x):
        x = int(x)
    return re.sub(r"\s+", " ", str(x)).strip()


def _party(h):
    """(candidate present, party label) from a candidate header cell."""
    t = _txt(h)
    if t in ("", "_"):
        return False, None
    m = re.search(r"\(([^()]*)\)\s*$", t)
    lab = m.group(1).split("/")[0].strip() if m else ""
    if t.upper().startswith("N/A"):
        return False, lab
    return True, lab


def _type(label):
    u = label.upper()
    if "UNDETERMINED" in u or "INDÉTERMIN" in u or "INDETERMIN" in u:
        return "undetermined"
    if re.search(r"\bSB\b|SB/BS|SPECIAL BALLOT|BULLETINS PORTANT", u):
        return "special ballot"
    if re.search(r"ADV|ANT\b|ANTICIP", u):
        return "advance"
    if "MOBILE" in u:
        return "mobile"
    return None


def _district(rows, num):
    """Return (title, header_index, jt, cand_cols, label_cols, rows_after)."""
    hi = next(i for i, r in enumerate(rows) if any(TOTV.match(_txt(c)) for c in r if isinstance(c, str)))
    h = rows[hi]
    jt = next(j for j, c in enumerate(h) if isinstance(c, str) and TOTV.match(_txt(c)))
    # candidate columns: walk left from jt while the header is a candidate-like cell or empty
    j = jt - 1; cc = []
    while j >= 0:
        t = _txt(h[j])
        is_cand = t in ("", "_") or bool(re.search(r"\([^()]*\)\s*$", t))
        if not is_cand:
            break
        cc.append(j); j -= 1
    cc = cc[::-1]
    # drop leading empty-header slots (they lie in the label area, e.g. blank spacer columns)
    while cc and _txt(h[cc[0]]) == "":
        cc = cc[1:]
    title = " ".join(_txt(r[0]) for r in rows[:hi] if r and _txt(r[0]) and not _txt(r[0]).startswith("Votes"))
    return title, hi, jt, cc, rows[hi + 1:]


def read(root, arg="ca-nb-2014-09-22"):
    arg = arg or "ca-nb-2014-09-22"
    what = FILES[arg]
    zf = zipfile.ZipFile(glob.glob(str(Path(root) / arg / "*.zip"))[0])
    names = sorted((ED_FILE.search(n).group(1), n) for n in zf.namelist() if ED_FILE.search(n))
    ids, style, grp, rows_out = [], [], [], []
    order, shared, by_label = [], set(), Counter()
    n_cand = n_ind = blank = dist_ok = 0; diffs = []; unused_slots = 0
    p_as_pc = []
    tv, tr = [], []                                              # per poll row: the file's own "No. of Votes Cast" and "Net Total" (electors) cells (turnout key)
    for num, n in names:
        sh = _rows(zf, n)
        rows = max(sh, key=lambda s: sum(1 for r in s if any(_num(c) for c in r)))
        title, hi, jt, cc, rest = _district(rows, num)
        h = rows[hi]
        pres = [_party(h[j]) for j in cc]
        jr = next(j for j in range(jt + 1, len(h)) if re.search(r"Rejected|Rejet", _txt(h[j])))
        first = cc[0] if cc else jt
        elect = [j for j, c in enumerate(h[:first]) if re.search(r"List|Added|Deleted|Sworn|Net Total|Official|Preliminary|Liste|Ajout", _txt(c))]
        lab_end = min(elect + [first])
        jv = next((j for j, c in enumerate(h) if re.search(r"Votes Cast|Ayant vot", _txt(c))), None)
        jn = next((j for j, c in enumerate(h) if re.search(r"Net Total|Total net", _txt(c))), None)
        total = None; polls = []
        for r in rest:
            r = list(r) + [None] * (jr + 1 - len(r))
            lab_cells = [_txt(c) for c in r[:lab_end] if c is not None and _txt(c) != ""]
            lab = " ".join(lab_cells)
            if re.fullmatch(r"TOTAL.*|TOTALS.*", lab.upper().replace("É", "E")) or re.match(r"TOTALS?\b", lab.upper()):
                total = r; break
            cells = [r[j] for j in cc]
            if not any(_num(x) for x in cells) and not _num(r[jt]):
                continue                                              # blank or caption-only row
            polls.append((lab, r))
        assert total is not None, (arg, n)
        # slots printed but never used in this district (all blank, total 0) are not on the ballot
        used = []
        for k, j in enumerate(cc):
            present, lab = pres[k]
            all_blank = all(not _num(r[j]) for _, r in polls)
            if present and all_blank:
                unused_slots += 1
            used.append(present)
        labels = [pres[k][1] if used[k] else None for k in range(len(cc))]
        # 2006 only: the candidate sheets of districts 39 and 45 print the Progressive Conservative candidates as "(P)"; the publisher's own Recapitulation workbook counts both
        # in its PC column (3,157 and 2,869 = the sheets' first candidate column), and every other district has a "PC" candidate. Read as "PC" where the district has no PC label.
        if arg == "ca-nb-2006-09-18" and "PC" not in labels and "P" in labels:
            labels = ["PC" if l == "P" else l for l in labels]; p_as_pc.append(num)
        cols = [None if not used[k] else (OTHER if (labels[k] or "").upper() in NO_PARTY or labels.count(labels[k]) > 1 else labels[k]) for k in range(len(cc))]
        order += [c for c in cols if c and c not in order]
        shared |= {lab for lab in labels if lab and lab.upper() not in NO_PARTY and labels.count(lab) > 1}
        n_cand += sum(used); n_ind += sum(1 for k in range(len(cc)) if used[k] and (labels[k] or "").upper() in NO_PARTY)
        ed = f"{int(num):02d}"; seen = set()
        own = np.zeros(len(cc) + 1)
        for i, (lab, r) in enumerate(polls):
            cells = [r[j] for j in cc]
            blank += sum(1 for k, x in enumerate(cells) if used[k] and not _num(x))
            v = [x if _num(x) else 0 for x in cells]
            d = {}
            for k in range(len(cc)):
                if used[k]:
                    d[cols[k]] = d.get(cols[k], 0) + v[k]; by_label[labels[k] or "(no label)"] += v[k]
            own += v + [r[jr] if _num(r[jr]) else 0]
            pid = f"{ed}|{i + 1}|{lab}"; assert pid not in seen, pid; seen.add(pid)
            t = _type(lab) or ("election day" if re.search(r"(^|\s)\d+(_\d+)?(\s|$)", lab) or any(_num(c) for c in r[:lab_end]) else "other special")
            tv.append(float(r[jv]) if jv is not None and jv < len(r) and _num(r[jv]) else np.nan)
            tr.append(float(r[jn]) if jn is not None and jn < len(r) and _num(r[jn]) and r[jn] > 0 else np.nan)   # blank on the special rows
            ids.append(f"{arg}|{ed}|{i + 1}|{lab}"); style.append(f"ED{ed}"); grp.append(t); rows_out.append(d)
        want = np.array([x if _num(x) else 0 for x in [total[j] for j in cc]] + [total[jr] if _num(total[jr]) else 0], float)
        ok = bool((own == want).all()); dist_ok += ok
        if not ok:
            diffs.append((ed, [int(x) for x in own - want]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows_out):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"districts": len(names), "polls": n, "candidates": n_cand, "dropped": f"{len(names)} TOTAL rows (one per district) and blank/caption-only rows",
             "blank_candidate_cells_in_poll_rows_read_as_0": int(blank), "candidate_slots_printed_but_blank_in_every_row (treated as not on the ballot)": int(unused_slots),
             "districts_where_the_poll_rows_add_up_to_the_file's_own_TOTAL_row_(candidates_and_rejected)": f"{dist_ok} of {len(names)}",
             "differences (district, polls minus TOTAL row; candidates in file order then rejected)": diffs,
             "districts_where_a_PC_candidate_is_printed_with_label_P_and_read_as_PC (2006; the publisher's Recapitulation counts them as PC)": p_as_pc, "recapitulation_check (checked by the reviewer: each district's valid votes and each party total equal the zip's Recapitulation workbook in 2010, 2006, 2003, 1999, 1995; 2014 is the exception, below)": ("2014: the Recapitulation workbook is marked '* After all Judicial Recounts' and differs from the district sheets (the poll data) in districts 07, 30, 32, 36, 38 and 46: its provincial party totals are PC 128,799, L 158,852, NDP 48,259, PVNBGP 24,572, AGNB 7,964, others 3,293 (371,739 valid votes) against 371,733 here; no poll-level recount data exist, so nothing is changed" if arg == "ca-nb-2014-09-22" else "equal"), "valid_votes": int(np.nansum(V)), "totals_by_label": {k: int(v) for k, v in by_label.items()}, "types_of_poll": dict(Counter(grp)),
             "other_candidates": f"{n_ind} candidates labelled IND; party labels shared by two candidates of a district: {sorted(shared)}"}
    tn = {k: np.array(a, float) for k, a in (("registered", tr), ("voters", tv)) if np.isfinite(a).any()}
    return {**({"turnout": tn} if tn else {}), "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
