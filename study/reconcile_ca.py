"""Two editions of the same vote, every difference named (exploratory; PREREGISTRATION.md, dated line of 19 Dec 2026).
California: the certified Statement of Vote's county table of state measures against county sums of the Statewide
Database's precinct file (readers/us_ca_swdb.py).

  python -I reconcile_ca.py <data root> <folder name> <statement .txt made with pdftotext -layout> [...more pairs]
For each county row of each measure: same; exchanged (For and Against are the file's No and Yes); one figure differs;
both differ; or the county is not in the file. Prints counts and writes <data root>/_derived/reconcile/<folder>.json
(it names real counties, so it stays outside the repository)."""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "readers"))
import us_ca_swdb                                                                              # noqa: E402

COUNTIES = ["Alameda", "Alpine", "Amador", "Butte", "Calaveras", "Colusa", "Contra Costa", "Del Norte", "El Dorado", "Fresno", "Glenn", "Humboldt", "Imperial", "Inyo",
            "Kern", "Kings", "Lake", "Lassen", "Los Angeles", "Madera", "Marin", "Mariposa", "Mendocino", "Merced", "Modoc", "Mono", "Monterey", "Napa", "Nevada",
            "Orange", "Placer", "Plumas", "Riverside", "Sacramento", "San Benito", "San Bernardino", "San Diego", "San Francisco", "San Joaquin", "San Luis Obispo",
            "San Mateo", "Santa Barbara", "Santa Clara", "Santa Cruz", "Shasta", "Sierra", "Siskiyou", "Solano", "Sonoma", "Stanislaus", "Sutter", "Tehama", "Trinity",
            "Tulare", "Tuolumne", "Ventura", "Yolo", "Yuba"]
FIPS = {c: f"06{2 * i + 1:03d}" for i, c in enumerate(COUNTIES)}                           # California's county codes run in alphabetical order


def statement(txt):
    """-> {measure label: {county: (for, against)}} from the layout text of the Statement of Vote."""
    out, heads = {}, []
    for line in txt.splitlines():
        if re.match(r"^\s*(?:Proposition\s+(?:No\.\s*)?\d+[A-Z]?\s*)+$", line):                # a heading line: nothing but measure names
            heads = re.findall(r"Proposition\s+(?:No\.\s*)?(\d+[A-Z]?)\b", line); continue
        if re.search(r"\bProposition\b|\bGovernor\b|\bSenator\b|\bDistrict\b|\bRecall\b", line) and not re.match(r"^\s*[A-Z][a-z]+(?: [A-Z][a-z]+)*\s{2,}[\d,\s]+$", line):
            heads = []; continue                                                              # any other heading ends the measure table
        m = re.match(r"^\s*([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*)\s{2,}([\d,\s]+)$", line)
        if not m or m.group(1) not in FIPS or not heads:
            continue
        nums = [int(x.replace(",", "")) for x in m.group(2).split()]
        per = len(nums) // len(heads) if len(nums) % len(heads) == 0 else 0
        if per < 2:
            continue
        for k, q in enumerate(heads):
            out.setdefault(q, {})[m.group(1)] = (nums[k * per], nums[k * per + 1])           # the last table under a 'Proposition No.' heading is the county table
    return out


def main():
    root = Path(sys.argv[1]); pairs = sys.argv[2:]
    dst = root / "_derived" / "reconcile"; dst.mkdir(parents=True, exist_ok=True)
    for folder, txt in zip(pairs[::2], pairs[1::2]):
        t = us_ca_swdb.read(root, folder); S = statement(Path(txt).read_text(errors="replace"))
        labels = t["facts"]["question_labels"]; muni = np.asarray([str(x) for x in t["muni"]], object); have = set(muni)
        res = {"file": t["name"], "measures_in_statement": sorted(S), "measures_in_file": labels, "rows": [], "counts": {}}
        for c, lab in zip(t["contests"], labels):
            q = lab.replace("Prop ", "").strip()
            if q not in S:
                res["counts"]["measure not found in the statement text"] = res["counts"].get("measure not found in the statement text", 0) + 1; continue
            V = np.asarray(t["contests"][c]["V"], float)
            for county, (f, a) in S[q].items():
                code = FIPS[county]
                if code not in have:
                    kind, y, n = "county not in the file", None, None
                else:
                    y, n = int(np.nansum(V[muni == code, 0])), int(np.nansum(V[muni == code, 1]))
                    kind = ("same" if (y, n) == (f, a) else "exchanged" if (y, n) == (a, f) and f != a else
                            "one figure differs" if (y == f) != (n == a) else "both differ")
                res["counts"][kind] = res["counts"].get(kind, 0) + 1
                if kind != "same":
                    res["rows"].append({"measure": q, "county": county, "statement_for": f, "statement_against": a, "file_yes": y, "file_no": n, "kind": kind})
        (dst / f"{t['name']}.json").write_text(json.dumps(res, indent=1))
        print(t["name"], "| measures matched", len([l for l in labels if l.replace('Prop ', '').strip() in S]), "of", len(labels), "|", res["counts"], flush=True)


if __name__ == "__main__":
    main()
