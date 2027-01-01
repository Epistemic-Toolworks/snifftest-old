"""Chile 2013 presidential election, first round (17 Nov 2013) and second round (15 Dec 2013), by mesa. arg: the data folder's name.
  cl-nat-2013-11-17  kind lists:  the first round, nine candidates
  cl-nat-2013-12-15  kind rounds: round1 (17 Nov) and round2 (15 Dec, the two finalists); reads both folders
Source: Servel xlsx files from the page "Presidenciales, parlamentarias y consejeros regionales 2013" (biblioteca de documentos), the
"Votos TRICEL" column (the counts as qualified by the Tribunal Calificador de Elecciones). The publisher splits the country into one
file per region: NN_Resultados_Mesa_Presidente_Tricel.xlsx (round 1, regions 01-15, all fifteen) and
NN_Resultados_Mesa_Presidente_2v_Tricel.xlsx (round 2). The page lists NO round-2 file for region 08 (Biobio): the folder has 14
round-2 files, so the run-off table lacks every mesa of region 08 (counted in facts as round-1 mesas not matched).
Layout: one sheet per file, one row per mesa x candidate-or-category: Provincia, Circ. Senatorial, Distrito, Comuna, Circ. Electoral,
Nro. Mesa, Tipo Mesa, Nro. En Voto, Partido, Candidato, Votos TRICEL. Each file ends with one total row (Candidato "TOTALES", no Nro. Mesa):
dropped by the Nro. Mesa test (rule 1) and counted in facts as "<round>_total_rows_dropped". No total sheet, no mesa abroad (the files are by region).
A poll is one mesa: Provincia|Comuna|Circ. Electoral|Nro. Mesa|Tipo Mesa, an empty Tipo Mesa kept as "(blank)" in the key (Nro. Mesa repeats between circuits, communes and types; facts check that no key repeats).
Options: rows whose Nro. En Voto is below 900 (nine candidates in round 1, in the file's order, two finalists in round 2, named as in
round 1). VOTOS NULOS (900) and VOTOS EN BLANCO (901) are not options. Rows dropped (rule 1): a mesa whose every cell is empty or zero
(not constituted / not counted); counted in facts. A cell with no number is read as 0 for a mesa that has other numbers (counted in
facts). Mesas in only one round are dropped (counted in facts).
Municipality: Comuna. Ballot style: "all" (one national ballot). Type of poll: the file's "Tipo Mesa" (M, V, or empty = "(blank)", about 5,100 mesas; the file does not say
what they mean). Kind: lists / rounds. ref: round2 -> round1, round1 -> None.
facts: sums of the options, null and blank per round, and the publisher's own national totals: Servel's workbook
resultados_elecciones_presidenciales_ce_1989_2017_Chile.xlsx (folder cl-nat-totals-1989-2017, listed on the same page), read when that
folder is present: "<round>_vs_publisher" gives, per candidate, null and blank, the file sum, the workbook sum over the regions that have a
file, and the difference. The sums equal the workbook's to the unit in round 1 (all 15 regions) and in round 2 (14 regions; the workbook's
region 08 round-2 votes are what the held run-off files lack)."""
from pathlib import Path

import numpy as np
import pandas as pd

R1, R2 = "cl-nat-2013-11-17", "cl-nat-2013-12-15"
COLS = ["Provincia", "Circ. Senatorial", "Distrito", "Comuna", "Circ. Electoral", "Nro. Mesa", "Tipo Mesa", "Nro. En Voto", "Partido", "Candidato", "Votos TRICEL"]


def _load(root, folder, tag):
    import openpyxl
    parts = []
    files = sorted(p for p in (Path(root) / folder).glob(f"[0-9][0-9]_Resultados_Mesa_Presidente{tag}_Tricel*.xlsx"))
    for f in files:
        wb = openpyxl.load_workbook(f, read_only=True)
        ws = wb.worksheets[0]
        rows = ws.iter_rows(values_only=True)
        h = [str(c) for c in next(rows)]
        assert h == COLS, (f.name, h)
        d = pd.DataFrame(list(rows), columns=COLS)
        wb.close()
        d["file"] = f.name[:2]
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    ntot = int((d["Candidato"].astype(str).str.strip().eq("TOTALES") & d["Nro. Mesa"].isna()).sum())   # one total row per file
    d = d[d["Candidato"].notna() & d["Nro. Mesa"].notna()]
    d["Tipo Mesa"] = d["Tipo Mesa"].fillna("(blank)").astype(str)   # blank type in ~5,100 mesas (file does not say why)
    d["key"] = (d["Provincia"].astype(str) + "|" + d["Comuna"].astype(str) + "|" + d["Circ. Electoral"].astype(str) + "|"
                + d["Nro. Mesa"].astype(float).astype(int).astype(str) + "|" + d["Tipo Mesa"])
    return d, [f.name for f in files], ntot


