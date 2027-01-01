"""Argentina presidential election 2015, provisional count by mesa (Direccion Nacional Electoral open data, datos.gob.ar).
arg: the data folder's name.
  ar-nat-2015-10-25  kind lists:  the first round (general election, 25 Oct 2015), six tickets
  ar-nat-2015-11-22  kind rounds: round1 (25 Oct) and round2 (the run-off "ballotage", 22 Nov 2015); reads both folders
Files: 2015-provisorios_generales.zip -> 2015_Generales/ResultadosElectorales.csv (1.24 GB unzipped, all offices on the ballot)
and 2015-provisorios_ballotage.zip -> 2015_Ballotage/ResultadosElectorales.csv, quoted CSV, one row per mesa x office x list x
type of vote, read in chunks from the zip (nothing extracted). ONLY rows with cargo_nombre starting PRESIDENTE are taken.
A poll is one mesa, keyed distrito_id|seccion_id|circuito_id|mesa_id with the ids stripped of padding (mesa_id alone repeats
between districts and circuits). No row in either file is a total.
Options: the votos_tipo == POSITIVO rows by agrupacion_nombre (stripped), in the file's order of first appearance. EN BLANCO, NULO,
IMPUGNADO and RECURRIDO are not options (rule 2). The run-off file names the finalists without the word ALIANZA
("CAMBIEMOS", "FRENTE PARA LA VICTORIA"); they are renamed to the round-1 names ("ALIANZA CAMBIEMOS", "ALIANZA FRENTE PARA LA
VICTORIA") so that the two rounds carry the same names (rule 6).
Rows dropped (rule 1): a mesa whose every vote count (positive, blank, null, recurred, impugned) is zero in a round (listed but not
counted; 1,162 in the first round, 0 in the run-off), counted in facts. Round 1 also lists 1,364 mesas of type EXTRANJEROS (foreign
residents' mesas) with zero for every ticket; those that carry any impugned count are kept (rule 1: not void), the rest are dropped
as all-zero; both numbers are in facts. For `rounds`, mesas not in both rounds are dropped after that and counted in facts
(the run-off file has no EXTRANJEROS mesa).
Municipality: the circuito (the smallest area above the mesa the file gives), keyed distrito|seccion|circuito. Ballot style: "all"
(one national ballot). Type of poll: the file's mesa_tipo (NATIVOS, EXTRANJEROS); for rounds, the round-1 type (the run-off
mesas are all NATIVOS), which rule 5 pools below 150 polls.
Kind: lists (first round alone) or rounds. ref: round2 -> round1, round1 -> None.
No cache is written (the 1.2 GB first-round file parses in about 40 s).
facts: sums of the options, blank, null, recurred, impugned, electors; and the publisher's national totals from
resultados_2015_nacionales_presidente_y_vicepresidente.xlsx (first round) / resultados_2015_segunda_vuelta_presidente_y_vicepresidente.xlsx
(run-off), sheet Nacional, with the differences: the publisher's file is the official (definitive) count, the mesa file the
provisional scrutiny, so the sums fall short; see VERIFY.txt."""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

R1, R2 = "ar-nat-2015-10-25", "ar-nat-2015-11-22"
ZIPS = {R1: ("2015-provisorios_generales.zip", "2015_Generales/ResultadosElectorales.csv", "resultados_2015_nacionales_presidente_y_vicepresidente.xlsx"),
        R2: ("2015-provisorios_ballotage.zip", "2015_Ballotage/ResultadosElectorales.csv", "resultados_2015_segunda_vuelta_presidente_y_vicepresidente.xlsx")}
COLS = ["distrito_id", "seccion_id", "circuito_id", "mesa_id", "mesa_electores", "mesa_tipo", "cargo_nombre", "agrupacion_nombre", "votos_tipo", "votos_cantidad"]


