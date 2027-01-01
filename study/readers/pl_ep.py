"""Poland, European Parliament, list votes by polling commission (PKW). arg: "pl-nat-2024-06-09" or "pl-nat-2019-05-26".
2024: protokoly_po_obwodach_csv.zip, one wide CSV (';', UTF-8 BOM). Columns "Okreg <d> - Głosy na listę nr <k> - <committee>" hold the list votes;
a commission has numbers only in its own district's columns. A poll is a row: "Teryt Gminy" (empty for ships and abroad: then the "Gmina" text
"statki"/"zagranica" is used) + "Nr komisji"; id "<code>|<Nr komisji>". District: "Nr okręgu".
2019: the publisher gives list votes by commission only as XLSX (wyniki_gl_na_kand_po_obwodach_xlsx.zip; one sheet per district, candidate columns
then a "Lista nr <k> - <committee>" total column per list). The list column is the list's published total at that commission. A poll is a row:
"Kod terytorialny gminy" + "Nr obwodu głosowania". The parsed sheets are cached as parquet in <root>/_derived/readers_cache/.
Rows dropped: rows whose own-district list cells are all blank (commission with no result), counted in facts. No total rows exist in either file.
Options: committee names (the text after "... - "), in order of first appearance by district then list number; the same committee carries the same name in every
district. A blank for a committee with no list in the district is NaN, not 0.
Municipality: gmina TERYT (the "Gmina" text for ships/abroad in 2024). Ballot style: the EP district (lists differ by district). Type: README rule 5,
type = style, a type with fewer than 150 polls "other types"; the file's "Typ obwodu" (2019 only; in 2024 it is in obwody_glosowania_csv.zip) is not used.
Kind: lists, ref None. `facts` compares each district's list sums with the publisher's wykaz_list (district, list number, votes).
"""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TITLE = {"pl-nat-2024-06-09": "Poland, European Parliament, 9 June 2024, list votes by polling commission",
         "pl-nat-2019-05-26": "Poland, European Parliament, 26 May 2019, list votes by polling commission"}


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    return o or None


def _t19(root, base, df):
    """2019: electors and ballots-in-box cells, same row order as the cached list columns (own cache file)."""
    cache = Path(root) / "_derived" / "readers_cache" / "pl-nat-2019-05-26_ep_turnout.parquet"
    if cache.exists():
        t = pd.read_parquet(cache)
    else:
        import openpyxl
        with zipfile.ZipFile(base / "wyniki_gl_na_kand_po_obwodach_xlsx.zip") as z:
            data = z.read("wyniki_gl_na_kand_po_obwodach.xlsx")
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        parts = []
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            h = list(next(it))
            ir = h.index("Liczba wyborców uprawnionych do głosowania") if "Liczba wyborców uprawnionych do głosowania" in h else None
            iv = h.index("Liczba kart wyjętych z urny") if "Liczba kart wyjętych z urny" in h else None
            rows = [(str(r[0]), str(r[1]), r[ir] if ir is not None else None, r[iv] if iv is not None else None) for r in it if r[0] is not None]
            parts.append(pd.DataFrame(rows, columns=["code", "num", "reg", "vot"]))
        wb.close()
        t = pd.concat(parts, ignore_index=True)
        cache.parent.mkdir(parents=True, exist_ok=True)
        t.to_parquet(cache)
    assert len(t) == len(df) and (t["code"].to_numpy() == df["code"].to_numpy()).all() and (t["num"].to_numpy() == df["num"].to_numpy()).all()
    return t


def _parse24(base):
    zp = base / "protokoly_po_obwodach_csv.zip"
    rx = re.compile(r"^Okreg (\d+) - Głosy na listę nr (\d+) - (.*)$")
    with zipfile.ZipFile(zp) as z:
        raw = z.read("protokoly_po_obwodach_utf8.csv")
    head = pd.read_csv(io.BytesIO(raw), sep=";", encoding="utf-8-sig", nrows=0).columns
    L = [(c, int(m.group(1)), int(m.group(2)), m.group(3)) for c in head if (m := rx.match(c))]
    RG = "Liczba wyborców uprawnionych do głosowania"; VT = "Liczba kart wyjętych z\xa0urny"
    cr = [c for c in head if c.startswith(RG)]; cv = [c for c in head if c.replace("\xa0", " ").startswith("Liczba wyborców, którym wydano karty do głosowania w lokalu wyborczym oraz w głosowaniu korespondencyjnym")]  # 2024: voters issued cards, in the room plus by post (a cell of people), not the ballots taken from the urn
    use = ["Nr komisji", "Nr okręgu", "Gmina", "Teryt Gminy"] + [c for c, *_ in L] + cr[:1] + cv[:1]
    t = pd.read_csv(io.BytesIO(raw), sep=";", encoding="utf-8-sig", usecols=use, dtype=str)
    out = pd.DataFrame({"code": t["Teryt Gminy"].fillna(t["Gmina"]), "num": t["Nr komisji"], "district": t["Nr okręgu"].astype(int)})
    if cr: out["reg"] = t[cr[0]]
    if cv: out["vot"] = t[cv[0]]
    long = {}
    for c, d, k, nm in L:
        long[(d, k, nm)] = pd.to_numeric(t[c], errors="coerce")
    return out, long


