"""Netherlands, Kiesraad CSV archives (votes per list per polling station), the same layout as nl.py, for the votes
that nl.py's FILES table does not hold. arg: folder name, one of nl-nat-2021-03-17 (Tweede Kamer 2021),
nl-nat-2017-03-15 (Tweede Kamer 2017), nl-prov-2023-03-15 (Provinciale Staten 2023).

Why not nl.py: in the 2021 file ten municipality+StembureauCode pairs carry two different stations under one code
(e.g. Schiermonnikoog "SB1" is both the Monday station and the mail station). nl.py's pivot on (GemeenteCode,
StembureauCode) would add them into one poll (13,814 polls); here the poll key also holds the station name, so nothing is
merged (13,824 polls; README rule 7). For 2017 and Provinciale Staten 2023 the two keys give the same polls.
Poll = GemeenteCode | StembureauCode | StembureauNaam. Rows dropped: none (no total rows; see below). Municipality =
GemeenteCode (as nl.py). Options = the lists (PartijNaam), in the file's order of first appearance; a list not run in
a ballot style is NaN there, not 0. Kind: lists. ref None.
Special polls stay: TK2021 Den Haag "KBN Totalen" (SB1001, 61,346 valid votes) is the one station that counts the
ballots of Dutch voters abroad; it is a poll, not a total row (the municipality file and the kieskring file both carry
it inside Den Haag's total).
Ballot style and type of poll: Tweede Kamer: one national ballot, style "all", type "all" (no type column).
Provinciale Staten 2023: lists differ by province, so style = province, and the type of poll is the style (README rule
5), "other types" where a province has under 150 polls. The CSV has no province column; province comes from the
publisher's EML_bestanden_PS2023_deel_1.zip (Totaaltelling_PS2023_<province>... and Telling_PS2023_<province>_kieskring...
files list the municipality codes of each province). Kind lists: one contest per file, options = all 48 list names seen,
NaN where a province's ballot lacked it.
2017 caveat (a property of the publisher's file, not of the reader): the 2017 CSV is built only from the 280 municipal
EML files; 143 other municipalities delivered no EML. It holds 279 municipalities and 6,735,235 of the 10,516,041 valid
votes (64%).
facts: rows, polls, valid votes; comparison with the publisher's own EML totals (national Totaaltelling for the Tweede
Kamer votes, per-province Totaaltelling for Provinciale Staten) and with the publisher's per-municipality CSV in the
same zip.
"""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {
    "nl-nat-2021-03-17": {"zip": "tk2021_csv.zip", "member": "TK2021_Stemmen_Per_Lijst_Per_Stembureau.csv", "muni": "TK2021_Stemmen_Per_Lijst_Per_Gemeente.csv",
                          "what": "Netherlands, Tweede Kamer, 17 March 2021, by polling station", "eml": ("EML_bestanden_TK2021_deel_1.zip", "Totaaltelling_TK2021.eml.xml")},
    "nl-nat-2017-03-15": {"zip": "tk2017_csv.zip", "member": "TK2017_Stemmen_Per_Lijst_Per_Stembureau.csv", "muni": "TK2017_Stemmen_Per_Lijst_Per_Gemeente.csv",
                          "what": "Netherlands, Tweede Kamer, 15 March 2017, by polling station (municipalities that delivered EML only)", "eml": ("Dataset_TK2017.zip", "Dataset_TK2017/CSB_uitslag/Totaaltelling_TK2017.eml.xml")},
    "nl-prov-2023-03-15": {"zip": "ps2023_csv.zip", "member": "PS2023_Stemmen_Per_Lijst_Per_Stembureau.csv", "muni": "PS2023_Stemmen_Per_Lijst_Per_Gemeente.csv",
                           "what": "Netherlands, Provinciale Staten, 15 March 2023, by polling station", "eml": ("EML_bestanden_PS2023_deel_1.zip", None)},
}
AFF = re.compile(r'<AffiliationIdentifier Id="\d+"><RegisteredName>([^<]*)</RegisteredName></AffiliationIdentifier><ValidVotes>(\d+)</ValidVotes>')
RUID = re.compile(rb'<ReportingUnitIdentifier Id="([^"]*)">')


