"""Uruguay 2024, Corte Electoral workbooks by circuit. arg: the data folder's name.

  uy-nat-2024-10-27  kind mixed: first_round (the parties) and the two plebiscites held the same day (Q1, Q2)
  uy-nat-2024-11-24  kind rounds: round1 (the parties, 27 October) and round2 (the run-off, 24 November)

Poll = one circuit, keyed department + circuit number (the number alone repeats across departments). No row is a
total. Workbooks are joined on that key and on nothing else; circuits missing from a workbook are dropped and counted.
First round: the workbook has one row per circuit x list sheet (hoja) x party (lema). A party's votes at a circuit
are the sum of its sheets; a party with no row at a circuit has 0 there (every party has sheets in every department).
The Corte Electoral says this workbook leaves out votes cast for a lema alone, so party sums fall short of the
official totals.
Plebiscites: one row per circuit, no "No" column. First option = the Yes sheets (the workbook's last column).
Second option = NO_OBERVAD - EN_BLANCO - ANULADOS - Yes sheets: the envelopes opened at the circuit that were neither
blank nor annulled and carried no Yes sheet for that question. NO_OBERVAD, not T_EMITIDOS: T_EMITIDOS adds the
observed envelopes, which are set aside unopened and counted later in the circuits numbered 9000 and up. Envelopes
holding only the other question's Yes sheet (part of SOLO_POR_SI, which is not split by question) are in the second
option. Q1, Q2 = the plebiscite workbooks in the zip's own order.
Run-off: the two candidate columns, named by their party as in round1 (Orsi-Cosse = Partido Frente Amplio,
Delgado-Ripoll = Partido Nacional: the reader's knowledge, not in the file).
Municipality = department + SERIE, the series of civic-card letters the circuit serves: the only area the workbooks
give between circuit and department. One national ballot: style "all".
Type of poll: the workbooks have no column for it. Circuits numbered 9000 and up are typed "observed ballots" (they
are the batches in which each department counts its observed envelopes; all carry a series ending ZZ), the rest
"ordinary". For rounds, rule 5 then writes a type with under 150 polls as "other types"."""
import io
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

R1, R2 = "uy-nat-2024-10-27", "uy-nat-2024-11-24"
ZIP = f"{R1}/uy2024_primera_vuelta_all_attachments.zip"
HOJAS = "depto_circ_hojavot_nac_24_departamental.xlsx"
RUNOFF = f"{R2}/uy2024_segunda_eleccion_por_circuito_y_hoja.xlsx"
FINALISTS = {"Yamandú Orsi - Carolina Cosse": "Partido Frente Amplio", "Álvaro Delgado - Valeria Ripoll": "Partido Nacional"}
# VERIFY.txt: the Corte Electoral's definitive counts as the press reported them
OFFICIAL_R1 = {"Partido Frente Amplio": 1071826, "Partido Nacional": 655426, "Partido Colorado": 392592, "Partido Cabildo Abierto": 60549,
               "Partido Independiente": 41618, "Partido Identidad Soberana": 65790}
OFFICIAL_YES = {"PLEBISCITO ARTÍCULO 67 (PAPELETA BLANCA)": 947381}
OFFICIAL_R2 = {"Partido Frente Amplio": 1212833, "Partido Nacional": 1119537}
OBSERVED, ORDINARY = "observed ballots", "ordinary"


def types(col, least=150):
    """study.py types: a type with under `least` polls is written "other types"."""
    col = pd.Series(col).astype(str); vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


def sheet(src):
    """One export workbook -> (rows below the ACTO header line, what was skipped). Read in memory, nothing written."""
    wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
    assert len(wb.worksheets) == 1
    rows = list(wb.worksheets[0].iter_rows(values_only=True)); wb.close()
    h = next(i for i, r in enumerate(rows) if r[0] == "ACTO")
    d = pd.DataFrame(rows[h + 1:], columns=[str(c) for c in rows[h]])
    blank = d.isna().all(axis=1); d = d[~blank].reset_index(drop=True)
    d["key"] = d.DEPTO.astype(str) + "|" + d.CIRCUITO.astype(int).astype(str)
    d["observed"] = d.CIRCUITO.astype(int) >= 9000
    what = next((r[1] for r in rows[:h] if r[0] == "Convocatoria:"), None)
    return d, {"convocatoria": what, "heading_rows_above_data": h + 1, "blank_rows": int(blank.sum()), "data_rows": int(len(d))}


