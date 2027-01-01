"""Mexico, INE "Computos Distritales 2024" database, presidential election of 2 June 2024, one row per acta (casilla).
arg: the vote's folder name, "mx-nat-2024-06-02" (default). Reads, in memory, 20240608_2030_COMPUTOS.zip ->
20240608_2030_COMPUTOS_PRES.zip -> PRES_2024.csv (ISO-8859-1, "|" separated; 6 header lines, the 7th is the column row).
The first lines carry INE's own totals (ACTAS_ESPERADAS|ACTAS_COMPUTADAS|...|TOTAL_VOTOS); `facts` compares with them.

Poll = one row = one casilla (CLAVE_CASILLA, unique; 170,766 rows). The file mixes in the special polling stations that are
casillas too (special S) and the mesas de computo of absentee voting (A anticipado, M postal abroad, P prision preventiva,
V internet abroad); they are polls with their own type (README rule 1).
Dropped (rule 1): casillas not installed or whose package was not delivered. INE marks them in OBSERVACIONES
("Casilla no instalada", "Paquete no recibido", with or without "(Para recuento-...)"); in the file every vote column is "-"
for them (145 rows, same 145 either way). Counted in facts. "Paquete sin boletas" rows (6) are numeric zero rows: kept.
Options = the 15 party and coalition-combination columns exactly as the file gives them, in the file's order
(PAN, PRI, PRD, PVEM, PT, MC, MORENA, PAN_PRI_PRD, PAN_PRI, PAN_PRD, PRI_PRD, PVEM_PT_MORENA, PVEM_PT, PVEM_MORENA, PT_MORENA).
The combination columns are kept as the file's own separate options (not split among the parties, not merged): each is a
distinct ballot box mark. CANDIDATO/A NO REGISTRADO/A (unregistered candidates) and VOTOS NULOS are not options (rule 2).
Municipality: the PRES file has no municipality column. The smallest area above the casilla that it gives is the SECCION
(electoral section), so muni = "<ID_ENTIDAD>-<SECCION>" (section numbers repeat across states). The INE casilla catalogue
(20240602_CATALOGO_CASILLAS_PEF24.zip, same folder) would give ID_MUNICIPIO through CLAVE_CASILLA; it is not used here.
Ballot style: "all" (one national ballot). Type of poll: TIPO_CASILLA as coded (B basica, C contigua, E extraordinaria,
S especial, A anticipado, M postal abroad, P prision preventiva, V internet abroad); a type with under 150 polls is
"other types" (rule 5): M (87) and V (64) become that.
Kind: lists (one national round, party columns). ref: None. ids = CLAVE_CASILLA."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MC", "MORENA", "PAN_PRI_PRD", "PAN_PRI", "PAN_PRD", "PRI_PRD",
        "PVEM_PT_MORENA", "PVEM_PT", "PVEM_MORENA", "PT_MORENA"]


def _num(s):
    return pd.to_numeric(s.str.replace(",", ""), errors="coerce")


def read(root, arg=None):
    arg = arg or "mx-nat-2024-06-02"
    base = Path(root) / arg
    with zipfile.ZipFile(base / "20240608_2030_COMPUTOS.zip") as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read("20240608_2030_COMPUTOS_PRES.zip")))
    raw = inner.read("PRES_2024.csv").decode("latin-1").splitlines()
    i = next(k for k, l in enumerate(raw) if l.startswith("ACTAS_ESPERADAS"))
    pub = dict(zip(raw[i].split("|"), [float(x.replace(",", "")) for x in raw[i + 1].split("|")]))
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA|"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), sep="|", dtype=str, keep_default_na=False)
    for c in ("ID_ENTIDAD", "SECCION"):
        t[c] = t[c].str.replace('="', "", regex=False).str.replace('"', "", regex=False)
    t["CLAVE_CASILLA"] = t["CLAVE_CASILLA"].str.strip("'")
    n_file = len(t)
    obs = t["OBSERVACIONES"]
    not_held = obs.str.contains("Casilla no instalada|Paquete no recibido", regex=True)
    dash = (t[OPTS] == "-").all(axis=1)
    drop = not_held | dash
    facts = {"rows_in_file": n_file, "rows_dropped_not_installed_or_package_not_delivered": int(drop.sum()),
             "dropped_by_observaciones": int(not_held.sum()), "dropped_by_all_dashes": int(dash.sum()),
             "dropped_sets_equal": bool((not_held == dash).all()),
             "dropped_by_reason": obs[drop].value_counts().to_dict(),
             "kept_paquete_sin_boletas": int((obs == "Recuento (Paquete sin boletas)").sum())}
    # sums over ALL rows (dashes count as nothing) against INE's header
    allv = pd.DataFrame({c: _num(t[c]) for c in OPTS + ["CANDIDATO/A NO REGISTRADO/A", "VOTOS NULOS", "TOTAL_VOTOS_CALCULADOS"]}).fillna(0)
    facts["INE_header"] = pub
    facts["sum_TOTAL_VOTOS_CALCULADOS_all_rows"] = float(allv["TOTAL_VOTOS_CALCULADOS"].sum())
    facts["header_TOTAL_VOTOS"] = pub.get("TOTAL_VOTOS")
    facts["sum_options+unregistered+null_all_rows"] = float(allv[OPTS + ["CANDIDATO/A NO REGISTRADO/A", "VOTOS NULOS"]].sum().sum())
    facts["rows_where_components_differ_from_TOTAL_VOTOS_CALCULADOS"] = int((allv[OPTS + ["CANDIDATO/A NO REGISTRADO/A", "VOTOS NULOS"]].sum(axis=1) != allv["TOTAL_VOTOS_CALCULADOS"]).sum())
    facts["sum_LISTA_NOMINAL_all_rows"] = float(_num(t["LISTA_NOMINAL"]).sum())
    facts["header_LISTA_NOMINAL_ACTAS_COMPUTADAS"] = pub.get("LISTA_NOMINAL_ACTAS_COMPUTADAS")
    facts["rows_with_votes_recorded"] = int((~drop).sum())
    facts["header_ACTAS_COMPUTADAS"] = pub.get("ACTAS_COMPUTADAS")
    k = t[~drop].reset_index(drop=True)
    V = np.column_stack([_num(k[c]).values for c in OPTS]).astype(float)
    grp = k["TIPO_CASILLA"].astype(str)
    cnt = grp.map(grp.value_counts())
    grp = grp.where(cnt >= 150, "other types")
    facts["valid_votes_options_kept_polls"] = float(np.nansum(V))
    facts["polls"] = len(k)
    return {"name": arg, "tested_on": "Mexico, presidential election 2 June 2024, INE computos distritales, by casilla (acta)",
            "kind": "lists", "ids": k["CLAVE_CASILLA"].tolist(), "muni": (k["ID_ENTIDAD"] + "-" + k["SECCION"]).tolist(),
            "grp": grp.tolist(), "style": ["all"] * len(k),
            "turnout": {"registered": _num(k["LISTA_NOMINAL"]).to_numpy(float), "voters": _num(k["TOTAL_VOTOS_CALCULADOS"]).to_numpy(float)},
            "contests": {"lists": {"opts": list(OPTS), "V": V, "ref": None}}, "facts": facts}