def _totals(b):
    """the national <TotalVotes> list totals of one Totaaltelling file"""
    i = b.index("<TotalVotes>")
    j = b.index("</TotalVotes>")
    return {n.replace("&amp;", "&"): int(v) for n, v in AFF.findall(b[i:j])}


def _provinces(root, arg):
    """municipality code -> province folder name, and province -> official list totals (PS2023 only)"""
    pm, off = {}, {}
    with zipfile.ZipFile(Path(root) / arg / VOTES[arg]["eml"][0]) as z:
        for n in z.namelist():
            if n.endswith(".xml") and ("Telling_PS2023" in n or "Totaaltelling" in n):
                p = n.split("/")[1]
                raw = z.read(n)
                for i in RUID.findall(raw):
                    m = re.search(rb"(\d{4})$", i)
                    if m:
                        pm.setdefault(int(m.group(1)), p)
                if "Totaaltelling" in n:
                    off[p] = _totals(raw.decode("utf-8"))
    return pm, off


def read(root, arg="nl-nat-2021-03-17"):
    cfg = VOTES[arg]
    with zipfile.ZipFile(Path(root) / arg / cfg["zip"]) as z:
        t = pd.read_csv(io.BytesIO(z.read(cfg["member"])), sep=";", encoding="utf-8-sig", low_memory=False)
        gm = pd.read_csv(io.BytesIO(z.read(cfg["muni"])), sep=";", encoding="utf-8-sig", low_memory=False)
    t["poll"] = t.GemeenteCode.astype(str) + "|" + t.StembureauCode.astype(str) + "|" + t.StembureauNaam.astype(str)
    cols = list(dict.fromkeys(t.PartijNaam))
    w = t.pivot_table(index=["GemeenteCode", "poll"], columns="PartijNaam", values="AantalStemmen", aggfunc="sum")[cols]
    n = len(w)
    codes = w.index.get_level_values(0)
    facts = {"rows_in_file": int(len(t)), "polls": n, "municipalities": int(codes.nunique()), "valid_votes": float(w.values[~np.isnan(w.values)].sum())}
    mt = gm.groupby("GemeenteCode").AantalStemmen.sum()
    ms = t.groupby("GemeenteCode").AantalStemmen.sum()
    facts["municipality_totals_differing_from_publishers_municipality_csv"] = int((mt.reindex(ms.index) != ms).sum())
    if arg == "nl-prov-2023-03-15":
        pm, off = _provinces(root, arg)
        prov = pd.Series([pm.get(int(c), "unknown") for c in codes])
        counts = prov.value_counts()
        grp = [p if counts[p] >= 150 else "other types" for p in prov]
        style = list(prov)
        diffs = {}
        for p, tot in off.items():
            s = t[t.GemeenteCode.map(lambda c: pm.get(int(c))) == p].groupby("PartijNaam").AantalStemmen.sum()
            for k, v in tot.items():
                if int(s.get(k, -1)) != v:
                    diffs[f"{p}: {k}"] = (int(s.get(k, -1)), v)
        facts["province_x_list_cells_differing_from_Totaaltelling"] = diffs
        facts["municipalities_without_province"] = int((prov == "unknown").sum())
        facts["polls_per_province"] = {k: int(v) for k, v in counts.items()}
    else:
        grp, style = ["all"] * n, ["all"] * n
        with zipfile.ZipFile(Path(root) / arg / cfg["eml"][0]) as z:
            off = _totals(z.read(cfg["eml"][1]).decode("utf-8"))
        own = t.groupby("PartijNaam").AantalStemmen.sum()
        facts["national_official_valid_Totaaltelling"] = int(sum(off.values()))
        facts["national_list_totals_differing_from_Totaaltelling"] = {k: (int(own.get(k, -1)), v) for k, v in off.items() if int(own.get(k, -1)) != v}
    return {"name": arg, "tested_on": cfg["what"], "kind": "lists", "ids": list(w.index.get_level_values(1)), "muni": [str(c) for c in codes],
            "grp": grp, "style": style, "contests": {"lists": {"opts": cols, "V": w.values.astype(float), "ref": None}}, "facts": facts}
