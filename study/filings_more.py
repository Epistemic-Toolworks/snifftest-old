"""Company filings: the first look (filings.py, two quarters) repeated, unchanged, on every other quarter the SEC
offers. Study only; not in the page; not part of the fixed vote test.
  python -I filings_more.py <data root> <user agent for sec.gov> [<first quarter> <last quarter>]
For each window of two quarters (q1+q2, q3+q4 of a year), in turn:
  fetch the two zips from the SEC with the given user agent, one request at a time (skipped if held);
  filings.cache() each; filings.run() on the two, with the definitions of us-sec-fsds/PLAN.md as they stand;
  keep result.json and the three lists with names under <data root>/_derived/filings_more/<window>/;
  delete the zips and the large working tables again (the disk is short). The size and sha256 of every zip are
  written to <data root>/us-sec-fsds/SOURCE_more.txt before it is deleted.
The window 2024q1+2024q2 is the first look itself and is not rerun. Nothing is decided here: no definition, no
cut-off. Lists with company names stay outside the repository."""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import importlib.util

_spec = importlib.util.spec_from_file_location("filings", Path(__file__).resolve().parent / "filings.py")       # -I keeps this folder off the path
filings = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(filings)

URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip"
KEEP = ("result.json", "slips_with_names.csv", "marked_first_held_with_names.csv", "tenfold_with_names.csv")


def quarters(a, b):
    y, q = int(a[:4]), int(a[5]); out = []
    while (y, q) <= (int(b[:4]), int(b[5])):
        out.append(f"{y}q{q}"); q += 1
        if q == 5:
            y, q = y + 1, 1
    return out


def main():
    root, agent = Path(sys.argv[1]), sys.argv[2]
    first, last = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else ("2009q1", "2026q3")
    src = root / "us-sec-fsds"; base = root / "_derived" / "filings_more"; base.mkdir(parents=True, exist_ok=True)
    qs = quarters(first, last)
    windows = [tuple(x for x in qs if x[:4] == y and x[5] in h) for y in sorted({q[:4] for q in qs}) for h in ("12", "34")]
    for w in [w for w in windows if w]:
        name = "_".join(w); out = base / name
        if w == ("2024q1", "2024q2") or (out / "result.json").exists():
            continue
        t0 = time.time(); der = out / "_derived" / "filings"; der.mkdir(parents=True, exist_ok=True)
        fetched = []
        try:
            for q in w:
                zp = src / f"{q}.zip"
                if not zp.exists():
                    if shutil.disk_usage(root).free < 1.2e9:
                        raise RuntimeError("under 1.2 GB free: stopped")
                    r = subprocess.run(["curl", "-s", "-m", "900", "-A", agent, "-o", str(zp), "-w", "%{http_code}", URL.format(q=q)], capture_output=True, text=True)
                    if r.stdout.strip() != "200":
                        zp.unlink(missing_ok=True); raise RuntimeError(f"{q}: the SEC answered {r.stdout.strip()}")
                    fetched.append(zp)
                    h = hashlib.sha256(zp.read_bytes()).hexdigest()
                    with open(src / "SOURCE_more.txt", "a") as f:
                        f.write(f"{q}.zip  {URL.format(q=q)}  {zp.stat().st_size:,} bytes  sha256 {h}  fetched {time.strftime('%Y-%m-%d %H:%M')}, cached, then deleted\n")
                    time.sleep(1.0)
                filings.cache(root, q)
                for k in ("slim", "sub"):
                    shutil.move(str(root / "_derived" / "filings" / f"{k}_{q}.parquet"), str(der / f"{k}_{q}.parquet"))
            filings.run(out, list(w))
            for k in KEEP:
                if (der / k).exists():
                    shutil.move(str(der / k), str(out / k))
            print(name, "done in", round(time.time() - t0), "s", flush=True)
        except Exception as e:                                                          # say it and go on to the next window
            (out / "FAILED.txt").write_text(repr(e)); print(name, "FAILED", repr(e)[:200], flush=True)
            if "stopped" in repr(e):
                break
        finally:
            shutil.rmtree(out / "_derived", ignore_errors=True)
            for zp in fetched:
                zp.unlink(missing_ok=True)
    res = {p.parent.name: json.loads(p.read_text()) for p in sorted(base.glob("*/result.json"))}
    print(len(res), "windows with a result", flush=True)


if __name__ == "__main__":
    main()
