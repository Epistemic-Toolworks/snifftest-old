"""Mexico, IFE "Computos Distritales 2006" database, presidential election of 2 July 2006, one row per acta (casilla).
arg: the vote's folder name, "mx-nat-2006-07-02" (default). Reads, in memory, Computos2006-Presidente.zip -> Computos2006-Presidente.txt
("|" separated, one header line, no totals line; 130,788 rows). Same family as mx_pres12.py (2012) but the 2006 file has its own columns.
Poll = one row = one acta, key ID_ESTADO|DISTRITO|SECCION|ID_CASILLA|TIPO_CASILLA|EXT_CONTIGUA|TIPO_CANDIDATURA (unique; facts say so).
TIPO_CANDIDATURA 6 (300 rows, one per district, SECCION 0) are the counts of Mexicans abroad, filed under a state and district; polls with their
own type "abroad". TIPO_CANDIDATURA 1 (130,488 rows) are the casillas.
Dropped (rule 1): the 11 rows with CASILLA_INSTALADA 0 and PAQUETE_ENTREGADO 0 (casilla not installed / package not delivered; every vote cell is
blank in the file, only TOTAL_VOTOS = 0 is filled). They are not polls; facts count them. Blank cells: only in those 11 rows (a blank cell where a count
belongs: the rows are dropped for being not held, not read as 0). Every other row stays, including all those whose TIPO_ACTA is 2 or 3.
Options = the five candidacy columns as the file gives them, in the file's order: PAN (Calderon), APM (Alianza por Mexico), PBT (Por el Bien de Todos),
NA (Nueva Alianza), ASDC (Alternativa Socialdemocrata y Campesina); the names of the candidates are the reader's knowledge, not in the file.
NO_VOTOS_NULOS and NO_VOTOS_CAN_NREG (unregistered candidates) are not options (rule 2). In the file NO_VOTOS_VALIDOS = options + unregistered and
TOTAL_VOTOS = valid + null; facts count the rows where this fails.
Municipality: the file has MUNICIPIO for casillas (blank for abroad rows): "<ID_ESTADO>-<MUNICIPIO>", abroad "<ID_ESTADO>-none".
Ballot style "all" (one national ballot). Type of poll: TIPO_CASILLA as published (B, C, E, S) and "abroad" for TIPO_CANDIDATURA 6; the runner pools a
type under 150 polls. Kind: lists. ref: None.
Totals (rule 8): the IFE's own result pages, saved in the folder (ReportePresidenteEUM.html by state, ReportePresidenteEUM_Ext.html for the votes abroad,
both linked from the page bd_computos06.htm's neighbour index of "Reportes de Computos Distritales"). facts compare our sums over ALL rows (kept and
dropped), national and by state, with those pages, and the abroad rows with the Ext page. The zip also holds Computos2006-Presidente.md5 (md5 of the txt);
facts report whether it matches the txt as stored."""
import hashlib
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OPTS = ["PAN", "APM", "PBT", "NA", "ASDC"]
KEY = ["ID_ESTADO", "DISTRITO", "SECCION", "ID_CASILLA", "TIPO_CASILLA", "EXT_CONTIGUA", "TIPO_CANDIDATURA"]
NUMC = OPTS + ["NO_VOTOS_NULOS", "NO_VOTOS_CAN_NREG", "NO_VOTOS_VALIDOS", "TOTAL_VOTOS"]


def _tokens(path):
    s = Path(path).read_bytes().decode("latin-1")
    s = re.sub(r"<[^>]*>", "\n", s)
    return [t.strip().replace("\xa0", " ") for t in s.split("\n") if t.strip()]


def _num(t):
    return re.fullmatch(r"\d+", t) is not None


def _page_rows(path, n):
    """rows of the page's table: a label token followed by n integer tokens (percent tokens are skipped by the integer test)"""
    tk = _tokens(path)
    rows = []
    for i, t in enumerate(tk):
        if _num(t) or t.endswith("%") or not re.search(r"[A-Za-z]", t):
            continue
        nums = []
        for u in tk[i + 1:i + 1 + n]:
            if not _num(u):
                break
            nums.append(int(u))
        if len(nums) == n:
            rows.append((t, nums))
    return rows


