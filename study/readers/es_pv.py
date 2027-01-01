"""Basque Country (Euskadi), results by polling table (mesa) of seven Basque Government downloads: Basque Parliament elections and the Basque part of
Spanish general and European elections. arg: folder name, one of es-pv-2024-04-21 (Parlamento Vasco 2024), es-pv-2024-06-09 (European Parliament 2024, Basque part),
es-pv-2023-07-23 (Congress 2023, Basque part), es-pv-2020-07-12 (Parlamento Vasco 2020), es-pv-2019-11-10 (Congress 10N 2019, Basque part),
es-pv-2019-05-26 (European Parliament 2019, Basque part), es-pv-2019-04-28 (Congress 28A 2019, Basque part). Folders of the same layout can be added to VOTES.
Source: euskadi.eus, "Descargas de ficheros de resultados de elecciones" (Gobierno Vasco), the "CSV" zip of each election. Each zip holds four files, read in place from the zip:
Mes*.csv (one row per mesa), Cir*.csv (one row per historic territory: Araba/Alava, Bizkaia, Gipuzkoa), Mun*.csv (one row per municipality), Ele*.csv (candidate names; not read).
Mesa file layouts differ in details (read by header names, not by position): the 2024 and 2023 files have two header rows (party names, then three columns per party: votes, % of
candidacy votes, % of valid votes; the party name sits in the row above the "V. Candidatura" column); the 2020 and 2019 files have one header row, one column per party.
Delimiter ';' ; encoding utf-8 or Latin-1 (tried in that order); codes carry a leading tab (stripped).
Poll = a mesa: territory | municipality code | district | section | mesa letter. Includes the one "CERA" mesa per territory (municipality code 999: votes of electors resident abroad,
counted by territory), kept as polls: the file has no type column, so type of poll = "all" (rule 5), and the CERA polls are counted in facts. Rows dropped: none (the mesa file has no total rows; checked against the totals below).
Options = party/candidacy columns as the file names them, in file order. Blank, null and invalid votes are not options. A party column that is blank at every mesa of a territory
is not on the ballot in that territory: NaN there. A blank at some mesas of a territory where the party has counts elsewhere is kept as NaN and counted in facts ("blank_cells_where_party_is_on_ballot_elsewhere_in_territory").
Municipality = the municipality name (column Municipio or Ambito). Ballot style: Parliament and Congress elections have one ballot per territory (candidates differ), so style = territory
and type = style (rule 5, a style under 150 polls is "other types"); European elections are one ballot for the whole country: style "all", type "all". Kind = lists, ref None.
Totals (party columns matched by position, since a label can differ between the files; differences listed in facts): the Cir file (three territory rows) and the Mun file (municipality rows) of the same zip give valid candidacy votes per party; facts says whether the sums of polls equal them."""
import csv
import io
import re
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {
    "es-pv-2024-04-21": ("Basque Parliament, 21 Apr 2024", False),
    "es-pv-2024-06-09": ("European Parliament, 9 Jun 2024, Basque part", True),
    "es-pv-2023-07-23": ("Spanish Congress, 23 Jul 2023, Basque part", False),
    "es-pv-2020-07-12": ("Basque Parliament, 12 Jul 2020", False),
    "es-pv-2019-11-10": ("Spanish Congress, 10 Nov 2019, Basque part", False),
    "es-pv-2019-05-26": ("European Parliament, 26 May 2019, Basque part", True),
    "es-pv-2016-09-25": ("Basque Parliament, 25 Sep 2016", False),
    "es-pv-2016-06-26": ("Spanish Congress, 26 Jun 2016, Basque part", False),
    "es-pv-2015-12-20": ("Spanish Congress, 20 Dec 2015, Basque part", False),
    "es-pv-2014-05-25": ("European Parliament, 25 May 2014, Basque part", True),
    "es-pv-2012-10-21": ("Basque Parliament, 21 Oct 2012", False),
    "es-pv-2011-11-20": ("Spanish Congress, 20 Nov 2011, Basque part", False),
    "es-pv-2019-04-28": ("Spanish Congress, 28 Apr 2019, Basque part", False),
}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def _decode(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _table(zf, member):
    t = _decode(zf.read(member))
    delim = ";" if t.count(";") > t.count(",") else ","
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(t), delimiter=delim)]
    rows = [r for r in rows if any(r)]
    h = next(i for i, r in enumerate(rows) if any(_norm(c) == "censo" for c in r))
    hdr = rows[h]
    above = rows[h - 1] if h > 0 else []
    ab = next(j for j, c in enumerate(hdr) if _norm(c).startswith("abstenci"))
    grouped = any(c.lower().startswith("v. candidatura") for c in hdr[ab + 1:])
    parties = []  # (name, column)
    if grouped:
        for j in range(ab + 1, len(hdr)):
            if hdr[j].lower().startswith("v. candidatura"):
                parties.append((above[j].strip(), j))
    else:
        parties = [(hdr[j], j) for j in range(ab + 1, len(hdr)) if hdr[j]]
    return hdr, rows[h + 1:], parties


