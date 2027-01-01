"""Poland, Sejm 2019 (13 Oct 2019), votes for lists by polling commission (PKW "wyniki_gl_na_listy_po_obwodach_sejm").
arg: "pl-nat-2019-10-13". Reads wyniki_gl_na_listy_po_obwodach_sejm_csv.zip (';' separated, UTF-8) and, for the check,
wyniki_gl_na_listy_po_okregach_sejm_csv.zip (one row per Sejm district). The Senate file in the folder is not read.
A poll is one row: gmina TERYT ("Kod TERYT") + "Numer" (commission number in the gmina); id "<TERYT>|<Numer>".
Rows dropped: rows with an empty TERYT or no valid-votes figure (none found if facts says 0); there are no total rows in the file.
Options: the list columns (every column after "Liczba głosów ważnych oddanych łącznie na wszystkie listy kandydatów"), file order, names as
published (committee name + registration code). A blank cell means the committee has no list in that district: NaN, not 0.
Municipality: "Kod TERYT" (gmina). Ballot style: the Sejm district ("Okręg"), since lists differ by district.
Type of poll: README rule 5 for lists with several styles: the type is the style; a type with fewer than 150 polls is "other types".
The file's own "Typ obwodu" is kept in facts["types_raw"] only. Kind: lists, ref None.
`facts` has the sums per district and list against the publisher's district totals.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TITLE = {"pl-nat-2019-10-13": "Poland, Sejm, 13 October 2019, list votes by polling commission"}


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    return o or None


def _csv(path, member):
    with zipfile.ZipFile(path) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding="utf-8-sig", dtype=str)


def read(root, arg="pl-nat-2019-10-13"):
    base = Path(root) / arg
    t = _csv(base / "wyniki_gl_na_listy_po_obwodach_sejm_csv.zip", "wyniki_gl_na_listy_po_obwodach_sejm.csv")
    tot = _csv(base / "wyniki_gl_na_listy_po_okregach_sejm_csv.zip", "wyniki_gl_na_listy_po_okregach_sejm.csv")
    cols = list(t.columns)
    k = [i for i, c in enumerate(cols) if c.startswith("Liczba głosów ważnych oddanych łącznie")][0]
    opts = cols[k + 1:]
    valid = pd.to_numeric(t[cols[k]], errors="coerce")
    dead = t["Kod TERYT"].isna() | valid.isna()
    d = t.loc[~dead]
    V = d[opts].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    ids = (d["Kod TERYT"] + "|" + d["Numer"]).tolist()
    style = ("Okręg " + d["Okręg"]).tolist()
    sc = pd.Series(style).value_counts()
    grp = [s if sc[s] >= 150 else "other types" for s in style]
    # publisher's totals per district and list
    tk = {r["Numer okręgu"] if "Numer okręgu" in tot else r.iloc[0]: r for _, r in tot.iterrows()}
    diffs = []
    for dist, g in pd.DataFrame(V, columns=opts).groupby(d["Okręg"].to_numpy()):
        row = tk[dist]
        for c in opts:
            p = pd.to_numeric(row[c], errors="coerce")
            s = g[c].sum(min_count=1)
            if (np.isnan(p) != np.isnan(s)) or (not np.isnan(p) and p != s):
                diffs.append((dist, c[:40], None if np.isnan(s) else float(s), None if np.isnan(p) else float(p)))
    pub_valid = float(pd.to_numeric(tot[tot.columns[[i for i, c in enumerate(tot.columns) if c.startswith("Liczba głosów ważnych oddanych łącznie")][0]]], errors="coerce").sum())
    facts = {"rows_in_file": int(len(t)), "rows_dropped": int(dead.sum()), "polls": len(ids), "districts": int(d["Okręg"].nunique()),
             "valid_votes_polls": float(np.nansum(V)), "valid_votes_publisher_districts": pub_valid,
             "list_district_sums_differing_from_publisher": diffs[:20], "n_differences": len(diffs),
             "types_raw": {a: int(b) for a, b in d["Typ obwodu"].value_counts().items()}}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": d["Kod TERYT"].tolist(), "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := _tn(d, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny")) else {})}
