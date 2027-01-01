"""Manitoba, provincial general elections of 2023, 2019 and 2016, Elections Manitoba "Excel format, zipped" results by voting area: the zip
(43GE.zip, 42GE.zip, 41GE.zip) holds one workbook per electoral division (57 of them), one row per voting area, then rows for the special
voting (institutional moving polls, advance, absentee / homebound, write-in, non-resident advance...). arg: the data folder's name
(ca-mb-2023-10-03, ca-mb-2019-09-10, ca-mb-2016-04-19).
Three layouts, found by looking for the header row (the row that has two or more cells of the form "NAME, Given\\n(PARTY)"):
 2023: sheet " Results by Polling Place" (not read: places hold several voting areas) and sheet "Results by Voting Area": label in column A, candidates, Rejected, Declined,
       Total, Final Number of Registered Voters; the last row is TOTAL.
 2019: one sheet; the label of the row (voting area number, or "Advance 1/Par anticipation 1" ...) in column D, the voting place in column I, candidates from column Q; last row "FINAL TOTAL / TOTAL FINAL".
 2016: one sheet; voting area in column A ("1", "Adv-9", "NR", "Abs", "Hmbd", "SBB"), voting place in column B; last row "Totals", then a Turnout row.
Kind races. Style = municipality = the electoral division (the workbook's file name); the file has no area between the voting area and the division.
Poll (rule 1) = one row between the header and the total row that has a count in the first candidate cell: a numbered voting area, or one row of the special voting.
  Dropped: the total row (the publisher's own figure the reader adds up against), the 2016 Turnout row, the header and blank rows; and, in 2019, the rows of an
  institutional voting place that carry a note in place of counts ("Votes cast here are counted with write-in ballots in their home electoral division"; counted in facts).
  Nothing else is dropped.
Poll id = division + label (+ the voting place in 2019 and 2016).
Options: one column per party label = the text in the heading's last parentheses, the part before "/" (so "(NDP/NPD)" is NDP, "(MLP/PLM)" is MLP);
  "Ind." and any label two candidates of one division share are summed in "other candidates"; NaN where the division had no such candidate.
  Rejected and Declined are not options. The party labels differ a little by year ("Lib." 2019 and 2016, "MLP" 2023).
Type of poll: no column. From the label as published (the first one where several are reported together, "12/13", "14/Adv-2"): a number, also with a letter for a split
  voting area (12A, 12B) -> "voting area"; IMVS or "Institutional Moving" -> "institutional moving"; IVS or "Institutional" -> "institutional"; ADV / "Advance" -> "advance";
  Abs / "ABSENTEE" -> "absentee / homebound"; Hmbd / "Homebound" -> "absentee / homebound"; "Write-In" / SBB -> "write-in"; "Non Resident" / NR -> "non-resident advance"
  ("NON-RESIDENT INSTITUTIONAL", one row in 2023 -> "non-resident institutional");
  "BALLOTS CAST OUTSIDE OF ELECTORAL DIVISION" -> "outside the division"; anything else -> "other special".
Text cells: a few cells hold a number as text with a thousands comma ("4,734"); they are read as numbers and counted in facts.
Blank cells: a candidate, Rejected or Declined cell left empty in a poll row is read as 0 and counted in facts. NaN means only "not on the ballot".
Totals: each workbook's own total row (polls added up against it, division by division) and the publisher's PDF "Results summary" (PDF_Summary_GEyyyy.pdf in the folder)
  whose provincial row was typed in below: registered voters, votes cast (= valid + rejected + declined), rejected, declined, and the party totals."""
import io
import re
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import openpyxl

FILES = {"ca-mb-2023-10-03": ("43GE.zip", "Manitoba, provincial general election, 3 October 2023, by voting area"),
         "ca-mb-2019-09-10": ("42GE.zip", "Manitoba, provincial general election, 10 September 2019, by voting area"),
         "ca-mb-2016-04-19": ("41GE.zip", "Manitoba, provincial general election, 19 April 2016, by voting area")}
