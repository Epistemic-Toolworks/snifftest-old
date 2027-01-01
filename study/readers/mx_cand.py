"""Mexico, president, by candidate: a wrapper that only adds columns (PREREGISTRATION.md, follow-up B2 of 19 December 2026).
Mexico's sheets carry one column per party and per combination of allied parties. This reader calls the reader of the
folder named in `arg` and adds each candidate's columns together; everything else (polls, ids, municipality, type of
poll) is passed through untouched. A candidate's count is NaN where any of its columns is NaN.
  arg: the data folder, e.g. "mx-nat-2024-06-02-prep" (first count) or "mx-nat-2024-06-02" (official count).
Kind: lists. Options: the candidates, named by their parties, in the order below."""
import importlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

ALLY = {"2024": {"PAN+PRI+PRD (Gálvez)": ["PAN", "PRI", "PRD", "PAN_PRI_PRD", "PAN_PRI", "PAN_PRD", "PRI_PRD"],
                 "PVEM+PT+MORENA (Sheinbaum)": ["PVEM", "PT", "MORENA", "PVEM_PT_MORENA", "PVEM_PT", "PVEM_MORENA", "PT_MORENA"],
                 "MC (Máynez)": ["MC"]},
        "2018": {"PAN+PRD+MC (Anaya)": ["PAN", "PRD", "MOVIMIENTO CIUDADANO", "PAN_PRD_MC", "PAN_PRD", "PAN_MC", "PRD_MC"],
                 "PRI+PVEM+NA (Meade)": ["PRI", "PVEM", "NUEVA ALIANZA", "PRI_PVEM_NA", "PRI_PVEM", "PRI_NA", "PVEM_NA"],
                 "PT+MORENA+PES (López Obrador)": ["PT", "MORENA", "ENCUENTRO SOCIAL", "PT_MORENA_PES", "PT_MORENA", "PT_PES", "MORENA_PES"],
                 "independent 1": ["CAND_IND_01"], "independent 2": ["CAND_IND_02"]}}
BASE = {"mx-nat-2024-06-02-prep": ("mx_prep", "2024"), "mx-nat-2024-06-02": ("mx_pres", "2024"),
        "mx-nat-2018-07-01-prep": ("mx_prep18", "2018"), "mx-nat-2018-07-01": ("mx_pres18", "2018")}


def read(root, arg):
    reader, year = BASE[arg]
    mod = importlib.import_module(reader)
    try:
        t = mod.read(root, arg, compare=False)
    except TypeError:
        t = mod.read(root, arg)
    c = next(iter(t["contests"])); opts = list(t["contests"][c]["opts"]); V = np.asarray(t["contests"][c]["V"], float)
    used = [o for cols in ALLY[year].values() for o in cols]
    assert sorted(used) == sorted(opts), (sorted(set(opts) - set(used)), sorted(set(used) - set(opts)))
    W = np.column_stack([V[:, [opts.index(o) for o in cols]].sum(axis=1) for cols in ALLY[year].values()])   # plain sum: NaN stays NaN
    facts = dict(t.get("facts", {}))
    facts["by_candidate"] = {"columns_added": ALLY[year], "votes": {k: float(np.nansum(W[:, j])) for j, k in enumerate(ALLY[year])},
                             "same_total_as_the_columns": bool(np.isclose(np.nansum(W[np.isfinite(V).all(axis=1)]), np.nansum(V[np.isfinite(V).all(axis=1)])))}
    out = dict(t, name=t["name"] + "-cand", tested_on=t["tested_on"] + " (columns added up by candidate)", kind="lists",
               contests={"lists": {"opts": list(ALLY[year]), "V": W, "ref": None}}, facts=facts)
    return out
