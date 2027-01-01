"""Quebec provincial general elections of 3 October 2022 and 1 October 2018, Elections Quebec "Resultats par bureau de vote"
(resultats-bureau-vote.zip, built by the office's results-archive page script from donnees.electionsquebec.qc.ca/production/provincial/resultats/archives/gen<date>/),
read from the extracted folder. arg: "ca-qc-2022-10-03" or "ca-qc-2018-10-01" (default 2022); the files are in <arg>/extracted/.
New reader beside ca_qc.py (which reads the 2026 layout and is unchanged): same rules, with the older files' layout.
Layout of a file: one file per electoral division (125 each); semicolon CSV, Windows-1252 text (2018: 4 divisions, Verdun, Viau, Vimont and Westmount-Saint-Louis,
come as .xlsx with typed cells and the same columns). Header: "Code;Circonscription;Date scrutin;Etendue;Nom des Municipalites;Secteur;Regroupement;S.V.;E.I.;<one cell per
candidate "Family Given PARTY">;B.V.;B.R." (valid and rejected ballots; some 2018 CSVs end with an empty extra cell). Then one row per polling division (S.V. filled in; the
municipality in column 5), then rows without a section for special voting, "Total de la circonscription" (the office's own figure the reader adds up against) and a
"Majorite en faveur de ...: n" line (dropped; in 2022 it is padded with empty cells and must be dropped by its label).
Kind races. Style = municipality = the electoral division. Poll = every row with a count between the header and the Total row (a polling division, and each row of
special voting as its own poll with its own type). Poll id = division | municipality | section (special rows: division | label).
Options: party label = the last word of the candidate cell exactly as published (dots included: "P.L.Q./Q.L.P.", "P.C.Q./C.P.Q." and "P.C.Q./C.P.Q" are different labels,
not merged); "Ind"/"Ind." and any label two candidates of a division share are summed in "other candidates"; NaN where a division had no such candidate.
Type of poll: as ca_qc (a section -> "polling division"; BVA... -> "advance group"; itinerant, returning officer's office, outside the division, outside Quebec,
prisoners, care homes, schools, mail; else "other special").
Blank cells in a poll row count as 0 and are counted in facts. Turnout: registered = the row's E.I. cell; voters = valid + rejected ballots.
Totals: each division's polls added up against its own Total row (every candidate, valid, rejected, registered). No provincial summary file is read here."""
import csv
import glob
import importlib.util
import re
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("reader_ca_qc_base", HERE / "ca_qc.py")
_b = importlib.util.module_from_spec(_s); _s.loader.exec_module(_b)
_type, OTHER = _b._type, _b.OTHER
NO_PARTY = ("Ind.", "IND", "Ind", "IND.")

FILES = {"ca-qc-2022-10-03": "Quebec, provincial general election, 3 October 2022, by polling division (section de vote)",
         "ca-qc-2018-10-01": "Quebec, provincial general election, 1 October 2018, by polling division (section de vote)"}


def _cell(x):
    if x is None:
        return None
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return int(x) if float(x) == int(x) else None
    x = str(x).strip()
    return int(x) if re.fullmatch(r"\d+", x) else None


def _sec(x):
    if x is None:
        return ""
    if isinstance(x, float) and x == int(x):
        x = int(x)
    return str(x).strip()


def _rows(fp):
    if fp.lower().endswith(".xlsx"):
        import openpyxl
        wb = openpyxl.load_workbook(fp, data_only=True, read_only=True)
        out = [["" if c is None else c for c in r] for r in wb.worksheets[0].iter_rows(values_only=True)]
        wb.close()
        return out
    with open(fp, encoding="cp1252", newline="") as f:
        return list(csv.reader(f, delimiter=";"))


