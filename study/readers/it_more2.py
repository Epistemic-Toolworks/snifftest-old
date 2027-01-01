"""Italy, older and further votes from Eligendo open data (Ministero dell'Interno): the same files and the same reading as it_more.py
(see its docstring for what a poll is, what is dropped, the options and the municipality), with these changes only:
1. The type of poll is the ballot style. it_more.py pooled styles of under 150 polls into one "other types" type, which lies across several
   ballot styles; README rule 5 and _try.py want every type of poll inside one ballot style, so here the type of poll is the ballot style
   itself (the pool under 150 polls is made later by sweep.py).
2. (checker's fix) Questions: one comune written two ways in the file (accent or spelling differs between the question rows, e.g. EMARESE /
   EMARESE with accent, province "FORLI'" / "FORLI'-CESENA" in 1978) was two polls, each with one question and NaN for the other. Two polls of the
   same region and the same comune name (accents and punctuation ignored) are now ONE poll when they are exactly two and their questions
   are complementary (no question has a number at both). No number is changed; facts["checker_merged_split_comuni"] counts them.
3. (checker's fix) Lists and races: a list or candidate that has a number at some polls of a ballot style but no row at others (the publisher's
   file omits the row; the same file writes 0 explicitly elsewhere) was NaN there, which says "not on the ballot"; the list or candidate is on
   the ballot in the whole style, so the cell is set to 0 (a value the file does not state; the amounts are small comuni) and counted in
   facts["checker_cells_set_to_zero_row_missing"].
arg: the data folder name, any of those listed in it_more.py (it-eu-2019-05-26, it-eu-2014-05-25, it-eu-2009-06-07, it-nat-2008-04-13,
it-sen-2008-04-13, it-nat-2006-04-09, it-sen-2006-04-09, it-nat-2001-05-13, it-sen-2001-05-13, referendums it-nat-2011-06-12, 2009-06-21, 1985-06-09,
1981-05-17, 1978-06-11, 1974-05-12, 1946-06-02).
Totals: the zips hold no publisher totals; the facts carry the internal check (list votes against voters minus blank ballots per comune).
Senato 2001: the zip's own candidate file (Senato_2001_candlista.txt, votes per candidate per collegio) differs from the comune file in 197 of 232
collegi (33,871,262 against 33,858,141 votes in all); the reader reads the comune file only."""
import importlib.util
import io
import re
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("reader_it_more", Path(__file__).resolve().parent / "it_more.py")
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)


def _turnout(root, arg, ids):
    """The files' own ELETTORI (ELETTORI_TOTALI) and VOTANTI (VOTANTI_TOTALI) cells per poll, in the order of it_more.py's ids (before any merge here).
    Lists and races: one pair for the table. Referendums: one pair per question (each question has its own figures per comune)."""
    if arg in _m.REF:
        stem = _m.REF[arg][0]
        with zipfile.ZipFile(Path(root) / arg / (stem + ".zip")) as z:
            txt = _m._text(z.read(stem + ".txt"))
        t = pd.read_csv(io.StringIO(txt), sep=";", dtype=str, header=None if arg == "it-nat-1985-06-09" else 0)
        if arg == "it-nat-1985-06-09":
            t.columns = _m.HEAD85
        t.columns = [c.strip('"') for c in t.columns]
        k = list(t.columns[:3])
        t["id"] = t[k[0]] + "|" + t[k[1]] + "|" + t[k[2]]
        t["q"] = t.NUM_REFERENDUM.astype(str).str.replace(",00", "", regex=False).str.strip()
        t["el"] = _m._num(t.ELETTORI).astype(float); t["vo"] = _m._num(t.VOTANTI).astype(float)
        pos = {x: i for i, x in enumerate(ids)}; out = {}
        for j, q in enumerate(sorted(t.q.unique(), key=int)):
            f = t[t.q == q]; r = f.id.map(pos).values
            tr = {"registered": np.full(len(ids), np.nan), "voters": np.full(len(ids), np.nan)}
            tr["registered"][r] = f.el.values; tr["voters"][r] = f.vo.values
            out[f"Q{j + 1}"] = tr
        return out
    cfg = _m.CFG[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        t = pd.read_csv(io.StringIO(_m._text(z.read(cfg["main"]))), sep=";", dtype=str)
    t.columns = [c.strip('"') for c in t.columns]
    vt = [c for c in t.columns if c.startswith("VOTANTI") and "MASCHI" not in c]
    el = [c for c in t.columns if c.startswith("ELETTORI") and "MASCHI" not in c]
    if not vt or not el:
        return None
    t["pk"] = t[cfg["key"]].agg("|".join, axis=1)
    first = t.drop_duplicates("pk")
    return {"registered": _m._num(first[el[0]]).astype(float).values, "voters": _m._num(first[vt[0]]).astype(float).values}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s).replace("\xa0", " ").upper())
    return re.sub(r"[^A-Z0-9]", "", "".join(ch for ch in s if not unicodedata.combining(ch)))


