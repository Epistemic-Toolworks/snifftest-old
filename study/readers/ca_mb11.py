"""Manitoba, provincial general election of 4 October 2011 (40th), Elections Manitoba "Excel format, zipped" results by voting area: 40GE.zip holds ONE Excel 97-2003 workbook
("2011 Election Results by ED.xls": a "Summary" sheet and one sheet per electoral division, 57 of them). arg: ca-mb-2011-10-04. The .xls is read with the repository's own _xls.py
(no library installed; LibreOffice is on the machine but is not called from a reader).
Layout of a division sheet: four caption rows (name, "Total votes cast", "Registered voters", "Turnout"), a header row (in a few sheets, e.g. Dauphin, "Voting Area" sits one cell to the right of where the data row's area number is; the header is found by its "Rejected" cell; "Voting Area", "Voting Place", one cell per candidate "FAMILY,\\n Given (PARTY)",
 Rejected, Declined, "Total Ballots Cast", "Registered Voters"), then one row per voting area (a number) and the special voting (Abs, Hmbd, SBB, Adv..., NR ...), and a final "Totals" row.
Kind races. Style = municipality = the electoral division (the sheet's name); the file has no area between the voting area and the division.
Poll (rule 1) = one row between the header and the Totals row that has a count in a candidate cell: a numbered voting area, or one row of the special voting.
Dropped: the Totals row (the publisher's own figure the reader adds up against), the caption and header rows, blank rows. Nothing else is dropped.
Poll id = division + label + voting place.
Options: one column per party label = the text in the heading's last brackets, the part before "/"; "Ind." and any label two candidates of one division share are summed in "other candidates";
 NaN where the division had no such candidate. Rejected and Declined are not options.
Type of poll: no column; from the label as published, as in ca_mb.py: a number -> "voting area"; IMVS / Institutional -> "institutional moving"; ADV -> "advance"; Abs, Hmbd -> "absentee / homebound";
 Write-in, SBB -> "write-in"; Non Resident / NR -> "non-resident advance"; anything else -> "other special".
Blank cells: a candidate, Rejected or Declined cell left empty in a poll row is read as 0 and counted in facts. NaN means only "not on the ballot".
Totals: (1) each sheet's poll rows added up against the sheet's Totals row (candidates, rejected, declined: equal in every division; total ballots cast and registered voters: equal except where the publisher left a Total Ballots Cast cell blank or a Registered Voters cell differs, listed in facts); (2) the workbook's "Summary" sheet
 (registered voters and votes cast by division) against the Totals rows; (3) the publisher's PDF "Summary of Results" (PDF_Summary_GE2011.pdf in the folder), whose provincial "Totals" row
 was typed in below: registered voters, votes cast, rejected, declined and the party totals (CPC-M 179, GPM 10,886, Ind. 215, Lib. 32,418, NDP 199,069, PC 188,535)."""
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _xls  # noqa: E402

OFFICIAL = dict(registered=777054, cast=433346, rejected=1604, declined=440, parties={"CPC-M": 179, "GPM": 10886, "Ind.": 215, "Lib.": 32418, "NDP": 199069, "PC": 188535})
NO_PARTY = ("IND.", "IND", "")
OTHER = "other candidates"
HEAD = re.compile(r"\(([^()]*)\)\s*$")


def _t(x):
    return "" if x is None else re.sub(r"\s+", " ", str(x)).strip()


def _n(x):
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return x
    if isinstance(x, str) and re.fullmatch(r"\d{1,3}(,\d{3})+|\d+", x.strip()):
        return int(x.replace(",", ""))
    return None


def _type(label):
    u = label.strip().upper()
    if re.fullmatch(r"\d+(\.0)?", u):
        return "voting area"
    if u.startswith("IMVS") or u.startswith("INSTITUTIONAL"):
        return "institutional moving"
    if u.startswith("ADV"):
        return "advance"
    if u.startswith("ABS") or u.startswith("HMBD"):
        return "absentee / homebound"
    if u.startswith("WRITE") or u == "SBB":
        return "write-in"
    if u.startswith("NON RES") or u.startswith("NON-RES") or u == "NR":
        return "non-resident advance"
    if u.startswith("BALLOTS CAST OUTSIDE"):
        return "outside the division"
    return "other special"


def _label(x):
    n = _n(x)
    if isinstance(n, float) and n == int(n):
        n = int(n)
    return _t(n if n is not None else x)


