"""Italy, Camera dei Deputati, 25 Sep 2022, list votes by comune (Eligendo open data, Ministero dell'Interno). arg: it-nat-2022-09-25.
File: camera-20220925.zip / camera2022_Italia_LivComune.csv (';' separated, utf-8). One row per poll x uninominal candidate;
the list votes (VOTILISTA, DESCRLISTA) repeat the list's comune total on each of its candidates' rows, so rows are de-duplicated
to one per poll x list (no list repeats with a different number: checked, facts.list_conflicts).
Poll = CIRC-REG | COLLPLURI | COLLUNINOM | COMUNE (a comune, or the part of a big comune inside one uninominal college; sections are not
published for this vote). No total rows exist in the file; none dropped. Not read (different contest, no list votes or not by poll):
Valle d'Aosta (camera2022_VAosta_*: uninominal candidates only) and the Estero (camera2022_Estero*.xlsx: 4 ripartizioni).
Options = the lists (DESCRLISTA), in order of first appearance; NaN where a list is not on the ballot in that plurinominal college.
Style = COLLPLURI (lists differ by plurinominal college). Type of poll: no column in the file; there are 49 styles, so by README rule 5 the type is the style, and a style with under 150 polls is "other types".
Municipality = province (SIGLA PROVINCIA from elenco-collegi-comuni-camera.csv, joined on circoscrizione + comune name with accents, case and punctuation removed);
the uninominal college name where the join fails, e.g. comunes merged or renamed since the list (facts.no_province). Kind: lists, ref None.
The file carries no publisher totals (the live page was refused, HTTP 403): facts holds the sums only."""
import io
import re
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def _nz(x):
    return re.sub(r"[^A-Z]", "", unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper())


def read(root, arg="it-nat-2022-09-25"):
    d = Path(root) / arg
    with zipfile.ZipFile(d / "camera-20220925.zip") as z:
        t = pd.read_csv(io.BytesIO(z.read("camera2022_Italia_LivComune.csv")), sep=";", encoding="utf-8", dtype=str)
    nrows = len(t)
    key = ["CIRC-REG", "COLLPLURI", "COLLUNINOM", "COMUNE"]
    u = t.drop_duplicates(key + ["DESCRLISTA"]).copy()
    u["v"] = u.VOTILISTA.astype(float)
    conflicts = int(t.assign(v=t.VOTILISTA.astype(float)).groupby(key + ["DESCRLISTA"]).v.nunique().gt(1).sum())
    m = pd.read_csv(d / "elenco-collegi-comuni-camera.csv", sep=";", dtype=str)
    m.columns = ["C", "P", "U", "COMUNE", "PROV"]
    m["c"] = m.C.map(_nz); m["n"] = m.COMUNE.map(_nz)
    m = m.drop_duplicates(["c", "n"])[["c", "n", "PROV"]]
    opts = list(pd.unique(u.DESCRLISTA))
    u["pk"] = u["CIRC-REG"] + "|" + u.COLLPLURI + "|" + u.COLLUNINOM + "|" + u.COMUNE
    codes, uniq = pd.factorize(u.pk)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, u.DESCRLISTA.map({o: i for i, o in enumerate(opts)}).values] = u.v.values
    idx = u.drop_duplicates("pk")[key].reset_index(drop=True)
    idx["c"] = idx["CIRC-REG"].map(_nz); idx["n"] = idx.COMUNE.map(_nz)
    j = idx.merge(m, on=["c", "n"], how="left")
    n = len(idx)
    prov = j.PROV.fillna(j.COLLUNINOM).astype(str).tolist()
    st = idx.COLLPLURI.astype(str)
    grp = st.where(st.map(st.value_counts()) >= 150, "other types").tolist()
    ids = list(uniq)
    first = u.drop_duplicates("pk")  # same order as uniq (factorize order of first appearance)
    turnout = {"registered": pd.to_numeric(first.ELETTORITOT, errors="coerce").values.astype(float), "voters": pd.to_numeric(first.VOTANTITOT, errors="coerce").values.astype(float)}
    return {"name": arg, "turnout": turnout, "tested_on": "Italy, Camera dei Deputati, 25 September 2022, list votes by comune (sections not published)", "kind": "lists",
            "ids": ids, "muni": prov, "grp": grp, "style": idx.COLLPLURI.astype(str).tolist(),
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}},
            "facts": {"rows_in_file": nrows, "rows_dropped": 0, "dedup_rows_poll_x_list": int(len(u)), "polls": n, "list_conflicts": conflicts,
                      "no_province": int(j.PROV.isna().sum()), "list_votes": float(np.nansum(V)),
                      "electors_total_summed_over_polls": float(t.drop_duplicates(key).ELETTORITOT.astype(float).sum()),
                      "votanti_total_summed_over_polls": float(t.drop_duplicates(key).VOTANTITOT.astype(float).sum()),
                      "publisher_totals": "not fetched (eligendo live page refused, HTTP 403)"}}
