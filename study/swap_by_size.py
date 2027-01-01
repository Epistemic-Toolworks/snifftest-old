import sys, pandas as pd, numpy as np
from pathlib import Path
root = Path(sys.argv[1]); F = pd.read_csv(root / "_derived/sweep/summary/files.csv"); U = F[F.group.str.startswith("unseen")]
P = []
for c, n, k in zip(U["class"], U["name"], U["kind"]):
    f = root / "_derived/sweep" / c / f"{n}_plants.csv.gz"
    if f.exists():
        d = pd.read_csv(f, usecols=["mistake", "ballots", "size", "pairs_at_poll", "any_at_poll"]); d = d[d.mistake.isin(["swap", "part"])]; d["kind"] = k; P.append(d)
P = pd.concat(P); P["moved"] = P["size"] * P.ballots
print("files", len(U), "| swaps", int((P.mistake == "swap").sum()), "| part", int((P.mistake == "part").sum()))
def tab(d, col, bins, labels, title):
    d = d.assign(b=pd.cut(d[col], bins, labels=labels, right=False))
    g = d.groupby("b", observed=True).agg(planted=("any_at_poll", "size"), today=("pairs_at_poll", "mean"), allchecks=("any_at_poll", "mean"))
    g["share_of_all"] = (100 * g.planted / len(d)).round(0); g["today"] = (100 * g.today).round(0); g["allchecks"] = (100 * g.allchecks).round(0); print(title); print(g.to_string())
for mk in ("swap", "part"):
    d = P[P.mistake == mk]
    print(f"\n===== {mk}: all {len(d):,}: today's {100*d.pairs_at_poll.mean():.0f}, all checks {100*d.any_at_poll.mean():.0f}; middle size {100*d['size'].median():.1f}% of the station's votes, middle votes moved {d.moved.median():.0f}")
    tab(d, "size", [0, .02, .05, .10, .20, .40, 9], ["under 2%", "2-5%", "5-10%", "10-20%", "20-40%", "40%+"], "by share of the station's valid votes that changed sides")
    tab(d, "moved", [0, 10, 25, 50, 100, 250, 1e9], ["under 10", "10-24", "25-49", "50-99", "100-249", "250+"], "by number of votes that changed sides")
    big = d[(d["size"] >= .20) & (d.moved >= 50)]
    print(f"big both ways (20%+ of the votes and 50+ votes): {len(big):,} = {100*len(big)/len(d):.0f} in 100 of all; today's {100*big.pairs_at_poll.mean():.0f}, all checks {100*big.any_at_poll.mean():.0f}")
    print("  the same, by kind of file:", {k: f"{len(x):,}: {100*x.any_at_poll.mean():.0f}" for k, x in big.groupby("kind")})
    big2 = d[(d["size"] >= .40) & (d.moved >= 100)]
    print(f"very big (40%+ and 100+ votes): {len(big2):,}; today's {100*big2.pairs_at_poll.mean():.0f}, all checks {100*big2.any_at_poll.mean():.0f}")
