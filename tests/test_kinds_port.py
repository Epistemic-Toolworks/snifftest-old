"""The four other kinds of vote: app/kinds.js against study/engine.py, on the made-up files in tests/corpus.

Both are given the same polls, contests and sources (kinds.js writes them out), and each runs its whole check with both
predictors. They must put the same counts 6 or more standard deviations out, gather the same swaps, and agree on every
count's distance. Needs Node, numpy and pandas; skipped where one is missing.

    ../alberta-referendum-2026/.venv/bin/python -m unittest tests.test_kinds_port
"""
import importlib.util
import json
import shutil
import subprocess
import unittest
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    import numpy as np
    import pandas  # noqa: F401  (study/engine.py needs it)
    spec = importlib.util.spec_from_file_location("study_engine", ROOT / "study" / "engine.py")
    E = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(E)
except Exception:                                    # no numpy or pandas here
    E = None
FILES = ["kind_rounds.csv", "kind_two_votes.csv", "kind_lists.csv", "kind_contests.csv"]


def tup(x):
    return tuple(tuple(v) if isinstance(v, list) else v for v in x)


@unittest.skipUnless(E is not None and shutil.which("node"), "needs node, numpy and pandas")
class Port(unittest.TestCase):
    def one(self, name):
        js = json.loads(subprocess.run(["node", str(ROOT / "tests" / "node" / "kinds_dump.js"), str(ROOT / "tests" / "corpus" / name)], capture_output=True, text=True, check=True).stdout)
        S = js["spec"]
        contests = {}
        for c in S["order"]:
            C = S["contests"][c]
            contests[c] = {"V": np.array([np.nan if v is None else v for v in C["V"]], float).reshape(S["n"], C["m"]), "opts": C["opts"]}
            if C["test"]:
                contests[c].update(test=True, ref=C["ref"], srcs={p: (mode, [tuple(s) for s in srcs]) for p, (mode, srcs) in C["srcs"].items()})
        K = E.Kind(name, S["n"], np.array(S["style"], object), np.array(S["grp"], object), contests)
        for p in ("named", "plain"):
            V = {c: C["V"].copy() for c, C in contests.items()}
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")              # numpy's notes about empty rows, which the study's code expects
                forms, _ = E.choose_forms(K, V, p, 6.0)
                R = E.run(K, V, p, 6.0, forms)
            far = R["S"][R["S"].far]
            py_far = {(c, int(i), int(a), int(b)) for c, i, a, b in zip(far.c, far.i, far.A, far.B)}
            py_events = {(c, int(i), int(a), int(b)) for (i, c), (a, b) in R["events"].items()}
            self.assertEqual(forms, {k: v for k, v in js[p]["forms"].items()}, f"{name} {p}: spread forms")
            self.assertEqual({tup(x) for x in js[p]["far"]}, py_far, f"{name} {p}: the counts 6 or more standard deviations out")
            self.assertEqual({tup(x) for x in js[p]["events"]}, py_events, f"{name} {p}: the swaps")
            self.assertEqual(js[p]["marks"], R["marks"], f"{name} {p}: the number of marks")
            self.assertEqual(js[p]["scored"], len(R["S"]), f"{name} {p}: the number of counts scored")
            pz = {(c, int(i), int(a), int(b)): float(z) for c, i, a, b, z in zip(R["S"].c, R["S"].i, R["S"].A, R["S"].B, R["S"].z)}
            worst = max(abs(z - pz[(c, i, a, b)]) for c, i, a, b, z in js[p]["z"])
            self.assertLess(worst, 1e-5, f"{name} {p}: a count's distance differs by {worst}")
        self.assertGreater(len(js["named"]["far"]) + len(js["plain"]["far"]), 0, f"{name}: nothing was marked, so nothing was compared")


for _name in FILES:
    setattr(Port, "test_" + _name.split(".")[0], lambda self, n=_name: self.one(n))

if __name__ == "__main__":
    unittest.main()
