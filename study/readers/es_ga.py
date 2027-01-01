"""Galicia (Spain), Parliament of Galicia, 18 February 2024, results by polling table (mesa). arg: none (folder es-ga-2024-02-18).
Source: Xunta de Galicia open data (abertos.xunta.gal), "Escrutinio definitivo", one semicolon CSV per province (mesas_ACoruna, mesas_Lugo, mesas_Ourense, mesas_Pontevedra), Latin-1.
Columns read by header name: Cod Cir (province), Cod Con (municipality), Concello, Mesa, Censo, Censo Total, Votos Totais, Votos nulos, Votos brancos, Abstencion, Votos Validos, Votos Candidaturas, then one column per list.
Poll = a mesa row: province code | municipality code | mesa. Mesa codes repeat across municipalities, so the three together are the id. The last row of each file is "Total" (dropped as a poll, used as the office's own totals).
The "Residentes ausentes" rows (municipality code 990, mesas 99-xxx-U: electors resident abroad, one set per province) are polls of the file; those that the file states as all zeros (no electors, no votes) are kept as 0, since the file
states them. Options = the lists in file order, merged over the four files (the list DO is on the ballot in Ourense province only: NaN in the other provinces). Blank, null and invalid votes are not options. No cell is blank.
Style = province (one ballot per province, the lists differ); type of poll = style (all four provinces have at least 150 mesas). Municipality = province code + municipality code. Kind = lists, ref None.
Totals: each file's Total row gives the office's own figure for every list and for Censo, Votos Totais, nulos, brancos, validos; facts says whether the sums of mesas equal them, and whether valid = candidaturas + brancos and
Votos Candidaturas = sum of lists at each mesa (counted, not enforced).
turnout: registered = Censo Total, voters = Votos Totais."""
import csv
import io
import re
import unicodedata
from pathlib import Path

import numpy as np

FILES = [("C", "mesas_ACoruna.csv"), ("L", "mesas_Lugo.csv"), ("O", "mesas_Ourense.csv"), ("P", "mesas_Pontevedra.csv")]
PROVINCE = {"C": "A Coruna", "L": "Lugo", "O": "Ourense", "P": "Pontevedra"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def read(root, arg=None):
    b = Path(root) / "es-ga-2024-02-18"
    rows_all, total_rows, opts, fixed = [], {}, [], {}
    for tag, fn in FILES:
        t = (b / fn).read_bytes().decode("latin-1")
        rows = [r for r in csv.reader(io.StringIO(t), delimiter=";") if any(c.strip() for c in r)]
        hdr = [c.strip() for c in rows[0]]
        nh = [_norm(c) for c in hdr]
        ix = {k: nh.index(k) for k in ("codcir", "codcon", "concello", "mesa", "censo", "censototal", "votostotais", "votosnulos", "votosbrancos", "abstencion", "votosvalidos", "votoscandidaturas")}
        first = ix["votoscandidaturas"] + 1
        lists = [(hdr[j], j) for j in range(first, len(hdr))]
        for name, _ in lists:
            if name not in opts:
                opts.append(name)
        for r in rows[1:]:
            assert len(r) == len(hdr), (fn, r[:5])
            if r[0].strip() == "Total":
                total_rows[tag] = (r, lists, ix); continue
            rows_all.append((tag, r, lists, ix))
    # option order: file order, DO placed where Ourense's own file (alphabetical) puts it
    order = [o for o in ["BNG", "DO", "ECG", "ESCANOS EN BRANCO", "PACMA", "PODEMOS-ALIANZA VERDE", "PP", "PSdeG-PSOE", "PUM+J", "SUMAR GALICIA", "VOX"] if o in opts]
    assert sorted(order) == sorted(opts), (order, opts)
    opts = order
    n = len(rows_all)
    num = lambda x: np.nan if x.strip() == "" else float(x)
    ids, muni, style, V = [], [], [], np.full((n, len(opts)), np.nan)
    reg, vot = np.full(n, np.nan), np.full(n, np.nan)
    ident_cand = ident_valid = 0
    for i, (tag, r, lists, ix) in enumerate(rows_all):
        ids.append("|".join([tag, r[ix["codcon"]].strip(), r[ix["mesa"]].strip()]))
        muni.append(tag + "|" + r[ix["codcon"]].strip())
        style.append(PROVINCE[tag])
        for name, j in lists:
            V[i, opts.index(name)] = num(r[j])
        reg[i] = num(r[ix["censototal"]]); vot[i] = num(r[ix["votostotais"]])
        s = np.nansum([num(r[j]) for _, j in lists])
        ident_cand += int(s != num(r[ix["votoscandidaturas"]]))
        ident_valid += int(num(r[ix["votosvalidos"]]) != num(r[ix["votoscandidaturas"]]) + num(r[ix["votosbrancos"]]))
    assert len(set(ids)) == n, "poll ids repeat"
    ids = np.array(ids); tagv = np.array([r[0] for r in rows_all])
    # office's own totals vs sums of mesas (per file)
    cmp = {}; bad = 0; cells = 0
    for tag, (r, lists, ix) in total_rows.items():
        m = tagv == tag
        for name, j in lists:
            cells += 1; bad += int(np.nansum(V[m, opts.index(name)]) != num(r[j]))
        for key, label in (("censototal", "Censo Total"), ("votostotais", "Votos Totais")):
            arr = reg if key == "censototal" else vot
            cells += 1; bad += int(np.nansum(arr[m]) != num(r[ix[key]]))
        for key in ("votosnulos", "votosbrancos", "votosvalidos", "votoscandidaturas", "abstencion"):
            col = np.array([num(x[1][ix[key]]) for x in rows_all if x[0] == tag])
            cells += 1; bad += int(col.sum() != num(r[ix[key]]))
    cnt = {k: int((np.array(style) == k).sum()) for k in set(style)}
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    facts = {"files": [f for _, f in FILES], "rows_in_files_incl_total_rows": n + len(total_rows), "total_rows_dropped": len(total_rows), "polls": n,
             "polls_by_province": cnt, "all_zero_rows_kept": int(((reg == 0) & (vot == 0)).sum()),
             "own_totals_compared": "each file's Total row: every list, Censo Total, Votos Totais, nulos, brancos, validos, candidaturas, abstencion, against the sum of that file's mesas",
             "own_totals_cells_compared": cells, "own_totals_cells_not_equal": bad,
             "mesas_where_list_sum_not_equal_votos_candidaturas": ident_cand, "mesas_where_valid_not_equal_candidaturas_plus_blank": ident_valid,
             "cells_not_on_ballot": int(np.isnan(V).sum()), "party_votes_sum_of_polls": float(np.nansum(V))}
    return {"name": "es-ga-2024-02-18", "tested_on": "Galicia (Spain), Parliament of Galicia, 18 Feb 2024, by mesa", "kind": "lists", "ids": list(ids), "muni": muni, "grp": grp,
            "style": style, "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts, "turnout": {"registered": reg, "voters": vot}}
