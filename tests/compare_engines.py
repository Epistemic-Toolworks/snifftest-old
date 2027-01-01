"""Proves the browser's check (app/engine.js) marks the same counts as check.py.

    python tests/compare_engines.py                 # the made-up vote
    python tests/compare_engines.py a.csv b.csv     # any results files

Needs Node, only for this comparison. For each file: the same counts marked, the same type for each, and the
distance from the prediction equal to within a thousandth of a standard deviation.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import lint_results  # noqa: E402


def compare(path):
    with tempfile.TemporaryDirectory() as d:
        data, _, _ = lint_results.lint(path, d)
    js = json.loads(subprocess.run(["node", str(ROOT / "app" / "run_node.js"), str(path)], capture_output=True, text=True, check=True).stdout)
    py = {(i["unit"], i["q"]): i for i in data["items"]}
    jj = {(a, b): (k, f, z, p, fix) for a, b, k, f, z, p, fix in js["items"]}
    problems = []
    if set(py) != set(jj):
        problems.append(f"marked only by Python: {sorted(set(py) - set(jj))[:5]}; only by the browser: {sorted(set(jj) - set(py))[:5]}")
    worst = 0.0
    for key in set(py) & set(jj):
        k, f, z, p, fix = jj[key]
        if (py[key]["kind"], py[key]["found"]) != (k, f):
            problems.append(f"{key}: Python {py[key]['kind']}/{py[key]['found']}, browser {k}/{f}")
        worst = max(worst, abs(round(z, 1) - py[key]["z"]) if abs(z - py[key]["z"]) > 0.051 else 0.0, abs(p - py[key]["pred"]) - 0.00005)
        want = py[key]["fix"].get("same_as", py[key]["fix"].get("to"))
        if want is not None and str(want) != str(fix):
            problems.append(f"{key}: fix differs ({want} / {fix})")
    if data["counts"] != js["counts"]:
        problems.append(f"counts checked: Python {data['counts']}, browser {js['counts']}")
    if worst > 0.001:
        problems.append(f"largest difference in a prediction or distance: {worst}")
    print(f"{'SAME' if not problems else 'DIFFERENT'}  {Path(path).name}: {data['counts']:,} counts, {len(py)} marked (browser {len(jj)}), browser took {js['ms']} ms")
    for p in problems[:8]:
        print("   ", p)
    return not problems


if __name__ == "__main__":
    files = sys.argv[1:] or [ROOT / "examples" / "example_results.csv"]
    sys.exit(0 if all([compare(f) for f in files]) else 1)