def read(root, arg="ca-qc-2022-10-03"):
    arg = arg or "ca-qc-2022-10-03"
    what = FILES[arg]
    files = sorted(glob.glob(str(Path(root) / arg / "extracted" / "*.csv")) + glob.glob(str(Path(root) / arg / "extracted" / "*.xlsx")))
    ids, style, grp, rows, reg, vot = [], [], [], [], [], []
    order, shared, by_label = [], set(), Counter()
    n_div = div_equal = n_cand = n_ind = blank = n_xlsx = 0; diffs = []
    tot_valid = tot_rej = tot_reg = 0; no_total = []; seen_div = Counter()
    for fp in files:
        R = _rows(fp)
        n_xlsx += fp.lower().endswith(".xlsx")
        h = [str(x) for x in R[0]]
        jv = h.index("B.V."); jr = h.index("B.R.")
        assert h[7] == "S.V." and h[8].startswith("\xc9.I"), h[:9]
        cc = list(range(9, jv))
        labels = [h[j].split()[-1].strip() for j in cc]
        div = str(R[1][1]).strip(); seen_div[div] += 1
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab in NO_PARTY for lab in labels); n_div += 1
        own = np.zeros(len(cc) + 3); total = None; seen = set()
        for r in R[1:]:
            r = list(r) + [""] * (jr + 1 - len(r))
            label = str(r[4]).strip()
            if label.startswith("Majorit"):
                continue
            sec = _sec(r[7])
            cells = [_cell(r[j]) for j in cc] + [_cell(r[jv]), _cell(r[jr]), _cell(r[8])]
            if label.startswith("Total de la circonscription"):
                total = [c or 0 for c in cells]; continue
            blank += sum(c is None for c in cells)
            v = [c or 0 for c in cells]
            pid = f"{div}|{label}|{sec}" if sec else f"{div}|{label}"
            assert pid not in seen, pid
            seen.add(pid)
            d = {}
            for c, lab, x in zip(cols, labels, v[:len(cc)]):
                d[c] = d.get(c, 0) + x; by_label[lab] += x
            own += v
            ids.append(pid); style.append(div); grp.append(_type(sec, label)); rows.append(d)
            reg.append(float(v[-1])); vot.append(float(v[-3] + v[-2]))
        if total is None:
            no_total.append(div); continue
        ok = bool((own == np.array(total, float)).all())
        div_equal += ok
        tot_valid += total[-3]; tot_rej += total[-2]; tot_reg += total[-1]
        if not ok:
            diffs.append((div, [int(x) for x in own - np.array(total, float)]))
    opts = [c for c in order if c != OTHER] + ([OTHER] if OTHER in order else [])
    n = len(ids); V = np.full((n, len(opts)), np.nan)
    for i, d in enumerate(rows):
        for c, x in d.items():
            V[i, opts.index(c)] = x
    facts = {"divisions_read": n_div, "of_which_xlsx": n_xlsx, "repeated_division_names": [k for k, v in seen_div.items() if v > 1],
             "polls": n, "candidates": n_cand, "blank_cells_in_poll_rows_read_as_0": int(blank),
             "divisions_where_the_poll_rows_add_up_to_the_file's_own_Total_row (candidates, valid, rejected, registered)": f"{div_equal} of {n_div}",
             "divisions_differing (division, polls minus Total row)": diffs, "divisions_without_a_Total_row": no_total,
             "valid_votes_in_table": int(np.nansum(V)), "sum_of_divisions'_own_Total_rows_valid": int(tot_valid),
             "rejected_in_table_vs_Total_rows": [int(np.sum(vot) - np.nansum(V)), int(tot_rej)],
             "registered_in_table_vs_Total_rows": [int(np.sum(reg)), int(tot_reg)],
             "totals_by_label": {k: int(v) for k, v in by_label.items()},
             "other_candidates": f"{n_ind} candidates labelled Ind/Ind.; party labels shared by two candidates of a division: {sorted(shared)}",
             "types_of_poll": dict(Counter(grp)),
             "official_source": "each division's own 'Total de la circonscription' row; no provincial summary read"}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style),
            "grp": grp, "style": style, "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
