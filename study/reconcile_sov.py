"""Two documents from one office, set side by side (exploratory; PREREGISTRATION.md, dated line of 19 Dec 2026).

California's Secretary of State publishes, for each statewide election, a Statement of Vote (votes by county) and a
Supplement to the Statement of Vote (each county's totals, then its districts). The same county figure is in both.
This reads the layout text of both (made with `pdftotext -layout`) and names every difference.

  python -I reconcile_sov.py <data root> [<election folder name> ...]      folders are in <data root>/us-ca-sov-pairs/
For state measures it compares each county's Yes and No by measure number. For the top contests (President, Governor,
United States Senator) it compares each county's row of numbers in order. Each county row is one of: same; exchanged
(the two figures are each other's); exchanged, nearly (each is close to the other's and far from its own); one figure
differs; several differ; not compared (the two layouts do not line up).

It also adds up, inside the Supplement, each county's supervisorial districts (they divide the whole county) and sets
the sum beside the "County Totals" line printed above them (with or without the extra rows, whichever reproduces it). That gives three readings of one figure: the Statement
(S), the Supplement's totals line (T) and the Supplement's districts added up (P). Where they are not all equal the
row is named by who stands alone: "statement alone" (T = P, S differs), "totals line alone" (S = P, T differs),
"districts alone" (S = T, P differs) or "all three differ". The district sum includes the rows the Supplement prints
beside the numbered districts ("unapportioned Supervisorial District", "Supervisorial Districts Multiple").

Changed on 19 Dec 2026 after an independent review found rows silently left out: a county row may now carry a
negative number, a footnote letter after the name, or no space before the first number; a county heading may carry a
footnote mark; the extra district rows are added; a contest table is classed by its file name first and paired with
the Supplement table that shares most of its numbers, and a pair that does so in fewer than half the counties is
refused (a different contest); a row
found in one document only, and a row whose numbers do not line up, is listed instead of dropped.

Changed again the same day after a second review: the Supplement prints, inside a county's block, rows that its
"County Totals" line may leave out ("Unapportioned Absentee", "Unapportioned area of the county", "Multiple Districts",
"No Matching Supervisorial District"), and district lines that cover the whole county (Congressional, Senate, Assembly,
Board of Equalization). Every labelled line of a block is now read. Each row that differs is given one more name,
"supplement_itself": the Supplement's own extra rows make up the difference; or another district line of its block
carries the Statement's figure; or nothing in the Supplement carries the Statement's figure.
Prints counts and writes <data root>/_derived/reconcile_sov/<folder>.json. It names real counties, so its output stays
outside the repository. Nothing here decides which document is right: that needs a source outside the office."""
import difflib
import json
import re
import sys
from pathlib import Path

COUNTIES = ["Alameda", "Alpine", "Amador", "Butte", "Calaveras", "Colusa", "Contra Costa", "Del Norte", "El Dorado", "Fresno", "Glenn", "Humboldt", "Imperial", "Inyo",
            "Kern", "Kings", "Lake", "Lassen", "Los Angeles", "Madera", "Marin", "Mariposa", "Mendocino", "Merced", "Modoc", "Mono", "Monterey", "Napa", "Nevada",
            "Orange", "Placer", "Plumas", "Riverside", "Sacramento", "San Benito", "San Bernardino", "San Diego", "San Francisco", "San Joaquin", "San Luis Obispo",
            "San Mateo", "Santa Barbara", "Santa Clara", "Santa Cruz", "Shasta", "Sierra", "Siskiyou", "Solano", "Sonoma", "Stanislaus", "Sutter", "Tehama", "Trinity",
            "Tulare", "Tuolumne", "Ventura", "Yolo", "Yuba"]
