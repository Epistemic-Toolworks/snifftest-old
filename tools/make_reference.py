"""Writes app/reference.json: how often the same check marks a count on other published votes.

    python tools/make_reference.py path/to/baseline/out/results.json

The input is the table of scored votes kept with the Alberta 2026 analysis (it is not part of this repository). Only votes
with three or more questions are kept, because the page refuses anything smaller. The output holds rates and nothing else.

In that table a vote's "far" is its marked counts without the marks at polls where most of the poll is out of line (the analysis
writes it as the far counts that are not in such a poll), and "scored" is every count that was checked, those polls' counts included.
The page works its own rate out the same way (app/report.js), so the two are like with like.
"""
import json
import sys
from pathlib import Path

src = json.loads(Path(sys.argv[1]).read_text())
rates = sorted(round(1e4 * v["far"] / v["scored"], 2) for v in src["votes"].values() if v["questions"] >= 3 and v["scored"] > 0)
out = {"rule": src["rule"], "what": "marked counts in every 10,000, one number for each published vote with three or more questions", "events": len(rates), "per10k": rates}
(Path(__file__).resolve().parents[1] / "app" / "reference.json").write_text(json.dumps(out) + "\n")
print(len(rates), "votes; median", rates[len(rates) // 2], "max", rates[-1])
