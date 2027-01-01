"""Chile, national plebiscite of 25 October 2020 (new constitution; type of body), by mesa. arg: cl-nat-2020-10-25.
Source: Servel, page "Plebiscito Nacional 2020" (biblioteca de documentos), two workbooks of the Tribunal Calificador's counts ("Votos TRICEL"):
  Resultados-Plebiscito-Constitucion-Politica-2020.xlsx   Q1: APRUEBO / RECHAZO (a new Constitution)
  Resultados_Plebiscito_Tipo_Organo_2020.zip (one xlsx)   Q2: CONVENCION MIXTA CONSTITUCIONAL / CONVENCION CONSTITUCIONAL
Each workbook has three sheets: "Chile" (one row per mesa x answer-or-category, 178,788 data rows), "Extranjero" (abroad, 874-876 data rows) and a
"TOTAL" sheet with the publisher's own national totals (Chile, abroad and the two added). Kind: questions (two questions asked on the one
ballot at the same mesas).
A poll is one mesa as the file lists it: a mesa (or a group of merged mesas counted together: column "Mesas Fusionadas", e.g. "1M-140", whose
one row-set carries the summed Electores; the other members have no row-set of their own, so nothing is double counted). Key, Chile:
"CL|Comuna|Circ.Electoral|Mesa|Tipo mesa" (apostrophes removed from Circ.Electoral: the two workbooks spell "PARQUE O'HIGGINS" differently), an empty Tipo mesa written "(blank)"; abroad: "EX|Pais|Consulado|Circ.Electoral|Local|Mesa". facts say that
no key repeats. The Q1 and Q2 workbooks are joined on that key and on nothing else; mesas in only one workbook are dropped and counted.
Options: Nro.voto 1 and 2 of each question (APRUEBO, RECHAZO; CONVENCION MIXTA CONSTITUCIONAL, CONVENCION CONSTITUCIONAL), in the file's order. Not options:
Nro.voto 900 VOTOS NULOS and 901 VOTOS EN BLANCO (rule 2).
Rows dropped (rule 1): the last two rows of each sheet (an empty row and a row with no Nro.voto labelled TOTALES / Total whose cell is a formula over the
column), not a poll. Nothing else is dropped for being a total. A mesa whose every cell in the four rows is empty or zero is dropped and counted (none
expected; facts). An empty cell inside a mesa that has other numbers is read as 0 and counted in facts.
Municipality: Comuna (abroad: Pais + " / " + Circ.Electoral, the consular circuit). Ballot style "all". Type of poll: the file's Tipo mesa (M, V, empty = "(blank)";
the file does not say what the letters mean); abroad "abroad". The runner pools a type under 150 polls.
Totals (rule 8): the "TOTAL" sheet of each workbook. facts compare our sums over ALL mesas of each part (Chile, abroad) with the sheet's Chile and Extranjero columns,
for each answer and for nulls and blanks, to the unit, and give the differences.
Parsing the two workbooks takes about a minute; the parsed table is cached as parquet in <root>/_derived/readers_cache/."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

F = "cl-nat-2020-10-25"
Q1 = "Resultados-Plebiscito-Constitucion-Politica-2020.xlsx"
Q2 = "Resultados_Plebiscito_Tipo_Organo_2020.zip"


def _sheets(src):
    import openpyxl
    wb = openpyxl.load_workbook(src, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        h = [c for c in next(rows) if c is not None]
        out[ws.title.lower()] = pd.DataFrame([r[:len(h)] for r in rows], columns=h)
    wb.close()
    return out


def _num(x):
    s = str(x).strip()
    return str(int(float(s))) if s.replace(".", "", 1).isdigit() else s


def _tidy(sh):
    """-> long table: key, muni, grp, code, label, v ; plus the TOTAL sheet."""
    c, e = sh["chile"], sh["extranjero"]
    c = c[c["Nro.voto"].notna()].copy()
    e = e[e["Nro.voto"].notna()].copy()
    c["Mesa"] = c.Mesa.map(_num)      # Mesa is text in one workbook and a number in the other
    e["Mesa"] = e.Mesa.map(_num)
    ctype = c["Tipo mesa"].fillna("(blank)").astype(str)
    cl = pd.DataFrame({"key": "CL|" + c.Comuna.astype(str) + "|" + c["Circ.Electoral"].astype(str).str.replace("'", "", regex=False) + "|" + c.Mesa.astype(str) + "|" + ctype,
                       "muni": c.Comuna.astype(str), "grp": ctype,
                       "part": "chile", "code": c["Nro.voto"].astype(int), "label": c.iloc[:, 13].astype(str), "v": c["Votos TRICEL"]})
    ex = pd.DataFrame({"key": "EX|" + e["País"].astype(str) + "|" + e.Consulado.astype(str) + "|" + e["Circ.Electoral"].astype(str).str.replace("'", "", regex=False) + "|" + e.Local.astype(str) + "|" + e.Mesa.astype(str),
                       "muni": e["País"].astype(str) + " / " + e["Circ.Electoral"].astype(str), "grp": "abroad",
                       "part": "abroad", "code": e["Nro.voto"].astype(int), "label": e.iloc[:, 9].astype(str), "v": e["Votos TRICEL"]})
    return pd.concat([cl, ex], ignore_index=True), sh["total"]


def _load(root):
    cache = Path(root) / "_derived" / "readers_cache" / f"{F}_v3.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    d = Path(root) / F
    a = _tidy(_sheets(d / Q1))
    with zipfile.ZipFile(d / Q2) as z:
        assert len(z.namelist()) == 1
        b = _tidy(_sheets(io.BytesIO(z.read(z.namelist()[0]))))
    cache.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle((a, b), cache)
    return a, b


def _wide(t):
    v = t.v.astype(float)
    t = t.assign(n_empty=v.isna())
    anyv = t.assign(vv=v.fillna(0)).groupby("key", sort=False).vv.sum()
    p = t.assign(vv=v.fillna(0))
    W = p.pivot_table(index="key", columns="code", values="vv", aggfunc="sum", sort=False)
    return t, p, W


def _electores(root):
    """The file's own Electores cell per mesa key, for each workbook (same keys as _tidy builds; the cached table does not carry it)."""
    d = Path(root) / F
    with zipfile.ZipFile(d / Q2) as z:
        srcs = [d / Q1, io.BytesIO(z.read(z.namelist()[0]))]
    out = []
    for src in srcs:
        sh = _sheets(src)
        c = sh["chile"]; e = sh["extranjero"]
        c = c[c["Nro.voto"].notna()].copy(); e = e[e["Nro.voto"].notna()].copy()
        c["Mesa"] = c.Mesa.map(_num); e["Mesa"] = e.Mesa.map(_num)
        ctype = c["Tipo mesa"].fillna("(blank)").astype(str)
        kc = "CL|" + c.Comuna.astype(str) + "|" + c["Circ.Electoral"].astype(str).str.replace("'", "", regex=False) + "|" + c.Mesa.astype(str) + "|" + ctype
        ke = "EX|" + e["País"].astype(str) + "|" + e.Consulado.astype(str) + "|" + e["Circ.Electoral"].astype(str).str.replace("'", "", regex=False) + "|" + e.Local.astype(str) + "|" + e.Mesa.astype(str)
        s = pd.concat([pd.Series(pd.to_numeric(c.Electores, errors="coerce").to_numpy(float), index=kc.to_numpy()),
                       pd.Series(pd.to_numeric(e.Electores, errors="coerce").to_numpy(float), index=ke.to_numpy())])
        out.append(s[~s.index.duplicated()])
    return out


