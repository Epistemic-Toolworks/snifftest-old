"""California: the two Supplements that exist only as scanned pages (November 1998, November 2008), read by
text recognition and set beside the Statement of Vote. Exploratory, like reconcile_sov.py; not part of the fixed
test. A machine reading of a scan makes mistakes, so this script only ever says two things:
  "same"            the reading of the Supplement's "County Totals" line equals the Statement's figures exactly
                    (a misreading would not land on the Statement's figure by chance, except in a single digit);
  "to read by eye"  anything else. The line is cut out of the page as a small picture; a person reads it.
It never says "differs" on its own. What people read is entered afterwards (see --lines and --eye).

  python -I reconcile_sov_scans.py ocr     <data root> <work folder> <election folder> <supplement pdf> [--dpi=300]
  python -I reconcile_sov_scans.py compare <data root> <work folder> <election folder> <supplement pdf> [--lines=<csv>] [--eye=<csv>]
  python -I reconcile_sov_scans.py again   <data root> <work folder> <election folder> <supplement pdf>
ocr:      renders each page (pdftoppm), reads it (tesseract, one block of text, with word boxes), keeps the .tsv files.
again:    for each line compare could not settle, cuts the line alone out of the page at two finer resolutions and
          reads it again as a single line. compare then calls a row "same (second machine reading)" when such a
          reading has the Statement's figures in the row's place. Same rule as "same": only an exact match counts.
compare:  finds each county's "County Totals" line and its numbers; reads the Statement's text with reconcile_sov.read;
          for measures, works out which measures a run of pages carries by which Statement columns its lines match most
          often, then names each county row "same" or "to read by eye" and cuts the line out for the second kind;
          for the top contests (no measure headings), the run of pages is paired with the Statement table that shares
          most of its numbers, and a line is "same" when every number read is in that table's row for the county.
          a top-contest line also has to carry as many numbers as the run's lines usually do (a dropped figure is not "same").
          A county whose totals line the machine did not find at all gets a row "line not found by the machine".
          --lines: a csv (line id, reader, every number on the line left to right) typed by readers who were shown
                   the cut-out lines only, never the Statement. Two readers who agree settle a row: "same (two readers)"
                   or "differs (two readers)"; otherwise "readers disagree".
          --eye:   a csv (row key, the row's numbers[, a note]) for single rows settled afterwards; it overrides the others.
                   A note that starts "district lines" names the row "same (district lines)": the totals line was one
                   look-alike digit from the Statement (6 or 8, 5 or 6 in this print) and the county's district lines,
                   cut out by scan_blocks.py and typed by two more readers, add up to or repeat the Statement's figure.
  python -I reconcile_sov_scans.py summary <data root>          counts over every result written so far
Writes <data root>/_derived/reconcile_sov_scans/<election>__<pdf stem>.json. Tools: pdftoppm and tesseract on the path."""
import csv
import difflib
import importlib.util
import collections
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("reconcile_sov", HERE / "reconcile_sov.py")
R = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(R)
UP = {c.upper(): c for c in R.COUNTIES}
NUMTOK = re.compile(r"^-?\d{1,3}(?:[.,]\d{3})*$|^-?\d+$")


def statement_measures(path):
    """The Statement's measure tables, read here a second way: the measure names are taken from every heading line
    above a block of county rows and put in order by where they stand across the page. (reconcile_sov.read wants all
    the names on one line; the 1998 Statement prints 'Proposition No. 8' a line above 'No. 6' and 'No. 7', and that
    reader then files Proposition 6 under 8 and drops two measures.) -> {measure: {county: (yes, no)}}"""
    out, pending, heads = {}, [], []
    for line in path.read_text(errors="replace").splitlines():
        hits = [(m.start(), m.group(1)) for m in re.finditer(r"Proposition\s+(?:No\.\s*)?(\d+[A-Z]?)\b", line)]
        m = R.ROW.match(line)
        if hits and not m:
            pending += hits; continue
        if not m:
            continue
        if pending:
            heads = [q for _, q in sorted(pending)]; pending = []
        nums = R.ints(m.group(2))
        for k in (2, 3):                                                                 # For, Against [, votes not cast in the race]
            if heads and len(nums) == k * len(heads):
                for j, q in enumerate(heads):
                    out.setdefault(q, {}).setdefault(m.group(1), (nums[k * j], nums[k * j + 1]))
    return out


