"""Helpers shared by the readers of the older French results files (fr_eu14.py, fr_leg12.py, fr_pres02.py, fr_ref00.py, fr_ref92.py).
Nothing here reads a data folder by itself; every function takes what it reads as an argument."""
import gzip
import io
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd


def path_of(d, f):
    """the file as published, or the same name with .gz where the study stored it compressed"""
    d = Path(d)
    return d / f if (d / f).exists() else d / (f + ".gz")


def read_long(path, names):
    """Ministere de l'Interieur bureau file: latin-1, ';' separated, no header row, a block of lines beginning "--" (the field list) that is skipped.
    Every row must have exactly len(names) fields. Returns (frame of strings, number of data rows)."""
    path = Path(path)
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="latin-1", newline="") as f:
        lines = [l for l in f if not l.startswith("--") and l.strip()]
    t = pd.read_csv(io.StringIO("".join(lines)), sep=";", header=None, dtype=str, keep_default_na=False, na_values=[""])
    assert t.shape[1] == len(names), (t.shape, "fields per row differ from the field list")
    t.columns = names
    return t, len(t)


def num(x):
    """a number from a workbook cell: numbers as they are, text like '28 499 487' (with no-break spaces) read as digits, blank as NaN"""
    if x is None or (isinstance(x, float) and x != x) or x == "":
        return np.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    return float(str(x).replace("\xa0", "").replace(" ", "").replace(",", "."))


def isnum(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and x == x


def code(x, width=2):
    """a department / constituency / canton code from a sheet or file: digits zero-padded, anything else (ZA, 2A) as text"""
    if isnum(x):
        return str(int(x)).zfill(width)
    s = str(x).strip()
    return s.zfill(width) if s.isdigit() else s


def fold(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def blocks(row, start, namepos):
    """[(panel, nuance, text at namepos, votes)] from a sheet row whose blocks are not of one width: a block is a panel number followed
    by a text cell; the votes are the first number after that; the texts in between are the nuance's neighbours (name at namepos)."""
    out = []
    j = start
    n = len(row)
    while j + 3 < n:
        if isnum(row[j]) and isinstance(row[j + 1], str) and row[j + 1].strip():
            k = j + 2
            while k < n and not isnum(row[k]):
                k += 1
            if k >= n:
                break
            names = [x for x in row[j + 2:k] if isinstance(x, str)]
            out.append((int(row[j]), str(row[j + 1]).strip(), names[namepos] if len(names) > namepos else "", float(row[k])))
            j = k + 3
        else:
            j += 1
    return out


def poll_type(dep):
    """type of poll from the department code: ZZ abroad, other Z* / 97* / 98* overseas, else mainland; under 150 polls = other types"""
    dd = pd.Series(list(dep)).astype(str)
    grp = np.where(dd == "ZZ", "abroad", np.where(dd.str.startswith(("Z", "97", "98")), "overseas", "mainland")).astype(object)
    vc = pd.Series(grp).value_counts()
    return np.where(pd.Series(grp).map(vc).to_numpy() >= 150, grp, "other types").astype(object)


def races_table(t, n):
    """t: one row per poll per candidate with columns i (poll number 0..n-1), style, nuance ('' if none), nmf (folded name), voix.
    One column per nuance in order of first appearance; a nuance carried by two or more candidates in a style, or a blank nuance, is not a column
    there: those votes go to 'other candidates'. Returns (options, matrix)."""
    cand = t.drop_duplicates(["style", "nuance", "nmf"])
    cnt = cand.groupby(["style", "nuance"]).size().rename("c")
    L = t.join(cnt, on=["style", "nuance"])
    L["lab"] = np.where((L.c == 1) & (L.nuance != ""), L.nuance, "other candidates")
    order = [v for v in L.sort_values("i", kind="stable").lab.drop_duplicates() if v != "other candidates"] + ["other candidates"]
    P = L.groupby(["i", "lab"]).voix.sum(min_count=1).unstack("lab").reindex(index=range(n), columns=order)
    return order, P.to_numpy(float)


def compare(mine, pub, cols):
    """mine, pub: frames indexed by the same kind of key with the columns cols. Returns (count of keys differing per column, first 40 details)"""
    cmp = mine.join(pub, rsuffix="_pub", how="outer")
    diff = {a: int((cmp[a].fillna(-1) != cmp[a + "_pub"].fillna(-1)).sum()) for a in cols}
    where = [f"{ix} {a}: publisher {r[a + '_pub']:.0f}, file sum {r[a]:.0f}" for ix, r in cmp.iterrows() for a in cols
             if not (r[a] == r[a + "_pub"] or (r[a] != r[a] and r[a + "_pub"] != r[a + "_pub"]))]
    return diff, where[:40]
