"""Uruguay 2019, Corte Electoral open-data CSVs (catalogodatos.gub.uy) by circuit (CRV). arg: the data folder's name.

  uy-nat-2019-10-27  kind lists:  the party (lema) votes of the national election, 27 October 2019
  uy-nat-2019-11-24  kind rounds: round1 (the parties, 27 October) and round2 (the run-off, 24 November)

Poll = one circuit (Comision Receptora de Votos), keyed department code + CRV number (the number alone repeats across
departments). No row in any of the files is a total.
First round (desglose-de-votos.csv, one row per circuit x party (Lema) x sheet or multi-sheet vote): a party's votes at a
circuit are the sum of its HOJA_EN rows (votes of one sheet) and its VOTO_LEMA rows (votes holding two or more sheets of
the same party). Every party has a column at every circuit; no row for a party at a circuit is 0 (one national ballot).
Rows dropped: the circuits listed in totales-generales-por-comision-receptora-de-votos.csv that carry no counted
envelope at all (TotalVotosNOObservados = 0: every envelope of that circuit was observed and set aside, so the circuit
counted nothing; 6 circuits). They are counted in facts.
Observed ballots: circuits numbered 9000 and up are the batches in which each department counts its observed envelopes
(the numbering is renumbered each round). In the first-round `lists` table they are polls of their own type
"observed ballots" (the rest "ordinary"). In the run-off `rounds` table they are dropped (not the same place in both
rounds) and counted in facts.
Run-off (balotaje-2019.csv): the two ticket columns, named by their party so the names match round1
(Martinez-Villar = Partido Frente Amplio, Lacalle Pou-Argimon = Partido Nacional: the reader's knowledge, not in the
file). Run-off circuits with TotalVotosNO_Observados = 0 (every envelope observed, same rule as round 1; 7 rows) are dropped
first. Circuits not in both rounds are dropped after that and counted.
Municipality = the Localidad of the circuit in plan-circuital.csv (first row of the circuit, department prefixed); where
the plan has no row (observed batches, none in the plan) the department + the circuit's Serie(s) as published in the
results file. One national ballot: style "all". Type of poll: the files have no column for it: "ordinary" or
"observed ballots" (circuit >= 9000); the runner pools a type under 150 polls.
ref: round2 -> round1, round1 -> None (set by sweep.py anyway); lists: None.
facts: sums of options, blank, annulled, observed and the sum identity at each circuit. See VERIFY.txt for the
comparison with the publisher's own totals."""
from pathlib import Path

import numpy as np
import pandas as pd

R1, R2 = "uy-nat-2019-10-27", "uy-nat-2019-11-24"
DESGLOSE = "desglose-de-votos.csv"
TOTALES = "totales-generales-por-comision-receptora-de-votos.csv"
PLAN = "plan-circuital.csv"
RUNOFF = "balotaje-2019.csv"
DEPTS = {"MO": "MONTEVIDEO", "CA": "CANELONES", "MA": "MALDONADO", "RO": "ROCHA", "TT": "TREINTA Y TRES",
         "CL": "CERRO LARGO", "RV": "RIVERA", "AR": "ARTIGAS", "SA": "SALTO", "PA": "PAYSANDÚ", "RN": "RÍO NEGRO",
         "SO": "SORIANO", "CO": "COLONIA", "SJ": "SAN JOSÉ", "FS": "FLORES", "FD": "FLORIDA", "DU": "DURAZNO",
         "LA": "LAVALLEJA", "TA": "TACUAREMBÓ"}
FINALISTS = {"Total_Martinez_Villar": "Partido Frente Amplio", "Total_Lacalle Pou_Argimon": "Partido Nacional"}
OBSERVED, ORDINARY = "observed ballots", "ordinary"


def _key(dep, crv):
    return dep.astype(str) + "|" + crv.astype(int).astype(str)


def _round1(root):
    f = Path(root) / R1
    d = pd.read_csv(f / DESGLOSE, dtype={"Series": str, "Descripcion1": str})
    t = pd.read_csv(f / TOTALES, dtype={"Serie": str})
    d["key"] = _key(d.Departamento, d.CRV)
    t["key"] = _key(t.Departamento, t.CRV)
    assert not t.key.duplicated().any()
    parties = list(pd.unique(d.Lema))
    w = d.pivot_table(index="key", columns="Lema", values="CantidadVotos", aggfunc="sum", sort=False)
    w = w.reindex(columns=parties)
    w = w.reindex(t.key).fillna(0)          # file order = the totals file's order
    nocount = (t.TotalVotosNOObservados == 0).to_numpy()
    info = {"first_round_circuits_in_totals_file": int(len(t)),
            "first_round_circuits_in_desglose": int(d.key.nunique()),
            "first_round_desglose_keys_not_in_totals_file": int(len(set(d.key) - set(t.key))),
            "first_round_circuits_dropped_no_counted_envelope": int(nocount.sum()),
            "first_round_votes_in_dropped_circuits": float(w.values[nocount].sum()),
            "first_round_desglose_rows": int(len(d)),
            "first_round_rows_HOJA_EN": int((d.TipoRegistro == "HOJA_EN").sum()),
            "first_round_rows_VOTO_LEMA": int((d.TipoRegistro == "VOTO_LEMA").sum())}
    # identity the publisher's columns satisfy: NO observados = party votes + anulados + en blanco + solo si
    ident = (t.TotalVotosNOObservados - t.TotalAnulados - t.TotalEnBlanco - t.TotalSoloSi).to_numpy() - w.values.sum(1)
    info["first_round_circuits_where_identity_fails"] = int((ident != 0).sum())
    info["first_round_sums_all_circuits"] = {**{p: int(w[p].sum()) for p in parties},
        "anulados": int(t.TotalAnulados.sum()), "en_blanco": int(t.TotalEnBlanco.sum()), "solo_si": int(t.TotalSoloSi.sum()),
        "votos_emitidos": int(t.TotalVotosEmitidos.sum()), "no_observados": int(t.TotalVotosNOObservados.sum()),
        "observados": int(t.TotalVotosObservados.sum())}
    keep = ~nocount
    return w[keep], t[keep].reset_index(drop=True), parties, info


