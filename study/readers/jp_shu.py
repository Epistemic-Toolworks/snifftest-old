"""Japan, House of Representatives general election of 8 February 2026 (51st), results by municipality (開票区), the Ministry of Internal Affairs and
Communications' own spreadsheets (soumu.go.jp, page senkyo_s/data/shugiin51/shikuchouson.html), as forwarded from the prefectural election commissions. arg:
  jp-nat-2026-02-08     single-member-district vote (小選挙区): 47 files smd_NN_<id>.xlsx, one per prefecture, one sheet per district (第N区; 289 districts);
                        kind races: one contest, one seat per district, candidates differ by district; style = "prefecture|district"; one column per party label,
                        candidates with no party (無所属) or sharing a label inside one district are summed in "other candidates".
  jp-nat-2025-07-20     House of Councillors, 20 July 2025 (27th), prefectural constituency vote (選挙区) by municipality, from the same ministry's page
                        senkyo_s/data/sangiin27/sangiin27_8_NN.html (the "選挙区" link of each prefecture): 47 files sen_NN_<id>.xlsx in the same two-column layout as
                        the 2026 files (one sheet = one prefecture = one contest of 1 to 6 seats; kind races, style = prefecture). Tokyo's file has another layout and
                        every count in it is fractional: not read. A prefecture whose counts are fractional (按分: ballots naming a name shared by two candidates are
                        split in proportion) cannot be held as whole numbers and is left out, named in facts. The 2025 PROPORTIONAL files (by party and municipality,
                        pr_NN) are fractional almost everywhere (the party's total includes apportioned name votes): not read, not kept (see SOURCE of the 2026 folders).
  jp-nat-2026-02-08-pr  proportional vote (比例代表): 11 files pr_block_<block>.xlsx, one per block, one sheet per prefecture of the block; kind lists: one contest
                        (national parties; the parties on a block's ballot differ a little, NaN where a party has no list in a block); style = block (the file).
POLL = the lowest unit a row gives (a city, town or village that has no rows beneath it; a ward of a designated city; a part of a ward where the file splits one).
The layout is two label columns: column A = a city or a county (郡), column B = what lies under it (a ward, or a town or village of the county); a ward the file
splits between districts has rows named like "札幌市北区" followed by "札幌市北区第１", "…第２" (all in column B). DROPPED as totals/subtotals: (1) a column-A row
that has column-B rows beneath it (a city's or county's subtotal) or whose every cell is blank (one label-only row, 北設楽郡), (2) a column-B row immediately followed by rows whose names begin with its name and whose
sums equal it (a ward subtotal over its parts), (3) rows whose column-A label ends in 計 (district total 第N区計, 指定都市計, その他市計, 町村計, 県計/都計/道計/府計),
header rows. Every other row is a poll; nothing void or merged is marked. Types of poll: the files have no such column: "all" (smd); for the PR lists over 11 blocks the type is the block, written in full (a block with under 150 polls is not pooled into "other types" here, so that every type lies inside one style; the runner pools). Municipality: the city or county
over a poll in column B; for a poll with no row above it, the electoral district (smd) or the prefecture (pr: there is no district in that file).
Cells are text with commas and trailing spaces; a blank cell where a count belongs (PR: 12 tiny villages' rows, one or more parties blank) keeps its row, is read as 0 and counted in facts. A district with a single candidate
(unopposed) would be left out and named in facts["unopposed_races_left_out"].
Totals: every district sheet has its own 第N区計 row; every prefecture sheet of a PR file has its 県計 (都計/道計/府計), 指定都市計, その他市計 and 町村計 rows.
facts sets the unit sums against them (all candidate/party columns), and each poll's candidate sum against the row's own 得票数計 column where the file has one;
differences are listed, nothing adjusted."""
import re
from pathlib import Path

import numpy as np
import openpyxl

OTHER = "other candidates"
IND = "無所属"


def _num(x):
    if x is None:
        return None
    s = str(x).strip().replace(",", "").replace("　", "")
    if s == "":
        return None
    return float(s) if "." in s else int(s)


def _label(x):
    return "" if x is None else str(x).strip().replace("　", "")


def _sheet(rows, pr):
    """-> header labels (party per column), list of (A, B, values list) data rows."""
    hdr = rows[6] if pr else rows[6]
    nc = 0
    if pr:
        while 2 + nc < len(hdr) and _label(hdr[2 + nc]):
            nc += 1
    else:
        while 2 + nc < len(rows[4]) and _label(rows[4][2 + nc]) and _label(rows[4][2 + nc]) != "得票数計":
            nc += 1
    parties = [_label(hdr[2 + j]) for j in range(nc)]
    cand = None if pr else [_label(rows[4][2 + j]) for j in range(nc)]
    data = []
    for r in rows[8:]:
        a, b = _label(r[0]), _label(r[1])
        if not a and not b:
            continue
        vals = [_num(r[2 + j]) for j in range(nc)]
        tot = None if pr else _num(r[2 + nc])
        data.append((a, b, vals, tot))
    return parties, cand, data