# the provincial row of the publisher's PDF_Summary (Results summary), typed in: votes cast, rejected, declined, party totals (as printed, order not used)
OFFICIAL = {"ca-mb-2023-10-03": dict(registered=884864, cast=489208, rejected=882, declined=2492, parties=[461, 3584, 1383, 3727, 51634, 221695, 203350]),
            "ca-mb-2019-09-10": dict(registered=870137, cast=478926, rejected=2336, declined=1159, parties=[854, 214, 69497, 150016, 222569, 30295, 647, 1339]),
            "ca-mb-2016-04-19": dict(registered=772877, cast=443861, rejected=2590, declined=4023, parties=[305, 22188, 2032, 62973, 4887, 112748, 232115])}
NO_PARTY = ("Ind.", "IND", "Ind", "IND.")
OTHER = "other candidates"
HEAD = re.compile(r"\n\(([^()]*)\)\s*$")


def _n(x):
    """A cell the workbook stores as text ("4,734", "12") is read as the number it shows."""
    if isinstance(x, str) and re.fullmatch(r"\d{1,3}(,\d{3})+|\d+", x.strip()):
        return int(x.replace(",", ""))
    return x


def _type(label):
    u = label.strip().upper()
    if re.fullmatch(r"\d+[A-Z]?", u):                        # 12, and 12A / 12B (a voting area split in two, 2019 and 2016)
        return "voting area"
    if u.startswith("IMVS") or u.startswith("INSTITUTIONAL MOVING"):
        return "institutional moving"
    if u.startswith("IVS") or u.startswith("INSTITUTIONAL"):
        return "institutional"
    if u.startswith("ADV"):
        return "advance"
    if u.startswith("ABS") or u.startswith("HMBD") or u.startswith("HOMEBOUND"):
        return "absentee / homebound"
    if u.startswith("WRITE") or u == "SBB":
        return "write-in"
    if u.startswith("NON RES") or u.startswith("NON-RES") or u == "NR":
        return "non-resident institutional" if "INSTITUTIONAL" in u else "non-resident advance"
    if u.startswith("BALLOTS CAST OUTSIDE"):
        return "outside the division"
    return "other special"


