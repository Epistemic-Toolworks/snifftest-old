"""Belgium, 26 May 2019, list votes by municipality (FPS Interior's "results by commune", ParCommunes.zip), four votes:
arg: be-nat-2019-05-26 (Chamber of Representatives, members CK/CK_K_<constituency code>.xlsx), be-eu-2019-05-26 (European Parliament, EU/EU_K_*),
be-fl-2019-05-26 (Flemish Parliament, VL/VL_K_*), be-wal-2019-05-26 (Walloon Parliament, WL/WL_K_*). Same layout as be.py (2024), which has the
2024 file names written into it and so could not be reused unchanged; the rules are the same as be.py's.
Files in each folder: ParCommunes.zip (the same zip, hard-linked into the four folders; 705 members; only the vote's own *_K_<code>.xlsx are read:
ONE FILE PER ELECTORAL CONSTITUENCY, one sheet per electoral canton, one column per municipality plus a last TOTAUX/TOTAAL column, one row per list,
a last TOTAUX/TOTALEN row); <vote>_K.xlsx (the publisher's list votes by canton, one sheet per constituency, including the special cantons that the commune
files do not have, and a total column); <vote>_CEListes.xlsx (the publisher's "chiffre electoral" elements per list and constituency).
Poll: one municipality column of a canton sheet (ids "<constituency code>|<canton code>|<commune>"), plus the special cantons of the K file that are not
municipalities: columns "Canton Special: Aff.etrangeres ..." (foreign affairs) and the "(e5)" cantons (Brussels and Eupen), kept as polls with their own types.
Where the zip's canton sheets already carry a column of the same name as a K-file special canton, nothing is added twice: special columns are taken from the
K file only (the zip files hold municipalities only). Dropped as totals: the last TOTAUX/TOTAAL column of each canton sheet, the TOTAUX/TOTALEN row, and
the "COLLEGE FR"/"COLLEGE NL" marker rows of the European files (no numbers of their own); counted in facts.
Options: the lists as named in the file (the NAME is the key; list numbers are reused); a list not standing in a constituency is NaN there. Blank/invalid are
not in these tables. Style: the constituency (code). Type of poll: the constituency for municipalities; "<constituency> E5" / "<constituency> foreign affairs"
for the special cantons. Municipality: for municipalities the canton ("<constituency>|<canton>"), for special cantons the canton name. Kind: lists. ref None.
facts: per constituency and list, the sums against (a) the publisher's own canton file (<vote>_K.xlsx TOTAL column) and (b) the publisher's chiffre electoral
sheet rows 'Nombre de votes de liste' and 'Chiffre electoral' (the chiffre electoral adds candidate-vote ballots to the list votes, so it is larger than the
list votes; both are reported, nothing is adjusted)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

CFG = {
    "be-nat-2019-05-26": {"pre": "CK", "k": "CK_K.xlsx", "ce": "CK_CEListes.xlsx", "what": "Belgium, Chamber of Representatives, 26 May 2019, list votes by municipality"},
    "be-eu-2019-05-26": {"pre": "EU", "k": "EU_K_v2.xlsx", "ce": "EU_CEListes.xlsx", "what": "Belgium, European Parliament, 26 May 2019, list votes by municipality"},
    "be-fl-2019-05-26": {"pre": "VL", "k": "VL_K.xlsx", "ce": "VL_CEListes.xlsx", "what": "Belgium, Flemish Parliament, 26 May 2019, list votes by municipality"},
    "be-wal-2019-05-26": {"pre": "WL", "k": "WL_K.xlsx", "ce": "WL_CEListes.xlsx", "what": "Belgium, Walloon Parliament, 26 May 2019, list votes by municipality"},
}
ISTOT = ("TOTAUX", "TOTALEN", "TOTAAL", "TOTAL")


def _clean(s):
    return re.sub(r"\s*\n\s*-?\s*\n?\s*", "/", str(s)).strip()


def _lab(v):
    return str(v).strip() if isinstance(v, str) else None


def read(root, arg="be-nat-2019-05-26"):
    cfg = CFG[arg]
    pre = cfg["pre"]
    d = Path(root) / arg
    z = zipfile.ZipFile(d / "ParCommunes.zip")
    members = sorted(n for n in z.namelist() if re.search(r"/%s/%s_K_\d+\.xlsx$" % (pre, pre), n))
    cells = []  # (constituency, id, muni, type, {list: votes})
    order = {}
    dropped_total_cols = dropped_total_rows = dropped_marker_rows = 0
    for n in members:
        c = re.search(r"%s_K_(\d+)" % pre, n).group(1)
        x = pd.ExcelFile(io.BytesIO(z.read(n)))
        for s in x.sheet_names:
            t = pd.read_excel(x, s, header=None)
            hr = [i for i in range(len(t)) if isinstance(t.iat[i, 1], str) and t.iat[i, 1].startswith(("Communes", "Gemeenten"))][0]
            canton = re.match(r"\s*(\d+)", str(t.iat[0, 1])).group(1)
            hdr = [_clean(v) for v in t.iloc[hr]]
            body = t.iloc[hr + 1:]
            lab = body[1].astype(str)
            istot = lab.str.upper().str.startswith(ISTOT)
            dropped_total_rows += int(istot.sum()); body = body[~istot]
            mark = body[1].astype(str).str.upper().str.startswith("COLLEGE")
            dropped_marker_rows += int(mark.sum()); body = body[~mark]
            assert hdr[-1].upper().startswith(ISTOT), hdr[-1]; dropped_total_cols += 1
            names = body[1].astype(str).tolist()
            for j in range(2, t.shape[1] - 1):
                v = pd.to_numeric(body[j], errors="coerce").values
                cells.append((c, f"{c}|{canton}|{hdr[j]}", f"{c}|{canton}", "muni", dict(zip(names, v))))
                for nm in names:
                    order.setdefault(nm, len(order))
    # special cantons from the K file
    x = pd.ExcelFile(d / cfg["k"])
    kdict = {}  # constituency -> {list: total}
    nspecial = 0
    kextra = {}  # (constituency code or K sheet name, list) -> votes of the Rhode-Saint-Genese canton, which the K file keeps on a sheet of its own
    for s in x.sheet_names:
        if "," in s or s == "23101":
            t = pd.read_excel(x, s, header=None)
            blk = None
            for i in range(1, len(t)):
                lb = str(t.iat[i, 1]); v = pd.to_numeric(t.iat[i, t.shape[1] - 1], errors="coerce")
                if lb.upper().startswith(ISTOT): continue
                if lb.upper().startswith("COLLEGE"): continue
                if lb in ("BRABANT FLAMAND", "BRUXELLES-CAPITALE"):
                    blk = {"BRABANT FLAMAND": "24062", "BRUXELLES-CAPITALE": "21004"}[lb]; continue
                kextra[(blk or "24", lb)] = kextra.get((blk or "24", lb), 0) + (v if np.isfinite(v) else 0)
            continue
        t = pd.read_excel(x, s, header=None)
        # find the sheet's constituency code: the sheet name (EU uses short codes: 1 -> 01? map through the zip's codes below)
        body = t.iloc[1:]
        lab = body[1].astype(str)
        tot_row = lab.str.upper().str.startswith(ISTOT)
        body = body[~tot_row]
        body = body[~body[1].astype(str).str.upper().str.startswith("COLLEGE")]
        names = body[1].astype(str).tolist()
        kdict[s] = {"names": names, "total": pd.to_numeric(body[t.shape[1] - 1], errors="coerce").values}
        for j in range(2, t.shape[1] - 1):
            h = _clean(t.iat[0, j])
            if re.search(r"\(e5\)", h, re.I):
                ty = "E5"
            elif h.startswith("Canton Sp"):
                ty = "foreign affairs"
            else:
                continue
            nspecial += 1
            cells.append((s, f"{s}|{h[:40]}", h, ty, dict(zip(names, pd.to_numeric(body[j], errors="coerce").values))))
            for nm in names:
                order.setdefault(nm, len(order))
    opts = sorted(order, key=order.get)
    col = {o: i for i, o in enumerate(opts)}
    V = np.full((len(cells), len(opts)), np.nan)
    for i, (_, _, _, _, dct) in enumerate(cells):
        for k, v in dct.items():
            V[i, col[k]] = v
    # the K file names its sheets by constituency code; the EU K file uses short codes (1, 3, ...): match them to the zip's codes by list-total equality
    cons = np.array([c[0] for c in cells]); typ = np.array([c[3] for c in cells])
    zcodes = sorted(set(cons[typ == "muni"]))
    def key_for(ks):
        if ks in zcodes: return ks
        cand = [zc for zc in zcodes if zc.startswith(ks.zfill(0)) and len(zc) > len(ks)]
        return cand[0] if len(cand) == 1 else ks
    # special cantons were appended with the K-file sheet name; rename to the zip's constituency code where the sheet name is short
    ren = {}
    for ks in sorted(kdict, key=len, reverse=True):
        if ks in zcodes: ren[ks] = ks
        else:
            m = [zc for zc in zcodes if zc[:len(ks)] == ks and zc not in ren.values()]
            ren[ks] = m[0] if len(m) == 1 else ks
    # (for EU the short codes are province/region prefixes: 1 Antwerp 11002, 3 West Flanders 31005, ...)
    cons = np.array([ren.get(c, c) if t_ != "muni" else c for c, t_ in zip(cons, typ)])
    # names
    cname = {}
    try:
        ce = pd.ExcelFile(d / cfg["ce"])
        for sh in ce.sheet_names:
            if sh.startswith("Seat_"):
                t0 = pd.read_excel(ce, sh, header=None)
                s0 = str(t0.iat[0, 0])
                cname[sh[6:]] = _clean(s0.split("\n")[1]) if "\n" in s0 else sh[6:]
    except Exception:
        ce = None
    style = [f"{c} {cname.get(c, '')}".strip() for c in cons]
    grp = [style[i] if typ[i] == "muni" else f"{style[i]} {typ[i]}" for i in range(len(cells))]
    # Checker's correction, 19 Dec 2026 (README rule 4: a style is the area inside which the same options are on the ballot). Inside a constituency a few polls carry
    # other lists than the rest: in the European file the six municipalities with language facilities of Brussels-Halle-Vilvoorde (canton 23101: Drogenbos, Kraainem,
    # Linkebeek, Rhode-Saint-Genese, Wemmel, Wezembeek-Oppem) also carry the lists of the French college (PS, MR, ECOLO, ...) that the other 59 municipalities of that
    # constituency do not. Polls whose set of lists differs from the commonest set of their constituency get a style (and type) of their own; the figures are not changed.
    pat = pd.Series([np.isfinite(V[i]).tobytes() for i in range(len(cells))])
    sty = pd.Series(style)
    variants = {}
    for s_ in sty.unique():
        ix = list(sty.index[sty == s_])
        vc = pat[ix].value_counts()
        if len(vc) > 1:
            for k, pt in enumerate(vc.index[1:], start=2):
                suffix = f"(ballot variant {k})"
                for i in ix:
                    if pat[i] == pt:
                        grp[i] = f"{s_} {suffix}" if grp[i] == s_ else f"{grp[i]} {suffix}"
                        style[i] = f"{s_} {suffix}"
                variants[f"{s_} {suffix}"] = int((pat[ix] == pt).sum())
    # --- checks
    facts = {"canton_sheets_files": len(members), "municipality_polls": int((typ == "muni").sum()), "special_canton_polls": int((typ != "muni").sum()),
             "dropped_total_columns": dropped_total_cols, "dropped_total_rows": dropped_total_rows, "dropped_college_marker_rows": dropped_marker_rows,
             "valid_votes_polls": float(np.nansum(V)), "polls_given_a_style_of_their_own_because_their_set_of_lists_differs": variants, "constituency_codes_in_zip": zcodes, "K_sheets": list(kdict)}
    # (a) against the canton file's TOTAL column
    bad = n_ = 0; diffs = []
    for ks, kd in kdict.items():
        sel = cons == ren.get(ks, ks)
        if not sel.any():
            facts.setdefault("K_sheets_not_matched_to_a_zip_constituency", []).append(ks); continue
        for nm, val in zip(kd["names"], kd["total"]):
            if not np.isfinite(val): continue
            n_ += 1
            got = np.nansum(V[sel, col[nm]]) if nm in col else np.nan
            val = val + kextra.get((ren.get(ks, ks), nm), 0) + (kextra.get(("24", nm), 0) if ren.get(ks, ks) == "24062" and pre == "EU" else 0)
            if got != val:
                bad += 1; diffs.append((ks, nm, int(got) if np.isfinite(got) else None, int(val)))
    facts["constituency_list_cells_compared_with_K_file_total"] = n_; facts["cells_differing_from_K_file_total"] = bad; facts["K_file_differences_first"] = diffs[:12]
    # (b) against chiffre electoral sheets
    if ce is not None:
        offL, offC = {}, {}
        for sh in ce.sheet_names:
            if sh.startswith("Seat_"): continue
            t0 = pd.read_excel(ce, sh, header=None)
            c0 = sh[1:]
            for rowlab, store in (("Nombre de votes de liste", offL), ("Chiffre", offC)):
                r = t0[t0[0].astype(str).str.startswith(rowlab)]
                if len(r):
                    r = r.iloc[0]
                    store[c0] = {_clean(t0.iat[0, j]).split("/", 1)[-1]: float(r[j]) for j in range(1, t0.shape[1]) if pd.notna(r[j])}
        for nm_, store in (("list_votes_row", offL), ("chiffre_electoral_row", offC)):
            b = n2 = 0; unmatched = []
            for c0, dct in store.items():
                if pre == "EU":  # the sheets are electoral colleges: L63023 German, L92094 French, L12025 Dutch (the Brussels voters choose a college)
                    sel = (cons == "63023") if c0 == "63023" else (cons != "63023")
                else:
                    sel = np.array([x.startswith(c0) or x == c0 for x in cons])
                for nm, val in dct.items():
                    if nm not in col:
                        unmatched.append((c0, nm)); continue
                    n2 += 1
                    if np.nansum(V[sel, col[nm]]) != val: b += 1
            facts[f"cells_compared_with_CEListes_{nm_}"] = n2; facts[f"cells_differing_from_CEListes_{nm_}"] = b; facts[f"CEListes_{nm_}_names_not_matched"] = unmatched[:6]
    return {"name": arg, "tested_on": cfg["what"], "kind": "lists", "ids": [c[1] for c in cells], "muni": [c[2] for c in cells], "grp": grp, "style": style,
            "contests": {"lists": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
