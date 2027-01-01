"""Uruguay 2014 and 2022, Corte Electoral open-data CSVs (catalogodatos.gub.uy) by circuit (CRV). arg: the data folder's name.

  uy-nat-2014-10-26  kind lists:  the party (lema) votes of the national election, 26 October 2014
  uy-nat-2014-11-30  kind rounds: round1 (the parties, 26 October) and round2 (the run-off, 30 November 2014)
  uy-nat-2022-03-27  kind questions: Q1, the referendum against 135 articles of Law 19.889 (SI = repeal / NO), by circuit

Same layout and same rules as uy_2019.py (read that docstring); only what differs is said here.
Poll = one circuit (Comision Receptora de Votos), keyed department code + CRV number. No row in any file is a total.
First round: desglose-de-votos.csv, one row per circuit x party (Lema) x sheet or multi-sheet vote; a party's votes at a circuit
are the sum of its HOJA_EN and VOTO_LEMA rows; a party with no row at a circuit has 0 (one national ballot). Circuits whose
totals row shows TotalVotosNOObservados = 0 (nothing counted there) are dropped and counted in facts (1 in 2014).
Observed ballots: circuits numbered 9000 and up are the batches in which each department counts its observed envelopes. In the
first-round `lists` table and the referendum `questions` table they are polls of their own type "observed ballots" (the rest
"ordinary"); in the run-off `rounds` table they are dropped (not the same place in both rounds) and counted in facts.
Run-off (balotaje-2014.csv): the two ticket columns named by their party so the names match round1 (Vazquez-Sendic = Frente
Amplio, Lacalle Pou-Larranaga = Partido Nacional: the reader's knowledge, not in the file). The 2014 first-round lema is
called "Frente Amplio" (not "Partido Frente Amplio" as in 2019). Circuits not in both rounds are dropped and counted.
Referendum (one row per circuit): options SI (Total_SI) and NO (Total_NO), in the file's order; Total_Anulados and
Total_EN_Blanco are not options. Ballot style "all". Municipality = the Localidad of the circuit in plan-circuital.csv (department
prefixed; the 2014 plan is used for the run-off), else department + series as published.
Totals (rule 8): the publisher has no national-totals row in these files. Our sums are compared (in facts) with the publisher's own
per-circuit columns (emitidos, no observados, anulados, en blanco) summed, and the identity "no observados = options + anulados +
en blanco (+ solo si in 2014 first round)" is tested at every circuit. VERIFY.txt in the folders compares with the Corte Electoral's
definitive national counts as the press reported them (not in the files)."""
from pathlib import Path

import numpy as np
import pandas as pd

R1, R2, REF = "uy-nat-2014-10-26", "uy-nat-2014-11-30", "uy-nat-2022-03-27"
DESGLOSE = "desglose-de-votos.csv"
TOTALES = "totales-generales-por-comision-receptora-de-votos.csv"
PLAN = "plan-circuital.csv"
RUNOFF = "balotaje-2014.csv"
REFFILE = "referndum-contra-135-artculos-de-la-ley-19.889.csv"
DEPTS = {"MO": "MONTEVIDEO", "CA": "CANELONES", "MA": "MALDONADO", "RO": "ROCHA", "TT": "TREINTA Y TRES",
         "CL": "CERRO LARGO", "RV": "RIVERA", "AR": "ARTIGAS", "SA": "SALTO", "PA": "PAYSANDÚ", "RN": "RÍO NEGRO",
         "SO": "SORIANO", "CO": "COLONIA", "SJ": "SAN JOSÉ", "FS": "FLORES", "FD": "FLORIDA", "DU": "DURAZNO",
         "LA": "LAVALLEJA", "TA": "TACUAREMBÓ"}
FINALISTS = {"Total_Vazquez_Sendic": "Frente Amplio", "Total_Lacalle Pou_Larrañaga": "Partido Nacional"}
OBSERVED, ORDINARY = "observed ballots", "ordinary"


def _key(dep, crv):
    return dep.astype(str) + "|" + crv.astype(int).astype(str)


def _muni(plan_path, dep, crv, serie):
    p = pd.read_csv(plan_path, dtype=str)
    p["dep"] = p.Departamento.map({v: k for k, v in DEPTS.items()})
    p["key"] = p.dep.astype(str) + "|" + p.NroCircuito.astype(int).astype(str)
    loc = p.drop_duplicates("key").set_index("key").Localidad
    key = _key(dep, crv)
    m = key.map(loc)
    fb = m.isna()
    return np.where(fb, dep.astype(str) + " / series " + serie.astype(str), dep.astype(str) + " / " + m.astype(str)).astype(object), int(fb.sum())


