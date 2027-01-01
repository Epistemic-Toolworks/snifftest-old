"""Mexico, INE PREP 2018 (Programa de Resultados Electorales Preliminares: the quick count made from the tally sheets typed in
on election night), presidential election of 1 July 2018, one row per acta (casilla). The FIRST count; the official count is
mx_pres18.py (Computos Distritales). The two tables use the same ids, municipality and options (same names, same order), so
they join on id.
arg: the vote's folder name, "mx-nat-2018-07-01-prep" (default). Reads, in memory, 20180702_2100_PREP.zip ->
20180702_2100_PREP_presidencia.zip -> 20180702_2100_PREP_presidencia/presidencia.csv (ISO-8859-1, "|" separated). Lines: "sep=|",
"Presidencia de la Republica", the cut ("02/07/2018 21:00 (UTC-5)"), INE's summary header line and values line (13 fields), a blank,
the column row, then the actas. NOTE: this is the one cut of the PREP that INE's site offers for download, the 2 July 2018 21:00 cut,
with 80.29% of actas counted (not the last cut of the night). The summary values are compared in `facts`.

Poll = one row with UBICACION_CASILLA other than 0 (156,840 rows = INE's ACTAS_ESPERADAS), CLAVE_CASILLA unique among them (quotes
stripped; same key as mx_pres18.py). Every one is kept whatever its status: a casilla with no acta, an illegible or an empty acta keeps
its row with NaN (not 0) in every option cell that carries no number ("-", "Sin dato", "Ilegible"); each such cell is NaN on its own,
so a row can be partly NaN. Counted in facts. A cell holding a negative number (one casilla, 220597C0100, has -4 in all 23 option cells; a count cannot be negative, README needs whole numbers of zero or more) is set to NaN and counted/named in facts.
Dropped (rule 1): the 2,006 rows INE calls "Fuera de catalogo" (UBICACION_CASILLA 0, TIPO_ACTA 00, OBSERVACIONES containing
"Fuera del catalogo"; the three sets are identical): actas whose identification does not match an approved casilla. Their keys are
not reliable (471 of them equal the key of a real casilla) and they carry "-" in every vote column. Counted in facts.
Options = the 23 party, coalition-combination and independent-candidate columns, named and ordered exactly as mx_pres18.py:
PAN PRI PRD PVEM PT "MOVIMIENTO CIUDADANO" "NUEVA ALIANZA" MORENA "ENCUENTRO SOCIAL" PAN_PRD_MC PAN_PRD PAN_MC PRD_MC PRI_PVEM_NA
PRI_PVEM PRI_NA PVEM_NA PT_MORENA_PES PT_MORENA PT_PES MORENA_PES CAND_IND_01 CAND_IND_02. The PREP file's own names are PAN PRI
PRD PVEM PT MC PANAL MORENA PES C_PAN_PRD_MC ... C_MORENA_PES CAND_IND_01 CAND_IND_02 (same order); only the names are changed.
NO_REGISTRADOS and NULOS are not options (rule 2).
Municipality: as mx_pres18.py, "<ID_ESTADO>-<SECCION>" with the state number NOT zero-padded ("1-0338"; the official 2018 file
writes it that way, the PREP 2018 file pads it), from characters 1-2 (as an integer) and 3-6 of the key. Ballot style: "all".
Type of poll: TIPO_CASILLA as published (B, C, E, S, M), not pooled here. The PREP has 32 M rows, as the official file.
Kind: lists. ref: None. ids = CLAVE_CASILLA.
Extra keys: "flags" = OBSERVACIONES per poll exactly as published (list of strings, one per poll, same order as ids); "status" =
CONTABILIZADA per poll as published ("1" counted, "0" not counted, "-" no figures yet); also origin, digitization, document, cotejada,
capture_time (ORIGEN, DIGITALIZACION, TIPO_DOCUMENTO, COTEJADA, FECHA_HORA_CAPTURA).
`facts` also carries the table's overlap with the official-count table (mx_pres18.py): casillas in both, in one only, identical in
all 23 options, differing; counts only.
"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MOVIMIENTO CIUDADANO", "NUEVA ALIANZA", "MORENA", "ENCUENTRO SOCIAL",
        "PAN_PRD_MC", "PAN_PRD", "PAN_MC", "PRD_MC", "PRI_PVEM_NA", "PRI_PVEM", "PRI_NA", "PVEM_NA", "PT_MORENA_PES",
        "PT_MORENA", "PT_PES", "MORENA_PES", "CAND_IND_01", "CAND_IND_02"]
FILE_COLS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MC", "PANAL", "MORENA", "PES", "C_PAN_PRD_MC", "C_PAN_PRD", "C_PAN_MC",
             "C_PRD_MC", "C_PRI_PVEM_PANAL", "C_PRI_PVEM", "C_PRI_PANAL", "C_PVEM_PANAL", "C_PT_MORENA_PES", "C_PT_MORENA",
             "C_PT_PES", "C_MORENA_PES", "CAND_IND_01", "CAND_IND_02"]
OUTER, INNER = "20180702_2100_PREP.zip", "20180702_2100_PREP_presidencia.zip"
CSV = "20180702_2100_PREP_presidencia/presidencia.csv"
OFFICIAL_FOLDER = "mx-nat-2018-07-01"


def _num(s):
    return pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce")


def read(root, arg=None, compare=True):
    arg = arg or "mx-nat-2018-07-01-prep"
    with zipfile.ZipFile(Path(root) / arg / OUTER) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(INNER)))
    raw = inner.read(CSV).decode("latin-1").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    pub = dict(zip(raw[i].split("|"), [float(x.replace(",", "")) for x in raw[i + 1].split("|")]))
    cut = raw[2].strip()
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA|"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), sep="|", dtype=str, keep_default_na=False)
    del raw
    t["CLAVE_CASILLA"] = t["CLAVE_CASILLA"].str.strip("'")
    out_cat = t["UBICACION_CASILLA"] == "0"
    facts = {"cut": cut, "rows_in_file": len(t), "rows_dropped_fuera_de_catalogo": int(out_cat.sum()),
             "dropped_by_UBICACION_0": int(out_cat.sum()),
             "dropped_by_TIPO_ACTA_00": int((t["TIPO_ACTA"] == "00").sum()),
             "dropped_by_OBSERVACIONES_fuera_del_catalogo": int(t["OBSERVACIONES"].str.contains("Fuera del cat").sum()),
             "dropped_sets_equal": bool(((t["TIPO_ACTA"] == "00") == out_cat).all() and (t["OBSERVACIONES"].str.contains("Fuera del cat") == out_cat).all()),
             "INE_summary": pub}
    k = t[~out_cat].reset_index(drop=True)
    facts["dropped_keys_equal_to_a_kept_key"] = int(t.loc[out_cat, "CLAVE_CASILLA"].isin(k["CLAVE_CASILLA"]).sum())
    del t
    facts["polls"] = len(k)
    facts["ids_unique"] = bool(k["CLAVE_CASILLA"].is_unique)
    V = np.column_stack([_num(k[c]).values for c in FILE_COLS]).astype(float)
    neg = V < 0
    facts["negative_option_cells_set_to_NaN"] = int(neg.sum())
    facts["negative_option_cells_rows"] = {i: int(n) for i, n in zip(np.array(k["CLAVE_CASILLA"])[neg.any(axis=1)], neg[neg.any(axis=1)].sum(axis=1))}
    V[neg] = np.nan
    nonnum = np.isnan(V)
    facts["rows_with_no_figure_in_any_option"] = int(nonnum.all(axis=1).sum())
    facts["rows_with_some_but_not_all_options_NaN"] = int((nonnum.any(axis=1) & ~nonnum.all(axis=1)).sum())
    facts["rows_by_CONTABILIZADA"] = k["CONTABILIZADA"].value_counts().to_dict()
    facts["no_figure_rows_by_CONTABILIZADA"] = k.loc[nonnum.all(axis=1), "CONTABILIZADA"].value_counts().to_dict()
    cells = np.concatenate([k[c][nonnum[:, n]].values for n, c in enumerate(FILE_COLS)])
    facts["non_numeric_option_cell_values"] = pd.Series(cells).value_counts().to_dict()
    c1 = (k["CONTABILIZADA"] == "1").values
    tc = _num(k["TOTAL_VOTOS_CALCULADO"]).fillna(0)
    facts["rows_CONTABILIZADA_1"] = int(c1.sum())
    facts["header_ACTAS_CONTABILIZADAS"] = pub.get("ACTAS_CONTABILIZADAS")
    facts["rows_CONTABILIZADA_0"] = int((k["CONTABILIZADA"] == "0").sum())
    facts["header_ACTAS_NO_CONTABILIZADAS"] = pub.get("ACTAS_NO_CONTABILIZADAS")
    facts["rows_CONTABILIZADA_0_plus_1"] = int(c1.sum() + (k["CONTABILIZADA"] == "0").sum())
    facts["header_ACTAS_CAPTURADAS"] = pub.get("ACTAS_CAPTURADAS")
    facts["sum_TOTAL_VOTOS_CALCULADO_where_CONTABILIZADA_1"] = float(tc[c1].sum())
    facts["header_TOTAL_VOTOS_C_CS"] = pub.get("TOTAL_VOTOS_C_CS")
    ns = c1 & (k["TIPO_CASILLA"] != "S").values
    facts["sum_TOTAL_VOTOS_CALCULADO_where_CONTABILIZADA_1_not_type_S"] = float(tc[ns].sum())
    facts["header_TOTAL_S_CS"] = pub.get("TOTAL_S_CS")
    facts["sum_LISTA_NOMINAL_where_CONTABILIZADA_1"] = float(_num(k["LISTA_NOMINAL"]).fillna(0)[c1].sum())
    facts["header_LISTA_NOMINAL_ACTAS_CONTABILIZADAS"] = pub.get("LISTA_NOMINAL_ACTAS_CONTABILIZADAS")
    facts["header_ACTAS_ESPERADAS"] = pub.get("ACTAS_ESPERADAS")
    facts["header_ACTAS_FUERA_DE_CATALOGO"] = pub.get("ACTAS_FUERA_DE_CATALOGO")
    facts["valid_votes_options_kept_polls"] = float(np.nansum(V))
    key = k["CLAVE_CASILLA"]
    res = {"name": arg, "tested_on": "Mexico, presidential election 1 July 2018, INE PREP (quick count), by casilla (acta)",
           "kind": "lists", "ids": key.tolist(), "muni": (key.str[0:2].astype(int).astype(str) + "-" + key.str[2:6]).tolist(),
           "grp": k["TIPO_CASILLA"].astype(str).tolist(), "style": ["all"] * len(k),
           "contests": {"lists": {"opts": list(OPTS), "V": V, "ref": None}},
           "flags": k["OBSERVACIONES"].tolist(), "status": k["CONTABILIZADA"].tolist(),
           "origin": k["ORIGEN"].tolist(), "digitization": k["DIGITALIZACION"].tolist(),
           "document": k["TIPO_DOCUMENTO"].tolist(), "cotejada": k["COTEJADA"].tolist(),
           "capture_time": k["FECHA_HORA_CAPTURA"].tolist(), "facts": facts}
    if compare:
        facts.update(_overlap(res, root))
    return res


def _overlap(res, root):
    """Counts only (nothing about which casillas differ or by how much)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mx_pres18
    o = mx_pres18.read(root, OFFICIAL_FOLDER)
    oid, ov = o["ids"], o["contests"]["lists"]["V"]
    assert o["contests"]["lists"]["opts"] == res["contests"]["lists"]["opts"]
    pid, pv = res["ids"], res["contests"]["lists"]["V"]
    po = pd.Series(np.arange(len(oid)), index=oid)
    pp = pd.Series(np.arange(len(pid)), index=pid)
    both = pp.index.intersection(po.index)
    pi, oi = pp[both].values, po[both].values
    A, B = pv[pi], ov[oi]
    has_nan = np.isnan(A).any(axis=1) | np.isnan(B).any(axis=1)
    same = ~has_nan & (A == B).all(axis=1)
    return {"overlap_with_official_table": o["name"], "overlap_PREP_table_rows": len(pid), "overlap_official_table_rows": len(oid),
            "overlap_in_both": int(len(both)), "overlap_in_PREP_only": int(len(pid) - len(both)),
            "overlap_in_official_only": int(len(oid) - len(both)),
            "overlap_identical_all_23_options": int(same.sum()), "overlap_differ_total": int((~same).sum()),
            "overlap_differ_both_fully_numeric": int((~has_nan & ~same).sum()),
            "overlap_differ_because_NaN_in_some_option_either_table": int(has_nan.sum()),
            "overlap_municipality_labels_differ_on_joined_ids": int((np.array(res["muni"])[pi] != np.array(o["muni"])[oi]).sum())}
