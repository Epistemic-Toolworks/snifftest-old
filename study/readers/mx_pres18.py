"""Mexico, INE "Computos Distritales 2018" database, presidential election of 1 July 2018, one row per acta (casilla).
arg: the vote's folder name, "mx-nat-2018-07-01" (default). Reads, in memory, 20180708_2130_CW.zip ->
20180708_2130_CW_presidencia.zip -> presidencia.csv (ISO-8859-1, "|" separated) and presidencia_candidaturas_2018.csv.
Same family as mx_pres.py (2024) but a different layout: the csv has 6 lines before the column row (sep=|, PRESIDENCIA, time,
the header of INE's totals line, the totals line, a blank), the identifying columns are ID_ESTADO / NOMBRE_ESTADO / ID_DISTRITO /
NOMBRE_DISTRITO (not ID_ENTIDAD), the vote columns are different (below) and the text cells carry no ="..." wrapper.
INE's own totals line (ACTAS_ESPERADAS|ACTAS_COMPUTADAS|...|TOTAL_VOTOS) is compared in facts.

Poll = one row = one casilla (CLAVE_CASILLA, unique; 156,840 rows). Casillas of types B basica, C contigua, E extraordinaria,
S especial, plus 32 rows of type M (SECCION 0000, one per state, "ID_DISTRITO 0": the votes of Mexicans abroad counted state by
state; they are polls with their own type, rule 1).
Dropped (rule 1): casillas not installed or whose package was not delivered, as INE marks them in OBSERVACIONES ("Casilla no
instalada", "Paquete no entregado", with or without "(Para recuento ...)"): 209 rows (16 + 193, the same two counts as INE's site JSON).
Counted in facts, with a check of whether their vote cells are "-" / empty.
Options = the party and coalition-combination columns exactly as the file gives them, in the file's order: PAN, PRI, PRD, PVEM, PT,
MOVIMIENTO CIUDADANO, NUEVA ALIANZA, MORENA, ENCUENTRO SOCIAL, then the 12 combination columns (PAN_PRD_MC ... MORENA_PES), then the
two independent candidates CAND_IND_01, CAND_IND_02 (the candidaturas file names them CI_39987 Zavala and CI_76991 Rodriguez Calderon; that
CAND_IND_01 = the first and CAND_IND_02 = the second is the reader's reading of the order, not stated in the file). The combination columns
are separate ballot-box marks and stay separate options (not split among the parties). CNR (unregistered candidates) and VN (null votes)
are not options (rule 2).
Municipality: the file has no municipality column; the smallest area above the casilla it gives is the SECCION, so muni =
"<ID_ESTADO>-<SECCION>" (section numbers repeat across states). Ballot style: "all" (one national ballot). Type of poll: TIPO_CASILLA
as published (B, C, E, S, M); the runner pools a type under 150 polls. Kind: lists. ref: None. ids = CLAVE_CASILLA (quotes stripped)."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MOVIMIENTO CIUDADANO", "NUEVA ALIANZA", "MORENA", "ENCUENTRO SOCIAL",
        "PAN_PRD_MC", "PAN_PRD", "PAN_MC", "PRD_MC", "PRI_PVEM_NA", "PRI_PVEM", "PRI_NA", "PVEM_NA", "PT_MORENA_PES",
        "PT_MORENA", "PT_PES", "MORENA_PES", "CAND_IND_01", "CAND_IND_02"]
OUTER, INNER = "20180708_2130_CW.zip", "20180708_2130_CW_presidencia.zip"
CSV, CAND = "20180708_2130_CW_presidencia/presidencia.csv", "20180708_2130_CW_presidencia/presidencia_candidaturas_2018.csv"


def _num(s):
    return pd.to_numeric(s.str.replace(",", ""), errors="coerce")


def read(root, arg=None):
    arg = arg or "mx-nat-2018-07-01"
    with zipfile.ZipFile(Path(root) / arg / OUTER) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(INNER)))
    raw = inner.read(CSV).decode("latin-1").splitlines()
    cand = pd.read_csv(io.StringIO(inner.read(CAND).decode("latin-1").split("\n", 1)[1]), sep="|", dtype=str)
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    pub = dict(zip(raw[i].split("|"), [float(x.replace(",", "")) for x in raw[i + 1].split("|")]))
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA|"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), sep="|", dtype=str, keep_default_na=False)
    t["CLAVE_CASILLA"] = t["CLAVE_CASILLA"].str.strip("'")
    obs = t["OBSERVACIONES"]
    drop = obs.str.contains("Casilla no instalada|Paquete no entregado", regex=True)
    dash = (t[OPTS] == "-").all(axis=1) | (t[OPTS] == "").all(axis=1)
    allv = pd.DataFrame({c: _num(t[c]) for c in OPTS + ["CNR", "VN", "TOTAL_VOTOS_CALCULADOS"]}).fillna(0)
    facts = {"rows_in_file": int(len(t)), "rows_dropped_not_installed_or_package_not_delivered": int(drop.sum()),
             "dropped_by_reason": obs[drop].value_counts().to_dict(),
             "dropped_rows_with_all_option_cells_dash_or_empty": int((drop & dash).sum()),
             "dropped_rows_with_votes_in_cells": int((drop & ~dash).sum()),
             "kept_rows_with_all_option_cells_dash_or_empty": int((~drop & dash).sum()),
             "INE_header": pub, "sum_TOTAL_VOTOS_CALCULADOS_all_rows": float(allv["TOTAL_VOTOS_CALCULADOS"].sum()),
             "header_TOTAL_VOTOS": pub.get("TOTAL_VOTOS"),
             "rows_where_components_differ_from_TOTAL_VOTOS_CALCULADOS": int((allv[OPTS + ["CNR", "VN"]].sum(axis=1) != allv["TOTAL_VOTOS_CALCULADOS"]).sum()),
             "sum_LISTA_NOMINAL_CASILLA_all_rows": float(_num(t["LISTA_NOMINAL_CASILLA"]).sum()),
             "header_LISTA_NOMINAL_ACTAS_COMPUTADAS": pub.get("LISTA_NOMINAL_ACTAS_COMPUTADAS"),
             "header_ACTAS_COMPUTADAS": pub.get("ACTAS_COMPUTADAS"), "rows_with_votes_recorded": int((~drop).sum())}
    who = dict(zip(cand.PARTIDO_CI, cand.CANDIDATURA_PROPIETARIA)); ci = [k for k in who if k.startswith("CI_")]
    byc = {}
    for c, name in zip(OPTS, [who.get(o, who.get(o.replace("MOVIMIENTO CIUDADANO", "MC").replace("ENCUENTRO SOCIAL", "PES"), None)) for o in OPTS[:21]] + [who[x] for x in ci[:2]]):
        byc[name] = byc.get(name, 0.0) + float(allv[c].sum())
    facts["sums_by_candidate_via_candidaturas_file_all_rows"] = {k: int(v) for k, v in byc.items()}
    facts["sum_CNR_unregistered"] = float(allv["CNR"].sum()); facts["sum_VN_null"] = float(allv["VN"].sum())
    k = t[~drop].reset_index(drop=True)
    V = np.column_stack([_num(k[c]).values for c in OPTS]).astype(float)
    facts["valid_votes_options_kept_polls"] = float(np.nansum(V)); facts["polls"] = len(k)
    facts["type_counts"] = k["TIPO_CASILLA"].value_counts().to_dict()
    return {"name": arg, "tested_on": "Mexico, presidential election 1 July 2018, INE computos distritales, by casilla (acta)",
            "kind": "lists", "ids": k["CLAVE_CASILLA"].tolist(), "muni": (k["ID_ESTADO"] + "-" + k["SECCION"]).tolist(),
            "grp": k["TIPO_CASILLA"].astype(str).tolist(), "style": ["all"] * len(k),
            "turnout": {"registered": _num(k["LISTA_NOMINAL_CASILLA"]).to_numpy(float), "voters": _num(k["TOTAL_VOTOS_CALCULADOS"]).to_numpy(float)},
            "contests": {"lists": {"opts": list(OPTS), "V": V, "ref": None}}, "facts": facts}
