"""Poland, European Parliament 2014 (25 May 2014), votes for lists by polling commission (PKW archive site pe2014.pkw.gov.pl, "Pliki do pobrania").
arg: "pl-nat-2014-05-25". Reads pe2014-gl-lis-obw.zip (member pe2014-gl-lis-obw.xls, old Excel, read with _xls.py; one row per commission) and, for the
check, pe2014-gl-lis-woj.zip (pe2014-gl-lis-woj.xls, one row per voivodeship).
A poll is one row: gmina TERYT ("TERYT", six digits, text) + "Nr obw."; id "<TERYT>|<Nr obw.>" (unique). The commissions abroad (174, TERYT 149901,
"Zagranica") and on ships (5) are rows like any other.
Rows dropped: none; the file has no total rows (every row has a TERYT and a commission number).
Options: the 12 list columns (every column after "Głosy ważne"), file order, names as published with the committee number, the trailing no-break space
removed. A blank cell means the committee has no list in that EP district: NaN, not 0 (committees 10, 11 and 12 are blank in many districts; real zeros
also occur). The first nine committees have no blank cell in the file.
Municipality: TERYT. Ballot style: the EP district ("Nr okr.", 1..13), since lists differ by district. Type of poll: README rule 5 for lists with several
styles, the type is the style (every district has over 150 commissions). The file's own "Rodzaj obwodu" column (powszechny, szpital, zagraniczny, ...)
is not used for the type; its published counts are in facts["types_raw"]. Kind: lists, ref None.
`facts` has the sums over every file row against the publisher's voivodeship file: valid votes and each list, per voivodeship.
"""
import zipfile
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("_xls", Path(__file__).resolve().parent / "_xls.py")
_xls = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(_xls)

TITLE = {"pl-nat-2014-05-25": "Poland, European Parliament, 25 May 2014, list votes by polling commission"}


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


def read(root, arg="pl-nat-2014-05-25"):
    f = Path(root) / arg
    t = _sheet(f / "pe2014-gl-lis-obw.zip", "pe2014-gl-lis-obw.xls")
    w = _sheet(f / "pe2014-gl-lis-woj.zip", "pe2014-gl-lis-woj.xls")
    cols = list(t.columns)
    opts_raw = cols[cols.index("Głosy ważne") + 1:]
    opts = [c.replace("\xa0", " ").strip() for c in opts_raw]
    assert [c.replace("\xa0", " ").strip() for c in w.columns[list(w.columns).index("Głosy ważne") + 1:]] == opts
    dead = t["TERYT"].isna() | t["Nr obw."].isna() | t["Głosy ważne"].isna()
    d = t.loc[~dead].reset_index(drop=True)
    ids = (d["TERYT"].astype(str) + "|" + d["Nr obw."].astype(int).astype(str)).tolist()
    assert len(set(ids)) == len(ids), "poll ids repeat"
    V = np.column_stack([pd.to_numeric(d[c], errors="coerce").to_numpy(float) for c in opts_raw])
    style = d["Nr okr."].astype(int).astype(str).tolist()
    cnt = pd.Series(style).value_counts()
    grp = [s if cnt[s] >= 150 else "other types" for s in style]
    code = d["TERYT"].astype(str).str[:2]
    valid = pd.to_numeric(d["Głosy ważne"]).to_numpy(float)
    dv, dl = {}, {}
    wcols = {c.replace("\xa0", " ").strip(): c for c in w.columns}
    for k, wc in enumerate(w["TERYT"].astype(str)):
        m = (code == wc).to_numpy()
        pv = float(pd.to_numeric(w["Głosy ważne"]).iloc[k])
        if np.nansum(valid[m]) != pv:
            dv[wc] = float(np.nansum(valid[m]) - pv)
        for j, o in enumerate(opts):
            pw = float(pd.to_numeric(w[wcols[o]]).iloc[k])
            ours = float(np.nansum(V[m, j]))
            if not (ours == pw or (np.isnan(pw) and ours == 0)):
                dl[f"{wc} / {o}"] = ours - pw
    raw = d["Rodzaj obwodu"].astype(str).value_counts()
    facts = {"rows_in_file": int(len(t)), "rows_dropped": int(dead.sum()), "polls_published_count_in_voivodeship_file": float(pd.to_numeric(w["L. obw."]).sum()),
             "abroad_commissions_in_file": int((d["TERYT"].astype(str) == "149901").sum()),
             "valid_votes_file": float(np.nansum(valid)), "valid_votes_publisher_voivodeships": float(pd.to_numeric(w["Głosy ważne"]).sum()),
             "voivodeship_valid_vote_differences": dv, "voivodeship_by_list_differences": dl,
             "list_sums_equal_publisher": not dv and not dl, "sum_of_lists_equals_valid_votes": bool(np.nansum(V) == np.nansum(valid)),
             "districts": int(cnt.shape[0]), "types_raw": {k: int(v) for k, v in raw.items()}}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": d["TERYT"].astype(str).tolist(), "grp": grp, "style": style,
            "contests": {"ep": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := _tn(d, "Liczba uprawnionych do głosowania", "Kart wyjęte z urn")) else {})}
