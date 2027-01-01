"""Madrid region (Comunidad de Madrid), Assembly (Asamblea de Madrid) elections, results by polling table (mesa). arg: folder name es-md-YYYY-MM-DD, one of
es-md-2023-05-28, es-md-2021-05-04, es-md-2019-05-26, es-md-2015-05-24, es-md-2011-05-22, es-md-2007-05-27, es-md-2003-10-26, es-md-1999-06-13, es-md-1995-05-28.
Source: Comunidad de Madrid open-data portal datos.comunidad.madrid (CKAN), one dataset per election "Datos electorales elecciones autonomicas Comunidad de Madrid <year>" (licence CC BY 4.0),
file datos_electorales_elecciones_autonomicas_*.csv (one row per mesa; ';' separated, Latin-1; read from the folder as downloaded), and, for the totals, the portal's dataset
"Elecciones. Asamblea. Votos por candidaturas. Municipios" (file elecciones.-asamblea.-votos-por-candidaturas.-municipios.csv, same folder), which gives per election year the votes per
candidacy for the whole region and for every municipality (candidacies below the main ones are pooled in "Resto de partidos").
Columns are found by header names (they differ between years): the identification columns cod_muni, municipio, distrito, seccion, mesa (1995 and 1999 files lack some of them), the count columns
(censo / electores, certificates, votos_electores, interventores, votos_nulos, votos_blanco(s), votos_validos, votos_total) and, after them, one column per party or coalition: those are the options,
in file order, with the names as published (names change between years: P.P. / PP). Null and blank-ballot counts are not options.
Poll = a mesa: cod_muni | distrito | seccion | mesa (1999: cod_muni | mesa). The 1999 file has no district or section column, so cod_muni|mesa repeats; the poll key then adds the n-th occurrence in file order (facts says so). In the 2007, 2003, 1999 and 1995 files the municipality name column is damaged (blank on some rows, or one name repeated under many codes); where the name column does not give one name per code the municipality is the file's own cod_muni, (the municipality totals are paired by the 3-digit code in any case). Dropped: none (no total rows in these files; the sums are compared with the publisher's totals below). The per-region
"residentes ausentes" mesas (municipality row "Residentes ausentes-Madrid", code 990) are kept as polls (the file does not mark them void); some have an electorate and no votes, and are counted in facts.
Municipality = the municipio name. One regional ballot: style "all"; no type column: type "all". Kind = lists, ref None.
A blank cell where a count belongs is kept as NaN and counted in facts (a party column blank at every mesa would be not on the ballot).
Known differences, reported in facts and not adjusted: in 1995 the pooled minor parties of the mesa file sum to 56,079 against the publisher's "Resto de partidos" 56,019, and the residents-abroad mesas sum to 8,528 against "Sin municipio asignado" 8,312.
facts: option sums against the publisher's regional totals (for the candidacies that carry the same name; the rest are compared as a pool against "Resto de partidos"), and, for every municipality,
the sum of all party votes of its mesas against the sum of all candidacies of that municipality in the publisher's file."""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

YEARS = {"es-md-2023-05-28": "2023", "es-md-2021-05-04": "2021", "es-md-2019-05-26": "2019", "es-md-2015-05-24": "2015", "es-md-2011-05-22": "2011",
         "es-md-2007-05-27": "2007", "es-md-2003-10-26": "2003", "es-md-1999-06-13": "1999", "es-md-1995-05-28": "1995"}
