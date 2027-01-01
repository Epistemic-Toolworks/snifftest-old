"""Chile 2021 presidential election, first round (21 Nov 2021) and second round (19 Dec 2021), by mesa.
Source: Servel xlsx files (Resultados_Mesa_Presidenciales_1v_2021-1.xlsx, Resultados_mesa_presidencial_TRICEL_2v_2021-1.xlsx),
the "Votos TRICEL" column (the counts as qualified by the Tribunal Calificador de Elecciones). arg: cl-nat-2021-11-21.
Layout: sheet CHILE (one row per mesa x candidate-or-category) and sheet EXTRANJERO (mesas abroad, no region/commune/type columns),
plus sheet TOTAL (the publisher's national totals, Chile and abroad). Both sheets are read; the TOTAL sheet only for the check.
A poll is one mesa: Chile = Nro. Región|Comuna|Circ. Electoral|Local|Nro. Mesa|Tipo de mesa; abroad = Continente|País|Circ. Electoral|Local|Nro. Mesa.
Options: rows whose Nro. en Voto is below 900 (7 candidates in round 1 in the file's order, 2 finalists in round 2, named as in round 1).
VOTOS NULOS (900) and VOTOS EN BLANCO (901) are not options. Rows dropped (rule 1): the trailing empty row and the TOTALES row of each sheet
(the TOTALES cell is a formula string; recognised by Candidato == "TOTALES" or an empty Nro. Mesa); and a mesa whose nine (round 2: four)
cells are all empty (one such mesa in round 1; not constituted). A cell with no number is read as 0 for a mesa that has other numbers
(the sums then equal the publisher's TOTAL sheet exactly; read otherwise they would not). Mesas in only one round are dropped (counted in facts).
Municipality: Comuna (abroad: País). Ballot style: "all". Type of poll: the file's "Tipo de mesa" (M, V, or empty = "(blank)"; the file does not
say what they mean); abroad mesas have no such column and are typed "EXTRANJERO". Kind: rounds. ref: round2 -> round1, round1 -> None.
The 2022 constitutional plebiscite by mesa was not obtainable (see by_hand_latam_a.md), so there is no cl_ref.py."""
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {1: "Resultados_Mesa_PRESIDENCIAL_Tricel_1v.xlsx", 2: "Resultados_Mesa_PRESIDENCIAL_Tricel_2v.xlsx"}


def _parse(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True)
    parts = []
    for ws in wb.worksheets[:2]:
        rows = ws.iter_rows(values_only=True)
        h = [str(c) for c in next(rows)]
        d = pd.DataFrame(list(rows), columns=[x if x != "None" else f"x{i}" for i, x in enumerate(h)])
        if ws.title == "CHILE":
            d = d[d["Candidato"].notna() & d["Mesa"].notna()]
            key = d[["Región", "Comuna", "Circ.Electoral", "Local", "Mesa", "Tipo mesa"]].astype(object).fillna("").astype(str).agg("|".join, axis=1)
            o = pd.DataFrame({"key": "CL|" + key, "muni": d["Comuna"].astype(str), "grp": d["Tipo mesa"].fillna("(blank)").astype(str)})
            code, cand, vv, el = "Nro.voto", "Candidato", "Votos TRICEL", "Electores"
        else:
            d = d[d["candidato"].notna() & d["mesa_numero"].notna()]
            key = d[["continente_nombre", "pais_nombre", "circ_electoral", "local_votacion", "mesa_numero"]].astype(object).fillna("").astype(str).agg("|".join, axis=1)
            o = pd.DataFrame({"key": "EX|" + key, "muni": d["pais_nombre"].astype(str), "grp": "EXTRANJERO"})
            code, cand, vv, el = "nro_voto", "candidato", "Votos TRICEL", "mesa_electores"
        o["code"] = d[code].astype(float).values
        o["cand"] = d[cand].astype(str).values
        o["v"] = pd.to_numeric(d[vv], errors="coerce").values
        o["electors"] = pd.to_numeric(d[el], errors="coerce").values
        parts.append(o)
    tot = {}
    ws = wb["TOTAL"]
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if r[1] and isinstance(r[2], (int, float)):
            tot[str(r[1]).upper()] = int(r[2]) + int(r[3])
    return pd.concat(parts, ignore_index=True), tot


def _load(root, arg, rnd):
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres_r{rnd}.parquet"
    tp = cache.with_suffix(".tot.json")
    import json
    if cache.exists() and tp.exists():
        return pd.read_parquet(cache), json.loads(tp.read_text())
    p, tot = _parse(Path(root) / arg / FILES[rnd])
    cache.parent.mkdir(parents=True, exist_ok=True)
    p.to_parquet(cache); tp.write_text(json.dumps(tot))
    return p, tot


def read(root, arg=None):
    arg = arg or "cl-nat-2017-11-19"
    facts, tabs = {}, {}
    for rnd in (1, 2):
        p, tot = _load(root, arg, rnd)
        facts[f"round{rnd}_publisher_TOTAL_sheet"] = tot
        s = p.groupby("key").v.apply(lambda x: x.notna().any())
        allempty = set(s.index[~s]); p = p[~p.key.isin(allempty)]
        facts[f"round{rnd}_mesas_in_file"] = int(len(s)); facts[f"round{rnd}_all_empty_mesas_dropped"] = len(allempty)
        p = p.assign(v=p.v.fillna(0))
        pos = p[p.code < 900]
        W = pos.pivot_table(index="key", columns="cand", values="v", aggfunc="sum")
        order = list(pd.unique(pos.cand)); W = W[order]
        facts[f"round{rnd}_sums"] = {c: int(W[c].sum()) for c in order}
        facts[f"round{rnd}_sum_null"] = int(p[p.code == 900].v.sum()); facts[f"round{rnd}_sum_blank"] = int(p[p.code == 901].v.sum())
        facts[f"round{rnd}_equals_publisher_TOTAL"] = all(int(W[c].sum()) == tot.get(c.upper(), -1) for c in order)
        tabs[rnd] = (W, p.drop_duplicates("key").set_index("key"))
    W1, m1 = tabs[1]; W2, m2 = tabs[2]
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids)); facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    fin = list(W2.columns); assert all(f in W1.columns for f in fin)
    W1 = W1.loc[ids]; W2 = W2.loc[ids, fin]
    facts["polls_kept"] = len(ids)
    return {"turnout": {"round1": {"registered": m1.loc[ids].electors.to_numpy(float)}, "round2": {"registered": m2.loc[ids].electors.to_numpy(float)}},  # the file's Electores / mesa_electores cell; no voters cell
            "name": arg, "tested_on": "Chile president 2021, round 1 (21 Nov) and round 2 (19 Dec), mesa (Chile and abroad)",
            "kind": "rounds", "ids": ids, "muni": m1.loc[ids].muni.tolist(), "grp": m1.loc[ids].grp.tolist(),
            "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": list(W1.columns), "V": W1.values.astype(float), "ref": None},
                         "round2": {"opts": fin, "V": W2.values.astype(float), "ref": "round1"}},
            "facts": facts}