def _trs(t):
    return [v for v in (t.get("turnout") or {}).values() if isinstance(v, dict)]


def _merge_split_comuni(t):
    ids = t["ids"]
    keys = {}
    for i, x in enumerate(ids):
        p = x.split("|")
        keys.setdefault((_norm(p[0]), _norm(p[-1])), []).append(i)
    drop, merged = set(), 0
    cs = list(t["contests"].values())
    for k, g in keys.items():
        if len(g) != 2:
            continue
        a, b = g
        if all(not (np.isfinite(c["V"][a]).any() and np.isfinite(c["V"][b]).any()) for c in cs):
            for c in cs:
                for j in range(c["V"].shape[1]):
                    if not np.isfinite(c["V"][a, j]):
                        c["V"][a, j] = c["V"][b, j]
            for tr in _trs(t):
                for kk in ("registered", "voters"):
                    if not np.isfinite(tr[kk][a]):
                        tr[kk][a] = tr[kk][b]
            drop.add(b); merged += 1
    if drop:
        keep = [i for i in range(len(ids)) if i not in drop]
        t["ids"] = [ids[i] for i in keep]
        for k in ("muni", "grp", "style"):
            t[k] = [t[k][i] for i in keep]
        for c in cs:
            c["V"] = c["V"][keep]
        for tr in _trs(t):
            for kk in ("registered", "voters"):
                tr[kk] = tr[kk][keep]
    t["facts"]["checker_merged_split_comuni"] = merged
    t["facts"]["polls"] = len(t["ids"])
    t["facts"]["polls_missing_from_some_question"] = int(np.sum(np.sum([np.isfinite(c["V"][:, 0]) for c in cs], axis=0) < len(cs)))


def _fill_missing_rows(t):
    st = np.array(t["style"]).astype(str)
    n0 = 0
    for c in t["contests"].values():
        V = c["V"]
        for s in np.unique(st):
            idx = np.where(st == s)[0]
            fin = np.isfinite(V[idx])
            for j in np.where(fin.any(0) & ~fin.all(0))[0]:
                miss = idx[~fin[:, j]]
                V[miss, j] = 0.0
                n0 += len(miss)
    t["facts"]["checker_cells_set_to_zero_row_missing"] = n0


def read(root, arg="it-eu-2019-05-26"):
    t = _m.read(root, arg)
    try:
        tn = _turnout(root, arg, t["ids"])  # aligned to the ids as it_more.py returns them; the merge below carries it along
    except Exception:
        tn = None
    if tn:
        t["turnout"] = tn
    if t["kind"] in ("lists", "races"):
        t["grp"] = list(t["style"])
        t["facts"]["type_of_poll"] = "the ballot style (no pooling of small styles here; sweep.py pools types under 150 polls)"
        _fill_missing_rows(t)
    elif t["kind"] == "questions":
        _merge_split_comuni(t)
    return t
