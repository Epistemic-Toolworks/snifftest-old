"""Argentina, national deputies (Diputados Nacionales), general elections of 22 Oct 2017, 14 Nov 2021 and 26 Oct 2025,
provisional count by mesa. arg: the data folder's name (ar-nat-2017-10-22, ar-nat-2021-11-14, ar-nat-2025-10-26).
Source: Direccion Nacional Electoral open data (datos.gob.ar), the provisional scrutiny ("escrutinio provisorio"; it is
NOT the definitive count). Files: 2017-provisorios_generales.zip -> 2017_Generales/ResultadosElectorales.csv,
2021-provisorios_generales.zip -> 2021_Generales/ResultadosElectorales.csv, elecciones_legislativas_2025.zip ->
resultados2025.csv. Each is one long quoted CSV, one row per mesa x office x list x type of vote, read in chunks from the zip.
The file carries every office on the ballot (national deputies, national senators, and in 2017/2021 provincial and municipal
offices); ONLY rows whose cargo_nombre starts with DIPUTADO and contains NACIONAL are taken (the only office held in all 24
districts every time; senators are held in 8 districts only, a different set each time).
A poll is one mesa, keyed distrito_id|seccion_id|circuito_id|mesa_id with the ids stripped of padding (mesa_id alone repeats
between districts and circuits). A mesa appears in 2017 and 2021 once per padron_tipo (NORMAL, COMANDO): the positive and
blank/null/recurred/impugned rows are all on the NORMAL row, the COMANDO row carries only the type of vote COMANDO (not an
option); the key does not include padron_tipo, so each mesa is one poll. No row in any file is a total.
Options: the votos_tipo == POSITIVO rows by agrupacion_nombre (the party or alliance, stripped of padding; the lists are
named by their party/alliance, one per party per district), in the order of first appearance in the file. EN BLANCO / BLANCOS,
NULO / NULOS, IMPUGNADO, RECURRIDO and COMANDO are not options (rule 2). A party with no list in a district has NaN at every
mesa of that district (checked: every mesa carries a row for every list of its district, so no NaN comes from a missing row).
Rows dropped (rule 1): a mesa whose every vote count (positive, blank, null, ...) is zero (listed but not counted yet;
2025: 851 of the 858 are marked estado_final NO ESCRUTADO), counted in facts. Nothing else is dropped.
Municipality: the circuito (the smallest area above the mesa the file gives), keyed distrito|seccion|circuito. Ballot style:
the district (the province, or Ciudad Autonoma de Buenos Aires): the lists differ by district. Type of poll: the mesa_tipo column
(NATIVO(S) or EXTRANJERO(S), the second only in 2017 and 2021, in some districts); because the lists differ by district and
rule 5 requires a type to lie inside one ballot style, the type is the style (the district). The per-type counts are in facts.
Kind: lists. ref: None. No cache is written (the parse takes about 20 s).
facts: sums of the options (each list label over all districts), blank, null, recurred, impugned, the electors of the kept mesas,
and the comparison with the publisher's totals where there are some: 2017 only (generales-2017definitivodndistritodn.zip,
the definitive count by district, saved in the folder). 2021 and 2025: the DINE offers no totals file for the general election
(the 2021 page has only the provisional zips; the 2025 page does not exist), so the sums are not compared with a publisher total."""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {"ar-nat-2017-10-22": ("2017-provisorios_generales.zip", "2017_Generales/ResultadosElectorales.csv", "Argentina national deputies 22 Oct 2017, mesa; provisional count"),
       "ar-nat-2021-11-14": ("2021-provisorios_generales.zip", "2021_Generales/ResultadosElectorales.csv", "Argentina national deputies 14 Nov 2021, mesa; provisional count"),
       "ar-nat-2025-10-26": ("elecciones_legislativas_2025.zip", "resultados2025.csv", "Argentina national deputies 26 Oct 2025, mesa; provisional count")}
COLS = ["distrito_id", "distrito_nombre", "seccion_id", "circuito_id", "mesa_id", "mesa_tipo", "mesa_electores", "cargo_nombre",
        "agrupacion_nombre", "votos_tipo", "votos_cantidad", "estado_final"]
BLANK = {"EN BLANCO", "BLANCOS"}; NULL = {"NULO", "NULOS"}; REC = {"RECURRIDO", "RECURRIDOS"}; IMP = {"IMPUGNADO", "IMPUGNADOS"}


