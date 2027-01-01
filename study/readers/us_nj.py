"""New Jersey Division of Elections, 2020 general election (2020-11-03), results by municipality. arg: us-nj-2020-11-03.

Files (inside the folder): 2020-official-general-results-president-<county>.pdf and ...-us-senate-<county>.pdf, one PDF per
county (21), each a table of the county's municipalities with one column per candidate (the publisher's own files; text is read
with pdftotext -layout). Reference files: 2020-official-general-results-president.pdf and ...-us-senate.pdf (the "Official List":
one tally per candidate per county).
The lowest level New Jersey publishes in a file is the municipality (565 rows). The statewide public questions (1, 2, 3) are
published only by county (21 rows each), so they are not read. There is no precinct or district file.
Kind: mixed (President and U.S. Senate). Style "all".
Type of poll: the files have no column for it. Six counties (Burlington, Cape May, Gloucester, Monmouth, Morris, Sussex) end
their table with a county-wide row named "Federal Overseas" ("Federal Oversees", "Federal/Overseas"): ballots of overseas
voters, not a municipality. Those rows stay as polls with the type "Federal Overseas" (rule 1; as us_wa.py does for its
"Military" rows); every other row is "municipality".
Poll: county + municipality name as the President file prints it; the Senate file spells some names differently (Twp / Twp., Township, typos) and is joined to it by position inside the county (same rows, same order; the check is in facts).
Municipality (rule 3, the smallest published area above the poll): the county, since the poll is itself the municipality.
Rows dropped: the "COUNTY TOTAL" / "Total" row at the end of each county table (the publisher's county total; used as the check).
Page headers repeat on each page of a county file and are not data. The page header reads "November 8, 2016" on two president
files, Bergen and Burlington (a slip in the publisher's template; they are headed "General Election Results" and carry the 2020
candidates); the other 19 read "November 3, 2020". The Sussex and Union files are the publisher's amended ones (footnote: based
on information received after the results were certified on 7 December 2020; footer 3/26/2021); the Official List in the folder
is dated 10/14/2021 and agrees with them.
Options: candidates as the county tables name them, in the order of the table (Biden, Trump, ... ; Booker, Mehta, ...).
Write-in votes are not published in these files. No blank count cells were found (every row has a number in every column).
Totals: facts compares, per county and candidate, the sum of the municipality rows with the county total row of the same PDF,
and the sum of the county totals with the tally in the Official List PDF; differences are listed."""
import re
import subprocess
from pathlib import Path

import numpy as np

COUNTIES = ["atlantic", "bergen", "burlington", "camden", "capemay", "cumberland", "essex", "gloucester", "hudson", "hunterdon",
            "mercer", "middlesex", "monmouth", "morris", "ocean", "passaic", "salem", "somerset", "sussex", "union", "warren"]
NUM = re.compile(r"^\s*(\S.*?)\s{2,}((?:[\d,]+\s*)+)$")


def _txt(p):
    return subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, text=True, check=True).stdout


def _county(p):
    t = _txt(p)
    lines = t.splitlines()
    i = next(k for k, l in enumerate(lines) if re.search(r"County\s*$", l))
    hdr = next(l for l in lines[i + 1:] if l.strip() and "MUNICIPALITIES" not in l)
    names = [x.strip() for x in re.split(r"\s{2,}", hdr.strip())]
    rows, total = [], None
    for l in lines:
        m = NUM.match(l)
        if not m:
            continue
        vals = [int(x.replace(",", "")) for x in m.group(2).split()]
        lab = m.group(1).strip()
        if len(vals) != len(names):
            continue
        if re.fullmatch(r"(COUNTY TOTAL|Total)", lab, re.I):
            total = vals
        else:
            rows.append((lab, vals))
    return names, rows, total


def _official(p):
    """Official List: candidate (letters only, upper) -> ({county: tally}, statewide Total)."""
    out, cur, grab, prev = {}, None, False, None
    for l in _txt(p).splitlines():
        if re.match(r"^Name\s+Address", l):
            grab = True; continue
        if grab and l.strip():
            cur = re.sub(r"[^A-Z]", "", re.split(r"\s{2,}", l.strip())[0].replace("(w)", "").upper()); out[cur] = [{}, None]; grab = False; prev = cur; continue
        if cur and not out[cur][0] and re.match(r"^[A-Z]+\s{2,}", l):
            out.pop(cur); cur = cur + re.sub(r"[^A-Z]", "", l.split("  ")[0].upper()); out[cur] = [{}, None]; continue
        m = re.match(r"^\s{30,}(ATLANTIC|BERGEN|BURLINGTON|CAMDEN|CAPE MAY|CUMBERLAND|ESSEX|GLOUCESTER|HUDSON|HUNTERDON|MERCER|MIDDLESEX|MONMOUTH|MORRIS|OCEAN|PASSAIC|SALEM|SOMERSET|SUSSEX|UNION|WARREN)\b(?:\s+[A-Z][A-Z ,.'!-]*?)?\s{2,}([\d,]+)\s*$", l)
        if m and cur:
            out[cur][0][m.group(1).strip()] = int(m.group(2).replace(",", ""))
        m = re.match(r"^\s{30,}Total\s+([\d,]+)\s*$", l)
        if m and cur:
            out[cur][1] = int(m.group(1).replace(",", ""))
    return out


