"""Brazil 2022 president by voting section, br_pres plus the companion file's electors and people who voted.
Late addition (19 Dec 2026). Calls br_pres.read() unchanged (loaded by file path) and adds, per round, "turnout":
registered = QT_APTOS (electors entitled to vote at the section), voters = QT_COMPARECIMENTO (people who voted at the section).
Source: TSE open data, detalhe_votacao_secao_2022.zip, member detalhe_votacao_secao_2022_BR.csv (Latin-1, ";" delimited), in
<root>/br-nat-2022-10-02-companion/. Rows with CD_CARGO == 1 only (the member holds only the president). A section is keyed
exactly as br_pres keys it (SG_UF|CD_MUNICIPIO|NR_ZONA|NR_SECAO). A section in one file and not the other gets NaN.
Class of the voters figure (rule of 16:48, fixed before any score was read): QT_COMPARECIMENTO equals valid + blank + null votes
(QT_VOTOS_NOMINAIS + QT_VOTOS_BRANCOS + QT_VOTOS_NULOS) at every row, so class B. The share is recomputed in facts on every read.
The small table is cached as parquet in <root>/_derived/readers_cache/. arg: br-nat-2022-10-02."""
import importlib.util
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ZIP = "detalhe_votacao_secao_2022.zip"
MEMBER = "detalhe_votacao_secao_2022_BR.csv"
USE = ["NR_TURNO", "SG_UF", "CD_MUNICIPIO", "NR_ZONA", "NR_SECAO", "CD_CARGO", "QT_APTOS", "QT_COMPARECIMENTO",
       "QT_VOTOS_NOMINAIS", "QT_VOTOS_BRANCOS", "QT_VOTOS_NULOS"]


def _base():
    spec = importlib.util.spec_from_file_location("reader_br_pres_base", HERE / "br_pres.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _load(root, arg):
    cache = Path(root) / "_derived" / "readers_cache" / f"{arg}_companion_detalhe.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    with zipfile.ZipFile(Path(root) / f"{arg}-companion" / ZIP) as z, z.open(MEMBER) as f:
        d = pd.read_csv(f, sep=";", encoding="latin-1", usecols=USE, dtype=str)
    d = d[d.CD_CARGO == "1"].copy()
    for c in USE[6:]:
        d[c] = pd.to_numeric(d[c]).astype("int64")
    d["key"] = d.SG_UF + "|" + d.CD_MUNICIPIO + "|" + d.NR_ZONA + "|" + d.NR_SECAO
    d = d[["NR_TURNO", "key"] + USE[6:]].reset_index(drop=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(cache)
    return d


def read(root, arg=None):
    arg = arg or "br-nat-2022-10-02"
    t = _base().read(root, arg)
    d = _load(root, arg)
    tn = {}
    for rnd, c in (("1", "round1"), ("2", "round2")):
        r = d[d.NR_TURNO == rnd].set_index("key")
        assert r.index.is_unique
        r = r.reindex(t["ids"])
        tn[c] = {"registered": r.QT_APTOS.astype(float).tolist(), "voters": r.QT_COMPARECIMENTO.astype(float).tolist()}
    s = d.QT_VOTOS_NOMINAIS + d.QT_VOTOS_BRANCOS + d.QT_VOTOS_NULOS
    t = dict(t); f = dict(t["facts"])
    f["companion_rows"] = int(len(d))
    f["companion_voters_equals_valid_plus_blank_plus_null_share"] = float((d.QT_COMPARECIMENTO == s).mean())
    f["companion_sections_not_in_br_pres_ids"] = int((~d.key.isin(set(t["ids"]))).sum())
    f["br_pres_ids_without_companion_round1"] = int(np.isnan(np.asarray(tn["round1"]["voters"])).sum())
    t["facts"] = f; t["turnout"] = tn
    return t
