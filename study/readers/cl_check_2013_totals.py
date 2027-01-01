"""Check, not a reader: the Servel national totals workbook resultados_elecciones_presidenciales_ce_1989_2017_Chile.xlsx (folder
cl-nat-totals-1989-2017) against the held 2013 mesa files read by cl_pres13.py (folders cl-nat-2013-11-17 and cl-nat-2013-12-15).
The workbook has one row per comuna x electoral circuit x sex-of-mesa x candidate-or-category (VOTOS NULOS, VOTOS EN BLANCO) x round, "Votos Totales".
Compares (a) round 1, every candidate, null and blank, nationally and by comuna; (b) round 2, same, with the comunas of region 08 left out of
the workbook's side (the held round-2 files have none: see cl_pres13.py) and the region-08 round-2 votes listed as what the held table lacks.
  python -I cl_check_2013_totals.py <data root>     prints the comparison; changes nothing."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TOT = "cl-nat-totals-1989-2017/resultados_elecciones_presidenciales_ce_1989_2017_Chile.xlsx"


def _reader(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _totals(root):
    import openpyxl
    wb = openpyxl.load_workbook(Path(root) / TOT, read_only=True, data_only=True)
    rows = wb.worksheets[0].iter_rows(values_only=True)
    h = next(rows)
    d = pd.DataFrame(list(rows), columns=h); wb.close()
    d = d[d["Año de Elección"] == 2013]
    d["cand"] = d["Candidato (a)"].astype(str).str.strip()
    return d


def _bymuni(t, contest):
    c = t["contests"][contest]
    df = pd.DataFrame(np.nan_to_num(c["V"]), columns=c["opts"]); df["muni"] = list(t["muni"])
    return df.groupby("muni").sum()


def main(root):
    d = _totals(root)
    m = _reader("cl_pres13")
    out = {}
    t1 = m.read(root, "cl-nat-2013-11-17")
    t2 = m.read(root, "cl-nat-2013-12-15")
    # round 1
    w1 = d[d["Votación Presidencial"] == "PRIMERA VOTACIÓN"]
    pub = w1.groupby("cand")["Votos Totales"].sum()
    ours = {o: int(t1["contests"]["lists"]["V"][:, i].sum()) for i, o in enumerate(t1["contests"]["lists"]["opts"])}
    ours["VOTOS NULOS"] = int(t1["facts"]["round1_sum_null"]); ours["VOTOS EN BLANCO"] = int(t1["facts"]["round1_sum_blank"])
    r1 = {k: (ours.get(k), int(v), None if ours.get(k) is None else ours[k] - int(v)) for k, v in pub.items()}
    print("round 1, national: name: (held reader, workbook, difference)")
    for k, v in r1.items(): print("  ", k, v)
    pm = w1[~w1.cand.str.startswith("VOTOS")].pivot_table(index="Comuna", columns="cand", values="Votos Totales", aggfunc="sum").fillna(0)
    om = _bymuni(t1, "lists")
    common = pm.index.intersection(om.index)
    diff = (pm.loc[common] - om.loc[common].reindex(columns=pm.columns).fillna(0)).abs().sum(axis=1)
    print("round 1, by comuna: comunas in workbook", len(pm), "in held table", len(om), "in both", len(common),
          "| comunas whose candidate counts differ:", int((diff > 0).sum()), "| comunas only in workbook:", sorted(set(pm.index) - set(om.index))[:10],
          "| only in held:", sorted(set(om.index) - set(pm.index))[:10])
    # round 2 (held table = the 14 regions that have a round-2 file)
    w2 = d[d["Votación Presidencial"] == "SEGUNDA VOTACIÓN"]
    r8 = w2[w2["Id Región"] == 8]
    rest = w2[w2["Id Región"] != 8]
    pub2 = rest.groupby("cand")["Votos Totales"].sum()
    # the reader's facts hold the sums over every round-2 row in the 14 files (the table itself keeps only mesas also in round 1)
    ours2 = {k: int(v) for k, v in t2["facts"]["round2_sums_options"].items()}
    ours2["VOTOS NULOS"] = int(t2["facts"]["round2_sum_null"]); ours2["VOTOS EN BLANCO"] = int(t2["facts"]["round2_sum_blank"])
    print("round 2, held regions (workbook without region 08): name: (held table, workbook, difference)")
    for k, v in pub2.items(): print("  ", k, (ours2.get(k), int(v), None if ours2.get(k) is None else ours2[k] - int(v)))
    print("round 2 region 08 in the workbook (not in the held table):", {k: int(v) for k, v in r8.groupby("cand")["Votos Totales"].sum().items()})
    print("round 2 whole country in the workbook:", {k: int(v) for k, v in w2.groupby("cand")["Votos Totales"].sum().items()})
    print("held facts, round 2 sums:", {k: v for k, v in t2["facts"].items() if k.startswith("round2_sum")})


if __name__ == "__main__":
    main(sys.argv[1])
