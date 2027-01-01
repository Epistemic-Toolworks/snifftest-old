"""Poland, president, two rounds, results by polling commission (PKW CSV zips "wyniki_gl_na_kand_po_obwodach").
arg: the vote's folder name; today only "pl-nat-2020-06-28" (28 June and 12 July 2020).
Files read, per round r in (1, 2): round<r>_wyniki_gl_na_kand_po_obwodach_csv.zip (the polls; ';' separated, UTF-8 with BOM) and, for
the check against the publisher's totals, round<r>_wyniki_gl_na_kand_po_wojewodztwach_csv.zip (one row per voivodeship).
A poll is one row: the gmina TERYT code ("Kod TERYT") plus the commission number inside the gmina ("Numer obwodu"). The id is
"<TERYT>|<number>"; polls are matched between the two rounds on that id only (rule 7). "Nr OKW" is the number of the district
commission, not of the poll, and is not used.
Rows dropped: only the rows where the publisher printed "-" in every count and left the TERYT empty (abroad commissions numbered 53, 54,
76, 80 that have no result in the file); they are recognised by an empty "Kod TERYT" and "-" in the valid-votes cell, and counted in facts.
There are no total or subtotal rows in the polls file (the voivodeship totals sit in the other file).
Polls present in only one round are dropped (counted in facts). Other rows stay, abroad, ship, hospital, prison polls included.
Options: the candidate columns, in the file's order (every column after "Liczba głosów ważnych oddanych łącznie na wszystkich kandydatów").
Round 1 has all 11 candidates ("round1", ref None); "round2" holds the two finalists (Duda, Trzaskowski), ref "round1".
Municipality: the gmina TERYT code ("Kod TERYT"; Warsaw is split in its dzielnica codes, abroad commissions share 149901, ships 149801).
Ballot style: "all" (one national ballot). Type of poll: "Typ obwodu" of round 1 (stały, zakład leczniczy, dom pomocy społecznej, zagranica, ...);
a type with fewer than 150 polls is written "other types" (README rule 5); facts["types_raw"] has the published counts.
Kind: rounds. `facts` carries the sums over every file row against the publisher's voivodeship totals, per round and candidate.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

VOTES = {"pl-nat-2020-06-28": "President of Poland, 28 June and 12 July 2020, by polling commission"}
MEMBER = "wyniki_gl_na_kand_po_obwodach_utf8.csv"
MEMBER_W = "wyniki_gl_na_kand_po_wojewodztwach_utf8.csv"


def _csv(path, member):
    with zipfile.ZipFile(path) as z:
        return pd.read_csv(io.BytesIO(z.read(member)), sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=True)


def _tn(d, reg, vot):
    """turnout pair from the file's own cells (NaN where absent); None when neither column exists."""
    o = {}
    for k, c in (("registered", reg), ("voters", vot)):
        if c in d.columns:
            o[k] = pd.to_numeric(d[c], errors="coerce").to_numpy(float)
    return o or None


def _options(t):
    cols = list(t.columns)
    i = [k for k, c in enumerate(cols) if c.startswith("Liczba głosów ważnych oddanych łącznie")][0]
    return cols[i + 1:], cols[i]


def _round(root, folder, r):
    t = _csv(Path(root) / folder / f"round{r}_wyniki_gl_na_kand_po_obwodach_csv.zip", MEMBER)
    w = _csv(Path(root) / folder / f"round{r}_wyniki_gl_na_kand_po_wojewodztwach_csv.zip", MEMBER_W)
    opts, validc = _options(t)
    num = {c: pd.to_numeric(t[c], errors="coerce") for c in opts + [validc]}
    dead = t["Kod TERYT"].isna() & (t[validc] == "-")
    d = t.loc[~dead].copy()
    for c in opts + [validc]:
        d[c] = num[c][~dead]
    d["id"] = d["Kod TERYT"] + "|" + d["Numer obwodu"]
    assert not d["id"].duplicated().any(), "poll ids repeat"
    # publisher's totals: sum of the voivodeship rows, per candidate
    pub = {c: float(pd.to_numeric(w[c], errors="coerce").sum()) for c in opts + [validc]}
    ours = {c: float(np.nansum(num[c][~dead])) for c in opts + [validc]}
    diff = {c: ours[c] - pub[c] for c in pub if ours[c] != pub[c]}
    fa = {"rows_in_file": int(len(t)), "rows_dropped_no_result": int(dead.sum()), "polls_published_count_in_totals_file": int(pd.to_numeric(w["Liczba obwodów"], errors="coerce").sum()),
          "valid_votes_file": ours[validc], "valid_votes_publisher_voivodeships": pub[validc],
          "candidate_sums_equal_publisher": not diff, "candidate_differences": diff}
    return d, opts, validc, fa


def read(root, arg="pl-nat-2020-06-28"):
    d1, o1, v1, f1 = _round(root, arg, 1)
    d2, o2, v2, f2 = _round(root, arg, 2)
    d1 = d1.set_index("id"); d2 = d2.set_index("id")
    ids = [i for i in d1.index if i in d2.index]
    only1 = int(len(d1) - len(ids)); only2 = int(len(d2) - len(ids))
    a = d1.loc[ids]; b = d2.loc[ids]
    types = a["Typ obwodu"].astype(str)
    raw = types.value_counts()
    keep = set(raw[raw >= 150].index)
    grp = [x if x in keep else "other types" for x in types]
    n = len(ids)
    V1 = a[o1].to_numpy(float); V2 = b[o2].to_numpy(float)
    facts = {"round1": f1, "round2": f2, "polls_in_both_rounds": n, "dropped_only_in_round1": only1, "dropped_only_in_round2": only2,
             "types_raw": {k: int(v) for k, v in raw.items()}, "type_differs_between_rounds": int((a["Typ obwodu"] != b["Typ obwodu"]).sum()),
             "valid_votes_kept_round1": float(np.nansum(a[v1])), "valid_votes_kept_round2": float(np.nansum(b[v2]))}
    return {"name": arg, "tested_on": VOTES[arg], "kind": "rounds", "ids": list(ids), "muni": list(a["Kod TERYT"]), "grp": grp, "style": ["all"] * n,
            "contests": {"round2": {"opts": o2, "V": V2, "ref": "round1"}, "round1": {"opts": o1, "V": V1, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := {k: p for k, p in (("round1", _tn(a, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny")),
                                                           ("round2", _tn(b, "Liczba wyborców uprawnionych do głosowania", "Liczba kart wyjętych z urny"))) if p}) else {})}
