"""For a scanned Supplement row that two readers read differently from the Statement (reconcile_sov_scans.py), cut out
the rest of the county's block, so the same figure can be checked against the page's own district lines.
  python -I scan_blocks.py cut    <data root> <work folder> <out folder>
  python -I scan_blocks.py settle <out folder> <keyed folder>
cut:    for each row "differs (two readers)" or "readers disagree" in <data root>/_derived/reconcile_sov_scans/*.json,
        and each number of it that is in doubt, writes one picture: the labels of the county's block (COUNTY TOTALS,
        SUPER DIST 1 ..., CONG DIST ...) beside that one column of numbers, from the totals line down to the next
        county. No Statement figure is on the picture. blocks.json lists what each picture is.
settle: reads what two readers typed for each picture (<keyed folder>/<picture>__A.json and __B.json, a list of
        [label, number] top to bottom) and prints, per picture: the totals line as each read it, the supervisorial
        districts added up, and every line that covers the whole county on its own, beside the Statement's figure.
        Supervisorial districts divide the whole county, so their sum is a second printing of the county total.
Exploratory, like the scripts it follows. Names real counties: its output stays outside the repository."""
import csv
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py"); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def words(tsv):
    out = []
    with open(tsv, newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("level") == "5" and (r.get("text") or "").strip():
                l, t, w, h = int(r["left"]), int(r["top"]), int(r["width"]), int(r["height"])
                out.append((l, t, l + w, t + h, r["text"].strip()))
    return out


def a_count(tok):
    """a vote count as printed, not a percentage (one digit after the point) and not a label"""
    return bool(re.search(r"\d", tok)) and "%" not in tok and not re.fullmatch(r"\D*\d{0,3}[.,]\d\D{0,2}", tok)


def cut(root, work, out):
    S = load("reconcile_sov_scans"); sheets = load("scan_sheets")
    out.mkdir(parents=True, exist_ok=True); man = []
    for res in sorted((root / "_derived" / "reconcile_sov_scans").glob("*.json")):
        r = json.loads(res.read_text()); folder, pdf = r["election"], r["supplement_scan"]
        src = root / "us-ca-sov-pairs" / folder / pdf; wk = work / f"{folder}__{src.stem}"
        for row in r["rows"]:
            if row["status"] not in ("differs (two readers)", "readers disagree"):
                continue
            reads = [v for v in (row.get("read_by") or {}).values() if v]
            st = row.get("statement")
            if st is not None:                                                             # a measure: two figures, at columns 2j and 2j+1 of the line
                cols = [2 * row["col"] + i for i in range(2) if any(v[i] != st[i] for v in reads)]
                want = {2 * row["col"] + i: st[i] for i in range(2)}
            else:                                                                          # a top contest: every figure of the line, in order
                n = max(len(v) for v in reads)
                srow = set(row.get("statement_row") or [])
                cols = [i for i in range(n) if len({v[i] if i < len(v) else None for v in reads}) > 1 or any(i < len(v) and v[i] not in srow for v in reads)]
                want = {}
            page = row["page"]; l, t, rr, b = row["box"]
            ws = words(next(f for f in wk.glob("p-*.tsv") if int(f.stem.split("-")[1]) == page))
            nxt = min([w[1] for w in ws if w[1] > b + 60 and re.fullmatch(r"COUNTY", re.sub(r"[^A-Za-z]", "", w[4]).upper()) and w[0] < 900 and not any(re.sub(r"[^A-Za-z]", "", v[4]).upper().startswith("TOTAL") and abs(v[1] - w[1]) < 12 for v in ws)] + [t + 1050])
            # right edges of the number columns: where the block's counts end, line after line
            edges = sorted(w[2] for w in ws if t - 8 <= w[1] <= nxt and a_count(w[4]) and w[0] > 700)
            groups = []
            for e in edges:
                if groups and e - groups[-1][-1] <= 18:
                    groups[-1].append(e)
                else:
                    groups.append([e])
            right = [int(np.median(g)) for g in groups if len(g) >= 3]
            # the totals line's own numbers say which of those edges are its columns (a split number is put together)
            own = []
            for w in sorted(w for w in ws if t - 6 <= w[1] <= b + 6 and w[0] > 700 and a_count(w[4])):
                if own and w[0] - own[-1][1] < 22:
                    own[-1][1] = w[2]
                else:
                    own.append([w[0], w[2]])
            if len(own) == row.get("numbers_usual_on_a_line", 2 * len(r.get("runs", [{}])[0].get("measures", [])) or len(own)):
                right = [min(right, key=lambda e: abs(e - o[1])) if right and min(abs(e - o[1]) for e in right) <= 25 else o[1] for o in own]
            for c in cols:
                if c >= len(right):
                    man.append({"key": row["key"], "col": c, "picture": None, "why": f"{len(right)} number columns found on the page, column {c + 1} wanted"}); continue
                name = re.sub(r"[^A-Za-z0-9]+", "_", row["key"]) + f"_c{c + 1}"; dpi = 450; k = dpi / 300
                parts = []
                for x0, x1 in ((330, 720), (max(right[c] - 290, right[c - 1] + 14) if c else right[c] - 290, right[c] + 34)):
                    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(page), "-l", str(page), "-x", str(int(x0 * k)), "-y", str(int((t - 12) * k)), "-W", str(int((x1 - x0) * k)),
                                    "-H", str(int((nxt - t + 6) * k)), "-singlefile", str(src), str(out / "part")], check=True)
                    parts.append(sheets.pgm(out / "part.pgm"))
                h = min(p.shape[0] for p in parts)
                sheets.png(out / f"{name}.png", np.hstack([parts[0][:h], np.full((h, 14), 255, np.uint8), parts[1][:h]]))
                man.append({"key": row["key"], "col": c, "picture": f"{name}.png", "page": page, "statement": want.get(c), "typed_on_the_totals_line": [v[c - 2 * row.get("col", 0)] if st is not None else (v[c] if c < len(v) else None) for v in reads],
                            "statement_row": row.get("statement_row")})
    (out / "part.pgm").unlink(missing_ok=True)
    (out / "blocks.json").write_text(json.dumps(man, indent=1))
    print(len([m for m in man if m["picture"]]), "pictures;", len([m for m in man if not m["picture"]]), "not cut")
    for m in man:
        print("  ", m["key"], "column", m["col"] + 1, m["picture"] or m["why"])


