"""The gated neighbour rule for candidate races (owner approved, 20 December 2026).

Where it applies: files of kind "races" (one contest per district, each district with its own candidates), read
by the rows check (slips.rows_check / slips.rows_marks). Nothing else changes: slips.py, study.py, engine.py,
sweep.py and check.py stay as frozen, and this file only imports them.

Why: in a candidate race the rows check asks "does this station vote like the other stations of its small area?".
Where a station is alone in its area (one station in its section), the "neighbours" are the whole district, so the
check mostly finds places that really vote differently (a reserve, a remote village, a stronghold) and not slips.
The audit (races-neighbour-audit.md) found 13,166 of the 18,450 flags in the 94 unseen race files in five Mexican
files, half of them on stations alone in their section.

The rule, the same for every station and every file:
  (a) A station is marked by the neighbour check only if at least one OTHER station lies in its own small area
      (the section or municipality the file's reader gives). A station alone in its area gets no neighbour mark.
  (b) Where an earlier result for the same station exists (PRIOR below), the station is marked only if it also
      breaks from that earlier result. We take how the station stood against its neighbours at the earlier election
      (votes it got over votes its neighbours implied, between 0 and 3) and scale today's expected votes by it, so
      a station that always votes differently is no longer a surprise. The station is kept only if, against that
      scaled expectation, its worst cell is still 3 spread units off (slips.NEAR) in the same direction.
      Where no earlier result exists (no earlier file, station not found, party column not on the earlier ballot,
      or the station expected under 10 votes then), (b) is not applied and (a) alone decides.
Which cell is tested: the station's most extreme marked cell (the largest distance, as the rows check measures it).

Candidate races remain the weakest case for the rows check: places differ, and most earlier results are missing.

Use: from races_gate import gated_marks, prior_table  (see RACES_GATE.md).
Command line:  python -I races_gate.py run <data root> <out folder> [--part=i/n]   and   ... plants <data root> <out folder> [--seeds=20]
"""
import sys
import re
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import sweep as W          # noqa: E402  (frozen; gives the readers' loader and the table builder)

S = W.S
if hasattr(pd.core.generic.NDFrame, "first"):      # pandas 2.x still has DataFrame.first(); one reader reads a column called "first" (gone in pandas 3)
    delattr(pd.core.generic.NDFrame, "first")
EDGES = S.EDGES

# Earlier results that exist in the data folder: file -> (its reader, the earlier file, the earlier file's reader).
# Mexico: the same casilla keeps its number (first nine characters of CLAVE_ACTA) from one election to the next.
PRIOR = {
    "mx-nat-2021-06-06": ("mx_leg", "mx-nat-2018-07-01-dip"),
    "mx-nat-2024-06-02-dip": ("mx_leg", "mx-nat-2021-06-06"),
    "mx-nat-2024-06-02-sen": ("mx_leg", "mx-nat-2021-06-06"),
}
_NORM = {"MOVIMIENTO CIUDADANO": "MC", "ENCUENTRO SOCIAL": "PES", "NUEVA ALIANZA": "NA"}


def _norm(o):
    return o if o.startswith("CAND") else "_".join(sorted(_NORM.get(x, x) for x in re.split(r"[_-]", o)))


def _key(i):
    return str(i)[:9]


def small_area_sizes(muni):
    """Stations in each station's own small area (itself included)."""
    s = pd.Series(muni)
    return s.map(s.value_counts()).values


def prior_table(root, reader, arg):
    """Read the earlier file and return {(station key, party column): (votes, expected votes)} for stations whose key
    is unique in that file."""
    rd = W.load("reader_" + reader, HERE / "readers" / f"{reader}.py")
    t = rd.read(root, arg)
    K, V, muni = W.build(t)
    R, _ = S.rows_check(K, V, muni)
    c0 = next(iter(t["contests"]))
    keys = pd.Series([_key(x) for x in K.ids])
    uniq = ~keys.duplicated(keep=False).values
    nm = [_norm(o) for o in t["contests"][c0]["opts"]]
    tab = {}
    for i, j, v, e in zip(R.i.values, R.j.values, R.v.values, R.e.values):
        if uniq[i]:
            tab[(keys[i], nm[j])] = (v, e)
    return tab


def main_cells(R, marks):
    """The most extreme marked cell of every marked station: DataFrame indexed by (i, c) with j, v, e, z."""
    X = R[R.set_index(["i", "c"]).index.isin(list(marks))]
    X = X[((X.z <= -S.FAR) & (X.e - X.v >= S.MIN_DIFF)) | ((X.z >= S.FAR) & (X.v - X.e >= S.MIN_DIFF))]
    X = X.assign(az=X.z.abs()).sort_values("az", ascending=False).drop_duplicates(["i", "c"])
    return X.set_index(["i", "c"])