SET = set(COUNTIES)
HEAD = re.compile(r"^\s*(?:Proposition\s+(?:No\.\s*)?\d+[A-Z]?\s*)+$")                       # a heading line: nothing but measure names
NUM = r"-?(?:\d{1,3}(?:,\d{3})+|\d+)"
NUMS = r"(" + NUM + r"(?:\s+" + NUM + r")*)"
ROW = re.compile(r"^\s*(" + "|".join(sorted(COUNTIES, key=len, reverse=True)) + r")(?: [a-z*]| ?\*)?\s*" + NUMS + r"\s*$")   # statement: county (a footnote letter allowed), then numbers
TOT = re.compile(r"^\s*County Totals?\s+" + NUMS + r"\s*$")                                   # supplement: a county's totals
CTY = re.compile(r"^\s*([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*) County(?:\d+|\*|\b).*$")             # a footnote mark may follow "County"
OTHER = re.compile(r"\bProposition\b|\bGovernor\b|\bSenator\b|\bDistrict\b|\bRecall\b|\bPresident\b|\bController\b|\bTreasurer\b|\bAttorney\b|\bSecretary\b|\bInsurance\b|\bSuperintendent\b|\bJustice\b")
SUP = re.compile(r"^\s*(?:Supervisorial District\s+\d+|unapportioned Supervisorial Districts?|Supervisorial Multiple Districts|Supervisorial Districts? Multiple)\s+" + NUMS + r"\s*$", re.I)   # supplement: one district of a county, or its unapportioned / multiple-districts row
NUMF = re.compile(NUM)
CONTEST = (("president", r"\bPresident"), ("governor", r"\bGovernor\b"), ("us senator", r"United States Senator|U\.?\s?S\.? Senat"))


def ints(s):
    return [int(x.replace(",", "")) for x in s.split()]


def read(path):
    """-> {"kind": statement|supplement|neither, "measures": {q: {county: (yes, no)}}, "rows": {county: [numbers of each row, in order]}, "contest": name or None}"""
    txt = path.read_text(errors="replace"); lines = txt.splitlines()
    n_tot = sum(1 for l in lines if TOT.match(l))
    kind = "supplement" if n_tot >= 40 else "statement"
    heads, county, measures, rows, saw_heads, parts, where, cur, seen_rows = [], None, {}, {}, False, {}, {}, None, False
    for line in lines:
        if kind == "supplement" and cur is not None and "%" not in line:
            toks = line.split(); n = cur["n"]; k = 0
            while k < len(toks) and NUMF.fullmatch(toks[-1 - k]):
                k += 1
            if k >= n and len(toks) > n:                                                    # a labelled line of this county's block with as many numbers as its totals line
                label = " ".join(toks[:-n]).lower(); nums = [int(t.replace(",", "")) for t in toks[-n:]]
                if re.match(r"supervisorial district \d+$", label):
                    cur["dist"].append(nums); continue
                if label.startswith("unapportioned"):
                    cur["unapp"].append(nums); continue
                if "multiple" in label or "no matching" in label:
                    if not cur["seen_other"] or "supervisorial" in label:
                        cur["multi"].append(nums)
                    continue
                if re.match(r"(congressional|senate|state senate|state assembly|assembly|board of equalization|state board)", label):
                    cur["other"].append(nums); cur["seen_other"] = True; continue
        if HEAD.match(line):
            heads = re.findall(r"Proposition\s+(?:No\.\s*)?(\d+[A-Z]?)\b", line); saw_heads = True; seen_rows = False; continue
        if kind == "supplement":
            m = CTY.match(line)
            if m and m.group(1) in SET:
                county = m.group(1); continue
            m = TOT.match(line)
            if not m or county is None:
                continue
            c, nums = county, ints(m.group(1)); cur = {"n": len(nums), "dist": [], "unapp": [], "multi": [], "other": [], "seen_other": False}; parts.setdefault(c, []).append(cur)
        else:
            m = ROW.match(line)
            if not m:
                if OTHER.search(line) and seen_rows:
                    heads = []                                                            # another heading, after rows have begun, ends the measure table
                continue
            c, nums = m.group(1), ints(m.group(2))
        rows.setdefault(c, []).append(nums); seen_rows = True
        if heads and len(nums) % len(heads) == 0 and len(nums) // len(heads) >= 2:
            per = len(nums) // len(heads)
            for k, q in enumerate(heads):
                if kind == "statement" or c not in measures.setdefault(q, {}):               # statement: the last table under a measure heading is the county table
                    measures.setdefault(q, {})[c] = (nums[k * per], nums[k * per + 1]); where.setdefault(q, {})[c] = (len(rows[c]) - 1, k * per)
    if len(rows) < 40:
        kind = "neither"
    top = " ".join(lines[:25]) + " " + path.name
    low = path.name.lower()
    by_name = "us senator" if ("senat" in low or "uss" in low) else "governor" if "gov" in low else "president" if "pres" in low else None
    contest = None if saw_heads else (by_name or next((name for name, pat in CONTEST if re.search(pat, top, re.I)), None))
    def col(rs, n):
        return [sum(c2) for c2 in zip(*rs)] if rs else [0] * n
    def rebuilt(b, t):                                                                    # the districts plus whichever of the extra rows reproduce the totals line, if any do
        if not b["dist"]:
            return None
        d, u, m = col(b["dist"], b["n"]), col(b["unapp"], b["n"]), col(b["multi"], b["n"])
        for e in ([0] * b["n"], m, u, [x + y for x, y in zip(u, m)]):
            if [x + y for x, y in zip(d, e)] == t:
                return t
        return [x + y + z for x, y, z in zip(d, u, m)]
    added = {c: [rebuilt(b, rows[c][i]) for i, b in enumerate(v)] for c, v in parts.items()} if kind == "supplement" else {}
    blocks = {c: [{"unapp": col(b["unapp"], b["n"]), "multi": col(b["multi"], b["n"]), "dist": col(b["dist"], b["n"]) if b["dist"] else None, "other": b["other"]} for b in v] for c, v in parts.items()} if kind == "supplement" else {}
    return {"kind": kind, "measures": measures if saw_heads else {}, "rows": rows, "contest": contest, "file": path.name, "added": added, "where": where, "blocks": blocks}


