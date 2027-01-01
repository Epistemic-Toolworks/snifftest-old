"""Hungary, European Parliament 25 May 2014, party-list votes by polling station (NVI "Korábbi választások feldolgozható adatai", 2014_EP.zip).
arg: "hu-nat-2014-05-25" (the folder name). Reads, inside 2014_EP.zip, 2014_EP/2014_ep_listas_szavazas_jkv.csv (Windows-1250, ',' separated, quoted); the .xlsx
of the same name in the zip is the same table and is not read. Zip member names are stored in the DOS code page cp852.
Layout: "F" rows (SZAVAZÓKÖR_AZON ending in F) carry a station's electors, turnout, invalid and valid ballots; "T" rows (ending in T) carry one list's votes at that station.
A poll: one station, id = SZAVAZÓKÖR_AZON without its last letter (county code + settlement number + station number, e.g. 01001001); the one
"Külképviseleti" (embassies and consulates) row is a poll of its own, id "99" (county code 99), type "other types", municipality "abroad". 10,386 domestic stations + 1.
Rows dropped: none are totals (the file has none). All 10,387 stations have all 8 list rows, none blank.
Options: the 8 lists in file order of their first station (FIDESZ-KDNP, EGYÜTT-PM, JOBBIK, MSZP, LMP, DEMOKRATIKUS KOALÍCIÓ, SMS, A HAZA NEM ELADÓ).
Municipality: county code + settlement number (Budapest districts are separate settlements). Ballot style: "all" (one national list). Type of poll: JKV_TÍPUS (Belföldi, Külképviseleti);
a type with fewer than 150 polls is "other types" (README rule 5). Kind: lists, ref None.
Totals: this zip holds no total file and no total row. `facts` compares the list sums at every station with that station's own printed valid-ballot count (F row, ÉRVÉNYES),
and gives the national sums; they are equal at every station (difference 0). The publisher's national totals were not found in a machine-readable file for this vote.
"""
import io
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TITLE = {"hu-nat-2014-05-25": "Hungary, European Parliament, 25 May 2014, list votes by polling station"}


def _member(z, start, end):
    for i in z.infolist():
        n = i.filename.encode("cp437").decode("cp852")
        if n.startswith(start) and n.endswith(end):
            return i
    raise KeyError(start)


def read(root, arg="hu-nat-2014-05-25"):
    z = zipfile.ZipFile(Path(root) / arg / "2014_EP.zip")
    d = pd.read_csv(io.BytesIO(z.read(_member(z, "2014_EP/", ".csv"))), dtype=str, keep_default_na=False, encoding="cp1250")
    k = d["SZAVAZÓKÖR_AZON"].str[-1]
    F = d[k == "F"].copy(); T = d[k == "T"].copy()
    assert len(F) + len(T) == len(d)
    F["id"] = F["SZAVAZÓKÖR_AZON"].str[:-1]; T["id"] = T["SZAVAZÓKÖR_AZON"].str[:-1]
    assert not F["id"].duplicated().any()
    ids = list(F["id"])
    opts = list(dict.fromkeys(T["LISTA"]))
    T["v"] = pd.to_numeric(T["SZAVAZAT"], errors="coerce")
    W = T.pivot_table(index="id", columns="LISTA", values="v", aggfunc="sum", dropna=False).reindex(ids)[opts]
    blank = int(T["v"].isna().sum())
    V = W.to_numpy(float)
    valid = pd.to_numeric(F["ÉRVÉNYES"]).to_numpy(float)
    diff = np.nansum(V, axis=1) - valid
    typ = F["JKV_TÍPUS"].to_numpy()
    cnt = pd.Series(typ).value_counts()
    grp = [t if cnt[t] >= 150 else "other types" for t in typ]
    muni = [("abroad" if t == "Külképviseleti" else c + s) for t, c, s in zip(typ, F["MEGYEKÓD"], F["TELEPÜLÉS_SORSZÁM"])]
    facts = {"rows_in_file": int(len(d)), "stations_F_rows": int(len(F)), "list_rows_T": int(len(T)), "rows_dropped": 0, "blank_vote_cells": blank,
             "valid_ballots_F_rows": float(valid.sum()), "list_votes_sum": float(np.nansum(V)), "stations_where_list_sum_differs_from_own_valid_count": int((diff != 0).sum()),
             "types_raw": {a: int(b) for a, b in cnt.items()}, "publisher_national_totals": "none in the zip (internal check only)"}
    tn = {"registered": pd.to_numeric(F["VÁLASZTÓPOLGÁR"], errors="coerce").to_numpy(float),
          "voters": pd.to_numeric(F["MEGJELENTEK"], errors="coerce").to_numpy(float)}
    return {"turnout": tn, "name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": ["all"] * len(ids),
            "contests": {"ep_list_vote": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
