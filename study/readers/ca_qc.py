"""Quebec, provincial general election of 5 October 2026, Elections Quebec "Resultats par bureau de vote" (resultats-bureau-vote.zip, page
https://www.electionsquebec.qc.ca/comprendre/comprendre-le-vote/resultats-electoraux-provinciaux-par-bureau-de-vote/), read from the extracted folder: one semicolon
CSV per electoral division (ISO 8859 text; name "<Division>_dge-80.10.csv"). arg: the data folder's name (ca-qc-2026-10-05); the CSVs are in its extracted/ folder.
Layout of a file: a header row "Code;Circonscription;Date scrutin;Etendue;Nom des municipalites;Secteur;Regroupement;Section de vote;Electeurs inscrits;<one cell
per candidate "Family Given PARTY">;Bulletins valides;Bulletins rejetes;" (the number of candidates differs by division), then one row per polling division (Section de vote
filled in; the municipality in column 5), then rows without a section for special voting (itinerant and home voting, voting at the returning officer's office, outside the
division and outside Quebec, prisoners, care homes, schools, advance polls by group "BVA<n>: SV no a to b", mail), then "Total de la circonscription" (the publisher's own
figure the reader adds up against) and a short line "Majorite en faveur de ...: n" (dropped).
Kind races. Style = municipality = the electoral division; the file's municipality column is part of the poll id, not a grouping.
Poll (rule 1) = every row with a count between the header and the Total row: a polling division, and each row of special voting (each its own poll, with its own type).
  Dropped: the Total row, the Majorite line, the header. Poll id = division | municipality | section (special rows: division | label).
Options: party label = the last word of the candidate cell exactly as published ("PLQ/QLP", "PCQ/CPQ" and "PCQ" are three labels; they are not merged); "Ind." and any label two candidates of a division share
  are summed in "other candidates"; NaN where a division had no such candidate. Labels are kept as published: CAQ (3 divisions) and ECF-CAQ (the rest) are two labels, PCQ/CPQ and PCQ are two labels, PCOQ another.
Type of poll: from the row: a section number -> "polling division"; "BVA..." -> "advance group"; "Vote itinerant" -> "itinerant / home"; "Vote au bureau du directeur" -> "returning officer's office";
  "hors circonscription" -> "outside the division"; "hors Quebec" -> "outside Quebec"; "detenus" -> "prisoners"; "installation d'hebergement" -> "care homes"; "etablissements d'enseignement" -> "schools";
  "par correspondance" -> "mail"; "region eloignee" -> "remote itinerant"; anything else -> "other special".
Blank cells: none expected in count cells; a blank in a poll row would be NaN-free 0 and is counted in facts.
Turnout: registered = the row's "Electeurs inscrits" (0 where the file states 0, as for outside-the-division voting); voters = valid + rejected ballots.
Totals: each division's polls added up against its own Total row (every candidate, valid, rejected, registered). No provincial summary file was fetched: the provincial figure here is only the sum of the divisions' own Total rows."""
import csv
import glob
import re
from collections import Counter
from pathlib import Path

import numpy as np

FILES = {"ca-qc-2026-10-05": "Quebec, provincial general election, 5 October 2026, by polling division (section de vote)"}
NO_PARTY = ("Ind.", "IND", "Ind", "IND.")
OTHER = "other candidates"


def _num(x):
    x = x.strip()
    return int(x) if re.fullmatch(r"\d+", x) else None


def _type(sec, label):
    if sec:
        return "polling division"
    u = label.upper()
    for k, t in (("BVA", "advance group"), ("REGION", "remote itinerant"), ("ITIN", "itinerant / home"), ("BUREAU DU DIRECTEUR", "returning officer's office"),
                 ("HORS CIRCONSCRIPTION", "outside the division"), ("HORS QU", "outside Quebec"), ("TENUS", "prisoners"), ("HEBERGEMENT", "care homes"),
                 ("HÉBERGEMENT", "care homes"), ("ENSEIGNEMENT", "schools"), ("CORRESPONDANCE", "mail")):
        if label.upper().startswith("VOTE ITINÉRANT EN R") or label.upper().startswith("VOTE ITINERANT EN R"):
            return "remote itinerant"
        if k in u:
            return t
    return "other special"


def read(root, arg="ca-qc-2026-10-05"):
    arg = arg or "ca-qc-2026-10-05"
    what = FILES[arg]
    files = sorted(glob.glob(str(Path(root) / arg / "extracted" / "*.csv")))
    ids, style, grp, rows, reg, vot = [], [], [], [], [], []
    order, shared, by_label = [], set(), Counter()
    n_div = div_equal = n_cand = n_ind = blank = 0; diffs = []; seen_all = set()
    tot_valid = tot_rej = tot_reg = 0; no_total = []
    for fp in files:
        with open(fp, encoding="cp1252", newline="") as f:
            R = list(csv.reader(f, delimiter=";"))
        h = R[0]
        jv = next(j for j, x in enumerate(h) if x.startswith("Bulletins valides"))
        jr = next(j for j, x in enumerate(h) if x.startswith("Bulletins rejet"))
        cc = list(range(9, jv))
        assert h[8].lower().startswith("\xe9lecteurs inscrits") or "inscrits" in h[8].lower(), h[8]
        labels = [h[j].split()[-1].strip() for j in cc]
        div = R[1][1].strip()
        cols = [OTHER if lab in NO_PARTY or labels.count(lab) > 1 else lab for lab in labels]
        order += [c for c in cols if c not in order]
        shared |= {lab for lab in labels if lab not in NO_PARTY and labels.count(lab) > 1}
        n_cand += len(labels); n_ind += sum(lab in NO_PARTY for lab in labels); n_div += 1
        own = np.zeros(len(cc) + 3); total = None; seen = set()
        for r in R[1:]:
            if len(r) <= 9:
                continue                                        # the "Majorite en faveur de ..." line
            sec = r[7].strip(); label = r[4].strip()
            if label.startswith("Total de la circonscription"):
                total = [_num(r[j]) or 0 for j in cc] + [_num(r[jv]) or 0, _num(r[jr]) or 0, _num(r[8]) or 0]; continue
            cells = [_num(r[j]) for j in cc] + [_num(r[jv]), _num(r[jr]), _num(r[8])]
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
    facts = {"divisions_read": n_div, "polls": n, "candidates": n_cand,
             "blank_cells_in_poll_rows_read_as_0": int(blank),
             "divisions_where_the_poll_rows_add_up_to_the_file's_own_Total_row (candidates, valid, rejected, registered)": f"{div_equal} of {n_div}",
             "divisions_differing (division, polls minus Total row)": diffs, "divisions_without_a_Total_row": no_total,
             "valid_votes_in_table": int(np.nansum(V)), "sum_of_divisions'_own_Total_rows_valid": int(tot_valid), "rejected_in_table_vs_Total_rows": [int(np.sum(vot) - np.nansum(V)), int(tot_rej)],
             "registered_in_table_vs_Total_rows": [int(np.sum(reg)), int(tot_reg)],
             "totals_by_label": {k: int(v) for k, v in by_label.items()},
             "other_candidates": f"{n_ind} candidates labelled Ind.; party labels shared by two candidates of a division: {sorted(shared)}",
             "types_of_poll": dict(Counter(grp)),
             "official_source": "each division's own 'Total de la circonscription' row; no provincial summary fetched"}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": list(style),
            "grp": grp, "style": style, "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
