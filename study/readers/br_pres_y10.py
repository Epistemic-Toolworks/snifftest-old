"""Brazil, presidential election of 2010, round 1 (3 Oct) and round 2 (31 Oct), by voting section (secao). A copy of br_pres_y.py (2026, 2018, 2014) with only the YEAR table changed (folder br-nat-2010-10-03, files votacao_secao_2010_BR.zip and detalhe_votacao_munzona_2010.zip, same layout).
Same layout as br_pres.py (2022) but with the zip name taken from the vote's folder, and the publisher-total comparison done here.
Source: TSE open data (dados abertos, licence CC-BY as the TSE portal states), votacao_secao_<year>_BR.zip, member votacao_secao_<year>_BR.csv
(Latin-1, ";" delimited, quoted). The file holds only the president (both rounds). The reader never extracts the CSV (1 to 1.8 GB):
it reads the zip member in chunks of 500,000 rows with usecols, keeps CD_CARGO == 1, adds up per section x round x candidate and
caches that small table as parquet in <root>/_derived/readers_cache/ (rebuilt when missing).
A poll is one section: SG_UF | CD_MUNICIPIO | NR_ZONA | NR_SECAO (UF "ZZ" = abroad; those stay as polls; "VT" if present stays too).
Rows dropped (rule 1): none are totals (one row per section x votavel). NR_VOTAVEL 95 (blank), 96 (null), 97 (annulled) are not options.
2026 round 1 only: the file carries a 13th "candidate", LEONARDO ALVES DE ARAUJO (5,246 votes), who is not in the TSE report's list of 12 candidates;
the report's null total (3,674,249) equals the file's null 96 (3,669,003) plus these 5,246 ("votos nulos tecnico" 5,246 in the report), so those votes
are treated as null, not as an option (rule 2); the rows stay in the file and facts give the count.
Sections present in only one round are dropped and counted in facts (same key in both rounds).
Options: the candidates (NM_VOTAVEL as the file names them), in the order of NR_VOTAVEL; round2 = the two finalists, same names as in round 1.
Municipality: CD_MUNICIPIO. Ballot style "all". Type of poll: no column, "all". Kind: rounds. ref: round2 -> round1, round1 -> None.
Totals (rule 8), by folder:
  br-nat-2026-10-04: the TSE's Relatorio Resultado da Totalizacao (saved in the folder as Relatorio_Resultado_Totalizacao_2026_BR.zip, two PDFs,
    "Oficial"); its national lines were typed into OFFICIAL_TOTALS_from_report_pdfs.txt (cand|round|number|name|votes, valid, nulos, brancos,
    comparecimento, sections). facts compare each candidate, blank and null totals, valid votes.
  br-nat-2018-10-07, br-nat-2014-10-05: detalhe_votacao_munzona_<year>.zip (TSE, one row per electoral zone and office): rows for the
    president are summed (QT_VOTOS_NOMINAIS_VALIDOS, QT_VOTOS_BRANCOS, QT_TOTAL_VOTOS_NULOS, QT_COMPARECIMENTO, QT_SECOES_PRINCIPAIS). This file has no per-candidate totals.
arg: the folder name."""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

YEAR = {"br-nat-2010-10-03": "2010"}
USE = ["NR_TURNO", "SG_UF", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "CD_CARGO", "NR_VOTAVEL", "NM_VOTAVEL", "QT_VOTOS"]
KEYS = ["NR_TURNO", "SG_UF", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "NR_VOTAVEL", "NM_VOTAVEL"]


def _build(path, member):
    parts, rows = [], 0
    with zipfile.ZipFile(path) as z, z.open(member) as f:
        for ch in pd.read_csv(f, sep=";", encoding="latin-1", usecols=USE, dtype=str, chunksize=500000):
            rows += len(ch)
            ch = ch[ch.CD_CARGO == "1"].copy()
            if not len(ch):
                continue
            ch["QT_VOTOS"] = pd.to_numeric(ch.QT_VOTOS).astype("int64")
            parts.append(ch.groupby(KEYS, sort=False).QT_VOTOS.sum().reset_index())
    d = pd.concat(parts, ignore_index=True).groupby(KEYS, sort=False).QT_VOTOS.sum().reset_index()
    d["rows_in_file"] = rows
    return d


def _load(root, arg):
    y = YEAR[arg]
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres_secao.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    d = _build(Path(root) / arg / f"votacao_secao_{y}_BR.zip", f"votacao_secao_{y}_BR.csv")
    cache.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(cache)
    return d


def _official_2026(base):
    off = {"cand": {"1": {}, "2": {}}}
    for l in (base / "OFFICIAL_TOTALS_from_report_pdfs.txt").read_text(encoding="utf-8").splitlines():
        p = l.split("|")
        if p[0] == "cand":
            off["cand"][p[1]][p[3]] = int(p[4])
        else:
            off.setdefault(p[0], {})[p[1]] = int(p[2])
    return off