def itself(pairs, blk):
    """pairs: [(statement figure, totals-line figure, column in the block)] for the figures that differ. What does the rest of the Supplement's block say?"""
    if blk is None:
        return "no block read"
    extras = [[u + m for u, m in zip(blk["unapp"], blk["multi"])], blk["unapp"], blk["multi"]]
    for e in extras:
        if any(e[j] for _, _, j in pairs) and all(a == b + e[j] for a, b, j in pairs):
            return "its own extra rows make up the difference"
        if blk["dist"] is not None and any(e[j] for _, _, j in pairs) and all(a == blk["dist"][j] + e[j] for a, _, j in pairs):
            return "its own extra rows make up the difference"
    if blk["dist"] is not None and all(a == blk["dist"][j] for a, _, j in pairs):
        return "its districts add to the Statement's figure"
    if blk["other"] and all(any(o[j] == a for o in blk["other"]) for a, _, j in pairs):
        return "another district line carries the Statement's figure"
    return "nothing in it carries the Statement's figure"


def three(s, t, p):
    """Who stands alone among the Statement (s), the Supplement's totals line (t) and its districts added up (p)."""
    if p is None:
        return "no districts to add"
    if s == t == p:
        return "all agree"
    if t == p:
        return "statement alone"
    if s == p:
        return "totals line alone"
    return "districts alone" if s == t else "all three differ"


def name_pair(a, b):
    if a == b:
        return "same"
    if a == (b[1], b[0]) and a[0] != a[1]:
        return "exchanged"
    gap = abs(a[0] - a[1])
    if gap > 0 and abs(a[0] - b[1]) + abs(a[1] - b[0]) < 0.1 * gap and abs(a[0] - b[0]) > 0.5 * gap:
        return "exchanged, nearly"                                                        # each is close to the other's, and far from its own
    return "one figure differs" if (a[0] == b[0]) != (a[1] == b[1]) else "both differ"