def _parse19(root, base):
    cache = Path(root) / "_derived" / "readers_cache" / "pl-nat-2019-05-26_ep.parquet"
    if cache.exists():
        df = pd.read_parquet(cache)
    else:
        import openpyxl
        with zipfile.ZipFile(base / "wyniki_gl_na_kand_po_obwodach_xlsx.zip") as z:
            data = z.read("wyniki_gl_na_kand_po_obwodach.xlsx")
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        parts = []
        for ws in wb.worksheets:
            d = int(re.search(r"(\d+)\s*$", ws.title).group(1))
            it = ws.iter_rows(values_only=True)
            h = list(next(it))
            keep = [i for i, c in enumerate(h) if i < 2 or (isinstance(c, str) and c.startswith("Lista nr "))]
            rows = [[r[i] for i in keep] for r in it if r[0] is not None]
            p = pd.DataFrame(rows, columns=[str(h[i]) if i >= 2 else ("code" if i == 0 else "num") for i in keep])
            p["district"] = d
            parts.append(p)
        wb.close()
        df = pd.concat(parts, ignore_index=True)
        df["code"] = df["code"].astype(str); df["num"] = df["num"].astype(str)
        cache.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(cache)
    rx = re.compile(r"^Lista nr (\d+) - (.*)$")
    out = df[["code", "num", "district"]].copy()
    tt = _t19(root, base, df)
    out["reg"] = tt["reg"]; out["vot"] = tt["vot"]
    long = {}
    for c in df.columns:
        m = rx.match(c)
        if m:
            for d in sorted(df["district"].unique()):
                s = pd.to_numeric(df[c].where(df["district"] == d), errors="coerce")
                if s.notna().any():
                    long[(d, int(m.group(1)), m.group(2))] = s
    return out, long


def read(root, arg="pl-nat-2024-06-09"):
    base = Path(root) / arg
    out, long = _parse24(base) if arg == "pl-nat-2024-06-09" else _parse19(root, base)
    names = []
    for (d, k, nm) in sorted(long, key=lambda x: (x[0], x[1])):
        if nm not in names:
            names.append(nm)
    V = np.full((len(out), len(names)), np.nan)
    own = np.zeros(len(out), bool)
    dist = out["district"].to_numpy()
    for (d, k, nm), s in long.items():
        m = dist == d
        V[m, names.index(nm)] = s.to_numpy(float)[m]
        own |= m & s.notna().to_numpy()
    # a poll with no number in any of its district's list columns has no result
    dead = ~own
    ids = (out["code"] + "|" + out["num"]).to_numpy()
    assert len(set(ids[~dead])) == int((~dead).sum()), "poll ids repeat"
    V = V[~dead]; o = out.loc[~dead].reset_index(drop=True)
    style = ("Okręg " + o["district"].astype(str)).tolist()
    sc = pd.Series(style).value_counts()
    grp = [s if sc[s] >= 150 else "other types" for s in style]
    # publisher's totals
    if arg == "pl-nat-2024-06-09":
        with zipfile.ZipFile(base / "wykaz_list_csv.zip") as z:
            w = pd.read_csv(io.BytesIO(z.read("wykaz_list_utf8.csv")), sep=";", encoding="utf-8-sig", dtype=str)
        w = w.rename(columns={"Nr listy": "k"})
    else:
        with zipfile.ZipFile(base / "wykaz_list_csv.zip") as z:
            w = pd.read_csv(io.BytesIO(z.read("wykaz_list.csv")), sep=";", encoding="utf-8-sig", dtype=str)
        w = w.rename(columns={"Numer listy": "k"})
    pub = {(int(a), int(b)): float(c) for a, b, c in zip(w["Numer okręgu"], w["k"], w["Liczba głosów"])}
    diffs = []; seen = set()
    for (d, k, nm), s in long.items():
        mine = float(np.nansum(V[dist[~dead] == d, names.index(nm)]))
        seen.add((d, k))
        if pub.get((d, k)) != mine:
            diffs.append((d, k, nm[:30], mine, pub.get((d, k))))
    facts = {"polls": len(o), "rows_dropped_no_result": int(dead.sum()), "list_district_pairs_checked": len(seen), "publisher_pairs": len(pub),
             "pairs_differing_from_publisher": diffs[:20], "n_differences": len(diffs), "districts": int(o["district"].nunique()),
             "valid_votes_polls": float(np.nansum(V)), "valid_votes_publisher_wykaz_list": float(sum(pub.values()))}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": list(ids[~dead]), "muni": o["code"].tolist(), "grp": grp, "style": style,
            "contests": {"lists": {"opts": names, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := _tn(o, "reg", "vot")) else {})}