def _load(root, folder):
    z, m, _ = ZIPS[folder]
    parts = []
    with zipfile.ZipFile(Path(root) / folder / z) as zf, zf.open(m) as f:
        for ch in pd.read_csv(f, chunksize=500_000, dtype=str, usecols=COLS, keep_default_na=False):
            parts.append(ch[ch.cargo_nombre.str.upper().str.strip().str.startswith("PRESIDENTE")])
    p = pd.concat(parts, ignore_index=True)
    for c in ["distrito_id", "seccion_id", "circuito_id", "mesa_id", "agrupacion_nombre", "votos_tipo", "mesa_tipo"]:
        p[c] = p[c].str.strip()
    p["key"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id + "|" + p.mesa_id
    p["muni"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id
    p["v"] = p.votos_cantidad.astype(int)
    p["electors"] = p.mesa_electores.astype(int)
    return p.drop(columns=["votos_cantidad", "mesa_electores", "cargo_nombre", "seccion_id", "circuito_id", "mesa_id"])


def _publisher(root, folder):
    import openpyxl
    wb = openpyxl.load_workbook(Path(root) / folder / ZIPS[folder][2], read_only=True, data_only=True)
    out = {}
    for r in wb["Nacional"].iter_rows(values_only=True, max_col=4):
        if isinstance(r[1], str) and isinstance(r[2], (int, float)):
            out[r[1].strip()] = int(r[2])
    wb.close()
    return out


def _round(root, folder, label):
    p = _load(root, folder)
    tot = p.groupby("key").v.sum()
    drop = set(tot.index[tot == 0])
    facts = {f"{label}_mesas_in_file": int(p.key.nunique()), f"{label}_all_zero_mesas_dropped": len(drop)}
    facts[f"{label}_mesas_by_type_in_file"] = p.drop_duplicates("key").mesa_tipo.value_counts().to_dict()
    p = p[~p.key.isin(drop)]
    pos = p[p.votos_tipo == "POSITIVO"]
    order = list(pd.unique(pos.agrupacion_nombre))
    W = pos.pivot_table(index="key", columns="agrupacion_nombre", values="v", aggfunc="sum", sort=False)[order]
    facts[f"{label}_sums_options"] = {c: int(W[c].sum()) for c in order}
    for k, t in (("blank", "EN BLANCO"), ("null", "NULO"), ("recurred", "RECURRIDO"), ("impugned", "IMPUGNADO")):
        facts[f"{label}_sum_{k}"] = int(p[p.votos_tipo == t].v.sum())
    facts[f"{label}_electors_kept_mesas"] = int(p.drop_duplicates("key").electors.sum())
    zero_pos = W.index[W.sum(axis=1) == 0]
    facts[f"{label}_polls_kept_with_zero_valid_votes"] = int(len(zero_pos))
    pub = _publisher(root, folder)
    facts[f"{label}_publisher_national_totals"] = pub
    meta = p.drop_duplicates("key").set_index("key")
    return W, order, meta, pub, facts


def _compare(sums, pub):
    out = {}
    for c, v in sums.items():
        want = pub.get(c) if c in pub else pub.get(c.replace("ALIANZA ", "").strip())
        if want is None:
            want = next((x for k, x in pub.items() if k.replace("ALIANZA ", "").strip() == c.replace("ALIANZA ", "").strip()), None)
        out[c] = {"file": v, "publisher": want, "file_minus_publisher": None if want is None else v - want}
    return out


def read(root, arg=None):
    arg = arg or R1
    W1, o1, m1, pub1, f1 = _round(root, R1, "round1")
    f1["round1_vs_publisher"] = _compare(f1["round1_sums_options"], pub1)
    f1["round1_note"] = "publisher = official count (resultados_2015_nacionales_...xlsx); mesa file = provisional scrutiny"
    if arg == R1:
        keys = list(W1.index)
        info = m1.loc[keys]
        return {"turnout": {"registered": info.electors.to_numpy(float)},  # mesa_electores; the file has no voters / valid-total cell
                "name": arg, "tested_on": "Argentina president 2015, first round (25 Oct), mesa; provisional count", "kind": "lists",
                "ids": keys, "muni": info.muni.tolist(), "grp": info.mesa_tipo.tolist(), "style": ["all"] * len(keys),
                "contests": {"lists": {"opts": o1, "V": W1.values.astype(float), "ref": None}}, "facts": f1}
    W2, o2, m2, pub2, f2 = _round(root, R2, "round2")
    rn = {c: ("ALIANZA " + c if ("ALIANZA " + c) in o1 else c) for c in o2}
    W2 = W2.rename(columns=rn)
    fin = list(W2.columns)
    assert all(c in W1.columns for c in fin), (fin, o1)
    facts = {**f1, **f2}
    facts["round2_vs_publisher"] = _compare(facts["round2_sums_options"], pub2)
    facts["round2_renamed"] = rn
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids)); facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    facts["polls_kept"] = len(ids)
    W1 = W1.loc[ids]; W2 = W2.loc[ids]
    info = m1.loc[ids]
    return {"turnout": {"round1": {"registered": info.electors.to_numpy(float)}, "round2": {"registered": m2.loc[ids].electors.to_numpy(float)}},  # mesa_electores per round
            "name": arg, "tested_on": "Argentina president 2015, first round (25 Oct) and run-off (22 Nov), mesa; provisional count",
            "kind": "rounds", "ids": ids, "muni": info.muni.tolist(), "grp": info.mesa_tipo.tolist(), "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": o1, "V": W1[o1].values.astype(float), "ref": None},
                         "round2": {"opts": fin, "V": W2[fin].values.astype(float), "ref": "round1"}}, "facts": facts}