def _official_detalhe(base, y):
    with zipfile.ZipFile(base / f"detalhe_votacao_munzona_{y}.zip") as z, z.open(f"detalhe_votacao_munzona_{y}_BR.csv") as f:
        t = pd.read_csv(f, sep=";", encoding="latin-1", dtype=str)
    t = t[t.CD_CARGO == "1"]
    cols = {"valid": "QT_VOTOS_NOMINAIS_VALIDOS", "brancos": "QT_VOTOS_BRANCOS", "nulos": "QT_TOTAL_VOTOS_NULOS",
            "comparecimento": "QT_COMPARECIMENTO", "secoes_principais": "QT_SECOES_PRINCIPAIS", "secoes_agregadas": "QT_SECOES_AGREGADAS",
            "secoes_nao_instaladas": "QT_SECOES_NAO_INSTALADAS", "anulados_sub_judice": "QT_TOTAL_VOTOS_ANUL_SUBJUD"}
    return {k: {r: int(pd.to_numeric(t[t.NR_TURNO == r][c]).sum()) for r in ("1", "2")} for k, c in cols.items()}


def read(root, arg=None):
    arg = arg or "br-nat-2010-10-03"
    y = YEAR[arg]
    base = Path(root) / arg
    d = _load(root, arg)
    facts = {"rows_in_file_president": int(d.rows_in_file.iloc[0]), "president_rows_after_summing": int(len(d))}
    d["key"] = d.SG_UF + "|" + d.CD_MUNICIPIO + "|" + d.NR_ZONA + "|" + d.NR_SECAO
    d["num"] = d.NR_VOTAVEL.astype(int)
    off = _official_2026(base) if y == "2026" else _official_detalhe(base, y)
    tabs = {}
    for rnd in ("1", "2"):
        r = d[d.NR_TURNO == rnd]
        sp = {k: int(r[r.num == k].QT_VOTOS.sum()) for k in (95, 96, 97)}
        pos = r[~r.num.isin([95, 96, 97])]
        if y == "2026":
            # the file lists, as a candidate, a person whose votes the publisher's report counts as "votos nulos tecnico"
            # (not in the report's candidate list); it is not an option (rule 2) and its votes are reported in facts
            pc0 = off["cand"][rnd]
            tech = pos[~pos.NM_VOTAVEL.isin(pc0)]
            facts[f"round{rnd}_votes_of_names_not_in_publisher_candidate_list_(treated_as_technical_null)"] = {n: int(v) for n, v in tech.groupby("NM_VOTAVEL").QT_VOTOS.sum().items()}
            pos = pos[pos.NM_VOTAVEL.isin(pc0)]
        order = list(pd.unique(pos.sort_values("num").NM_VOTAVEL))
        W = pos.pivot_table(index="key", columns="NM_VOTAVEL", values="QT_VOTOS", aggfunc="sum")[order].fillna(0)
        W = W.reindex(pd.Index(r.key.unique())).fillna(0)
        tabs[rnd] = W
        facts[f"round{rnd}_sections"] = int(len(W))
        sums = {c: int(W[c].sum()) for c in order}
        facts[f"round{rnd}_sums"] = sums
        facts[f"round{rnd}_blank95_null96_annulled97"] = sp
        tot = int(sum(sums.values()))
        cmp = {"our_sum_of_options": tot, "publisher_valid_votes": off["valid"][rnd],
               "our_blank95": sp[95], "publisher_blank": off["brancos"][rnd], "our_null96": sp[96], "publisher_null": off["nulos"][rnd],
               "our_options+blank+null": tot + sp[95] + sp[96], "publisher_comparecimento": off["comparecimento"][rnd],
               "publisher_sections_principais": off["secoes_principais"][rnd], "our_sections": int(len(W))}
        if y == "2026":
            pc = off["cand"][rnd]
            cmp["candidates_differing_from_publisher"] = {c: (sums.get(c), pc[c]) for c in pc if sums.get(c) != pc[c]}
            cmp["candidates_in_publisher_report"] = len(pc)
        else:
            cmp["publisher_annulled_sub_judice"] = off["anulados_sub_judice"][rnd]
        facts[f"round{rnd}_vs_publisher"] = cmp
    W1, W2 = tabs["1"], tabs["2"]
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids))
    facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    fin = list(W2.columns)
    assert all(f in W1.columns for f in fin), "finalist names differ between rounds"
    W1 = W1.loc[ids]; W2 = W2.loc[ids, fin]
    facts["polls_kept"] = len(ids)
    muni = [k.split("|")[1] for k in ids]
    return {"name": arg, "tested_on": f"Brazil president {y}, round 1 and round 2, voting section (TSE)",
            "kind": "rounds", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": list(W1.columns), "V": W1.values.astype(float), "ref": None},
                         "round2": {"opts": fin, "V": W2.values.astype(float), "ref": "round1"}},
            "facts": facts}
