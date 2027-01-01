"""The report's tables, from the one-line-per-file table sweep_summary.py writes.
  python -I sweep_tables.py <data root> [--group="unseen"] [--group="unseen, second wave"] [--both]
Reads <data root>/_derived/sweep/summary/files.csv (run sweep_summary.py first). For each group asked for (and, with
--both, for the named groups together) prints: files and rows by kind of file; planted mistakes caught in 100, pooled
over every planted mistake (today's check alone, and with the two new checks; over all files, and over the files
today's check can read); the same by kind of file; the spread across files; polling stations marked in the files as
published, in every 10,000. Nothing is decided here; no poll is named. The first report's tables for the group
"unseen" come out of this script unchanged, which is how it was checked."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SLIPS = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"]
WORDS = {"swap": "Two counts exchanged", "wrong row": "A count on the wrong candidate's line", "shift": "All counts moved down one line", "zero": "A zero where a count belongs",
         "digit": "A digit dropped or added", "part": "Part of one pile counted for the other side", "half missing": "Half the ballots missing from one contest", "twice": "A whole sheet counted twice"}
KIND = {"lists": "One contest, party lists or candidates", "questions": "Several questions on one ballot", "rounds": "Two rounds", "mixed": "Races and questions together",
        "races": "A different race in each district", "two_votes": "Two votes on one ballot"}


def pooled(d, col, slips=SLIPS):
    num = den = 0.0
    for s in slips:
        n = d[f"n_{s}"].fillna(0); num += float((d[f"{col}|{s}"].fillna(0) * n).sum()); den += float(n.sum())
    return None if den == 0 else 100 * num / den


def f0(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.0f}"


def tables(F, title):
    print(f"\n================ {title}: {len(F)} files, {int(F.polls.sum()):,} rows")
    reads = F.reads.fillna("").astype(str)
    R = F[reads.str.contains("shipped")]
    print("\n| Kind of file | Files | Rows |\n|---|---|---|")
    for k, d in sorted(F.groupby("kind"), key=lambda x: -len(x[1])):
        print(f"| {KIND.get(k, k)} | {len(d)} | {int(d.polls.sum()):,} |")
    print(f"\nfiles today's check reads: {len(R)} of {len(F)}; not read by it, by kind: {F[~reads.str.contains('shipped')].kind.value_counts().to_dict()}; read by no check: {int((reads.str.strip() == '').sum())} files, {int(F[reads.str.strip() == ''].polls.sum()):,} rows")
    print(f"\n| Planted mistake | All {len(F)} files: today's check | All {len(F)}: with the new checks | The {len(R)} files today's check reads: today's check | The {len(R)}: with the new checks | planted | files |\n|---|---|---|---|---|---|---|")
    for s in SLIPS:
        n = F[f"n_{s}"].fillna(0)
        print(f"| {WORDS[s]} | {f0(pooled(F, 'pairs_at_poll', [s]))} | **{f0(pooled(F, 'any_at_poll', [s]))}** | {f0(pooled(R, 'pairs_at_poll', [s]))} | **{f0(pooled(R, 'any_at_poll', [s]))}** | {int(n.sum()):,} | {int((n > 0).sum())} |")
    tot = sum(float(F[f"n_{s}"].fillna(0).sum()) for s in SLIPS)
    print(f"| All eight together | {f0(pooled(F, 'pairs_at_poll'))} | **{f0(pooled(F, 'any_at_poll'))}** | {f0(pooled(R, 'pairs_at_poll'))} | **{f0(pooled(R, 'any_at_poll'))}** | {int(tot):,} | |")
    print(f"stricter rows rule, all eight: {f0(pooled(F, 'any_strict_at_poll'))}")
    print("\n| Kind of file (files) | " + " | ".join(WORDS[s].split(" ")[0] + " " + WORDS[s].split(" ")[1] for s in SLIPS) + " |\n|---|" + "---|" * len(SLIPS))
    for k, d in sorted(F.groupby("kind"), key=lambda x: -len(x[1])):
        print(f"| {KIND.get(k, k)} ({len(d)}) | " + " | ".join(f0(pooled(d, "any_at_poll", [s])) for s in SLIPS) + " |")
    print("\n| Planted mistake | Middle file | A quarter of files at or below | Lowest file | files |\n|---|---|---|---|---|")
    for s in SLIPS:
        x = pd.to_numeric(F.loc[F[f"n_{s}"].fillna(0) > 0, f"any_at_poll|{s}"], errors="coerce").dropna() * 100
        if len(x):
            print(f"| {WORDS[s]} | {x.median():.0f} | {x.quantile(.25):.0f} | {x.min():.0f} | {len(x)} |")
    hm = pd.to_numeric(F.loc[F["n_half missing"].fillna(0) > 0, "any_at_poll|half missing"], errors="coerce").dropna()
    print(f"half missing: files at 80 in 100 or better {int((hm >= .8).sum())}, under 20 in 100 {int((hm < .2).sum())}, between {int(((hm >= .2) & (hm < .8)).sum())}")
    print("\n| Kind of file | Files | Middle file | Least | Most |\n|---|---|---|---|---|")
    any10k = 1e4 * F.polls_any / F.polls
    for k, d in sorted(F.groupby("kind"), key=lambda x: -len(x[1])):
        a = (1e4 * d.polls_any / d.polls).dropna()
        print(f"| {KIND.get(k, k)} | {len(d)} | {a.median():.0f} | {a.min():.0f} | {a.max():.0f} |")
    print(f"marked in every 10,000 rows, all files: any check {1e4 * F.polls_any.sum() / F.polls.sum():.0f}, today's check alone {1e4 * F.polls_shipped_check.fillna(0).sum() / F.polls.sum():.0f}, "
          f"any check with the stricter rows rule {1e4 * F.polls_any_strict.sum() / F.polls.sum():.0f}; in the {len(R)} files today's check reads: any {1e4 * R.polls_any.sum() / R.polls.sum():.0f}, today's {1e4 * R.polls_shipped_check.sum() / R.polls.sum():.0f}")
    print(f"middle file {any10k.median():.0f} in 10,000; three files in four at or below {any10k.quantile(.75):.0f}; highest {any10k.max():.0f}; files above 300: {int((any10k > 300).sum())}")


def main():
    root = Path(sys.argv[1]); F = pd.read_csv(root / "_derived" / "sweep" / "summary" / "files.csv")
    F["reads"] = np.where(F.shipped_check.fillna("").astype(str).str.startswith("none") | (F.shipped_check.fillna("") == ""), "", "shipped ") + np.where(F.checked_rows.fillna(0) > 0, "rows ", "") + np.where(F.checked_totals.fillna(0) > 0, "totals", "")
    groups = [a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--group=")] or sorted(F.group.unique())
    for g in groups:
        tables(F[F.group == g], g)
    if "--both" in sys.argv:
        tables(F[F.group.isin(groups)], " + ".join(groups))


if __name__ == "__main__":
    main()