def read(root, arg="ca-mb-2011-10-04"):
    arg = arg or "ca-mb-2011-10-04"
    with zipfile.ZipFile(Path(root) / arg / "40GE.zip") as z:
        S = _xls.sheets(z.read(next(m for m in z.namelist() if m.lower().endswith(".xls"))))
    ids, style, grp, rows = [], [], [], []
    order, shared, by_label = [], set(), Counter()
    tv, tr = [], []                                              # the row's own Total Ballots Cast and Registered Voters cells (turnout key)
    blank = n_div = n_cand = n_ind = div_equal = cast_blank = cast_bad = 0; diffs = []; rej = dec = cast = reg = 0
    summ = {k: (r[1], r[2]) for k, r in ((_t(r[0]), r) for r in S["Summary"][1:]) if k}
    summ_diff = []
    for sn, R in S.items():
        if sn == "Summary":
            continue
        hi = next(i for i, r in enumerate(R) if any(_t(c).startswith("Rejected") for c in r))
        h = R[hi]
        jr = next(j for j, x in enumerate(h) if _t(x).startswith("Rejected"))
        jd = next(j for j, x in enumerate(h) if _t(x).startswith("Declined"))
        jc = next(j for j, x in enumerate(h) if _t(x).startswith("Total Ballots"))
        jg = next(j for j, x in enumerate(h) if _t(x).startswith("Registered"))
        cc = list(range(2, jr))
        labels = []
        for j in cc:
            m = HEAD.search(_t(h[j]))
            labels.append(m.group(1).split("/")[0].strip() if m else "")
        cols = [OTHER if lab.upper() in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab.upper() not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab.upper() in NO_PARTY for lab in labels); n_div += 1
        own = np.zeros(len(cc) + 4); total = None; seen = set()
        for r in R[hi + 1:]:
            r = list(r) + [None] * (jg + 1 - len(r))
            a = _t(r[0]); b = _t(r[1])
            if b.startswith("Totals") and not a:
                total = r; break
            if not a and not b:
                continue
            if _n(r[cc[0]]) is None:
                continue                                              # a caption or stray row without a count
            cells = [r[j] for j in cc] + [r[jr], r[jd]]
            blank += sum(_n(x) is None for x in cells)
            v = [_n(x) or 0 for x in cells]
            lab = _label(r[0])
            if _n(r[jc]) is None:
                cast_blank += 1
            elif sum(v) != _n(r[jc]):
                cast_bad += 1
            pid = f"{sn}|{lab}|{b}"; k = 2
            while pid in seen:
                pid = f"{sn}|{lab}|{b}|{k}"; k += 1
            seen.add(pid)
            d = {}
            for c, l2, x in zip(cols, labels, v[:len(cc)]):
                d[c] = d.get(c, 0) + x; by_label[l2] += x
            own += v + [_n(r[jc]) or 0, _n(r[jg]) or 0]
            tv.append(float(_n(r[jc])) if _n(r[jc]) is not None else np.nan)
            tr.append(float(_n(r[jg])) if _n(r[jg]) else np.nan)      # blank or 0 = no figure
            ids.append(pid); style.append(sn); grp.append(_type(lab)); rows.append(d)
        assert total is not None, sn
        want = np.array([_n(total[j]) or 0 for j in cc] + [_n(total[jr]) or 0, _n(total[jd]) or 0, _n(total[jc]) or 0, _n(total[jg]) or 0], float)
        ok = bool((own == want).all()); div_equal += ok
        if not ok:
            diffs.append((sn, [int(x) for x in own - want]))
        rej += _n(total[jr]) or 0; dec += _n(total[jd]) or 0; cast += _n(total[jc]) or 0; reg += _n(total[jg]) or 0
        s = summ.get(sn)
        if s is None or (_n(s[0]), _n(s[1])) != (_n(total[jg]), _n(total[jc])):
            summ_diff.append((sn, s, (_n(total[jg]), _n(total[jc]))))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    party = {k: int(v) for k, v in by_label.items()}
    pdf = OFFICIAL["parties"]
    pdf_ok = all(party.get(k, party.get(k.rstrip("."), None)) == v for k, v in pdf.items() if k != "Ind.") and party.get("Ind.", party.get("IND", 0)) == pdf["Ind."]
    facts = {"divisions": n_div, "polls": n, "candidates": n_cand, "dropped": f"{n_div} Totals rows (one per division sheet)", "blank_cells_in_poll_rows_read_as_0": int(blank),
             "divisions_where_the_poll_rows_add_up_to_the_sheet's_own_Totals_row": f"{div_equal} of {n_div}", "differences (division, polls minus Totals row)": diffs,
             "polls_whose_Total_Ballots_Cast_cell_is_blank (the cell, not a candidate count; the Totals-row differences above are in this column and in Registered Voters)": cast_blank,
             "polls_where_candidates+rejected+declined_differ_from_a_filled_Total_Ballots_Cast_cell": cast_bad,
             "Summary_sheet_(registered, votes cast) differs from the Totals rows in": summ_diff,
             "registered_voters_sum_of_Totals_rows": int(reg), "votes_cast_sum_of_Totals_rows": int(cast), "rejected": int(rej), "declined": int(dec),
             "publisher's_PDF_provincial_row (registered, cast, rejected, declined)": (OFFICIAL["registered"], OFFICIAL["cast"], OFFICIAL["rejected"], OFFICIAL["declined"]),
             "PDF_provincial_row_equals_this_table's_sums": bool((reg, cast, rej, dec) == (OFFICIAL["registered"], OFFICIAL["cast"], OFFICIAL["rejected"], OFFICIAL["declined"])),
             "party_totals_by_label": party, "PDF_party_totals": pdf, "party_totals_equal_the_PDF": bool(pdf_ok),
             "valid_votes": int(np.nansum(V)), "types_of_poll": dict(Counter(grp)),
             "other_candidates": f"{n_ind} candidates labelled Ind.; party labels shared by two candidates of a division: {sorted(shared)}"}
    return {"turnout": {"registered": np.array(tr, float), "voters": np.array(tv, float)}, "name": arg, "tested_on": "Manitoba, provincial general election, 4 October 2011, by voting area", "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
