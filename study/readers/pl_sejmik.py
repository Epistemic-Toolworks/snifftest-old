"""Poland, local elections 7 April 2024, voivodeship assemblies (sejmiki), list votes by polling commission. arg: "pl-nat-2024-04-07".
Reads protokoly_po_obwodach_sejmik_wojewodztwa_csv.zip: 16 CSVs (one per voivodeship; ';', UTF-8 BOM). Each file holds, for every district of that
voivodeship, its own block of columns "Głosy na listę nr <k> - <committee>" (the header repeats the same names once per district block, so the header is read
positionally, not by name); a commission has numbers only in its own district's block, other blocks are blank.
A poll is a row: "Teryt Gminy" + "Nr komisji"; id "<TERYT>|<Nr komisji>". Rows dropped: rows with no number in any list column of their district block
(counted in facts); no total rows exist in the file.
Options: committee names as published, in order of first appearance over the 16 files; the same name in different voivodeships is one option, NaN where the
committee has no list in the poll's district.
Municipality: "Teryt Gminy". Ballot style: voivodeship + district ("<voivodeship> / okręg <Nr okręgu>"), lists differ by district (Nr okręgu repeats across voivodeships).
Type of poll: README rule 5, type = style, a type with fewer than 150 polls "other types". Kind: lists, ref None.
`facts` compares, per voivodeship, the valid votes on lists with the publisher's 2024-sejmiki-po-wojewodztwach.xlsx; committee columns are not compared.
"""
import io
import csv
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

TITLE = {"pl-nat-2024-04-07": "Poland, voivodeship assemblies (sejmiki), 7 April 2024, list votes by polling commission"}
PFX = "Głosy na listę nr "


def read(root, arg="pl-nat-2024-04-07"):
    base = Path(root) / arg
    names, rows = [], []
    ids, muni, style, parts = [], [], [], []
    regs, vots = [], []
    dead_n = 0; nfiles = 0; per_voiv = {}
    with zipfile.ZipFile(base / "protokoly_po_obwodach_sejmik_wojewodztwa_csv.zip") as z:
        for member in z.namelist():
            if not member.endswith(".csv"):
                continue
            nfiles += 1
            raw = z.read(member).decode("utf-8-sig")
            head = next(csv.reader(io.StringIO(raw), delimiter=";"))
            t = pd.read_csv(io.StringIO(raw), sep=";", header=None, skiprows=1, dtype=str)
            li = [i for i, c in enumerate(head) if c.startswith(PFX)]
            num = t[li].apply(pd.to_numeric, errors="coerce")
            dist = t[head.index("Nr okręgu")]
            voiv = t[head.index("Województwo")] if False else None
            # which columns belong to which district: those with any number inside it
            own = np.zeros(len(t), bool)
            blocks = {}
            for d, g in num.groupby(dist.to_numpy()):
                blocks[d] = [c for c in li if g[c].notna().any()]
            for d, cs in blocks.items():
                m = (dist == d).to_numpy()
                own |= m & num.loc[:, cs].notna().any(axis=1).to_numpy()
            vname = Path(member).name
            keep = own
            dead_n += int((~keep).sum())
            sub = t[keep]
            ir = [i for i, c in enumerate(head) if c.startswith("Liczba wyborców uprawnionych do głosowania")]
            iv = [i for i, c in enumerate(head) if c.replace("\xa0", " ") == "Liczba wyborców, którym wydano karty do głosowania w lokalu wyborczym oraz w głosowaniu korespondencyjnym (łącznie)"]   # voters issued a card, at the station and by post, in all (a count of people; "Liczba kart wyjętych z urny" equals valid + invalid cards in every row)
            regs.append(pd.to_numeric(sub[ir[0]], errors="coerce").to_numpy(float) if ir else np.full(len(sub), np.nan))
            vots.append(pd.to_numeric(sub[iv[0]], errors="coerce").to_numpy(float) if iv else np.full(len(sub), np.nan))
            part = pd.DataFrame(index=range(len(sub)))
            for d, cs in blocks.items():
                for c in cs:
                    nm = head[c].split(" - ", 1)[1]
                    if nm not in names:
                        names.append(nm)
            vi = {nm: j for j, nm in enumerate(names)}
            parts.append((sub.reset_index(drop=True), num[keep].reset_index(drop=True), dist[keep].reset_index(drop=True), blocks, head, vname))
    V = np.full((sum(len(p[0]) for p in parts), len(names)), np.nan)
    r0 = 0
    for sub, num, dist, blocks, head, vname in parts:
        n = len(sub)
        for d, cs in blocks.items():
            m = (dist == d).to_numpy()
            for c in cs:
                nm = head[c].split(" - ", 1)[1]
                V[r0:r0 + n][m, names.index(nm)] = num.loc[m, c].to_numpy(float)
        ids += (sub[head.index("Teryt Gminy")] + "|" + sub[head.index("Nr komisji")]).tolist()
        muni += sub[head.index("Teryt Gminy")].tolist()
        style += [vname.replace("wojewodztwo_", "").replace("_utf8.csv", "") + " / okręg " + str(d) for d in dist]
        r0 += n
    assert len(set(ids)) == len(ids), "poll ids repeat"
    sc = pd.Series(style).value_counts()
    grp = [s if sc[s] >= 150 else "other types" for s in style]
    # the publisher's totals: rows = voivodeships, columns = committees
    import openpyxl
    wb = openpyxl.load_workbook(base / "2024-sejmiki-po-wojewodztwach.xlsx", read_only=True)
    ws = wb.worksheets[0]
    allr = list(ws.iter_rows(values_only=True)); wb.close()
    hdr = list(allr[0])
    pub_valid = None
    for j, h in enumerate(hdr):
        if isinstance(h, str) and h.startswith("Liczba głosów ważnych oddanych łącznie"):
            pub_valid = {r[0]: float(r[j]) for r in allr[1:]}
    vv = pd.Series(np.nansum(V, axis=1)).groupby([x.split(" / ")[0] for x in style]).sum()
    bad = {k: (float(vv.get(k, np.nan)), v) for k, v in pub_valid.items() if vv.get(k, np.nan) != v}
    facts = {"files": nfiles, "polls": len(ids), "rows_dropped_no_result": dead_n, "valid_votes_polls": float(np.nansum(V)),
             "valid_votes_publisher_voivodeships": float(sum(pub_valid.values())), "voivodeships_valid_votes_differing": bad,
             "options": len(names), "styles": int(len(sc)), "committee_columns_of_publisher_xlsx": "not compared (see VERIFY.txt)"}
    return {"name": arg, "tested_on": TITLE[arg], "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"lists": {"opts": names, "V": V, "ref": None}}, "facts": facts,
            **({"turnout": tn} if (tn := {k: np.concatenate(a) for k, a in (("registered", regs), ("voters", vots)) if not all(np.isnan(x).all() for x in a)}) else {})}
