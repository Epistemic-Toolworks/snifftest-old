"""The total check, given two columns it never had: the people who voted and the people registered.
Exploratory; not part of the fixed test; changes no frozen file. The rule and its test were written into
<data root>/PREREGISTRATION.md (19 December 2026, 15:36) before it was run.

  python -I turnout.py columns <reader> <data root> [reader arg]       what a reader hands over, and whether it looks right
  python -I turnout.py one     <reader> <data root> [reader arg] --stored=<folder of the file's stored score> [--out=<folder>]
  python -I turnout.py sweep   <data root> [--jobs=5] [--only=wave4,...]
  python -I turnout.py summary <data root>

Why: a file that is one contest gives the total check nothing to set the total against, so a sheet counted twice or
half missing passes; a file that is one yes/no question is read by no check at all. Many such files also give, at
each polling station, the registered voters and the voters. A reader hands them over beside its table:
  "turnout": {"registered": [...], "voters": [...]}                      (one pair for every contest of the table)
  "turnout": {<contest>: {"registered": [...], "voters": [...]}, ...}    (only the contests named)
Either figure may be left out. The votes are set against the voters; where a file gives no voters, against the
registered (reported apart). A file where more than GATE of the stations have more votes than that figure is left
out of the tables and listed: the column is not what the rule assumes (extension recorded 19 December, 15:47).
Second version, recorded 16:29 the same day after the first run (--variant=noreg0, output in _derived/turnout_noreg0/): a registered
figure of 0 is read as "no list of its own" and not compared. The first version stays the main one.

Marks, at a polling station, for a contest:
  cannot be    more valid votes than voters, or more voters than registered, by any amount
  votes far    valid votes against voters, by the frozen total check's own rule and cut-offs (slips.totals_check: usual
               ratio = the median in the poll's type, types under 100 polls pooled; robust spread of the log ratio,
               floor 0.005; marked at 6 spreads AND a third of the expected count AND 25 votes; 25 or more voters)
  voters far   voters against registered, same rule
  one alternative of "votes far": usual ratio = the median of the poll's own race (ballot style) where the race has
  RACE_MIN or more read polls. A poll where the contest is not on the ballot is not read (the frozen check counts it as 0).

Test: the frozen sweep's own planted mistakes, replayed here (sweep.main's loop, same seeds; the replay must equal the
stored list of plants or the run stops). A planted mistake is caught by the new check when its station gets "cannot be"
or "votes far" on votes and had neither in the file as published. A mark means "check this station"; it accuses no one.
Lists that name polls are written under <data root>/_derived/turnout/, outside the repository."""
import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RACE_MIN = 10
GATE = 0.05
FOLDER = "turnout"
ZERO_REG_NOT_GIVEN = False
CLASSES = {"batch1": "unseen", "fetched": "unseen", "wave2": "unseen, second wave", "wave2b": "unseen, second wave", "wave3": "unseen, third round", "wave4": "unseen, fourth round"}
VOTE_MARKS = ("cannot_votes", "votes_far", "votes_far_race")
PRIMARY = ("cannot_votes", "cannot_voters", "votes_far", "voters_far")
SLIPS = ["swap", "wrong row", "shift", "zero", "digit", "part", "half missing", "twice"]
WORDS = {"swap": "Two counts exchanged", "wrong row": "A count on the wrong candidate's line", "shift": "All counts moved down one line", "zero": "A zero where a count belongs",
         "digit": "A digit dropped or added", "part": "Part of one pile counted for the other side", "half missing": "Half the ballots missing from one contest", "twice": "A whole sheet counted twice"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m; spec.loader.exec_module(m)
    return m


def against(T, ref, grp, S, E, style=None):
    """slips.totals_check's rule with the reference handed in as a column. -> DataFrame i, T, ref, want, z, far."""
    T, ref = np.asarray(T, float), np.asarray(ref, float)
    ok = np.isfinite(T) & np.isfinite(ref) & (ref >= S.MIN_N)
    g = pd.Series(np.asarray(grp, object)[ok]).astype(str); size = g.map(g.value_counts()).values
    g = np.where(size >= 100, g.values, "small groups")
    lr = pd.Series(np.log((T[ok] + 1) / (ref[ok] + 1)))
    centre = lr.groupby(g).transform("median").values
    if style is not None:
        s = pd.Series(np.asarray(style, object)[ok]).astype(str)
        centre = np.where(s.map(s.value_counts()).values >= RACE_MIN, lr.groupby(s.values).transform("median").values, centre)
    r = lr.values - centre
    sd = pd.Series(r).groupby(g).transform(lambda x: max(E.mad(x.values), 0.005)).values
    want = np.exp(centre) * (ref[ok] + 1) - 1
    d = pd.DataFrame({"i": np.flatnonzero(ok), "T": T[ok], "ref": ref[ok], "want": want, "z": r / sd})
    d["far"] = (d.z.abs() >= S.FAR) & ((d["T"] - d.want).abs() >= np.maximum(S.MIN_DIFF, S.TOL * d.want))
    return d


def handed(t, K, V0):
    """The reader's two columns, per contest -> {contest: {"registered", "voters", "ref", "ref_name"}}, or None."""
    tn = t.get("turnout")
    if not tn:
        return None
    if "voters" in tn or "registered" in tn:
        tn = {c: tn for c in V0}
    out = {}
    for c, d in tn.items():
        assert c in V0, f"turnout names a contest the table does not have: {c}"
        a = {k: (np.asarray(d[k], float) if d.get(k) is not None else np.full(K.n, np.nan)) for k in ("registered", "voters")}
        assert len(a["voters"]) == K.n == len(a["registered"]), "the columns are not as long as ids"
        if ZERO_REG_NOT_GIVEN:
            a["registered"] = np.where(a["registered"] == 0, np.nan, a["registered"])
        if np.isfinite(a["voters"]).any() or np.isfinite(a["registered"]).any():
            a["ref_name"] = "voters" if np.isfinite(a["voters"]).any() else "registered"; a["ref"] = a[a["ref_name"]]; out[c] = a
    return out or None


def fingerprint(t):
    h = hashlib.sha256()
    for k in ("ids", "muni", "grp", "style"):
        h.update("\x1f".join(str(x) for x in t[k]).encode())
    for c, d in t["contests"].items():
        h.update(str(c).encode()); h.update("\x1f".join(str(o) for o in d["opts"]).encode()); h.update(str(d.get("ref")).encode())
        h.update(np.ascontiguousarray(np.nan_to_num(np.asarray(d["V"], float), nan=-1.0)).tobytes())
    return h.hexdigest()[:16]


def columns(reader, root, arg):
    sw = load("sweep", HERE / "sweep.py"); S = sw.S
    t = load(f"reader_{reader}", HERE / "readers" / f"{reader}.py").read(root, arg)
    print("fingerprint", fingerprint(t), "| table", t["name"], "|", t["kind"], "|", len(t["ids"]), "rows")
    K, V0, _ = sw.build(t); tn = handed(t, K, V0)
    if not tn:
        print("no turnout key"); return
    q = lambda x: [round(float(v), 3) for v in np.nanquantile(x, [.05, .5, .95])]
    bad = []
    for c, d in tn.items():
        on = np.isfinite(V0[c]).any(axis=1); T = np.where(on, np.nansum(V0[c], axis=1), np.nan); vot, reg, ref, rn = d["voters"], d["registered"], d["ref"], d["ref_name"]
        ok = on & np.isfinite(ref) & (ref >= S.MIN_N); both = np.isfinite(vot) & np.isfinite(reg) & (reg > 0)
        print(f"contest {c}: on the ballot at {int(on.sum())} rows; voters given at {int(np.isfinite(vot).sum())}, registered at {int(np.isfinite(reg).sum())}; the votes are set against: {rn}; rows read (25 or more): {int(ok.sum())}")
        if not ok.any():
            bad.append(f"{c}: nothing read"); continue
        over = float((T[ok] > ref[ok]).mean()); m = float(np.nanmedian(T[ok] / ref[ok]))
        print(f"  sums where read: valid votes {np.nansum(T[ok]):,.0f}, {rn} {np.nansum(ref[ok]):,.0f}; valid / {rn} at the 5th, middle and 95th row: {q(T[ok] / ref[ok])}; rows with more votes than {rn}: {100 * over:.1f} in 100")
        if not ((0.5 if rn == "voters" else 0.1) <= m <= 1.0):
            bad.append(f"{c}: the middle ratio of valid votes to {rn} is {m:.2f}")
        elif over > GATE:
            bad.append(f"{c}: {100 * over:.0f} in 100 rows have more votes than {rn}")
        if both.any():
            o2 = float((vot[both] > reg[both]).mean()); m2 = float(np.nanmedian(vot[both] / reg[both]))
            print(f"  voters / registered at the 5th, middle and 95th row: {q(vot[both] / reg[both])}; rows with more voters than registered: {100 * o2:.1f} in 100")
            if o2 > GATE or not (0.05 <= m2 <= 1.0):
                bad.append(f"{c}: voters against registered do not fit (middle {m2:.2f}, {100 * o2:.0f} in 100 rows above)")
    print("LOOKS RIGHT" if not bad else "LOOKS WRONG: " + "; ".join(bad))


def marks(V, tn, K, S, E, votes_only=False):
    """-> {mark: set of (poll, contest)}, and one line per mark for the lists."""
    M = {k: set() for k in ("cannot_votes", "cannot_voters", "votes_far", "votes_far_race", "voters_far")}; lines = []
    for c, d in tn.items():
        on = np.isfinite(V[c]).any(axis=1); T = np.where(on, np.nansum(V[c], axis=1), np.nan); vot, reg, ref = d["voters"], d["registered"], d["ref"]
        for i in np.flatnonzero(on & np.isfinite(ref) & (T > ref)):
            M["cannot_votes"].add((int(i), c)); lines.append(("cannot_votes", int(i), c, T[i], vot[i], reg[i], np.nan, np.nan))
        for key, style in (("votes_far", None), ("votes_far_race", K.style)):
            a = against(T, ref, K.grp, S, E, style); a = a[a.far]
            M[key] |= {(int(i), c) for i in a.i}; lines += [(key, int(i), c, T[i], vot[i], reg[i], w, z) for i, w, z in zip(a.i, a.want, a.z)]
        if votes_only:
            continue
        for i in np.flatnonzero(np.isfinite(vot) & np.isfinite(reg) & (vot > reg)):
            M["cannot_voters"].add((int(i), c)); lines.append(("cannot_voters", int(i), c, T[i], vot[i], reg[i], np.nan, np.nan))
        a = against(vot, reg, K.grp, S, E); a = a[a.far]
        M["voters_far"] |= {(int(i), c) for i in a.i}; lines += [("voters_far", int(i), c, T[i], vot[i], reg[i], w, z) for i, w, z in zip(a.i, a.want, a.z)]
    return M, lines


def one(reader, root, arg, stored, out):
    t0 = time.time(); sw = load("sweep", HERE / "sweep.py"); S, E = sw.S, sw.E
    t = load(f"reader_{reader}", HERE / "readers" / f"{reader}.py").read(root, arg)
    K, V0, muni = sw.build(t); name, kind = t["name"], t["kind"]; tn = handed(t, K, V0)
    if not tn:
        print("no columns", name, flush=True); sys.exit(3)
    assert (stored / f"{name}.json").exists() and (stored / f"{name}_plants.csv.gz").exists(), "no stored score for this file"
    sj = json.loads((stored / f"{name}.json").read_text()); P0 = pd.read_csv(stored / f"{name}_plants.csv.gz")
    # ---- the file as published: the earlier checks' marks (as sweep.main), then the new marks
    pair_names, pair_run, _ = sw.pairs_for(K, V0, kind); check = sw.checker(K, muni, pair_names, pair_run)
    base, _ = check(V0)
    CH = tuple(pair_names) + ("rows", "totals"); FREE = tuple(pair_names) + ("rows", "rows_loose", "totals")
    marked0 = {i for key in FREE for i, _ in base[key]}; before = {i for key in CH for i, _ in base[key]}
    M0, lines = marks(V0, tn, K, S, E)
    pol = lambda keys: {i for key in keys for i, _ in M0[key]}
    read = set()
    for d in tn.values():
        read |= set(np.flatnonzero(np.isfinite(d["ref"]) & (d["ref"] >= S.MIN_N)).tolist())
    L = pd.DataFrame(lines, columns=["mark", "i", "contest", "valid_votes", "voters", "registered", "expected", "spreads"])
    ex = np.where(L.mark == "cannot_votes", L.valid_votes - L.voters, np.where(L.mark == "cannot_voters", L.voters - L.registered, np.nan))
    sizes = {m: {"1 or 2": int(((L.mark == m) & (ex <= 2)).sum()), "3 to 24": int(((L.mark == m) & (ex > 2) & (ex < 25)).sum()), "25 or more": int(((L.mark == m) & (ex >= 25)).sum())}
             for m in ("cannot_votes", "cannot_voters")}
    out.mkdir(parents=True, exist_ok=True)
    L.assign(id=[K.ids[i] for i in L.i], earlier_check_marks_it=[i in before for i in L.i]).to_csv(out / f"{name}_marks.csv", index=False)
    R = {"name": name, "kind": kind, "reader": reader, "polls": K.n, "polls_read": len(read), "contests_with_the_columns": list(tn), "class": stored.name,
         "reference": sorted({d["ref_name"] for d in tn.values()}), "share_more_votes_than_reference": len(pol(["cannot_votes"])) / max(len(read), 1),
         "published": {**{k: len(pol([k])) for k in M0}, "any": len(pol(PRIMARY)), "any_not_marked_before": len(pol(PRIMARY) - before),
                       "any_with_the_alternative": len(pol(("cannot_votes", "cannot_voters", "votes_far_race", "voters_far"))),
                       "marked_before_by_any_check": len(before), "cannot_be_by_size": sizes}}
    # ---- the planted mistakes: sweep.main's loop, replayed
    T0 = E.totals(K, V0); labels = sorted({S.label(c) for c in V0})
    free = np.array([i for i in range(K.n) if i not in marked0]); k = int(min(300, max(16, 0.01 * K.n))); rows = []
    for seed in range(1, sj["seeds"] + 1):
        rng = np.random.default_rng(seed); V = {c: v.copy() for c, v in V0.items()}; planted = []
        for tt, i in enumerate(rng.permutation(free)[: 3 * k]):
            if len(planted) >= k:
                break
            lab = labels[int(rng.integers(len(labels)))]
            cs = [c for c in V0 if S.label(c) == lab and T0[c][i] >= sw.MIN_N]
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
            V[c][i] = v2; planted.append((seed, int(i), c, kd))
        M, _ = marks(V, tn, K, S, E, votes_only=True)
        at = {key: {i for i, _ in M[key]} - {i for i, _ in M0[key]} for key in VOTE_MARKS}
        rows += [{"seed": s_, "i": i, "contest": c, "mistake": kd, **{key: i in at[key] for key in VOTE_MARKS}} for s_, i, c, kd in planted]
    P = pd.DataFrame(rows, columns=["seed", "i", "contest", "mistake", *VOTE_MARKS])
    same = len(P) == len(P0) and bool((P[["seed", "i"]].values == P0[["seed", "i"]].values).all()) and list(P.contest) == list(P0.contest) and list(P.mistake) == list(P0.mistake)
    assert same, "the replay of the planted mistakes differs from the stored list"
    for f in ("pairs_at_poll", "any_at_poll", "any_strict_at_poll"):
        P[f] = P0[f].astype(bool).values
    P["new"] = P.cannot_votes | P.votes_far; P["new_alt"] = P.cannot_votes | P.votes_far_race
    P["after"] = P.any_at_poll | P.new; P["after_strict"] = P.any_strict_at_poll | P.new; P["after_alt"] = P.any_at_poll | P.new_alt
    cols = ["pairs_at_poll", "any_at_poll", "any_strict_at_poll", "cannot_votes", "votes_far", "votes_far_race", "new", "after", "after_strict", "after_alt"]
    R["planted"] = {kd: {"planted": int(len(d)), **{c: int(d[c].sum()) for c in cols}} for kd, d in P.groupby("mistake")}
    R["seconds"] = round(time.time() - t0)
    (out / f"{name}.json").write_text(json.dumps(R, indent=1)); print("done", name, R["seconds"], "s", R["published"], flush=True)


def sweep(root, jobs, only):
    todo = []
    with open(HERE / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            src = HERE / "readers" / f"{r['reader']}.py"
            if r["class"] not in CLASSES or (only and r["class"] not in only) or "@PL2023REF" in r["arg"] or not src.exists() or '"turnout"' not in src.read_text():
                continue
            out = root / "_derived" / FOLDER / r["class"]; tag = f"{r['reader']}__{r['arg']}".replace("/", "_").replace(":", "_"); mk = out / "_done" / f"{tag}.ok"
            if not (mk.exists() and mk.stat().st_mtime > max(src.stat().st_mtime, (HERE / "turnout.py").stat().st_mtime)):
                todo.append((r, out, tag, mk))
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")

    def run(x):
        r, out, tag, mk = x; (out / "_done").mkdir(parents=True, exist_ok=True); (out / "_logs").mkdir(exist_ok=True); log = out / "_logs" / f"{tag}.log"
        cmd = [sys.executable, "-I", str(HERE / "turnout.py"), "one", r["reader"], str(root)] + ([r["arg"]] if r["arg"] else []) + [f"--stored={root / '_derived' / 'sweep' / r['class']}", f"--out={out}"] + (["--variant=noreg0"] if ZERO_REG_NOT_GIVEN else [])
        with open(log, "w") as fh:
            code = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env).returncode
        if code in (0, 3):
            mk.write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
        if code != 0:
            print({3: "none"}.get(code, "FAIL"), r["class"], r["reader"], r["arg"], (log.read_text(errors="replace").strip().splitlines() or [""])[-1][:160], flush=True)
        return code
    print(len(todo), "files to run", flush=True); t0 = time.time()
    with ThreadPoolExecutor(jobs) as ex:
        codes = list(ex.map(run, todo))
    print("done in", round(time.time() - t0), "s: with the columns", codes.count(0), "| reader gives none for this file", codes.count(3), "| failed", len(codes) - codes.count(0) - codes.count(3), flush=True)


def summary(root):
    out = root / "_derived" / FOLDER; J = []
    for f in sorted(out.glob("*/*.json")):
        j = json.loads(f.read_text()); j["class"] = f.parent.name; J.append(j)
    gated = [j for j in J if j["share_more_votes_than_reference"] > GATE]; J = [j for j in J if j["share_more_votes_than_reference"] <= GATE]
    pc = lambda a, b: "–" if not b else f"{100 * a / b:.0f}"
    cols = ["pairs_at_poll", "any_at_poll", "any_strict_at_poll", "cannot_votes", "votes_far", "votes_far_race", "new", "after", "after_strict", "after_alt", "planted"]

    def pool(js, slips=SLIPS):
        a = dict.fromkeys(cols, 0)
        for j in js:
            for kd, d in j["planted"].items():
                if kd in slips:
                    for k in cols:
                        a[k] += d[k]
        return a
    print(f"{len(J)} files with the columns, {sum(j['polls'] for j in J):,} rows, {sum(j['polls_read'] for j in J):,} read; left out by the gate: {len(gated)} {[(j['class'], j['name'], round(j['share_more_votes_than_reference'], 2)) for j in gated]}")
    print("the votes are set against:", pd.Series(["+".join(j["reference"]) for j in J]).value_counts().to_dict(), "| kinds:", pd.Series([j["kind"] for j in J]).value_counts().to_dict())
    for title, js in [("all files with the columns", J)] + [(f"votes set against {r}", [j for j in J if j["reference"] == [r]]) for r in ("voters", "registered")]:
        if not js:
            continue
        print(f"\n--- {title}: {len(js)} files\n| Planted mistake | Today's check | Before: any check | After: with the columns | After, stricter rows rule (before) | After, alternative | by 'cannot be' | by 'votes far' | planted |\n|---|---|---|---|---|---|---|---|---|")
        for s_ in SLIPS + ["all"]:
            a = pool(js, SLIPS if s_ == "all" else [s_]); n = a["planted"]
            print(f"| {WORDS.get(s_, 'All eight together')} | {pc(a['pairs_at_poll'], n)} | {pc(a['any_at_poll'], n)} | **{pc(a['after'], n)}** | {pc(a['after_strict'], n)} ({pc(a['any_strict_at_poll'], n)}) | {pc(a['after_alt'], n)} | {pc(a['cannot_votes'], n)} | {pc(a['votes_far'], n)} | {n:,} |")
    print("\n| Kind of file | Files | Before | After | twice: before / after | half missing: before / after |\n|---|---|---|---|---|---|")
    for k, js in sorted(pd.Series(J).groupby([j["kind"] for j in J]), key=lambda x: -len(x[1])):
        js = list(js); a, tw, hm = pool(js), pool(js, ["twice"]), pool(js, ["half missing"])
        print(f"| {k} | {len(js)} | {pc(a['any_at_poll'], a['planted'])} | {pc(a['after'], a['planted'])} | {pc(tw['any_at_poll'], tw['planted'])} / {pc(tw['after'], tw['planted'])} | {pc(hm['any_at_poll'], hm['planted'])} / {pc(hm['after'], hm['planted'])} |")
    # ---- what it does to each group's pooled figure: every file of the group, its planted mistakes, before and after
    F = pd.read_csv(root / "_derived" / "sweep" / "summary" / "files.csv"); mine = {(j["class"], j["name"]): j for j in J}

    def whole(d):
        n = b = a = t = 0.0; k_ = 0
        for _, f in d.iterrows():
            j = mine.get((f["class"], f["name"])); k_ += j is not None
            for s_ in SLIPS:
                k = f.get(f"n_{s_}"); k = 0 if pd.isna(k) else float(k)
                if k:
                    got = float(f[f"any_at_poll|{s_}"]) * k; n += k; b += got; t += float(f[f"pairs_at_poll|{s_}"]) * k
                    a += j["planted"].get(s_, {}).get("after", 0) if j else got
        return len(d), k_, 100 * t / n, 100 * b / n, 100 * a / n
    print("\n| Group | Files | With the columns | Today's check | Before | After |\n|---|---|---|---|---|---|")
    U = F[F.group.str.startswith("unseen")]
    for g, d in list(U.groupby("group")) + [("all four unseen groups", U)]:
        print("| {} | {} | {} | {:.1f} | {:.1f} | **{:.1f}** |".format(g, *whole(d)))
    for g, d in list(U.groupby("group")) + [("all four unseen groups", U)]:
        dd = d[[(c, n) in mine for c, n in zip(d["class"], d["name"])]]
        if len(dd):
            print("  only the files with the columns, {}: {} files, today's check {:.1f}, before {:.1f}, after {:.1f}".format(g, *whole(dd)[1:]))
    # ---- cost in the files as published
    r = sum(j["polls_read"] for j in J); g_ = lambda k: sum(j["published"][k] for j in J)
    print(f"\npublished files, all {len(J)}: any mark {g_('any'):,} stations = {1e4 * g_('any') / r:.1f} in 10,000 read; not marked by an earlier check {g_('any_not_marked_before'):,} = {1e4 * g_('any_not_marked_before') / r:.1f}; "
          f"with the alternative {g_('any_with_the_alternative'):,} = {1e4 * g_('any_with_the_alternative') / r:.1f}; earlier checks mark {g_('marked_before_by_any_check'):,} = {1e4 * g_('marked_before_by_any_check') / r:.1f}")
    print("by mark (stations):", {k: g_(k) for k in ("cannot_votes", "cannot_voters", "votes_far", "votes_far_race", "voters_far")})
    print("cannot be, by size of the excess:", {m: {b: sum(j["published"]["cannot_be_by_size"][m][b] for j in J) for b in ("1 or 2", "3 to 24", "25 or more")} for m in ("cannot_votes", "cannot_voters")})
    T = pd.DataFrame([{"class": j["class"], "name": j["name"], "kind": j["kind"], "reference": "+".join(j["reference"]), "polls_read": j["polls_read"], **{k: j["published"][k] for k in ("cannot_votes", "cannot_voters", "votes_far", "votes_far_race", "voters_far", "any", "any_not_marked_before")},
                       "before": pool([j])["any_at_poll"], "after": pool([j])["after"], "planted": pool([j])["planted"]} for j in J])
    T["per10k"] = 1e4 * T["any"] / T.polls_read.clip(lower=1); T.to_csv(out / "files.csv", index=False)
    print(f"marked in 10,000 read, by file: middle {T.per10k.median():.1f}; three files in four at or below {T.per10k.quantile(.75):.1f}; highest {T.per10k.max():.0f}; files above 100: {int((T.per10k > 100).sum())}; files with no mark: {int((T['any'] == 0).sum())}")
    print(f"files with a 'cannot be' station: votes {int((T.cannot_votes > 0).sum())}, voters {int((T.cannot_voters > 0).sum())}; files that gain nothing: {int((T.after == T.before).sum())}")
    pd.set_option("display.width", 250)
    print("\nmost 'cannot be' stations (names stay out of the repository):\n", T.assign(cb=T.cannot_votes + T.cannot_voters).sort_values("cb", ascending=False).head(25)[["class", "name", "kind", "reference", "polls_read", "cannot_votes", "cannot_voters", "votes_far", "voters_far", "per10k"]].to_string(index=False))
    (out / "summary.json").write_text(json.dumps({"files": len(J), "gated": [j["name"] for j in gated], "pooled": {s_: pool(J, [s_]) for s_ in SLIPS} | {"all": pool(J)}}, indent=1))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    if opt.get("--variant") == "noreg0":
        FOLDER, ZERO_REG_NOT_GIVEN = "turnout_noreg0", True
    if args[0] == "columns":
        columns(args[1], Path(args[2]), args[3] if len(args) > 3 else None)
    elif args[0] == "one":
        root = Path(args[2])
        one(args[1], root, args[3] if len(args) > 3 else None, Path(opt["--stored"]), Path(opt.get("--out", root / "_derived" / FOLDER)))
    elif args[0] == "sweep":
        sweep(Path(args[1]), int(opt.get("--jobs", 5)), set(opt["--only"].split(",")) if "--only" in opt else None)
    else:
        summary(Path(args[1]))