def gated_marks(K, V, muni, opts, prior=None, ids=None):
    """-> (marks, parts). marks: the set of (station, contest) the gated rule marks. parts: counts for the record.
    opts: {contest: list of party columns}; prior: the table from prior_table() or None."""
    try:
        R, score = S.rows_check(K, V, muni)
    except ValueError:      # a file with under 200 rows in every band cannot be read by the rows check (as in sweep.py): no marks
        return set(), {"marked_before": 0, "lost_to_a_alone_in_area": 0, "lost_to_b_unchanged_on_its_own_earlier_result": 0, "kept_without_b_no_earlier_result": 0, "marked_after": 0}, set(), None, None
    S.LOW_MAX = 9e9
    ex, empty, _ = S.rows_marks(R, score)
    before = ex | empty
    size = small_area_sizes(muni)
    kept_a = {m for m in before if size[m[0]] >= 2}
    kept, dropped_b, untested = set(), 0, 0
    if prior is None:
        kept = set(kept_a)
        untested = len(kept_a)
    else:
        X = main_cells(R, kept_a)
        ids = ids if ids is not None else K.ids
        nm = {c: [_norm(o) for o in o_] for c, o_ in opts.items()}
        for (i, c), r in X.iterrows():
            p = prior.get((_key(ids[i]), nm[c][int(r.j)]))
            if p is None or p[1] < 10:
                kept.add((i, c)); untested += 1
                continue
            e2 = r.e * min(max(p[0] / p[1], 0.0), 3.0)
            z2 = float(score(c, np.array([r.v]), np.array([e2]))[0])
            if (r.z < 0 and z2 <= -S.NEAR) or (r.z > 0 and z2 >= S.NEAR):
                kept.add((i, c))
            else:
                dropped_b += 1
        # a marked station with no extreme cell on record (should not happen) stays under (a) alone
        kept |= {m for m in kept_a if m not in set(X.index)}
    parts = {"marked_before": len(before), "lost_to_a_alone_in_area": len(before) - len(kept_a),
             "lost_to_b_unchanged_on_its_own_earlier_result": dropped_b, "kept_without_b_no_earlier_result": untested,
             "marked_after": len(kept)}
    return kept, parts, before, R, score


def _opts(t):
    return {c: list(d["opts"]) for c, d in t["contests"].items()}


def races_files():
    F = pd.read_csv(HERE.parent.parent / "snifftest-study-data" / "_derived" / "sweep" / "summary" / "files.csv")
    R = F[(F.kind == "races") & F.group.astype(str).str.startswith("unseen")]
    SF = pd.read_csv(HERE / "sweep_files.csv").drop_duplicates("arg")[["class", "reader", "arg"]].rename(columns={"class": "sfclass", "reader": "sfreader"})
    m = R.merge(SF, left_on="name", right_on="arg", how="left")
    assert m["sfreader"].notna().all()
    return m


def run_one(root, row, out):
    name = row["name"]
    rd = W.load("reader_" + row["sfreader"], HERE / "readers" / f"{row['sfreader']}.py")
    t = rd.read(root, name)
    K, V, muni = W.build(t)
    prior = None
    if name in PRIOR:
        r2, a2 = PRIOR[name]
        prior = prior_table(root, r2, a2)
    marks, parts, before, R, score = gated_marks(K, V, muni, _opts(t), prior)
    size = small_area_sizes(muni)
    sb = {i for i, _ in before}; sa = {i for i, _ in marks}
    res = {"name": name, "class": row["sfclass"], "polls": int(K.n), "polls_before": len(sb), "polls_after": len(sa),
           "polls_alone_in_area": int((size == 1).sum()), "before_alone": int(sum(size[i] == 1 for i in sb)),
           "has_earlier_result": prior is not None, "parts": parts, "files_csv_polls_rows": int(row["polls_rows"])}
    (out / f"{name}.json").write_text(json.dumps(res))
    print(name, res["polls"], res["polls_before"], res["polls_after"], flush=True)