KNOWN = {"codmuni", "municipio", "distrito", "seccion", "mesa", "censo", "censoinicial", "electores", "certifalta", "certifcorrec", "certifcensales", "votoselectores", "votosinterv",
         "votosinterventores", "votosnulos", "votosblanco", "votosblancos", "votosvalidos", "votostotal"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def _muni_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    m = re.match(r"^(.*)\((el|la|los|las|l'|els|les|o|a)\)$", s)
    if m:
        s = m.group(2) + " " + m.group(1).strip()
    return re.sub(r"[^a-z0-9]+", "", s)


def read(root, arg=None):
    arg = arg or "es-md-2023-05-28"
    year = YEARS[arg]
    b = Path(root) / arg
    f = next(p for p in b.glob("datos_electorales_*.csv"))
    t = pd.read_csv(f, sep=";", dtype=str, encoding="latin-1", keep_default_na=False)
    cols = {_norm(c): c for c in t.columns}
    party_cols = [c for c in t.columns if _norm(c) not in KNOWN]
    opts = [c.strip() for c in party_cols]
    assert len(set(opts)) == len(opts)
    idc = [cols[k] for k in ("codmuni", "distrito", "seccion", "mesa") if k in cols]
    ids = ["|".join(str(x).strip() for x in r) for r in t[idc].itertuples(index=False)]
    ordinal = False
    if len(set(ids)) != len(ids):
        # the 1999 file has no district or section column: the same municipality|mesa letter repeats; the poll key is then its n-th occurrence in file order
        assert "distrito" not in cols, "poll ids repeat"
        seen, ids2 = {}, []
        for i in ids:
            seen[i] = seen.get(i, 0) + 1
            ids2.append(f"{i}|{seen[i]}")
        ids, ordinal = ids2, True
    assert len(set(ids)) == len(ids)
    n = len(ids)
    P = t[party_cols].apply(lambda s: s.str.strip().str.replace(",", ".", regex=False))
    blank = int((P == "").sum().sum())
    V = P.replace("", np.nan).astype(float).values
    assert (V[np.isfinite(V)] == np.round(V[np.isfinite(V)])).all()
    codes = t[cols["codmuni"]].str.strip()
    names = t[cols["municipio"]].str.strip()
    blank_names = int((names == "").sum())
    fill = names[names != ""].groupby(codes).first()  # a blank name is taken from other rows with the same municipality code
    names = names.where(names != "", codes.map(fill))
    # in some years the name column of the file is wrong (the same name repeats under many codes, or whole codes have no name): then the municipality is the file's own code
    name_ok = bool(names.notna().all() and names.nunique() == codes.nunique())
    muni = names.tolist() if name_ok else codes.tolist()
    # publisher's totals
    a = pd.read_csv(b / "elecciones.-asamblea.-votos-por-candidaturas.-municipios.csv", sep=";", dtype=str, encoding="utf-8-sig")
    a = a[a["Año"] == year]
    reg = a[a["Tipo territorio"] == "Comunidad de Madrid"]
    pubreg = {c: float(v) for c, v in zip(reg["Candidatura"], reg["Valor"])}
    mine = {o: float(np.nansum(V[:, k])) for k, o in enumerate(opts)}
    nk = {_norm(c): c for c in pubreg}
    matched, differ, pooled = {}, {}, 0.0
    for o, v in mine.items():
        key = _norm(o)
        if key in nk:
            matched[o] = nk[key]
            if pubreg[nk[key]] != v:
                differ[o] = (v, pubreg[nk[key]])
        else:
            pooled += v
    resto = pubreg.get("Resto de partidos")
    resto_pub_sum = sum(v for c, v in pubreg.items() if c not in matched.values())
    mu = a[a["Tipo territorio"] == "Municipios"].copy()
    sinmun = mu[mu["Territorio"].str.lower().str.startswith("sin municipio")]
    mu = mu[~mu["Territorio"].str.lower().str.startswith("sin municipio")]
    # the publisher's territory code is the 3-digit code of cod_muni plus one check digit ("0797" = Madrid 079): pair on that
    mu["k"] = mu["Código territorio"].str[:-1].astype(int)
    mk = codes.astype(int).values
    special = mk >= 990  # residents abroad (990, 999): the publisher pools them as "Sin municipio asignado"
    mk = np.where(special, -1, mk)
    pubm = mu.groupby("k")["Valor"].apply(lambda s: s.astype(float).sum())
    mm = pd.Series(np.nansum(V, axis=1)).groupby(pd.Series(mk).values).sum()
    common = pubm.index.intersection(mm.index)
    bad = [k for k in common if pubm[k] != mm[k]]
    facts = {"rows_in_file": int(len(t)), "rows_dropped": 0, "polls": n, "poll_key_is_nth_occurrence_in_file_order": ordinal, "rows_with_blank_municipality_name_filled_from_code": blank_names, "municipality_name_column_reliable": name_ok, "options": len(opts), "party_votes_sum_of_polls": float(np.nansum(V)),
             "blank_cells_in_party_columns": blank, "cells_not_on_ballot_all_blank_columns": [o for k, o in enumerate(opts) if np.isnan(V[:, k]).all()],
             "mesas_with_zero_party_votes": int((np.nansum(V, axis=1) == 0).sum()), "residentes_ausentes_polls": int(sum(1 for m in muni if m.lower().startswith("residentes ausentes"))),
             "publisher_region_total_candidacies": pubreg, "options_with_same_name_differing_from_regional_total": differ,
             "options_matched_by_name_to_regional_total": len(matched), "unmatched_options_pooled_sum": pooled, "publisher_unmatched_candidacies_sum_incl_resto": resto_pub_sum,
             "municipalities_in_publisher_file": int(len(pubm)), "municipalities_in_mesa_file": int(len(mm)), "municipalities_compared": int(len(common)),
             "municipalities_where_total_party_votes_differ": len(bad), "municipalities_not_in_both": [int(x) for x in sorted(set(pubm.index) ^ set(mm.index))][:10], "municipalities_differing": bad[:10],
             "publisher_sin_municipio_asignado_votes": float(sinmun["Valor"].astype(float).sum()) if len(sinmun) else None,
             "mesa_votes_in_codes_990_plus": float(np.nansum(V[special]))}
    def _num(k):
        return pd.to_numeric(t[cols[k]].str.strip().str.replace(",", ".", regex=False).replace("", np.nan), errors="coerce").to_numpy(float)
    tn = {}
    if "electores" in cols:
        tn["registered"] = _num("electores")
    # The party columns include the votes of interventores (party agents voting at a mesa they are not listed at), so the voters
    # figure must too: listed voters who voted plus interventores who voted, or else the file's total cell (audit, 19 Dec 2026).
    if "votoselectores" in cols and "votosinterv" in cols:
        tn["voters"] = _num("votoselectores") + np.nan_to_num(_num("votosinterv"))
    elif "votostotal" in cols:
        tn["voters"] = _num("votostotal")
    elif "votoselectores" in cols:
        tn["voters"] = _num("votoselectores")
    out = {"name": arg, "tested_on": f"Madrid region, Assembly election {arg[-10:]}, by mesa", "kind": "lists", "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
    if tn:
        out["turnout"] = tn
    return out
