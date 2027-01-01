"""Follow-up B3 (PREREGISTRATION.md, 19 December 2026): EXPLORATORY. A fit made for Mexico's files after the fixed
test B was seen; not part of the fixed test and labelled so wherever its numbers appear.

In Mexico the polls (casillas) of one sección split the same voters by surname. So a poll's best second opinion is
its sibling polls. For each poll with at least one sibling this compares each candidate's share with the pooled share
at the siblings (first count only), and asks one more question of each pair of candidates: would exchanging their two
counts bring the poll into line with its siblings?

  python -I siblings.py <first-count arg> <official arg> <data root>       (both read by readers/mx_cand.py)
Reported as a curve: of the polls whose first count differs from the official count by 10 in 100 or more (and by 20
or more), the share caught when the check is allowed to mark 50, 100, 200, 500 polls in 10,000.

Corrected 19 December 2026 after an independent recheck: the first version divided by a spread of zero wherever the
siblings had no vote at all for a candidate, so one vote for an independent scored as far out of line as a score
can be. In 2018 every poll it marked was such a poll. Shares are now smoothed by half a vote an option."""
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE / "readers"))
import real                                                                                   # noqa: E402

ALLOW = (50, 100, 200, 500)


def main():
    aa, ab, root = sys.argv[1], sys.argv[2], sys.argv[3]
    rd = importlib.import_module("mx_cand")
    ta, tb = rd.read(root, aa), rd.read(root, ab)
    A = np.asarray(ta["contests"]["lists"]["V"], float); B = np.asarray(tb["contests"]["lists"]["V"], float)
    ib = {x: j for j, x in enumerate(map(str, tb["ids"]))}
    ids = list(map(str, ta["ids"])); sec = np.asarray(ta["muni"], object)
    full = np.isfinite(A).all(axis=1) & (np.nansum(A, axis=1) >= 25)                  # usable in the first count
    # sibling pool: the other usable polls of the same sección, first count only
    d = pd.DataFrame(A, columns=[f"a{j}" for j in range(A.shape[1])]); d["sec"] = sec; d["full"] = full
    g = d[d.full].groupby("sec")
    S = g[[c for c in d.columns if c.startswith("a")]].transform("sum").reindex(d.index)      # sección totals over usable polls
    n_sib = g["full"].transform("size").reindex(d.index) - 1
    sib = S.values - A                                                                # siblings' counts, leaving this poll out
    ok = full & (n_sib.values >= 1) & (np.nansum(sib, axis=1) >= 25)
    n = A.sum(axis=1); N = sib.sum(axis=1)
    p = (sib + 0.5) / (N[:, None] + 0.5 * A.shape[1])                                 # half a vote an option, so a candidate with no vote at the siblings is not "impossible"
    var = n[:, None] * p * (1 - p) * (1 + n[:, None] / N[:, None])                    # binomial spread of the poll plus that of its siblings
    z = (A - n[:, None] * p) / np.sqrt(np.maximum(var, 1e-9))
    spread = np.nanmedian(np.abs(z[ok])) / 0.6745                                     # how much wider than binomial real polls are (one number for the file)
    z = z / spread
    score = np.nanmax(np.abs(z), axis=1)

    def dist(X):                                                                      # distance of a row of counts from the siblings' shares
        return np.nansum(((X - n[:, None] * p) / np.sqrt(np.maximum(var, 1e-9)) / spread) ** 2, axis=1)
    base = dist(A); best = np.zeros(len(A)); k = A.shape[1]
    for j in range(k):
        for m in range(j + 1, k):
            X = A.copy(); X[:, [j, m]] = X[:, [m, j]]
            gain = base - dist(X)
            big = np.abs(A[:, j] - A[:, m]) >= 25                                     # as the fixed checks: an exchange of under 25 votes is not looked for
            best = np.maximum(best, np.where(big, gain, 0))
    rows = []
    for i, pid in enumerate(ids):
        j = ib.get(pid)
        if j is None or not full[i] or not np.isfinite(B[j]).all() or B[j].sum() < 25:
            continue
        s = float(np.abs(A[i] - B[j]).sum() / B[j].sum())
        rows.append({"i": i, "size": s, "kind": real.kind_of(A[i], B[j]), "has_sibling": bool(ok[i]), "score": float(score[i]) if ok[i] else np.nan,
                     "exchange_gain": float(best[i]) if ok[i] else np.nan})
    P = pd.DataFrame(rows); Q = P[P.has_sibling].copy()
    out = {"first_count": ta["name"], "official": tb["name"], "label": "EXPLORATORY: fitted for Mexico after the fixed test B was seen",
           "polls_counted": int(len(P)), "with_a_sibling": int(len(Q)), "spread_against_binomial": round(float(spread), 2),
           "polls_differing_10_or_more": int((P["size"] >= .10).sum()), "of_them_with_a_sibling": int((Q["size"] >= .10).sum()),
           "polls_differing_20_or_more": int((P["size"] >= .20).sum()), "of_them_with_a_sibling_20": int((Q["size"] >= .20).sum()), "curve": {}}
    for name, col in (("share unlike the siblings", "score"), ("an exchange would bring it into line", "exchange_gain")):
        out["curve"][name] = {}
        for a in ALLOW:
            cut = Q[col].quantile(1 - a / 1e4); M = Q[col] > cut
            out["curve"][name][f"allowed {a} in 10,000"] = {
                "marked": int(M.sum()),
                "caught, differ by 10 in 100 or more": round(float(M[Q["size"] >= .10].mean()), 4),
                "caught, differ by 20 in 100 or more": round(float(M[Q["size"] >= .20].mean()), 4),
                "caught, exchanged and 10 or more": [int(M[(Q.kind == "exchanged") & (Q["size"] >= .10)].sum()), int(((Q.kind == "exchanged") & (Q["size"] >= .10)).sum())],
                "caught, zero and 10 or more": [int(M[(Q.kind == "zero") & (Q["size"] >= .10)].sum()), int(((Q.kind == "zero") & (Q["size"] >= .10)).sum())],
                "of the marked, differ by 10 in 100 or more": round(float((Q["size"][M] >= .10).mean()), 4) if M.sum() else None,
                "of the marked, differ by 2 in 100 or more": round(float((Q["size"][M] >= .02).mean()), 4) if M.sum() else None,
                "of the marked, no difference at all": round(float((Q["size"][M] == 0).mean()), 4) if M.sum() else None}
    out["of_all_polls_with_a_sibling"] = {"differ by 10 in 100 or more": round(float((Q["size"] >= .10).mean()), 4), "differ by 2 in 100 or more": round(float((Q["size"] >= .02).mean()), 4),
                                         "no difference at all": round(float((Q["size"] == 0).mean()), 4)}
    dst = Path(root) / "_derived" / "real"; dst.mkdir(parents=True, exist_ok=True)
    (dst / f"siblings_{ta['name']}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