def _load(root, arg):
    z, m, _ = CFG[arg]
    parts = []
    with zipfile.ZipFile(Path(root) / arg / z) as zf, zf.open(m) as f:
        for ch in pd.read_csv(f, chunksize=500_000, dtype=str, usecols=lambda c: c in COLS, keep_default_na=False):
            c = ch.cargo_nombre.str.upper().str.strip()
            parts.append(ch[c.str.startswith("DIPUTADO") & c.str.contains("NACIONAL")])
    p = pd.concat(parts, ignore_index=True)
    for c in ["distrito_id", "seccion_id", "circuito_id", "mesa_id", "agrupacion_nombre", "votos_tipo", "mesa_tipo"]:
        p[c] = p[c].str.strip()
    p["key"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id + "|" + p.mesa_id
    p["muni"] = p.distrito_id + "|" + p.seccion_id + "|" + p.circuito_id
    p["v"] = p.votos_cantidad.astype(int)
    return p


def _publisher_2017(root, arg):
    """definitive count by district: {district name: {label: votes}}, in the file's order (= distrito_id 1..24)."""
    out = {}
    with zipfile.ZipFile(Path(root) / arg / "generales-2017definitivodndistritodn.zip") as zf:
        raw = zf.read(zf.namelist()[0]).decode("latin-1")
    for line in raw.splitlines()[1:]:
        a = line.split(";")
        if len(a) != 3:
            continue
        t = a[2].replace(".", "").strip()
        out.setdefault(a[0].strip(), {})[a[1].strip()] = int(t) if t.isdigit() else None   # '-' = no figure
    return out


def read(root, arg=None):
    arg = arg or "ar-nat-2025-10-26"
    p = _load(root, arg)
    tot = p.groupby("key").v.sum()
    drop = set(tot.index[tot == 0])
    facts = {"rows_deputies": int(len(p)), "mesas_in_file": int(p.key.nunique()), "all_zero_mesas_dropped": len(drop)}
    if "estado_final" in p and (p.estado_final != "").any():
        ne = set(p.key[p.estado_final == "NO ESCRUTADO"])
        facts["estado_NO_ESCRUTADO_mesas"] = len(ne); facts["estado_NO_ESCRUTADO_mesas_not_in_all_zero_set"] = len(ne - drop)
    p = p[~p.key.isin(drop)]
    pos = p[p.votos_tipo == "POSITIVO"]
    order = list(pd.unique(pos.agrupacion_nombre))
    W = pos.pivot_table(index="key", columns="agrupacion_nombre", values="v", aggfunc="sum", sort=False)[order]
    keys = list(pd.unique(p.key))
    W = W.reindex(keys)
    info = p.drop_duplicates("key").set_index("key").loc[keys]
    facts["polls_kept"] = len(keys)
    facts["sums_options"] = {c: int(np.nansum(W[c].values)) for c in order}
    facts["sum_positive"] = int(np.nansum(W.values))
    facts["sum_blank"] = int(p[p.votos_tipo.isin(BLANK)].v.sum()); facts["sum_null"] = int(p[p.votos_tipo.isin(NULL)].v.sum())
    facts["sum_recurred"] = int(p[p.votos_tipo.isin(REC)].v.sum()); facts["sum_impugned"] = int(p[p.votos_tipo.isin(IMP)].v.sum())
    facts["electors_kept_mesas"] = int(info.mesa_electores.astype(int).sum())
    facts["polls_by_mesa_tipo"] = info.mesa_tipo.value_counts().to_dict()
    facts["districts"] = int(info.distrito_id.nunique())
    if arg == "ar-nat-2017-10-22":
        pub = _publisher_2017(root, arg)
        names = list(pub)
        ids = sorted(info.distrito_id.unique(), key=int)
        diffs = {}
        pubpos = 0; mypos = 0
        for did, nm in zip(ids, names):
            sub = pos[pos.distrito_id == did]
            mine = int(sub.v.sum()); theirs = pub[nm].get("VOTOS POSITIVOS")
            diffs[nm] = {"provisional_file_positive": mine, "publisher_positive": theirs, "file_minus_publisher": mine - theirs}
            pubpos += theirs; mypos += mine
        facts["publisher_definitive_positive_by_district_2017"] = diffs
        facts["publisher_definitive_positive_total_2017"] = pubpos
        facts["file_positive_total_2017_incl_dropped"] = int(pos.v.sum())
        facts["note_2017_compare"] = ("district order of the publisher's csv is taken as distrito_id 1..24 (it matches the ids' names); "
                                      "the provisional file is a different count (the publisher's file is the definitive count)")
    # registered: the file's own mesa_electores cell per mesa; no voters / valid-total cell in the file, so no voters figure
    return {"turnout": {"registered": info.mesa_electores.astype(float).to_numpy()},
            "name": arg, "tested_on": CFG[arg][2], "kind": "lists", "ids": keys, "muni": info.muni.tolist(),
            "grp": info.distrito_id.tolist(), "style": info.distrito_id.tolist(),
            "contests": {"lists": {"opts": order, "V": W.values.astype(float), "ref": None}}, "facts": facts}