def read(root, arg=None):
    arg = arg or "mx-nat-2006-07-02"
    base = Path(root) / arg
    with zipfile.ZipFile(base / "Computos2006-Presidente.zip") as z:
        raw = z.read("Computos2006-Presidente.txt")
        md5_in_zip = z.read("Computos2006-Presidente.md5").decode("latin-1").split()[0]
    t = pd.read_csv(io.BytesIO(raw), sep="|", dtype=str, keep_default_na=False, encoding="latin-1")
    assert not t.duplicated(KEY).any()
    facts = {"rows_in_file": int(len(t)), "key_repeats": 0, "md5_of_txt_as_stored": hashlib.md5(raw).hexdigest(), "md5_in_zip": md5_in_zip,
             "md5_matches": hashlib.md5(raw).hexdigest() == md5_in_zip}
    n = t[NUMC].apply(pd.to_numeric, errors="coerce")
    blank = n[NUMC[:-1]].isna().any(axis=1).to_numpy()
    facts["rows_with_blank_vote_cells"] = int(blank.sum())
    inst = t.CASILLA_INSTALADA.to_numpy()
    facts["rows_not_installed_CASILLA_INSTALADA_0"] = int((inst == "0").sum())
    facts["rows_blank_cells_that_are_not_CASILLA_INSTALADA_0"] = int((blank & (inst != "0")).sum())
    facts["rows_abroad_TIPO_CANDIDATURA_6"] = int((t.TIPO_CANDIDATURA == "6").sum())
    ok = ~blank
    facts["rows_where_options_plus_unregistered_not_valid"] = int(((n[OPTS].sum(axis=1) + n.NO_VOTOS_CAN_NREG) != n.NO_VOTOS_VALIDOS)[ok].sum())
    facts["rows_where_valid_plus_null_not_total"] = int(((n.NO_VOTOS_VALIDOS + n.NO_VOTOS_NULOS) != n.TOTAL_VOTOS)[ok].sum())
    # publisher's pages
    allsum = {c: int(n[c].sum()) for c in NUMC}
    rows = _page_rows(base / "ReportePresidenteEUM.html", 14)
    tot = [r for r in rows if r[0] == "TOTALES"][0][1]
    names = ["casillas_aprobadas", "instaladas", "paquetes", "computadas"] + OPTS + ["CNR", "valid", "nulos", "total", "lista_nominal"]
    pt = dict(zip(names, tot))
    facts["national_ours_vs_IFE_page"] = {c: (allsum[c], pt[k], allsum[c] - pt[k]) for c, k in
                                         [(o, o) for o in OPTS] + [("NO_VOTOS_CAN_NREG", "CNR"), ("NO_VOTOS_VALIDOS", "valid"),
                                                                    ("NO_VOTOS_NULOS", "nulos"), ("TOTAL_VOTOS", "total")]}
    facts["casillas_rows_type1_vs_page_aprobadas"] = (int((t.TIPO_CANDIDATURA == "1").sum()), pt["casillas_aprobadas"])
    facts["rows_installed_vs_page_instaladas"] = (int((inst == "1").sum()), pt["instaladas"])
    st = [r for r in rows if r[0] != "TOTALES"]
    ids = sorted(t.ID_ESTADO.astype(int).unique())
    if len(st) == len(ids):
        diff = {}
        for sid, (nm, v) in zip(ids, st):
            sub = n[(t.ID_ESTADO.astype(int) == sid).to_numpy()]
            ours = [int(sub[o].sum()) for o in OPTS] + [int(sub.NO_VOTOS_CAN_NREG.sum()), int(sub.NO_VOTOS_VALIDOS.sum()), int(sub.NO_VOTOS_NULOS.sum()), int(sub.TOTAL_VOTOS.sum())]
            if ours != v[4:13]:
                diff[sid] = (nm, ours, v[4:13])
        facts["states_compared_with_page"] = len(st)
        facts["states_whose_sums_differ_from_page"] = diff
    else:
        facts["states_compared_with_page"] = f"not done: page has {len(st)} state rows, file {len(ids)} states"
    ab = n[(t.TIPO_CANDIDATURA == "6").to_numpy()]
    er = _page_rows(base / "ReportePresidenteEUM_Ext.html", 11)
    et = [r for r in er if r[0] == "TOTALES"][0][1]
    ours = [int(ab[o].sum()) for o in OPTS] + [int(ab.NO_VOTOS_CAN_NREG.sum()), int(ab.NO_VOTOS_VALIDOS.sum()), int(ab.NO_VOTOS_NULOS.sum()), int(ab.TOTAL_VOTOS.sum())]
    facts["abroad_ours_vs_Ext_page"] = {"casillas_rows": (facts["rows_abroad_TIPO_CANDIDATURA_6"], et[0]), "ours": ours, "page": et[1:10], "differences": [a - b for a, b in zip(ours, et[1:10])]}
    # polls
    keep = ok
    facts["rows_dropped_not_held"] = int((~keep).sum())
    t2, n2 = t[keep].reset_index(drop=True), n[keep].reset_index(drop=True)
    facts["polls_kept"] = int(len(t2))
    facts["sums_kept_polls"] = {c: int(n2[c].sum()) for c in OPTS}
    ids_ = (t2[KEY].astype(str).agg("|".join, axis=1)).to_numpy(object)
    mun = np.where(t2.MUNICIPIO.str.strip() == "", t2.ID_ESTADO + "-none", t2.ID_ESTADO + "-" + t2.MUNICIPIO).astype(object)
    grp = np.where(t2.TIPO_CANDIDATURA == "6", "abroad", t2.TIPO_CASILLA).astype(object)
    return {"name": arg, "tested_on": "Mexico, president 2 Jul 2006, IFE district counts (Computos Distritales), one row per acta",
            "kind": "lists", "ids": ids_, "muni": mun, "grp": grp, "style": np.array(["all"] * len(t2), dtype=object),
            "turnout": {"registered": pd.to_numeric(t2["LISTA_NOMINAL"], errors="coerce").to_numpy(float), "voters": n2["TOTAL_VOTOS"].to_numpy(float)},
            "contests": {"lists": {"opts": OPTS, "V": n2[OPTS].values.astype(float), "ref": None}}, "facts": facts}