def settle(out, keyed):
    for m in json.loads((out / "blocks.json").read_text()):
        if not m["picture"]:
            continue
        print(m["key"], "| column", m["col"] + 1, "| Statement:", m["statement"] if m["statement"] is not None else f"one of {m['statement_row']}", "| typed on the totals line before:", m["typed_on_the_totals_line"])
        for who in "AB":
            f = keyed / f"{m['picture'][:-4]}__{who}.json"
            if not f.exists():
                print("   ", who, "no reading"); continue
            lines = [(str(a).upper(), b) for a, b in json.loads(f.read_text())["lines"]]
            tot = [b for a, b in lines if "TOTAL" in a]
            sup = [b for a, b in lines if a.startswith("SUP")]
            whole = {}
            for kind in ("CONG", "SEN", "ASS", "BOE"):
                got = [b for a, b in lines if a.startswith(kind)]
                if len(got) == 1:
                    whole[kind] = got[0]
            print("   ", who, "totals line", tot, "| supervisorial districts", sup, "add to", sum(x for x in sup if isinstance(x, int)) if sup and all(isinstance(x, int) for x in sup) else "?", "| lines covering the whole county", whole)


if __name__ == "__main__":
    if sys.argv[1] == "cut":
        cut(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        settle(Path(sys.argv[2]), Path(sys.argv[3]))
