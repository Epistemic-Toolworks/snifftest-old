"""Belgium, 25 May 2014, CANDIDATE votes by municipality (FPS Interior's "results by commune", parcommunes-2014-per_gemeente.zip), six votes:
arg: be-nat-2014-05-25 (Chamber of Representatives, members ParCommunes/CK/), be-eu-2014-05-25 (European Parliament, EU/), be-fl-2014-05-25 (Flemish
Parliament, VL/), be-wal-2014-05-25 (Walloon Parliament, WL/), be-br-2014-05-25 (Brussels Parliament, BR/), be-de-2014-05-25 (German-speaking Community
Parliament, DE/). The same zip sits (hard-linked) in all six folders.
WHAT THE FILE IS. Unlike the 2019 zip (be_2019.py), this zip carries no table of LIST votes by municipality. Its files <prefix>_<canton code>_VotesNom.xlsx hold the
NOMINATIVE (preference) votes: one file per electoral canton, one sheet per list, in each sheet a block "Titulaires" (effective candidates) and a block
"Suppleants" (substitutes), one row per candidate, one column per municipality of the canton and a last TOTAUX/TOTALEN column, a TOTAUX row at the foot of each
block. (A few <prefix>_<code>_CEparCommune.xlsx files give a list's "chiffre electoral" by commune for some cantons; they are not read: they cover only
some cantons.) One ballot can carry several preference votes, so these counts are not ballots and do not add up to list votes.
Poll: one municipality column of a canton file (id "<prefix>|<canton code>|<commune name>"; a commune that is in two cantons is two polls; checked unique).
Dropped as totals: the last TOTAUX/TOTALEN column of each block and the TOTAUX/TOTALEN row of each block, counted in facts.
Options: the candidates, one option per candidate per block, named "<list name> | T<rank> <name>" (effective) or "<list name> | S<rank> <name>" (substitute): a
candidate who is both effective and substitute is two options, because the file counts the two separately. List names are taken without the list number (numbers are
reused). An option is NaN at a poll of a canton whose constituency did not list the candidate, not 0. Kind: lists (one contest "candidate votes"), ref None.
Style (ballot style): the file has no constituency name, so the style is found from the data: polls whose set of candidates on the ballot is identical share a style
(for the Chamber and the regional parliaments this is the constituency; for the European Parliament it is the college: Dutch, French, German, or both in Brussels).
Style label = "<prefix> ballot of canton <lowest canton code of that style>". Type of poll: no column; with several styles the type is the style (README rule 5; styles
with under 150 polls are NOT merged into "other types" here, so that every type lies inside one style). Municipality = the canton ("<prefix>|<canton code>").
Blank cells: a candidate cell that is empty is kept as a poll row with NaN and counted in facts (blank_candidate_cells).
facts: rows read, polls, options, and the comparison with the publisher's own totals inside the same files: for every candidate of every canton file the sum of the
municipality cells against that candidate's TOTAUX column, and for every municipality the sum of the cells of a block against the block's TOTAUX row (counts of cells that
differ; nothing is adjusted). The zip holds no national or constituency totals file, so no further comparison is possible.
The parsed long table is cached as parquet in <root>/_derived/readers_cache/be_2014.parquet (rebuilt when missing)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ZIPNAME = "parcommunes-2014-per_gemeente.zip"
CFG = {
    "be-nat-2014-05-25": ("CK", "Belgium, Chamber of Representatives, 25 May 2014, candidate votes by municipality"),
    "be-eu-2014-05-25": ("EU", "Belgium, European Parliament, 25 May 2014, candidate votes by municipality"),
    "be-fl-2014-05-25": ("VL", "Belgium, Flemish Parliament, 25 May 2014, candidate votes by municipality"),
    "be-wal-2014-05-25": ("WL", "Belgium, Walloon Parliament, 25 May 2014, candidate votes by municipality"),
    "be-br-2014-05-25": ("BR", "Belgium, Brussels Parliament, 25 May 2014, candidate votes by municipality"),
    "be-de-2014-05-25": ("DE", "Belgium, Parliament of the German-speaking Community, 25 May 2014, candidate votes by municipality"),
}
ISTOT = ("TOTAUX", "TOTALEN", "TOTAAL", "TOTAL")


def _clean(s):
    return re.sub(r"\s*\n\s*-?\s*\n?\s*", "/", str(s)).strip()


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def _parse_file(raw, canton):
    """-> (cells, colcheck, rowcheck, dropped_cols, dropped_rows): cells = rows (canton, commune, option, votes)"""
    x = pd.ExcelFile(io.BytesIO(raw))
    cells, col_bad, col_n, row_bad, row_n, dcols, drows = [], 0, 0, 0, 0, 0, 0
    for s in x.sheet_names:
        t = pd.read_excel(x, s, header=None)
        blk, lname, hdr, rows = None, None, None, []
        for i in range(len(t)):
            c1 = t.iat[i, 1] if t.shape[1] > 1 else None
            c1s = c1 if isinstance(c1, str) else ""
            u = c1s.upper().strip()
            m = re.match(r"^(.*?)\s*-\s*(Titulaires|Titularissen|Suppl[ée]ants|Opvolgers)\b", c1s.replace("\n", " "), re.S | re.I)
            if m and not u.startswith("COMMUNES"):
                lname = re.sub(r"^\s*\d+\s*-\s*", "", m.group(1)).strip()
                blk = "T" if m.group(2).lower().startswith("titul") else "S"
                hdr, rows = None, []
            elif u.startswith(("COMMUNES", "GEMEENTEN")):
                hdr = [_clean(v) for v in t.iloc[i]]
                assert hdr[-1].upper().startswith(ISTOT), (canton, s, hdr[-1])
                dcols += 1
            elif u.startswith(ISTOT):
                drows += 1
                tot = [_num(v) for v in t.iloc[i]]
                for j in range(2, t.shape[1] - 1):
                    col = np.array([r[1][j] for r in rows], float) if rows else np.zeros(0)
                    row_n += 1
                    if not (np.isnan(tot[j]) and np.isnan(col).all()) and np.nansum(col) != tot[j]:
                        row_bad += 1
                for r in rows:
                    col_n += 1
                    if np.nansum(r[1][2:-1]) != r[1][-1]:
                        col_bad += 1
                rows = []
            elif hdr is not None and c1s and blk:
                vals = [_num(v) for v in t.iloc[i]]
                rk = _num(t.iat[i, 0])
                opt = f"{lname} | {blk}{int(rk) if np.isfinite(rk) else '?'} {re.sub(r'\s+', ' ', c1s).strip()}"
                rows.append((opt, np.array(vals, float)))
                for j in range(2, t.shape[1] - 1):
                    cells.append((canton, hdr[j], opt, vals[j]))
    return cells, (col_bad, col_n), (row_bad, row_n), dcols, drows


def _cached(root, arg):
    pre = CFG[arg][0]
    cdir = Path(root) / "_derived" / "readers_cache"
    cp = cdir / f"be_2014_{pre}.parquet"
    fp = cdir / f"be_2014_{pre}_facts.json"
    if cp.exists() and fp.exists():
        import json
        return pd.read_parquet(cp), json.loads(fp.read_text())
    import json
    z = zipfile.ZipFile(Path(root) / arg / ZIPNAME)
    mem = sorted(n for n in z.namelist() if re.search(r"/%s/%s_\d+_VotesNom\.xlsx$" % (pre, pre), n))
    allc, cb, cn, rb, rn, dc, dr = [], 0, 0, 0, 0, 0, 0
    for n in mem:
        canton = re.search(r"_(\d+)_VotesNom", n).group(1)
        c, a, b, d1, d2 = _parse_file(z.read(n), canton)
        allc += c; cb += a[0]; cn += a[1]; rb += b[0]; rn += b[1]; dc += d1; dr += d2
    d = pd.DataFrame(allc, columns=["canton", "commune", "opt", "v"])
    f = {"files": len(mem), "candidate_rows_checked_against_TOTAUX_column": cn, "candidate_rows_whose_commune_sum_differs_from_TOTAUX_column": cb,
         "commune_x_block_cells_checked_against_TOTAUX_row": rn, "commune_x_block_cells_whose_candidate_sum_differs_from_TOTAUX_row": rb,
         "total_columns_dropped(blocks)": dc, "total_rows_dropped(blocks)": dr}
    cdir.mkdir(parents=True, exist_ok=True)
    d.to_parquet(cp); fp.write_text(json.dumps(f))
    return d, f


def read(root, arg="be-nat-2014-05-25"):
    pre, what = CFG[arg]
    d, f = _cached(root, arg)
    d = d.copy()
    d["pk"] = pre + "|" + d.canton + "|" + d.commune
    rep = int(d.duplicated(["pk", "opt"]).sum())
    opts = list(pd.unique(d.opt))
    codes, uniq = pd.factorize(d.pk)
    V = np.full((len(uniq), len(opts)), np.nan)
    V[codes, d.opt.map({o: i for i, o in enumerate(opts)}).values] = d.v.values
    idx = d.drop_duplicates("pk").reset_index(drop=True)
    # ballot style = the set of candidates on the ballot at the poll (cantons with the same set share a style)
    present = pd.DataFrame(~np.isnan(V), index=uniq)
    sig = {}
    for pk, row in present.iterrows():
        sig.setdefault(hash(row.values.tobytes()), []).append(pk)
    first_canton = {h: min(p.split("|")[1] for p in pks) for h, pks in sig.items()}
    lab = {pk: f"{pre} ballot of canton {first_canton[h]}" for h, pks in sig.items() for pk in pks}
    st = pd.Series([lab[p] for p in uniq])
    grp = st.tolist()   # type of poll: no column; several styles, so the type is the style
    facts = dict(f)
    facts.update({"cell_rows": int(len(d)), "polls": int(len(uniq)), "options": len(opts), "repeated_poll_x_option": rep, "rows_dropped": 0,
                  "blank_candidate_cells": int(d.v.isna().sum()), "ballot_styles_found": int(st.nunique()),
                  "cantons": int(d.canton.nunique()), "nominative_votes_in_table": float(np.nansum(V)),
                  "publisher_list_totals": "none in the zip; only the TOTAUX column and row inside each candidate block (compared above)"})
    return {"name": arg, "tested_on": what, "kind": "lists", "ids": list(uniq), "muni": (pre + "|" + idx.canton).tolist(), "grp": grp,
            "style": st.tolist(), "contests": {"candidate votes": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
