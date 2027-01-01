"""Valencian Community (Comunitat Valenciana), elections to Les Corts, results by polling table (mesa). arg: folder name es-va-2023-05-28 or es-va-2019-04-28.
Source: Generalitat Valenciana open-data portal dadesobertes.gva.es (CKAN), datasets "Resultados de elecciones a Les Corts 2023" and "... 2019" ("desglosado hasta nivel de Mesa Electoral", licence Creative Commons Attribution),
files resultados-elecciones-autonomicas-1-2023.csv (comma separated, Latin-1) and resultados-elecciones-autonomicas-1-2019.csv (semicolon separated, UTF-8). Both are LONG files: one row per mesa and candidacy.
The folder also holds the portal's municipal electoral map download (mun_aut.csv, from the dataset "Mapa electoral municipal de la Comunitat Valenciana: Elecciones Autonomicas"; shares of the vote in percent for the main parties, rounded; not used as totals, see facts).
Poll = a mesa: municipality code | district | section | mesa letter (2023 file: Codimuni, Districte, Secció, Mesa; 2019 file: COD_MUNICIPIO, DISTRITO, SECCION, MESA). Dropped: none (no total rows).
Options = the candidacies, keyed by the publisher's candidacy number (CODI_CANDIDATURA / CANDIDATO_COD), named by its initials as published (the most frequent spelling where a code carries two spellings, e.g. CS / Cs in 2023),
in order of that number. The ballot differs by province (Alicante, Castello, Valencia: different candidacies on each), so a candidacy with no row at any mesa of a province is NaN there.
Blank, null and "abstention" counts are not options. Municipality = the municipality name. Ballot style = the province (candidacies differ by province); type of poll = no column, so by README rule 5 type = style (a style under 150 polls is "other types").
Kind = lists, ref None.
Totals: the files carry no total rows and no regional or municipal summary with counts. What the publisher does give is, at every mesa, its own counts of voters, blank and null ballots (and in 2019 a candidacy-votes column, CANDIDATURAS):
facts reports at how many mesas the party rows add up to those counts, and lists the ones that do not. The municipal map's rounded shares were tried as a cross-check and do not reproduce to the shown decimals, so they are not claimed as a check."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"es-va-2023-05-28": ("resultados-elecciones-autonomicas-1-2023.csv", ",", "2023"),
         "es-va-2019-04-28": ("resultados-elecciones-autonomicas-1-2019.csv", ";", "2019")}


def _read(path, sep):
    raw = Path(path).read_bytes()
    try:
        txt = raw.decode("utf-8")
        enc = "utf-8"
    except UnicodeDecodeError:
        enc = "latin-1"
    return pd.read_csv(path, sep=sep, encoding=enc, dtype=str, keep_default_na=False), enc


def read(root, arg=None):
    arg = arg or "es-va-2023-05-28"
    fn, sep, yr = FILES[arg]
    t, enc = _read(Path(root) / arg / fn, sep)
    if yr == "2023":
        C = dict(prov="CProv", provname="Desc_Prov", mun="Codimuni", name="Desc_municipi", dist="Districte", sec="Secció", mesa="Mesa", cens="CENS", vot="VOTANTS",
                 nul="V_NULS", bl="V_BLANC", votes="V_CAND", code="CODI_CANDIDATURA", sig="SIGLES_CANDIDATURA", cand=None)
    else:
        C = dict(prov="COD_PROV", provname="PROVINCIA", mun="COD_MUNICIPIO", name="MUNICIPIO", dist="DISTRITO", sec="SECCION", mesa="MESA", cens="CENSO", vot="VOTANTES",
                 nul="NULOS", bl="BLANCOS", votes="VOTOS", code="CANDIDATO_COD", sig="CANDIDATO_SIGLAS", cand="CANDIDATURAS")
    key = t[C["mun"]].str.strip() + "|" + t[C["dist"]].str.strip() + "|" + t[C["sec"]].str.strip() + "|" + t[C["mesa"]].str.strip()
    t["_key"] = key
    n_rows = len(t)
    assert not t.duplicated(["_key", C["code"]]).any(), "a candidacy repeats within a mesa"
    ids = list(dict.fromkeys(key))
    pos = {k: i for i, k in enumerate(ids)}
    n = len(ids)
    codes = sorted(t[C["code"]].unique(), key=int)
    cpos = {c: j for j, c in enumerate(codes)}
    names = {}
    for c in codes:
        vc = t.loc[t[C["code"]] == c, C["sig"]].str.strip().value_counts()
        names[c] = vc.index[0]
    opts = [names[c] for c in codes]
    assert len(set(opts)) == len(opts)
    V = np.full((n, len(codes)), np.nan)
    raw_votes = t[C["votes"]].str.strip()
    blank_votes = int((raw_votes == "").sum())
    v = pd.to_numeric(raw_votes.replace("", np.nan), errors="raise").values
    r = t["_key"].map(pos).values
    c = t[C["code"]].map(cpos).values
    V[r, c] = v
    one = t.drop_duplicates("_key").set_index("_key").loc[ids]
    prov = one[C["prov"]].str.strip().values
    # a candidacy with no row at any mesa of a province is not on the ballot there (NaN); a missing row elsewhere stays NaN too and is counted
    notbal = 0
    for p in set(prov):
        m = prov == p
        for j in range(V.shape[1]):
            if np.isnan(V[m, j]).all():
                continue
            notbal += int(np.isnan(V[m, j]).sum())
    pname = {p: (one.loc[prov == p, C["provname"]].iloc[0]).strip() for p in set(prov)}
    style = [pname[p] for p in prov]
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    muni = one[C["name"]].str.strip().tolist()
    # the publisher's own per-mesa counts
    S = pd.Series(np.nansum(V, axis=1), index=ids)
    nul = pd.to_numeric(one[C["nul"]]).values
    bl = pd.to_numeric(one[C["bl"]]).values
    vot = pd.to_numeric(one[C["vot"]]).values
    ok_vot = (S.values + nul + bl) == vot
    facts = {"file": fn, "encoding": enc, "rows_in_file_long": n_rows, "rows_dropped": 0, "polls": n, "options": len(opts), "party_votes_sum_of_polls": float(np.nansum(V)),
             "blank_vote_cells": blank_votes, "missing_candidacy_rows_inside_a_province_where_the_candidacy_stands_elsewhere_in_it": notbal, "cells_not_on_ballot": int(np.isnan(V).sum()),
             "mesas_where_party_votes_plus_null_plus_blank_equal_voters": int(ok_vot.sum()), "mesas_where_they_differ": int((~ok_vot).sum()),
             "largest_difference_voters_minus_counted": int(np.abs(S.values + nul + bl - vot).max()),
             "examples_of_differing_mesas": [ids[i] for i in np.where(~ok_vot)[0][:8]], "totals_in_file": "none with counts: see docstring"}
    if C["cand"]:
        cd = pd.to_numeric(one[C["cand"]]).values
        facts["mesas_where_party_votes_equal_the_files_CANDIDATURAS_column"] = int((S.values == cd).sum())
        facts["mesas_where_they_differ_from_CANDIDATURAS_column"] = int((S.values != cd).sum())
        facts["votantes_equals_candidaturas_plus_blank_plus_null"] = int(((cd + bl + nul) == vot).sum())
    cens = pd.to_numeric(one[C["cens"]].str.strip().replace("", np.nan), errors="coerce").to_numpy(float)
    votn = pd.to_numeric(one[C["vot"]].str.strip().replace("", np.nan), errors="coerce").to_numpy(float)
    return {"turnout": {"registered": cens, "voters": votn}, "name": arg, "tested_on": f"Valencian Community, Les Corts election {arg[-10:]}, by mesa", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
