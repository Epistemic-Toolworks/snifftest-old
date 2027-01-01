"""Mexico, INE "Computos Distritales" databases, federal Deputies and Senate, one row per acta (casilla), five contests:
  arg                      folder (data)           file read (zipped inside the outer zip, never extracted in the data folder)
  mx-nat-2021-06-06        mx-nat-2021-06-06       20210611_1000_CW.zip -> 20210611_1000_CW_diputaciones.zip -> diputaciones.csv, diputaciones_candidaturas_2021.csv
  mx-nat-2018-07-01-dip    mx-nat-2018-07-01       20180708_2130_CW.zip -> ..._diputaciones.zip -> diputaciones.csv  (held folder, president read by mx_pres18.py)
  mx-nat-2018-07-01-sen    mx-nat-2018-07-01       ... -> ..._senadurias.zip -> senadurias.csv
  mx-nat-2024-06-02-dip    mx-nat-2024-06-02       20240608_2030_COMPUTOS.zip -> ..._DIP_FED.zip -> DIP_FED_2024.csv (held folder, president read by mx_pres.py)
  mx-nat-2024-06-02-sen    mx-nat-2024-06-02       ... -> ..._SEN.zip -> SEN_2024.csv
All are "|" separated, ISO-8859-1, with a few header lines: the column row starts "CLAVE_CASILLA|"; INE's own totals line
(ACTAS_ESPERADAS|ACTAS_COMPUTADAS|...|TOTAL_VOTOS|...) sits above it and is compared in facts.
Poll = one row = one acta (CLAVE_ACTA, unique). CLAVE_CASILLA is NOT unique in the Deputies files (special and prison casillas repeat the same
key in different districts), so the ids are CLAVE_ACTA. The file mixes in special casillas (S), prison (P) and, in 2018/2024, the absentee
and abroad counting sets (A, M, V, ...); they are polls with their own type (rule 1).
Dropped (rule 1): casillas not installed or whose package was not received/delivered, as INE marks them in OBSERVACIONES ("Casilla no
instalada", "Paquete no entregado", "Paquete no recibido ..."); counted in facts with a check of whether their vote cells are empty.
Options = the party and party-combination columns exactly as the file gives them, in the file's order (the columns between the acta
identification and the unregistered-candidates column; the independent-candidate columns included). Combination columns stay separate
options (each is its own mark on the ballot). Unregistered candidates (CNR) and null votes (VN / VOTOS NULOS) are not options (rule 2).
Not on the ballot -> NaN: in 2018 and 2024 the file writes "-" in a column that does not exist for that acta; in 2021 the file writes 0 there,
so the NaN comes from the candidaturas file (a column is on the ballot of a district when the district has a row for that party/combination
or independent candidate there; checked: no votes at all are recorded where there is no candidacy).
Ballot style: Deputies = state + federal district ("<ID_ENTIDAD>-<district>"; one seat per district, candidates differ by district);
Senate = state (one ballot per state, 2 formulas + first minority; candidates differ by state). Kind: races (one contest, candidates differ by
style, one column per party label). ref: None. Municipality: no municipality column; the smallest area above the casilla is the SECCION,
so muni = "<ID_ENTIDAD>-<SECCION>". Type of poll: the style (README rule 5: a type must lie inside one style; the published TIPO_CASILLA counts are in facts["type_counts"]).
Publisher totals: INE's header line (TOTAL_VOTOS = all votes counted incl. unregistered and null; LISTA_NOMINAL_ACTAS_COMPUTADAS; ACTAS_COMPUTADAS),
and for 2021 also the site's own Diputados_MR_NACIONAL.json saved in the folder. facts give our sums against them."""
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "mx-nat-2021-06-06": dict(folder="mx-nat-2021-06-06", outer="20210611_1000_CW.zip", inner="20210611_1000_CW_diputaciones.zip",
                              csv="20210611_1000_CW_diputaciones/diputaciones.csv", cand="20210611_1000_CW_diputaciones/diputaciones_candidaturas_2021.csv",
                              office="dip", nested=False, label="Deputies (mayoria relativa), 6 June 2021"),
    "mx-nat-2018-07-01-dip": dict(folder="mx-nat-2018-07-01", outer="20180708_2130_CW.zip", inner="20180708_2130_CW_diputaciones.zip",
                                  csv="20180708_2130_CW_diputaciones/diputaciones.csv", cand=None, office="dip", label="Deputies, 1 July 2018"),
    "mx-nat-2018-07-01-sen": dict(folder="mx-nat-2018-07-01", outer="20180708_2130_CW.zip", inner="20180708_2130_CW_senadurias.zip",
                                  csv="20180708_2130_CW_senadurias/senadurias.csv", cand=None, office="sen", label="Senate, 1 July 2018"),
    "mx-nat-2024-06-02-dip": dict(folder="mx-nat-2024-06-02", outer="20240608_2030_COMPUTOS.zip", inner="20240608_2030_COMPUTOS_DIP_FED.zip",
                                  csv="DIP_FED_2024.csv", cand=None, office="dip", label="Deputies, 2 June 2024"),
    "mx-nat-2024-06-02-sen": dict(folder="mx-nat-2024-06-02", outer="20240608_2030_COMPUTOS.zip", inner="20240608_2030_COMPUTOS_SEN.zip",
                                  csv="SEN_2024.csv", cand=None, office="sen", label="Senate, 2 June 2024"),
}
NOT_HELD = "Casilla no instalada|Paquete no entregado|Paquete no recibido"


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")


