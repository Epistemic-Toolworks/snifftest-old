"""Gather every sweep.py result into one table and print the across-file numbers fixed in PREREGISTRATION.md
("What will be reported": every file; per file and across files; development files beside unseen files).
  python -I sweep_summary.py <data root> [--md]
Writes <data root>/_derived/sweep/summary/files.csv (one line per file) and summary.json. Rates only; no poll is named."""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SLIPS = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"]
WORDS = {"swap": "two counts exchanged", "wrong row": "a count typed on the wrong row", "shift": "all counts moved down one row", "zero": "a zero where a count belongs",
         "digit": "a dropped or added digit", "part": "part of a pile left out", "half missing": "half the ballots missing from one contest", "twice": "a batch counted twice"}
CLASSES = {"dev": "development", "ref_tables": "referendum tables", "batch1": "unseen", "fetched": "unseen", "firstcount": "first counts",
           "wave2": "unseen, second wave", "wave2b": "unseen, second wave", "wave3": "unseen, third round", "wave4": "unseen, fourth round"}   # wave2b: a second table of a vote already in wave2 (other contests of the same ballot), in its own folder so neither result overwrites the other       # second wave: files fetched and read after the first report (19 Dec, afternoon); kept apart so the first wave's numbers stand


def load(root):
    rows = []
    for cls in CLASSES:
        for f in sorted(glob.glob(str(Path(root) / "_derived" / "sweep" / cls / "*.json"))):
            r = json.load(open(f))
            rf = r.get("real_file", {}); rp = r.get("real_file_polls", {}); pa = r.get("planted_all_contests", {})
            row = {"class": cls, "group": CLASSES[cls], "name": r["name"], "kind": r["kind"], "polls": r["polls"], "tested_on": r.get("tested_on", ""),
                   "shipped_check": (r.get("shipped_check") or "").split(":")[0].split(" (")[0],
                   "contests": len(r.get("shape", {}).get("contests", {})), "types": r.get("shape", {}).get("types_of_poll"), "styles": r.get("shape", {}).get("ballot_styles"),
                   "municipalities": r.get("shape", {}).get("municipalities"), "planted_per_run": r.get("planted_per_run"),
                   "shipped_stopped_on_planted": r.get("shipped_check_stopped_on_planted_files", 0)}
            for k in ("page", "named", "plain", "rows", "rows_strict", "rows_loose", "totals"):
                row[f"per10k_{k}"] = rf.get(k, {}).get("per_10k"); row[f"checked_{k}"] = rf.get(k, {}).get("checked")
            for k in ("shipped_check", "rows", "rows_strict", "totals", "new_checks", "new_checks_strict", "any", "any_strict"):
                row[f"polls_{k}"] = rp.get(k)
            for s in SLIPS:
                d = pa.get(s, {})
                row[f"n_{s}"] = d.get("planted")
                for k in ("pairs_at_poll", "new_at_poll", "new_strict_at_poll", "any_at_poll", "any_strict_at_poll"):
                    row[f"{k}|{s}"] = d.get(k)
            sp = r.get("new_marked_polls_elsewhere_per_run", {})
            for k in ("page", "named", "plain", "rows", "totals"):
                row[f"spill_{k}"] = sp.get(k)
            rows.append(row)
    return pd.DataFrame(rows)


def q(x):
    x = pd.to_numeric(pd.Series(x), errors="coerce").dropna()
    return None if not len(x) else (round(float(x.median()), 3), round(float(x.min()), 3), round(float(x.max()), 3), int(len(x)))


def main():
    root = Path(sys.argv[1]); F = load(root)
    out = root / "_derived" / "sweep" / "summary"; out.mkdir(parents=True, exist_ok=True)
    F.to_csv(out / "files.csv", index=False)
    F["reads"] = np.where(F.shipped_check.str.startswith("none") | (F.shipped_check == ""), "", "shipped ") + np.where(F.checked_rows.fillna(0) > 0, "rows ", "") + np.where(F.checked_totals.fillna(0) > 0, "totals", "")
    F["any10k"] = 1e4 * F.polls_any / F.polls; F["anystrict10k"] = 1e4 * F.polls_any_strict / F.polls; F["shipped10k"] = 1e4 * F.polls_shipped_check / F.polls
    S = {"files": int(len(F)), "polls": int(F.polls.sum()), "by_group_and_kind": {}, "catch": {}, "marks": {}, "read_by": {}}
    for (g, k), d in F.groupby(["group", "kind"]):
        S["by_group_and_kind"][f"{g} | {k}"] = {"files": int(len(d)), "polls": int(d.polls.sum())}
        S["read_by"][f"{g} | {k}"] = d.reads.str.strip().replace("", "no check").value_counts().to_dict()
        S["marks"][f"{g} | {k}"] = {"shipped check, polls marked per 10,000 (median, least, most, files)": q(d.shipped10k[d.reads.str.contains("shipped")]),
                                    "rows check": q(d.per10k_rows), "rows check, stricter rule": q(d.per10k_rows_strict), "total check": q(d.per10k_totals),
                                    "any check, polls per 10,000": q(d.any10k), "any check with the stricter rows rule": q(d.anystrict10k)}
        S["catch"][f"{g} | {k}"] = {s: {"shipped check alone": q(d[f"pairs_at_poll|{s}"]), "with the two new checks": q(d[f"any_at_poll|{s}"]),
                                        "with the two new checks, stricter rows rule": q(d[f"any_strict_at_poll|{s}"])} for s in SLIPS if d[f"n_{s}"].fillna(0).sum() > 0}
    # pooled over files: every planted mistake counts once
    S["pooled"] = {}
    for g, d in F.groupby("group"):
        S["pooled"][g] = {}
        for s in SLIPS:
            n = d[f"n_{s}"].fillna(0)
            if n.sum() == 0:
                continue
            w = lambda col: round(float((d[col].fillna(0) * n).sum() / n.sum()), 3)
            S["pooled"][g][s] = {"planted": int(n.sum()), "files": int((n > 0).sum()), "shipped check alone": w(f"pairs_at_poll|{s}"), "with the two new checks": w(f"any_at_poll|{s}"),
                                 "stricter rows rule": w(f"any_strict_at_poll|{s}")}
    S["no_check_reads"] = F[F.reads.str.strip() == ""][["class", "name", "kind", "polls", "contests"]].to_dict("records")
    S["shipped_stopped"] = F[F.shipped_stopped_on_planted.fillna(0) > 0][["class", "name", "shipped_stopped_on_planted"]].to_dict("records")
    (out / "summary.json").write_text(json.dumps(S, indent=1, ensure_ascii=False))
    print(json.dumps({k: S[k] for k in ("files", "polls", "by_group_and_kind", "pooled")}, indent=1, ensure_ascii=False))
    if "--md" in sys.argv:
        print(F.sort_values(["group", "kind", "polls"], ascending=[True, True, False])[["class", "name", "kind", "polls", "reads", "shipped10k", "per10k_rows", "per10k_totals", "any10k"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