def _classify(data):
    """Return list of (kind, index): 'total', 'sub', 'poll' and the municipality for polls."""
    n = len(data)
    kind = ["poll"] * n
    mun = [None] * n
    prefix_not_sum = 0
    i = 0
    cur = None
    for i, (a, b, v, t) in enumerate(data):
        if a and a.endswith("計"):
            kind[i] = "total"; cur = None
        elif a:
            cur = i
            kids = 0
            for k in range(i + 1, n):
                if data[k][0]:
                    break
                kids += 1
            if kids or all(x is None for x in v):
                kind[i] = "sub"      # a city/county subtotal; or a label row with every cell blank and no rows under it (one in the PR files: 北設楽郡, its three towns sit above it under 愛知県新城設楽事務所)
            mun[i] = None
        else:
            mun[i] = data[cur][0] if cur is not None else None
    # ward subtotals over parts (column-B rows only)
    for i, (a, b, v, t) in enumerate(data):
        if kind[i] != "poll" or a:
            continue
        run = []
        for k in range(i + 1, n):
            if data[k][0] or not data[k][1].startswith(b) or len(data[k][1]) <= len(b):
                break
            run.append(k)
        if run:
            ok = all(sum((data[k][2][j] or 0) for k in run) == (v[j] or 0) for j in range(len(v)))
            if ok:
                kind[i] = "sub"
            else:
                prefix_not_sum += 1
    return kind, mun, prefix_not_sum


def _read_files(folder, pr):
    if pr:
        fs = sorted(Path(folder).glob("pr_block_*.xlsx"))
    else:
        fs = sorted(f for f in Path(folder).glob("smd_*.xlsx") if re.fullmatch(r"smd_\d\d_\d+\.xlsx", f.name))
    return fs