def _clean(s):
    return s.astype(str).str.replace('="', "", regex=False).str.replace('"', "", regex=False).str.strip("'")


def _members(c, root):
    with zipfile.ZipFile(Path(root) / c["folder"] / c["outer"]) as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read(c["inner"])))
    names = inner.namelist()
    pick = lambda base: next(n for n in names if n.endswith(base.split("/")[-1]))
    return inner, pick(c["csv"]), (pick(c["cand"]) if c["cand"] else None)


def read(root, arg=None):
    arg = arg or "mx-nat-2021-06-06"
    c = CFG[arg]
    inner, csvname, candname = _members(c, root)
    raw = inner.read(csvname).decode("latin-1").splitlines()
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    hdr = raw[i].split("|")
    pub = dict(zip(hdr, [float(x.replace(",", "")) for x in raw[i + 1].split("|")]))
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA|"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), sep="|", dtype=str, keep_default_na=False)
    t = t.loc[:, [x for x in t.columns if x and not x.startswith("Unnamed")]]
    cols = list(t.columns)
    ent = "ID_ENTIDAD" if "ID_ENTIDAD" in cols else "ID_ESTADO"
    dist = "ID_DISTRITO_FEDERAL" if "ID_DISTRITO_FEDERAL" in cols else "ID_DISTRITO"
    first = cols.index("NUM_ACTA_IMPRESO" if "NUM_ACTA_IMPRESO" in cols else "TIPO_ACTA") + 1
    cnr = "CNR" if "CNR" in cols else "CANDIDATO/A NO REGISTRADO/A"
    vn = "VN" if "VN" in cols else "VOTOS NULOS"
    OPTS = cols[first:cols.index(cnr)]
    for k in (ent, dist, "SECCION", "CLAVE_CASILLA"):
        t[k] = _clean(t[k])
    t["CLAVE_ACTA"] = _clean(t["CLAVE_ACTA"])
    assert t["CLAVE_ACTA"].is_unique, "CLAVE_ACTA repeats"
    obs = t["OBSERVACIONES"]
    drop = obs.str.contains(NOT_HELD, regex=True)
    dash = ((t[OPTS] == "-") | (t[OPTS] == "")).all(axis=1)
    allv = pd.DataFrame({k: _num(t[k]) for k in OPTS + [cnr, vn, "TOTAL_VOTOS_CALCULADOS"]}).fillna(0)
    facts = {"rows_in_file": int(len(t)), "rows_dropped_not_installed_or_package_not_received": int(drop.sum()),
             "dropped_by_reason": obs[drop].value_counts().to_dict(),
             "dropped_rows_with_all_option_cells_dash_or_empty": int((drop & dash).sum()),
             "dropped_rows_with_votes_in_cells": int((drop & (allv[OPTS + [cnr, vn]].sum(axis=1) > 0)).sum()),
             "kept_rows_with_all_option_cells_dash_or_empty": int((~drop & dash).sum()),
             "CLAVE_CASILLA_unique": bool(t["CLAVE_CASILLA"].is_unique), "INE_header": pub,
             "sum_TOTAL_VOTOS_CALCULADOS_all_rows": float(allv["TOTAL_VOTOS_CALCULADOS"].sum()),
             "sum_options+cnr+null_all_rows": float(allv[OPTS + [cnr, vn]].sum().sum()),
             "header_TOTAL_VOTOS": pub.get("TOTAL_VOTOS"),
             "rows_where_components_differ_from_TOTAL_VOTOS_CALCULADOS": int((allv[OPTS + [cnr, vn]].sum(axis=1) != allv["TOTAL_VOTOS_CALCULADOS"]).sum()),
             "header_ACTAS_COMPUTADAS": pub.get("ACTAS_COMPUTADAS"), "rows_kept": int((~drop).sum()),
             "sum_LISTA_NOMINAL_all_rows": float(_num(t["LISTA_NOMINAL_CASILLA" if "LISTA_NOMINAL_CASILLA" in cols else "LISTA_NOMINAL"]).sum()),
             "header_LISTA_NOMINAL_ACTAS_COMPUTADAS": pub.get("LISTA_NOMINAL_ACTAS_COMPUTADAS"),
             "sum_CNR": float(allv[cnr].sum()), "sum_null": float(allv[vn].sum()),
             "sums_by_option_all_rows": {o: int(allv[o].sum()) for o in OPTS}}
    if arg == "mx-nat-2021-06-06":
        js = json.loads((Path(root) / c["folder"] / "Diputados_MR_NACIONAL.json").read_text(encoding="utf-8"))
        facts["site_json_totalVotos"] = js["totalVotos"]; facts["site_json_actasCasillaNoInstalada"] = js["actasCasillaNoInstalada"]
        facts["site_json_actasPaqueteNoEntregado"] = js["actasPaqueteNoEntregado"]
        facts["site_json_totalActas"] = js["totalActas"]; facts["site_json_listaNominal"] = js["listaNominal"]
    k = t[~drop].reset_index(drop=True)
    V = np.column_stack([_num(k[o]).values for o in OPTS]).astype(float)
    V[(k[OPTS] == "-").values | (k[OPTS] == "").values] = np.nan
    if candname:  # 2021: zeros are written where there is no candidacy; the candidaturas file says where a column is on the ballot
        cd = pd.read_csv(io.StringIO(inner.read(candname).decode("latin-1").split("\n", 1)[1]), sep="|", dtype=str)
        cd.columns = [x.strip() for x in cd.columns]
        e_c, d_c = ("ESTADO", "DISTRITO")
        have = {}
        for e, d, p in zip(cd[e_c], cd[d_c], cd["PARTIDO_CI"]):
            have.setdefault((e, d), set()).add(p)
        mp = {"MC": "MOVIMIENTO CIUDADANO", "FXM": "FS X MÉXICO"}
        def onb(col, s):
            if col == "CI":
                return any(p.startswith("CI_") for p in s)
            return mp.get(col, col.replace("-", "_")) in s
        M = np.array([[onb(o, have.get((e, d), set())) for o in OPTS] for e, d in zip(k[ent], k[dist])])
        facts["votes_recorded_where_no_candidacy_in_candidaturas_file"] = float(np.nansum(np.where(~M, V, 0)))
        V[~M] = np.nan
    facts["valid_votes_options_kept_polls"] = float(np.nansum(V)); facts["polls"] = len(k)
    facts["cells_not_on_ballot_NaN"] = int(np.isnan(V).sum())
    style = (k[ent] + "-" + k[dist]) if c["office"] == "dip" else k[ent]
    # README rule 5: a type of poll must lie inside one ballot style. TIPO_CASILLA (B, C, E, S, ...) spans every district, so with several styles the type is the style
    # (label unpooled: pooling small styles into "other types" would make one type span styles). The published type stays in facts["type_counts"].
    facts["type_counts"] = k["TIPO_CASILLA"].astype(str).value_counts().to_dict()
    grp = style.astype(str)
    facts["styles"] = int(style.nunique())
    return {"name": arg, "tested_on": f"Mexico federal {c['label']}, INE computos distritales, by casilla (acta)",
            "kind": "races", "ids": k["CLAVE_ACTA"].tolist(), "muni": (k[ent] + "-" + k["SECCION"]).tolist(),
            "grp": grp.tolist(), "style": style.tolist(),
            "turnout": {"registered": _num(k["LISTA_NOMINAL_CASILLA" if "LISTA_NOMINAL_CASILLA" in cols else "LISTA_NOMINAL"]).to_numpy(float),
                        "voters": _num(k["TOTAL_VOTOS_CALCULADOS"]).to_numpy(float)},
            "contests": {"races": {"opts": list(OPTS), "V": V, "ref": None}}, "facts": facts}
