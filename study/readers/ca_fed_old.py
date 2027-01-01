"""Canada, federal general elections 2011, 2008 and 2006, Elections Canada poll-by-poll results, "Format 2": one CSV per riding in
pollresults_resultatsbureau_canada.zip (the national zip of the publisher's Official Voting Results (raw data) page), one row per
candidate and poll. arg: the data folder's name (ca-nat-2011-05-02, ca-nat-2008-10-14, ca-nat-2006-01-23).
Same layout and same rules as ca_fed.py (18 columns read by position; Poll = riding number + polling station number; style = riding;
kind races; one option column per party label, Independent / No Affiliation and any label two candidates share in a riding summed
in "other candidates"; NaN where the riding had no such candidate), with these differences:
  - the CSV files are Windows-1252 (accents) in 2008 and 2006 and UTF-8 in 2011: each member is decoded as UTF-8, else cp1252;
  - the 2011 zip also holds the 13 summary tables (table_tableauNN.csv): only members named pollresults_resultatsbureauNNNNN.csv are read;
  - station numbers also take the forms "1-1", "16-1" (a subdivided station): the number before the dash is the number used for type of poll.
Dropped (rule 1): rows the file flags as void (Void Poll Indicator Y), "no poll held" (Y) or merged into another poll (Merge With filled in,
  and different from the row's own number). Nothing else is dropped: the file has no total rows.
Type of poll: no column. From the polling station number and name: "S/R 1" / "S/R 2" (name "SVR Group 1/2") -> special ballot group 1 / 2;
  numbers 600 to 699 -> advance; name starting "Mobile poll" -> mobile; every other row -> ordinary.
Municipality: riding + Polling Station Name (a locality name); the riding for mobile and special-ballot rows.
Totals: the publisher's Table 3 (valid ballots by province, table_tableau03.csv) and Table 8 (valid votes by political affiliation and
province, table_tableau08.csv) are in the folder; facts compare this table's valid votes with them (province by province, and party rows)."""
import io
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {"ca-nat-2011-05-02": "Canada, federal general election, 2 May 2011, by poll",
         "ca-nat-2008-10-14": "Canada, federal general election, 14 October 2008, by poll",
         "ca-nat-2006-01-23": "Canada, federal general election, 23 January 2006, by poll"}
ZIP = "pollresults_resultatsbureau_canada.zip"
COLS = ["ed", "ed_en", "ed_fr", "pd", "pdname", "void", "nopoll", "comb", "rej", "electors", "family", "middle", "first", "party", "party_fr",
        "incumbent", "elected", "votes"]
NO_PARTY = ("Independent", "No Affiliation")
OTHER = "other candidates"
PROV = {"10": 0, "11": 1, "12": 2, "13": 3, "24": 4, "35": 5, "46": 6, "47": 7, "48": 8, "59": 9, "60": 10, "61": 11, "62": 12}   # table column order


def _dec(b):
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252")


