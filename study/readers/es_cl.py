"""Castile and Leon (Castilla y Leon), elections to the Cortes, results by polling table (mesa). arg: folder name es-cl-<year>-<mm>-<dd>, twelve votes 1983-2026.
Source: Junta de Castilla y Leon open-data portal (analisis.datosabiertos.jcyl.es, the portal's documented public API, licence "CC BY 4.0 ES"), dataset "Resultados electorales (1983 - Actualidad)":
one long file, one row per mesa and party list, here exported one year at a time (resultados-electorales-<year>.csv, ';' delimited, utf-8 with a byte-order mark). The folder also holds the same portal's
dataset "Datos basicos de elecciones a las Cortes" for that year (datos-basicos-<year>.csv: per province the number of mesas, municipalities, census in thousands) used as the publisher's own totals (the 2026 file is empty).
Poll = a mesa (column codigo_de_mesa: province-municipality-district-section-letter). Rows dropped: none (the file has no total rows; a mesa carries one row per list on the ballot in its province).
Options = the party lists (column partido) as the file names them, in order of first appearance in the file; two spellings of one list that differ only in dots, spaces or case and never stand in the same
province (PSOE / P.S.O.E. in 2022) are one option, named by the commoner spelling, and facts lists them. Blank and null votes are not options (they sit in columns of the mesa).
A list with no row at any mesa of a province is not on the ballot there: NaN. A list with a row at some mesas of a province but not others stays NaN at the others and is counted in facts.
Municipality = province | municipality code (the municipality's name is in the file but codes are unique by province). Ballot style = the province (the lists differ by province); type of poll: the file has no
type column, so type = style (rule 5; a style with under 150 polls would be "other types"). Kind = lists, ref None.
Totals: (1) at every mesa the party rows plus null plus blank votes are compared with total_votantes (voters) and counted in facts; (2) the number of mesas and the municipalities per province are compared with
the publisher's datos-basicos file; the census in that file is in thousands to two or three decimals, so the sum of the mesas' censo is compared to it only to within rounding. Nothing is adjusted."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {"es-cl-2026-03-15": "2026", "es-cl-2022-02-13": "2022", "es-cl-2019-05-26": "2019", "es-cl-2015-05-24": "2015", "es-cl-2011-05-22": "2011", "es-cl-2007-05-27": "2007",
         "es-cl-2003-05-25": "2003", "es-cl-1999-06-13": "1999", "es-cl-1995-05-28": "1995", "es-cl-1991-05-26": "1991", "es-cl-1987-06-10": "1987", "es-cl-1983-05-08": "1983"}


def _n(s):
    return re.sub(r"[^A-Z]", "", str(s).upper().replace("Á", "A").replace("É", "E").replace("Í", "I").replace("Ó", "O").replace("Ú", "U"))


def read(root, arg=None):
    arg = arg or "es-cl-2022-02-13"
    y = VOTES[arg]
    b = Path(root) / arg
    t = pd.read_csv(b / f"resultados-electorales-{y}.csv", sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    n_rows = len(t)
    assert not t.duplicated(["codigo_de_mesa", "partido"]).any(), "a list repeats within a mesa"
    ids = list(dict.fromkeys(t["codigo_de_mesa"]))
    n = len(ids)
    pos = {k: i for i, k in enumerate(ids)}
    # one list can carry two spellings in different provinces (PSOE / P.S.O.E.): same spelling once dots, spaces and case are ignored, and never both in one province -> one option,
    # named by its most frequent spelling. Anything else stays as published.
    t["_p"] = t["partido"].str.strip()
    t["_k"] = t["_p"].map(lambda x: re.sub(r"[^A-Z0-9]", "", x.upper()))
    t["_pv"] = t["provincia"].map(_n)
    merged = {}
    for k, g in t.groupby("_k", sort=False):
        sp = g["_p"].unique()
        if len(sp) > 1 and not any(set(g.loc[g["_p"] == a, "_pv"]) & set(g.loc[g["_p"] == b, "_pv"]) for i, a in enumerate(sp) for b in sp[i + 1:]):
            merged[k] = g["_p"].value_counts().index[0]
    t["partido"] = [merged.get(k, p) for k, p in zip(t["_k"], t["_p"])]
    spellings_merged = {k: sorted(t.loc[t["_k"] == k, "_p"].unique().tolist()) for k in merged}
    assert not t.duplicated(["codigo_de_mesa", "partido"]).any(), "a list repeats within a mesa after merging spellings"
    parties = list(dict.fromkeys(t["partido"]))
    ppos = {p: j for j, p in enumerate(parties)}
    raw = t["no_votos"].str.strip()
    blank_cells = int((raw == "").sum())
    V = np.full((n, len(parties)), np.nan)
    V[t["codigo_de_mesa"].map(pos).values, t["partido"].map(ppos).values] = pd.to_numeric(raw.replace("", np.nan), errors="raise").values
    one = t.drop_duplicates("codigo_de_mesa").set_index("codigo_de_mesa").loc[ids]
    prov = one["provincia"].str.strip().values
    pk = np.array([_n(p) for p in prov])
    # one name per province inside the file
    assert len({(a, b) for a, b in zip(pk, prov)}) == len(set(pk)), "a province carries two spellings"
    partial = 0
    for p in set(pk):
        m = pk == p
        for j in range(V.shape[1]):
            if np.isnan(V[m, j]).all():
                continue
            partial += int(np.isnan(V[m, j]).sum())
    style = list(prov)
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    muni = (one["provincia"].str.strip() + "|" + one["codigo_municipio"].str.strip()).tolist()
    S = np.nansum(V, axis=1)
    nul = pd.to_numeric(one["votos_nulos"]).values
    bl = pd.to_numeric(one["votos_blanco"]).values
    vot = pd.to_numeric(one["total_votantes"]).values
    cen = pd.to_numeric(one["censo"]).values
    ok = (S + nul + bl) == vot
    facts = {"file": f"resultados-electorales-{y}.csv", "rows_in_file_long": n_rows, "rows_dropped": 0, "polls": n, "options": len(parties), "spellings_merged_into_one_option": spellings_merged, "party_votes_sum_of_polls": float(np.nansum(V)),
             "blank_vote_cells": blank_cells, "cells_not_on_ballot": int(np.isnan(V).sum()), "missing_list_rows_inside_a_province_where_the_list_stands_elsewhere_in_it": partial,
             "mesas_where_party_votes_plus_null_plus_blank_equal_voters": int(ok.sum()), "mesas_where_they_differ": int((~ok).sum()),
             "largest_difference_voters_minus_counted": int(np.abs(S + nul + bl - vot).max()),
             "examples_of_differing_mesas": [ids[i] for i in np.where(~ok)[0][:8]],
             "mesas_with_more_voters_than_census": int((vot > cen).sum())}
    bf = b / f"datos-basicos-{y}.csv"
    bt = pd.read_csv(bf, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    if len(bt) == 0:
        facts["publisher_totals"] = "datos-basicos file for this year is empty (header only): no totals to set the mesa counts against"
    else:
        cmp = []
        for _, r in bt.iterrows():
            m = pk == _n(r["provincia"])
            mun = len(set(np.array(muni)[m]))
            cmp.append({"province": r["provincia"], "mesas_published": int(r["mesas"]), "mesas_in_file": int(m.sum()), "municipalities_published": int(r["municipios"]),
                        "municipalities_in_file": mun, "census_thousands_published": float(r["censo"] or 0) + float(r["censo_cera"] or 0),
                        "census_thousands_sum_of_mesas": round(float(cen[m].sum()) / 1000, 3)})
        facts["publisher_totals"] = "datos-basicos file, one row per province"
        facts["provinces_in_publisher_file"] = len(bt)
        facts["provinces_where_mesa_count_equals_published"] = int(sum(c["mesas_published"] == c["mesas_in_file"] for c in cmp))
        facts["provinces_where_municipality_count_equals_published"] = int(sum(c["municipalities_published"] == c["municipalities_in_file"] for c in cmp))
        facts["per_province"] = cmp
    return {"turnout": {"registered": cen.astype(float), "voters": vot.astype(float)}, "name": arg, "tested_on": f"Castile and Leon, Cortes election {arg[-10:]}, by mesa", "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": parties, "V": V, "ref": None}}, "facts": facts}