def name_seq(a, b):
    """a: the statement's numbers for a county, b: the supplement's. Extra columns in one (write-ins) are allowed."""
    if a == b:
        return "same", []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False); diffs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            if i2 - i1 != j2 - j1:
                return "not compared", []
            diffs += [(a[i1 + k], b[j1 + k], j1 + k) for k in range(i2 - i1)]
    if not diffs:
        if sorted(a) == sorted(b):
            return "exchanged", []                                                           # same numbers, different places
        return ("same" if min(len(a), len(b)) >= 2 and sm.ratio() > 0.8 else "not compared"), []
    if len(diffs) == 2 and diffs[0][:2] == diffs[1][:2][::-1]:
        return "exchanged", diffs
    return ("one figure differs" if len(diffs) == 1 else "several differ"), diffs


def main():
    root = Path(sys.argv[1]); base = root / "us-ca-sov-pairs"
    folders = sys.argv[2:] or sorted(p.name for p in base.iterdir() if p.is_dir())
    dst = root / "_derived" / "reconcile_sov"; dst.mkdir(parents=True, exist_ok=True); grand = {}
    for folder in folders:
        docs = [read(p) for p in sorted((base / folder).glob("*.txt")) if p.name != "SOURCE.txt"]
        st = [d for d in docs if d["kind"] == "statement"]; su = [d for d in docs if d["kind"] == "supplement"]
        res = {"election": folder, "statement_files": [d["file"] for d in st], "supplement_files": [d["file"] for d in su], "counts": {}, "rows": [], "measures_compared": [], "contests_compared": []}

        def count(k):
            res["counts"][k] = res["counts"].get(k, 0) + 1
        A, B = {}, {}
        for d in st:
            for q, v in d["measures"].items():
                A.setdefault(q, {}).update({c: x for c, x in v.items() if c not in A.get(q, {})})
        for d in su:
            for q, v in d["measures"].items():
                for c in [c for c in v if c in B.get(q, {})]:
                    d["where"][q].pop(c, None)                                              # an earlier file already gave this row
                B.setdefault(q, {}).update({c: x for c, x in v.items() if c not in B.get(q, {})})
        for q in sorted(set(A) & set(B)):
            res["measures_compared"].append(q)
            for c in COUNTIES:
                if c not in A[q] or c not in B[q]:
                    count("measure row missing in one document")
                    res["rows"].append({"what": f"Proposition {q}", "county": c, "statement": list(A[q][c]) if c in A[q] else None, "supplement": list(B[q][c]) if c in B[q] else None, "kind": "in one document only", "three": "not read"}); continue
                k = name_pair(A[q][c], B[q][c]); count("measure: " + k)
                d = next(x for x in su if c in x["where"].get(q, {})); i, off = d["where"][q][c]; ad = d["added"].get(c, [None])[i] if i < len(d["added"].get(c, [])) else None
                P = None if ad is None else (ad[off], ad[off + 1]); w = three(tuple(A[q][c]), tuple(B[q][c]), P); count("measure, three readings: " + w)
                if k != "same" or w not in ("all agree", "no districts to add"):
                    row = {"what": f"Proposition {q}", "county": c, "statement": list(A[q][c]), "supplement": list(B[q][c]), "districts_added": None if P is None else list(P), "kind": k, "three": w}
                    if k != "same":
                        bl = d["blocks"].get(c, []); pairs = [(A[q][c][z], B[q][c][z], off + z) for z in (0, 1) if A[q][c][z] != B[q][c][z]]
                        row["supplement_itself"] = itself(pairs, bl[i] if i < len(bl) else None); count("measure rows that differ; the Supplement itself: " + row["supplement_itself"])
                    res["rows"].append(row)
        per_county = {}
        for x in res["rows"]:
            if x["kind"] not in ("same", "in one document only"):
                per_county[x["county"]] = per_county.get(x["county"], 0) + 1
        nq = len(res["measures_compared"]); res["whole_counties"] = sorted(c for c, n in per_county.items() if n >= max(2, 0.6 * nq))
        for x in res["rows"]:
            x["scope"] = "none" if x["kind"] in ("same", "in one document only") else "whole county" if x["county"] in res["whole_counties"] else "this row only"
            if x["scope"] != "none":
                count("measure rows that differ: " + x["scope"])
        for name, _ in CONTEST:
            a = [d for d in st if d["contest"] == name]; b = [d for d in su if d["contest"] == name]; used = set()
            for da in a:
                def flat(d, c):
                    return [n for r in d["rows"].get(c, []) for n in r]
                def alike(x, y):                                                           # most of the Supplement's numbers for the county are somewhere in the Statement's row
                    return bool(x and y) and len(set(y) & set(x)) >= 0.6 * len(set(y))
                score = {db["file"]: sum(1 for c in COUNTIES if alike(flat(da, c), flat(db, c))) for db in b if db["file"] not in used}
                best = max(score, key=score.get) if score else None
                if best is None or score[best] < len(COUNTIES) / 2:
                    res.setdefault("contest_pairs_refused", []).append({"contest": name, "statement_file": da["file"], "agreeing_counties_with_each_supplement_file": score}); count("contest table with no Supplement table for the same contest"); continue
                used.add(best); db = next(d for d in b if d["file"] == best); label = name if len(a) == 1 else f"{name} ({da['file']})"
                res["contests_compared"].append(label)
                for c in COUNTIES:
                    x, y = flat(da, c), flat(db, c)
                    if not x or not y:
                        count("contest row missing in one document")
                        res["rows"].append({"what": label, "county": c, "statement": x or None, "supplement": y or None, "kind": "in one document only"}); continue
                    k, diffs = name_seq(x, y)
                    if k == "not compared" and not set(y) <= set(x):
                        k = "differs, not lined up"                                         # some Supplement number is absent from the Statement row: read by hand
                    count("contest: " + k)
                    ad = db["added"].get(c, []); yp = [n for r in ad for n in r] if ad and all(r is not None for r in ad) else None
                    if yp is not None and len(yp) == len(y):
                        inner = [(y[j], yp[j]) for j in range(len(y)) if y[j] != yp[j]]; count("contest, totals line against districts: " + ("same" if not inner else "differ"))
                    else:
                        inner = None; count("contest, totals line against districts: no districts to add")
                    if k not in ("same", "not compared") or inner:
                        row = {"what": label, "county": c, "statement": x, "supplement": y, "kind": k, "differences": [list(d) + [None if yp is None or len(yp) != len(y) else yp[d[2]]] for d in diffs], "totals_line_against_districts": inner}
                        if diffs:
                            bl = db["blocks"].get(c, [])                                    # one flat block: the county's totals lines end to end
                            fb = None if not bl or sum(len(b["unapp"]) for b in bl) != len(y) else {"unapp": [v for b in bl for v in b["unapp"]], "multi": [v for b in bl for v in b["multi"]],
                                    "dist": None if any(b["dist"] is None for b in bl) else [v for b in bl for v in b["dist"]], "other": []}
                            if fb is not None:
                                start = 0
                                for b in bl:
                                    for o in b["other"]:
                                        fb["other"].append([None] * start + o + [None] * (len(y) - start - len(o)))
                                    start += len(b["unapp"])
                            row["supplement_itself"] = itself(diffs, fb); count("contest rows that differ; the Supplement itself: " + row["supplement_itself"])
                        res["rows"].append(row)
        (dst / f"{folder}.json").write_text(json.dumps(res, indent=1))
        for k, v in res["counts"].items():
            grand[k] = grand.get(k, 0) + v
        print(folder, "| measures", len(res["measures_compared"]), "| contests", ",".join(res["contests_compared"]) or "-", "|", res["counts"], flush=True)
    print("ALL", grand)


if __name__ == "__main__":
    main()
