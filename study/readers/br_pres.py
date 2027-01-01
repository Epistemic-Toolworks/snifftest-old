"""Brazil 2022 presidential election, round 1 (2 Oct 2022) and round 2 (30 Oct 2022), by voting section (secao).
Source: TSE open data, votacao_secao_2022_BR.zip, member votacao_secao_2022_BR.csv (Latin-1, ";" delimited, all fields quoted).
The file holds only the president (5,380,736 rows, both rounds); the reader never extracts the CSV (about 1.6 GB):
it reads the zip member in chunks of 500,000 rows with usecols, keeps CD_CARGO == 1 (PRESIDENTE), adds up per
section x round x candidate, and caches that small table as parquet in <root>/_derived/readers_cache/ (rebuilt when missing).
A poll is one section: SG_UF | CD_MUNICIPIO | NR_ZONA | NR_SECAO (UF "ZZ" = abroad; those sections stay as polls).
Rows dropped (rule 1): none are totals (the file has one row per section x votavel). NR_VOTAVEL 95 (blank), 96 (null) and 97
(annulled, counted apart) are not options and are not summed into any option. Sections present in only one round are
dropped and counted in facts (the key has the same meaning in both rounds; a unit renumbered between rounds could not be told apart).
Options: the candidates (NM_VOTAVEL, as the file names them), in the order of NR_VOTAVEL numbers as first seen in the file;
round2 = the two finalists, with the same names as in round 1. Municipality: CD_MUNICIPIO (the TSE municipality code; abroad
sections have one code per country). Ballot style: "all". Type of poll: the file has no such column, so "all".
Kind: rounds. ref: round2 -> round1, round1 -> None.
facts: our sums per candidate, per round, and the publisher-total comparison status (see VERIFY.txt in the folder).
arg: br-nat-2022-10-02."""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ZIP = "votacao_secao_2022_BR.zip"
MEMBER = "votacao_secao_2022_BR.csv"
USE = ["NR_TURNO", "SG_UF", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "CD_CARGO", "NR_VOTAVEL", "NM_VOTAVEL", "QT_VOTOS"]
KEYS = ["NR_TURNO", "SG_UF", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "NR_VOTAVEL", "NM_VOTAVEL"]


def _build(path):
    parts = []
    rows = 0
    with zipfile.ZipFile(path) as z, z.open(MEMBER) as f:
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
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_pres_secao.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    d = _build(Path(root) / arg / ZIP)
    cache.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(cache)
    return d


def read(root, arg=None):
    arg = arg or "br-nat-2022-10-02"
    d = _load(root, arg)
    facts = {"rows_in_file_all_offices": int(d.rows_in_file.iloc[0]), "president_rows_after_summing": int(len(d))}
    d["key"] = d.SG_UF + "|" + d.CD_MUNICIPIO + "|" + d.NR_ZONA + "|" + d.NR_SECAO
    d["num"] = d.NR_VOTAVEL.astype(int)
    tabs, special = {}, {}
    for rnd in ("1", "2"):
        r = d[d.NR_TURNO == rnd]
        special[rnd] = {k: int(r[r.num == k].QT_VOTOS.sum()) for k in (95, 96, 97)}
        pos = r[~r.num.isin([95, 96, 97])]
        order = list(pd.unique(pos.sort_values("num").NM_VOTAVEL))
        W = pos.pivot_table(index="key", columns="NM_VOTAVEL", values="QT_VOTOS", aggfunc="sum")[order]
        W = W.fillna(0)  # a section where the candidate has no row: the file lists every candidate at every section
        keys_all = pd.Index(r.key.unique())
        W = W.reindex(keys_all).fillna(0)
        tabs[rnd] = W
        facts[f"round{rnd}_sections"] = int(len(W))
        facts[f"round{rnd}_sums"] = {c: int(W[c].sum()) for c in order}
        facts[f"round{rnd}_blank95_null96_annulled97"] = special[rnd]
    W1, W2 = tabs["1"], tabs["2"]
    ids = sorted(set(W1.index) & set(W2.index))
    facts["round1_unmatched_dropped"] = int(len(W1) - len(ids))
    facts["round2_unmatched_dropped"] = int(len(W2) - len(ids))
    fin = list(W2.columns)
    assert all(f in W1.columns for f in fin), "finalist names differ between rounds"
    W1 = W1.loc[ids]; W2 = W2.loc[ids, fin]
    facts["polls_kept"] = len(ids)
    facts["publisher_totals"] = "NOT COMPARED: no small official totals file could be fetched by plain curl (see VERIFY.txt)"
    muni = [k.split("|")[1] for k in ids]
    return {"name": arg, "tested_on": "Brazil president 2022, round 1 (2 Oct) and round 2 (30 Oct), voting section (TSE)",
            "kind": "rounds", "ids": ids, "muni": muni, "grp": ["all"] * len(ids), "style": ["all"] * len(ids),
            "contests": {"round1": {"opts": list(W1.columns), "V": W1.values.astype(float), "ref": None},
                         "round2": {"opts": fin, "V": W2.values.astype(float), "ref": "round1"}},
            "facts": facts}
