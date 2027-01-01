"""Bridge one source's own files to the SNIFFTEST results file (docs/INPUT.md), by the study's reader for that source.
  python -I bridges/bridge.py <reader> <data root> [reader argument] --out=<file.csv or folder>
Writes <name>.csv (name = the table's name) into the folder, or the file named. Prints polls, contests and rows written."""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STUDY = REPO / "study"
sys.path.insert(0, str(STUDY))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    return m


def bridge(reader, root, arg, out):
    SW = _load("sweep", STUDY / "sweep.py")
    import spec_csv
    rd = SW.load(f"reader_{reader}", STUDY / "readers" / f"{reader}.py")
    t = rd.read(root, arg)
    K, V0, muni = SW.build(t)
    out = Path(out)
    if out.suffix.lower() == ".csv":
        out.parent.mkdir(parents=True, exist_ok=True); path = out
    else:
        out.mkdir(parents=True, exist_ok=True); path = out / f"{t['name']}.csv"
    info = spec_csv.write(t, K, V0, muni, path)
    return t["name"], path, info


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=")[0]: (a.split("=", 1)[1] if "=" in a else True) for a in sys.argv[1:] if a.startswith("--")}
    if len(args) < 2 or "--out" not in opt:
        sys.exit(__doc__)
    reader, root = args[0], Path(args[1]); arg = args[2] if len(args) > 2 and args[2] else None
    name, path, info = bridge(reader, root, arg, opt["--out"])
    print(f"BRIDGED {name} polls={info['polls']} contests={info['contests']} rows={info['rows']} -> {path}")


if __name__ == "__main__":
    main()
