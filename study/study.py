"""Run one kind of vote through the check and write study/out/<kind>.json.
  python -I study.py <fr2022|pl2025|pl2023|nl2023|de2025> <data root> [referendum csv, for pl2023]
(-I leaves the script folder off the path, so engine.py is loaded by file below.)
"""
import importlib.util
import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("engine", HERE / "engine.py")
E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)


def zcsv(zp, member, **kw):
    with zipfile.ZipFile(zp) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding="utf-8-sig", low_memory=False, **kw)


def types(col, least=150):
    col = col.astype(str)
    vc = col.value_counts()
    return np.where(col.map(vc) >= least, col, "other types").astype(object)


# ---------- loaders: each returns (Kind, V, facts) ----------

def fr_round(path):
    rows, names = {}, None
    with open(path, encoding="latin-1") as f:
        next(f)
        for line in f:
            p = line.rstrip("\n").split(";")
            blocks = [p[i:i + 7] for i in range(21, len(p) - 6, 7)]
            rows[(p[0], p[4], p[6])] = {b[2]: float(b[4]) for b in blocks}
    return pd.DataFrame.from_dict(rows, orient="index")


def load_fr2022(root, *_):
    d = Path(root) / "fr-2022-presidentielle"
    r1, r2 = fr_round(d / "resultats-par-niveau-burvot-t1-france-entiere.txt"), fr_round(d / "resultats-par-niveau-burvot-t2-france-entiere.txt")
    both = r1.index.intersection(r2.index)
    facts = {"polls_round1": len(r1), "polls_round2": len(r2), "matched": len(both), "unmatched_share": round(1 - len(both) / max(len(r1), len(r2)), 4)}
    r1, r2 = r1.loc[both], r2.loc[both][["MACRON", "LE PEN"]]
    dep = np.array([k[0] for k in both])
    grp = np.where(dep == "ZZ", "abroad", np.where(np.char.startswith(dep, "Z"), "overseas", "mainland")).astype(object)
    return two_rounds("fr2022", r1, r2, grp, "France, president, 10 and 24 April 2022, by bureau de vote", ["|".join(k) for k in both], facts)


def two_rounds(name, r1, r2, grp, tested_on, ids, facts):
    contests = {"round2": {"V": r2.values.astype(float), "opts": list(r2.columns), "test": True, "ref": "round1",
                           "srcs": {"plain": ("mean", [("shares", "round1")]), "named": ("mix", [("shares", "round1"), ("pair", "round1")])}},
                "round1": {"V": r1.values.astype(float), "opts": list(r1.columns)}}
    K = E.Kind(name, len(r1), np.full(len(r1), "all", object), grp, contests, tested_on=tested_on)
    K.ids = ids
    return K, {c: C["V"].copy() for c, C in contests.items()}, facts


def load_pl2025(root, *_):
    d = Path(root) / "pl-2025-prezydent"
    a = zcsv(d / "protokoly_po_obwodach_csv.zip", "protokoly_po_obwodach_utf8.csv")
    b = zcsv(d / "protokoly_po_obwodach_w_drugiej_turze_csv.zip", "protokoly_po_obwodach_w_drugiej_turze_utf8.csv")
    for t in (a, b):
        t.index = pd.MultiIndex.from_arrays([t["Teryt Gminy"].fillna(0).astype(int), t["Nr komisji"].astype(int)])
    both = a.index.intersection(b.index)
    facts = {"polls_round1": len(a), "polls_round2": len(b), "matched": len(both), "unmatched_share": round(1 - len(both) / max(len(a), len(b)), 4)}
    a, b = a.loc[both], b.loc[both]
    r1 = a.iloc[:, 32:45].rename(columns=lambda c: c.split()[0])
    r2 = b.iloc[:, 31:33].rename(columns=lambda c: c.split()[0])
    K, V, facts = two_rounds("pl2025", r1, r2, types(b["Typ obwodu"]), "Poland, president, 18 May and 1 June 2025, by commission",
                             [f"{t}|{n}" for t, n in both], facts)
    K.meta = b[["Gmina", "Nr komisji", "Teryt Gminy", "Typ obwodu"]].reset_index(drop=True)
    return K, V, facts


