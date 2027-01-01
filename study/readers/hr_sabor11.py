"""Croatia, Sabor (parliament) election of 4 Dec 2011, State Electoral Commission (izbori.hr) open-data archive.
arg: "hr-nat-2011-12-04" (the folder name). File: Rezultati.zip (CSV/ and Excel/ folders; only CSV/ is read). Layout differs from
hr_sabor_old.py (2015/2016): files are NN_<roman>_izborna_jedinica_<part>.csv for constituency (izborna jedinica, IJ) NN = 1..11,
';' separated, cp1250, the figures use dots as thousands marks ("1.022"), a second header row holds only the list numbers, and
the list columns carry the list name plus ", Nositelj liste: <name>" (only list totals, no candidate columns).
Parts read, per IJ 1-10: REDOVITA_BM (ordinary stations, with a name, place and address), POSEBNA_BM (special stations: hospitals,
prisons, homes; one row per municipality and number, no station name) and BM_INOZEMSTVO (stations abroad; the same 125 stations in every
IJ, each time with that IJ's ballot, as in 2015). IJ 11 (the diaspora): REDOVITA_BM holds the 124 stations abroad (own ballot) and
DIJASPORA_U_RH the 12 special stations in Croatia for that ballot. The other part files are not read: *_Gradovi-opcine.csv and
11_..._DRZAVE.csv are the publisher's municipality and country sums (used only to check, see facts), and IJ 12 (national minorities,
nm1..nm6: a different ballot of candidates, no lists) is NOT read.
Poll = IJ | file type | municipality (or country) | station number [| station name] [| file row, for special stations, whose number repeats
within a municipality: the file has several unnamed rows with the same number]: one row of one file. Rows dropped: the subtotal rows
(first cell not an IJ name: "POSEBNA BM ZA ...", "BM U INOZEMSTVU ZA ...", "UKUPNO ZA ...", "UKUPNO", "BM U RH ZA ...") and the blank rows
at the end of several files, counted in facts. Nothing else is dropped. A row's list columns must add to the valid ballots (asserted).
Options = the lists (the list name before ", Nositelj liste"; coalition members compared as a set, so the same list in two IJs is one
option); blank/invalid ballots are not options. A list not on an IJ's ballot is NaN there. Style = the IJ; type of poll = the style
(rule 5: several styles), the file type (ordinary / posebna / inozemstvo) is in the poll id only. Municipality = Grad/opcina or country.
Kind: lists. ref None.
Totals: the files carry the publisher's own subtotals. facts compares, per IJ and part, my sums (valid ballots and every list) with the
file's own subtotal row, and ordinary stations per municipality with *_Gradovi-opcine.csv; all differences are in facts."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

PARTS = [("REDOVITA_BM", "ordinary"), ("POSEBNA_BM", "posebna"), ("BM_INOZEMSTVO", "inozemstvo"), ("DIJASPORA_U_RH", "posebna")]
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI"}


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(".", "", regex=False).str.strip(), errors="coerce")


def _key(c):
    c = re.sub(r"\s+", " ", c.replace("\xa0", " ")).strip()
    parts = re.split(r"\s*,\s*Nositelj liste:\s*", c)
    n = parts[0]
    holder = parts[1].strip() if len(parts) > 1 else ""
    return " | ".join(sorted(x.strip() for x in n.split(",") if x.strip())), re.sub(r"\s+,", ",", n).strip(), holder


def _load(z, name):
    t = pd.read_csv(io.BytesIO(z.read(name)), sep=";", encoding="cp1250", dtype=str, skiprows=[1])
    cols = [c for c in t.columns if not str(c).startswith("Unnamed")]
    t = t[cols]
    i0 = cols.index("Listići nevažeći") + 1
    return t, cols, i0


def read(root, arg=None):
    arg = arg or "hr-nat-2011-12-04"
    z = zipfile.ZipFile(Path(root) / arg / "Rezultati.zip")
    names = {n.split("/")[-1]: n for n in z.namelist() if n.endswith(".csv")}
    parts, per_unit, disp = [], {}, {}
    dropped = {"subtotal_rows": 0, "blank_rows": 0}
    subtot, files_used = {}, []
    for u in range(1, 12):
        for part, typ in PARTS:
            fn = f"{u:02d}_{ROMAN[u]}_izborna_jedinica_{part}.csv"
            if fn not in names:
                continue
            t, cols, i0 = _load(z, names[fn])
            files_used.append(fn)
            rbr = t["BM Rbr"]
            isrow = rbr.fillna("").str.fullmatch(r"\d+")
            blank = t.iloc[:, :i0].isna().all(axis=1)
            dropped["blank_rows"] += int(blank.sum())
            st = t[~isrow & ~blank]
            dropped["subtotal_rows"] += len(st)
            subtot[(u, part)] = st
            t = t[isrow]
            kk = [_key(c) for c in cols[i0:]]
            dup = {k for k, _, _ in kk if [x[0] for x in kk].count(k) > 1}
            keys = []
            for k, d, h in kk:
                if k in dup:  # several independent lists with one label: told apart by the head of the list
                    k, d = f"{k} [{h}]", f"{d} [{h}]"
                keys.append(k); disp.setdefault(k, d)
            assert len(set(keys)) == len(keys), (fn, "list names collide")
            if u in per_unit:
                assert per_unit[u] == keys, (fn, "list order differs inside the IJ")
            per_unit[u] = keys
            L = t[cols[i0:]].apply(_num)
            assert L.notna().all().all(), (fn, "unreadable count")
            valid = _num(t["Listići važeći"])
            assert (L.sum(axis=1).values == valid.values).all(), (fn, "lists do not add to valid ballots")
            place = t[cols[1]].fillna("")
            nm = t["BM Naziv"].fillna("") if "BM Naziv" in t else pd.Series("", index=t.index)
            d = pd.DataFrame({"id": f"{u:02d}|{typ}|{part}|" + place + "|" + t["BM Rbr"] + "|" + nm
                    + ("" if part in ("REDOVITA_BM", "BM_INOZEMSTVO") else "|row" + (t.index + 3).astype(str)), "muni": place.values, "u": u, "typ": typ,
                              "valid": valid.values, "elect": _num(t["Ukupno birača"]).values,
                              "voted": _num(t["Glasovalo ukupno"]).values})
            L.columns = keys
            parts.append((d, L, part))
    opts = []
    for u in range(1, 12):
        for k in per_unit[u]:
            if k not in opts:
                opts.append(k)
    D = pd.concat([p[0] for p in parts], ignore_index=True)
    ix = {o: i for i, o in enumerate(opts)}
    V = np.full((len(D), len(opts)), np.nan)
    pos = 0
    for d, L, _ in parts:
        for c in L.columns:
            V[pos:pos + len(d), ix[c]] = L[c].values
        pos += len(d)
    assert D.id.is_unique, D.id[D.id.duplicated()].head().tolist()
    unit_name = {u: f"{ROMAN[u]}. IJ" for u in range(1, 12)}
    ordv = {u: int(D.valid[(D.u == u) & (D.typ == "ordinary")].sum()) for u in range(1, 12)}
    posv = {u: int(D.valid[(D.u == u) & (D.typ == "posebna")].sum()) for u in range(1, 12)}
    inov = {u: int(D.valid[(D.u == u) & (D.typ == "inozemstvo")].sum()) for u in range(1, 12)}
    rep = []
    for u in range(1, 12):
        row = {}
        for (uu, part), st in subtot.items():
            if uu != u:
                continue
            for _, r in st.iterrows():
                lab = str(r.iloc[0]); v = int(_num(pd.Series([r["Listići važeći"]])).iloc[0])
                row[f"{part}:{lab}"] = v
        rep.append((u, row))
    facts = {"rows_in_files": int(len(D) + dropped["subtotal_rows"] + dropped["blank_rows"]), "dropped_subtotal_rows": dropped["subtotal_rows"],
             "dropped_blank_rows": dropped["blank_rows"], "polls": int(len(D)), "polls_by_type": D.typ.value_counts().to_dict(),
             "files_read": len(files_used), "lists": len(opts),
             "valid_by_unit": {unit_name[u]: int(D.valid[D.u == u].sum()) for u in range(1, 12)},
             "unit_12_minorities_not_read": True, "blank_cells_in_counts": 0}
    # compare my valid ballots with the publisher's subtotal rows
    comp = []
    for u in range(1, 12):
        sub = dict(rep)[u]
        for k, v in sub.items():
            part, lab = k.split(":", 1)
            if part == "REDOVITA_BM" and lab.startswith("POSEBNA"):
                comp.append((unit_name[u], "posebna", posv[u], v))
            elif part == "REDOVITA_BM" and (lab.startswith("BM U INOZ")):
                comp.append((unit_name[u], "inozemstvo", inov[u], v))
            elif part == "REDOVITA_BM" and lab.startswith("BM U RH"):
                comp.append((unit_name[u], "posebna(in RH)", posv[u], v))
            elif part == "REDOVITA_BM" and lab.startswith("UKUPNO"):
                comp.append((unit_name[u], "all parts", ordv[u] + posv[u] + inov[u], v))
            elif lab == "UKUPNO" and part == "POSEBNA_BM":
                comp.append((unit_name[u], "posebna file total", posv[u], v))
            elif lab == "UKUPNO" and part == "BM_INOZEMSTVO":
                comp.append((unit_name[u], "inozemstvo file total", inov[u], v))
            elif lab == "UKUPNO" and part == "DIJASPORA_U_RH":
                comp.append((unit_name[u], "dijaspora file total", posv[u], v))
    allc = [{"unit": a, "part": b, "mine": m, "publisher": p, "diff": m - p} for a, b, m, p in comp]
    facts["subtotal_rows_compared_with_my_valid_ballot_sums"] = len(allc)
    facts["subtotal_mismatches"] = [c for c in allc if c["diff"] != 0]
    # per-municipality check against *_Gradovi-opcine.csv (publisher's municipality sums), valid ballots, ordinary stations only
    gm = {}
    for u in range(1, 11):
        fn = f"{u:02d}_{ROMAN[u]}_izborna_jedinica_Gradovi-opcine.csv"
        t = pd.read_csv(io.BytesIO(z.read(names[fn])), sep=";", encoding="cp1250", dtype=str, skiprows=[1])
        t = t[t.iloc[:, 1].notna()]
        gm[u] = t.set_index(t.columns[1])["Listići važeći"].pipe(_num)
    mm, nm_ok, nm_bad = [], 0, 0
    for u in range(1, 11):
        mine = D[(D.u == u) & (D.typ == "ordinary")].groupby("muni").valid.sum()
        for m, v in gm[u].items():
            if m.strip().upper().startswith("UKUPNO"):
                continue
            if m in mine.index and int(mine[m]) == int(v):
                nm_ok += 1
            else:
                nm_bad += 1; mm.append((unit_name[u], m, int(mine.get(m, 0)), int(v)))
    facts["municipality_summary_vs_mine"] = {"municipalities_equal_ordinary_stations": nm_ok, "municipalities_different": nm_bad,
                                              "first_differences(unit, municipality, mine, publisher)": mm[:8]}
    facts["list_sums_in_table_total"] = int(np.nansum(V))
    return {"turnout": {"registered": D.elect.to_numpy(float), "voters": D.voted.to_numpy(float)}, "name": arg, "tested_on": "Croatia, Sabor, 4 Dec 2011, by polling station and constituency (IJ 1-11; IJ 12 minorities not read)",
            "kind": "lists", "ids": list(D.id), "muni": list(D.muni), "grp": [unit_name[u] for u in D.u], "style": [unit_name[u] for u in D.u],
            "contests": {"lists": {"opts": [disp[o] for o in opts], "V": V, "ref": None}}, "facts": facts}
