"""Mexico, INE "Computos Distritales" 2025, the judicial election of 1 June 2025, one row per acta (casilla seccional), six contests:
  arg                          zip inside 20250609_2050_COMPUTOS.zip     csv                 ballot style
  mx-nat-2025-06-01-scjn       20250609_2050_SCJN.zip                    MIN_2025.csv        "all" (one national ballot, 64 candidates)
  mx-nat-2025-06-01-tdj        20250609_2050_TDJ.zip                     MAG_TDJ_2025.csv    "all" (38)
  mx-nat-2025-06-01-sala-sup   20250609_2050_TEPJF_SS.zip                MAG_SS_2025.csv     "all" (15)
  mx-nat-2025-06-01-sala-reg   20250609_2050_TEPJF_SR.zip                MAG_SR_2025.csv     circunscripcion (column CIRCUNSCRIPCION; 20 columns)
  mx-nat-2025-06-01-tcca       20250609_2050_TCCA.zip                    MAG_TC_2025.csv     "<circuito>-<judicial district>" (50 columns)
  mx-nat-2025-06-01-juzgados   20250609_2050_JD.zip                      JUZ_2025.csv        "<circuito>-<judicial district>" (50 columns)
The outer zip (folder mx-nat-2025-06-01, 20250609_2050_COMPUTOS.zip, INE site cut of 9 June 2025 20:50) is read in memory, never extracted in the data folder.
Comma separated, UTF-8 with BOM; lines: title, date, blank, INE's totals line header, the totals line, blank, then the column row (starts "CLAVE_CASILLA,").
Poll = one row = one acta of a casilla seccional. CLAVE_CASILLA repeats in the three national-ballot files (type A advance-vote rows "A1"... repeat per
state), so the id is CLAVE_CASILLA|ID_ENTIDAD|CIRCUITO_JUDICIAL|DISTRITO_JUDICIAL_ELECTORAL|ID_DISTRITO_FEDERAL|SECCION|ID_CASILLA (checked unique).
Dropped (rule 1): rows whose ESTATUS_CASILLA is "Casilla no instalada", "Paquete no recibido" (not held / not delivered) or "Paquete sin boletas"
(package with no ballots, so nothing to count); in every file all their vote cells are "-". Counted in facts, with the check.
Options = the candidate columns CAND01, CAND02, ... as the file gives them, in order. A voter marks up to a fixed number of candidates (not one):
the sums are marks on candidates, not ballots. Null votes (VOTOS_NULOS) and unused boxes (RECUADROS_NO_UTILIZADOS) are not options (rule 2).
In the files with a ballot style, column CANDnn is a different person in each style (the candidaturas file lists them per style); in the national files
CANDnn is one person (names in facts). "-" in a candidate column of a kept row = the style has fewer candidates than that column: NaN (not on the ballot);
facts check that every kept row of a style has the same pattern of "-".
Municipality: "<ID_ENTIDAD>-<SECCION>". Type of poll: TIPO_CASILLA_SECCIONAL as published (B, C, S, A advance vote) in the three national files (the runner pools a type
under 150 polls); in the three files with several styles a type must lie inside one style (README rule 5), so there the type is the style (label unpooled: pooling
small styles into "other types" would make one type span styles). The published B/C/S column stays in facts["type_counts"].
Kind: lists. ref: None.
Totals (rule 8): INE's totals line (ACTAS_COMPUTADAS, LISTA_NOMINAL_ACTAS_COMPUTADAS, TOTAL_PERSONAS_VOTARON, TOTAL_VOTOS); facts compare our sums over all rows."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OUTER = "20250609_2050_COMPUTOS.zip"
FOLDER = "mx-nat-2025-06-01"
CFG = {"mx-nat-2025-06-01-scjn": ("20250609_2050_SCJN.zip", "MIN_2025.csv", "MIN_CANDIDATURAS_2025.csv", "all", "Supreme Court ministers"),
       "mx-nat-2025-06-01-tdj": ("20250609_2050_TDJ.zip", "MAG_TDJ_2025.csv", "MAG_TDJ_CANDIDATURAS_2025.csv", "all", "Judicial Discipline Tribunal"),
       "mx-nat-2025-06-01-sala-sup": ("20250609_2050_TEPJF_SS.zip", "MAG_SS_2025.csv", "MAG_SS_CANDIDATURAS_2025.csv", "all", "Electoral Tribunal, Superior Chamber"),
       "mx-nat-2025-06-01-sala-reg": ("20250609_2050_TEPJF_SR.zip", "MAG_SR_2025.csv", "MAG_SR_CANDIDATURAS_2025.csv", "CIRCUNSCRIPCION", "Electoral Tribunal, Regional Chambers"),
       "mx-nat-2025-06-01-tcca": ("20250609_2050_TCCA.zip", "MAG_TC_2025.csv", "MAG_TC_CANDIDATURAS_2025.csv", "circuit", "Collegiate and Appeals Tribunals"),
       "mx-nat-2025-06-01-juzgados": ("20250609_2050_JD.zip", "JUZ_2025.csv", "JUZ_CANDIDATURAS_2025.csv", "circuit", "District Court judges")}
NOT_COUNTED = ["Casilla no instalada", "Paquete no recibido", "Paquete sin boletas"]


def _n(s):
    return pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")


def read(root, arg=None):
    arg = arg or "mx-nat-2025-06-01-scjn"
    inner_name, csv, cand, sty, label = CFG[arg]
    with zipfile.ZipFile(Path(root) / FOLDER / OUTER) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(inner_name)))
    raw = inner.read(csv).decode("utf-8-sig").splitlines()
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    pub = dict(zip(raw[i].split(","), [float(x) for x in raw[i + 1].split(",")]))
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA,"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), dtype=str, keep_default_na=False)
    cd = pd.read_csv(io.StringIO(inner.read(cand).decode("utf-8-sig")), dtype=str)
    C = [c for c in t.columns if c.startswith("CAND")]
    t["id"] = (t.CLAVE_CASILLA + "|" + t.ID_ENTIDAD + "|" + t.CIRCUITO_JUDICIAL + "|" + t.DISTRITO_JUDICIAL_ELECTORAL + "|" + t.ID_DISTRITO_FEDERAL + "|"
               + t.SECCION + "|" + t.ID_CASILLA)
    assert t.id.is_unique, "ids repeat"
    drop = t.ESTATUS_CASILLA.isin(NOT_COUNTED)
    allv = pd.DataFrame({c: _n(t[c]) for c in C + ["VOTOS_NULOS", "RECUADROS_NO_UTILIZADOS", "TOTAL_VOTOS_CASILLA", "NUMERO_PERSONAS_VOTARON", "LISTA_NOMINAL_CASILLA"]})
    facts = {"rows_in_file": int(len(t)), "rows_dropped": int(drop.sum()), "dropped_by_status": t.ESTATUS_CASILLA[drop].value_counts().to_dict(),
             "dropped_rows_with_all_candidate_cells_dash": int((t.loc[drop, C] == "-").all(axis=1).sum()),
             "dropped_rows_with_any_number_in_candidate_cells": int(allv.loc[drop, C].notna().any(axis=1).sum()),
             "INE_totals_line": pub, "candidate_columns": len(C)}
    ok = ~drop
    facts["sum_options_kept_rows"] = float(allv.loc[ok, C].sum().sum()); facts["sum_null_votes"] = float(allv.VOTOS_NULOS.sum())
    facts["sum_unused_boxes"] = float(allv.RECUADROS_NO_UTILIZADOS.sum())
    facts["sum_TOTAL_VOTOS_CASILLA_all_rows"] = float(allv.TOTAL_VOTOS_CASILLA.sum()); facts["header_TOTAL_VOTOS"] = pub.get("TOTAL_VOTOS")
    facts["sum_options+null"] = facts["sum_options_kept_rows"] + facts["sum_null_votes"]
    facts["sum_options+null+unused_boxes"] = facts["sum_options+null"] + facts["sum_unused_boxes"]
    facts["rows_where_options+null_differ_from_TOTAL_VOTOS_CASILLA"] = int(((allv.loc[ok, C].sum(axis=1) + allv.loc[ok, "VOTOS_NULOS"]) != allv.loc[ok, "TOTAL_VOTOS_CASILLA"]).sum())
    facts["rows_where_options+null+unused_differ_from_TOTAL_VOTOS_CASILLA"] = int(((allv.loc[ok, C].sum(axis=1) + allv.loc[ok, "VOTOS_NULOS"] + allv.loc[ok, "RECUADROS_NO_UTILIZADOS"]) != allv.loc[ok, "TOTAL_VOTOS_CASILLA"]).sum())
    facts["sum_NUMERO_PERSONAS_VOTARON"] = float(_n(t.NUMERO_PERSONAS_VOTARON).sum()); facts["header_TOTAL_PERSONAS_VOTARON"] = pub.get("TOTAL_PERSONAS_VOTARON")
    facts["sum_LISTA_NOMINAL_CASILLA"] = float(allv.LISTA_NOMINAL_CASILLA.sum()); facts["header_LISTA_NOMINAL"] = pub.get("LISTA_NOMINAL_ACTAS_COMPUTADAS")
    facts["rows_kept"] = int(ok.sum()); facts["header_ACTAS_COMPUTADAS"] = pub.get("ACTAS_COMPUTADAS")
    k = t[ok].reset_index(drop=True)
    V = allv.loc[ok, C].reset_index(drop=True).values.astype(float)
    if sty == "all":
        style = pd.Series(["all"] * len(k))
        facts["candidate_names"] = dict(zip(cd.NO_CANDIDATO, cd.NOMBRE_CANDIDATO))
        assert (V[:, :len(cd)] >= 0).all()
    elif sty == "CIRCUNSCRIPCION":
        style = k["CIRCUNSCRIPCION"].astype(str)
    else:
        style = k["CIRCUITO_JUDICIAL"] + "-" + k["DISTRITO_JUDICIAL_ELECTORAL"]
    patt = pd.Series(["".join("1" if np.isnan(x) else "0" for x in r) for r in V]).groupby(style.values).nunique()
    facts["styles"] = int(style.nunique()); facts["styles_with_more_than_one_dash_pattern"] = int((patt > 1).sum())
    if sty != "all":
        key = ["CIRCUNSCRIPCION"] if sty == "CIRCUNSCRIPCION" else ["CIRCUITO_JUDICIAL", "DISTRITO_JUDICIAL_ELECTORAL"]
        cnt = cd.groupby(key).size()
        ours = pd.Series([int((~np.isnan(r)).sum()) for r in V]).groupby(style.values).max()
        want = cnt.copy(); want.index = ["-".join(x) if isinstance(x, tuple) else x for x in want.index]
        facts["styles_where_columns_on_ballot_differ_from_candidaturas_file_count"] = int((ours != want.reindex(ours.index)).sum())
    facts["polls"] = len(k); facts["cells_not_on_ballot_NaN"] = int(np.isnan(V).sum()); facts["type_counts"] = k.TIPO_CASILLA_SECCIONAL.value_counts().to_dict()
    return {"name": arg, "tested_on": f"Mexico judicial election 1 June 2025, {label}, INE computos distritales, by casilla (acta)",
            "kind": "lists", "ids": k["id"].tolist(), "muni": (k["ID_ENTIDAD"] + "-" + k["SECCION"]).tolist(),
            "grp": (k["TIPO_CASILLA_SECCIONAL"].astype(str) if sty == "all" else style).tolist(), "style": style.tolist(),
            "contests": {"lists": {"opts": list(C), "V": V, "ref": None}}, "facts": facts}