def ocr(root, work, folder, pdf, dpi):
    src = root / "us-ca-sov-pairs" / folder / pdf; out = work / f"{folder}__{src.stem}"; out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", str(src), str(out / "p")], check=True)
    pages = sorted(out.glob("p-*.png"))
    procs = []
    for p in pages:
        if (out / (p.stem + ".tsv")).exists():
            continue
        procs.append(subprocess.Popen(["tesseract", str(p), str(out / p.stem), "--psm", "6", "-c", "preserve_interword_spaces=1", "tsv"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        if len(procs) >= 6:
            for q in procs:
                q.wait()
            procs = []
    for q in procs:
        q.wait()
    print(folder, pdf, len(pages), "pages read into", out)


def lines_of(tsv):
    """-> [(text tokens, (left, top, right, bottom))] for each line tesseract found, top to bottom"""
    rows = {}
    with open(tsv, newline="", encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("level") != "5" or not (r.get("text") or "").strip():
                continue
            k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
            l, t, w, h = int(r["left"]), int(r["top"]), int(r["width"]), int(r["height"])
            rows.setdefault(k, []).append((l, t, l + w, t + h, r["text"].strip()))
    out = []
    for k, ws in rows.items():
        ws.sort()
        out.append(([w[4] for w in ws], (min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))))
    out.sort(key=lambda x: x[1][1])
    return out


def county_of(tokens):
    """a heading line such as 'ALAMEDA COUNTY' or 'Alameda County' -> the county, allowing a letter or two misread"""
    t = [x for x in tokens if re.search(r"[A-Za-z]", x)]
    if len(t) < 2 or len(t) > 4 or not difflib.SequenceMatcher(None, t[-1].upper(), "COUNTY").ratio() >= 0.8:
        return None
    if any(re.search(r"\d", x) for x in tokens):
        return None
    name = " ".join(t[:-1]).upper()
    m = difflib.get_close_matches(name, list(UP), n=1, cutoff=0.8)
    return UP[m[0]] if m else None


def totals_of(tokens):
    """a 'COUNTY TOTALS' line -> the tokens after the label (as read), or None. A stray mark may stand before the
    label or inside it ('s COUNTY TOTALS', 'COUNTY, TOTALS')."""
    at = None
    for i in range(min(4, len(tokens) - 1)):
        a, b = (re.sub(r"[^A-Za-z0-9]", "", tokens[i + d]).upper() for d in (0, 1))
        if difflib.SequenceMatcher(None, a, "COUNTY").ratio() >= 0.8 and difflib.SequenceMatcher(None, b, "TOTALS").ratio() >= 0.8:
            at = i + 2; break
    if at is None:
        return None
    rest = []
    for x in tokens[at:]:                                                                # marks around a number are dropped; a token with no digit is not a number
        y = x.strip("\"'`~|[](){}<>=—–-_.:;,*©®°•·!?/\\")
        if "%" in x or not re.search(r"\d", y):
            continue
        rest.append(y)
    out = []
    for x, raw in zip(rest, [t for t in tokens[at:] if "%" not in t and re.search(r"\d", t)]):
        if out and out[-1][1] and re.fullmatch(r"\d{3}", x) and re.fullmatch(r"\d{1,3}(?:[.,]\d{3})*", out[-1][0]):
            out[-1] = (out[-1][0] + "," + x, raw.rstrip().endswith((",", ".")))             # the reading put a space after a comma: one number
        else:
            out.append((x, raw.rstrip().endswith((",", "."))))
    return [x for x, _ in out]


def as_int(tok):
    tok = tok.strip()
    if not NUMTOK.match(tok):
        return None
    return int(tok.replace(",", "").replace(".", ""))


def page_width(png):
    return struct.unpack(">I", Path(png).read_bytes()[16:20])[0]


def again(root, work, folder, pdf):
    src = root / "us-ca-sov-pairs" / folder / pdf; out = work / f"{folder}__{src.stem}"
    res = json.loads((root / "_derived" / "reconcile_sov_scans" / f"{folder}__{src.stem}.json").read_text())
    store = out / "again.json"; got = json.loads(store.read_text()) if store.exists() else {}
    lines = {f'{r["page"]}:{r["box"][1]}': (r["page"], r["box"]) for r in res["rows"] if r.get("box") and r["status"] in ("to read by eye", "readers disagree")}
    w300 = page_width(sorted(out.glob("p-*.png"))[0])
    for k, (page, (l, t, r, b)) in lines.items():
        if k in got:
            continue
        reads = []
        for dpi in (600, 400):
            f = dpi / 300
            subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-f", str(page), "-l", str(page), "-x", "0", "-y", str(int(max(0, t - 12) * f)), "-W", str(int(w300 * f)),
                            "-H", str(int((b - t + 24) * f)), "-singlefile", str(src), str(out / "again_line")], check=True)
            txt = subprocess.run(["tesseract", str(out / "again_line.png"), "stdout", "--psm", "7", "-c", "preserve_interword_spaces=1"], capture_output=True, text=True).stdout
            reads.append(next((ln for ln in txt.splitlines() if ln.strip()), "").split())
        got[k] = reads
    store.write_text(json.dumps(got))
    print(folder, pdf, len(lines), "lines read a second time")


def compare(root, work, folder, pdf, eye, dpi, lines_csv=None):
    src = root / "us-ca-sov-pairs" / folder / pdf; out = work / f"{folder}__{src.stem}"
    docs = [R.read(p) for p in sorted((root / "us-ca-sov-pairs" / folder).glob("*.txt")) if p.name != "SOURCE.txt"]
    st = [d for d in docs if d["kind"] == "statement"]
    A, A_first = {}, {}
    for d in st:
        for q, v in d["measures"].items():
            A_first.setdefault(q, {}).update({c: x for c, x in v.items() if c not in A_first.get(q, {})})
        if d["measures"]:
            for q, v in statement_measures(root / "us-ca-sov-pairs" / folder / d["file"]).items():
                A.setdefault(q, {}).update({c: x for c, x in v.items() if c not in A.get(q, {})})
    agree = sum(1 for q in A for c in A[q] if tuple(A_first.get(q, {}).get(c, ())) == tuple(A[q][c])); total = sum(len(v) for v in A.values())
    rowsets = [(d["file"], d["contest"], d["rows"]) for d in st if not d["measures"]]
    found = []                                                                           # (page, county, tokens, box)
    for tsv in sorted(out.glob("p-*.tsv")):
        page = int(tsv.stem.split("-")[1]); county = None
        for tokens, box in lines_of(tsv):
            c = county_of(tokens)
            if c:
                county = c; continue
            t = totals_of(tokens)
            if t is not None:
                found.append((page, county, t, box)); county = None
    res = {"election": folder, "supplement_scan": pdf, "statement_files": [d["file"] for d in st], "pages": len(list(out.glob("p-*.tsv"))),
           "totals_lines_found": len(found), "statement_measures": sorted(A), "statement_rows": total, "statement_rows_the_same_in_the_other_reader": agree, "totals_lines_with_no_county_heading_read": sum(1 for f in found if f[1] is None), "rows": [], "counts": {}}

    def count(k):
        res["counts"][k] = res["counts"].get(k, 0) + 1
    seen = {}
    second = json.loads((out / "again.json").read_text()) if (out / "again.json").exists() else {}
    keyed = {}                                                                           # line id -> {reader: numbers}
    if lines_csv and Path(lines_csv).exists():
        with open(lines_csv, newline="") as f:
            for r in csv.reader(f):
                if r and not r[0].startswith("#") and r[0].startswith(f"{folder}|{src.stem}|"):
                    keyed.setdefault(r[0].split("|")[2], {})[r[1]] = [int(x.replace(",", "")) for x in r[2].split()] if r[2].strip() not in ("", "?") else None

    def settle(row, key, page, box, pick, same):
        """pick(numbers on the line) -> this row's figures or None; same(figures) -> True when they are the Statement's"""
        row["status"] = "to read by eye"; row["box"] = list(box); row["line"] = f"{folder}|{src.stem}|{page}:{box[1]}"
        for toks2 in second.get(f"{page}:{box[1]}", []):
            t2 = totals_of(toks2)
            got2 = pick([as_int(t) for t in t2 if "%" not in t]) if t2 is not None else None
            if got2 is not None and same(got2):
                row["status"] = "same (second machine reading)"; break
        if row["status"] == "to read by eye" and f"{page}:{box[1]}" in keyed:
            rd = {who: (pick(n) if n else None) for who, n in keyed[f"{page}:{box[1]}"].items()}
            row["read_by"] = rd; vals = list(rd.values())
            if len(vals) >= 2 and all(v is not None and v == vals[0] for v in vals):
                row["status"] = "same (two readers)" if same(vals[0]) else "differs (two readers)"
            elif len(vals) >= 2:
                row["status"] = "readers disagree"
        if key in read_by_eye:
            e = read_by_eye[key]; row["read_by_eye"] = e; row["read_by_eye_note"] = eye_note.get(key, "")
            ok_word = "same (district lines)" if eye_note.get(key, "").startswith("district lines") else "same (by eye)"
            row["status"] = "could not be read by eye" if e is None else ok_word if same(e) else "differs (by eye)"

    read_by_eye, eye_note = {}, {}
    if eye and Path(eye).exists():
        with open(eye, newline="") as f:
            for r in csv.reader(f):
                if r and not r[0].startswith("#"):
                    read_by_eye[r[0]] = [int(x.replace(",", "")) for x in r[1].split()] if r[1].strip() else None
                    eye_note[r[0]] = r[2].strip() if len(r) > 2 else ""
    # the county for a line whose heading was not read: the next county after the one before it, in a run of pages
    order = R.COUNTIES; last = None; fixed = []
    pool = {c: set() for c in order}                                                     # every number the Statement prints for a county
    for q, v in A.items():
        for c, x in v.items():
            pool[c].update(x)
    for _, _, rows in rowsets:
        for c, rr in rows.items():
            pool[c].update(x for r in rr for x in r)
    for page, county, toks, box in found:
        how = "heading read"
        if county is None:
            i0 = 0 if last is None else (order.index(last) + 1) % len(order)
            cand = [order[(i0 + d) % len(order)] for d in range(3)]
            nums = {as_int(t) for t in toks} - {None}
            best = max(cand, key=lambda c: len(nums & pool[c]))
            county = best if len(nums & pool[best]) > 0 else cand[0]; how = "by position and shared figures"
        fixed.append((page, county, toks, box, how)); last = county
    # runs: a new run starts when the county order starts again from the top
    runs, cur, prev = [], [], -1
    for f in fixed:
        i = order.index(f[1])
        if i < prev - 30 and cur:
            runs.append(cur); cur = []
        cur.append(f); prev = i
    if cur:
        runs.append(cur)
    res["runs_of_pages"] = len(runs)
    for ri, run in enumerate(runs):
        vals = [[as_int(t) for t in f[2] if "%" not in t] for f in run]
        usual = collections.Counter(len(v) for v in vals).most_common(1)[0][0]             # how many numbers a totals line of this run carries
        names = []
        if A:                                                                            # measures: which measure does each pair of columns carry?
            ncol = max(len(v) for v in vals) // 2
            for j in range(ncol):
                best = max(A, key=lambda q: sum(1 for f, v in zip(run, vals) if len(v) >= 2 * j + 2 and f[1] in A[q] and (v[2 * j], v[2 * j + 1]) == tuple(A[q][f[1]])))
                hits = sum(1 for f, v in zip(run, vals) if len(v) >= 2 * j + 2 and f[1] in A[best] and (v[2 * j], v[2 * j + 1]) == tuple(A[best][f[1]]))
                names.append((best, hits))
        if any(h >= 20 for _, h in names):                                               # a run of pages that carries measures
            res.setdefault("runs", []).append({"run": ri + 1, "counties": len(run), "pages": [run[0][0], run[-1][0]], "measures": names})
            for f, v in zip(run, vals):
                page, county, toks, box, how = f
                for j, (q, hits) in enumerate(names):
                    key = f"{folder}|{q}|{county}"
                    if hits < 20 or key in seen:
                        continue
                    seen[key] = 1
                    S = list(A[q].get(county, ())) or None
                    got = [v[2 * j], v[2 * j + 1]] if len(v) >= 2 * j + 2 else None
                    row = {"key": key, "what": f"Proposition {q}", "county": county, "page": page, "statement": S, "read_by_machine": got, "county_found": how, "col": j}
                    if S is not None and got == S:
                        row["status"] = "same"
                    else:
                        row["tokens"] = toks
                        settle(row, key, page, box, lambda n, j=j, w=usual: [n[2 * j], n[2 * j + 1]] if len(n) == w and None not in (n[2 * j], n[2 * j + 1]) else None, lambda e, S=S: S is not None and list(e) == S)
                    count(row["status"]); res["rows"].append(row)
            for q, hits in names:                                                            # a county whose totals line was not found in this run
                for county in order:
                    key = f"{folder}|{q}|{county}"
                    if hits >= 20 and key not in seen:
                        seen[key] = 1; count("line not found by the machine")
                        res["rows"].append({"key": key, "what": f"Proposition {q}", "county": county, "page": None, "statement": list(A[q].get(county, ())) or None, "status": "line not found by the machine", "run": ri + 1})
                        if key in read_by_eye:
                            e = read_by_eye[key]; res["rows"][-1]["read_by_eye"] = e; res["counts"]["line not found by the machine"] -= 1
                            res["rows"][-1]["status"] = "could not be read by eye" if e is None else "same (by eye)" if e == res["rows"][-1]["statement"] else "differs (by eye)"; count(res["rows"][-1]["status"])
        else:
            def shared(rows):                                                            # how many of the run's numbers stand in the same county's row of this Statement table
                return sum(1 for f, v in zip(run, vals) for x in v if x is not None and x in {y for r in rows.get(f[1], []) for y in r})
            table = max(rowsets, key=lambda rs: shared(rs[2])) if rowsets else None       # one Statement table for the whole run, not line by line
            for f, v in zip(run, vals):
                page, county, toks, box, how = f
                nums = [x for x in v if x is not None]
                srow = [x for r in table[2].get(county, []) for x in r] if table else []
                best = (0, table[0], table[1], srow) if srow else None
                key = f"{folder}|{src.stem}|{county}|run{ri + 1}"
                if key in seen:
                    continue
                seen[key] = 1
                row = {"key": key, "what": (best[2] if best else None) or src.stem, "county": county, "page": page, "read_by_machine": v, "county_found": how,
                       "statement_file": best[1] if best else None}
                srow = set(best[3]) if best else set()
                ok = lambda e, srow=srow, w=usual: bool(srow) and len(e) == w and all(x is not None and x in srow for x in e)
                if ok(v):
                    row["status"] = "same"
                else:
                    row["tokens"] = toks; row["not_in_statement_row"] = [x for x in nums if x not in srow]; row["numbers_usual_on_a_line"] = usual
                    row["statement_row"] = best[3] if best else None
                    settle(row, key, page, box, lambda n: n, ok)
                count(row["status"]); res["rows"].append(row)
            for county in order:
                key = f"{folder}|{src.stem}|{county}|run{ri + 1}"
                if key not in seen:
                    seen[key] = 1; row = {"key": key, "what": src.stem, "county": county, "page": None, "status": "line not found by the machine", "run": ri + 1, "numbers_usual_on_a_line": usual}
                    if key in read_by_eye:
                        e = read_by_eye[key]; row["read_by_eye"] = e
                        srow = set(x for r in (table[2].get(county, []) if table else []) for x in r)
                        row["status"] = "could not be read by eye" if e is None else "same (by eye)" if len(e) == usual and all(x in srow for x in e) else "differs (by eye)"
                    count(row["status"]); res["rows"].append(row)
    crops = out / "crops"; crops.mkdir(exist_ok=True)
    for row in res["rows"]:
        if row["status"] in ("to read by eye", "readers disagree"):
            l, t, r, b = row["box"]; safe = re.sub(r"[^A-Za-z0-9]+", "_", row["key"])
            row["cutout"] = str(crops / f"{safe}.png")
            if not Path(row["cutout"]).exists():
                subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-f", str(row["page"]), "-l", str(row["page"]), "-x", "0", "-y", str(max(0, t - 45)), "-W", str(int(8.6 * dpi)), "-H", str(b - t + 90),
                                "-singlefile", str(src), str(crops / safe)], check=True)
    dst = root / "_derived" / "reconcile_sov_scans"; dst.mkdir(parents=True, exist_ok=True)
    res["counts"] = {k: v for k, v in res["counts"].items() if v}
    (dst / f"{folder}__{src.stem}.json").write_text(json.dumps(res, indent=1))
    print(folder, pdf, "| totals lines", len(found), "| runs", len(runs), "|", res["counts"], "|", [(r["run"], r["counties"], r["measures"]) for r in res.get("runs", [])])


def summary(root):
    tot = collections.Counter()
    for f in sorted((root / "_derived" / "reconcile_sov_scans").glob("*__*.json")):
        r = json.loads(f.read_text()); c = collections.Counter(x["status"] for x in r["rows"]); tot.update(c)
        print(f"{r['election']} {r['supplement_scan'][:52]:52s} rows {sum(c.values()):4d} | " + "; ".join(f"{k} {v}" for k, v in c.most_common()))
    print("ALL", sum(tot.values()), dict(tot.most_common()))


def main():
    if sys.argv[1] == "summary":
        return summary(Path(sys.argv[2]))
    mode, root, work, folder, pdf = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    opt = {a.split("=")[0]: a.split("=", 1)[1] for a in sys.argv[6:] if a.startswith("--") and "=" in a}
    dpi = int(opt.get("--dpi", 300))
    if mode == "ocr":
        ocr(root, work, folder, pdf, dpi)
    elif mode == "again":
        again(root, work, folder, pdf)
    else:
        compare(root, work, folder, pdf, opt.get("--eye"), dpi, opt.get("--lines"))


if __name__ == "__main__":
    main()
