"""Labelled examples for the JavaScript port of the side-by-side comparison (app/reconcile.js), made with reconcile_sov.py's own functions.
Edits nothing: it imports reconcile_sov.py and calls name_pair, name_seq, three and itself.

  python -I portdump_reconcile.py <data root> <out.json>

Two kinds of example, both in the file:
  real       every row of the study's stored output (<data root>/_derived/reconcile_sov/*.json) that has two rows of numbers: the pair of
             numbers and the name the study gave it. Each is also run through the functions here, and any row where the stored name and the
             name given now differ is counted in "stored_vs_now" (it should be 0).
  synthetic  rows made up with a fixed seed: no change, two figures exchanged, one figure changed or zeroed, several changed, a row moved one place,
             a column added or taken away, rows built from a tiny set of values (the case that tests difflib's tie-breaks), two figures nearly exchanged,
             and made-up blocks for `itself`.
No county names are written: the file holds numbers only, so it can sit in the repository."""
import importlib.util
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reconcile_sov", HERE / "reconcile_sov.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def seq_name(x, y):
    """What main() calls a contest row: name_seq, then "differs, not lined up" for a "not compared" row whose second row has numbers the first lacks."""
    k, diffs = R.name_seq(x, y)
    if k == "not compared" and not set(y) <= set(x):
        k = "differs, not lined up"
    return k, [list(d) for d in diffs]


def real(root):
    pair, seq, three, bad, seen = [], [], [], Counter(), Counter()
    for f in sorted((root / "_derived" / "reconcile_sov").glob("*.json")):
        d = json.loads(f.read_text())
        for r in d["rows"]:
            if r["kind"] == "in one document only":
                continue
            if "three" in r:                                                                 # a measure row: two figures (Yes, No)
                a, b = tuple(r["statement"]), tuple(r["supplement"])
                k = R.name_pair(a, b)
                seen[("pair", r["kind"])] += 1
                if k != r["kind"]:
                    bad["pair"] += 1
                pair.append({"a": list(a), "b": list(b), "kind": k, "stored": r["kind"], "election": d["election"]})
                if r["three"] != "not read":
                    p = r.get("districts_added")
                    w = R.three(a, b, None if p is None else tuple(p))
                    if w != r["three"]:
                        bad["three"] += 1
                    three.append({"s": list(a), "t": list(b), "p": p, "w": w, "stored": r["three"], "election": d["election"]})
            else:                                                                            # a contest row: every county number in order
                x, y = r["statement"], r["supplement"]
                k, diffs = seq_name(x, y)
                seen[("seq", r["kind"])] += 1
                if k != r["kind"]:
                    bad["seq"] += 1
                seq.append({"a": x, "b": y, "kind": k, "diffs": diffs, "stored": r["kind"], "election": d["election"]})
    return pair, seq, three, dict(bad), {f"{a}: {b}": n for (a, b), n in sorted(seen.items())}


