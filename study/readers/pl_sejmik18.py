"""Poland, local elections 21 October 2018, voivodeship assemblies (sejmiki), list votes by polling commission (PKW archive site wybory2018.pkw.gov.pl,
"Dane w arkuszach"). arg: "pl-nat-2018-10-21". Reads, inside 2018-sejmiki.zip, 2018-sejmiki-po-obwodach.xlsx (one sheet, one row per commission; its sheet is
titled "2014-sejmiki-obwody", a typo of the publisher) and, for the check, 2018-sejmiki-po-województwach.xlsx (one row per voivodeship). The other files in the zip
(by gmina, powiat, district, the percentage versions, the town/village split) are not read. The zip member names are stored in a DOS code page, so members are found
by their ASCII endings ("po-obwodach.xlsx", "po-wojew", not "proc").
A poll is one row: gmina TERYT ("TERYT gminy", six digits, text) + "Nr obw."; id "<TERYT>|<Nr obw.>" (unique). There are no commissions abroad in a local election.
Rows dropped: none; there are no total rows (every row has a TERYT, a commission number and a valid-votes figure).
Options: the 28 committee columns (every column after "Liczba głosów ważnych"), names as published, file order; the same committee name in different voivodeships
is one option. A blank cell means the committee has no list in that district: NaN, not 0.
Municipality: TERYT. Ballot style: voivodeship + district ("<voivodeship> / okręg <Nr okr.>"), since lists differ by district (Nr okr. repeats across voivodeships).
Type of poll: README rule 5, the type is the style. (Four styles have under 150 commissions; they are NOT pooled into "other types", because that would put one type
inside four styles, which rule 5 forbids and _try.py flags: checker's fix, 19 Dec 2026.) The file's own "Typ obwodu" (stały, szpital, ...) is not used
for the type; its published counts are in facts["types_raw"]. Kind: lists, ref None.
`facts` compares, per voivodeship, valid votes and each committee's votes (sum over the file's rows) with the publisher's voivodeship file.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

TITLE = {"pl-nat-2018-10-21": "Poland, voivodeship assemblies (sejmiki), 21 October 2018, list votes by polling commission"}


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    return o or None


def _ld(z, name):
    wb = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    return pd.DataFrame(rows[1:], columns=rows[0])


def read(root, arg="pl-nat-2018-10-21"):
    z = zipfile.ZipFile(Path(root) / arg / "2018-sejmiki.zip")
    nm = z.namelist()
    t = _ld(z, [n for n in nm if n.endswith("po-obwodach.xlsx")][0])
    w = _ld(z, [n for n in nm if "po-wojew" in n and "proc" not in n][0])
    cols = list(t.columns)
    vc = "Liczba głosów ważnych"
    opts = cols[cols.index(vc) + 1:]
    assert [c for c in w.columns[list(w.columns).index(vc) + 1:]] == opts
    dead = t["TERYT\ngminy"].isna() | t["Nr obw."].isna() | t[vc].isna()
    d = t.loc[~dead].reset_index(drop=True)
    ids = (d["TERYT\ngminy"].astype(str) + "|" + d["Nr obw."].astype(int).astype(str)).tolist()
    assert len(set(ids)) == len(ids), "poll ids repeat"
    V = np.column_stack([pd.to_numeric(d[c], errors="coerce").to_numpy(float) for c in opts])
    style = (d["Województwo"].astype(str) + " / okręg " + d["Nr okr."].astype(int).astype(str)).tolist()
    cnt = pd.Series(style).value_counts()
    grp = list(style)
    valid = pd.to_numeric(d[vc]).to_numpy(float)
    wn = d["Województwo"].astype(str).to_numpy()
    dv, dl = {}, {}
    for k, name in enumerate(w["Województwo"].astype(str)):
        m = wn == name
        pv = float(pd.to_numeric(w[vc]).iloc[k])
        if np.nansum(valid[m]) != pv:
            dv[name] = float(np.nansum(valid[m]) - pv)
        for j, o in enumerate(opts):
            pw = float(pd.to_numeric(w[o]).iloc[k])
            ours = float(np.nansum(V[m, j]))
            if not (ours == pw or (np.isnan(pw) and ours == 0)):
                dl[f"{name} / {o}"] = ours - pw
    raw = d["Typ\nobwodu"].astype(str).value_counts()
    facts = {"rows_in_file": int(len(t)), "rows_dropped": int(dead.sum()), "polls_published_count_in_voivodeship_file": float(pd.to_numeric(w["L. obw."]).sum()),
             "valid_votes_file": float(np.nansum(valid)), "valid_votes_publisher_voivodeships": float(pd.to_numeric(w[vc]).sum()),
             "voivodeship_valid_vote_differences": dv, "voivodeship_by_committee_differences": dl,
             "list_sums_equal_publisher": not dv and not dl, "sum_of_lists_equals_valid_votes": bool(np.nansum(V) == np.nansum(valid)),
             "styles": int(cnt.shape[0]), "styles_under_150": int((cnt < 150).sum()), "types_raw": {k: int(v) for k, v in raw.items()}}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": d["TERYT\ngminy"].astype(str).tolist(), "grp": grp, "style": style,
            "contests": {"sejmik": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := _tn(d, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny")) else {})}