def read(root, arg="ca-mb-2023-10-03"):
    arg = arg or "ca-mb-2023-10-03"
    zname, what = FILES[arg]
    ids, style, grp, rows = [], [], [], []
    order, shared, by_label = [], set(), Counter()
    tv, tr = [], []                                              # the row's own Total cell (votes cast) and registered-voters cell, for the turnout key
    blank = div_equal = n_div = n_cand = n_ind = nstr = note_rows = 0; diffs = []; rej_sum = dec_sum = tot_sum = 0; total_cells_ok = 0; counted = 0
    with zipfile.ZipFile(Path(root) / arg / zname) as z:
        members = sorted(m for m in z.namelist() if m.lower().endswith(".xlsx") and not m.startswith("__MACOSX"))
        for m in members:
            wb = openpyxl.load_workbook(io.BytesIO(z.read(m)), data_only=True)
            ws = wb["Results by Voting Area"] if "Results by Voting Area" in wb.sheetnames else wb[wb.sheetnames[0]]
            R = [[_n(x) for x in r] for r in ws.iter_rows(values_only=True)]
            texty = sum(isinstance(x, str) and re.fullmatch(r"\d{1,3}(,\d{3})+", x.strip()) is not None for r in ws.iter_rows(values_only=True) for x in r)
            nstr += texty
            hi = next(i for i, r in enumerate(R) if sum(isinstance(x, str) and HEAD.search(x) is not None for x in r) >= 2)
            h = R[hi]
            cc = [j for j, x in enumerate(h) if isinstance(x, str) and HEAD.search(x)]
            labels = [HEAD.search(h[j]).group(1).split("/")[0].strip() for j in cc]
            jr = next(j for j, x in enumerate(h) if isinstance(x, str) and x.strip().upper().startswith("REJECTED"))
            jd = next(j for j, x in enumerate(h) if isinstance(x, str) and x.strip().upper().startswith("DECLINED"))
            jt = next(j for j, x in enumerate(h) if isinstance(x, str) and x.replace("\n", " ").strip().upper().startswith("TOTAL"))
            jg = next((j for j, x in enumerate(h) if isinstance(x, str) and "REGISTERED" in x.upper()), None)
            first = min(cc)
            lab_cols = [j for j in range(first) if any(isinstance(r[j], (str, int, float)) and r[j] not in (None, "") for r in R[hi + 1:hi + 6])]
            cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
            order += [c for c in cols if c not in order]
            shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
            n_cand += len(labels); n_ind += sum(lab in NO_PARTY for lab in labels)
            ed = re.sub(r"_VotesReceived.*$", "", Path(m).name).replace("_", " ").strip()
            own = np.zeros(len(cc) + 2); total = None; seen = set(); n_div += 1
            for r in R[hi + 1:]:
                lab_txt = [str(r[j]).strip() for j in lab_cols if r[j] not in (None, "")]
                head_txt = " ".join(lab_txt).upper()
                if re.match(r"^(FINAL TOTAL|TOTAL|TOTALS)\b", head_txt):
                    total = [r[j] or 0 for j in cc] + [r[jr] or 0, r[jd] or 0]; continue
                if not lab_txt or "TURNOUT" in head_txt:
                    continue
                if not isinstance(r[cc[0]], (int, float)):
                    # 2019: an institutional row that carries a note in place of counts ("Votes cast here are counted with write-in ballots in
                    # their home electoral division"). A row with a count in any other candidate cell must not be passed over.
                    assert not any(isinstance(r[j], (int, float)) for j in cc), (ed, lab_txt)
                    note_rows += 1
                    continue
                cells = [r[j] for j in cc] + [r[jr], r[jd]]
                blank += sum(x is None for x in cells)
                v = [x or 0 for x in cells]
                label = lab_txt[0]
                pid = f"{ed}|{label}" + (f"|{lab_txt[1]}" if len(lab_txt) > 1 and len(lab_cols) > 1 else "")
                assert pid not in seen, pid
                seen.add(pid)
                d = {}
                for c, lab, x in zip(cols, labels, v[:len(cc)]):
                    d[c] = d.get(c, 0) + x; by_label[lab] += x
                own += v
                rej_sum += v[-2]; dec_sum += v[-1]; tot_sum += (r[jt] or 0); counted += 1
                total_cells_ok += (sum(v) == (r[jt] or 0))
                tv.append(float(r[jt]) if isinstance(r[jt], (int, float)) else np.nan)
                tr.append(float(r[jg]) if jg is not None and isinstance(r[jg], (int, float)) and r[jg] > 0 else np.nan)   # 0 = no figure (special voting)
                ids.append(pid); style.append(ed); grp.append(_type(label.split("/")[0])); rows.append(d)
            ok = total is not None and bool((own == np.array(total, float)).all())
            div_equal += ok
            if not ok:
                diffs.append((ed, [int(x) for x in own - np.array(total if total else [0] * len(own), float)]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    off = OFFICIAL[arg]
    valid = int(np.nansum(V))
    mine_totals = sorted(int(x) for x in by_label.values())
    facts = {"divisions_read": n_div, "polls": n, "candidates": n_cand,
             "rows_with_a_label_and_a_note_in_place_of_counts_dropped (2019: votes counted with write-in ballots in the home division)": int(note_rows),
             "blank_cells_in_poll_rows_read_as_0": int(blank), "cells_stored_as_text_with_a_thousands_comma_read_as_numbers": int(nstr),
             "divisions_where_the_poll_rows_add_up_to_the_workbook's_own_total_row": f"{div_equal} of {n_div}",
             "divisions_differing (division, polls minus total row, by column [candidates..., rejected, declined])": diffs,
             "poll_rows_where_candidates+rejected+declined equal the row's Total": f"{total_cells_ok} of {counted}",
             "valid_votes": valid, "rejected": int(rej_sum), "declined": int(dec_sum),
             "official_votes_cast": off["cast"], "this_table_valid+rejected+declined": valid + int(rej_sum) + int(dec_sum),
             "official_rejected": off["rejected"], "official_declined": off["declined"],
             "official_party_totals_found_among_this_table's_label_totals": f"{sum(x in mine_totals for x in off['parties'])} of {len(off['parties'])} (official {sorted(off['parties'])}; this table {mine_totals})",
             "totals_by_label": {k: int(v) for k, v in by_label.items()},
             "other_candidates": f"{n_ind} candidates labelled {' / '.join(NO_PARTY)}; party labels shared by two candidates of a division: {sorted(shared)}",
             "types_of_poll": dict(Counter(grp)),
             "official_source": "PDF_Summary_GEyyyy.pdf in the folder (provincial row typed in)"}
    return {"turnout": {"registered": np.array(tr, float), "voters": np.array(tv, float)}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style), "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
