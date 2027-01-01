"""Galicia (Spain), Parliament of Galicia, results by polling table (mesa), the two earlier elections. arg: "2020" (folder es-ga-2020-07-12) or "2016" (folder es-ga-2016-09-25).
New reader beside es_ga (which reads only the 2024 folder); the 2024 reader is untouched. Source: Xunta de Galicia open data (abertos.xunta.gal), CC BY SA 4.0, as the dataset pages state it.

2020: one semicolon CSV per province (mesas_ACoruna, _Lugo, _Ourense, _Pontevedra), text in a DOS or Windows code page (the accents are damaged in the header; columns are therefore read by position:
  0 province code, 1 municipality code, 2 concello, 3 mesa, 4 Censo, 5 Certif. Alta, 6 Certif. Correc., 7 Censo Total, 8 Votos electores, 9 Votos interventores, 10 Votos Totais, 11 nulos, 12 brancos, 13.. one column per list).
  Numbers of 1000 or more are written with a dot as thousands mark ("1.004"); the dot is removed. The last row is "Total" (the office's own sums for that province). Lists differ by province; a list not in a file is NaN there.
  "B.N.G." (A Coruna, Lugo) and "BNG" (Ourense, Pontevedra) are one list; "ESCO-RC-OV-M" (Ourense) is taken as the same coalition as "RECORTES CERO-ESCO-OV-M" (the other files): these two merges are the reader's own.
  Votos Totais = nulos + brancos + sum of lists is counted at each mesa (the file has no valid-votes column).
2016: one semicolon CSV for all Galicia (mesas_Galicia), Windows-1252, columns by header: province code, municipality code, distrito, seccion, mesa, CENSO, VOTOS TOTAIS, abstention, blank, null, candidaturas, valid, then 20 lists.
  The last row is "TOTAL" (the office's own sums for Galicia). The file gives a 0 for a list that is not on the ballot in that province as for a list with no votes: a list whose votes are 0 at every mesa of a province
  is treated as not on the ballot there (NaN). The office's municipality file (concellos_Galicia.csv in the same folder) gives its own sums per municipality, compared in facts.
Poll = a mesa row. "Residentes ausentes" rows (municipality code 990, mesa 99-001-U, electors resident abroad, one per province) are polls of the files and are kept.
Style = province; type of poll = province (all four have at least 150 mesas). Municipality = province code + municipality code. Kind = lists, ref None.
turnout: registered = Censo Total (2020) / CENSO (2016); voters = Votos Totais / VOTOS TOTAIS."""
import csv
import io
import re
import unicodedata
from pathlib import Path

import numpy as np