def first_round(z):
    """-> circuits x parties (file order both ways), one row per circuit of the workbook's own columns, facts."""
    h, info = sheet(io.BytesIO(z.read(HOJAS)))
    assert not h.duplicated(["key", "LEMA", "HOJA"]).any(), "a (circuit, party, sheet) row repeats"
    w = h.pivot_table(index="key", columns="LEMA", values="CNT_VOTOS", aggfunc="sum", sort=False)
    w = w.reindex(index=pd.unique(h.key), columns=pd.unique(h.LEMA))
    info.update(circuits=int(len(w)), list_sheets=int(h.HOJA.nunique()),
                party_department_pairs_with_no_sheet=int(h.pivot_table(index="DEPTO", columns="LEMA", values="CNT_VOTOS", aggfunc="size").isna().sum().sum()),
                circuit_party_cells_with_no_row_read_as_0=int(w.isna().sum().sum()))
    return w.fillna(0.0), h.drop_duplicates("key").set_index("key"), info


def against(sums, official):
    return {k: {"file": int(sums[k]), "official": v, "file_minus_official": int(sums[k]) - v} for k, v in official.items()}


def read_mixed(root, arg):
    with zipfile.ZipFile(Path(root) / ZIP) as z:
        w, u, hi = first_round(z)
        pl = [(n,) + sheet(io.BytesIO(z.read(n))) for n in z.namelist() if n.startswith("Plebiscito")]   # the zip's own order
    for _, p, _ in pl:
        assert not p.key.duplicated().any(), "a circuit repeats"
    sets = [set(p.key) for _, p, _ in pl]
    keys = [k for k in w.index if all(k in s for s in sets)]
    lost = sorted(set().union(*sets, set(w.index)) - set(keys))
    p0 = pl[0][1].set_index("key")
    contests = {"first_round": {"opts": list(w.columns), "V": w.loc[keys].values.astype(float)}}
    facts = {"first_round_workbook": hi, "plebiscite_workbooks": {}, "polls": len(keys), "total_rows": "none: every row is one department + circuit",
             "circuits_not_in_all_three_workbooks_dropped": len(lost),
             "dropped": {"in_first_round_workbook_only": int(sum(k in w.index for k in lost)), "in_plebiscite_workbooks_only": int(sum(k not in w.index for k in lost)),
                         "envelopes_opened_at_them (NO_OBERVAD)": int(p0.NO_OBERVAD.reindex(lost).fillna(0).sum()),
                         "why_harmless": "they are in both plebiscite workbooks with every result column 0: all their voters voted by observed envelope",
                         "circuits": lost},
             "first_round_sums": {k: int(v) for k, v in w.loc[keys].sum().items()},
             "first_round_against_official": against(w.loc[keys].sum(), OFFICIAL_R1),
             "why_first_round_differs": "the Corte Electoral's file leaves out votes for a lema alone (VERIFY.txt: the shortfalls are what its note predicts; "
                                        "Identidad Soberana's +6 is unexplained)"}
    for i, (name, p, info) in enumerate(pl, 1):
        p = p.set_index("key")
        yes = [c for c in p.columns if c.upper().startswith("SI,")]; assert len(yes) == 1, yes
        cols = ["NO_OBERVAD", "EN_BLANCO", "ANULADOS", yes[0]]
        M = np.c_[p[yes[0]].loc[keys].values, (p.NO_OBERVAD - p.EN_BLANCO - p.ANULADOS - p[yes[0]]).loc[keys].values].astype(float)
        contests[f"Q{i}"] = {"opts": [yes[0], "valid envelope without that Yes sheet"], "V": M}
        off = OFFICIAL_YES.get(info["convocatoria"])
        info.update(file=name, question=f"Q{i}", second_option="NO_OBERVAD - EN_BLANCO - ANULADOS - " + repr(yes[0]),
                    sums_all_rows={c: int(p[c].sum()) for c in ["HABILITADO", "NO_OBERVAD", "OBSERVADOS", "T_EMITIDOS", "EN_BLANCO", "ANULADOS", "SOLO_POR_SI", yes[0]]},
                    yes_in_table=int(M[:, 0].sum()), yes_official=off if off else "no official figure located (VERIFY.txt)",
                    yes_equals_official=bool(int(M[:, 0].sum()) == off) if off else None)
        facts["plebiscite_workbooks"][f"Q{i}"] = info
    # rule 6, mixed: every contest's reference is the contest with the most valid votes; that one's is the second
    tot = {c: float(np.nansum(d["V"])) for c, d in contests.items()}
    order = sorted(tot, key=lambda c: -tot[c])          # stable: ties keep the contests' own order
    for c, d in contests.items():
        d["ref"] = order[0] if c != order[0] else order[1]
    facts["valid_votes_by_contest"] = {c: int(v) for c, v in tot.items()}
    facts["refs"] = {c: d["ref"] for c, d in contests.items()}
    facts["refs_note"] = f"most valid votes: {order[0]}" + (f", tied with {order[1]} (the two questions divide the same valid envelopes); the first in order is taken"
                                                            if tot[order[0]] == tot[order[1]] else "") + f"; its own reference is {order[1]}"
    obs = p0.observed.loc[keys].values
    hs, ps = u.SERIES.loc[keys].astype(str), p0.SERIE.loc[keys].astype(str)
    facts["observed"] = {"typed_by": "circuit number 9000 and up", "polls": int(obs.sum()),
                         "all_have_series_ending_ZZ_and_no_other_circuit_does": bool((ps.str.endswith("ZZ").values == obs).all()),
                         "all_have_HABILITADO_equal_NO_OBERVAD_and_OBSERVADOS_0": bool(((p0.HABILITADO == p0.NO_OBERVAD) & (p0.OBSERVADOS == 0)).loc[keys].values[obs].all())}
    facts["muni"] = {"from": "department + SERIE of the plebiscite workbooks (one series per circuit)", "values": int(ps.nunique()),
                     "circuits_where_first_round_workbook_names_two_series": int((hs != ps).sum()),
                     "of_which_SERIE_is_the_first_named": int((hs.str.split().str[0] == ps)[hs != ps].sum())}
    n = len(keys)
    return {"name": arg, "tested_on": "Uruguay, first round and two plebiscites, 27 October 2024, by circuit", "kind": "mixed", "ids": keys,
            "muni": (p0.DEPTO.loc[keys].astype(str) + "|" + ps).tolist(), "grp": np.where(obs, OBSERVED, ORDINARY).tolist(), "style": ["all"] * n,
            "contests": contests, "facts": facts,
            # first round only: Q1, Q2 are built from NO_OBERVAD, so setting them against it would be circular
            "turnout": {"first_round": {"registered": p0.HABILITADO.loc[keys].to_numpy(float), "voters": p0.NO_OBERVAD.loc[keys].to_numpy(float)}}}


