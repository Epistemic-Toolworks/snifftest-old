"""Compare a bridged CSV with the study's dump of the same source (study/portdump.py's <name>.port.json).
  python -I bridges/verify_dump.py <bridged csv folder> <folder of .port.json dumps>
For each dump: same poll ids in order, same contests and answers in order, same votes in every cell (a not_on_ballot cell
that is 0 must be blank), same type / area / ballot. Prints one line per file: OK or what differs."""
import csv
import json
import sys
from pathlib import Path


def check(csvp, dump):
    d = json.loads(Path(dump).read_text())
    probs = []
    with open(csvp, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    polls, seen_c, seen_a, votes, meta = [], [], {}, {}, {}
    for r in rows:
        p = r["poll"]
        if not polls or polls[-1] != p:
            if p in meta:
                probs.append(f"poll {p!r} not contiguous")
            polls.append(p)
        meta.setdefault(p, (r["type"], r["area"], r.get("ballot")))
        if r["contest"] not in seen_c:
            seen_c.append(r["contest"])
        a = seen_a.setdefault(r["contest"], [])
        if r["answer"] not in a:
            a.append(r["answer"])
        votes[(p, r["contest"], r["answer"])] = r["votes"]
    if polls != d["ids"]:
        probs.append(f"poll ids differ: csv {len(polls)} vs dump {len(d['ids'])}")
    if seen_c != list(d["contests"]):
        probs.append(f"contests differ: {seen_c[:4]} vs {list(d['contests'])[:4]}")
    nob = {c: {(int(i), int(k)) for i, k in v} for c, v in (d.get("not_on_ballot") or {}).items()}
    bad = 0
    for c, cd in d["contests"].items():
        if seen_a.get(c) != [str(o) for o in cd["opts"]]:
            probs.append(f"answers differ in {c!r}: {seen_a.get(c)} vs {cd['opts']}")
            continue
        for i, row in enumerate(cd["V"]):
            for k, v in enumerate(row):
                want = "" if (v is None or ((i, k) in nob.get(c, ()) and v == 0)) else (str(int(v)) if float(v).is_integer() else repr(float(v)))
                got = votes.get((d["ids"][i], c, str(cd["opts"][k])), "")
                if got != want:
                    bad += 1
                    if bad <= 3:
                        probs.append(f"cell poll {i} {c!r}/{cd['opts'][k]!r}: csv {got!r} dump {want!r}")
    if bad > 3:
        probs.append(f"... {bad} cells differ in all")
    # registered, voters, district, where the dump has them
    def fm(v):
        return "" if v is None or v != v else (str(int(v)) if float(v).is_integer() else repr(float(v)))
    first = {}
    for r in rows:
        first.setdefault((r["poll"], r["contest"]), r)
    tu = d.get("turnout") or {}
    chk = []
    if tu.get("registered") is not None:
        chk.append(("registered", lambda i, c: tu["registered"][i]))
    cast_any = any("cast" in cd for cd in d["contests"].values())
    if tu.get("voters") is not None or cast_any:
        chk.append(("voters", lambda i, c: d["contests"][c]["cast"][i] if "cast" in d["contests"][c] else (tu["voters"][i] if tu.get("voters") is not None else None)))
    if d.get("district") and len(set(map(str, d["district"]))) >= 2:
        chk.append(("district", lambda i, c: d["district"][i]))
    for col, fn in chk:
        nb = 0
        for c in d["contests"]:
            for i, p in enumerate(d["ids"]):
                r = first.get((p, c))
                if r is None:
                    continue
                w = fn(i, c)
                w = w if col == "district" else fm(w)
                if r.get(col) != str(w):
                    nb += 1
        if nb:
            probs.append(f"{col} differs in {nb} (poll, contest) pairs")
    for i, p in enumerate(d["ids"]):
        if p not in meta:
            continue
        ty, ar, ba = meta[p]
        if ty != d["grp"][i] and "type differs" not in " ".join(probs):
            probs.append(f"type differs at poll {i}: {ty!r} vs {d['grp'][i]!r}")
        if ba is not None and ba != d["style"][i]:
            probs.append(f"ballot differs at poll {i}"); break
        if ar != d["muni"][i]:
            probs.append(f"area differs at poll {i}: {ar!r} vs {d['muni'][i]!r}"); break
    return probs


def main():
    cd, dd = Path(sys.argv[1]), Path(sys.argv[2])
    bad = 0
    for dp in sorted(dd.glob("*.port.json")):
        name = dp.name[:-len(".port.json")]
        cp = cd / f"{name}.csv"
        if not cp.exists():
            print(f"{name}: MISSING csv"); bad += 1; continue
        pr = check(cp, dp)
        print(f"{name}: " + ("OK" if not pr else "; ".join(pr))); bad += bool(pr)
    print(f"{bad} file(s) differ")


if __name__ == "__main__":
    main()