PROV = {"15": "A Coruna", "27": "Lugo", "32": "Ourense", "36": "Pontevedra"}
F2020 = [("C", "mesas_ACoruna.csv"), ("L", "mesas_Lugo.csv"), ("O", "mesas_Ourense.csv"), ("P", "mesas_Pontevedra.csv")]
TAG = {"C": "A Coruna", "L": "Lugo", "O": "Ourense", "P": "Pontevedra"}
MERGE = {"B.N.G.": "BNG", "ESCO-RC-OV-M": "RECORTES CERO-ESCO-OV-M"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def _num(x):
    x = x.strip()
    return np.nan if x == "" else float(x.replace(".", ""))


def _rows(path):
    t = Path(path).read_bytes().decode("cp1252")
    return [r for r in csv.reader(io.StringIO(t), delimiter=";") if any(c.strip() for c in r)]


def _finish(name, tested, ids, muni, style, opts, V, reg, vot, facts):
    cnt = {k: int((np.array(style) == k).sum()) for k in set(style)}
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    facts = dict(facts, polls=len(ids), polls_by_province=cnt, all_zero_rows_kept=int(((reg == 0) & (vot == 0)).sum()),
                 cells_not_on_ballot=int(np.isnan(V).sum()), party_votes_sum_of_polls=float(np.nansum(V)))
    assert len(set(ids)) == len(ids), "poll ids repeat"
    return {"name": name, "tested_on": tested, "kind": "lists", "ids": list(ids), "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts, "turnout": {"registered": reg, "voters": vot}}


def _read2020(root):
    b = Path(root) / "es-ga-2020-07-12"
    data, totals, opts = [], {}, []
    for tag, fn in F2020:
        rows = _rows(b / fn)
        hdr = [c.strip() for c in rows[0]]
        assert _norm(hdr[4]) == "censo" and _norm(hdr[7]) == "censototal" and _norm(hdr[10]) == "votostotais" and _norm(hdr[11]) == "votosnulos" and _norm(hdr[12]) == "votosbrancos", (fn, hdr[:13])
        lists = [(MERGE.get(h, h), j) for j, h in enumerate(hdr) if j >= 13]
        for nm, _ in lists:
            if nm not in opts:
                opts.append(nm)
        for r in rows[1:]:
            assert len(r) == len(hdr), (fn, r[:5])
            if r[0].strip() == "Total":
                totals[tag] = (r, lists); continue
            data.append((tag, r, lists))
    n = len(data)
    ids, muni, style = [], [], []
    V = np.full((n, len(opts)), np.nan)
    reg, vot = np.full(n, np.nan), np.full(n, np.nan)
    ident = 0
    for i, (tag, r, lists) in enumerate(data):
        ids.append("|".join([tag, r[1].strip(), r[3].strip()])); muni.append(tag + "|" + r[1].strip()); style.append(TAG[tag])
        for nm, j in lists:
            V[i, opts.index(nm)] = _num(r[j])
        reg[i] = _num(r[7]); vot[i] = _num(r[10])
        ident += int(np.nansum([_num(r[j]) for _, j in lists]) + _num(r[11]) + _num(r[12]) != _num(r[10]))
    tagv = np.array([d[0] for d in data]); cells = bad = 0; diffs = []
    for tag, (r, lists) in totals.items():
        m = tagv == tag
        for nm, j in lists:
            cells += 1; bad += int(np.nansum(V[m, opts.index(nm)]) != _num(r[j]))
        for j in (4, 5, 6, 7, 8, 9, 10, 11, 12):
            col = np.array([_num(d[1][j]) for d in data if d[0] == tag]); cells += 1
            if col.sum() != _num(r[j]):
                bad += 1; diffs.append((TAG[tag], hdr[j] if False else j, float(col.sum()), _num(r[j])))
    facts = {"files": [f for _, f in F2020], "total_rows_dropped": len(totals), "rows_in_files_incl_total_rows": n + len(totals),
             "own_totals_compared": "each file's Total row: every list, Censo, Certif. Alta, Certif. Correc., Censo Total, Votos electores, Votos interventores, Votos Totais, nulos, brancos, against the sum of that file's mesas",
             "own_totals_cells_compared": cells, "own_totals_cells_not_equal": bad, "own_totals_differences_province_column_index_sum_total": diffs,
             "mesas_where_lists_plus_blank_plus_null_not_equal_Votos_Totais": ident}
    return _finish("es-ga-2020-07-12", "Galicia (Spain), Parliament of Galicia, 12 Jul 2020, by mesa", ids, muni, style, opts, V, reg, vot, facts)


def _read2016(root):
    b = Path(root) / "es-ga-2016-09-25"
    rows = _rows(b / "mesas_Galicia.csv")
    hdr = [c.strip() for c in rows[0]]
    nh = [_norm(c) for c in hdr]
    assert nh[7] == "censo" and nh[8] == "votostotais" and nh[10] == "votosenbranco" and nh[11] == "votosnulos" and nh[12] == "votosacandidaturas" and nh[13] == "votosvalidos", nh[:14]
    lists = [(hdr[j], j) for j in range(14, 34)]
    assert hdr[34] == "" if len(hdr) > 34 else True
    opts = [h for h, _ in lists]
    tot = [r for r in rows[1:] if r[0].strip().upper() == "TOTAL"]; assert len(tot) == 1
    data = [r for r in rows[1:] if r[0].strip().upper() != "TOTAL"]
    n = len(data)
    ids, muni, style = [], [], []
    V = np.full((n, len(opts)), np.nan)
    reg, vot = np.full(n, np.nan), np.full(n, np.nan)
    ident_cand = ident_valid = ident_tot = 0
    for i, r in enumerate(data):
        p = r[0].strip()
        ids.append("|".join(x.strip() for x in (p, r[2], r[4], r[5], r[6]))); muni.append(p + "|" + r[2].strip()); style.append(PROV[p])
        for k, (_, j) in enumerate(lists):
            V[i, k] = _num(r[j])
        reg[i] = _num(r[7]); vot[i] = _num(r[8])
        ident_cand += int(V[i].sum() != _num(r[12])); ident_valid += int(_num(r[13]) != _num(r[12]) + _num(r[10])); ident_tot += int(_num(r[8]) != _num(r[13]) + _num(r[11]))
    style_a = np.array(style); zero_lists = {}
    for s in PROV.values():
        m = style_a == s
        for k, nm in enumerate(opts):
            if np.nansum(V[m, k]) == 0:
                V[m, k] = np.nan; zero_lists.setdefault(s, []).append(nm)
    # office's own sums: Galicia total row of the mesa file, and the municipality file per municipality
    r0 = tot[0]; cells = bad = 0; diffs = []
    cols = {"CENSO": 7, "VOTOS TOTAIS": 8, "ABSTENCION": 9, "BRANCO": 10, "NULOS": 11, "CANDIDATURAS": 12, "VALIDOS": 13}
    raw = np.array([[_num(r[j]) for j in range(7, 34)] for r in data])
    for k, j in enumerate(range(7, 34)):
        cells += 1
        if raw[:, k].sum() != _num(r0[j]):
            bad += 1; diffs.append(("mesa file Total row", hdr[j][:20], float(raw[:, k].sum()), _num(r0[j])))
    crow = _rows(b / "concellos_Galicia.csv")
    ch = [_norm(c) for c in crow[0]]
    assert ch[4] == "censo" and ch[5] == "totalvotos" and ch[7] == "votosenbranco" and ch[10] == "votosvalidos", ch[:11]
    mc = {}
    for r in crow[1:]:
        if r[0].strip().upper() == "TOTAL": continue
        mc[(r[0].strip(), r[2].strip())] = r
    key = [(m.split("|")[0], m.split("|")[1]) for m in muni]
    mcells = mbad = 0; mgal = 0
    # concellos columns: 4 CENSO, 5 TOTAL VOTOS, 6 ABST, 7 BRANCO, 8 NULOS, 9 CAND, 10 VALIDOS, 11.. lists (20)
    agg = {}
    for i, kx in enumerate(key):
        agg.setdefault(kx, []).append(i)
    msets = set(mc) == set(agg)
    for kx, idx in agg.items():
        r = mc.get(kx)
        if r is None: continue
        for kk, j in enumerate(range(4, 11)):
            mcells += 1; mbad += int(raw[idx, kk].sum() != _num(r[j]))
        for kk in range(20):
            mcells += 1; mbad += int(np.nansum(np.where(np.isnan(V[idx, kk]), 0, V[idx, kk])) != _num(r[11 + kk]))
    facts = {"files": ["mesas_Galicia.csv", "concellos_Galicia.csv"], "total_rows_dropped": 1, "rows_in_mesa_file_incl_total_row": n + 1,
             "own_totals_compared": "mesa file's TOTAL row (Galicia): CENSO, VOTOS TOTAIS, abstention, blank, null, candidaturas, valid and the 20 lists, against the sum of all mesas; AND the municipality file's row for each municipality (same columns) against the sum of that municipality's mesas",
             "own_totals_cells_compared": cells, "own_totals_cells_not_equal": bad, "own_totals_differences": diffs,
             "municipality_file_municipalities_equal_to_mesa_municipalities": bool(msets), "municipality_cells_compared": mcells, "municipality_cells_not_equal": mbad,
             "mesas_where_lists_not_equal_candidaturas": ident_cand, "mesas_where_valid_not_equal_candidaturas_plus_blank": ident_valid, "mesas_where_votes_not_equal_valid_plus_null": ident_tot,
             "lists_with_0_votes_in_every_mesa_of_a_province_taken_as_not_on_ballot": zero_lists}
    return _finish("es-ga-2016-09-25", "Galicia (Spain), Parliament of Galicia, 25 Sep 2016, by mesa", ids, muni, style, opts, V, reg, vot, facts)


def read(root, arg=None):
    if arg == "2020":
        return _read2020(root)
    if arg == "2016":
        return _read2016(root)
    raise SystemExit('arg must be "2020" or "2016"')
