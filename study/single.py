"""One contest alone: the Polish presidential run-off of 2025 scored WITHOUT its first round.
  python -I single.py <data root> <data root>/_derived/neighbours/pl2025_cases.json
(the cases file with the keys "swaps" and "part_moved", written by the neighbours study)

A single-seat election has no other contest on the ballot to check a count against. What is left:
  nb       the same count at the other commissions of the gmina (neighbours)
  last     the previous election at the same commission (Sejm, October 2023: list shares)
and, for the ballot total, the voters on the list: turnout against the neighbours' and against last time's.
The commissions whose ballots prosecutors opened (table of 6 August 2025) say which marks are right.
engine.py is used as it stands. Results go to <data root>/_derived/slips/single_pl2025.json.
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


Sl = load("slips"); St = Sl.St; E = Sl.E
FAR = 6.0
PREDS = ["nb", "last"]      # both together needs the commissions with no 2023 match fitted apart: not done


def main():
    root, cases_json = Path(sys.argv[1]), sys.argv[2]
    t0 = time.time()
    b = St.zcsv(root / "pl-2025-prezydent" / "protokoly_po_obwodach_w_drugiej_turze_csv.zip", "protokoly_po_obwodach_w_drugiej_turze_utf8.csv")
    b.index = pd.MultiIndex.from_arrays([b["Teryt Gminy"].fillna(0).astype(int), b["Nr komisji"].astype(int)])
    b = b[~b.index.duplicated()]
    sj = St.zcsv(root / "pl-2023-sejm-senat" / "wyniki_gl_na_listy_po_obwodach_sejm_csv.zip", "wyniki_gl_na_listy_po_obwodach_sejm_utf8.csv")
    sj.index = pd.MultiIndex.from_arrays([sj["TERYT Gminy"].fillna(0).astype(int), sj["Nr komisji"].astype(int)])
    sj = sj[~sj.index.duplicated()].reindex(b.index)
    n = len(b)
    reg25, reg23 = b.iloc[:, 10].values.astype(float), sj.iloc[:, 10].values.astype(float)
    lists = sj.iloc[:, 32:].values.astype(float)
    tot23 = np.nansum(lists, axis=1)
    # The same commission both times: it exists in 2023 under the same number, and its list of voters changed by
    # no more than 15% beyond the usual change.
    ratio = reg25 / np.where(reg23 > 0, reg23, np.nan)
    same = np.isfinite(ratio) & (np.abs(np.log(ratio / np.nanmedian(ratio))) <= np.log(1.15)) & (tot23 >= 25)
    nat = np.nansum(lists, axis=0) / np.nansum(lists)
    big = np.flatnonzero(nat >= 0.02)
    extra = {}
    for j in big:
        extra[f"l{j}"] = np.where(same, lists[:, j] / np.where(tot23 > 0, tot23, np.nan), np.nan)
    extra["turnout23"] = np.where(same, tot23 / np.where(reg23 > 0, reg23, np.nan), np.nan)
    last = [("extra", k) for k in extra if k != "turnout23"]
    V = {"runoff": np.nan_to_num(b.iloc[:, 31:33].values.astype(float))}
    reg25 = np.nan_to_num(reg25)
    valid = V["runoff"].sum(1)
    V["turnout"] = np.c_[valid, np.maximum(reg25 - valid, 0)]
    contests = {"runoff": {"V": V["runoff"], "opts": ["NAWROCKI", "TRZASKOWSKI"], "test": True,
                           "srcs": {"nb": ("mix", [("muni",)]), "last": ("mix", last), "last_nb": ("mix", last + [("muni",)])}},
                "turnout": {"V": V["turnout"], "opts": ["voted", "did not"], "test": True,
                            "srcs": {"nb": ("mix", [("muni",)]), "last": ("mix", [("extra", "turnout23")]), "last_nb": ("mix", [("extra", "turnout23"), ("muni",)])}}}
    muni = pd.factorize(b.index.get_level_values(0))[0]
    K = E.Kind("pl2025_single", n, np.full(n, "all", object), St.types(b["Typ obwodu"]), contests, extra=extra, muni=muni,
               tested_on="Poland, president, run-off of 1 June 2025, by commission, scored without the first round")
    out = {"tested_on": K.tested_on, "polls": n, "same_commission_as_2023": int(same.sum()), "predictors": {}}
    cases = json.loads(Path(cases_json).read_text())
    key = {(int(nr), int(a), int(c)): i for i, (nr, a, c) in enumerate(zip(b["Nr komisji"], V["runoff"][:, 0], V["runoff"][:, 1]))}
    truth = {"swap": [key.get((c["nr"], c["pn"], c["pt"])) for c in cases["swaps"]],
             "part moved": [key.get((c["nr"], c["pn"], c["pt"])) for c in cases["part_moved"]]}
    out["cases_found_in_file"] = {k: sum(i is not None for i in v) for k, v in truth.items()}
    for p in PREDS:
        forms, _ = E.choose_forms(K, V, p, FAR)
        R = E.run(K, V, p, FAR, forms, group=False)
        S = R["S"]
        far = {c: set(S.i[S.far & (S.c == c)]) for c in V}
        res = {"real_file": {c: {"scored": int((S.c == c).sum()), "marks": len(far[c]), "per_10k": round(1e4 * len(far[c]) / max((S.c == c).sum(), 1), 2),
                                 "swap_can_be_seen": round(float(S.seen[S.c == c].mean()), 4), "median_sd_points": round(100 * float(S.sd[S.c == c].median()), 2)} for c in V}}
        res["inspected_by_prosecutors"] = {k: {"cases": len(v), "marked": sum(i in far["runoff"] for i in v if i is not None)} for k, v in truth.items()}
        # planted: a swap, part of a pile moved, the sheet counted twice, half the ballots missing
        tally = {k: [0, 0] for k in ("swap", "part", "twice", "half missing")}
        more_than_voters = 0
        free = np.array([i for i in range(n) if i not in far["runoff"] and i not in far["turnout"] and valid[i] >= 25])
        for seed in range(1, 11):
            rng = np.random.default_rng(seed)
            V2 = {c: v.copy() for c, v in V.items()}
            pl = []
            for t, i in enumerate(rng.permutation(free)[:300]):
                kd = ("swap", "part", "twice", "half missing")[t % 4]
                v2 = Sl.mutate(kd, V["runoff"][i], [0, 1], rng)
                if v2 is None:
                    continue
                V2["runoff"][i] = v2
                V2["turnout"][i] = [v2.sum(), max(reg25[i] - v2.sum(), 0)]
                pl.append((int(i), kd, v2.sum() > reg25[i]))
            S2 = E.run(K, V2, p, FAR, forms, group=False)["S"]
            f2 = {c: set(S2.i[S2.far & (S2.c == c)]) for c in V}
            for i, kd, over in pl:
                tally[kd][0] += 1
                hit = (i in f2["runoff"]) or (i in f2["turnout"]) or over
                tally[kd][1] += hit
                more_than_voters += over and kd == "twice"
        res["planted"] = {k: {"planted": a, "marked": c, "rate": round(c / max(a, 1), 4)} for k, (a, c) in tally.items()}
        res["planted"]["twice"]["of_which_more_votes_than_voters"] = int(more_than_voters)
        out["predictors"][p] = res
        print(p, round(time.time() - t0), "s", json.dumps(res, default=float), flush=True)
    der = root / "_derived" / "slips"; der.mkdir(parents=True, exist_ok=True)
    (der / "single_pl2025.json").write_text(json.dumps(out, indent=1, default=float))
    print("done", round(time.time() - t0), "s", out["same_commission_as_2023"], "of", n, "matched to 2023;", out["cases_found_in_file"])


if __name__ == "__main__":
    main()