def _muni(root, t):
    p = pd.read_csv(Path(root) / R1 / PLAN, dtype=str)
    p["dep"] = p.Departamento.map({v: k for k, v in DEPTS.items()})
    p["key"] = p.dep.astype(str) + "|" + p.NroCircuito.astype(int).astype(str)
    loc = p.drop_duplicates("key").set_index("key").Localidad
    dep = t.Departamento.astype(str)
    m = t.key.map(loc)
    fallback = m.isna()
    return np.where(fallback, dep + " / series " + t.Serie.astype(str), dep + " / " + m.astype(str)).astype(object), int(fallback.sum())


def read(root, arg=None):
    arg = arg or R2
    w, t, parties, facts = _round1(root)
    obs = (t.CRV >= 9000).to_numpy()
    muni, nofall = _muni(root, t)
    facts["municipality_from_series_because_not_in_plan"] = nofall
    facts["first_round_observed_batch_circuits_9000_up"] = int(obs.sum())
    if arg == R1:
        return {"name": arg, "tested_on": "Uruguay, national election 27 Oct 2019, party (lema) votes by circuit",
                "kind": "lists", "ids": t.key.to_numpy(object), "muni": muni,
                "grp": np.where(obs, OBSERVED, ORDINARY).astype(object), "style": np.array(["all"] * len(t), dtype=object),
                "contests": {"lists": {"opts": parties, "V": w.values.astype(float), "ref": None}}, "facts": facts,
                "turnout": {"registered": t.TotalHabilitados.to_numpy(float), "voters": t.TotalVotosNOObservados.to_numpy(float)}}
    # run-off
    b = pd.read_csv(Path(root) / R2 / RUNOFF)
    b["key"] = _key(b.Departamento, b.CRV)
    assert not b.key.duplicated().any()
    bobs = (b.CRV >= 9000).to_numpy()
    facts["runoff_rows_in_file"] = int(len(b))
    facts["runoff_observed_batch_circuits_dropped"] = int(bobs.sum())
    facts["runoff_sums_all_rows"] = {**{n: int(b[c].sum()) for c, n in FINALISTS.items()},
        "anulados": int(b.Total_Anulados.sum()), "en_blanco": int(b.Total_EN_Blanco.sum()),
        "emitidos": int(b.Total_Votos_Emitidos.sum()), "no_observados": int(b.Total_Votos_NO_Observados.sum()),
        "observados": int(b.Total_Votos_Observados.sum())}
    b = b[~bobs].set_index("key")
    facts["runoff_sums_ordinary_circuits"] = {n: int(b[c].sum()) for c, n in FINALISTS.items()}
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
    r2 = b.loc[t2.key, list(FINALISTS)]
    r2b = b.loc[t2.key]
    v2 = r2.values.astype(float)
    facts["runoff_circuits_with_zero_valid_votes_kept"] = int((v2.sum(1) == 0).sum())
    facts["first_round_sums_matched_ordinary_circuits"] = {p: int(w2[p].sum()) for p in parties}
    facts["runoff_sums_matched_ordinary_circuits"] = {n: int(v2[:, i].sum()) for i, n in enumerate(FINALISTS.values())}
    return {"name": arg, "tested_on": "Uruguay, presidential run-off 24 Nov 2019 against the 27 Oct 2019 party votes, by circuit",
            "kind": "rounds", "ids": t2.key.to_numpy(object), "muni": m2,
            "grp": np.array([ORDINARY] * len(t2), dtype=object), "style": np.array(["all"] * len(t2), dtype=object),
            "contests": {"round2": {"opts": list(FINALISTS.values()), "V": v2, "ref": "round1"},
                         "round1": {"opts": parties, "V": w2.values.astype(float), "ref": None}},
            "facts": facts,
            "turnout": {"round2": {"registered": r2b.Total_Habilitados.to_numpy(float), "voters": r2b.Total_Votos_NO_Observados.to_numpy(float)},
                        "round1": {"registered": t2.TotalHabilitados.to_numpy(float), "voters": t2.TotalVotosNOObservados.to_numpy(float)}}}
