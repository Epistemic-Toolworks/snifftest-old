"""Netherlands, Kiesraad CSV archives (votes per list per polling station). arg: "<folder>/<zip>/<member>".
Poll = municipality code + station code. Municipality = GemeenteCode. One national ballot: style and type "all".
Options = the lists (PartijNaam). The same reading as study.py load_nl2023."""
import io
import zipfile
from pathlib import Path

import pandas as pd

FILES = {"nl2025": ("nl-nat-2025-10-29/tk2025_csv.zip", "TK2025_Stemmen_Per_Lijst_Per_Stembureau.csv", "Netherlands, Tweede Kamer, 29 October 2025, by polling station")}


def read(root, arg="nl2025"):
    zp, member, what = FILES[arg]
    with zipfile.ZipFile(Path(root) / zp) as z:
        t = pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding="utf-8-sig", low_memory=False)
    w = t.pivot_table(index=["GemeenteCode", "StembureauCode"], columns="PartijNaam", values="AantalStemmen", aggfunc="sum")
    n = len(w)
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": [f"{a}|{b}" for a, b in w.index], "muni": [str(a) for a, _ in w.index],
            "grp": ["all"] * n, "style": ["all"] * n, "contests": {"lists": {"opts": list(w.columns), "V": w.values.astype(float), "ref": None}},
            "facts": {"rows_in_file": int(len(t)), "polls": n, "valid_votes": float(w.values[~pd.isna(w.values)].sum())}}
