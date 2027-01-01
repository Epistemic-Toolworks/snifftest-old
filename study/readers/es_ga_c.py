"""Galicia (Spain), Parliament of Galicia, results by polling table (mesa), the two oldest elections held. arg: "2012" (folder es-ga-2012-10-21) or "2009" (folder es-ga-2009-03-01).
New reader beside es_ga and es_ga_b (both untouched; their helpers _rows, _num, _norm, _finish are loaded from es_ga_b.py by path and reused).
Source: Xunta de Galicia open data (abertos.xunta.gal), CC BY SA 4.0 (as the dataset pages state it).
Both: one semicolon CSV for all Galicia (mesas_Galicia.csv), Windows-1252, padded header names, columns by position (checked by header name): 0 province code, 2 municipality code, 4 distrito, 5 seccion, 6 mesa,
  7 CENSO, 8 TOTAL VOTOS, 9 TOTAL ABSTENCION, 10 VOTOS EN BRANCO, 11 VOTOS NULOS, 12 VOTOS A CANDIDATURAS, 13 VOTOS VALIDOS, then the lists (2012: 26 lists; 2009: 19 lists), in file order.
  2012 writes numbers of 1000 or more with a dot ("114.754"); 2009 does not. The dot is removed in both (no decimals occur).
  NO Total row in these two mesa files (2016 and 2020 had one). The office's own sums are the municipality file (concellos_Galicia.csv, same folder): each municipality's row is compared with the sum of its mesas
  (CENSO .. VALIDOS and every list). No office total for the whole of Galicia was fetched.
  2009: a list not on the ballot in a province is a blank cell in every mesa of that province (checked: no province has a list column part blank, part filled); blank = NaN. 2012: such a list is 0 in every mesa
  of the province, and the reader (as es_ga_b does for 2016) takes a list that is 0 at every mesa of a province as not on the ballot there (NaN).
Poll = a mesa row; the "C.E.R.A." rows (municipality 990, mesa 1-1-U, electors resident abroad, one per province) are polls of the files and are kept.
Style = province; kind = lists, ref None. Municipality = province code + municipality code.
turnout: registered = CENSO, voters = TOTAL VOTOS."""
import importlib.util
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reader_es_ga_b_helpers", HERE / "es_ga_b.py")
_b = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_b)
_rows, _num, _norm, _finish, PROV = _b._rows, _b._num, _b._norm, _b._finish, _b.PROV

FOLDER = {"2012": ("es-ga-2012-10-21", "Galicia (Spain), Parliament of Galicia, 21 Oct 2012, by mesa", 26),
          "2009": ("es-ga-2009-03-01", "Galicia (Spain), Parliament of Galicia, 1 Mar 2009, by mesa", 19)}


def read(root, arg=None):
    if arg not in FOLDER:
        raise SystemExit('arg must be "2012" or "2009"')
    folder, tested, nlist = FOLDER[arg]
    b = Path(root) / folder
    rows = _rows(b / "mesas_Galicia.csv")
    hdr = [c.strip() for c in rows[0]]
    nh = [_norm(c) for c in hdr]
    assert nh[7] == "censo" and nh[8] == "totalvotos" and nh[9] == "totalabstencion" and nh[10] == "votosenbranco" and nh[11] == "votosnulos" and nh[12] == "votosacandidaturas" and nh[13] == "votosvalidos", nh[:14]
    assert len(hdr) == 14 + nlist, len(hdr)
    lists = [(hdr[j], j) for j in range(14, len(hdr))]
    opts = [h for h, _ in lists]
    data = rows[1:]
    assert not any(r[0].strip().upper() == "TOTAL" for r in data)
    n = len(data)
    ids, muni, style = [], [], []
    V = np.full((n, len(opts)), np.nan)
    reg, vot = np.full(n, np.nan), np.full(n, np.nan)
    ic = iv = it = 0
    for i, r in enumerate(data):
        assert len(r) == len(hdr), r[:5]
        p = r[0].strip()
        ids.append("|".join(x.strip() for x in (p, r[2], r[4], r[5], r[6]))); muni.append(p + "|" + r[2].strip()); style.append(PROV[p])
        for k, (_, j) in enumerate(lists):
            V[i, k] = _num(r[j])
        reg[i] = _num(r[7]); vot[i] = _num(r[8])
        ic += int(np.nansum(V[i]) != _num(r[12])); iv += int(_num(r[13]) != _num(r[12]) + _num(r[10])); it += int(_num(r[8]) != _num(r[13]) + _num(r[11]))
    style_a = np.array(style); zero_lists = {}
    for s in PROV.values():
        m = style_a == s
        for k, nm in enumerate(opts):
            if np.nansum(V[m, k]) == 0:
                V[m, k] = np.nan; zero_lists.setdefault(s, []).append(nm[:25])
    raw = np.array([[_num(r[j]) for j in range(7, len(hdr))] for r in data])  # CENSO..VALIDOS, then lists (blank = NaN)
    crow = _rows(b / "concellos_Galicia.csv")
    ch = [_norm(c) for c in crow[0]]
    assert ch[4] == "censo" and ch[5] == "totalvotos" and ch[6] == "totalabstencion" and ch[7] == "votosenbranco" and ch[8] == "votosnulos" and ch[9] == "votosacandidaturas" and ch[10] == "votosvalidos", ch[:11]
    assert len(crow[0]) == 11 + nlist, len(crow[0])
    # the municipality file lists the lists in the same order (checked by the first letters of the header names)
    same_order = [_norm(crow[0][11 + k])[:6] == _norm(hdr[14 + k])[:6] for k in range(nlist)]
    mc = {(r[0].strip(), r[2].strip()): r for r in crow[1:]}
    agg = {}
    for i, m in enumerate(muni):
        p, c = m.split("|"); agg.setdefault((p, c), []).append(i)
    mcells = mbad = 0; diffs = []
    for kx, idx in agg.items():
        r = mc.get(kx)
        if r is None: continue
        for kk in range(7):
            mcells += 1
            s = raw[idx, kk].sum()
            if s != _num(r[4 + kk]): mbad += 1; diffs.append((kx, hdr[7 + kk], float(s), _num(r[4 + kk])))
        for kk in range(nlist):
            mcells += 1
            s = np.nansum(raw[idx, 7 + kk]); o = _num(r[11 + kk]); o = 0.0 if np.isnan(o) else o
            if s != o: mbad += 1; diffs.append((kx, hdr[14 + kk][:20], float(s), o))
    facts = {"files": ["mesas_Galicia.csv", "concellos_Galicia.csv"], "total_rows_in_mesa_file": 0, "rows_in_mesa_file": n,
             "own_totals_compared": "the municipality file's row for each municipality (CENSO, TOTAL VOTOS, abstention, blank, null, candidaturas, valid and every list; a blank list cell there counted as 0) against the sum of that municipality's mesas; no Galicia-wide total was fetched",
             "municipality_file_municipalities_equal_to_mesa_municipalities": bool(set(mc) == set(agg)), "municipality_file_rows": len(mc),
             "municipality_cells_compared": mcells, "municipality_cells_not_equal": mbad, "municipality_differences_first10": diffs[:10],
             "municipality_file_list_order_matches": bool(all(same_order)),
             "mesas_where_lists_not_equal_candidaturas": ic, "mesas_where_valid_not_equal_candidaturas_plus_blank": iv, "mesas_where_votes_not_equal_valid_plus_null": it,
             "lists_with_0_votes_in_every_mesa_of_a_province_taken_as_not_on_ballot": zero_lists}
    return _finish(folder, tested, ids, muni, style, opts, V, reg, vot, facts)
