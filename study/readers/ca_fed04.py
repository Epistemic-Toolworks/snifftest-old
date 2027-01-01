"""Canada, 38th federal general election, 28 June 2004, Elections Canada poll-by-poll results, "Format 1" (the only poll-level format the
publisher offers for 2004): canada.zip of the Official Voting Results (raw data) page holds one CSV per riding, pollbypollNNNNN.csv
(NNNNN = riding number), one row per polling station, one column per candidate (header = the candidate's name, riding-specific),
then Rejected Ballots, Total Votes (= valid + rejected) and Electors. The zip also holds the 15 summary tables (tableNN.csv): not read as polls.
arg: the data folder's name (ca-nat-2004-06-28).
Kind races. Poll = riding number + station number + station name (a blank number is a special-ballot group). Style = riding number.
Options: party label. The poll files give candidate names only; the party comes from the publisher's Table 12 (table12.csv in the folder,
  "list of candidates by electoral district and individual results"), where the cell is "<name> [**] <party>": a poll-file candidate is the
  one Table 12 cell of the same riding that starts with that name followed by a space; the rest of the cell is the party label. Every one of
  the 1,685 candidates matched exactly one cell. Candidates labelled Independent or No Affiliation, and a label two candidates share in a
  riding, are summed in "other candidates"; NaN where the riding had no such candidate.
Dropped (rule 1): stations the publisher marks, in the first candidate cell, as "Merged with No. ..." (merged into another station),
  "Void" or "No poll held"; the other cells of such a row are blank. Nothing else is dropped: the files have no total rows.
Type of poll: no column. Blank number and name "Group 1/Groupe 1" or "Group 2/Groupe 2" -> special ballot group 1 / 2; number 600 to 699 ->
  advance; name starting "Mobile poll" -> mobile; every other row -> ordinary. A number may carry a letter (63B, 99A).
Municipality: riding + station name (a locality); the riding for mobile and special-ballot rows.
File quirk: 20 rows have an unquoted comma inside the station name (e.g. Sydney Mines in Cape Breton) and so one field too many; the extra
  fields are joined back into the name with a comma (the counts are the last fields). Encoding Windows-1252 (UTF-8 tried first).
Totals: the publisher's Table 3 (valid ballots by province) and Table 8 (valid votes by political affiliation and province) are in the folder."""
import csv
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"ca-nat-2004-06-28": "Canada, federal general election, 28 June 2004, by poll"}
NO_PARTY = ("Independent/Indépendant", "No Affiliation/Aucune appartenance")
OTHER = "other candidates"
PROV = {"10": 0, "11": 1, "12": 2, "13": 3, "24": 4, "35": 5, "46": 6, "47": 7, "48": 8, "59": 9, "60": 10, "61": 11, "62": 12}
MARK = re.compile(r"^(Merged with No\.|Void$|No poll held$)")