def run_plants(root, row, out, seeds):
    """The sweep's planted runs for one file, replayed with the same random draws; rows check before and after the gate."""
    name = row["name"]
    rd = W.load("reader_" + row["sfreader"], HERE / "readers" / f"{row['sfreader']}.py")
    t = rd.read(root, name)
    K, V0, muni = W.build(t)
    prior = None
    if name in PRIOR:
        r2, a2 = PRIOR[name]
        prior = prior_table(root, r2, a2)
    opts = _opts(t)
    csv = Path(root) / "_derived" / "sweep" / row["sfclass"] / f"{name}_plants.csv.gz"
    P0 = pd.read_csv(csv)
    _, _, before0, _, _ = gated_marks(K, V0, muni, opts, prior)
    R0, sc0 = S.rows_check(K, V0, muni); S.LOW_MAX = 9e9
    ex, empty, high = S.rows_marks(R0, sc0)
    marked0 = {i for i, _ in ex | empty | high}
    T0 = W.E.totals(K, V0)
    labels = sorted({S.label(c) for c in V0})
    free = np.array([i for i in range(K.n) if i not in marked0])
    k = int(min(300, max(16, 0.01 * K.n)))
    size = small_area_sizes(muni)
    rows = []
    for seed in range(1, seeds + 1):
        rng = np.random.default_rng(seed)
        V = {c: v.copy() for c, v in V0.items()}
        planted = []
        for tt, i in enumerate(rng.permutation(free)[: 3 * k]):
            if len(planted) >= k:
                break
            lab = labels[int(rng.integers(len(labels)))]
            cs = [c for c in V0 if S.label(c) == lab and T0[c][i] >= W.MIN_N]
            if not cs:
                continue
            c = cs[int(rng.integers(len(cs)))]
            main_ = K.main[c, K.style[i]]
            kinds = S.KINDS if V0[c].shape[1] > 2 else [x for x in S.KINDS if x not in ("wrong row", "shift")]
            for a in range(len(kinds)):
                kd = kinds[(tt + a) % len(kinds)]
                v2 = S.mutate(kd, V0[c][i], main_, rng)
                if v2 is not None:
                    break
            else:
                continue
            V[c][i] = v2
            planted.append((seed, int(i), c, kd))
        marks, parts, bef, _, _ = gated_marks(K, V, muni, opts, prior)
        for s_, i, c, kd in planted:
            rows.append({"seed": s_, "i": i, "contest": c, "mistake": kd, "before": (i, c) in bef, "after": (i, c) in marks, "alone": bool(size[i] == 1)})
    P = pd.DataFrame(rows)
    # check the replay against the stored planted runs
    a = set(zip(P.seed, P.i, P.mistake)); b = set(zip(P0.seed, P0.i, P0.mistake))
    P.to_csv(out / f"{name}_plants_gate.csv", index=False)
    print(name, "planted", len(P), "replay matches stored", len(a & b), "of", len(b), "before", round(P.before.mean(), 4), "after", round(P.after.mean(), 4), flush=True)


def stored_plants(root, row, out):
    """Files with no earlier result: the stored planted runs of the sweep, with only rule (a) applied (it depends on the
    area's size alone, so replaying the draws would give the same answer)."""
    name = row["name"]
    rd = W.load("reader_" + row["sfreader"], HERE / "readers" / f"{row['sfreader']}.py")
    t = rd.read(root, name)
    K, V, muni = W.build(t)
    size = pd.Series(small_area_sizes(muni), index=[str(x) for x in K.ids])
    P = pd.read_csv(Path(root) / "_derived" / "sweep" / row["sfclass"] / f"{name}_plants.csv.gz", dtype={"id": str})
    if not len(P):
        return
    P["before"] = P["rows"].astype(bool); P["after"] = P.before & (P["id"].map(size).values >= 2)
    P[["seed", "id", "contest", "mistake", "before", "after"]].to_csv(out / f"{name}_plants_gate.csv", index=False)
    print(name, "planted", len(P), "before", round(P.before.mean(), 4), "after", round(P.after.mean(), 4), flush=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    mode, root, out = args[0], Path(args[1]), Path(args[2]); out.mkdir(parents=True, exist_ok=True)
    files = races_files()
    if "--part" in opt:
        i, n = map(int, str(opt["--part"]).split("/")); files = files.iloc[i::n]
    if "--only" in opt:
        keep = str(opt["--only"]).split(","); files = files[files.name.isin(keep)]
    for _, row in files.iterrows():
        try:
            if mode == "run":
                run_one(root, row, out)
            elif mode == "plants" and row["name"] in PRIOR:
                run_plants(root, row, out, int(opt.get("--seeds", 20)))
            elif mode == "plants":
                stored_plants(root, row, out)
            elif mode == "plants_never":
                run_plants(root, row, out, int(opt.get("--seeds", 20)))
        except Exception as e:      # recorded, never hidden
            print("FAILED", row["name"], type(e).__name__, str(e)[:200], flush=True)


if __name__ == "__main__":
    main()
