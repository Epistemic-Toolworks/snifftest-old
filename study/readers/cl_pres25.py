"""Chile presidential election, first round, 16 November 2025, by mesa. arg: cl-nat-2025-11-16.
Source: Servel "Resultados preliminares" zip PRELIMINARES_PRESIDENTE_DE_LA_REPUBLICA.zip (preliminary counts with the
actas; NOT the Tricel-qualified counts of cl_pres.py). Two xlsx files, each with one sheet of one row per mesa x
candidate-or-category: ..._En_Chile.xlsx (485,664 rows, 40,472 mesas) and ..._En_Extranjero.xlsx (5,100 rows, 425 mesas).
Both are read. The second round (14 Dec 2025) is not published by mesa by Servel (see by_hand_latam2.md): this folder has the
first round only, so the kind is `lists` (one national round, eight candidates), not `rounds`.
A poll is one mesa: Chile key "CL|cod_mesa", abroad "EX|cod_mesa" (cod_mesa is unique in each file).
Options: rows with nro_en_voto 1..8, the eight candidates in the file's order (Parisi, Jara, Enriquez-Ominami, Kaiser, Kast,
Artes, Matthei, Mayne-Nicholls). Not options: 900 "Votos Nulos", 901 "Votos en Blanco".
Rows dropped (rule 1): the per-mesa subtotal rows 904 "Total Sufragios Validamente Emitidos" and 905 "Total Suma Calculada"
(recognised by nro_en_voto >= 904; they are added up in facts, not used); and every mesa whose twelve cells are all empty
(not yet counted when the file was cut: 11 in Chile, counted in facts). In the other mesas an empty cell is read as 0 (the sum
of the eight candidates then equals the file's own row 904 at every mesa).
The file marks mesas "MESA DESCUADRADA" (the actas do not add up) or "ERROR MAGNITUD/SUPERA INSCRITOS" in incidencia_mesa:
they are kept (rule 1: not void, not merged) and counted in facts.
Municipality: comuna (abroad: pais). Electoral district: distrito (Chile only), not used. Ballot style: "all" (one national
ballot). Type of poll: the file has no column for it; "Chile" and "abroad" (the file the mesa sits in).
Parsing 36 MB of xlsx takes about 20 s; the parsed table is cached as parquet in _derived/readers_cache/.
facts: sums of the options, null, blank, and row 904 per file. The publisher has no totals file for the preliminary count, so the
sums were NOT compared with a publisher total (see VERIFY.txt)."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ZIP = "PRELIMINARES_PRESIDENTE_DE_LA_REPUBLICA.zip"
MEMBERS = {"chile": "PRELIMINARES_PRESIDENTE_DE_LA_REPUBLICA_En_Chile.xlsx",
           "ext": "PRELIMINARES_PRESIDENTE_DE_LA_REPUBLICA_En_Extranjero.xlsx"}


def _parse(root, arg):
    import openpyxl
    parts = []
    with zipfile.ZipFile(Path(root) / arg / ZIP) as z:
        for k, m in MEMBERS.items():
            wb = openpyxl.load_workbook(io.BytesIO(z.read(m)), read_only=True)
            rows = wb.worksheets[0].iter_rows(values_only=True)
            h = next(rows)
            d = pd.DataFrame(list(rows), columns=h); wb.close()
            if k == "chile":
                o = pd.DataFrame({"key": "CL|" + d.cod_mesa.astype(str), "muni": d.comuna.astype(str), "grp": "Chile",
                                  "v": d.votos_preliminares, "incid": d.incidencia_mesa.fillna("")})
            else:
                o = pd.DataFrame({"key": "EX|" + d.cod_mesa.astype(str), "muni": d.pais.astype(str), "grp": "abroad",
                                  "v": d.votos, "incid": d.incidencia_mesa.fillna("")})
            o["code"] = d.nro_en_voto.astype(int); o["cand"] = d.nombre_candidato.astype(str)
            o["electors"] = d.electores.astype(float)
            parts.append(o)
    return pd.concat(parts, ignore_index=True)


def _load(root, arg):
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres_r1_v2.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    p = _parse(root, arg)
    cache.parent.mkdir(parents=True, exist_ok=True)
    p.to_parquet(cache)
    return p


def read(root, arg=None):
    arg = arg or "cl-nat-2025-11-16"
    p = _load(root, arg)
    facts = {"rows_in_file": int(len(p)), "mesas_in_file": int(p.key.nunique())}
    anyv = p.groupby("key").v.apply(lambda x: x.notna().any())
    empty = set(anyv.index[~anyv])
    facts["all_empty_mesas_dropped"] = {"chile": int(sum(k.startswith("CL") for k in empty)), "abroad": int(sum(k.startswith("EX") for k in empty))}
    p = p[~p.key.isin(empty)]
    facts["empty_cells_read_as_0_in_options"] = int(p[p.code < 900].v.isna().sum())
    facts["empty_cells_read_as_0_in_null_blank"] = int(p[(p.code >= 900) & (p.code < 904)].v.isna().sum())
    inc = p.drop_duplicates("key")
    facts["incidencia_mesa_counts"] = {str(k) or "(none)": int(v) for k, v in inc.incid.value_counts().items()}
    raw = p
    p = p.assign(v=p.v.fillna(0))
    pos = p[p.code < 900]
    order = list(pd.unique(pos.cand))
    W = pos.pivot_table(index="key", columns="cand", values="v", aggfunc="sum", sort=False)[order]
    keys = list(pd.unique(pos.key)); W = W.loc[keys]
    sub = p[p.code == 904].set_index("key").v.reindex(W.index)
    facts["mesas_where_options_differ_from_row_904"] = int((W.sum(axis=1) != sub).sum())
    facts["sums_options"] = {c: int(W[c].sum()) for c in order}
    facts["sum_nulos"] = int(p[p.code == 900].v.sum()); facts["sum_blancos"] = int(p[p.code == 901].v.sum())
    facts["sum_row_904_valid_votes"] = int(p[p.code == 904].v.sum())
    facts["sum_row_905_calculated"] = int(p[p.code == 905].v.sum())
    facts["publisher_totals_compared"] = "none: the zip has no totals file (preliminary count)"
    info = inc.set_index("key").loc[keys]
    # voters: the file's own row 904 (Total Sufragios Validamente Emitidos, a stated valid total) + its own 900 nulos + 901 blancos; NaN if any is empty
    st = lambda c: raw[raw.code == c].drop_duplicates("key").set_index("key").v.reindex(keys).to_numpy(float)
    voters = st(904) + st(900) + st(901)
    return {"turnout": {"registered": info.electors.to_numpy(float), "voters": voters},
            "name": arg, "tested_on": "Chile president, first round 16 Nov 2025 (preliminary counts), mesa (Chile and abroad)",
            "kind": "lists", "ids": keys, "muni": info.muni.tolist(), "grp": info.grp.tolist(), "style": ["all"] * len(keys),
            "contests": {"lists": {"opts": order, "V": W.values.astype(float), "ref": None}}, "facts": facts}