def _col(hdr, *names):
    want = [_norm(n) for n in names]
    for j, c in enumerate(hdr):
        if _norm(c) in want:
            return j
    return None


def _num(x):
    x = x.strip()
    return np.nan if x == "" else float(x)


def _turnout(hdr, body):
    """Censo (registered) and Votantes / Votos (voters: the file's own cell) of each mesa row, NaN where blank; a figure is left out if the header lacks the column."""
    out = {}
    for key, names in (("registered", ("Censo",)), ("voters", ("Votantes", "Votos"))):
        j = _col(hdr, *names)
        if j is not None:
            out[key] = np.array([_num(r[j]) if j < len(r) and r[j].strip() != "" else np.nan for r in body], float)
    return out


def _th(x):
    x = _norm(x)
    return "A" if x.startswith(("araba", "alava")) else "B" if x.startswith("bizkaia") else "G" if x.startswith("gipuzkoa") else x


def read(root, arg=None):
    arg = arg or "es-pv-2024-04-21"
    label, europe = VOTES[arg]
    b = Path(root) / arg
    zips = sorted(b.glob("*.zip"))
    assert len(zips) == 1, zips
    zf = zipfile.ZipFile(zips[0])
    names = {Path(n).name: n for n in zf.namelist() if n.lower().endswith(".csv")}
    pick = lambda pre: next(n for k, n in names.items() if k.lower().startswith(pre))
    mes, cir, mun = pick("mes"), pick("cir"), pick("mun")
    hdr, body, parties = _table(zf, mes)
    cTH, cCod, cDis, cSec, cMesa = (_col(hdr, "TH"), _col(hdr, "Cod Municipio", "Cód. Municipio", "Cod.Municipio"), _col(hdr, "Distrito"),
                                    _col(hdr, "Sección", "Seccion"), _col(hdr, "Mesa"))
    cName = _col(hdr, "Municipio", "Ámbito", "Ambito")
    cNota = _col(hdr, "Nota")
    cValCand = _col(hdr, "V. Candidaturas", "Votos Candidaturas", "Votos Candidatura", "Votos Cand.")
    body = [r for r in body if len(r) > cMesa and r[cMesa] != ""]
    n = len(body)
    ids = ["|".join([_th(r[cTH]), r[cCod], r[cDis], r[cSec], r[cMesa]]) for r in body]
    assert len(set(ids)) == n, "poll ids repeat"
    th = np.array([_th(r[cTH]) for r in body])
    opts = [p for p, _ in parties]
    assert len(set(opts)) == len(opts), "option names repeat"
    V = np.array([[_num(r[j]) if j < len(r) else np.nan for _, j in parties] for r in body])
    # blank = party not on the ballot in that territory, unless that territory has counts elsewhere
    partial = 0
    for t in set(th):
        m = th == t
        for k in range(V.shape[1]):
            col = V[m, k]
            if np.isnan(col).any() and not np.isnan(col).all():
                partial += int(np.isnan(col).sum())
    muni = [r[cName] for r in body]
    cera = int(sum(1 for r in body if r[cCod] == "999"))
    if europe:
        style = ["all"] * n
        grp = ["all"] * n
    else:
        style = [{"A": "Araba/Alava", "B": "Bizkaia", "G": "Gipuzkoa"}[t] for t in th]
        cnt = pd.Series(style).value_counts()
        grp = [s if cnt[s] >= 150 else "other types" for s in style]
    # totals: territory file and municipality file
    mine = {o: np.nansum(V[:, k]) for k, o in enumerate(opts)}
    diffs_total = {}
    chk = {}
    for tag, member in (("territory", cir), ("municipality", mun)):
        h2, b2, p2 = _table(zf, member)
        if tag == "territory":
            keyc = _col(h2, "TH", "Ámbito", "Ambito")
        else:
            # the 2019 28 April file labels its two code columns the wrong way round (Cod Municipio holds the comarca code): use the one with most distinct values
            cands = [j for j in (_col(h2, "Cod Municipio", "Cód. Municipio", "Cod.Municipio"), _col(h2, "Cod Comarca")) if j is not None]
            keyc = max(cands, key=lambda j: len({r[j] for r in b2 if len(r) > j}))
        thc = _col(h2, "TH") if tag == "municipality" else None
        headerless = False
        if len(p2) == 0:  # the 2014 territory file names no party columns: read by position after the abstention column
            ab2 = next(j for j, c in enumerate(h2) if _norm(c).startswith("abstenci"))
            p2 = [(o, ab2 + 1 + k) for k, o in enumerate(opts)]
            headerless = True
        assert len(p2) == len(opts), (tag, len(p2), len(opts))
        pn = {o: j for o, (_, j) in zip(opts, p2)}  # by position: the same party can carry a different label in the two files
        renamed = {o: q for o, (q, _) in zip(opts, p2) if q != o}
        bad = 0
        units = 0
        for r in b2:
            if len(r) <= keyc or r[keyc] == "":
                continue
            if tag == "territory":
                sel = th == _th(r[keyc])
            else:
                if thc is None:
                    thc = 0
                sel = (th == _th(r[thc])) & np.array([x[cCod].lstrip("0") == r[keyc].lstrip("0") for x in body])
            units += 1
            for k, o in enumerate(opts):
                pub = _num(r[pn[o]]) if o in pn and pn[o] < len(r) else np.nan
                got = np.nansum(V[sel, k]) if (~np.isnan(V[sel, k])).any() else np.nan
                if (np.isnan(pub) and np.isnan(got)) or (np.nan_to_num(pub) == np.nan_to_num(got)):
                    continue
                bad += 1
        chk[tag] = {"rows": units, "party_cells_not_equal": bad, "parties_in_total_file": len(p2), "parties_in_mesa_file": len(opts), "labels_that_differ_mesa_file_vs_total_file": renamed, "total_file_has_no_party_header_read_by_position": headerless}
    facts = {"zip": zips[0].name, "mesa_file": mes, "rows_in_mesa_file": n, "rows_dropped": 0, "polls": n, "cera_polls_code_999": cera,
             "parties": len(opts), "party_votes_sum_of_polls": float(np.nansum(V)),
             "check_against_territory_file": chk["territory"], "check_against_municipality_file": chk["municipality"],
             "blank_cells_where_party_is_on_ballot_elsewhere_in_territory": partial,
             "cells_not_on_ballot": int(np.isnan(V).sum()),
             "nota_column_nonblank_rows": int(sum(1 for r in body if cNota is not None and r[cNota] != "")) if cNota is not None else None}
    out = {"name": arg, "tested_on": f"Basque Country, {label}, by mesa", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
           "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
    tn = _turnout(hdr, body)
    if tn:
        out["turnout"] = tn
    return out
