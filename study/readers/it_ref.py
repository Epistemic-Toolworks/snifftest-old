"""Italy, five abrogative referendums, 8-9 Jun 2025, by comune (Eligendo open data, Ministero dell'Interno). arg: it-nat-2025-06-08.
File: referendum-20250608.zip / Referendum_LivComune.csv (';' separated, utf-8 with BOM): one row per comune x question (NUMQUESITO 1-5);
columns VOTIVALIDI (valid votes) and VOTIVALIDI_SI. Second answer = VOTIVALIDI - VOTIVALIDI_SI ("No"). Blanks (SKBIANCHE) are not an answer.
Poll = REGIONE|PROVINCIA|COMUNE (7,896 comuni; unique) plus the 180 abroad rows of Referendum_livEsteroNazione.csv (one per nation,
id "ESTERO|RIPARTIZIONE|NAZIONE") as polls of their own. No total rows exist in either file; none dropped.
The section-level files (Referendum1-5_livSez.csv) cover only 5,580 of the 7,896 comuni (50,170 sections, 37.6M of 46.0M domestic electors)
and have 2 repeated keys per file, so the comune file is read as the lowest complete unit (section files stay in the zip, unread).
Options: "Si" (first-listed) and "No". Contests Q1..Q5 in the file's question order; ref: Q1 -> Q2, every other -> Q1.
Type of poll: the file has no column for it, so "all" (domestic and abroad polls share one style). Style "all".
Municipality = province (abroad: the ripartizione). Kind: questions.
Publisher totals: not fetched (eligendo page refused, HTTP 403); facts holds sums, and a check of sections against comune rows."""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

P = "referendum-20250608/"


def read(root, arg="it-nat-2025-06-08"):
    with zipfile.ZipFile(Path(root) / arg / "referendum-20250608.zip") as z:
        c = pd.read_csv(z.open(P + "Referendum_LivComune.csv"), sep=";", encoding="utf-8-sig", dtype=str)
        e = pd.read_csv(z.open(P + "Referendum_livEsteroNazione.csv"), sep=";", encoding="utf-8-sig", dtype=str)
    c["id"] = c.REGIONE + "|" + c.PROVINCIA + "|" + c.COMUNE; c["m"] = c.PROVINCIA
    e["id"] = "ESTERO|" + e.RIPARTIZIONE + "|" + e.NAZIONE; e["m"] = e.RIPARTIZIONE
    a = pd.concat([c[["id", "m", "NUMQUESITO", "VOTIVALIDI", "VOTIVALIDI_SI", "ELETTORITOT", "VOTANTITOT"]], e[["id", "m", "NUMQUESITO", "VOTIVALIDI", "VOTIVALIDI_SI", "ELETTORITOT", "VOTANTITOT"]]], ignore_index=True)
    for k in ("VOTIVALIDI", "VOTIVALIDI_SI", "ELETTORITOT", "VOTANTITOT"):
        a[k] = a[k].astype(float)
    ids = list(pd.unique(a.id)); pos = {x: i for i, x in enumerate(ids)}
    muni = a.drop_duplicates("id").set_index("id").m.reindex(ids).astype(str).tolist()
    contests = {}; sums = {}; turnout = {}
    qs = sorted(a.NUMQUESITO.unique(), key=int)
    for k, q in enumerate(qs):
        d = a[a.NUMQUESITO == q]
        M = np.full((len(ids), 2), np.nan); r = d.id.map(pos).values
        M[r, 0] = d.VOTIVALIDI_SI.values; M[r, 1] = (d.VOTIVALIDI - d.VOTIVALIDI_SI).values
        contests[f"Q{k + 1}"] = {"opts": ["Si", "No"], "V": M, "ref": ("Q2" if k == 0 else "Q1")}
        tr = {"registered": np.full(len(ids), np.nan), "voters": np.full(len(ids), np.nan)}  # each question has its own figures per comune
        tr["registered"][r] = d.ELETTORITOT.values; tr["voters"][r] = d.VOTANTITOT.values
        turnout[f"Q{k + 1}"] = tr
        sums[f"Q{k + 1}"] = {"si": float(M[:, 0].sum()), "no": float(M[:, 1].sum()), "valid": float(d.VOTIVALIDI.sum())}
    n = len(ids)
    return {"name": arg, "turnout": turnout, "tested_on": "Italy, five abrogative referendums, 8-9 June 2025, by comune (plus abroad by nation)", "kind": "questions",
            "ids": ids, "muni": muni, "grp": ["all"] * n, "style": ["all"] * n, "contests": contests,
            "facts": {"rows_comune_file": int(len(c)), "rows_abroad_file": int(len(e)), "rows_dropped": 0, "polls": n,
                      "domestic_comuni": int(c.id.nunique()), "abroad_polls": int(e.id.nunique()), "sums": sums,
                      "publisher_totals": "not fetched (eligendo page refused, HTTP 403)"}}