def read(root, arg="ca-nat-2011-05-02"):
    arg = arg or "ca-nat-2011-05-02"
    what = FILES[arg]; folder = Path(root) / arg
    with zipfile.ZipFile(folder / ZIP) as z:
        members = [m for m in z.namelist() if re.search(r"pollresults_resultatsbureau\d+\.csv$", m)]
        t = pd.concat([pd.read_csv(io.StringIO(_dec(z.read(m))), header=None, skiprows=1, dtype=str, keep_default_na=False) for m in members],
                      ignore_index=True)
    assert t.shape[1] == len(COLS), f"{t.shape[1]} columns, not {len(COLS)}"
    t.columns = COLS
    t["pd"] = t.pd.str.strip(); votes = t.votes.astype(np.int64).to_numpy()

    pi, ids = pd.factorize(t.ed + "|" + t.pd)
    p = t.iloc[np.unique(pi, return_index=True)[1]].reset_index(drop=True)
    n = len(p)

    shared = pd.DataFrame({"i": pi, "party": t.party}).duplicated(keep=False).to_numpy()
    col = t.party.where(~t.party.isin(NO_PARTY) & ~shared, OTHER)
    opts = [c for c in pd.unique(col) if c != OTHER] + [OTHER]
    ci = pd.Categorical(col, categories=opts).codes.astype(np.int64)
    m = len(opts)
    V = np.bincount(pi * m + ci, weights=votes, minlength=n * m).reshape(n, m)
    on = np.zeros((n, m), bool); on[pi, ci] = True
    V[~on] = np.nan

    assert set(p.void) | set(p.nopoll) <= {"Y", "N"}
    void, nopoll = (p.void == "Y").to_numpy(), (p.nopoll == "Y").to_numpy()
    comb = ((p.comb.str.strip() != "") & (p.comb.str.strip() != p.pd)).to_numpy()
    keep = ~(void | nopoll | comb)
    target = pd.Index(ids).get_indexer(p.ed[comb] + "|" + p.comb[comb].str.strip())

    sr = p.pd.str.startswith("S/R").to_numpy()
    num = pd.to_numeric(p.pd.str.extract(r"^(\d+)")[0]).to_numpy()
    advance = (num >= 600) & (num <= 699)
    name = p.pdname.str.strip()
    mobile = name.str.startswith("Mobile poll").to_numpy() & ~sr & ~advance      # "Mobile poll/Bureau itinérant"; the town of Mobile (Avalon, station 164) is an ordinary poll
    grp = np.select([sr, advance, mobile], ["special ballot group " + p.pd.str[3:].str.strip(), "advance", "mobile"], "ordinary")
    place = ~(sr | mobile)
    muni = np.where(place, p.ed + "|" + name, p.ed)

    kr = keep[pi]
    cand = t[np.isin(pi, p.drop_duplicates("ed").index)]
    facts = {"rows_in_file": int(len(t)), "poll_rows_in_file": n, "ridings": int(p.ed.nunique()), "riding_files_read": len(members),
             "dropped": {"void poll (Void Poll Indicator Y)": int(void.sum()), "no poll held (No Poll Held Indicator Y)": int(nopoll.sum()),
                         "merged (Merge With filled in)": int(comb.sum()), "rows dropped in all": int((~keep).sum()),
                         "rows with two of the three flags": int((void.astype(int) + nopoll + comb > 1).sum()),
                         "valid votes on dropped rows": int(votes[~kr].sum()), "rejected ballots on dropped rows": int(p.rej[~keep].astype(int).sum()),
                         "merged rows that point at a row that is itself dropped": int((~keep)[target[target >= 0]].sum()),
                         "merged rows that point at a number not in the riding": int((target < 0).sum())},
             "polls": int(keep.sum()), "valid_votes": int(votes[kr].sum()), "rejected_ballots": int(p.rej[keep].astype(int).sum()),
             "polls_kept_with_no_valid_votes": int((np.nansum(V[keep], axis=1) == 0).sum()),
             "type_of_poll": "read from the station number (S/R, 600-699) and name (Mobile poll); the file has no column for it",
             "municipality": "riding + Polling Station Name; the riding for mobile and special-ballot rows",
             "candidates": int(len(cand)),
             "other_candidates": f"{int(cand.party.isin(NO_PARTY).sum())} candidates labelled {' or '.join(NO_PARTY)}; "
                                 f"party labels shared inside a riding: {sorted(set(t.party[shared & ~t.party.isin(NO_PARTY)]))}"}
    # the publisher's own totals
    f3, f8 = folder / "table_tableau03.csv", folder / "table_tableau08.csv"
    prov_of = t.ed.str[:2].map(PROV).to_numpy()
    mine_prov = np.bincount(prov_of[kr], weights=votes[kr], minlength=13).astype(np.int64)
    if f3.exists():
        t3 = pd.read_csv(io.StringIO(_dec(f3.read_bytes())))
        off_valid = t3.iloc[:, 3].astype(np.int64).to_numpy()[:13]
        facts["official_table3_valid_ballots_by_province"] = (f"{int((off_valid == mine_prov).sum())} of 13 provinces and territories equal Table 3 "
                                                              f"(official {int(off_valid.sum()):,}, this table {int(mine_prov.sum()):,}; "
                                                              f"differences by province: {dict((i, int(mine_prov[i] - off_valid[i])) for i in range(13) if mine_prov[i] != off_valid[i])})")
    if f8.exists():
        t8 = pd.read_csv(io.StringIO(_dec(f8.read_bytes())))
        off = t8.iloc[:, 1:].to_numpy().astype(np.int64)
        mine = pd.Series(votes[kr]).groupby([t.party.to_numpy()[kr], prov_of[kr]]).sum().unstack(fill_value=0).reindex(columns=range(13), fill_value=0).to_numpy()
        offset = {tuple(int(x) for x in r) for r in off}
        same = sum(tuple(int(x) for x in r) in offset for r in mine)
        facts["official_table8"] = (f"valid votes by party label and province: {same} of {len(mine)} labels equal a row of official table 8 ({len(off)} rows); "
                                    f"official national valid votes {int(off.sum()):,}, this table {int(np.nansum(V[keep])):,}")
    # registered: the file's own "Electors" cell of each kept row (no stated voters or valid-total cell exists, so no voters). A merged row's electors belong to the
    # row it was merged into (merged-away rows carry 0 votes); a total of 0 means no figure (advance and special ballot rows)
    e = pd.to_numeric(p.electors.str.strip(), errors="coerce").fillna(0).to_numpy(float)
    tg = pd.Index(ids).get_indexer(p.ed[comb] + "|" + p.comb[comb].str.strip()); good = tg >= 0
    add = np.zeros(n); np.add.at(add, tg[good], e[comb][good])
    reg = e + add; reg[reg == 0] = np.nan
    reg[sr | mobile] = np.nan; reg = reg[keep]     # special-ballot and mobile rows: the electors cell is not their list (as in ca_fed.py, 21 Dec 2026)
    return {"turnout": {"registered": reg}, "name": arg, "tested_on": what, "kind": "races", "ids": list(ids[keep]), "muni": list(muni[keep]), "grp": list(grp[keep]),
            "style": p.ed[keep].tolist(), "contests": {"races": {"opts": opts, "V": V[keep], "ref": None}}, "facts": facts}
