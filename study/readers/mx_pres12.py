"""Mexico, IFE "Computos Distritales 2012" database, presidential election of 1 July 2012, one row per acta (casilla).
arg: the vote's folder name, "mx-nat-2012-07-01" (default). Reads, in memory, datos_computos_2012_09072012_2015.zip ->
datos_computos_casillas_presidente.txt ("|" separated, ISO-8859-1, one header line; no totals line in it). The zip is the IFE's cut of
9 July 2012 20:15 (file names carry 09072012_2015); the same zip holds Deputies and Senate casilla files, not read here.
Poll = one row = one acta, key ID_ESTADO|D_DISTRITO|SECCION|ID_CASILLA|TIPO_CASILLA|EXT_CONTIGUA|TIPO_CANDIDATURA (unique, 143,437 rows).
TIPO_CANDIDATURA 6 (305 rows, TIPO_CASILLA M, SECCION 0) are the counts of Mexicans abroad, filed under a state and district; polls with their own type.
ESTATUS_ACTA (the zip's datos_computos_c_estatus_acta.txt): 1 casilla acta, 2 council acta, 3 casilla not installed, 4 package not delivered,
5 recount group, 6 reserved for the council, 7 candidate for recount, 8 other.
Dropped (rule 1): the rows the publisher marks status 3 (2 rows) and 4 (15 rows): not held / package not delivered; their vote cells are 0.
Kept: every other status, including 6 (9,051 rows with the acta's votes), 7 (4 rows, two with all-zero votes) and the one status 8 row (all zero).
Options = the 12 party and coalition columns as the file gives them, in the file's order: PAN, PRI, PRD, PVEM, PT, MC, PANAL, PRI_PVEM, PRD_PT_MC,
PRD_PT, PRD_MC, PT_MC. Coalition columns stay separate options (each a distinct mark). NUM_VOTOS_NULOS and NUM_VOTOS_CAN_NREG (unregistered candidates)
are not options (rule 2). In the file NUMERO_VOTOS_VALIDOS = options + unregistered, and TOTAL_VOTOS = valid + null (checked row by row in facts).
Municipality: "<ID_ESTADO>-<ID_MUNICIPIO>" (the file has ID_MUNICIPIO); where it is blank (abroad rows) "<ID_ESTADO>-none".
Ballot style: "all" (one national ballot). Type of poll: TIPO_CASILLA as published (B, C, E, S, M); the runner pools a type under 150 polls.
Kind: lists. ref: None.
Totals (rule 8): the same zip's datos_computos_res_presidente_total_actas.txt (INE/IFE's district totals: nulls, unregistered, valid, total and each party column
for 298 districts). facts compare our sums over ALL rows of each of those districts, to the unit, and list the districts that the totals file does not hold."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "PRI", "PRD", "PVEM", "PT", "MC", "PANAL", "PRI_PVEM", "PRD_PT_MC", "PRD_PT", "PRD_MC", "PT_MC"]
ZIP = "datos_computos_2012_09072012_2015.zip"
KEY = ["ID_ESTADO", "D_DISTRITO", "SECCION", "ID_CASILLA", "TIPO_CASILLA", "EXT_CONTIGUA", "TIPO_CANDIDATURA"]


def _n(s):
    return pd.to_numeric(s, errors="coerce")


def read(root, arg=None):
    arg = arg or "mx-nat-2012-07-01"
    with zipfile.ZipFile(Path(root) / arg / ZIP) as z:
        t = pd.read_csv(io.BytesIO(z.read("datos_computos_casillas_presidente.txt")), sep="|", dtype=str, keep_default_na=False, encoding="latin-1")
        a = pd.read_csv(io.BytesIO(z.read("datos_computos_res_presidente_total_actas.txt")), sep="|", dtype=str, encoding="latin-1")
    assert not t.duplicated(KEY).any()
    drop = t.ESTATUS_ACTA.isin(["3", "4"])
    O = pd.DataFrame({c: _n(t[c]) for c in OPTS})
    nul, cnr, val, tot = _n(t.NUM_VOTOS_NULOS), _n(t.NUM_VOTOS_CAN_NREG), _n(t.NUMERO_VOTOS_VALIDOS), _n(t.TOTAL_VOTOS)
    facts = {"rows_in_file": int(len(t)), "rows_dropped_status_3_or_4": int(drop.sum()), "dropped_by_status": t.ESTATUS_ACTA[drop].value_counts().to_dict(),
             "dropped_rows_with_votes": int((O[drop].sum(axis=1) > 0).sum()), "status_counts": t.ESTATUS_ACTA.value_counts().to_dict(),
             "blank_cells_in_option_columns": int(O.isna().sum().sum()),
             "rows_where_valid_differs_from_options+unregistered(valid not blank)": int(((val != O.sum(axis=1) + cnr) & val.notna()).sum()),
             "rows_where_valid_blank": int(val.isna().sum()), "rows_where_valid_blank_status": t.ESTATUS_ACTA[val.isna()].value_counts().to_dict(),
             "rows_where_total_differs_from_options+unregistered+null": int(((tot != O.sum(axis=1) + cnr + nul) & tot.notna()).sum()),
             "sums_all_rows": {c: int(O[c].sum()) for c in OPTS}, "sum_null_all_rows": int(nul.sum()), "sum_unregistered_all_rows": int(cnr.sum()),
             "sum_total_votos_all_rows": int(tot.sum())}
    # district totals file
    cols = ["NUMERO_VOTOS_NULOS", "NUM_VOTOS_CAN_NREG", "NUMERO_VOTOS_VALIDOS", "TOTAL_VOTOS"] + OPTS
    a2 = a.copy(); a2["k"] = list(zip(a2.ID_ESTADO, a2.ID_DISTRITO))
    for c in cols:
        a2[c] = _n(a2[c])
    mine = pd.DataFrame({"k": list(zip(t.ID_ESTADO, t.D_DISTRITO)), "NUMERO_VOTOS_NULOS": nul, "NUM_VOTOS_CAN_NREG": cnr, "NUMERO_VOTOS_VALIDOS": val, "TOTAL_VOTOS": tot, **{c: O[c] for c in OPTS}}).groupby("k").sum(min_count=1)
    both = a2.set_index("k")[cols].join(mine, rsuffix="_ours", how="left")
    diffs = {c: int((both[c] - both[c + "_ours"]).abs().sum()) for c in cols}
    facts["district_totals_file_rows"] = int(len(a2)); facts["our_districts"] = int(len(mine))
    facts["districts_in_our_rows_not_in_totals_file"] = [list(k) for k in mine.index if k not in set(a2.k)]
    facts["districts_in_totals_file_not_in_our_rows"] = [list(k) for k in a2.k if k not in set(mine.index)]
    facts["sum_of_abs_differences_per_column_over_the_298_districts"] = diffs
    facts["district_totals_file_grand_totals"] = {c: int(a2[c].sum()) for c in cols}
    keep = t[~drop].reset_index(drop=True)
    V = O[~drop].reset_index(drop=True).values.astype(float)
    grp = keep.TIPO_CASILLA.astype(str)
    mun = np.where(keep.ID_MUNICIPIO.astype(str).str.strip() == "", keep.ID_ESTADO + "-none", keep.ID_ESTADO + "-" + keep.ID_MUNICIPIO)
    ids = ["|".join(r) for r in keep[KEY].values.tolist()]
    facts["polls"] = len(keep); facts["valid_votes_options_kept_polls"] = float(np.nansum(V)); facts["type_counts"] = grp.value_counts().to_dict()
    return {"name": arg, "tested_on": "Mexico, presidential election 1 July 2012, IFE computos distritales (cut of 9 July 2012 20:15), by casilla (acta)",
            "kind": "lists", "ids": ids, "muni": list(mun), "grp": grp.tolist(), "style": ["all"] * len(keep),
            "turnout": {"registered": _n(keep["LISTA_NOMINAL_CASILLA"]).to_numpy(float), "voters": tot[~drop].to_numpy(float)},
            "contests": {"lists": {"opts": list(OPTS), "V": V, "ref": None}}, "facts": facts}