def _round1(root):
    f = Path(root) / R1
    d = pd.read_csv(f / DESGLOSE, dtype={"Series": str, "Descripcion1": str})
    t = pd.read_csv(f / TOTALES, dtype={"Serie": str})
    d["key"] = _key(d.Departamento, d.CRV)
    t["key"] = _key(t.Departamento, t.CRV)
    assert not t.key.duplicated().any()
    parties = list(pd.unique(d.Lema))
    w = d.pivot_table(index="key", columns="Lema", values="CantidadVotos", aggfunc="sum", sort=False).reindex(columns=parties)
    w = w.reindex(t.key).fillna(0)
    nocount = (t.TotalVotosNOObservados == 0).to_numpy()
    ident = (t.TotalVotosNOObservados - t.TotalAnulados - t.TotalEnBlanco - t.TotalSoloSi).to_numpy() - w.values.sum(1)
    info = {"first_round_circuits_in_totals_file": int(len(t)), "first_round_circuits_in_desglose": int(d.key.nunique()),
            "first_round_desglose_keys_not_in_totals_file": int(len(set(d.key) - set(t.key))),
            "first_round_circuits_dropped_no_counted_envelope": int(nocount.sum()),
            "first_round_votes_in_dropped_circuits": float(w.values[nocount].sum()),
            "first_round_desglose_rows": int(len(d)),
            "first_round_circuits_where_identity_fails": int((ident != 0).sum()),
            "first_round_identity_net_difference": int(ident.sum()),
            "first_round_sums_all_circuits": {**{p: int(w[p].sum()) for p in parties}, "anulados": int(t.TotalAnulados.sum()),
                "en_blanco": int(t.TotalEnBlanco.sum()), "solo_si": int(t.TotalSoloSi.sum()),
                "votos_emitidos": int(t.TotalVotosEmitidos.sum()), "no_observados": int(t.TotalVotosNOObservados.sum()),
                "observados": int(t.TotalVotosObservados.sum())}}
    keep = ~nocount
    return w[keep], t[keep].reset_index(drop=True), parties, info


def _read_ref(root):
    f = Path(root) / REF
    r = pd.read_csv(f / REFFILE, dtype={"Serie": str})
    r["key"] = _key(r.Departamento, r.CRV)
    assert not r.key.duplicated().any()
    facts = {"rows_in_file": int(len(r)), "blank_cells_in_file": int(r.isna().sum().sum())}
    ident = (r.Total_Votos_NO_Observados - r.Total_Anulados - r.Total_EN_Blanco - r.Total_SI - r.Total_NO).to_numpy()
    facts["circuits_where_identity_fails"] = int((ident != 0).sum())
    facts["identity_net_difference"] = int(ident.sum())
    facts["sums_all_rows"] = {"SI": int(r.Total_SI.sum()), "NO": int(r.Total_NO.sum()), "anulados": int(r.Total_Anulados.sum()),
                              "en_blanco": int(r.Total_EN_Blanco.sum()), "emitidos": int(r.Total_Votos_Emitidos.sum()),
                              "no_observados": int(r.Total_Votos_NO_Observados.sum()), "observados": int(r.Total_Votos_Observados.sum())}
    nc = (r.Total_Votos_NO_Observados == 0).to_numpy()
    facts["circuits_dropped_no_counted_envelope"] = int(nc.sum())
    r = r[~nc].reset_index(drop=True)
    muni, nofall = _muni(f / PLAN, r.Departamento, r.CRV, r.Serie)
    facts["municipality_from_series_because_not_in_plan"] = nofall
    obs = (r.CRV >= 9000).to_numpy()
    facts["observed_batch_circuits_9000_up_kept_as_own_type"] = int(obs.sum())
    facts["sums_kept_polls"] = {"SI": int(r.Total_SI.sum()), "NO": int(r.Total_NO.sum())}
    return {"name": REF, "tested_on": "Uruguay, referendum 27 Mar 2022 against 135 articles of Law 19.889 (SI / NO), by circuit",
            "kind": "questions", "ids": r.key.to_numpy(object), "muni": muni,
            "grp": np.where(obs, OBSERVED, ORDINARY).astype(object), "style": np.array(["all"] * len(r), dtype=object),
            "contests": {"Q1": {"opts": ["SI", "NO"], "V": r[["Total_SI", "Total_NO"]].values.astype(float), "ref": None}},
            "facts": facts,
            "turnout": {"registered": r.Total_Habilitados.to_numpy(float), "voters": r.Total_Votos_NO_Observados.to_numpy(float)}}