def load_pl2023(root, ref_csv):
    d = Path(root) / "pl-2023-sejm-senat"
    sj = zcsv(d / "wyniki_gl_na_listy_po_obwodach_sejm_csv.zip", "wyniki_gl_na_listy_po_obwodach_sejm_utf8.csv")
    sj.index = pd.MultiIndex.from_arrays([sj["TERYT Gminy"].fillna(0).astype(int), sj["Nr komisji"].astype(int)])
    parts = []
    with zipfile.ZipFile(d / "wyniki_gl_na_kandydatow_po_obwodach_senat_csv.zip") as z:
        for m in z.namelist():
            if not m.endswith(".csv"):
                continue
            k = int(m.split("okreg_")[1].split("_")[0])
            t = pd.read_csv(io.BytesIO(z.read(m)), sep=";", encoding="utf-8-sig")
            t.index = pd.MultiIndex.from_arrays([t["TERYT Gminy"].fillna(0).astype(int), t["Nr komisji"].astype(int)])
            c = t.iloc[:, 8:].rename(columns=lambda x: f"{k}|{x}")
            c["district"] = k
            parts.append(c)
    sn = pd.concat(parts)
    rf = pd.read_csv(ref_csv, sep=";", encoding="utf-8-sig", low_memory=False)
    rf.index = pd.MultiIndex.from_arrays([rf["TERYT Gminy"].fillna(0).astype(int), rf["Nr komisji"].astype(int)])
    both = sj.index.intersection(sn.index).intersection(rf.index)
    both = both[~both.duplicated()]
    facts = {"polls_sejm": len(sj), "polls_senate": len(sn), "polls_referendum": len(rf), "matched": len(both),
             "unmatched_share": round(1 - len(both) / max(len(sj), len(sn), len(rf)), 4)}
    sj, sn, rf = sj.loc[both], sn.loc[both], rf.loc[both]
    style = sn.pop("district").values.astype(object)
    Q = [f"Q{k}" for k in range(1, 5)]
    ref = [("first", q) for q in Q]
    contests = {"sejm": {"V": sj.iloc[:, 32:].values.astype(float), "opts": list(sj.columns[32:]), "test": True, "ref": "senate",
                         "srcs": {"plain": ("mean", [("shares", "senate")] + ref), "named": ("mix", [("shares", "senate")] + ref + [("extra", "takeup")])}},
                "senate": {"V": sn.values.astype(float), "opts": list(sn.columns), "test": True, "ref": "sejm",
                           "srcs": {"plain": ("mean", [("shares", "sejm")] + ref), "named": ("mix", [("shares", "sejm")] + ref + [("extra", "takeup")])}}}
    for k, q in enumerate(Q, 1):
        others = [("first", o) for o in Q if o != q]
        contests[q] = {"V": rf[[f"Sprawa {k} - Liczba głosów tak", f"Sprawa {k} - Liczba głosów nie"]].values.astype(float), "opts": ["tak", "nie"], "test": True,
                       "ref": "Q2" if q == "Q1" else "Q1",
                       "srcs": {"plain": ("mean", others), "named": ("mix", others + [("shares", "sejm"), ("shares", "senate"), ("extra", "takeup")])}}
    take = rf["Liczba osób, którym wydano karty do głosowania"].values / np.where(sj.iloc[:, 12].values > 0, sj.iloc[:, 12].values, np.nan)
    K = E.Kind("pl2023", len(both), style, style, contests, extra={"takeup": take.astype(float)},
               tested_on="Poland, 15 October 2023: Sejm, Senate and four referendum questions, by commission")
    K.ids = [f"{t}|{n}" for t, n in both]
    return K, {c: C["V"].copy() for c, C in contests.items()}, facts