def read(root, arg):
    d = Path(root) / arg
    contests, ids, muni, facts = {}, None, None, {"counties": {}}
    allrows = {}; labs = {}
    for office, key in (("President", "president"), ("U.S. Senate", "us-senate")):
        names = None; keys, mat = [], []
        offc = _official(d / f"2020-official-general-results-{key}.pdf")
        tot_by_cand = {}
        for c in COUNTIES:
            nm, rows, total = _county(d / f"2020-official-general-results-{key}-{c}.pdf")
            if names is None:
                names = nm
            assert nm == names, (key, c, nm)
            a = np.array([v for _, v in rows], float)
            diff = (a.sum(axis=0) - np.array(total)) if total else None
            facts["counties"][f"{office}/{c}"] = {"municipality_rows": len(rows), "sum_minus_county_total_row": None if diff is None else [int(x) for x in diff]}
            for lab, v in rows:
                keys.append(f"{c}|{lab}"); mat.append(v)
            labs.setdefault(office, {})[c] = [l for l, _ in rows]
            for j, n in enumerate(names):
                tot_by_cand.setdefault(n, {})[c] = total[j] if total else None
        allrows[office] = (keys, np.array(mat, float), names)
        up = {k: v for k, v in offc.items()}
        cmp_ = {}
        for n in names:
            o = up.get(re.sub(r"[^A-Z]", "", n.upper()))
            if o is None:
                cmp_[n] = "candidate not found in Official List"; continue
            bad = {cc: [tot_by_cand[n].get(cc), o[0].get(cc.upper().replace("CAPEMAY", "CAPE MAY"))] for cc in COUNTIES
                   if tot_by_cand[n].get(cc) != o[0].get(cc.upper().replace("CAPEMAY", "CAPE MAY"))}
            st = sum(tot_by_cand[n].values())
            cmp_[n] = {"statewide_sum_of_county_totals": st, "official_list_total": o[1], "counties_differing": bad}
        facts[f"{office}_county_totals_vs_official_list"] = cmp_
    keys = allrows["President"][0]
    # the two offices spell some municipality names differently (Twp / Twp., Township, typos): rows are matched by position inside
    # the county (same count, same alphabetical order); the loose name match is checked and the spelling differences listed
    norm = lambda x: re.sub(r"[^a-z]", "", x.lower())[:4]
    spell, loose_bad = 0, []
    for c in COUNTIES:
        a, b = labs["President"][c], labs["U.S. Senate"][c]
        assert len(a) == len(b), c
        for x, y in zip(a, b):
            if x != y:
                spell += 1
            if norm(x) != norm(y):
                loose_bad.append((c, x, y))
    facts["rows_matched_by_position_with_different_spelling"] = spell
    facts["rows_matched_by_position_failing_loose_name_check"] = loose_bad
    assert len(allrows["U.S. Senate"][0]) == len(keys)
    assert len(set(keys)) == len(keys)
    for o, (k, M, names) in allrows.items():
        contests[o] = {"opts": names, "V": M, "ref": "U.S. Senate" if o == "President" else "President"}
    lab_county = [k.split("|")[0] for k in keys]
    # type of poll by the row's own name: a county-wide "Federal Overseas" row (spelt three ways) is not a municipality
    grp = ["Federal Overseas" if re.sub(r"[^a-z]", "", k.split("|")[1].lower()).startswith("federal") else "municipality" for k in keys]
    facts["federal_overseas_rows_kept_as_polls_of_their_own_type"] = [k for k, g in zip(keys, grp) if g != "municipality"]
    facts["municipality_rows"] = grp.count("municipality")
    facts["polls"] = len(keys)
    facts["sum_minus_county_total_all_zero"] = all(v["sum_minus_county_total_row"] and not any(v["sum_minus_county_total_row"]) for v in facts["counties"].values())
    return {"name": arg, "tested_on": "United States, New Jersey, 2020-11-03: President and U.S. Senate, by municipality (county PDF tables)",
            "kind": "mixed", "ids": keys, "muni": lab_county, "grp": grp, "style": ["all"] * len(keys),
            "contests": contests, "facts": facts}
