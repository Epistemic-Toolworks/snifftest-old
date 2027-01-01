"""Bridge every source the study reads to the SNIFFTEST results file.
  python -I bridges/run_all.py <data root> [--tables=<folder of referendum .parquet tables>] [--out=<folder>] [--capacity=2]
Jobs, the same as study/portdump_all.py: every row of study/sweep_files.csv except @PL2023REF, every .parquet in --tables, the Alberta
referendum and the two late South Australian votes. Each job is `nice -n 15 python -I bridges/bridge.py ...`. A job whose .ok marker exists
is skipped, so the run can be stopped and started again. Output: <out>/<tag>.csv (tag = reader__argument; two sources can share a table name, so the name is not the file name; _summary.csv maps one to the other), logs and per-job records in <out>/_logs/, <out>/_summary.csv."""
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "study"
DEFAULT_OUT = Path("/Volumes/Lexar/snifftest-derived/bridged")
FIELDS = ["reader", "arg", "name", "file", "status", "error", "seconds", "polls", "contests", "rows"]


def tag_of(reader, arg):
    return f"{reader}__{Path(arg).stem if reader == 'parquet' else arg}".replace("/", "_").replace(":", "_")


def jobs_for(opt):
    jobs = []
    with open(STUDY / "sweep_files.csv", newline="") as f:
        for r in csv.DictReader(f):
            if "@PL2023REF" in r["arg"]:
                continue
            jobs.append((r["reader"], r["arg"]))
    if "--tables" in opt:
        for p in sorted(Path(opt["--tables"]).glob("*.parquet")):
            jobs.append(("parquet", str(p)))
    jobs += [("ab_ref2026", ""), ("au_sa_state", "au-sa-2022-03-19"), ("au_sa_state", "au-sa-2026-03-21")]
    return jobs


def finish(proc, tag, reader, arg, t0, logs):
    """Write the job's record from its log; touch .ok when it succeeded."""
    secs = round(time.time() - t0, 1)
    text = (logs / f"{tag}.log").read_text(errors="replace").strip().splitlines()
    rec = {"reader": reader, "arg": arg, "name": "", "file": f"{tag}.csv", "status": "ok" if proc.returncode == 0 else "failed", "error": "", "seconds": secs,
           "polls": "", "contests": "", "rows": ""}
    last = next((x for x in reversed(text) if x.startswith("BRIDGED ")), None)
    if proc.returncode == 0 and last:
        parts = last.split()
        rec["name"] = parts[1]
        for kv in parts[2:]:
            if "=" in kv:
                k, v = kv.split("=", 1)
                if k in rec:
                    rec[k] = v
    else:
        rec["status"] = "failed"
        rec["error"] = (text[-1] if text else f"exit {proc.returncode}")[:300]
    (logs / f"{tag}.json").write_text(json.dumps(rec))
    if rec["status"] == "ok":
        (logs / f"{tag}.ok").touch()


def summary(out, jobs):
    logs = out / "_logs"
    recs = []
    for reader, arg in jobs:
        p = logs / f"{tag_of(reader, arg)}.json"
        if p.exists():
            recs.append(json.loads(p.read_text()))
    with open(out / "_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader(); w.writerows(recs)
    return recs


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    root = Path(args[0])
    out = Path(opt.get("--out", DEFAULT_OUT))
    cap = int(opt.get("--capacity", 2))
    jobs = jobs_for(opt)
    logs = out / "_logs"
    logs.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    running, t_start = [], time.time()

    def reap(_=True):
        """Wait until fewer than `cap` jobs run, recording each as it ends."""
        while True:
            for p in running[:]:
                if p[0].poll() is not None:
                    running.remove(p)
                    finish(*p)
            if len(running) < cap:
                return
            time.sleep(0.2)

    for reader, arg in jobs:
        tag = tag_of(reader, arg)
        if (logs / f"{tag}.ok").exists():
            continue
        reap(True)
        cmd = ["nice", "-n", "15", sys.executable, "-I", str(HERE / "bridge.py"), reader, str(root)] + ([arg] if arg else []) + [f"--out={out / (tag + '.csv')}"]
        log = open(logs / f"{tag}.log", "w")
        running.append((subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env), tag, reader, arg, time.time(), logs))
        summary(out, jobs)
    while running:
        for p in running[:]:
            if p[0].poll() is not None:
                running.remove(p); finish(*p)
        time.sleep(0.2)
    recs = summary(out, jobs)
    bad = [r for r in recs if r["status"] != "ok"]
    print(f"{len(jobs)} jobs, {len(recs)} recorded, {len(bad)} failed, {round(time.time() - t_start)} s")


if __name__ == "__main__":
    main()
