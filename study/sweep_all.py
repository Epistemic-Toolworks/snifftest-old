"""Run sweep.py on every file in sweep_files.csv and on every referendum table, a few at a time.
  python -I sweep_all.py <data root> [--tables=<folder of referendum .parquet tables>] [--pl2023ref=<referendum zip>]
                         [--only=<class>[,<class>]] [--capacity=5] [--seeds=20] [--shape] [--marks]
Each result goes to <data root>/_derived/sweep/<class>/<name>.json, its log to <class>/_logs/. A file already done is
skipped (a marker in <class>/_done/). --shape runs readers/_shape.py instead (builds the table, scores nothing);
--marks runs sweep.py --marks-only (the list of what the new checks mark in the file as it stands).
Nothing is decided here: it only starts sweep.py, once per file, with the same arguments for every file."""
import csv
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    root = Path(args[0]); cap = int(opt.get("--capacity", 5)); seeds = str(opt.get("--seeds", 20))
    only = set(str(opt["--only"]).split(",")) if "--only" in opt else None
    mode = "shape" if "--shape" in opt else "marks" if "--marks" in opt else "score"
    jobs = []
    with open(HERE / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            arg = r["arg"].replace("@PL2023REF", str(opt.get("--pl2023ref", "")))
            if "@PL2023REF" in r["arg"] and "--pl2023ref" not in opt:
                continue
            jobs.append((r["class"], r["reader"], arg, int(r["weight"] or 1)))
    if "--tables" in opt:
        for p in sorted(Path(opt["--tables"]).glob("*.parquet")):
            jobs.append(("ref_tables", "parquet", str(p), 2 if p.stat().st_size > 3e6 else 1))
    jobs = [j for j in jobs if only is None or j[0] in only]
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    todo = []
    for cls, reader, arg, w in jobs:
        out = root / "_derived" / "sweep" / (cls if mode != "shape" else "shape")
        tag = f"{reader}__{Path(arg).stem if reader == 'parquet' else arg.split(':')[0]}".replace("/", "_")
        done = out / f"_done_{mode}" / f"{tag}.ok"
        if done.exists():
            continue
        (out / "_logs").mkdir(parents=True, exist_ok=True); done.parent.mkdir(parents=True, exist_ok=True)
        if mode == "shape":
            cmd = [sys.executable, "-I", str(HERE / "readers" / "_shape.py"), reader, str(root), arg, f"--out={out}"]
        else:
            cmd = [sys.executable, "-I", str(HERE / "sweep.py"), reader, str(root), arg, f"--out={out}", f"--seeds={seeds}"] + (["--marks-only"] if mode == "marks" else [])
        todo.append((w, tag, cmd, done, out / "_logs" / f"{tag}.{mode}.log"))
    todo.sort(key=lambda j: -j[0])
    print(len(todo), "to run,", len(jobs) - len(todo), "already done", flush=True)
    running, t0, failed = [], time.time(), 0
    while todo or running:
        for j in list(running):
            w, tag, proc, done, log, t1 = j
            rc = proc.poll()
            if rc is None:
                continue
            running.remove(j)
            if rc == 0:
                done.write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
            else:
                failed += 1
            last = log.read_text(errors="replace").strip().splitlines()[-1:] or [""]
            print(f"{'ok  ' if rc == 0 else 'FAIL'} {tag} {round(time.time() - t1)} s | {last[0][:160]}", flush=True)
        used = sum(j[0] for j in running)
        for j in list(todo):
            if used + min(j[0], cap) <= cap:
                todo.remove(j); w, tag, cmd, done, log = j
                running.append((min(w, cap), tag, subprocess.Popen(cmd, stdout=open(log, "w"), stderr=subprocess.STDOUT, env=env, cwd=str(HERE)), done, log, time.time()))
                used += min(w, cap)
        time.sleep(1.0)
    print("all done in", round(time.time() - t0), "s;", failed, "failed", flush=True)


if __name__ == "__main__":
    main()