def load_nl2023(root, *_):
    t = zcsv(Path(root) / "nl-2023-tweede-kamer" / "tk2023_csv.zip", "TK2023_Stemmen_Per_Lijst_Per_Stembureau.csv")
    w = t.pivot_table(index=["GemeenteCode", "StembureauCode"], columns="PartijNaam", values="AantalStemmen", aggfunc="sum")
    srcs = [("neither",)]
    contests = {"lists": {"V": w.values.astype(float), "opts": list(w.columns), "test": True,
                          "srcs": {"plain": ("mean", srcs), "named": ("mix", srcs), "extra": ("mix", srcs + [("muni",)])}}}
    muni = pd.factorize(w.index.get_level_values(0))[0]
    K = E.Kind("nl2023", len(w), np.full(len(w), "all", object), np.full(len(w), "all", object), contests, muni=muni,
               tested_on="Netherlands, Tweede Kamer, 22 November 2023, by polling station")
    K.ids = [f"{a}|{b}" for a, b in w.index]
    return K, {"lists": contests["lists"]["V"].copy()}, {"polls": len(w), "rows_in_file": len(t), "unmatched_share": 0.0}


def load_de2025(root, *_):
    t = zcsv(Path(root) / "de-2025-bundestag" / "btw25_wbz.zip", "btw25_wbz_ergebnisse.csv", skiprows=4, dtype=str)
    style = t["Wahlkreis"].values.astype(object)
    V = {}
    for c, tag in (("first_vote", " - Erststimmen"), ("second_vote", " - Zweitstimmen")):
        cols = [x for x in t.columns if x.endswith(tag) and not x.startswith(("Ungültige", "Gültige"))]
        M = t[cols].apply(pd.to_numeric, errors="coerce").fillna(0).values.astype(float)
        for s in pd.unique(style):       # a party with no votes in the whole constituency was not on the ballot there
            m = style == s
            M[np.ix_(m, M[m].sum(axis=0) == 0)] = np.nan
        V[c] = (M, [x[: -len(tag)] for x in cols])
    other = {"first_vote": "second_vote", "second_vote": "first_vote"}
    contests = {c: {"V": V[c][0], "opts": V[c][1], "test": True, "ref": other[c],
                    "srcs": {"plain": ("mean", [("shares", other[c])]), "named": ("mix", [("pair", other[c])])}} for c in V}
    K = E.Kind("de2025", len(t), style, style, contests, tested_on="Germany, Bundestag, 23 February 2025, first and second votes by polling district")
    K.ids = list(t["Wahlkreis"] + "|" + t["Gemeindename"].fillna("") + "|" + t["Wahlbezirk"].fillna(""))
    return K, {c: C["V"].copy() for c, C in contests.items()}, {"polls": len(t), "unmatched_share": 0.0}


LOAD = {"fr2022": load_fr2022, "pl2025": load_pl2025, "pl2023": load_pl2023, "nl2023": load_nl2023, "de2025": load_de2025}