def read(root, arg="jp-nat-2026-02-08"):
    arg = arg or "jp-nat-2026-02-08"
    assert arg in ("jp-nat-2026-02-08", "jp-nat-2026-02-08-pr", "jp-nat-2025-07-20"), arg
    pr = arg.endswith("-pr")
    s25 = arg == "jp-nat-2025-07-20"
    folder = Path(root) / arg
    files = _read_files(folder, pr)
    if s25:
        files = sorted(f for f in Path(folder).glob("sen_*.xlsx") if re.fullmatch(r"sen_\d\d_\d+\.xlsx", f.name))
    assert len(files) == (11 if pr else 47), len(files)
    not_read = []
    ids, muni, grp, style, rows = [], [], [], [], []   # rows: (label->value dict)
    label_order = []
    unopposed, blank_cells, fractional, blank_where = [], 0, [], []
    nrows_file = 0
    dropped = {"column-A rows with column-B rows beneath (city/county subtotals)": 0, "ward subtotals over parts": 0, "rows ending in 計 (totals)": 0}
    prefix_bad = 0
    cmp_total, cmp_bad = 0, []
    row_total_ok, row_total_n = 0, 0
    seen = set()
    for f in files:
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        for ws in wb.worksheets:
            allrows = list(ws.iter_rows(values_only=True))
            if s25 and not (len(allrows) > 8 and any("党派名" in _label(c) for c in allrows[6])):
                not_read.append((f.name, "different layout (header row not at row 7): the Tokyo file, whose counts are also all fractional")); continue
            if pr:
                pref = ws.title
                sty = f.stem.replace("pr_block_", "")
            else:
                pref = _label(allrows[3][0]).replace("選挙管理委員会", "")
                sty = pref if s25 else f"{pref}|{ws.title}"
            parties, cand, data = _sheet(allrows, pr)
            nrows_file += len(data)
            if any(isinstance(x, float) for (_a, _b, v, t) in data for x in v + [t]):
                fractional.append(sty); continue
            kind, mun, pbad = _classify(data)
            prefix_bad += pbad
            # candidates: label per column, with OTHER rule (smd)
            if not pr:
                cnt = {}
                for p in parties:
                    cnt[p] = cnt.get(p, 0) + 1
                labs = [OTHER if (p == IND or p == "" or cnt[p] > 1) else p for p in parties]
                if len(parties) <= 1:
                    unopposed.append(sty); continue
            else:
                labs = list(parties)
            for L in labs:
                if L not in label_order:
                    label_order.append(L)
            sums = np.zeros(len(parties))
            tot_rows = {}
            for (a, b, v, t), kd, mu in zip(data, kind, mun):
                if kd == "sub":
                    if a and all(x is None for x in v):
                        dropped["label-only rows with every cell blank"] = dropped.get("label-only rows with every cell blank", 0) + 1
                    else:
                        dropped["column-A rows with column-B rows beneath (city/county subtotals)" if a else "ward subtotals over parts"] += 1
                    continue
                if kd == "total":
                    dropped["rows ending in 計 (totals)"] += 1
                    tot_rows[a] = v
                    continue
                name = (f"{mu}|{b}" if mu else f"|{b}") if b else a
                pid = f"{sty}|{pref}|{name}" if pr else f"{sty}|{name}"
                k = 2
                while pid in seen:
                    pid = f"{sty}|{name}#{k}"; k += 1
                seen.add(pid)
                if any(x is None for x in v):
                    blank_cells += sum(x is None for x in v)
                    blank_where.append(pid)
                d = {}
                for L, x in zip(labs, v):
                    d[L] = d.get(L, 0.0) + (float(x) if x is not None else 0.0)
                if t is not None:
                    row_total_n += 1
                    row_total_ok += int(sum(x or 0 for x in v) == t)
                sums += np.array([x or 0 for x in v], float)
                ids.append(pid)
                muni.append((f"{pref}|{ws.title}" if not pr else pref) if (not b or not mu) else f"{pref}|{mu}")
                grp.append(sty if pr else "all")
                style.append(sty)
                rows.append(d)
            for tname, tv in tot_rows.items():
                if tname.endswith("区計") or tname.endswith("県計") or tname.endswith("都計") or tname.endswith("道計") or tname.endswith("府計"):
                    cmp_total += 1
                    if [x or 0 for x in tv] != [int(s) for s in sums]:
                        cmp_bad.append((sty, tname))
    # pr: lists over several ballot styles: the type is the style, written in full (a block with under 150 polls is NOT pooled into "other types" here,
    # so that every type lies inside one style; pooling is left to the runner, as in co_cong18.py)
    labels = [x for x in label_order if x != OTHER] + ([OTHER] if OTHER in label_order else [])
    Vm = np.full((len(ids), len(labels)), np.nan)
    for i, d in enumerate(rows):
        for L, x in d.items():
            Vm[i, labels.index(L)] = x
    # NaN rule: in the pr file a party with no list in a block is NaN; in smd a party absent from a district is NaN; the OTHER column is 0 where there are none?
    if not pr and OTHER in labels:
        pass
    facts = {"files": len(files), "rows_in_sheets_below_header": nrows_file, "polls": len(ids), "rows_dropped": dropped,
             "ward_prefix_rows_not_equal_to_their_parts_kept": prefix_bad,
             "blank_count_cells_in_poll_rows_read_as_0": blank_cells,
             "unopposed_races_left_out": unopposed,
             "districts_left_out_fractional_votes": fractional,
             "files_not_read": not_read,
             "polls_with_a_blank_count_cell": blank_where[:30],
             "poll_candidate_sum_equals_row_total_column": {"rows_with_the_column": row_total_n, "equal": row_total_ok} if not pr else "no 得票数計 column in these files",
             "unit_sums_vs_publisher_total_rows": {"total_rows_compared (district 区計, or prefecture 県計/都計/道計/府計)": cmp_total, "different": cmp_bad},
             "valid_votes": int(np.nansum(Vm)),
             "sums": {L: int(np.nansum(Vm[:, j])) for j, L in enumerate(labels)}}
    if pr:
        return {"name": arg, "tested_on": "Japan, House of Representatives proportional vote (11 blocks), 8 Feb 2026, by municipality/ward",
                "kind": "lists", "ids": ids, "muni": muni, "grp": grp, "style": style, "contests": {"proportional": {"opts": labels, "V": Vm, "ref": None}}, "facts": facts}
    if s25:
        return {"name": arg, "tested_on": "Japan, House of Councillors election by prefecture (選挙区, one contest per prefecture, 1 to 6 seats), 20 Jul 2025, by municipality/ward",
                "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style, "contests": {"prefecture": {"opts": labels, "V": Vm, "ref": None}}, "facts": facts}
    return {"name": arg, "tested_on": "Japan, House of Representatives single-member districts (289), 8 Feb 2026, by municipality/ward",
            "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style, "contests": {"district": {"opts": labels, "V": Vm, "ref": None}}, "facts": facts}
