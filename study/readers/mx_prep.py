"""Mexico, INE PREP 2024 (Programa de Resultados Electorales Preliminares: the quick count made from the tally sheets typed in
on election night), presidential election of 2 June 2024, one row per acta (casilla). The FIRST count; the official count is
mx_pres.py (Computos Distritales). The two tables use the same ids, municipality and options, so they join on id.
arg: the vote's folder name, "mx-nat-2024-06-02-prep" (default). Reads, in memory, 20240603_2005_PREP.zip ->
20240603_2005_PREP_PRES.zip -> PRES_2024.csv (UTF-8 with BOM, "," separated, CR-only line ends, quoted cells where they hold
commas). Layout: line 1 "PRESIDENCIA DE LA REPUBLICA", line 2 date/time of the cut ("03/06/2024 20:05 (UTC-6)"), a blank,
INE's summary header line and values line (13 fields, see FORMAT.txt), a blank, the column row, then the actas.
The summary values (ACTAS_ESPERADAS, ACTAS_CONTABILIZADAS, TOTAL_VOTOS_C_CS, ...) are compared in `facts`.

Poll = one row with a CLAVE_CASILLA (11 characters, quotes stripped; the same key as in mx_pres.py). 170,648 rows = INE's
ACTAS_ESPERADAS. Every one of them is kept, whatever its status: the PREP row of a casilla with no acta, an illegible or an empty
acta is kept with NaN (not 0) in every option cell that carries no number ("-", "Sin dato", "Sin acta", "Ilegible"); each
non-numeric cell is NaN on its own, so a row can be partly NaN. Counted in facts (rows with no figure at all, rows partly NaN, and by
status). Dropped (rule 1): the 762 rows INE calls "Fuera de Catalogo" (CONTABILIZADA = 2, UBICACION_CASILLA 3, CLAVE_CASILLA "-"):
actas whose identification does not match an approved casilla; they have no key to join on and carry "-" in every vote column.
Counted in facts. Row order: the file's.
Options = the 15 party and coalition-combination columns, named and ordered exactly as mx_pres.py:
PAN, PRI, PRD, PVEM, PT, MC, MORENA, PAN_PRI_PRD, PAN_PRI, PAN_PRD, PRI_PRD, PVEM_PT_MORENA, PVEM_PT, PVEM_MORENA, PT_MORENA
(the PREP file writes the first four combinations with hyphens, PAN-PRI-PRD; renamed with underscores). NO_REGISTRADAS and NULOS
are not options (rule 2). The PREP file has no CI_01/CI_02 columns in this vote.
Municipality: as mx_pres.py, "<ID_ENTIDAD two digits>-<SECCION four digits>", taken from characters 1-2 and 3-6 of the key
(the PREP's own ID_ENTIDAD and SECCION columns are not zero-padded and say N/A on the abroad rows). Ballot style: "all".
Type of poll: TIPO_CASILLA as published (B, C, E, S, A, P, M); NOT pooled here (the runner pools types under 150 polls).
The PREP has M (abroad) as 32 rows, one per state (key like 010000M0100); the official count has M 87 and V 64 rows with other
keys, so those do not join.
Kind: lists. ref: None. ids = CLAVE_CASILLA.
Extra keys (not in the README table): "flags" = the OBSERVACIONES text per poll exactly as published (a list of strings, one per poll,
same order as ids; a blank cell is " " or ""), "status" = CONTABILIZADA per poll as published ("1" counted, "0" not counted,
"-" no acta row, i.e. no figures; "2" would be out of catalogue and is dropped). Also in the table, per poll, "origin"
(ORIGEN), "digitization" (DIGITALIZACION), "document" (TIPO_DOCUMENTO), "cotejada" (COTEJADA), "capture_time"
(FECHA_HORA_CAPTURA) as published, for later use.
`facts` also carries the table's overlap with the official-count table (read from mx_pres.py in this same folder tree): casillas
in both, in one only, identical candidate figures, differing; counts only.
"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MC", "MORENA", "PAN_PRI_PRD", "PAN_PRI", "PAN_PRD", "PRI_PRD",
        "PVEM_PT_MORENA", "PVEM_PT", "PVEM_MORENA", "PT_MORENA"]
FILE_COLS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MC", "MORENA", "PAN-PRI-PRD", "PAN-PRI", "PAN-PRD", "PRI-PRD",
             "PVEM_PT_MORENA", "PVEM_PT", "PVEM_MORENA", "PT_MORENA"]
OUTER, INNER, CSV = "20240603_2005_PREP.zip", "20240603_2005_PREP_PRES.zip", "PRES_2024.csv"
OFFICIAL_FOLDER = "mx-nat-2024-06-02"


def _num(s):
    return pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce")


def read(root, arg=None, compare=True):
    arg = arg or "mx-nat-2024-06-02-prep"
    base = Path(root) / arg
    with zipfile.ZipFile(base / OUTER) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(INNER)))
    text = inner.read(CSV).decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    raw = text.split("\n")
    del text
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    pub = dict(zip(raw[i].split(","), [float(x) for x in raw[i + 1].split(",")]))
    cut = raw[1].strip()
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA,"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), dtype=str, keep_default_na=False)
    del raw
    t["CLAVE_CASILLA"] = t["CLAVE_CASILLA"].str.strip("'")
    n_file = len(t)
    out_cat = (t["CLAVE_CASILLA"] == "-") | (t["CONTABILIZADA"] == "2")
    facts = {"cut": cut, "rows_in_file": n_file, "rows_dropped_fuera_de_catalogo": int(out_cat.sum()),
             "dropped_fuera_by_key_dash": int((t["CLAVE_CASILLA"] == "-").sum()),
             "dropped_fuera_by_contabilizada_2": int((t["CONTABILIZADA"] == "2").sum()),
             "dropped_sets_equal": bool(((t["CLAVE_CASILLA"] == "-") == (t["CONTABILIZADA"] == "2")).all()),
             "INE_summary": pub}
    k = t[~out_cat].reset_index(drop=True)
    del t
    facts["polls"] = len(k)
    facts["ids_unique"] = bool(k["CLAVE_CASILLA"].is_unique)
    V = np.column_stack([_num(k[c]).values for c in FILE_COLS]).astype(float)
    nonnum = np.isnan(V)
    facts["rows_with_no_figure_in_any_option"] = int(nonnum.all(axis=1).sum())
    facts["rows_with_some_but_not_all_options_NaN"] = int((nonnum.any(axis=1) & ~nonnum.all(axis=1)).sum())
    facts["rows_by_CONTABILIZADA"] = k["CONTABILIZADA"].value_counts().to_dict()
    facts["no_figure_rows_by_CONTABILIZADA"] = k.loc[nonnum.all(axis=1), "CONTABILIZADA"].value_counts().to_dict()
    facts["non_numeric_option_cell_values"] = {c: v for c, v in pd.Series(
        np.concatenate([k[c][nonnum[:, n]].values for n, c in enumerate(FILE_COLS)])).value_counts().items()} if nonnum.any() else {}
    # sums against INE's own summary line
    c1 = (k["CONTABILIZADA"] == "1").values
    tc = _num(k["TOTAL_VOTOS_CALCULADO"]).fillna(0)
    facts["rows_CONTABILIZADA_1"] = int(c1.sum())
    facts["header_ACTAS_CONTABILIZADAS"] = pub.get("ACTAS_CONTABILIZADAS")
    facts["rows_CONTABILIZADA_0"] = int((k["CONTABILIZADA"] == "0").sum())
    facts["header_ACTAS_NO_CONTABILIZADAS"] = pub.get("ACTAS_NO_CONTABILIZADAS")
    facts["sum_TOTAL_VOTOS_CALCULADO_where_CONTABILIZADA_1"] = float(tc[c1].sum())
    facts["header_TOTAL_VOTOS_C_CS"] = pub.get("TOTAL_VOTOS_C_CS")
    nonspecial = c1 & (k["TIPO_CASILLA"] != "S").values
    facts["sum_TOTAL_VOTOS_CALCULADO_where_CONTABILIZADA_1_not_type_S"] = float(tc[nonspecial].sum())
    facts["header_TOTAL_VOTOS_S_CS"] = pub.get("TOTAL_VOTOS_S_CS")
    facts["sum_LISTA_NOMINAL_where_CONTABILIZADA_1"] = float(_num(k["LISTA_NOMINAL"]).fillna(0)[c1].sum())
    facts["header_LISTA_NOMINAL_ACTAS_CONTABILIZADAS"] = pub.get("LISTA_NOMINAL_ACTAS_CONTABILIZADAS")
    facts["rows_in_catalogue"] = len(k)
    facts["header_ACTAS_ESPERADAS"] = pub.get("ACTAS_ESPERADAS")
    facts["header_ACTAS_FUERA_CATALOGO"] = pub.get("ACTAS_FUERA_CATALOGO")
    facts["valid_votes_options_kept_polls"] = float(np.nansum(V))
    key = k["CLAVE_CASILLA"]
    muni = (key.str[0:2] + "-" + key.str[2:6]).tolist()
    res = {"name": arg, "tested_on": "Mexico, presidential election 2 June 2024, INE PREP (quick count), by casilla (acta)",
           "kind": "lists", "ids": key.tolist(), "muni": muni,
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
    """Counts only: how many casillas are in both the PREP table and the official-count table (mx_pres.py), in one only,
    identical in all 15 options, and differing. Nothing about which ones or by how much."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mx_pres
    o = mx_pres.read(root, OFFICIAL_FOLDER)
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
    differ_numeric = ~has_nan & ~same
    muni_p = np.array(res["muni"])[pi]
    muni_o = np.array(o["muni"])[oi]
    f = {"overlap_with_official_table": o["name"],
         "overlap_PREP_table_rows": len(pid), "overlap_official_table_rows": len(oid),
         "overlap_in_both": int(len(both)),
         "overlap_in_PREP_only": int(len(pid) - len(both)),
         "overlap_in_official_only": int(len(oid) - len(both)),
         "overlap_identical_all_15_options": int(same.sum()),
         "overlap_differ_total": int((~same).sum()),
         "overlap_differ_both_fully_numeric": int(differ_numeric.sum()),
         "overlap_differ_because_NaN_in_some_option_either_table": int(has_nan.sum()),
         "overlap_municipality_labels_differ_on_joined_ids": int((muni_p != muni_o).sum())}
    return f
