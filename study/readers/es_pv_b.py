"""Basque Country (Euskadi), results by polling table (mesa): further Basque Government downloads of the same page and zip layout as es_pv.py
(euskadi.eus, "Descargas de ficheros de resultados de elecciones", the "CSV" zip of each election, Mes*/Cir*/Mun*/Ele* files). arg: folder name.
 - Basque Parliament 2009 and older, Spanish general elections (Basque part) 2008 and older, European elections (Basque part) 2009 and older: same reading as es_pv.py
   (this module reuses es_pv.read with its table of votes extended; see that docstring for what a poll is, what is dropped, options, type of poll, totals checks).
 - Municipal elections (es-pv-muni-*) and Juntas Generales (es-pv-juntas-*): a mesa file with one row per mesa and one column per candidacy; candidacies differ by municipality
   (municipal) and by electoral district inside the historic territory (Juntas), so a candidacy blank at every mesa of a ballot style is NaN there.
   Poll = a mesa: territory | municipality code | district | section | mesa letter. The CERA mesa of each territory (municipality code 999, electors abroad) is kept, type "all".
   Ballot style: municipal = the municipality (code); Juntas = the historic territory (the mesa file names no electoral district; a candidacy blank at every mesa of a territory is NaN there,
   one blank at some mesas of a territory where it has counts elsewhere is kept NaN and counted in facts). Type of poll = style (rule 5), a style under 150 polls is "other types".
   Options = candidacy columns as the file names them, in file order (blank, null, invalid, abstention are not options). Kind = lists, ref None.
   Totals: the Cir (territory) and Mun (municipality) files of the same zip give valid candidacy votes per candidacy; facts says whether the sums of mesas equal them (by position).
   Contests with one candidacy only at a ballot style are not left out here: the lists check reads the whole file as one contest."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reader_es_pv", HERE / "es_pv.py")
_pv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pv)

PLAIN = {
    "es-pv-2009-03-01": ("Basque Parliament, 1 Mar 2009", False),
    "es-pv-2005-04-17": ("Basque Parliament, 17 Apr 2005", False),
    "es-pv-2001-05-13": ("Basque Parliament, 13 May 2001", False),
    "es-pv-1998-10-25": ("Basque Parliament, 25 Oct 1998", False),
    "es-pv-1994-10-23": ("Basque Parliament, 23 Oct 1994", False),
    "es-pv-1990-10-28": ("Basque Parliament, 28 Oct 1990", False),
    "es-pv-1986-11-30": ("Basque Parliament, 30 Nov 1986", False),
    "es-pv-1984-02-26": ("Basque Parliament, 26 Feb 1984", False),
    "es-pv-1980-03-09": ("Basque Parliament, 9 Mar 1980", False),
    "es-pv-2009-06-07": ("European Parliament, 7 Jun 2009, Basque part", True),
    "es-pv-2004-06-13": ("European Parliament, 13 Jun 2004, Basque part", True),
    "es-pv-1999-06-13": ("European Parliament, 13 Jun 1999, Basque part", True),
    "es-pv-1994-06-12": ("European Parliament, 12 Jun 1994, Basque part", True),
    "es-pv-1989-06-15": ("European Parliament, 15 Jun 1989, Basque part", True),
    "es-pv-1987-06-10": ("European Parliament, 10 Jun 1987, Basque part", True),
    "es-pv-2008-03-09": ("Spanish Congress, 9 Mar 2008, Basque part", False),
    "es-pv-2004-03-14": ("Spanish Congress, 14 Mar 2004, Basque part", False),
    "es-pv-2000-03-12": ("Spanish Congress, 12 Mar 2000, Basque part", False),
    "es-pv-1996-03-03": ("Spanish Congress, 3 Mar 1996, Basque part", False),
    "es-pv-1993-06-06": ("Spanish Congress, 6 Jun 1993, Basque part", False),
    "es-pv-1989-10-29": ("Spanish Congress, 29 Oct 1989, Basque part", False),
    "es-pv-1986-06-22": ("Spanish Congress, 22 Jun 1986, Basque part", False),
    "es-pv-1982-10-28": ("Spanish Congress, 28 Oct 1982, Basque part", False),
    "es-pv-1979-03-01": ("Spanish Congress, 1 Mar 1979, Basque part", False),
    "es-pv-1977-06-15": ("Spanish Congress, 15 Jun 1977, Basque part", False),
}
LOCAL = {}  # filled below
for _y, _d in (("2019", "05-26"), ("2015", "05-24"), ("2011", "05-22"), ("2007", "05-27"), ("2003", "05-25"), ("1999", "06-13"), ("1995", "05-28"),
               ("1991", "05-26"), ("1987", "06-10"), ("1983", "05-08"), ("1979", "04-03")):
    LOCAL[f"es-pv-muni-{_y}-{_d}"] = ("Basque municipal elections, " + _y, "muni")
for _y, _d in (("2023", "05-28"), ("2019", "05-26"), ("2015", "05-24"), ("2011", "05-22"), ("2007", "05-27"), ("2003", "05-25"), ("1999", "06-13"), ("1995", "05-28"),
               ("1991", "05-26"), ("1987", "06-10"), ("1983", "05-08"), ("1979", "04-03")):
    LOCAL[f"es-pv-juntas-{_y}-{_d}"] = ("Juntas Generales (historic-territory assemblies), " + _y, "juntas")
LOCAL["es-pv-muni-2023-05-28"] = ("Basque municipal elections, 2023 (the page's CSV link for M23 points at the 2023 general-election zip; the XLSX zip is read)", "muni")


LATE_BLANK_AS_ZERO = {"es-pv-juntas-2003-05-25", "es-pv-juntas-1979-04-03"}


def _align(p2, opts):
    """Column of the totals file for each option: by position when the counts of candidacies agree, else by the candidacy name (a candidacy the mesa file has no vote column for is listed apart)."""
    if len(p2) == len(opts):
        return [j for _, j in p2], []
    byname = {}
    for q, j in p2:
        byname.setdefault(q, j)
    cols = [byname.get(o) for o in opts]
    extra = [q for q, _ in p2 if q not in set(opts)] + ["(mesa-file option with no column in totals file) " + o for o, c in zip(opts, cols) if c is None]
    return cols, extra


def _terr_diff(zf, cir, opts, V, th):
    """Candidacy votes of the territory file (rows summed per territory, columns matched by position) against the sum of the mesas: how many cells differ and by how much."""
    h2, b2, p2 = _load(zf, cir)
    if len(p2) == 0:
        ab2 = next(j for j, c in enumerate(h2) if _pv._norm(c).startswith("abstenci"))
        p2 = [(o, ab2 + 1 + k) for k, o in enumerate(opts)]
    cols, extra = _align(p2, opts)
    cT = _pv._col(h2, "TH", "Ámbito", "Ambito")
    terr = {}
    for r in b2:
        if len(r) > cT and r[cT] != "":
            terr.setdefault(_pv._th(r[cT]), []).append(r)
    cells = worst = pub_tot = got_tot = absdiff = 0
    for t, rows in terr.items():
        for k in range(len(opts)):
            if cols[k] is None:
                continue
            pub = sum(np.nan_to_num(_pv._num(r[cols[k]])) if cols[k] < len(r) else 0 for r in rows)
            got = np.nansum(V[th == t, k])
            pub_tot += pub
            got_tot += got
            if pub != got:
                cells += 1
                absdiff += abs(pub - got)
                worst = max(worst, abs(pub - got))
    return {"territories": len(terr), "cells_that_differ": int(cells), "largest_difference_votes": float(worst), "sum_of_absolute_differences": float(absdiff),
            "territory_file_candidacy_votes_for_candidacies_in_the_mesa_file": float(pub_tot), "sum_of_mesas": float(got_tot),
            "candidacies_in_the_territory_file_with_no_vote_column_in_the_mesa_file": extra}


def _table_x(zf, member):
    """The same as es_pv._table for an .xlsx member: the party names sit in the row that holds 'Censo', the column labels ('V. Candidaturas', '%V. ...') one row below."""
    import io
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(zf.read(member)), read_only=True, data_only=True)
    rows = [["" if c is None else str(c).strip() for c in r] for r in wb.active.iter_rows(values_only=True)]
    rows = [r for r in rows if any(r)]
    h = next(i for i, r in enumerate(rows) if any(_pv._norm(c) == "censo" for c in r))
    sub = rows[h + 1]
    hdr = [sub[j] if sub[j] else rows[h][j] for j in range(len(rows[h]))]
    above = rows[h]
    ab = next(j for j, c in enumerate(hdr) if _pv._norm(c).startswith("abstenci"))
    parties = [(above[j], j) for j in range(ab + 1, len(hdr)) if hdr[j].lower().startswith("v. candidatura")]
    return hdr, rows[h + 2:], parties


def _load(zf, member):
    return _table_x(zf, member) if member.lower().endswith(".xlsx") else _pv._table(zf, member)


def _read_local(root, arg):
    import zipfile
    label, kind = LOCAL[arg]
    b = Path(root) / arg
    zips = sorted(b.glob("*.zip"))
    assert len(zips) == 1, zips
    zf = zipfile.ZipFile(zips[0])
    names = {Path(n).name: n for n in zf.namelist() if n.lower().endswith((".csv", ".xlsx"))}
    pick = lambda pre: next(n for k, n in names.items() if k.lower().startswith(pre))
    mes, cir, mun = pick("mes"), pick("cir"), pick("mun")
    hdr, body, parties = _load(zf, mes)
    cTH, cCod, cDis, cSec, cMesa = (_pv._col(hdr, "TH"), _pv._col(hdr, "Cod Municipio", "Cód. Municipio", "Cod.Municipio"), _pv._col(hdr, "Distrito"),
                                    _pv._col(hdr, "Sección", "Seccion"), _pv._col(hdr, "Mesa"))
    cName = _pv._col(hdr, "Municipio", "Ámbito", "Ambito")
    body = [r for r in body if len(r) > cMesa and r[cMesa] != ""]
    n = len(body)
    ids = ["|".join([_pv._th(r[cTH]), r[cCod], r[cDis], r[cSec], r[cMesa]]) for r in body]
    assert len(set(ids)) == n, "poll ids repeat"
    th = np.array([_pv._th(r[cTH]) for r in body])
    opts = [p for p, _ in parties]
    if len(set(opts)) != len(opts):  # a label that repeats: keep every column, number the later ones
        seen = {}
        o2 = []
        for o in opts:
            seen[o] = seen.get(o, 0) + 1
            o2.append(o if seen[o] == 1 else f"{o} #{seen[o]}")
        opts = o2
    V = np.array([[_pv._num(r[j]) if j < len(r) else np.nan for _, j in parties] for r in body])
    cod = np.array([r[cCod].lstrip("0") for r in body])
    muni = [r[cName] for r in body]
    cera = int(sum(1 for r in body if r[cCod] == "999"))
    mk = th + "|" + cod
    if kind == "muni":
        style = list(mk)
    elif kind == "all":  # European elections: one ballot for the whole country
        style = ["all"] * n
    else:  # Juntas, Parliament, Congress: one ballot per historic territory (the Juntas file names no electoral district at the mesa)
        style = [{"A": "Araba/Alava", "B": "Bizkaia", "G": "Gipuzkoa"}[t] for t in th]
    cnt = pd.Series(style).value_counts()
    if kind == "all":
        grp = ["all"] * n
    elif kind == "muni":  # hundreds of municipal ballots of a few polls each: "other types" would span many styles, so type = the municipality's own style (inside one style by construction)
        grp = list(style)
    else:
        grp = [s if cnt[s] >= 150 else "other types" for s in style]
    # blank cells inside a municipality (rows of one municipality: a candidacy on the ballot there has a number at every mesa?)
    partial = 0
    area = mk if kind == "muni" else th
    blank_to_zero = 0
    if kind == "muni":  # a municipality is one ballot: a candidacy that has a count at some mesa of it is on the ballot at all of them, so a blank there is a published empty cell for no votes
        for m_ in set(area):                 # (only the 1995 file does this; at 120 of its 124 such mesas the row's candidacy votes add up to the file's 'Votos Cand.' column with the blank read as 0)
            sel = area == m_
            for k in range(V.shape[1]):
                col = V[sel, k]
                if np.isnan(col).any() and not np.isnan(col).all():
                    blank_to_zero += int(np.isnan(col).sum())
                    col[np.isnan(col)] = 0.0
                    V[sel, k] = col
    # Late addition (19 Dec 2026): two Juntas files (2003, 1979) where the frozen planting stopped on a blank in a main option's column. There a candidacy
    # blank at every mesa of whole municipalities is not on that electoral district's ballot (the mesa file names no district); per the rule of 19 Dec the
    # blank is read as 0 -- only in the column of a main option (5 % or more of the territory's votes, the six largest: engine.py's own definition) and only
    # where the candidacy has counts elsewhere in the same territory (the 1995 municipal rule, taken to the Juntas style area). Only these two args.
    late_zero, not_on = 0, []
    if arg in LATE_BLANK_AS_ZERO:
        for m in set(area):
            sel = area == m
            tot = np.nansum(V[sel], axis=0); sh = tot / max(tot.sum(), 1)
            for k in (int(j) for j in np.argsort(-sh)[:6] if sh[j] >= 0.05):
                col = V[sel, k]
                if np.isnan(col).any() and not np.isnan(col).all():
                    late_zero += int(np.isnan(col).sum())
                    not_on.extend([int(i), k] for i in np.flatnonzero(sel)[np.isnan(col)])
                    col[np.isnan(col)] = 0.0
                    V[sel, k] = col
    for m in set(area):
        sel = area == m
        for k in range(V.shape[1]):
            col = V[sel, k]
            if np.isnan(col).any() and not np.isnan(col).all():
                partial += int(np.isnan(col).sum())
    chk = {}
    for tag, member in (("territory", cir), ("municipality", mun)):
        h2, b2, p2 = _load(zf, member)
        cols2, extra2 = _align(p2, opts)
        keyc = _pv._col(h2, "TH", "Ámbito", "Ambito") if tag == "territory" else _pv._col(h2, "Cod Municipio", "Cód. Municipio", "Cod.Municipio")
        thc = _pv._col(h2, "TH")
        if thc is None:
            thc = 0
        bad = 0
        units = 0
        worst = 0.0
        for r in b2:
            if len(r) <= keyc or r[keyc] == "":
                continue
            if tag == "territory":
                continue
            sel = (th == _pv._th(r[thc])) & (cod == r[keyc].lstrip("0"))
            units += 1
            for k in range(len(opts)):
                if cols2[k] is None:
                    continue
                pub = _pv._num(r[cols2[k]]) if cols2[k] < len(r) else np.nan
                got = np.nansum(V[sel, k]) if (~np.isnan(V[sel, k])).any() else np.nan
                if (np.isnan(pub) and np.isnan(got)) or np.nan_to_num(pub) == np.nan_to_num(got):
                    continue
                bad += 1
                worst = max(worst, abs(np.nan_to_num(pub) - np.nan_to_num(got)))
        chk[tag] = {"rows": units, "party_cells_not_equal": bad, "largest_difference": worst, "candidacies_with_no_vote_column_in_the_mesa_file": extra2}
    chk["territory"] = _terr_diff(zf, cir, opts, V, th)
    facts = {"zip": zips[0].name, "mesa_file": mes, "rows_in_mesa_file": n, "rows_dropped": 0, "polls": n, "cera_polls_code_999": cera, "candidacies": len(opts), "municipalities_with_a_mesa_in_the_mesa_file": len({(a, b) for a, b in zip(th, cod)}), "rows_in_the_municipality_file": chk["municipality"]["rows"],
             "ballot_styles": len(set(style)), "party_votes_sum_of_polls": float(np.nansum(V)), "check_against_territory_file": chk["territory"],
             "check_against_municipality_file": chk["municipality"], "blank_cells_where_candidacy_has_counts_elsewhere_in_the_same_style_area": partial, "municipal_blank_cells_read_as_0_because_the_candidacy_has_counts_at_other_mesas_of_the_same_municipality": blank_to_zero,
             "cells_not_on_ballot": int(np.isnan(V).sum()), "late_blank_cells_read_as_0_candidacy_has_counts_elsewhere_in_the_territory": late_zero, "style_rule": {"muni": "municipality", "all": "one ballot for the whole country"}.get(kind, "historic territory")}
    out = {"name": arg, "tested_on": f"Basque Country, {label}, by mesa", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
           "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
    if not_on:      # the cells read as 0 above, which the office left blank (not on that district's ballot): the tool's CSV writes them blank again
        out["not_on_ballot"] = {"lists": not_on}
    tn = _pv._turnout(hdr, body)
    if tn:
        out["turnout"] = tn
    return out


for _k, (_lab, _eu) in PLAIN.items():
    LOCAL[_k] = (_lab, "all" if _eu else "terr")


def read(root, arg=None):
    arg = arg or "es-pv-2009-03-01"
    if arg in LOCAL:
        return _read_local(root, arg)
    raise KeyError(arg)


def _read_delegated(root, arg):
    _pv.VOTES.update(PLAIN)
    t = _pv.read(root, arg)
    import zipfile
    zf = zipfile.ZipFile(next((Path(root) / arg).glob("*.zip")))
    names = {Path(n).name: n for n in zf.namelist() if n.lower().endswith(".csv")}
    cir = next(n for k, n in names.items() if k.lower().startswith("cir"))
    th = np.array([i.split("|")[0] for i in t["ids"]])
    c = t["contests"]["lists"]
    t["facts"]["territory_file_vs_sum_of_mesas"] = _terr_diff(zf, cir, c["opts"], c["V"], th)
    return t