def read(root, arg=None):
    arg = arg or R2
    if arg == REF:
        return _read_ref(root)
    w, t, parties, facts = _round1(root)
    obs = (t.CRV >= 9000).to_numpy()
    muni, nofall = _muni(Path(root) / R1 / PLAN, t.Departamento, t.CRV, t.Serie)
    facts["municipality_from_series_because_not_in_plan"] = nofall
    facts["first_round_observed_batch_circuits_9000_up"] = int(obs.sum())
    if arg == R1:
        return {"name": arg, "tested_on": "Uruguay, national election 26 Oct 2014, party (lema) votes by circuit",
                "kind": "lists", "ids": t.key.to_numpy(object), "muni": muni,
                "grp": np.where(obs, OBSERVED, ORDINARY).astype(object), "style": np.array(["all"] * len(t), dtype=object),
                "contests": {"lists": {"opts": parties, "V": w.values.astype(float), "ref": None}}, "facts": facts,
                "turnout": {"registered": t.TotalHabilitados.to_numpy(float), "voters": t.TotalVotosNOObservados.to_numpy(float)}}
    b = pd.read_csv(Path(root) / R2 / RUNOFF)
    b["key"] = _key(b.Departamento, b.CRV)
    assert not b.key.duplicated().any()
    bobs = (b.CRV >= 9000).to_numpy()
    ident = (b.Total_Votos_NO_Observados - b.Total_Anulados - b.Total_EN_Blanco - b[list(FINALISTS)].sum(axis=1)).to_numpy()
    facts["runoff_rows_in_file"] = int(len(b))
    facts["runoff_circuits_where_identity_fails"] = int((ident != 0).sum())
    facts["runoff_identity_net_difference"] = int(ident.sum())
    facts["runoff_observed_batch_circuits_dropped"] = int(bobs.sum())
    facts["runoff_sums_all_rows"] = {**{n: int(b[c].sum()) for c, n in FINALISTS.items()}, "anulados": int(b.Total_Anulados.sum()),
        "en_blanco": int(b.Total_EN_Blanco.sum()), "emitidos": int(b.Total_Votos_Emitidos.sum()),
        "no_observados": int(b.Total_Votos_NO_Observados.sum()), "observados": int(b.Total_Votos_Observados.sum())}
    b = b[~bobs].set_index("key")
    nc = (b.Total_Votos_NO_Observados == 0).to_numpy()
    facts["runoff_circuits_dropped_no_counted_envelope"] = int(nc.sum())
    b = b[~nc]
    facts["first_round_observed_batches_dropped"] = int(obs.sum())
    ok = ~obs
    t2, w2, m2 = t[ok].reset_index(drop=True), w[ok], muni[ok]
    both = t2.key.isin(b.index).to_numpy()
    facts["runoff_ordinary_circuits_not_in_first_round_dropped"] = int((~b.index.isin(t2.key)).sum())
    facts["first_round_ordinary_circuits_not_in_runoff_dropped"] = int((~both).sum())
    t2, w2, m2 = t2[both].reset_index(drop=True), w2[both], m2[both]
    v2 = b.loc[t2.key, list(FINALISTS)].values.astype(float)
    r2b = b.loc[t2.key]
    facts["runoff_circuits_with_zero_valid_votes_kept"] = int((v2.sum(1) == 0).sum())
    facts["first_round_sums_matched_ordinary_circuits"] = {p: int(w2[p].sum()) for p in parties}
    facts["runoff_sums_matched_ordinary_circuits"] = {n: int(v2[:, i].sum()) for i, n in enumerate(FINALISTS.values())}
    return {"name": arg, "tested_on": "Uruguay, presidential run-off 30 Nov 2014 against the 26 Oct 2014 party votes, by circuit",
            "kind": "rounds", "ids": t2.key.to_numpy(object), "muni": m2,
            "grp": np.array([ORDINARY] * len(t2), dtype=object), "style": np.array(["all"] * len(t2), dtype=object),
            "contests": {"round2": {"opts": list(FINALISTS.values()), "V": v2, "ref": "round1"},
                         "round1": {"opts": parties, "V": w2.values.astype(float), "ref": None}}, "facts": facts,
            "turnout": {"round2": {"registered": r2b.Total_Habilitados.to_numpy(float), "voters": r2b.Total_Votos_NO_Observados.to_numpy(float)},
                        "round1": {"registered": t2.TotalHabilitados.to_numpy(float), "voters": t2.TotalVotosNOObservados.to_numpy(float)}}}