def _dec(b):
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def read(root, arg="ca-nat-2004-06-28"):
    arg = arg or "ca-nat-2004-06-28"
    what = FILES[arg]; folder = Path(root) / arg
    t12 = list(csv.reader(io.StringIO(_dec((folder / "table12.csv").read_bytes()))))
    cells = {}
    for r in t12[1:]:
        cells.setdefault(r[1].split("/")[0], []).append(r[2].replace(" ** ", " ").replace("**", "").strip())
    rows, quirk, ncand = [], 0, 0
    stated = []   # per kept row: the file's own Total Votes and Electors cells (blank = no figure)
    marks = {"Merged with No.": 0, "Void": 0, "No poll held": 0}
    with zipfile.ZipFile(folder / "canada.zip") as z:
        members = sorted(m for m in z.namelist() if re.fullmatch(r"pollbypoll\d+\.csv", m))
        for m in members:
            code = re.search(r"\d+", m).group()
            R = list(csv.reader(io.StringIO(_dec(z.read(m)))))
            h = R[0]; k = len(h)
            names = h[3:k - 3]
            ridingname = R[1][0].split("/")[0]
            labels = []
            for c in names:
                hit = [s[len(c) + 1:] for s in cells[ridingname] if s.startswith(c + " ")]
                assert len(hit) == 1, (m, c, hit)
                labels.append(hit[0])
            ncand += len(names)
            lab = [OTHER if x in NO_PARTY or labels.count(x) > 1 else x for x in labels]
            for r in R[1:]:
                if len(r) > k:
                    e = len(r) - k; r = r[:2] + [",".join(r[2:3 + e])] + r[3 + e:]; quirk += 1
                assert len(r) == k, (m, r)
                num, name = r[1].strip(), r[2].strip()
                cnt = r[3:k - 3]
                if MARK.match(cnt[0]):
                    marks[next(x for x in marks if cnt[0].startswith(x))] += 1
                    assert all(x == "" for x in cnt[1:]) and r[k - 3] == "" and r[k - 2] == "", (m, r)
                    continue
                v = [int(x) for x in cnt]
                rows.append((code, num, name, v, int(r[k - 3]), int(r[k - 2]), lab, labels, ridingname))
                stated.append((r[k - 2].strip(), r[k - 1].strip()))
    opts, shared = [], set()
    for rw in rows:
        for x in rw[6]:
            if x != OTHER and x not in opts:
                opts.append(x)
    opts.append(OTHER)
    n = len(rows); V = np.full((n, len(opts)), np.nan)
    ix = {o: i for i, o in enumerate(opts)}
    for i, (code, num, name, v, rej, tot, lab, labels, rn) in enumerate(rows):
        for l, x in zip(lab, v):
            V[i, ix[l]] = (0 if np.isnan(V[i, ix[l]]) else V[i, ix[l]]) + x
    ids = [f"{r[0]}|{r[1]}|{r[2]}" for r in rows]
    assert len(set(ids)) == n, "poll ids repeat"
    grp = []
    for code, num, name, *_ in rows:
        nn = re.match(r"^(\d+)", num)
        if num == "" and name.startswith("Group"):
            grp.append("special ballot group " + name.split()[1].split("/")[0])
        elif nn and 600 <= int(nn.group(1)) <= 699:
            grp.append("advance")
        elif name.startswith("Mobile poll"):
            grp.append("mobile")
        else:
            grp.append("ordinary")
    muni = [r[0] if g != "ordinary" and g != "advance" else r[0] + "|" + r[2] for r, g in zip(rows, grp)]
    style = [r[0] for r in rows]
    valid = int(np.nansum(V)); rej = sum(r[4] for r in rows)
    ok = sum(sum(r[3]) + r[4] == r[5] for r in rows)
    prov = np.array([PROV[r[0][:2]] for r in rows])
    mine = np.array([np.nansum(V[prov == i]) for i in range(13)]).astype(np.int64)
    facts = {"riding_files_read": len(members), "polls": n, "candidates": ncand, "dropped": {**{f"marked '{k_}' by the publisher": v_ for k_, v_ in marks.items()},
             "rows dropped in all": sum(marks.values())},
             "rows_with_comma_in_station_name_repaired": quirk,
             "rows_where_candidate_cells_plus_rejected_equal_Total_Votes": f"{ok} of {n}",
             "valid_votes": valid, "rejected_ballots": int(rej),
             "electors_blank_on_polls (advance, special, mobile rows)": int(sum(1 for _ in [] )),
             "type_of_poll": "read from blank number + name 'Group n' (special ballot), number 600-699 (advance), name 'Mobile poll'; no column for it",
             "municipality": "riding + station name; the riding for mobile and special-ballot rows"}
    f3, f8 = folder / "table03.csv", folder / "table08.csv"
    if f3.exists():
        t3 = pd.read_csv(io.StringIO(_dec(f3.read_bytes())))
        off = t3.iloc[:13, 3].astype(np.int64).to_numpy()
        facts["official_table3_valid_ballots_by_province"] = (f"{int((off == mine).sum())} of 13 provinces and territories equal Table 3 (official {int(off.sum()):,}, this table {int(mine.sum()):,}; "
                                                              f"differences by province: {dict((i, int(mine[i] - off[i])) for i in range(13) if mine[i] != off[i])})")
        rej_off = t3.iloc[:13, 5].astype(np.int64).sum()
        facts["official_table3_rejected_ballots"] = f"official {int(rej_off):,}, this table {int(rej):,}"
    if f8.exists():
        t8 = pd.read_csv(io.StringIO(_dec(f8.read_bytes())))
        offm = t8.iloc[:, 1:].to_numpy().astype(np.int64)
        lab_of = np.array([x for rw in rows for x in rw[7]]); 
        vv = np.array([x for rw in rows for x in rw[3]], dtype=np.int64); pp = np.array([PROV[rw[0][:2]] for rw in rows for _ in rw[3]])
        mm = pd.Series(vv).groupby([lab_of, pp]).sum().unstack(fill_value=0).reindex(columns=range(13), fill_value=0).to_numpy()
        offset = {tuple(int(x) for x in r) for r in offm}
        same = sum(tuple(int(x) for x in r) in offset for r in mm)
        facts["official_table8"] = f"valid votes by party label and province: {same} of {len(mm)} labels equal a row of official table 8 ({len(offm)} rows); official national valid votes {int(offm.sum()):,}, this table {valid:,}"
    del facts["electors_blank_on_polls (advance, special, mobile rows)"]
    num_ = lambda x: float(x.replace(",", "")) if x.replace(",", "").isdigit() else np.nan   # a blank or 0 electors cell is no figure
    reg = np.array([num_(e) for _, e in stated]); reg[reg == 0] = np.nan
    vot = np.array([num_(t_) for t_, _ in stated])
    return {"turnout": {"registered": reg, "voters": vot}, "name": arg, "tested_on": what, "kind": "races", "ids": ids, "muni": muni, "grp": grp, "style": style,
            "contests": {"races": {"opts": opts, "V": V, "ref": None}}, "facts": facts}
