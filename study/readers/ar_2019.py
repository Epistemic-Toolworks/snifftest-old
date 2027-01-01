"""Argentina, general election of 27 October 2019 (president, one round), provisional count by mesa. arg: ar-nat-2019-10-27.
Source: Direccion Nacional Electoral, 2019-provisorios_generales.zip -> 2019_Generales/ResultadosElectorales.csv (658 MB unzipped,
comma-separated, quoted, UTF-8, one row per mesa x office x list x type of vote; recuento_tipo is PROVISORIO on every row).
The file carries all national offices; ONLY rows with cargo_nombre "PRESIDENTE" are taken. A poll is one mesa, identified by
distrito_id|seccion_id|circuito_id|mesa_id (mesa_id alone repeats between districts and circuits). The file has no row of totals.
Options: the votos_tipo == POSITIVO rows by agrupacion_nombre (the six presidential tickets, named by their party/front), in the order
of first appearance in the file. EN BLANCO, NULO, IMPUGNADO, RECURRIDO and COMANDO rows are not options (rule 2).
Rows dropped (rule 1): a mesa whose every vote count (positive, blank, null, ...) is zero (listed but not counted yet); counted in facts.
Municipality: the circuito (the smallest area above the mesa the file gives), keyed distrito|seccion|circuito. Electoral district:
distrito (the province), not a ballot style: one national ballot, style "all". Type of poll: the file's mesa_tipo (only NATIVOS), so one
type. Kind: lists (one national round, six tickets). ref: None. The first-run parse takes about 10 s; the filtered table is cached as
parquet in _derived/readers_cache/. facts: sums of options, blank, null per the rows, the number of mesas, and the publisher's
definitive totals from 2019_pv_definitivos_total_pais_paso_y_generales_1.xlsx (see VERIFY.txt: the provisional count and the definitive count
differ)."""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ZIP = "2019-provisorios_generales.zip"
MEMBER = "2019_Generales/ResultadosElectorales.csv"
COLS = ["distrito_id", "seccion_id", "circuito_id", "mesa_id", "mesa_electores", "mesa_tipo", "cargo_nombre",
        "agrupacion_nombre", "votos_tipo", "votos_cantidad"]


def _load(root, arg):
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    parts = []
    with zipfile.ZipFile(Path(root) / arg / ZIP) as zf, zf.open(MEMBER) as f:
        for ch in pd.read_csv(f, chunksize=500_000, dtype=str, usecols=COLS, keep_default_na=False):
            parts.append(ch[ch.cargo_nombre.str.upper().str.startswith("PRESIDENTE")])
    p = pd.concat(parts, ignore_index=True)
    p["key"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id + "|" + p.mesa_id
    p["muni"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id
    p["v"] = p.votos_cantidad.astype(int)
    p["electors"] = p.mesa_electores.astype(int)
    p = p.drop(columns=["votos_cantidad", "mesa_electores", "cargo_nombre", "mesa_id", "seccion_id", "circuito_id"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    p.to_parquet(cache)
    return p


def _publisher_totals(root, arg):
    import openpyxl
    wb = openpyxl.load_workbook(Path(root) / arg / "2019_pv_definitivos_total_pais_paso_y_generales_1.xlsx", read_only=True, data_only=True)
    out = {}
    for r in wb["TOTAL PAIS GENERALES"].iter_rows(values_only=True):
        if isinstance(r[0], (int, float)) and isinstance(r[1], str) and isinstance(r[2], (int, float)):
            out[r[1].strip()] = int(r[2])
    wb.close()
    return out


def read(root, arg=None):
    arg = arg or "ar-nat-2019-10-27"
    p = _load(root, arg)
    tot = p.groupby("key").v.sum()
    drop = set(tot.index[tot == 0])
    facts = {"mesas_in_file": int(p.key.nunique()), "all_zero_mesas_dropped": len(drop)}
    p = p[~p.key.isin(drop)]
    pos = p[p.votos_tipo == "POSITIVO"]
    order = list(pd.unique(pos.agrupacion_nombre))
    W = pos.pivot_table(index="key", columns="agrupacion_nombre", values="v", aggfunc="sum", sort=False)[order]
    keys = list(pd.unique(p.key))
    W = W.reindex(keys).fillna(0)
    info = p.drop_duplicates("key").set_index("key").loc[keys]
    facts["sums_options"] = {c: int(W[c].sum()) for c in order}
    facts["sum_blank"] = int(p[p.votos_tipo == "EN BLANCO"].v.sum()); facts["sum_null"] = int(p[p.votos_tipo == "NULO"].v.sum())
    facts["sum_impugnado"] = int(p[p.votos_tipo == "IMPUGNADO"].v.sum()); facts["sum_recurrido"] = int(p[p.votos_tipo == "RECURRIDO"].v.sum())
    facts["electors_kept_mesas"] = int(info.electors.sum())
    facts["publisher_definitive_totals_sheet_TOTAL_PAIS_GENERALES"] = _publisher_totals(root, arg)
    # registered: the file's own mesa_electores cell per mesa; no voters / valid-total cell in the file (only per-list rows), so no voters figure
    return {"turnout": {"registered": info.electors.to_numpy(float)},
            "name": arg, "tested_on": "Argentina, general election 27 Oct 2019, president (provisional count), mesa",
            "kind": "lists", "ids": keys, "muni": info.muni.tolist(), "grp": info.mesa_tipo.tolist(), "style": ["all"] * len(keys),
            "contests": {"lists": {"opts": order, "V": W.values.astype(float), "ref": None}}, "facts": facts}