def main():
    kind, root = sys.argv[1], sys.argv[2]
    far = 6.0
    for a in sys.argv[3:]:
        if a.startswith("--far="):
            far = float(a[6:])
    extra_arg = next((a for a in sys.argv[3:] if not a.startswith("--")), None)
    t0 = time.time()
    K, V, facts = LOAD[kind](root, extra_arg)
    tested = [c for c, C in K.contests.items() if C.get("test")]
    preds = [p for p in ("named", "plain", "extra") if p in K.contests[tested[0]]["srcs"]]
    out = {"kind": kind, "tested_on": K.tested_on, "threshold": far, "files": facts, "polls": K.n, "units_fitted": len(K.units),
           "main_options": {f"{c}": sorted({K.contests[c]["opts"][j] for (c2, s), js in K.main.items() if c2 == c for j in js})[:40] for c in tested}, "predictors": {}}
    base, forms = {}, {}
    groups = {"all": None}
    if len(tested) > 1:
        groups.update({c: [c] for c in tested if not c.startswith("Q")})
        if any(c.startswith("Q") for c in tested):
            groups["referendum"] = [c for c in tested if c.startswith("Q")]
    for p in preds:
        forms[p], cal = E.choose_forms(K, V, p, far)
        base[p] = E.run(K, V, p, far, forms[p])
        out["predictors"][p] = {"calibration": cal, "real": {g: E.describe(K, base[p], cs) for g, cs in groups.items()}}
        print(kind, p, "base", round(time.time() - t0), "s", {g: (d["marks"], d["scored"], d["share_can_be_seen"]) for g, d in out["predictors"][p]["real"].items()}, flush=True)
    for g, cs in groups.items():
        if g == "referendum":
            continue
        T = E.plant(K, V, base, preds, forms, far=far, only=cs)
        for p in preds:
            out["predictors"][p].setdefault("planted", {})[g] = T[p]
        print(kind, "planted", g, round(time.time() - t0), "s", {p: (T[p]["seen"], T[p]["catch_rate_seen"]) for p in preds}, flush=True)
    for p in preds:
        sims = []
        for seed in range(101, 121):
            R = E.simulate(K, V, base[p], p, forms[p], seed, far)
            sims.append({g: E.describe(K, R, cs) for g, cs in groups.items()})
        agg = {}
        for g in groups:
            agg[g] = {"far_pairs_per_10k_mean": round(float(np.mean([s[g]["far_pairs_per_10k"] for s in sims])), 3),
                      "far_pairs_mean": round(float(np.mean([s[g]["far_pairs"] for s in sims])), 2),
                      "tail_mean": {k: round(float(np.mean([s[g]["tail"][k] for s in sims])), 1) for k in sims[0][g]["tail"]}}
        out["predictors"][p]["made_up"] = agg
        print(kind, p, "made-up", round(time.time() - t0), "s", {g: a["far_pairs_per_10k_mean"] for g, a in agg.items()}, flush=True)
    if kind in ("fr2022", "pl2025"):      # a swap planted in the first round instead
        S = base["named"]["S"]
        pool = S[~S.far & S.seen]
        hit = tot = 0
        o = K.contests["round1"]["opts"]; pair = [o.index(x) for x in K.contests["round2"]["opts"]]
        for seed in range(1, 11):
            rng = np.random.default_rng(seed)
            pick = pool.iloc[rng.permutation(len(pool))[:300]]
            V2 = {c: v.copy() for c, v in V.items()}
            V2["round1"][np.ix_(pick.i.values, pair)] = V2["round1"][np.ix_(pick.i.values, pair[::-1])]
            R = E.run(K, V2, "named", far, forms["named"])
            f = R["S"][R["S"].far]
            hit += pick.i.isin(set(f.i)).sum(); tot += len(pick)
        out["planted_in_round1"] = {"plants": int(tot), "runoff_count_marked": int(hit), "rate": round(hit / tot, 4)}
    der = Path(root) / "_derived"; der.mkdir(exist_ok=True)
    for p in preds:
        S = base[p]["S"].copy()
        S["id"] = [K.ids[i] for i in S.i]
        S["optA"] = [K.contests[c]["opts"][a] for c, a in zip(S.c, S.A)]
        S["optB"] = [K.contests[c]["opts"][b] for c, b in zip(S.c, S.B)]
        S["event"] = [base[p]["events"].get((i, c)) == (a, b) for i, c, a, b in zip(S.i, S.c, S.A, S.B)]
        S[["id", "c", "optA", "optB", "a", "b", "n", "share", "pred", "sd", "z", "d", "zrev", "tot_ok", "seen", "far", "exfit", "event"]].to_csv(der / f"{kind}_{p}_far{far:g}.csv.gz", index=False)
    out["seconds"] = round(time.time() - t0)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / (f"{kind}.json" if far == 6 else f"{kind}_far{far:g}.json")).write_text(json.dumps(out, indent=1, default=float))
    print("done", kind, out["seconds"], "s")


if __name__ == "__main__":
    main()
