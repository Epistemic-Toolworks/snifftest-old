"""Belgium, federal Chamber of Representatives, 9 June 2024 (list votes by municipality). arg: "be-nat-2024-06-09".
Files in the folder: results-gemeenten-communes-2024.zip (FPS Interior's "results by commune"; the members CK/CK_K_<canton code>.xlsx
are the Chamber's list votes: ONE FILE PER ELECTORAL CONSTITUENCY, one sheet per electoral canton, one column per
municipality (commune) plus a last TOTAUX column, one row per list, a final TOTAUX row); CK_K_2024.xlsx (list votes by canton,
the constituency's cantons including two special cantons that the commune files do not have); CK_CEListes_2024.xlsx (the
publisher's "chiffre electoral" = list votes per constituency, sheets C<code>).
Poll: one municipality column of a canton sheet (ids "<constituency code>|<canton code>|<commune>"), plus the special
cantons in CK_K_2024.xlsx that are not municipalities: "Canton E5-Circonscription de ..." and "Canton Special: Aff.etrangeres ..."
(E5 in 9 of the 11 constituencies, foreign affairs in all 11; their votes are in the constituency's chiffre electoral but not in the commune files),
kept as polls with their own types. Sint-Genesius-Rode / Rhode-Saint-Genese appears in both the Brussels and Flemish Brabant
constituencies with different lists (two polls). Dropped as totals: the last TOTAUX column of each canton sheet and the TOTAUX row
(recognised by the label starting "TOTAUX"), counted in facts.
Options: the lists as named in the file (names differ a little between constituencies: PTB/PVDA/PTB-PVDA; list numbers above
~17 are reused for different parties, so the NAME is the key); blank/invalid are not in these tables. A list not standing in a
constituency is NaN there. Style: the constituency (the file's code and the name of the Seat_ sheet title). Type of poll: the
constituency for municipalities; "<constituency> E5" / "<constituency> foreign affairs" for the special cantons. Municipality:
the commune; for the special cantons, the canton. Kind: lists. ref: None.
facts: sums per constituency and list against the publisher's chiffre electoral (CK_CEListes_2024.xlsx)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = "be-nat-2024-06-09"


def _clean(s):
    return re.sub(r"\s*\n\s*-?\s*\n?\s*", "/", str(s)).strip()


def read(root, arg=None):
    arg = arg or FOLDER
    d = Path(root) / arg
    z = zipfile.ZipFile(d / "results-gemeenten-communes-2024.zip")
    members = sorted(n for n in z.namelist() if re.search(r"/CK/CK_K_\d+\.xlsx$", n))
    cells = []  # (constituency, id, muni, type, {list: votes})
    order = {}
    dropped_total_cols = dropped_total_rows = 0
    for n in members:
        c = re.search(r"CK_K_(\d+)", n).group(1)
        x = pd.ExcelFile(io.BytesIO(z.read(n)))
        for s in x.sheet_names:
            t = pd.read_excel(x, s, header=None)
            hr = [i for i in range(len(t)) if isinstance(t.iat[i, 1], str) and t.iat[i, 1].startswith("Communes")][0]
            canton = re.match(r"\s*(\d+)", str(t.iat[0, 1])).group(1)
            hdr = [_clean(v) for v in t.iloc[hr]]
            body = t.iloc[hr + 1:]
            istot = body[1].astype(str).str.startswith("TOTAUX")
            dropped_total_rows += int(istot.sum()); body = body[~istot]
            assert hdr[-1].startswith("TOTAUX"); dropped_total_cols += 1
            names = body[1].astype(str).tolist()
            for j in range(2, t.shape[1] - 1):
                v = pd.to_numeric(body[j], errors="coerce").values
                cells.append((c, f"{c}|{canton}|{hdr[j]}", f"{c}|{canton}", "muni", dict(zip(names, v))))   # rule 3: the area above a commune is its canton
                for nm in names:
                    order.setdefault(nm, len(order))
    # special cantons from CK_K_2024.xlsx
    x = pd.ExcelFile(d / "CK_K_2024.xlsx")
    nspecial = 0
    for s in x.sheet_names:
        if "," in s:
            continue
        t = pd.read_excel(x, s, header=None)
        body = t.iloc[1:]
        body = body[~body[1].astype(str).str.startswith("TOTAUX")]
        for j in range(2, t.shape[1] - 1):
            h = _clean(t.iat[0, j])
            if h.startswith("Canton E5") or re.search(r"\(e5\)", h, re.I):
                ty = "E5"
            elif h.startswith("Canton Sp"):
                ty = "foreign affairs"
            else:
                continue
            nspecial += 1
            cells.append((s, f"{s}|{h[:40]}", h, ty, dict(zip(body[1].astype(str), pd.to_numeric(body[j], errors="coerce").values))))
            for nm in body[1].astype(str):
                order.setdefault(nm, len(order))
    opts = sorted(order, key=order.get)
    col = {o: i for i, o in enumerate(opts)}
    V = np.full((len(cells), len(opts)), np.nan)
    for i, (_, _, _, _, dct) in enumerate(cells):
        for k, v in dct.items():
            V[i, col[k]] = v
    # constituency names and publisher's chiffre electoral
    ce = pd.ExcelFile(d / "CK_CEListes_2024.xlsx")
    cname = {}
    off = {}
    for sh in ce.sheet_names:
        if sh.startswith("Seat_C"):
            t0 = pd.read_excel(ce, sh, header=None)
            cname[sh[6:]] = _clean(str(t0.iat[0, 0]).split("\n")[1]) if "\n" in str(t0.iat[0, 0]) else sh[6:]
        elif sh.startswith("C"):
            t0 = pd.read_excel(ce, sh, header=None)
            r = t0[t0[0].astype(str).str.startswith("Chiffre")].iloc[0]
            off[sh[1:]] = {_clean(t0.iat[0, j]).split("/", 1)[-1]: float(r[j]) for j in range(1, t0.shape[1]) if pd.notna(r[j])}
    cons = np.array([c[0] for c in cells]); typ = np.array([c[3] for c in cells])
    style = [f"{c} {cname.get(c, '')}".strip() for c in cons]
    grp = [style[i] if typ[i] == "muni" else f"{style[i]} {typ[i]}" for i in range(len(cells))]
    # compare with publisher's chiffre electoral, by constituency and list name
    bad = 0; n = 0; noname = []
    for c, dct in off.items():
        sel = cons == c
        for nm, val in dct.items():
            nm2 = [o for o in opts if o == nm]
            if not nm2:
                noname.append((c, nm)); continue
            n += 1
            if np.nansum(V[sel, col[nm2[0]]]) != val:
                bad += 1
    facts = {"canton_sheets": len(members), "municipality_polls": int((typ == "muni").sum()), "special_canton_polls": int((typ != "muni").sum()),
             "dropped_total_columns": dropped_total_cols, "dropped_total_rows": dropped_total_rows, "valid_votes_polls": float(np.nansum(V)),
             "constituency_list_cells_compared_with_chiffre_electoral": n, "cells_differing": bad, "publisher_names_not_matched": noname[:10],
             "publisher_total_source": "CK_CEListes_2024.xlsx, 'Chiffre electoral' row of each constituency sheet"}
    return {"name": arg, "tested_on": "Belgium, Chamber of Representatives, 9 June 2024, list votes by municipality", "kind": "lists",
            "ids": [c[1] for c in cells], "muni": [c[2] for c in cells], "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
