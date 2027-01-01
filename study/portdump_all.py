"""Run portdump.py on every source the study reads: each source's own reader (the bridge from the office's file to one table),
then the table written as a dump that tests/node/base_rates.js turns into the CSV the tool takes and runs the tool on.
  python -I portdump_all.py <data root> [--tables=<folder of referendum .parquet tables>] [--out=<folder>] [--seeds=2] [--capacity=6]
Jobs: every row of sweep_files.csv, every .parquet table in --tables, the Alberta referendum and the two late South Australian votes.
A source already dumped is skipped. Logs go to <out>/_logs/. Nothing here is a check."""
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
    root = Path(args[0])
    out = Path(opt.get("--out", root / "_derived" / "port_all"))
    cap, seeds = int(opt.get("--capacity", 6)), str(opt.get("--seeds", 2))
    jobs = []
    with open(HERE / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            if "@PL2023REF" in r["arg"]:
                continue
            jobs.append((r["reader"], r["arg"]))
    if "--tables" in opt:
        for p in sorted(Path(opt["--tables"]).glob("*.parquet")):
            jobs.append(("parquet", str(p)))
    jobs += [("ab_ref2026", ""), ("au_sa_state", "au-sa-2022-03-19"), ("au_sa_state", "au-sa-2026-03-21")]
    (out / "_logs").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    running, t0, done = [], time.time(), 0
    for reader, arg in jobs:
        tag = f"{reader}__{Path(arg).stem if reader == 'parquet' else arg}".replace("/", "_").replace(":", "_")
        mark = out / "_logs" / f"{tag}.ok"
        if mark.exists():
            continue
        while len(running) >= cap:
            for p in running[:]:
                if p[0].poll() is not None:
                    running.remove(p); done += 1
                    if p[0].returncode == 0:
                        p[1].touch()
            time.sleep(0.2)
        cmd = [sys.executable, "-I", str(HERE / "portdump.py"), reader, str(root)] + ([arg] if arg else []) + [f"--seeds={seeds}", f"--out={out}"]
        log = open(out / "_logs" / f"{tag}.log", "w")
        running.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env), mark))
    for p in running:
        p[0].wait()
        if p[0].returncode == 0:
            p[1].touch()
    print(f"{len(jobs)} jobs, {round(time.time() - t0)} s")


if __name__ == "__main__":
    main()
