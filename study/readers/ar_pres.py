"""Argentina 2023 presidential election, first round (22 Oct 2023) and run-off (19 Nov 2023), by mesa.
Source: Direccion Nacional Electoral, provisional count (the only count the national open-data portal offers
for 2023; NOT the definitive count). arg: the vote's folder name (ar-nat-2023-10-22).

File: two zips, each holding one long CSV (one row per mesa x office x list x type of vote). The general-election
file carries all national offices; ONLY rows with cargo_nombre "PRESIDENTE Y VICE" are taken (the run-off file has
only that office). A poll is one mesa, identified by distrito_id|seccion_id|circuito_id|mesa_id (mesa_id alone
repeats between circuits).
Options: the votos_tipo == POSITIVO rows by list (agrupacion_nombre), in the file's order. EN BLANCO, NULO,
IMPUGNADO, RECURRIDO and COMANDO are not options. Round 2 = the two finalists, named as in round 1.
Rows dropped (rule 1): a mesa whose every vote count (positive, blank, null, ...) is zero in a round (the
provisional file lists it but not yet counted), and in the run-off every mesa the file marks estado_final
"NO ESCRUTADO". The file has no row of totals. Mesas not in both rounds are dropped after that (counted in facts).
Municipality: the circuito (the smallest area above the mesa the file gives), keyed distrito|seccion|circuito
(circuito ids repeat across secciones). Ballot style: "all" (one national ballot). Type of poll: the file's
mesa_tipo (the only value is NATIVOS), so one type. Kind: rounds. ref: round2 -> round1, round1 -> None.
facts: sums of options, blank, null and electors per round; the official totals were not compared (see VERIFY.txt)."""
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

MEMBERS = {1: ("2023_generales_1.zip", "2023_Generales/ResultadoElectorales_2023_Generales.csv"),
           2: ("2023_segundavuelta.zip", "2023_segundavuelta/ResultadosElectorales_2023_SegundaVuelta.csv")}
COLS = ["distrito_id", "seccion_id", "circuito_id", "mesa_id", "mesa_tipo", "mesa_electores", "cargo_nombre",
        "agrupacion_nombre", "votos_tipo", "votos_cantidad"]


def _load(root, arg, rnd):
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres_r{rnd}.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    z, m = MEMBERS[rnd]
    cols = COLS + (["estado_final"] if rnd == 2 else [])
    parts = []
    with zipfile.ZipFile(Path(root) / arg / z) as zf, zf.open(m) as f:
        for ch in pd.read_csv(f, chunksize=1_000_000, dtype=str, usecols=cols, keep_default_na=False):
            parts.append(ch[ch.cargo_nombre.str.upper().str.startswith("PRESIDENTE")])
    p = pd.concat(parts, ignore_index=True)
    p["key"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id + "|" + p.mesa_id
    p["v"] = p.votos_cantidad.astype(int)
    p["electors"] = p.mesa_electores.astype(int)
    p = p.drop(columns=["votos_cantidad", "mesa_electores", "cargo_nombre"])
    cache.parent.mkdir(parents=True, exist_ok=True)
    p.to_parquet(cache)
    return p


def read(root, arg=None):
    arg = arg or "ar-nat-2023-10-22"
    facts = {}
    tabs = {}
    for rnd in (1, 2):
        p = _load(root, arg, rnd)
        tot = p.groupby("key").v.sum()
        drop = set(tot.index[tot == 0])
        facts[f"round{rnd}_mesas_in_file"] = int(p.key.nunique())
        facts[f"round{rnd}_all_zero_mesas_dropped"] = len(drop)
        if rnd == 2:
            ne = set(p.key[p.estado_final != "ESCRUTADO"])
            facts["round2_NO_ESCRUTADO_mesas_dropped"] = len(ne)
            drop |= ne
        facts[f"round{rnd}_mesas_dropped_total"] = len(drop)
        p = p[~p.key.isin(drop)]
        facts[f"round{rnd}_sum_blank"] = int(p[p.votos_tipo == "EN BLANCO"].v.sum())
        facts[f"round{rnd}_sum_null"] = int(p[p.votos_tipo == "NULO"].v.sum())
        pos = p[p.votos_tipo == "POSITIVO"]
        W = pos.pivot_table(index="key", columns="agrupacion_nombre", values="v", aggfunc="sum")
        order = list(pd.unique(pos.agrupacion_nombre))
        facts[f"round{rnd}_sums"] = {c: int(W[c].sum()) for c in order}
        facts[f"round{rnd}_electors_sum"] = int(p.drop_duplicates("key").electors.sum())
        meta = p.drop_duplicates("key").set_index("key")
        tabs[rnd] = (W[order], meta)
    W1, m1 = tabs[1]; W2, m2 = tabs[2]
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids)); facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    W1 = W1.loc[ids]; W2 = W2.loc[ids]
    fin = list(W2.columns)
    assert all(f in W1.columns for f in fin)
    muni = [k.rsplit("|", 1)[0] for k in ids]
    facts["polls_kept"] = len(ids)
    # registered: the file's own mesa_electores cell per round; no voters / valid-total cell in the file, so no voters figure
    return {"turnout": {"round1": {"registered": m1.loc[ids].electors.to_numpy(float)}, "round2": {"registered": m2.loc[ids].electors.to_numpy(float)}},
            "name": arg, "tested_on": "Argentina president 2023, round 1 (22 Oct) and run-off (19 Nov), mesa; provisional count",
            "kind": "rounds", "ids": ids, "muni": muni,
            "grp": m1.loc[ids].mesa_tipo.tolist(), "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": list(W1.columns), "V": W1.values.astype(float), "ref": None},
                         "round2": {"opts": fin, "V": W2[fin].values.astype(float), "ref": "round1"}},
            "facts": facts}
