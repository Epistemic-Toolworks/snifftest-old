"""Mexico 2018 first count (PREP), legible rows only. Late addition (19 Dec 2026).
Calls mx_prep18.read() unchanged (loaded by file path) and removes every row in which any MAIN option's cell is NaN (the office's
words in the cell: illegible, no data, no sheet), in any contest. Main options are those of engine.Kind: per contest, the
options with at least 5% of the file's votes (at most the 6 largest), counted on the ORIGINAL table. A removed row is
dropped from ids, muni, grp, style, every contest's V, and every other per-row list or array (and "turnout" if present).
Nothing else changes. Counts of rows before, removed and the share of votes in the removed rows go into facts. arg: mx-nat-2018-07-01-prep."""
import importlib.util
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MAIN, MAXMAIN = 0.05, 6


def _base():
    spec = importlib.util.spec_from_file_location("reader_mx_prep18_base", HERE / "mx_prep18.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _main_cols(V):
    tot = np.nansum(V, axis=0)
    on = np.isfinite(V).any(axis=0) & (tot > 0)
    sh = np.where(on, tot / max(tot.sum(), 1), 0)
    order = np.argsort(-sh)
    return sorted(int(j) for j in order[:MAXMAIN] if sh[j] >= MAIN)


def _cut(x, keep, n):
    if isinstance(x, dict):
        return {k: _cut(v, keep, n) for k, v in x.items()}
    if isinstance(x, np.ndarray) and x.ndim >= 1 and x.shape[0] == n:
        return x[keep]
    if isinstance(x, list) and len(x) == n:
        return [v for v, k in zip(x, keep) if k]
    return x


def _raw_cells(root, arg, ids):
    """LISTA_NOMINAL and TOTAL_VOTOS_ASENTADO per kept poll, from the raw csv (same parse as mx_prep18.read; out-of-catalogue rows dropped)."""
    import io, zipfile
    import pandas as pd
    with zipfile.ZipFile(Path(root) / arg / "20180702_2100_PREP.zip") as z:
        inner = zipfile.ZipFile(io.BytesIO(z.read("20180702_2100_PREP_presidencia.zip")))
    raw = inner.read("20180702_2100_PREP_presidencia/presidencia.csv").decode("latin-1").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    j = next(k for k, l in enumerate(raw) if l.startswith("CLAVE_CASILLA|"))
    t = pd.read_csv(io.StringIO("\n".join(raw[j:])), sep="|", dtype=str, keep_default_na=False)
    t["CLAVE_CASILLA"] = t["CLAVE_CASILLA"].str.strip("'")
    t = t[t["UBICACION_CASILLA"] != "0"].set_index("CLAVE_CASILLA").reindex(ids)
    return t


def _cell(s):
    import pandas as pd
    """Whole number >= 0, else NaN ("Ilegible", "Sin dato", "Sin acta", "-", empty, "N/A", negative)."""
    v = pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce").astype(float)
    return v.where(v >= 0).to_numpy()


def read(root, arg):
    t = _base().read(root, arg)
    n = len(t["ids"]); bad = np.zeros(n, bool); allv = 0.0
    for c, d in t["contests"].items():
        V = np.asarray(d["V"], float)
        bad |= np.isnan(V[:, _main_cols(V)]).any(axis=1)
        allv += float(np.nansum(V))
    keep = ~bad
    out = {}
    for k, v in t.items():
        if k == "contests":
            out[k] = {c: dict(d, V=np.asarray(d["V"], float)[keep]) for c, d in v.items()}
        elif k == "facts":
            out[k] = v
        else:
            out[k] = _cut(v, keep, n)
    removed_votes = float(sum(np.nansum(np.asarray(d["V"], float)[bad]) for d in t["contests"].values()))
    out["facts"] = dict(t.get("facts", {}), legible_only=True, rows_original=int(n), rows_removed_main_option_NaN=int(bad.sum()),
                        share_of_votes_in_removed_rows=removed_votes / allv if allv else 0.0)
    # Turnout (rule of 16:48 applied at 17:56, 19 Dec 2026). registered = LISTA_NOMINAL. voters = TOTAL_VOTOS_ASENTADO (the total written
    # on the sheet): none of (a) people + party representatives who voted, (b) ballots taken out, (c) the total written passed the test
    # (fewer than 1 row in 200 with more valid votes than the cell); (c) is handed over and classed by the same test (see PREREGISTRATION).
    cells = _raw_cells(root, arg, out["ids"])
    out["turnout"] = {"registered": _cell(cells["LISTA_NOMINAL"]).tolist(), "voters": _cell(cells["TOTAL_VOTOS_ASENTADO"]).tolist()}
    out["tested_on"] = t["tested_on"] + " (legible rows only: rows with a main option unreadable removed)"
    return out
