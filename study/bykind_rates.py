"""Marked polls per 10,000 and planted mistakes caught, by kind of vote: the study's own figures beside the tool's.

    python study/bykind_rates.py <study data> <base-rates work folder>

The files: the 776 of group "unseen" in <data>/_derived/sweep/summary/files.csv.
Study: sum(polls_any) / sum(polls) x 10,000, with the gated race marks of <data>/_derived/races_gate/ in place of the
  ungated ones (polls_any - polls_before + polls_after); caught = sum over files of n_<mistake> x any_at_poll|<mistake>,
  over sum of n, with the gate's "after" for races files (races_gate/plants/<name>_plants_gate.csv).
Tool: the base-rate harness (tests/node/base_rates.js) on the same files, through the one results file: m_core (the first
  check, rows and totals: the three the study's "any" counts) and m_any (every check the page runs); planted the same way.
Prints one Markdown table.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

DATA, WORK = Path(sys.argv[1]), Path(sys.argv[2])
KINDS = [("lists", "Party lists"), ("two_votes", "Candidate + party vote"), ("mixed", "Races + questions"),
         ("races", "Plain candidate races"), ("rounds", "First round + run-off"), ("questions", "Referendums")]
MISTAKES = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"]
num = lambda x: float(x) if x not in ("", None) else 0.0

files = [r for r in csv.DictReader(open(DATA / "_derived/sweep/summary/files.csv")) if r["group"].startswith("unseen")]
gate = {r["name"]: r for r in csv.DictReader(open(DATA / "_derived/races_gate/summary_per_file.csv"))}


def gated_plants(name):
    f = DATA / "_derived/races_gate/plants" / f"{name}_plants_gate.csv"
    if not f.exists():
        return None
    out = defaultdict(lambda: [0, 0])
    for r in csv.DictReader(open(f)):
        out[r["mistake"]][0] += 1
        out[r["mistake"]][1] += r["after"] == "True"
    return out


acc = defaultdict(lambda: defaultdict(float))
missing = []
for r in files:
    k, name, polls = r["kind"], r["name"], num(r["polls"])
    any_ = num(r["polls_any"])
    if k == "races" and name in gate:
        any_ += num(gate[name]["polls_after"]) - num(gate[name]["polls_before"])
    gp = gated_plants(name) if k == "races" else None
    tool = WORK / "base_rates_files" / f"{name}.json"
    t = json.loads(tool.read_text()) if tool.exists() else None
    if t is None or not t.get("read"):
        missing.append((name, (t or {}).get("err", "no result")))
    for key in (k, "all"):
        a = acc[key]
        a["files"] += 1
        a["polls"] += polls
        a["s_any"] += any_
        for m in MISTAKES:
            if gp is not None and m in gp:
                a["s_n"] += gp[m][0]; a["s_hit"] += gp[m][1]
            elif num(r.get(f"n_{m}")):
                a["s_n"] += num(r[f"n_{m}"]); a["s_hit"] += num(r[f"n_{m}"]) * num(r[f"any_at_poll|{m}"])
        if t and t.get("read"):
            a["t_files"] += 1
            a["t_polls"] += polls
            a["t_core"] += t.get("m_core", 0)
            a["t_any"] += t.get("m_any", 0)
            for m, c in (t.get("planted") or {}).items():
                a["t_n"] += c["n"]; a["t_core_hit"] += c.get("core", 0); a["t_any_hit"] += c["any"]

pct = lambda a, b: f"{100 * a / b:.0f}" if b else "–"
per = lambda a, b: f"{1e4 * a / b:.1f}" if b else "–"
print("| Kind of vote | Files (read by the tool) | Polls | Marked per 10,000 polls: study | tool, same three checks | tool, every check |"
      " Planted mistakes caught, in 100: study | tool, same three checks | tool, every check |")
print("|---|---|---|---|---|---|---|---|---|")
for key, label in KINDS + [("all", "All")]:
    a = acc[key]
    print(f"| {label} | {int(a['files'])} ({int(a['t_files'])}) | {int(a['polls']):,} | {per(a['s_any'], a['polls'])} | {per(a['t_core'], a['t_polls'])} |"
          f" {per(a['t_any'], a['t_polls'])} | {pct(a['s_hit'], a['s_n'])} | {pct(a['t_core_hit'], a['t_n'])} | {pct(a['t_any_hit'], a['t_n'])} |")
if missing:
    print(f"\nNot read by the tool ({len(missing)}): " + "; ".join(f"{n} ({e[:80]})" for n, e in missing[:20]))