def _round(root, folder, tag, label):
    d, files, ntot = _load(root, folder, tag)
    facts = {f"{label}_files": files, f"{label}_rows": int(len(d)), f"{label}_total_rows_dropped": ntot}
    num = pd.to_numeric(d["Votos TRICEL"], errors="coerce")
    facts[f"{label}_blank_cells"] = int(num.isna().sum())
    d["v"] = num
    d["code"] = d["Nro. En Voto"].astype(float)
    g = d.groupby("key").v
    allempty = set(g.apply(lambda s: s.isna().all()).pipe(lambda x: x.index[x]))
    allzero = set(g.sum().pipe(lambda s: s.index[s == 0])) | allempty
    facts[f"{label}_mesas_in_files"] = int(d.key.nunique()); facts[f"{label}_all_zero_or_empty_mesas_dropped"] = len(allzero)
    d = d[~d.key.isin(allzero)]
    d["v"] = d.v.fillna(0)
    opt = d[d.code < 900]
    order = list(pd.unique(opt.sort_values("code", kind="stable").Candidato))
    W = opt.pivot_table(index="key", columns="Candidato", values="v", aggfunc="sum", sort=False)[order]
    facts[f"{label}_sums_options"] = {c: int(W[c].sum()) for c in order}
    facts[f"{label}_sum_null"] = int(d[d.code == 900].v.sum()); facts[f"{label}_sum_blank"] = int(d[d.code == 901].v.sum())
    facts[f"{label}_duplicate_mesa_candidate_rows"] = int(opt.duplicated(["key", "Candidato"]).sum())
    meta = d.drop_duplicates("key").set_index("key")
    facts[f"{label}_vs_publisher"] = _publisher(root, label, sorted({f[:2] for f in files}), facts[f"{label}_sums_options"],
                                                facts[f"{label}_sum_null"], facts[f"{label}_sum_blank"])
    return W, order, meta, facts


def _publisher(root, label, regions, sums, nul, blank):
    """the file sums against Servel's totals workbook (all 2013 rows of that round, regions that have a file), or a note if absent."""
    f = Path(root) / "cl-nat-totals-1989-2017" / "resultados_elecciones_presidenciales_ce_1989_2017_Chile.xlsx"
    if not f.exists():
        return "publisher workbook not in the data folder"
    import openpyxl
    wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
    rows = wb.worksheets[0].iter_rows(values_only=True)
    h = list(next(rows)); i = {c: h.index(c) for c in ("Año de Elección", "Votación Presidencial", "Id Región", "Candidato (a)", "Votos Totales")}
    want = "PRIMERA VOTACIÓN" if label == "round1" else "SEGUNDA VOTACIÓN"
    pub = {}
    for r in rows:
        if r[i["Año de Elección"]] == 2013 and r[i["Votación Presidencial"]] == want and f"{int(r[i['Id Región']]):02d}" in regions:
            k = str(r[i["Candidato (a)"]]).strip(); pub[k] = pub.get(k, 0) + int(r[i["Votos Totales"]])
    wb.close()
    ours = {**sums, "VOTOS NULOS": nul, "VOTOS EN BLANCO": blank}
    return {k: {"file": ours.get(k), "publisher": v, "file_minus_publisher": None if ours.get(k) is None else ours[k] - v} for k, v in pub.items()}


def read(root, arg=None):
    arg = arg or R1
    W1, o1, m1, f1 = _round(root, R1, "", "round1")
    if arg == R1:
        keys = list(W1.index); info = m1.loc[keys]
        return {"name": arg, "tested_on": "Chile president 2013, first round (17 Nov), mesa; Tricel count", "kind": "lists", "ids": keys,
                "muni": info.Comuna.astype(str).tolist(), "grp": info["Tipo Mesa"].astype(str).tolist(), "style": ["all"] * len(keys),
                "contests": {"lists": {"opts": o1, "V": W1.values.astype(float), "ref": None}}, "facts": f1}
    W2, o2, m2, f2 = _round(root, R2, "_2v", "round2")
    assert all(c in W1.columns for c in o2)
    facts = {**f1, **f2}
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids)); facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    facts["polls_kept"] = len(ids)
    W1 = W1.loc[ids]; W2 = W2.loc[ids]; info = m1.loc[ids]
    return {"name": arg, "tested_on": "Chile president 2013, first round (17 Nov) and second round (15 Dec), mesa; Tricel count (region 08 missing in round 2)",
            "kind": "rounds", "ids": ids, "muni": info.Comuna.astype(str).tolist(), "grp": info["Tipo Mesa"].astype(str).tolist(),
            "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": o1, "V": W1[o1].values.astype(float), "ref": None},
                         "round2": {"opts": o2, "V": W2[o2].values.astype(float), "ref": "round1"}}, "facts": facts}
