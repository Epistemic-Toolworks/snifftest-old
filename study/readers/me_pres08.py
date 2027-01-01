"""Montenegro, presidential election of 6 Apr 2008 (one round), State Election Commission (DIK, cik.me): "Ukupni rezultati za izbor predsjednika Crne Gore i po svakom
birackom mjestu" (decision no. 317 of 10 Apr 2008), a PDF of 33 pages: one table, one line per polling station.
arg: "me-nat-2008-04-06" (the folder name). The PDF is turned into text with the system tool `pdftotext -layout` (poppler; the reader looks it up with shutil.which and fails if it is
missing); nothing is run from inside the data folder. Lines are read by pattern, not by position on the page.
Layout of a line: station number (may carry a letter, "6-A"), station name, then 13 numbers with comma thousands marks: Upisan (registered), Primljeno, Neupotrijebljeno, Upotrijebljeno, Kontrolnih kupona,
Glasali van biracakog mjesta, Glasali na birackom mjestu, Nevazeci, Vazeci (valid), then the 4 candidates in the file's order (Nebojsa Medojevic, Andrija Mandic, Srdjan Milic, Filip Vujanovic). A municipality
HEADER line (name in capitals, no number) carries the municipality's total in the same 13 columns. The last line, "ZATVORI (Zbirno 3 bira cka mjesta)" (the prisons, one line for three stations), has only 12 numbers (see below).
A poll: a station line: municipality | label | name (unique, asserted). The prisons' line is one poll of its own (id "ZATVORI", type "separate"). Rows dropped: the municipality header lines (they hold the totals; counted in facts), page numbers, the heading text.
Options = the 4 candidates; invalid ballots are not options. Kind: lists (one national round with more than two candidates). ref None. Style "all". Municipality = the block's. Type of poll: stations "ordinary", the prisons line "separate";
a type with under 150 polls is written "other types" (README rule 5).
Oddities kept as published: the Podgorica header line shows "###" (a spreadsheet overflow) in the invalid-ballots cell: read as blank for that cell of that header line only (the header is not a poll). The ZATVORI line has 12 numbers
instead of 13 (one column missing; I read the last four as the candidates and the number before them as valid, and facts shows whether they add up).
Totals: the municipality header lines. facts compares my station sums with them (valid ballots and every candidate) and lists stations where the candidates do not add to Vazeci."""
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

FILE = {"me-nat-2008-04-06": "20080410_ukupni-rezultati-2008.pdf"}
CANDS = ["Nebojsa Medojevic", "Andrija Mandic", "Srdjan Milic", "Filip Vujanovic"]
NUM = r"(?:-?\d{1,3}(?:,\d{3})*|\d+|###)"
ST = re.compile(r"^\s*(\d+[A-Za-z\-]*)\s+(.+?)\s{2,}(" + NUM + r"(?:\s+" + NUM + r"){12})\s*$")
HD = re.compile(r"^\s*([^\d\s#][^\d#]*?)\s{2,}(" + NUM + r"(?:\s+" + NUM + r"){12})\s*$")
ZT = re.compile(r"^\s*(ZATVORI.*?)\s{2,}(" + NUM + r"(?:\s+" + NUM + r"){11})\s*$")


def _n(t):
    return np.nan if t == "###" else float(t.replace(",", ""))


def read(root, arg="me-nat-2008-04-06"):
    exe = shutil.which("pdftotext")
    if exe is None:
        raise RuntimeError("pdftotext (poppler) is needed to read this PDF")
    txt = subprocess.run([exe, "-layout", str(Path(root) / arg / FILE[arg]), "-"], capture_output=True, text=True, check=True).stdout
    ids, mun, typ, V, valid = [], [], [], [], []
    reg, vot = [], []
    hdr = {}
    muni = None
    ignored = 0
    for line in txt.split("\n"):
        if not line.strip():
            continue
        m = ZT.match(line)
        if m:
            v = [_n(t) for t in m.group(2).split()]
            ids.append("ZATVORI"); mun.append("ZATVORI"); typ.append("separate")
            V.append(v[-4:]); valid.append(v[-5]); reg.append(np.nan); vot.append(np.nan); continue   # 12-number line: columns unclear, no turnout figures
        m = ST.match(line)
        if m and muni is not None:
            v = [_n(t) for t in m.group(3).split()]
            ids.append(f"{muni}|{m.group(1)}|{m.group(2).strip()}"); mun.append(muni); typ.append("ordinary")
            V.append(v[9:13]); valid.append(v[8]); reg.append(v[0]); vot.append(v[5] + v[6]); continue   # Upisan; voters = Glasali van biracakog mjesta + Glasali na birackom mjestu (people who voted; equals Upotrijebljeno, ballots used, at every station)
        m = HD.match(line)
        if m:
            muni = m.group(1).strip()
            hdr[muni] = [_n(t) for t in m.group(2).split()]; continue
        ignored += 1
    V = np.array(V, float); v = np.array(valid, float); mu = np.array(mun)
    assert len(set(ids)) == len(ids), [i for i in ids if ids.count(i) > 1][:5]
    types = np.array(typ, dtype=object)
    for t in set(typ):
        if (types == t).sum() < 150:
            types[types == t] = "other types"
    sums = V.sum(axis=1)
    bad = [(ids[i], float(sums[i]), float(v[i])) for i in range(len(ids)) if sums[i] != v[i]]
    diffs = []
    for m_, h in hdr.items():
        sel = mu == m_
        dv = float(v[sel].sum() - h[8]); dl = V[sel].sum(axis=0) - np.array(h[9:13])
        if dv != 0 or (dl != 0).any():
            diffs.append({"header": m_, "valid_difference": dv, "candidate_differences": [float(x) for x in dl]})
    facts = {"polls": len(ids), "municipality_header_lines": len(hdr), "text_lines_not_read_as_data": ignored,
             "polls_by_type": {k: int((types == k).sum()) for k in set(types)}, "blank_cells_in_counts": int(np.isnan(V).sum()),
             "stations_where_candidates_differ_from_valid": len(bad), "first_such(id, sum, valid)": bad[:6],
             "header_total_differences": diffs, "valid_total_mine": int(np.nansum(v)), "candidate_totals_mine": [int(x) for x in V.sum(axis=0)],
             "publisher_national_total": "none printed; municipality header lines only", "unopposed_races_left_out": []}
    return {"turnout": {"registered": np.array(reg, float), "voters": np.array(vot, float)},
            "name": arg, "tested_on": "Montenegro, presidential election, 6 Apr 2008, by polling station (PDF)",
            "kind": "lists", "ids": ids, "muni": mun, "grp": list(types), "style": ["all"] * len(ids),
            "contests": {"lists": {"opts": CANDS, "V": V, "ref": None}}, "facts": facts}