def synthetic(rng):
    pair, seq, three, itself = [], [], [], []
    for _ in range(160):                                                                       # two answers of one question
        yes, no = rng.randint(0, 400000), rng.randint(0, 400000)
        a = (yes, no)
        how = rng.choice(["same", "exchanged", "one", "other", "both", "nearly", "nearly2", "equal"])
        if how == "same":
            b = a
        elif how == "exchanged":
            b = (no, yes)
        elif how == "one":
            b = (yes + rng.randint(1, 900), no) if rng.random() < 0.5 else (yes, max(0, no - rng.randint(1, 900)))
        elif how == "other":
            b = (yes, no + rng.randint(-50, 50))
        elif how == "both":
            b = (yes + rng.randint(1, 5000), no + rng.randint(1, 5000))
        elif how == "nearly":
            gap = abs(yes - no) or 1
            b = (no + rng.randint(-gap // 20, gap // 20), yes + rng.randint(-gap // 20, gap // 20))
        elif how == "nearly2":                                                                 # near the 10% / 50% cut-offs
            gap = max(abs(yes - no), 10)
            b = (no + int(gap * rng.choice([0.04, 0.05, 0.06, 0.1])), yes - int(gap * rng.choice([0.04, 0.05, 0.06, 0.1])))
        else:                                                                                  # a tie, for the "exchanged" test
            a = (yes, yes); b = (yes, yes + rng.choice([0, 1]))
        pair.append({"a": list(a), "b": list(b), "kind": R.name_pair(tuple(a), tuple(b))})
    for _ in range(420):                                                                       # a row of any length
        n = rng.choice([2, 3, 3, 4, 5, 6, 8, 12, 20])
        tiny = rng.random() < 0.4                                                              # few distinct values: repeats everywhere
        draw = (lambda: rng.randint(0, 3)) if tiny else (lambda: rng.randint(0, 90000))
        a = [draw() for _ in range(n)]
        b = list(a)
        how = rng.choice(["same", "swap", "change", "zero", "several", "shift", "shiftl", "add", "drop", "reverse", "shuffle", "write-in", "tail"])
        if how == "swap" and n >= 2:
            i, j = rng.sample(range(n), 2); b[i], b[j] = b[j], b[i]
        elif how == "change":
            i = rng.randrange(n); b[i] = b[i] + rng.randint(1, 30)
        elif how == "zero":
            i = rng.randrange(n); b[i] = 0
        elif how == "several":
            for i in rng.sample(range(n), min(n, rng.randint(2, 4))):
                b[i] = draw()
        elif how == "shift":
            b = [a[-1]] + a[:-1]
        elif how == "shiftl":
            b = a[1:] + [a[0]]
        elif how == "add":
            b.insert(rng.randint(0, n), draw())
        elif how == "drop" and n > 2:
            del b[rng.randrange(n)]
        elif how == "reverse":
            b = a[::-1]
        elif how == "shuffle":
            rng.shuffle(b)
        elif how == "write-in":                                                                # an extra column at the end, and one figure changed
            b = b + [draw()]
            b[rng.randrange(n)] = draw()
        elif how == "tail":
            b = b[: max(1, n // 2)] + [draw() for _ in range(rng.randint(0, 3))]
        k, diffs = seq_name(a, b)
        seq.append({"a": a, "b": b, "kind": k, "diffs": diffs})
    for _ in range(120):                                                                       # three readings of one figure (rows of 2 figures, or 1)
        n = rng.choice([1, 2, 2, 3])
        s = tuple(rng.randint(0, 99999) for _ in range(n)); t, p = s, s
        how = rng.choice(["all", "s", "t", "p", "all3", "nop"])
        if how == "s":
            s = tuple(x + 1 for x in s)
        elif how == "t":
            t = tuple(x + 1 for x in t)
        elif how == "p":
            p = tuple(x + 1 for x in p)
        elif how == "all3":
            s, t, p = tuple(x + 1 for x in s), tuple(x + 2 for x in t), p
        elif how == "nop":
            p = None
        three.append({"s": list(s), "t": list(t), "p": None if p is None else list(p), "w": R.three(s, t, p)})
    for _ in range(160):                                                                       # what the rest of a block says
        n = rng.choice([1, 2, 2, 3])
        v = lambda: [rng.randint(0, 40) for _ in range(n)]
        blk = {"unapp": v() if rng.random() < 0.7 else [0] * n, "multi": v() if rng.random() < 0.6 else [0] * n,
               "dist": None if rng.random() < 0.15 else v(), "other": []}
        for _ in range(rng.choice([0, 0, 1, 2])):
            o = v()
            if rng.random() < 0.3:
                o = [None] + o + [None]
            blk["other"].append(o)
        pairs = []
        for j in rng.sample(range(n), rng.randint(1, n)):
            base = blk["dist"][j] if blk["dist"] is not None else rng.randint(0, 40)
            kind = rng.choice(["extra", "dist", "other", "none", "extra-u", "extra-m"])
            e = [blk["unapp"][j] + blk["multi"][j], blk["unapp"][j], blk["multi"][j]]
            t_fig = rng.randint(0, 40)
            if kind == "extra":
                s_fig = t_fig + e[0]
            elif kind == "extra-u":
                s_fig = t_fig + e[1]
            elif kind == "extra-m":
                s_fig = t_fig + e[2]
            elif kind == "dist":
                s_fig = base
            elif kind == "other" and blk["other"]:
                o = rng.choice(blk["other"])
                s_fig = o[j] if o[j] is not None else rng.randint(0, 40)
            else:
                s_fig = rng.randint(0, 40)
            pairs.append([s_fig, t_fig, j])
        itself.append({"pairs": pairs, "blk": blk, "w": R.itself([tuple(x) for x in pairs], blk)})
    itself.append({"pairs": [[1, 2, 0]], "blk": None, "w": R.itself([(1, 2, 0)], None)})
    return pair, seq, three, itself


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    rp, rs, rt, bad, seen = real(root)
    sp, ss, st, si = synthetic(random.Random(1220))
    doc = {"note": "made by study/portdump_reconcile.py with reconcile_sov.py's own functions; numbers only", "stored_vs_now": bad, "real_seen": seen,
           "real": {"pair": rp, "seq": rs, "three": rt}, "synthetic": {"pair": sp, "seq": ss, "three": st, "itself": si}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, separators=(",", ":")))
    kinds = Counter(x["kind"] for x in rp + sp) + Counter(x["kind"] for x in rs + ss)
    print("real:", len(rp), "pairs,", len(rs), "rows,", len(rt), "threes | synthetic:", len(sp), len(ss), len(st), len(si), "| stored name != name now:", bad or 0)
    print(dict(kinds))
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
