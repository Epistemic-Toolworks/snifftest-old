"""The report: one HTML file that shows what the check found.

It has three parts: the marked counts by type, a chart of every count against its prediction, and one card for each
marked count. The file carries its own data, styles and script. It loads nothing from the internet.
"""
import html
import json
from pathlib import Path

import numpy as np

# [short label, what it means], in the order the check tries them.
KINDS = {
    "swapped": ["Looks swapped", "Far from its prediction as published, and close to it with the two numbers the other way round."],
    "one_digit": ["One digit would bring it into line", "Changing, adding or dropping one digit of one number brings both the share and the number of valid ballots back in line."],
    "between_areas": ["Mixed between voting areas", "The other voting areas counted at the same place are off the other way, by about as much."],
    "total_off": ["Number of valid ballots is off", "The valid ballots on this question differ sharply from the poll's other questions."],
    "same_numbers": ["Same two numbers as another question", "Identical to the same poll's two numbers on another question."],
    "unexplained": ["No simple pattern", "Far from its prediction, with the usual number of valid ballots and none of the patterns above."],
    "row": ["Most of the poll is out of line", "More than half of this poll's answers are marked, so the check cannot say which of them are wrong."],
}
GRID = 80  # the chart draws ordinary counts as a grid of this many squares each way


def _mad(v):
    v = np.asarray(v, float)
    return float(1.4826 * np.median(np.abs(v - np.median(v)))) if len(v) else float("nan")


def fit_of(L):
    """How much the file gives the check to work with: how far polls sit from one another on a question, and how far
    they sit from their predictions. Both in points, averaged over the questions."""
    spread = float(np.mean([_mad(g.share) for _, g in L.groupby("q")]))
    miss = float(np.mean([_mad(g.share - g.pred) for _, g in L.groupby("q")]))
    return {"spread": round(100 * spread, 1), "miss": round(100 * miss, 1), "ratio": round(spread / miss, 2) if miss > 0 else None}


def build(u, L, far, facts, title, source_name, labels, when):
    """Everything the page shows, as one plain structure."""
    names = u.drop_duplicates("unit").set_index("unit").unit_name.to_dict() if "unit_name" in u else {}
    per_unit = {k: g for k, g in u.groupby("unit")}
    scored = L.set_index(["unit", "q"])
    far = far.assign(az=far.z.abs()).sort_values("az", ascending=False)
    items = []
    for r in far.itertuples():
        rows = []
        for x in per_unit[r.unit].sort_values("q").itertuples():
            key = (r.unit, x.q)
            pred = float(scored.loc[key, "pred"]) if key in scored.index else None
            is_far = bool(scored.loc[key, "far"]) if key in scored.index else False
            a, b = (None if x.opt1 != x.opt1 else int(x.opt1)), (None if x.opt2 != x.opt2 else int(x.opt2))
            rows.append([str(x.q), a, b, None if pred is None else round(pred, 4), int(is_far)])
        fix = dict(r.fix)
        if "same_as" in fix:
            fix["same_as"] = str(fix["same_as"])
        items.append({"unit": str(r.unit), "name": str(names.get(r.unit, r.unit)), "q": str(r.q), "a": int(r.o1), "b": int(r.o2),
                      "share": round(float(r.share), 4), "pred": round(float(r.pred), 4), "z": round(float(r.az), 1),
                      "kind": "row" if r.row else r.kind, "found": r.kind, "fix": fix, "rows": rows})
    kinds = {k: sum(i["kind"] == k for i in items) for k in KINDS}
    ordinary = L[~L.far]
    ix = np.clip((ordinary.pred.values * GRID).astype(int), 0, GRID - 1)
    iy = np.clip((ordinary.share.values * GRID).astype(int), 0, GRID - 1)
    cells, counts = np.unique(ix * GRID + iy, return_counts=True)
    return {"title": title, "file": source_name, "when": when, "labels": list(labels),
            "counts": int(len(L)), "polls": int(L.unit.nunique()), "questions": [str(q) for q in facts["questions"]],
            "anomalies": len(items), "kinds": kinds, "row_polls": int(facts["row_units"]), "not_checked": int(facts["not_scorable"]),
            "fit": fit_of(L), "grid": {"n": GRID, "cells": [[int(c // GRID), int(c % GRID), int(k)] for c, k in zip(cells, counts)]},
            "items": items, "kind_words": KINDS, "rule": {"far": 6, "near": 3, "min_valid": 25}}


def write(data, path):
    page = (Path(__file__).with_name("report_template.html")).read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = page.replace("__TITLE__", html.escape(data["title"])).replace("/*__DATA__*/null", blob)
    Path(path).write_text(page, encoding="utf-8")
