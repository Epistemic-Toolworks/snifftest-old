"""Poland, Sejm 2015 (25 Oct 2015), votes for lists by polling commission (PKW archive site parlament2015.pkw.gov.pl, "Wyniki XLS").
arg: "pl-nat-2015-10-25". Reads 2015-gl-lis-obw.zip (member 2015-gl-lis-obw.xls, old Excel, read with _xls.py; one row per commission) and, for the
check, 2015-gl-lis-woj.zip (2015-gl-lis-woj.xls: one row per voivodeship). The Senate files of the same site are not read.
A poll is one row: gmina TERYT ("TERYT", six digits, text) + "Nr obw." (commission number in the gmina); id "<TERYT>|<Nr obw.>" (unique).
The commissions abroad and on ships are rows like any other (TERYT 149901, "Zagranica", 250 commissions, in Sejm district 19); the publisher's own
voivodeship file counts them inside the Mazowieckie row (see facts), so they are not dropped.
Rows dropped: none. There are no total rows in the file (all 27,859 rows have a TERYT and a commission number).
Options: the 17 list columns (every column after "Głosy ważne"), file order, names as published with the committee number ("1 - Komitet ...");
two committees carry the number 16 (German Minority; Obywatele do Parlamentu) and are two options. A blank cell means the committee has no list in
that Sejm district: NaN, not 0 (the file also holds real zeros). The file has no blank in "Głosy ważne" or in the first eight (national) lists.
Municipality: TERYT. Ballot style: the Sejm district ("Nr okr. Sejm", 1..41), since lists differ by district. Type of poll: README rule 5 for lists with
several styles, the type is the style, a type with fewer than 150 polls is "other types". The file has no type column. Kind: lists, ref None.
`facts` has the sums over every file row against the publisher's voivodeship file, per voivodeship, for valid votes and for each list.
"""
import zipfile
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

TITLE = {"pl-nat-2015-10-25": "Poland, Sejm, 25 October 2015, list votes by polling commission"}


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    return o or None


def _sheet(path, member):
    with zipfile.ZipFile(path) as z:
        rows = list(_xls.sheets(z.read(member)).values())[0]
    return pd.DataFrame(rows[1:], columns=rows[0])


def read(root, arg="pl-nat-2015-10-25"):
    f = Path(root) / arg
    t = _sheet(f / "2015-gl-lis-obw.zip", "2015-gl-lis-obw.xls")
    w = _sheet(f / "2015-gl-lis-woj.zip", "2015-gl-lis-woj.xls")
    cols = list(t.columns)
    iv = cols.index("Głosy ważne")
    opts = cols[iv + 1:]
    dead = t["TERYT"].isna() | t["Nr obw."].isna() | t["Głosy ważne"].isna()
    d = t.loc[~dead].reset_index(drop=True)
    ids = (d["TERYT"].astype(str) + "|" + d["Nr obw."].astype(int).astype(str)).tolist()
    assert len(set(ids)) == len(ids), "poll ids repeat"
    V = np.column_stack([pd.to_numeric(d[c], errors="coerce").to_numpy(float) for c in opts])
    style = d["Nr okr.\nSejm"].astype(int).astype(str).tolist()
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    code = d["TERYT"].astype(str).str[:2]
    valid = pd.to_numeric(d["Głosy ważne"]).to_numpy(float)
    wcode = w["TERYT"].astype(str)
    dv, dl = {}, {}
    for k, wc in enumerate(wcode):
        m = (code == wc).to_numpy()
        pv = float(pd.to_numeric(w["Głosy ważne"]).iloc[k])
        if np.nansum(valid[m]) != pv:
            dv[wc] = float(np.nansum(valid[m]) - pv)
        for j, o in enumerate(opts):
            pw = float(pd.to_numeric(w[o]).iloc[k]) if o in w.columns else float("nan")
            ours = float(np.nansum(V[m, j]))
            if not (ours == pw or (np.isnan(pw) and ours == 0)):
                dl[f"{wc} / {o}"] = ours - pw
    facts = {"rows_in_file": int(len(t)), "rows_dropped": int(dead.sum()), "polls_published_count_in_voivodeship_file": float(pd.to_numeric(w["L. obw."]).sum()),
             "abroad_commissions_in_file": int((d["TERYT"].astype(str) == "149901").sum()),
             "valid_votes_file": float(np.nansum(valid)), "valid_votes_publisher_voivodeships": float(pd.to_numeric(w["Głosy ważne"]).sum()),
             "voivodeship_valid_vote_differences": dv, "voivodeship_by_list_differences": dl,
             "list_sums_equal_publisher": not dv and not dl, "sum_of_lists_equals_valid_votes": bool(np.nansum(V) == np.nansum(valid)),
             "districts": int(cnt.shape[0])}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": d["TERYT"].astype(str).tolist(), "grp": grp, "style": style,
            "contests": {"sejm": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := _tn(d, "Liczba wyborców", "Karty wyjęte z urny")) else {})}