def read_rounds(root, arg):
    with zipfile.ZipFile(Path(root) / ZIP) as z:
        w, u, hi = first_round(z)
    r, ri = sheet(Path(root) / RUNOFF)
    assert not r.key.duplicated().any(), "a circuit repeats"
    cand = list(r.columns[list(r.columns).index("ANULADOS") + 1:list(r.columns).index("key")])
    assert set(cand) == set(FINALISTS), cand
    names = [FINALISTS[c] for c in cand]; assert all(x in w.columns for x in names)
    keys = [k for k in r.key if k in w.index]            # the run-off workbook's order
    r = r.set_index("key")
    only2, only1 = [k for k in r.index if k not in w.index], [k for k in w.index if k not in r.index]
    V2, V1 = r.loc[keys, cand].values.astype(float), w.loc[keys].values.astype(float)
    obs = r.observed.loc[keys].values
    # Circuits numbered 9000 and up are batches of observed envelopes, numbered afresh in each round: the same department
    # + number is not the same voters in October and November. They are not one poll in two rounds, so they are dropped
    # from this table and counted (decided before the file was scored; PREREGISTRATION.md, 19 December 2026).
    dropped_obs = {"polls": int(obs.sum()), "runoff_votes": {n_: int(v) for n_, v in zip(names, V2[obs].sum(axis=0))}, "first_round_votes": int(V1[obs].sum())}
    keys = [k for k, o in zip(keys, obs) if not o]; V2, V1 = V2[~obs], V1[~obs]; obs = np.zeros(len(keys), bool)
    full2 = {FINALISTS[c]: int(r[c].sum()) for c in cand}
    facts = {"first_round_workbook": hi, "runoff_workbook": ri, "total_rows": "none: every row is one department + circuit",
             "circuits": {"runoff": int(len(r)), "first_round": int(len(w)), "matched_and_kept": len(keys)},
             "unmatched_dropped": {"runoff_only": len(only2), "runoff_only_numbered_9000_up": int(r.observed.loc[only2].sum()),
                                   "runoff_only_with_no_envelope_opened (NO_OBERVAD 0)": int((r.NO_OBERVAD.loc[only2] == 0).sum()),
                                   "runoff_votes_in_them": {FINALISTS[c]: int(r.loc[only2, c].sum()) for c in cand},
                                   "first_round_only": len(only1), "first_round_only_numbered_9000_up": int(u.observed.loc[only1].sum()),
                                   "first_round_votes_in_them": int(w.loc[only1].values.sum()), "runoff_only_circuits": only2, "first_round_only_circuits": only1},
             "runoff_all_rows": {**full2, "EN_BLANCO (blank)": int(r.EN_BLANCO.sum()), "ANULADOS (annulled)": int(r.ANULADOS.sum()),
                                 "NO_OBERVAD": int(r.NO_OBERVAD.sum()), "OBSERVADOS": int(r.OBSERVADOS.sum()), "HABILITADO": int(r.HABILITADO.sum())},
             "runoff_against_official": against(full2, OFFICIAL_R2),
             "runoff_in_table": {n_: int(v) for n_, v in zip(names, V2.sum(axis=0))},
             "why_table_is_lower": "rule 6 drops circuits not in both rounds; the run-off votes lost are those of the run-off-only circuits above",
             "first_round_in_table": {k: int(v) for k, v in zip(w.columns, V1.sum(axis=0))},
             "first_round_all_rows_against_official": against(w.sum(), OFFICIAL_R1),
             "why_first_round_differs": "the Corte Electoral's file leaves out votes for a lema alone (VERIFY.txt)",
             "runoff_names": {c: FINALISTS[c] for c in cand},
             "observed": {"typed_by": "circuit number 9000 and up", "matched_by_number_but_dropped": dropped_obs,
                          "why": "these are counting batches of observed envelopes, numbered afresh in each round (some departments have a different "
                                 "number of them, or start at a different number, in the two rounds): the same department + number is not the same voters"},
             "muni": {"from": "department + SERIE of the run-off workbook", "values": int(r.SERIE.loc[keys].nunique())}}
    # round 1's figures: the plebiscite workbook of 27 October (same envelopes, same circuits) states them per circuit; the first-round workbook does not
    with zipfile.ZipFile(Path(root) / ZIP) as z:
        q = sheet(io.BytesIO(z.read(next(n for n in z.namelist() if n.startswith("Plebiscito")))))[0].set_index("key")
    q = q[~q.index.duplicated()].reindex(keys)
    return {"name": arg, "tested_on": "Uruguay, president, 27 October and 24 November 2024, by circuit", "kind": "rounds", "ids": keys,
            "muni": (r.DEPTO.loc[keys].astype(str) + "|" + r.SERIE.loc[keys].astype(str)).tolist(),
            "grp": list(types(np.where(obs, OBSERVED, ORDINARY))), "style": ["all"] * len(keys),
            "contests": {"round2": {"opts": names, "V": V2, "ref": "round1"}, "round1": {"opts": list(w.columns), "V": V1, "ref": None}}, "facts": facts,
            "turnout": {"round2": {"registered": r.HABILITADO.loc[keys].to_numpy(float), "voters": r.NO_OBERVAD.loc[keys].to_numpy(float)},
                        "round1": {"registered": q.HABILITADO.to_numpy(float), "voters": q.NO_OBERVAD.to_numpy(float)}}}


def read(root, arg):
    return {R1: read_mixed, R2: read_rounds}[arg](root, arg)