def read(root, arg=None):
    arg = arg or F
    (t1, tot1), (t2, tot2) = _load(root)
    facts = {}
    parts = []
    for tag, t, tot in (("Q1", t1, tot1), ("Q2", t2, tot2)):
        facts[f"{tag}_rows"] = int(len(t))
        facts[f"{tag}_mesas"] = int(t.key.nunique())
        facts[f"{tag}_mesas_key_repeats"] = int((t[t.code == 900].key.duplicated()).sum())
        facts[f"{tag}_empty_cells_in_file"] = int(t.v.isna().sum())
        labels = t[t.code < 900].groupby("code").label.first().to_dict()
        facts[f"{tag}_options"] = {int(k): v for k, v in labels.items()}
        p = t.assign(v=t.v.astype(float).fillna(0))
        W = p.pivot_table(index="key", columns="code", values="v", aggfunc="sum", sort=False)
        info = t.drop_duplicates("key").set_index("key")[["muni", "grp", "part"]]
        # publisher totals, sheet TOTAL
        tt = tot.copy(); tt.columns = ["code", "label", "chile", "extranjero", "total"][:len(tt.columns)] if len(tt.columns) == 5 else list(tt.columns[:5]) + list(tt.columns[5:])
        comp = {}
        for code in (1, 2, 900, 901):
            r = tt[tt.code == code].iloc[0]
            for part, col in (("chile", "chile"), ("abroad", "extranjero")):
                ours = int(W.loc[info.part[W.index] == part, code].sum())
                comp[f"{code}_{part}"] = {"ours": ours, "publisher": int(r[col]), "diff": ours - int(r[col])}
        facts[f"{tag}_sums_vs_TOTAL_sheet"] = comp
        facts[f"{tag}_sums_all"] = {str(k): int(W[k].sum()) for k in W.columns}
        parts.append((W, info, labels))
    (W1, i1, l1), (W2, i2, l2) = parts
    in2 = set(W2.index)
    both = [k for k in W1.index if k in in2]
    facts["mesas_only_in_Q1_dropped"] = int(len(set(W1.index) - in2))
    facts["mesas_only_in_Q2_dropped"] = int(len(set(W2.index) - set(W1.index)))
    W1, W2 = W1.loc[both], W2.loc[both]
    allzero = ((W1.sum(axis=1) + W2.sum(axis=1)) == 0).to_numpy()
    facts["mesas_all_zero_dropped"] = int(allzero.sum())
    keep = ~allzero
    both = [k for k, f in zip(both, keep) if f]
    W1, W2 = W1.loc[both], W2.loc[both]
    info = i1.loc[both]
    facts["sums_kept_mesas_Q1"] = {l1[c]: int(W1[c].sum()) for c in (1, 2)}
    facts["sums_kept_mesas_Q2"] = {l2[c]: int(W2[c].sum()) for c in (1, 2)}
    facts["sums_kept_null_blank_Q1"] = {"nulos": int(W1[900].sum()), "blancos": int(W1[901].sum())}
    facts["sums_kept_null_blank_Q2"] = {"nulos": int(W2[900].sum()), "blancos": int(W2[901].sum())}
    facts["mesas_by_part"] = {k: int(v) for k, v in info.part.value_counts().items()}
    try:    # registered: the file's own Electores cell per mesa, per workbook; no voters / valid-total cell in the file
        s1, s2 = _electores(root)
        turnout = {"Q1": {"registered": s1.reindex(both).to_numpy(float)}, "Q2": {"registered": s2.reindex(both).to_numpy(float)}}
    except Exception:
        turnout = None
    out = {"name": arg, "tested_on": "Chile, plebiscite 25 Oct 2020 (new Constitution; type of body), Tricel counts, by mesa (Chile and abroad)",
            "kind": "questions", "ids": both, "muni": info.muni.tolist(), "grp": info.grp.tolist(), "style": ["all"] * len(both),
            "contests": {"Q1": {"opts": [l1[1], l1[2]], "V": W1[[1, 2]].values.astype(float), "ref": None},
                         "Q2": {"opts": [l2[1], l2[2]], "V": W2[[1, 2]].values.astype(float), "ref": None}},
            "facts": facts}
    if turnout is not None:
        out["turnout"] = turnout
    return out
